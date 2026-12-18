# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Private daemon job enrollment over Fabric-issued native invocations."""

from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
import json
import re
import time
from uuid import uuid4

from daemon.jobs import MAX_LEASE_SECONDS, JobError, new_job, project_native_terminal, transition, validate_job
from daemon.store import LocalState
from ir import encode

from .codex import CodexCarrier, JobLease
from .claude import ClaudeCarrier
from .openai_api import OpenAICarrier
from .anthropic_api import AnthropicCarrier
from .contracts import CarrierError, document_digest, job_handle, validate


_LEASE_FIELDS = ("tenant", "caller", "project", "engagement", "job", "revision")
_LAUNCH_FIELDS = (*_LEASE_FIELDS, "invocation_sha256", "object")
_HEX = re.compile(r"[a-f0-9]{64}")
_TOKEN = re.compile(r"[a-f0-9]{32}")
_CAPACITY_MAX = 64


@dataclass(frozen=True)
class NativeJobBinding:
    """Immutable job scope resolved by the host from an issued native invocation.

    The invocation ID permits the host to reopen the exact native session.
    Its digest is unique across this daemon's enrollments, including aliases.
    The object and revision are the exact inputs to current assurance evaluation.
    """

    tenant: str
    caller: str
    project: str
    engagement: str
    job: str
    revision: str
    invocation: str
    invocation_sha256: str
    object: str

    def __post_init__(self):
        """Reject unsafe or unbounded identifiers in host enrollment."""
        values = asdict(self)
        if (any(type(value) is not str or not 1 <= len(value) <= 256 or not value.isprintable()
                for value in values.values())
                or not _HEX.fullmatch(self.revision) or not _HEX.fullmatch(self.invocation_sha256)):
            raise JobError("INVALID_INPUT", "INVALID_NATIVE_JOB_BINDING")


@dataclass(frozen=True)
class NativeJob:
    """Private reservation snapshot for an already authorized host operation.

    The original lease token remains private and stable after fencing so the
    host can recreate the exact carrier for reconciliation. The envelope alone
    determines whether the lease can still admit effects.
    """

    binding: NativeJobBinding
    envelope: dict = field(repr=False)
    lease_token: str = field(repr=False)
    lease_expires: int
    launch: dict | None = field(repr=False)
    settlement: dict | None = field(repr=False)

    def carrier_lease(self) -> JobLease:
        """Return the scoped lease projection used by the native carriers."""
        return JobLease(**{key: getattr(self.binding, key) for key in _LEASE_FIELDS}, state=self.envelope.copy())


def _text(value):
    return encode(value).decode()


def _decode(row):
    try:
        binding = NativeJobBinding(**json.loads(row["binding"]))
        envelope = validate_job(json.loads(row["envelope"]))
        launch = None if row["launch"] is None else json.loads(row["launch"])
        settlement = None if row["settlement"] is None else json.loads(row["settlement"])
        if (binding.job != row["id"] or binding.invocation_sha256 != row["invocation_sha256"]
                or not _TOKEN.fullmatch(row["lease_token"])
                or (envelope["state"] == "RUNNING" and (envelope["lease_token"], envelope["lease_expires"])
                    != (row["lease_token"], row["lease_expires"]))):
            raise ValueError
    except (ValueError, TypeError, KeyError) as error:
        raise JobError("INTEGRITY_FAILURE", "NATIVE_JOB_INTEGRITY") from error
    return NativeJob(binding, envelope, row["lease_token"], row["lease_expires"], launch, settlement)


def _find(db, binding):
    row = db.execute("SELECT * FROM governed_job WHERE id = ?", (binding.job,)).fetchone()
    if row is None:
        raise JobError("NOT_FOUND")
    job = _decode(row)
    if job.binding != binding:
        raise JobError("NOT_FOUND")
    return job


def _fenced(job, now):
    envelope = job.envelope
    if envelope["reconcile_required"] or envelope["state"] == "CANCELLED":
        return envelope
    if job.launch is not None:
        return transition(envelope, "uncertain", now=now)
    if now >= job.lease_expires:
        envelope = transition(envelope, "resume", now=now)
    token = job.lease_token if envelope["state"] == "RUNNING" else None
    return transition(envelope, "cancel", now=now, token=token)


@contextmanager
def _recover():
    try:
        yield
    except CarrierError as error:
        if error.code == "NATIVE_DRIVER_BUSY":
            raise JobError("JOB_PENDING", "NATIVE_DRIVER_BUSY") from None
        raise


class NativeJobs:
    """Reserve shared service capacity using the daemon's existing writer lock.

    This host-only adapter assumes a caller has passed current authorization
    and resolved an exact native binding. It never issues or dispatches work.
    Terminal results must come from the trusted carrier after native admission.
    """

    def __init__(self, state: LocalState, *, max_concurrent: int, clock=lambda: int(time.time())):
        """Bind an opted-in store, owner-selected capacity and trusted UTC clock."""
        if not isinstance(state, LocalState) or not state.supports_governed_jobs():
            raise JobError("UNSUPPORTED_CAPABILITY", "GOVERNED_JOB_STORE_REQUIRED")
        if type(max_concurrent) is not int or not 1 <= max_concurrent <= _CAPACITY_MAX or not callable(clock):
            raise JobError("INVALID_INPUT", "INVALID_GOVERNED_JOB_CAPACITY")
        with state.transaction(write=True) as db:
            db.execute("INSERT OR IGNORE INTO governed_capacity VALUES (1, ?)", (max_concurrent,))
            configured = db.execute("SELECT max_concurrent FROM governed_capacity WHERE singleton = 1").fetchone()
            if configured["max_concurrent"] != max_concurrent:
                raise JobError("STALE_REVISION", "GOVERNED_CAPACITY_CHANGED")
        self._state, self._max_concurrent, self._clock = state, max_concurrent, clock

    def reserve(self, binding: NativeJobBinding, *, expires_at: int) -> NativeJob:
        """Commit one service slot and exact lease before making any carrier call.

        An exact retry returns the original job even after the lease expires.
        Changed inputs and aliases are rejected. No time-based release is
        inferred for a job with possible native effects.

        Args:
            binding: Exact server-resolved native invocation and authorization scope.
            expires_at: Exclusive UTC-second cutoff for the original lease.
        """
        if type(binding) is not NativeJobBinding or type(expires_at) is not int:
            raise JobError("INVALID_INPUT", "INVALID_NATIVE_JOB_BINDING")
        with self._state.transaction(write=True) as db:
            row = db.execute("SELECT * FROM governed_job WHERE id = ?", (binding.job,)).fetchone()
            if row is not None:
                job = _decode(row)
                if job.binding != binding or job.lease_expires != expires_at:
                    raise JobError("STALE_REVISION", "NATIVE_JOB_ALREADY_BOUND")
                return job
            bound = db.execute("SELECT 1 FROM governed_job WHERE invocation_sha256 = ?",
                               (binding.invocation_sha256,)).fetchone()
            if bound is not None:
                raise JobError("STALE_REVISION", "NATIVE_INVOCATION_ALREADY_BOUND")
            now = self._clock()
            if not 0 < expires_at - now <= MAX_LEASE_SECONDS:
                raise JobError("INVALID_INPUT", "INVALID_NATIVE_JOB_DEADLINE")
            occupied = db.execute("SELECT count(*) FROM governed_job WHERE settlement IS NULL").fetchone()[0]
            if occupied >= self._max_concurrent:
                raise JobError("JOB_PENDING", "NATIVE_SERVICE_CAPACITY")
            token = uuid4().hex
            state = transition(new_job(), "ready", now=now)
            state = transition(state, "assign", now=now)
            state = transition(state, "start", now=now, token=token, ttl=expires_at - now)
            db.execute("INSERT INTO governed_job VALUES (?, ?, ?, ?, ?, ?, NULL, NULL)",
                       (binding.job, binding.invocation_sha256, _text(asdict(binding)), _text(state), token, expires_at))
            return NativeJob(binding, state, token, expires_at, None, None)

    def get(self, binding: NativeJobBinding) -> NativeJob:
        """Read an exact scoped job, including the private recovery token.

        Args:
            binding: Exact enrolled invocation and authorized job identity.
        """
        with self._state.transaction(write=False) as db:
            return _find(db, binding)

    def enrolled(self, tenant: str, caller: str, engagement: str, job_id: str) -> NativeJob:
        """Find a reserved job owned by the exact actor and engagement.

        Args:
            tenant: Tenant from the trusted request principal.
            caller: Subject from the trusted request principal.
            engagement: Requested service engagement.
            job_id: Server-issued opaque job reference.
        Returns:
            The private job projection for a matching enrollment.
        Raises:
            JobError: The enrollment was absent, foreign or corrupt.
        """
        with self._state.transaction(write=False) as db:
            row = db.execute("SELECT * FROM governed_job WHERE id = ?", (job_id,)).fetchone()
            if row is None:
                raise JobError("NOT_FOUND")
            job = _decode(row)
            binding = job.binding
            if (binding.tenant, binding.caller, binding.engagement) != (tenant, caller, engagement):
                raise JobError("NOT_FOUND")
            return job

    @contextmanager
    def hold(self, binding: NativeJobBinding):
        """Keep the job fence stable for a short native admission transaction.

        Args:
            binding: Exact enrolled invocation and authorized job identity.
        """
        with self._state.transaction(write=True) as db:
            yield _find(db, binding)

    def bind_launch(self, binding: NativeJobBinding, launch: dict) -> NativeJob:
        """Pin the exact server-built launch while the original lease is current.

        A pinned document remains readable after fencing or expiry. The host
        must resolve this exact pin, along with current assurance, for dispatch.

        Args:
            binding: Exact enrolled invocation and authorized job identity.
            launch: Closed carrier document built from the issued native context.
        """
        launch = json.loads(_text(validate("launch", launch)))
        if any(launch[key] != getattr(binding, key) for key in _LAUNCH_FIELDS):
            raise JobError("INVALID_INPUT", "NATIVE_JOB_SCOPE_MISMATCH")
        with self._state.transaction(write=True) as db:
            job = _find(db, binding)
            if job.launch is not None:
                if job.launch != launch:
                    raise JobError("STALE_REVISION", "NATIVE_LAUNCH_ALREADY_BOUND")
                return job
            now = self._clock()
            if (job.envelope["state"] != "RUNNING"
                    or not job.envelope["heartbeat_at"] <= now < launch["deadline"] <= job.lease_expires):
                raise JobError("STALE_REVISION", "NATIVE_JOB_LEASE_STALE")
            db.execute("UPDATE governed_job SET launch = ? WHERE id = ?", (_text(launch), binding.job))
            return _find(db, binding)

    def fence(self, binding: NativeJobBinding, *, only_unbound: bool = False) -> NativeJob:
        """Revoke native admission and release only a provably unbound job.

        A job with a pinned launch remains in the capacity count until exact
        trusted evidence settles it. No provider operation runs under this lock.

        Args:
            binding: Exact enrolled invocation and authorized job identity.
            only_unbound: Return the current job unchanged if a launch became
                pinned. The caller must then resolve carrier cancellation authority.
        """
        if type(only_unbound) is not bool:
            raise JobError("INVALID_INPUT", "INVALID_NATIVE_JOB_FENCE")
        with self._state.transaction(write=True) as db:
            job = _find(db, binding)
            if (job.settlement is not None or job.envelope["reconcile_required"]
                    or (only_unbound and job.launch is not None)):
                return job
            envelope = _fenced(job, self._clock())
            settlement = _text({"observation": None, "capture": None}) if job.launch is None else None
            db.execute("UPDATE governed_job SET envelope = ?, settlement = ? WHERE id = ?",
                       (_text(envelope), settlement, binding.job))
            return _find(db, binding)

    def settle(self, binding: NativeJobBinding, carrier: CodexCarrier | ClaudeCarrier | OpenAICarrier | AnthropicCarrier) -> NativeJob:
        """Read exact terminal evidence from the native carrier and release capacity.

        Carrier observation and capture reads and local no-dispatch recovery run
        outside the job writer lock.
        Missing or unresolved evidence retains capacity. Successful results
        require the carrier's validated native capture reference.
        Replaying the same output returns the original projection; conflicting
        output fails closed. The native journal owns stops and captured results.

        Args:
            binding: Exact enrolled invocation and authorized job identity.
            carrier: Enrolled carrier whose resolver can authorize scoped reads.
        """
        job = self._bound_job(binding, carrier)
        handle = job_handle(job.launch)
        with _recover():
            proof = carrier.confirmed_no_dispatch(handle)
        if proof is not None:
            carrier.record_accounting(job.launch, no_dispatch=proof)
            return self._settle_no_dispatch(job, proof)
        observation = carrier.status(handle)
        carrier.record_accounting(job.launch, observation)
        if observation is None or observation["outcome"] in {"running", "unresolved"}:
            raise JobError("JOB_PENDING", "NATIVE_OBSERVATION_PENDING")
        observation = json.loads(_text(validate("observation", observation)))
        capture = carrier.capture(handle) if observation["outcome"] == "completed" else None
        if capture is not None:
            capture = json.loads(_text(validate("capture", capture)))
        outcome = observation["outcome"]
        if (observation["provenance"] != "provider-observed" or observation["billed_micros"] is not None
                or outcome not in {"completed", "failed", "cancelled"} or (outcome == "completed") != (capture is not None)
                or (capture is not None and (capture["provenance"] != "provider-native-reference"
                    or capture["observation_id"] != observation["id"] or any(
                        capture[key] != observation[key] for key in ("handle", "launch_sha256", "evidence_sha256"))))):
            raise JobError("INTEGRITY_FAILURE", "NATIVE_OBSERVATION_MISMATCH")
        settlement = {"observation": observation, "capture": capture}
        return self._project(job, settlement, outcome, observation)

    def settle_unbound(self, binding: NativeJobBinding, carrier: CodexCarrier | ClaudeCarrier | OpenAICarrier | AnthropicCarrier, *, expired_only: bool) -> NativeJob:
        """Settle an unbound reservation only after verifying its exact local stop.

        The caller must hold current cancellation authorization. A provider
        intent, a prior receipt or a concurrently pinned launch preserves the
        reservation. A crash after the Fabric stop can replay that same stop.

        Args:
            binding: Exact server-enrolled job and invocation.
            carrier: Scoped native carrier for that invocation.
            expired_only: Leave an active reservation alone during expiry recovery.
        Returns:
            The current job, with a terminal projection when no dispatch is proved.
        """
        if type(carrier) not in (CodexCarrier, ClaudeCarrier, OpenAICarrier, AnthropicCarrier) or carrier.invocation_sha256() != binding.invocation_sha256:
            raise JobError("INTEGRITY_FAILURE", "NATIVE_OBSERVATION_MISMATCH")
        with _recover(), carrier.unbound_recovery() as confirm:
            # Keep the launch pin stable until Fabric's exact stop is committed.
            with self._state.transaction(write=True) as db:
                job = _find(db, binding)
                if (job.settlement is not None or job.launch is not None
                        or (expired_only and self._clock() < job.lease_expires)):
                    return job
                proof = confirm()
                if proof is None:
                    if not job.envelope["reconcile_required"]:
                        envelope = transition(job.envelope, "uncertain", now=self._clock())
                        db.execute("UPDATE governed_job SET envelope = ? WHERE id = ?", (_text(envelope), binding.job))
                    return _find(db, binding)
                settlement = {"observation": None, "capture": None, "no_dispatch": proof}
                envelope = project_native_terminal(job.envelope, "cancelled")
                db.execute("UPDATE governed_job SET envelope = ?, settlement = ? WHERE id = ?",
                           (_text(envelope), _text(settlement), binding.job))
                return _find(db, binding)

    def abandon(self, binding: NativeJobBinding, carrier: CodexCarrier | ClaudeCarrier | OpenAICarrier | AnthropicCarrier) -> NativeJob:
        """Fence exact leased work and settle positively confirmed non-dispatch.

        The carrier checks current cancellation authority before the fence.
        A pinned job whose ordinary launch may have started remains pending
        for exact recovery. This operation never starts a provider peer.

        Args:
            binding: Exact enrolled invocation and authorized job identity.
            carrier: Enrolled carrier with current scoped cancellation authority.
        """
        job = self._bound_job(binding, carrier)
        with _recover():
            proof = carrier.abandon_unstarted(job.launch, fence=lambda: self.fence(binding).carrier_lease())
        if proof is None:
            raise JobError("JOB_PENDING", "NATIVE_OBSERVATION_PENDING")
        carrier.record_accounting(job.launch, no_dispatch=proof)
        return self._settle_no_dispatch(job, proof)

    def _bound_job(self, binding, carrier):
        job = self.get(binding)
        if (type(carrier) not in (CodexCarrier, ClaudeCarrier, OpenAICarrier, AnthropicCarrier) or job.launch is None
                or job.launch["carrier"] != carrier.carrier_id
                or carrier.invocation_sha256() != binding.invocation_sha256):
            raise JobError("INTEGRITY_FAILURE", "NATIVE_OBSERVATION_MISMATCH")
        return job

    def _settle_no_dispatch(self, job, proof):
        settlement = {"observation": None, "capture": None, "no_dispatch": proof}
        return self._project(job, settlement, "cancelled", proof)

    def _project(self, job, settlement, outcome, evidence):
        binding = job.binding
        with self._state.transaction(write=True) as db:
            current = _find(db, binding)
            if (current.launch != job.launch or evidence["handle"] != job_handle(job.launch)
                    or evidence["launch_sha256"] != document_digest("launch", job.launch)):
                raise JobError("INTEGRITY_FAILURE", "NATIVE_OBSERVATION_MISMATCH")
            if current.settlement is not None:
                if current.settlement != settlement:
                    raise JobError("STALE_REVISION", "NATIVE_RESULT_ALREADY_PROJECTED")
                return current
            envelope = project_native_terminal(current.envelope, outcome)
            db.execute("UPDATE governed_job SET envelope = ?, settlement = ? WHERE id = ?",
                       (_text(envelope), _text(settlement), binding.job))
            return _find(db, binding)
