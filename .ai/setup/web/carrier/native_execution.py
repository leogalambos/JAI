# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Coordinate one enrolled native execution using the existing daemon and Fabric."""

from contextlib import contextmanager
from hashlib import sha256

from assurance.profiles import OPERATIONS
from daemon.jobs import JobError
from daemon.service import Principal

from .native_base import _invocation_digest
from .registry import CARRIERS as NATIVE_CARRIERS
from .contracts import CarrierError, document_digest, job_handle
from .native_jobs import NativeJob, NativeJobBinding, NativeJobs
from .service import IssuedLaunch

def _eligible(session, state, physical, *, claimed=False):
    member, = physical["members"]
    context = state.resolve(member["context"], "context")
    run = session._run(member["context"], state)
    if physical["state"] not in {"issued", "prepared", "running"} and not (
            physical["state"] == "uncertain" and claimed):
        raise JobError("STALE_REVISION", "NATIVE_INVOCATION_NOT_ISSUED")
    try:
        run._current_on(state, member["context"], issued=state.run_states[context["run_id"]] == "issued")
    except ValueError as error:
        raise JobError("FORBIDDEN", "NATIVE_EXECUTION_CONTEXT_NOT_CURRENT") from error


class NativeExecution:
    """Run exact server-issued work behind a trusted host admission boundary.

    This synchronous coordinator belongs in a bounded service worker. It does
    not register transport operations or issue new Fabric assignments. Workflow
    planning, independent review, human decisions and release stay in Fabric.
    """

    def __init__(self, jobs: NativeJobs, *, inventory, launch_context, session_for,
                 max_tokens, max_reworks, authorize_job, request_for, assurance_for,
                 clock, limits=None, workflow_admission=None, execution_provider="codex", api_accounting=None):
        """Bind one operator-selected native route and trusted policy callbacks.

        Args:
            jobs: Opted-in daemon reservations shared by service workers.
            inventory: Canonical inventory consumed by the carrier authorizer.
            launch_context: Pinned native client, account, interface and workspace.
            session_for: Resolve an exact enrolled Fabric session from its job binding.
            max_tokens: Observed token ceiling for a worker turn.
            max_reworks: Host-selected rework ceiling.
            authorize_job: Return True on current authorization for the job operation before any mutation.
            request_for: Build assurance request from the binding, operation and stored launch pin.
            assurance_for: Resolve fresh assurance facts without taking the daemon writer lock.
            clock: Trusted integral UTC clock shared with job policy.
            limits: Optional host-selected physical execution ceilings.
            workflow_admission: Exact independently approved governed deployment for managed serving.
            execution_provider: Provider selected by trusted deployment configuration.
            api_accounting: Optional explicit API monetary reservation service.
        """
        if type(execution_provider) is not str or execution_provider not in NATIVE_CARRIERS:
            raise CarrierError("INVALID_NATIVE_EXECUTION_PROVIDER")
        self._provider = execution_provider
        self._adapter = NATIVE_CARRIERS[execution_provider]
        if type(launch_context) is not self._adapter.context_type:
            raise CarrierError("INVALID_NATIVE_LAUNCH_CONTEXT")
        if api_accounting is not None and self._adapter.kind != "api":
            raise CarrierError("API_ACCOUNTING_REQUIRES_API_CARRIER")
        self._jobs = jobs
        self._session_for = session_for
        self._authorize_job = authorize_job
        self._clock = clock
        self._request_for = request_for
        self._assurance_for = assurance_for
        self._workflow_admission = workflow_admission
        self._carrier_options = dict(inventory=inventory, launch_context=launch_context, max_tokens=max_tokens,
                                     max_reworks=max_reworks, clock=clock, limits=limits, api_accounting=api_accounting)

    def _admit(self, operation, binding):
        if (self._workflow_admission is not None and not self._workflow_admission.current(self._clock())
                or self._authorize_job(operation, binding) is not True):
            raise JobError("FORBIDDEN", "NATIVE_ENROLLMENT_DENIED")

    def enroll(self, session, invocation, *, tenant, caller, engagement, project, deadline):
        """Issue a stable opaque server job for an existing native singleton.

        Args:
            session: Exact already enrolled native session obtained by the host.
            invocation: Existing Fabric-issued physical invocation identity.
            tenant: Enrolled service tenant.
            caller: Enrolled operator subject.
            engagement: Opaque service engagement identity.
            project: Trusted native project identity.
            deadline: Original exclusive UTC job deadline.
        Returns:
            Original reservation on exact retry, otherwise a new durable job.
        Raises:
            JobError: Invalid native invocation, scope, authorization or capacity.
        """
        state, physical = session._invocation(invocation)
        if physical["provider"] != self._provider:
            raise JobError("INVALID_INPUT", "NATIVE_EXECUTION_PROVIDER_MISMATCH")
        if len(physical["members"]) != 1:
            raise JobError("INVALID_INPUT", "NATIVE_SINGLETON_REQUIRED")
        pin = _invocation_digest(physical)
        identity = sha256((engagement + ":" + pin).encode()).hexdigest()[:32]
        binding = NativeJobBinding(tenant, caller, project, engagement, identity, pin, invocation, pin,
                                   physical["members"][0]["assignment"]["version_id"])
        self._admit("jai_dispatch", binding)
        resolved = self._session_for(binding)
        if resolved.locator != session.locator:
            raise JobError("FORBIDDEN", "NATIVE_SESSION_SCOPE_MISMATCH")
        try:
            self._jobs.get(binding)
        except JobError as error:
            if error.code != "NOT_FOUND":
                raise
        else:
            return self._jobs.reserve(binding, expires_at=deadline)
        if (physical["state"] not in {"issued", "prepared"} or deadline * 1000 > physical["deadline_ms"]):
            raise JobError("STALE_REVISION", "NATIVE_INVOCATION_NOT_ISSUED")
        _eligible(session, state, physical)
        return self._jobs.reserve(binding, expires_at=deadline)

    def _carrier(self, job):
        binding = job.binding
        session = self._session_for(binding)

        def read_job():
            return self._jobs.get(binding).carrier_lease()

        @contextmanager
        def hold_job():
            with self._jobs.hold(binding) as guarded:
                yield guarded.carrier_lease()

        def issued_launch():
            launch = self._jobs.get(binding).launch
            if launch is None:
                raise JobError("STALE_REVISION", "NATIVE_LAUNCH_NOT_PINNED")
            return launch

        def request(operation):
            return self._request_for(binding, operation, document_digest("launch", issued_launch()))

        eligibility_head = None

        def resolve(assurance_request):
            nonlocal eligibility_head
            if self._adapter.kind == "api":
                # Recovery can perform a separately authorized provider cancel
                # while observing the original job. Recheck that exact operation.
                try:
                    self._admit(assurance_request["operation"], binding)
                except JobError as error:
                    raise CarrierError(error.reason) from None
            launch = issued_launch()
            if self._workflow_admission is not None and assurance_request["operation"] == "jai_dispatch":
                state, physical = session._invocation(binding.invocation)
                if eligibility_head != state.head:
                    # The exact pre-process claim belongs to the active scoped
                    # carrier. Generic uncertain work never gains dispatch rights.
                    claimed = (physical["state"] == "uncertain" and
                               carrier.admission_claim(physical, job_handle(launch)))
                    _eligible(session, state, physical, claimed=claimed)
                    eligibility_head = state.head
            pin = document_digest("launch", launch)
            facts = self._assurance_for(binding, assurance_request)
            return IssuedLaunch(pin, facts, self._workflow_admission)

        carrier = self._adapter(session=session, invocation=binding.invocation, read_job=read_job, hold_job=hold_job,
                               lease_token=job.lease_token, expires_at=job.lease_expires,
                               resolve=resolve, request=request, **self._carrier_options)
        if (carrier.invocation_sha256() != binding.invocation_sha256
                or job.launch is not None and job.launch["carrier"] != carrier.carrier_id):
            raise JobError("INTEGRITY_FAILURE", "NATIVE_INVOCATION_BINDING_MISMATCH")
        return session, carrier

    def _project(self, binding, carrier):
        try:
            return self._jobs.settle(binding, carrier)
        except JobError as error:
            if error.code != "JOB_PENDING":
                raise
            job = self._jobs.get(binding)
            if job.launch is not None and carrier.requires_reconciliation(job_handle(job.launch)):
                # Durable uncertainty fences future admission while preserving the original capacity slot.
                return self._jobs.fence(binding)
            return job

    def dispatch(self, binding: NativeJobBinding, *, deadline: int) -> NativeJob:
        """Reserve capacity, pin the issued launch and drive its exact attempt.

        Job-level authorization precedes preparation and the carrier evaluates
        full launch authorization before the effect. A transport interruption
        leaves the original durable job and native intent available for recovery.

        Args:
            binding: Exact server-enrolled invocation and job identity.
            deadline: Exclusive UTC-second cutoff for this lease and launch.
        Returns:
            Current job, including any result projected from verified native evidence.
        Raises:
            JobError or CarrierError: Authorization, enrollment or carrier operation fails.
        """
        self._admit("jai_dispatch", binding)
        job = self._jobs.reserve(binding, expires_at=deadline)
        if job.settlement is not None:
            return job
        session, carrier = self._carrier(job)
        if job.launch is None:
            launch, prompt = carrier.prepare_launch(object_id=binding.object, deadline=deadline)
            self._jobs.bind_launch(binding, launch)
        else:
            launch = job.launch
            prompt = carrier.prepared_prompt()
        try:
            carrier.launch(job_handle(launch), launch, prompt, permit_until=deadline)
        except CarrierError as error:
            if error.code == "NATIVE_PROVIDER_UNAVAILABLE":
                current = self._project(binding, carrier)
                if current.settlement is not None:
                    return current
            raise
        return self._project(binding, carrier)

    def status(self, binding: NativeJobBinding) -> NativeJob:
        """Return the durable job projection after current scoped read authorization.

        Args:
            binding: Exact enrolled invocation and authorized job identity.
        """
        self._admit("jai_job_status", binding)
        return self._jobs.get(binding)

    def invoke_enrolled(self, principal: Principal, operation: str, engagement: str, payload: dict) -> dict:
        """Serve the closed governed job operations for a verified principal.

        Args:
            principal: Trusted, current operator grants from the admitted ingress.
            operation: Exact governed dispatch, status or cancellation name.
            engagement: Requested service engagement.
            payload: Opaque issued job ID and exact server revision.
        Returns:
            A redacted job state with a capture digest only after native admission.
        Raises:
            JobError or CarrierError: Input, enrollment or current native policy rejects the operation.
        """
        methods = {"jai_dispatch": self.dispatch, "jai_job_status": self.status, "jai_cancel_job": self.cancel}
        if operation not in methods or type(payload) is not dict or set(payload) != {"job_id", "revision"}:
            raise JobError("INVALID_INPUT")
        if (type(principal) is not Principal or principal.kind != "operator"
                or operation not in principal.operations or OPERATIONS[operation].scope not in principal.scopes):
            raise JobError("FORBIDDEN", "NATIVE_TOOL_GRANT_REQUIRED")
        reserved = self._jobs.enrolled(principal.tenant, principal.subject, engagement, payload["job_id"])
        if reserved.binding.revision != payload["revision"]:
            raise JobError("STALE_REVISION", "NATIVE_JOB_REVISION_MISMATCH")
        options = {"deadline": reserved.lease_expires} if operation == "jai_dispatch" else {}
        job = methods[operation](reserved.binding, **options)
        capture = (job.settlement or {}).get("capture")
        return {"job_id": job.binding.job, "state": job.envelope["state"],
                "reconciliation_required": job.envelope["reconcile_required"],
                "capture_sha256": capture["result_sha256"] if capture else None}

    def reconcile(self, binding: NativeJobBinding) -> NativeJob:
        """Observe and project the original attempt without dispatching a replacement.

        Expired work without a launch intent can be stopped locally with current
        cancellation authority and a verified native no-dispatch fact, including
        a launch pinned before its provider preflight could complete.

        Args:
            binding: Exact enrolled invocation and authorized job identity.
        """
        job = self.status(binding)
        if job.settlement is not None:
            return job
        if job.launch is None:
            if self._clock() < job.lease_expires:
                return job
            self._admit("jai_cancel_job", binding)
            _, carrier = self._carrier(job)
            job = self._jobs.settle_unbound(binding, carrier, expired_only=True)
            if job.settlement is not None or job.launch is None:
                return job
        _, carrier = self._carrier(job)
        projected = self._project(binding, carrier)
        if projected.settlement is not None:
            return projected
        handle = job_handle(job.launch)
        if self._clock() >= job.lease_expires and carrier._record(handle) is None:
            self._admit("jai_cancel_job", binding)
            try:
                # The carrier rechecks intent and prior receipts under its
                # driver lock, so a concurrent exposure cannot release capacity.
                return self._jobs.abandon(binding, carrier)
            except JobError as error:
                if error.code != "JOB_PENDING":
                    raise
                return self._jobs.get(binding)
        carrier.reconcile(handle)
        return self._project(binding, carrier)

    def cancel(self, binding: NativeJobBinding) -> NativeJob:
        """Fence the exact job and record cancellation for the next reconciliation.

        Args:
            binding: Exact enrolled invocation and authorized job identity.
        """
        self._admit("jai_cancel_job", binding)
        job = self._jobs.get(binding)
        if job.settlement is not None:
            return job
        if job.launch is None:
            _, carrier = self._carrier(job)
            job = self._jobs.settle_unbound(binding, carrier, expired_only=False)
            if job.settlement is not None or job.launch is None:
                return job
        _, carrier = self._carrier(job)
        try:
            return self._jobs.abandon(binding, carrier)
        except JobError as error:
            if error.code != "JOB_PENDING":
                raise
            carrier.cancel(job_handle(job.launch))
            return self._project(binding, carrier)
