# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Exercise native job reservations against the real daemon SQLite store."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import sys
from threading import Barrier

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".ai/setup/web"))

from carrier.native_jobs import NativeJobBinding, NativeJobs
from carrier.native_base import JobLease, NativeCarrierBase
from carrier.contracts import CarrierError, document_digest
from daemon.jobs import JobError, new_job, project_native_terminal
from daemon.store import LocalState


NOW = 1_800_000_000


def _binding(name="job-a"):
    return NativeJobBinding("tenant-a", "owner", "project", "engagement", name, "1" * 64,
                            name, sha256(name.encode()).hexdigest(), name)


def _document(job):
    binding = job.binding
    scope = {"engagement": "native-journal", "scope": "default"}
    launch = {"schema_version": "jai-web-carrier-launch/1", "carrier": "codex-app-server", "attempt": 1,
              "assignment": scope | {"logical_id": "assignment", "version_id": "8" * 64},
              "work_context": scope | {"logical_id": "context", "version_id": "9" * 64},
              "context_sha256": "a" * 64, "responsibility": "reviewer",
              "protocol": {name + "_schema_sha256": "b" * 64 for name in ("record", "control", "run_return", "common")},
              "model": {"provider": "codex", "model": "fixture-model", "workload": "standard",
                        "registry_sha256": "c" * 64, "mapping_sha256": "d" * 64},
              "permissions": {"workspace": "read-only", "tools": []}}
    return launch | {name: getattr(binding, name) for name in (
        "tenant", "caller", "project", "engagement", "job", "revision", "invocation_sha256", "object",
    )} | {"deadline": job.lease_expires, "budget": {"mode": "native-local", "allowance_sha256": "2" * 64}}


def test_governed_store_is_explicit_and_restores_only_matching_schema(tmp_path):
    draft = LocalState(tmp_path / "draft")
    assert not draft.supports_governed_jobs()
    with pytest.raises(ValueError, match="incompatible"):
        LocalState(tmp_path / "draft", governed_jobs=True)
    with pytest.raises(JobError, match="UNSUPPORTED_CAPABILITY"):
        NativeJobs(draft, max_concurrent=1)
    state = LocalState(tmp_path / "governed", governed_jobs=True)
    assert state.supports_governed_jobs()
    with pytest.raises(ValueError, match="incompatible"):
        LocalState(tmp_path / "governed")
    jobs = NativeJobs(state, max_concurrent=1, clock=lambda: NOW)
    reserved = jobs.reserve(_binding(), expires_at=NOW + 20)
    with pytest.raises(JobError, match="STALE_REVISION"):
        NativeJobs(state, max_concurrent=2, clock=lambda: NOW)
    raw = state.snapshot()
    digest = sha256(raw).hexdigest()
    with pytest.raises(ValueError, match="incompatible"):
        LocalState.restore(tmp_path / "wrong", raw, digest)
    restored = LocalState.restore(tmp_path / "restored", raw, digest, governed_jobs=True)
    assert NativeJobs(restored, max_concurrent=1, clock=lambda: NOW).get(_binding()) == reserved


def test_native_job_replays_exact_enrollment_and_refuses_alias_or_foreign_scope(tmp_path):
    state = LocalState(tmp_path / "state", governed_jobs=True)
    jobs = NativeJobs(state, max_concurrent=2, clock=lambda: NOW)
    first = jobs.reserve(_binding(), expires_at=NOW + 20)
    reopened = NativeJobs(LocalState(tmp_path / "state", governed_jobs=True), max_concurrent=2, clock=lambda: NOW)
    assert reopened.reserve(_binding(), expires_at=NOW + 20) == first
    with reopened.hold(_binding()) as held:
        assert held.carrier_lease().state == first.envelope
    with pytest.raises(JobError, match="STALE_REVISION"):
        reopened.reserve(_binding(), expires_at=NOW + 21)
    with pytest.raises(JobError, match="NOT_FOUND"):
        reopened.get(replace(_binding(), caller="other"))
    with pytest.raises(JobError, match="STALE_REVISION"):
        reopened.reserve(replace(_binding(), job="alias"), expires_at=NOW + 20)


def test_service_capacity_is_atomic_across_writers(tmp_path):
    state = LocalState(tmp_path / "state", governed_jobs=True)
    gate = Barrier(2)

    def reserve(name):
        jobs = NativeJobs(state, max_concurrent=1, clock=lambda: NOW)
        gate.wait()
        try:
            return jobs.reserve(_binding(name), expires_at=NOW + 10).binding.job
        except JobError as error:
            return error.code

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(reserve, ("job-a", "job-b")))
    assert outcomes.count("JOB_PENDING") == 1
    assert any(value in {"job-a", "job-b"} for value in outcomes)


def test_fenced_pinned_job_holds_capacity_without_exact_terminal_evidence(tmp_path):
    now = NOW
    state = LocalState(tmp_path / "state", governed_jobs=True)
    jobs = NativeJobs(state, max_concurrent=1, clock=lambda: now)
    job = jobs.reserve(_binding(), expires_at=NOW + 10)
    launch = _document(job)
    assert jobs.bind_launch(_binding(), launch).launch == launch
    with pytest.raises(JobError, match="STALE_REVISION"):
        jobs.bind_launch(_binding(), launch | {"attempt": launch["attempt"] + 1})
    now = NOW + 10
    pending = jobs.fence(_binding())
    assert pending.envelope["reconcile_required"] and pending.lease_token == job.lease_token
    assert pending.carrier_lease().state["lease_token"] is None
    with pytest.raises(JobError, match="JOB_PENDING"):
        jobs.reserve(_binding("second"), expires_at=NOW + 20)
    with pytest.raises(JobError, match="INTEGRITY_FAILURE"):
        jobs.settle(_binding(), object())
    assert jobs.get(_binding()).settlement is None


def test_fencing_an_unbound_job_releases_capacity_and_prevents_binding(tmp_path):
    jobs = NativeJobs(LocalState(tmp_path / "state", governed_jobs=True), max_concurrent=1, clock=lambda: NOW)
    job = jobs.reserve(_binding(), expires_at=NOW + 10)
    assert jobs.fence(_binding()).envelope["state"] == "CANCELLED"
    with pytest.raises(JobError, match="STALE_REVISION"):
        jobs.bind_launch(_binding(), _document(job))
    assert jobs.reserve(_binding("second"), expires_at=NOW + 7).binding.job == "second"


def test_unbound_only_fence_returns_concurrently_pinned_launch_unchanged(tmp_path):
    state = LocalState(tmp_path / "state", governed_jobs=True)
    jobs = NativeJobs(state, max_concurrent=1, clock=lambda: NOW)
    concurrent = NativeJobs(state, max_concurrent=1, clock=lambda: NOW)
    binding = _binding()
    snapshot = jobs.reserve(binding, expires_at=NOW + 10)
    assert snapshot.launch is None
    pinned = concurrent.bind_launch(binding, _document(snapshot))
    assert jobs.fence(binding, only_unbound=True) == pinned
    assert jobs.get(binding).envelope["state"] == "RUNNING"
    assert jobs.fence(binding).envelope["reconcile_required"]


def test_native_terminal_projection_requires_a_prior_reservation():
    with pytest.raises(JobError, match="STALE_REVISION"):
        project_native_terminal(new_job(), "completed")


def test_fabric_capture_projection_recovers_from_daemon_restart(tmp_path, monkeypatch):
    from inventory import compile_inventory
    from test_web_codex_carrier import Boundary

    fixture_root = tmp_path / "fixture"
    fixture_root.mkdir(mode=0o700)
    boundary = Boundary(fixture_root, compile_inventory(Path(__file__).resolve().parents[1]), monkeypatch,
                        reviewer=True)
    launch = boundary.launch
    binding = NativeJobBinding(**{name: launch[name] for name in (
        "tenant", "caller", "project", "engagement", "job", "revision", "invocation_sha256", "object",
    )}, invocation=boundary.invocation)

    def reopen():
        return NativeJobs(LocalState(tmp_path / "daemon", governed_jobs=True), max_concurrent=1,
                          clock=lambda: boundary.now)

    jobs = reopen()
    reservation = jobs.reserve(binding, expires_at=launch["deadline"])
    assert isinstance(reservation.carrier_lease(), JobLease)

    @contextmanager
    def hold_lease():
        with jobs.hold(binding) as guarded:
            yield guarded.carrier_lease()

    def resolve(request):
        launch = jobs.get(binding).launch
        if launch is None:
            return None
        return replace(boundary.resolve(request), launch_sha256=document_digest("launch", launch))

    def make():
        return boundary.make(read_job=lambda: jobs.get(binding).carrier_lease(), hold_job=hold_lease,
                             lease_token=reservation.lease_token, resolve=resolve)

    boundary.adapter = make()
    assert boundary.adapter.prepare_launch(object_id=binding.object, deadline=reservation.lease_expires) == (
        launch, boundary.prompt)
    jobs.bind_launch(binding, launch)
    with pytest.raises(JobError, match="JOB_PENDING"):
        jobs.settle(binding, boundary.adapter)
    actual = boundary.start()
    assert actual["outcome"] == "completed"
    assert jobs.get(binding).settlement is None

    jobs = reopen()
    boundary.session = boundary.session.open(boundary.session.locator)
    boundary.adapter = make()
    assert boundary.start() == actual
    observed = boundary.adapter.reconcile(boundary.handle)
    capture = boundary.adapter.capture(boundary.handle)
    assert observed == actual and capture is not None
    with monkeypatch.context() as patch:
        patch.setattr(boundary.adapter, "capture", lambda handle: capture | {"observation_id": "6" * 64})
        with pytest.raises(JobError, match="INTEGRITY_FAILURE"):
            jobs.settle(binding, boundary.adapter)
    job = jobs.settle(binding, boundary.adapter)
    assert job.envelope["state"] == "RESULT_VALIDATED" and not job.envelope["reconcile_required"]
    assert job.settlement == {"observation": actual, "capture": capture}
    assert jobs.settle(binding, boundary.adapter) == job
    with monkeypatch.context() as patch:
        patch.setattr(boundary.adapter, "capture", lambda handle: capture | {"result_sha256": "6" * 64})
        with pytest.raises(JobError, match="STALE_REVISION"):
            jobs.settle(binding, boundary.adapter)
    assert jobs.reserve(_binding("second"), expires_at=boundary.now + 20).envelope["state"] == "RUNNING"
    assert boundary.peer.methods.count("turn/start") == 1


@pytest.fixture(scope="module")
def native_inventory():
    from inventory import compile_inventory

    return compile_inventory(Path(__file__).resolve().parents[1])


@pytest.fixture
def scoped_job(tmp_path, monkeypatch, native_inventory):
    from test_web_codex_carrier import Boundary

    boundary = Boundary(tmp_path, native_inventory, monkeypatch)
    launch = boundary.launch
    binding = NativeJobBinding(**{name: launch[name] for name in (
        "tenant", "caller", "project", "engagement", "job", "revision", "invocation_sha256", "object",
    )}, invocation=boundary.invocation)
    jobs = NativeJobs(LocalState(tmp_path / "daemon", governed_jobs=True), max_concurrent=1,
                      clock=lambda: boundary.now)
    reservation = jobs.reserve(binding, expires_at=launch["deadline"])
    jobs.bind_launch(binding, launch)

    @contextmanager
    def held():
        with jobs.hold(binding) as guarded:
            yield guarded.carrier_lease()

    boundary.adapter = boundary.make(read_job=lambda: jobs.get(binding).carrier_lease(), hold_job=held,
                                     lease_token=reservation.lease_token)
    return boundary, jobs, binding


def test_settle_replays_verified_no_dispatch_without_a_provider(scoped_job, monkeypatch):
    from test_web_codex_carrier import CodexLaunchContext, native

    boundary, jobs, binding = scoped_job
    call = boundary.peer.call

    def fail_this_thread(method, params, deadline, observe=None):
        if method == "thread/start":
            raise native.CarrierError("App Server disconnected")
        return call(method, params, deadline, observe)

    def crash(*args, **kwargs):
        raise RuntimeError("crash after durable no-dispatch receipt")

    monkeypatch.setattr(boundary.peer, "call", fail_this_thread)
    with monkeypatch.context() as patch:
        patch.setattr(boundary.session, "stop", crash)
        with pytest.raises(RuntimeError, match="after durable no-dispatch"):
            boundary.start()
    assert boundary.session.status(boundary.invocation)["state"] == "prepared"
    monkeypatch.setattr(CodexLaunchContext, "peer", lambda *a: pytest.fail("recovery must stay local"))
    result = jobs.settle(binding, boundary.adapter)
    proof = result.settlement["no_dispatch"]
    assert proof == boundary.adapter.confirmed_no_dispatch(boundary.handle)
    assert proof["reason"] == "provider-unavailable"
    assert result.envelope["state"] == boundary.session.status(boundary.invocation)["state"].upper() == "CANCELLED"
    assert result.settlement["capture"] is None
    assert jobs.settle(binding, boundary.adapter) == result
    assert jobs.reserve(_binding("second"), expires_at=boundary.now + 20)
    assert "turn/start" not in boundary.peer.methods


def test_abandon_preflights_no_model_and_recovers_its_durable_stop_intent(scoped_job, monkeypatch):
    from test_web_codex_carrier import CodexLaunchContext, native

    boundary, jobs, binding = scoped_job
    boundary.peer.account_error = native.CarrierDeadline("service unavailable before intent")
    with pytest.raises(CarrierError, match="NATIVE_PROVIDER_UNAVAILABLE"):
        boundary.start()
    assert not boundary.adapter._intent.exists()
    assert boundary.adapter.confirmed_no_dispatch(boundary.handle) is None
    with pytest.raises(JobError, match="JOB_PENDING"):
        jobs.settle(binding, boundary.adapter)

    def crash(*args, **kwargs):
        raise RuntimeError("crash after explicit abandonment intent")

    monkeypatch.setattr(CodexLaunchContext, "peer", lambda *a: pytest.fail("abandonment must stay local"))
    with monkeypatch.context() as patch:
        patch.setattr(native, "_record_no_dispatch", crash)
        with pytest.raises(RuntimeError, match="after explicit abandonment"):
            jobs.abandon(binding, boundary.adapter)
    assert jobs.get(binding).envelope["reconcile_required"]
    assert boundary.adapter._intent.is_file()
    assert not boundary.adapter._receipt.exists()
    assert jobs.get(binding).settlement is None

    result = jobs.settle(binding, boundary.adapter)
    assert result.settlement["no_dispatch"]["reason"] == "permission-ended"
    assert result.envelope["state"] == "CANCELLED"
    assert jobs.abandon(binding, boundary.adapter) == result
    assert jobs.reserve(_binding("second"), expires_at=boundary.now + 20)
    assert "turn/start" not in boundary.peer.methods


@pytest.mark.parametrize("receipt_stage", [None, "sending"])
def test_abandon_preserves_indeterminate_dispatch_intent(scoped_job, monkeypatch, receipt_stage):
    boundary, jobs, binding = scoped_job

    def crash(*args, **kwargs):
        raise RuntimeError("launch intent committed")

    if receipt_stage is None:
        monkeypatch.setattr(boundary.adapter, "_drive", crash)
        with pytest.raises(RuntimeError, match="launch intent committed"):
            boundary.start()
    else:
        boundary.peer.interrupt = "after_send"
        assert boundary.start()["outcome"] == "unresolved"
        row = boundary.adapter._record(boundary.handle)
        assert boundary.adapter._native_receipt(row)["stage"] == receipt_stage
    with pytest.raises(JobError, match="JOB_PENDING"):
        jobs.abandon(binding, boundary.adapter)
    assert jobs.get(binding).envelope["reconcile_required"]
    assert jobs.get(binding).settlement is None
    assert boundary.adapter.confirmed_no_dispatch(boundary.handle) is None
    assert boundary.peer.methods.count("turn/start") == int(receipt_stage == "sending")
    with pytest.raises(JobError, match="JOB_PENDING"):
        jobs.reserve(_binding("second"), expires_at=boundary.now + 20)


def test_native_base_abandonment_binds_local_stop_to_the_original_invocation(scoped_job):
    """A pinned but unstarted job yields a durable stop without provider exposure."""
    boundary, jobs, binding = scoped_job
    proof = NativeCarrierBase.abandon_unstarted(
        boundary.adapter, boundary.launch, fence=lambda: jobs.fence(binding).carrier_lease())
    assert proof["handle"] == boundary.handle
    assert proof["launch_sha256"] == document_digest("launch", boundary.launch)
    assert proof["reason"] == "permission-ended"
    _, physical = boundary.session._invocation(binding.invocation)
    assert physical["state"] == "cancelled"
    assert physical["capture_blob_id"]
    assert boundary.adapter.confirmed_no_dispatch(boundary.handle) == proof
    assert boundary.peer.methods == []


def test_abandon_requires_current_cancellation_authority_before_fencing(scoped_job):
    boundary, jobs, binding = scoped_job
    boundary.witness = lambda facts: facts["actor"].update(operations=[])

    def unexpected_fence():
        pytest.fail("unauthorized cancellation cannot fence the daemon lease")

    with pytest.raises(CarrierError):
        boundary.adapter.abandon_unstarted(boundary.launch, fence=unexpected_fence)
    with pytest.raises(CarrierError):
        jobs.abandon(binding, boundary.adapter)
    assert jobs.get(binding).envelope["state"] == "RUNNING"
    assert not boundary.adapter._intent.exists()


def test_abandon_durably_fences_while_native_driver_is_busy(scoped_job):
    from test_web_codex_carrier import native

    boundary, jobs, binding = scoped_job
    with native._driver_lock(boundary.adapter._directory):
        with pytest.raises(JobError, match="JOB_PENDING") as pending:
            jobs.abandon(binding, boundary.adapter)
        assert pending.value.reason == "NATIVE_DRIVER_BUSY"
        assert jobs.get(binding).envelope["reconcile_required"]
        assert jobs.get(binding).settlement is None
        assert not boundary.adapter._intent.exists()
    assert jobs.abandon(binding, boundary.adapter).envelope["state"] == "CANCELLED"


def test_settle_rejects_no_dispatch_receipt_that_disagrees_with_fabric(scoped_job):
    from test_web_codex_carrier import native

    boundary, jobs, binding = scoped_job
    original = boundary.adapter.abandon_unstarted(boundary.launch, fence=lambda: jobs.fence(binding).carrier_lease())
    assert original is not None
    row = boundary.adapter._record(boundary.handle)
    receipt = boundary.adapter._native_receipt(row)
    receipt["capture"]["reason"] = "deadline"
    native._save(boundary.adapter._receipt, receipt)
    with pytest.raises(CarrierError, match="NATIVE_CARRIER_INTEGRITY"):
        jobs.settle(binding, boundary.adapter)
    assert jobs.get(binding).settlement is None
    with pytest.raises(JobError, match="JOB_PENDING"):
        jobs.reserve(_binding("second"), expires_at=boundary.now + 20)
