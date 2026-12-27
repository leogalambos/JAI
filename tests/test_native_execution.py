# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Exercise the local execution coordinator over native and daemon state."""

from dataclasses import replace
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".ai/setup/web"))

from carrier.contracts import CarrierError, document_digest, job_handle
from carrier.native_execution import NativeExecution
from carrier.native_jobs import NativeJob, NativeJobBinding, NativeJobs
from daemon.jobs import JobError
from daemon.store import LocalState
from test_web_codex_carrier import bound, inventory, native


def _fixture(bound, tmp_path, *, admit, execution_provider="codex", launch_context=None):
    binding = NativeJobBinding(**{name: bound.launch[name] for name in (
        "tenant", "caller", "project", "engagement", "job", "revision", "invocation_sha256", "object",
    )}, invocation=bound.invocation)
    state = LocalState(tmp_path / "execution-daemon", governed_jobs=True)

    def reopen():
        jobs = NativeJobs(state, max_concurrent=1, clock=lambda: bound.now)
        controller = NativeExecution(jobs, inventory=bound.inventory, launch_context=launch_context or bound.context,
                                     session_for=lambda _: bound.session, max_tokens=5000, max_reworks=0,
                                     authorize_job=admit, request_for=lambda _, operation, pin: (
                                         bound.request(operation) | {"payload_sha256": pin}),
                                     assurance_for=lambda _, request: bound.resolve(request).context,
                                     clock=lambda: bound.now, execution_provider=execution_provider)
        return jobs, controller

    return binding, reopen


def test_native_execution_refuses_invocation_from_unconfigured_provider(bound, tmp_path):
    """The trusted provider route must match Fabric before service capacity is reserved."""
    from carrier.claude import ClaudeLaunchContext
    _, wrong = _fixture(bound, tmp_path, admit=lambda *_: True, execution_provider="claude")
    with pytest.raises(CarrierError, match="INVALID_NATIVE_LAUNCH_CONTEXT"):
        wrong()
    context = ClaudeLaunchContext(binary=bound.context.binary, binary_sha256=bound.context.binary_sha256,
                                  interface_version="2.1.268", home=bound.context.home,
                                  workspace=bound.context.workspace, account_sha256=bound.context.account_sha256,
                                  backend=bound.context.binary, backend_sha256=bound.context.binary_sha256)
    binding, reopen = _fixture(bound, tmp_path, admit=lambda *_: True, execution_provider="claude",
                               launch_context=context)
    jobs, execution = reopen()
    with pytest.raises(JobError, match="INVALID_INPUT") as rejected:
        execution.enroll(bound.session, bound.invocation, tenant=binding.tenant, caller=binding.caller,
                         engagement="a" * 32, project=binding.project, deadline=bound.launch["deadline"])
    assert rejected.value.reason == "NATIVE_EXECUTION_PROVIDER_MISMATCH"
    with pytest.raises(JobError, match="NOT_FOUND"):
        jobs.get(binding)
    assert not bound.peer.methods


def test_native_execution_projects_exact_result_and_reopens_without_redispatch(bound, tmp_path):
    operations = []

    def admit(operation, job):
        operations.append((operation, job))
        return True

    binding, reopen = _fixture(bound, tmp_path, admit=admit)
    _, execution = reopen()
    deadline = bound.launch["deadline"]
    complete = NativeExecution.dispatch(execution, binding, deadline=deadline)
    assert complete.settlement["observation"]["outcome"] == "completed"
    assert complete.settlement["capture"]["result_sha256"]
    bound.session = type(bound.session).open(bound.session.locator)
    _, cold = reopen()
    assert NativeExecution.status(cold, binding) == complete
    assert NativeExecution.reconcile(cold, binding) == complete
    assert cold.dispatch(binding, deadline=deadline) == complete
    assert NativeExecution.cancel(cold, binding) == complete
    assert bound.peer.methods.count("turn/start") == 1
    assert operations == [(op, binding) for op in (
        "jai_dispatch", "jai_job_status", "jai_job_status", "jai_dispatch", "jai_cancel_job",
    )]

def test_host_enrolls_exact_native_invocation_with_stable_opaque_job(bound, tmp_path):
    allowed = True
    binding, reopen = _fixture(bound, tmp_path, admit=lambda _operation, _job: allowed)
    jobs, execution = reopen()
    options = dict(tenant=binding.tenant, caller=binding.caller, engagement="a" * 32,
                   project=binding.project, deadline=bound.launch["deadline"])
    job = NativeExecution.enroll(execution, bound.session, bound.invocation, **options)
    assert len(job.binding.job) == 32 and job.binding.revision == job.binding.invocation_sha256
    assert job.binding.object == bound.launch["assignment"]["version_id"]
    assert jobs.get(job.binding) == job
    assert reopen()[1].enroll(bound.session, bound.invocation, **options) == job
    with pytest.raises(JobError, match="STALE_REVISION"):
        execution.enroll(bound.session, bound.invocation, **(options | {"deadline": options["deadline"] + 1}))
    allowed = False
    with pytest.raises(JobError, match="FORBIDDEN"):
        execution.enroll(bound.session, bound.invocation, **options)
    assert bound.peer.methods == []


def test_host_enrollment_denies_a_noncurrent_native_context(bound, tmp_path, monkeypatch):
    """Keep the original Fabric execution eligibility boundary before reserving service capacity."""
    from governed_dispatch import DispatchError

    binding, reopen = _fixture(bound, tmp_path, admit=lambda _operation, _job: True)
    _, execution = reopen()
    state, physical = bound.session._invocation(bound.invocation)
    run = bound.session._run(physical["members"][0]["context"], state)

    def blocked(*_args, **_kwargs):
        raise DispatchError("P_SCOPE", "Fixture escalation has paused the context")

    monkeypatch.setattr(run, "_current_on", blocked)
    with pytest.raises(JobError, match="FORBIDDEN"):
        execution.enroll(bound.session, bound.invocation, tenant=binding.tenant, caller=binding.caller,
                         engagement="a" * 32, project=binding.project, deadline=bound.launch["deadline"])
    assert bound.peer.methods == []


def test_native_execution_denies_before_reserving_or_contacting_carrier(bound, tmp_path):
    binding, reopen = _fixture(bound, tmp_path, admit=lambda operation, job: False)
    jobs, execution = reopen()
    with pytest.raises(JobError, match="FORBIDDEN"):
        execution.dispatch(binding, deadline=bound.launch["deadline"])
    with pytest.raises(JobError, match="NOT_FOUND"):
        jobs.get(binding)
    assert bound.peer.methods == []


def test_native_execution_cancels_preflight_failure_using_exact_local_proof(bound, tmp_path):
    binding, reopen = _fixture(bound, tmp_path, admit=lambda operation, job: True)
    jobs, execution = reopen()
    deadline = bound.launch["deadline"]
    next_binding = replace(binding, job="next", invocation_sha256="f" * 64)
    bound.peer.account_error = native.CarrierError("scripted preflight failure")
    with pytest.raises(CarrierError, match="NATIVE_PROVIDER_UNAVAILABLE"):
        execution.dispatch(binding, deadline=deadline)
    assert execution.reconcile(binding).settlement is None
    with pytest.raises(JobError, match="JOB_PENDING"):
        jobs.reserve(next_binding, expires_at=deadline)
    result = execution.cancel(binding)
    assert result.envelope["state"] == "CANCELLED"
    assert result.settlement["no_dispatch"]
    assert result.settlement["capture"] is None
    assert jobs.reserve(next_binding, expires_at=deadline).settlement is None
    assert bound.peer.methods == []


@pytest.mark.parametrize("case", ["denied", "authorized", "prior-receipt"])
def test_reconcile_expired_bound_launch_without_intent(bound, tmp_path, case):
    binding, reopen = _fixture(
        bound, tmp_path, admit=lambda operation, job: operation != "jai_cancel_job" or case != "denied",
    )
    jobs, execution = reopen()
    deadline = bound.launch["deadline"]
    next_binding = replace(binding, job="next", invocation_sha256="f" * 64)
    bound.peer.account_error = native.CarrierError("scripted preflight failure")
    with pytest.raises(CarrierError, match="NATIVE_PROVIDER_UNAVAILABLE"):
        execution.dispatch(binding, deadline=deadline)
    original = jobs.get(binding)
    assert original.launch is not None
    assert execution.reconcile(binding) == original
    if case == "prior-receipt":
        _, carrier = execution._carrier(original)
        native._save(carrier._receipt, {"possible": "native effect"})

    bound.now = deadline
    bound.session = type(bound.session).open(bound.session.locator)
    jobs, cold = reopen()
    if case == "authorized":
        settled = cold.reconcile(binding)
        assert settled.envelope["state"] == "CANCELLED"
        assert settled.settlement["no_dispatch"]
        assert settled.settlement["capture"] is None
        assert bound.session.status(binding.invocation)["state"] == "cancelled"
        head = bound.session.store.read().head
        assert cold.reconcile(binding) == settled
        assert bound.session.store.read().head == head
        assert jobs.reserve(next_binding, expires_at=deadline + 10).settlement is None
    elif case == "denied":
        with pytest.raises(JobError, match="FORBIDDEN"):
            cold.reconcile(binding)
        assert jobs.get(binding).settlement is None
        with pytest.raises(JobError, match="JOB_PENDING"):
            jobs.reserve(next_binding, expires_at=deadline + 10)
    else:
        pending = cold.reconcile(binding)
        assert pending.envelope["reconcile_required"] and pending.settlement is None
        assert bound.session.status(binding.invocation)["state"] == "prepared"
        with pytest.raises(JobError, match="JOB_PENDING"):
            jobs.reserve(next_binding, expires_at=deadline + 10)
    assert bound.peer.methods == []


def test_native_execution_cancels_launch_bound_concurrently(bound, tmp_path, monkeypatch):
    binding, reopen = _fixture(bound, tmp_path, admit=lambda operation, job: True)
    jobs, execution = reopen()
    deadline = bound.launch["deadline"]
    job = jobs.reserve(binding, expires_at=deadline)
    _, carrier = execution._carrier(job)
    launch, _ = carrier.prepare_launch(object_id=binding.object, deadline=deadline)
    get = jobs.get

    def concurrent_read(key):
        observed = get(key)
        if observed.launch is None:
            jobs.bind_launch(binding, launch)
        return observed

    monkeypatch.setattr(jobs, "get", concurrent_read)
    stopped = execution.cancel(binding)
    assert stopped.launch == launch
    assert stopped.settlement["no_dispatch"]
    assert bound.session.status(binding.invocation)["state"] == "cancelled"
    assert bound.peer.methods == []


@pytest.mark.parametrize("crash", [False, True], ids=["fresh-stop", "replay-after-stop"])
def test_reconcile_expired_unbound_releases_capacity_after_exact_stop(bound, tmp_path, monkeypatch, crash):
    binding, reopen = _fixture(bound, tmp_path, admit=lambda operation, job: True)
    jobs, execution = reopen()
    deadline = bound.launch["deadline"]
    job = jobs.reserve(binding, expires_at=deadline)
    _, carrier = execution._carrier(job)
    carrier.prepare_launch(object_id=binding.object, deadline=deadline)
    before = bound.session.store.read().head
    assert execution.reconcile(binding) == job
    assert bound.session.store.read().head == before
    bound.now = deadline
    next_binding = replace(binding, job="next", invocation_sha256="f" * 64)
    if crash:
        stop = bound.session.stop

        def stop_then_crash(*args):
            stop(*args)
            raise RuntimeError("controlled crash after durable Fabric stop")

        with monkeypatch.context() as failed:
            failed.setattr(bound.session, "stop", stop_then_crash)
            with pytest.raises(RuntimeError, match="controlled crash"):
                jobs.settle_unbound(binding, carrier, expired_only=True)
        assert jobs.get(binding).settlement is None
        with pytest.raises(JobError, match="JOB_PENDING"):
            jobs.reserve(next_binding, expires_at=deadline + 10)
        bound.session = type(bound.session).open(bound.session.locator)
        jobs, execution = reopen()
    done = execution.reconcile(binding)
    assert done.launch is None and done.envelope["state"] == "CANCELLED"
    assert done.settlement["no_dispatch"]["invocation_sha256"] == binding.invocation_sha256
    assert bound.session.status(binding.invocation)["state"] == "cancelled"
    final_head = bound.session.store.read().head
    assert execution.reconcile(binding) == done
    assert bound.session.store.read().head == final_head
    assert jobs.reserve(next_binding, expires_at=deadline + 10).settlement is None
    assert bound.peer.methods == []


@pytest.mark.parametrize("allow_cancel", [False, True], ids=["status-only", "possible-dispatch"])
def test_reconcile_expired_unbound_preserves_capacity_without_authority_or_proof(bound, tmp_path, allow_cancel):
    binding, reopen = _fixture(
        bound, tmp_path, admit=lambda operation, job: operation != "jai_cancel_job" or allow_cancel,
    )
    jobs, execution = reopen()
    deadline = bound.launch["deadline"]
    job = jobs.reserve(binding, expires_at=deadline)
    _, carrier = execution._carrier(job)
    carrier.prepare_launch(object_id=binding.object, deadline=deadline)
    bound.now = deadline
    if allow_cancel:
        native._save(carrier._intent, {"possible": "native effect"})
        with carrier.unbound_recovery() as confirm:
            assert confirm() is None
        assert execution.reconcile(binding).envelope["reconcile_required"]
    else:
        with pytest.raises(JobError, match="FORBIDDEN"):
            execution.reconcile(binding)
    assert jobs.get(binding).settlement is None
    assert bound.session.status(binding.invocation)["state"] == "prepared"
    with pytest.raises(JobError, match="JOB_PENDING"):
        jobs.reserve(replace(binding, job="next", invocation_sha256="f" * 64), expires_at=deadline + 10)
    assert bound.peer.methods == []


@pytest.mark.parametrize("possible_effect", [False, True], ids=["confirmed-stop", "unknown-effect"])
def test_native_execution_cancels_active_unbound_only_on_verified_stop(bound, tmp_path, possible_effect):
    binding, reopen = _fixture(bound, tmp_path, admit=lambda operation, job: True)
    jobs, execution = reopen()
    deadline = bound.launch["deadline"]
    job = jobs.reserve(binding, expires_at=deadline)
    _, carrier = execution._carrier(job)
    launch, _ = carrier.prepare_launch(object_id=binding.object, deadline=deadline)
    if possible_effect:
        native._save(carrier._receipt, {"possible": "native effect"})
    stopped = execution.cancel(binding)
    next_binding = replace(binding, job="next", invocation_sha256="f" * 64)
    with pytest.raises(JobError, match="STALE_REVISION"):
        jobs.bind_launch(binding, launch)
    if possible_effect:
        assert stopped.settlement is None and stopped.envelope["reconcile_required"]
        assert bound.session.status(binding.invocation)["state"] == "prepared"
        with pytest.raises(JobError, match="JOB_PENDING"):
            jobs.reserve(next_binding, expires_at=deadline)
    else:
        assert stopped.settlement["no_dispatch"]["capture_blob_id"]
        assert bound.session.status(binding.invocation)["state"] == "cancelled"
        assert jobs.reserve(next_binding, expires_at=deadline).settlement is None
    assert bound.peer.methods == []


def test_native_job_hold_preserves_scoped_lease_and_active_reservation(bound, tmp_path):
    """A detached lease cannot mutate the reserved job or prematurely release capacity."""
    binding, reopen = _fixture(bound, tmp_path, admit=lambda *_: True)
    jobs, execution = reopen()
    deadline = bound.launch["deadline"]
    job = jobs.reserve(binding, expires_at=deadline)
    with NativeJobs.hold(jobs, binding) as held:
        assert held == job
        lease = NativeJob.carrier_lease(held)
        assert (lease.tenant, lease.caller, lease.project) == (binding.tenant, binding.caller, binding.project)
        assert (lease.engagement, lease.job, lease.revision) == (binding.engagement, binding.job, binding.revision)
        assert lease.state == job.envelope
        lease.state.clear()
        assert held.envelope == job.envelope
    _, carrier = execution._carrier(job)
    assert NativeJobs.settle_unbound(jobs, binding, carrier, expired_only=True) == job
    assert jobs.get(binding) == job
    assert bound.session.status(binding.invocation)["state"] == "prepared"
    assert bound.peer.methods == []


def test_native_job_abandon_settles_pinned_work_without_provider_intent(bound, tmp_path):
    """Only verified non-dispatch permits a pinned reservation to release its slot."""
    binding, reopen = _fixture(bound, tmp_path, admit=lambda *_: True)
    jobs, execution = reopen()
    deadline = bound.launch["deadline"]
    job = jobs.reserve(binding, expires_at=deadline)
    _, carrier = execution._carrier(job)
    launch, _ = carrier.prepare_launch(object_id=binding.object, deadline=deadline)
    jobs.bind_launch(binding, launch)
    stopped = NativeJobs.abandon(jobs, binding, carrier)
    assert stopped.envelope["state"] == "CANCELLED"
    proof = stopped.settlement["no_dispatch"]
    assert proof["handle"] == job_handle(launch)
    assert proof["launch_sha256"] == document_digest("launch", launch)
    assert proof["reason"] == "permission-ended"
    assert launch["invocation_sha256"] == binding.invocation_sha256
    assert stopped.settlement["capture"] is None
    assert jobs.get(binding) == stopped
    assert bound.session.status(binding.invocation)["state"] == "cancelled"
    next_binding = replace(binding, job="next", invocation_sha256="f" * 64)
    assert jobs.reserve(next_binding, expires_at=deadline).settlement is None
    assert bound.peer.methods == []


def test_enrolled_job_boundary_binds_owner_revision_and_durable_reservation(bound, tmp_path):
    from dataclasses import replace
    from daemon.service import Principal

    binding, reopen = _fixture(bound, tmp_path, admit=lambda operation, job: True)
    jobs, execution = reopen()
    operator = Principal(binding.tenant, binding.caller, "operator", frozenset({"job:dispatch", "engagement:read"}),
                         frozenset({"jai_dispatch", "jai_job_status", "jai_cancel_job"}))
    payload = {"job_id": binding.job, "revision": binding.revision}

    with pytest.raises(JobError, match="NOT_FOUND"):
        execution.invoke_enrolled(operator, "jai_dispatch", binding.engagement, payload)
    assert bound.peer.methods == []

    jobs.reserve(binding, expires_at=bound.launch["deadline"])
    enrolled = NativeJobs.enrolled(jobs, operator.tenant, operator.subject, binding.engagement, binding.job)
    assert enrolled.binding == binding
    for other in (replace(operator, subject="other"), replace(operator, tenant="other")):
        with pytest.raises(JobError, match="NOT_FOUND"):
            execution.invoke_enrolled(other, "jai_dispatch", binding.engagement, payload)
    with pytest.raises(JobError, match="NOT_FOUND"):
        execution.invoke_enrolled(operator, "jai_dispatch", "other-engagement", payload)
    with pytest.raises(JobError, match="STALE_REVISION"):
        execution.invoke_enrolled(operator, "jai_dispatch", binding.engagement, payload | {"revision": "0" * 64})
    with pytest.raises(JobError, match="FORBIDDEN"):
        execution.invoke_enrolled(replace(operator, scopes=frozenset({"engagement:read"})),
                                  "jai_cancel_job", binding.engagement, payload)
    assert bound.peer.methods == []

    first = NativeExecution.invoke_enrolled(execution, operator, "jai_dispatch", binding.engagement, payload)
    assert first["state"] == "RESULT_VALIDATED" and first["capture_sha256"]
    assert execution.invoke_enrolled(operator, "jai_job_status", binding.engagement, payload) == first
    assert execution.invoke_enrolled(operator, "jai_cancel_job", binding.engagement, payload) == first
    assert set(first) == {"job_id", "state", "reconciliation_required", "capture_sha256"}
    assert bound.peer.methods.count("turn/start") == 1
