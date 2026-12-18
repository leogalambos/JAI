# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Local deterministic draft-check job envelope and lease transitions."""

import re

MAX_LEASE_SECONDS = 300

_TOKEN = re.compile(r"[a-f0-9]{32}")
_TERMINAL = frozenset({"CANCELLED", "DENIED", "FAILED", "COMPLETED"})
_STATES = _TERMINAL | {
    "CREATED", "READY", "ASSIGNED", "RUNNING", "RESULT_VALIDATED", "REVIEW", "HANDOFF", "BLOCKED_AUTHORITY",
}
_DIRECT_TRANSITIONS = {
    ("CREATED", "ready"): "READY",
    ("READY", "assign"): "ASSIGNED",
    ("READY", "validate-draft"): "RESULT_VALIDATED",
    ("RESULT_VALIDATED", "review"): "REVIEW",
    ("RESULT_VALIDATED", "handoff"): "HANDOFF",
    ("REVIEW", "handoff"): "HANDOFF",
    ("HANDOFF", "complete"): "COMPLETED",
    ("REVIEW", "block_authority"): "BLOCKED_AUTHORITY",
    ("HANDOFF", "block_authority"): "BLOCKED_AUTHORITY",
    ("BLOCKED_AUTHORITY", "deny"): "DENIED",
}
_ACTIONS = frozenset(action for _, action in _DIRECT_TRANSITIONS) | {
    "start", "heartbeat", "validate", "fail", "cancel", "resume", "uncertain",
}
_NATIVE_TERMINAL = {"completed": "RESULT_VALIDATED", "failed": "FAILED", "cancelled": "CANCELLED"}


class JobError(ValueError):
    """Report a stable transition failure with no caller or worker details."""

    def __init__(self, code: str, reason: str | None = None):
        """Bind the service error code and optional more specific redacted reason."""
        self.code = code
        self.reason = reason or code
        super().__init__(code)


def new_job() -> dict:
    """Return a fresh local job envelope before any assignment or lease."""
    return {"state": "CREATED", "lease_token": None, "lease_expires": None,
            "heartbeat_at": None, "reconcile_required": False}


def _token(value):
    return isinstance(value, str) and _TOKEN.fullmatch(value) is not None


def _clock(value):
    return type(value) is int and value >= 0


def validate_job(job: dict) -> dict:
    """Return a persisted envelope after checking its state and lease invariants.

    Args:
        job: Decoded local job envelope.
    Returns:
        The validated dictionary, without modification.
    Raises:
        JobError: Missing, malformed or inconsistent persisted fields.
    """
    if (type(job) is not dict or set(job) != set(new_job()) or type(job["state"]) is not str
            or job["state"] not in _STATES or type(job["reconcile_required"]) is not bool):
        raise JobError("INTEGRITY_FAILURE", "JOB_STATE_INTEGRITY")
    if job["state"] == "RUNNING":
        if (not _token(job["lease_token"]) or not _clock(job["heartbeat_at"])
                or not _clock(job["lease_expires"])
                or not 0 < job["lease_expires"] - job["heartbeat_at"] <= MAX_LEASE_SECONDS):
            raise JobError("INTEGRITY_FAILURE", "JOB_STATE_INTEGRITY")
    elif any(job[key] is not None for key in ("lease_token", "lease_expires", "heartbeat_at")):
        raise JobError("INTEGRITY_FAILURE", "JOB_STATE_INTEGRITY")
    if job["reconcile_required"] and job["state"] != "ASSIGNED":
        raise JobError("INTEGRITY_FAILURE", "JOB_STATE_INTEGRITY")
    return job


def _next(job, state):
    return new_job() | {"state": state, "reconcile_required": job["reconcile_required"]}


def _require_lease(job, token, now):
    if token != job["lease_token"] or not job["heartbeat_at"] <= now < job["lease_expires"]:
        raise JobError("STALE_REVISION", "JOB_LEASE_STALE")


def project_native_terminal(job: dict, outcome: str) -> dict:
    """Project a terminal fact the trusted host already verified in Fabric.

    Args:
        job: Exact persisted native reservation envelope in a writer transaction.
        outcome: Terminal outcome from the bound native carrier observation.
    Returns:
        A settled job envelope with the lease and reconciliation fence cleared.
        An already admitted Fabric result may be projected after local expiry.
    Raises:
        JobError: Invalid state, unreserved job or unsupported outcome.
    """
    validate_job(job)
    if job["state"] != "RUNNING" and not job["reconcile_required"]:
        raise JobError("STALE_REVISION", "NATIVE_JOB_NOT_RESERVED")
    if type(outcome) is not str or outcome not in _NATIVE_TERMINAL:
        raise JobError("INVALID_INPUT", "INVALID_NATIVE_TERMINAL_OUTCOME")
    return new_job() | {"state": _NATIVE_TERMINAL[outcome]}


def transition(job: dict, action: str, *, now: int, token: str | None = None, ttl: int = 30) -> dict:
    """Compute one local deterministic job transition without mutating its input.

    Args:
        job: Persisted envelope read within the caller's CAS transaction.
        action: Exact job command selected by the authorized service.
        now: Trusted epoch seconds from the service clock.
        token: Server-issued opaque worker lease for acquisition and fenced updates.
        ttl: Lease duration in seconds for start and heartbeat.
    Returns:
        Fresh envelope to persist atomically. Cancellation fences prior leases.
        Expiry permits a fresh deterministic check only for known local work.
    Raises:
        JobError: Invalid input, envelope corruption, authority or reconciliation
            block, invalid transition or stale worker lease.
    """
    validate_job(job)
    if (type(action) is not str or action not in _ACTIONS or not _clock(now)
            or type(ttl) is not int or not 0 < ttl <= MAX_LEASE_SECONDS):
        raise JobError("INVALID_INPUT")
    if job["reconcile_required"]:
        raise JobError("INTEGRITY_FAILURE", "JOB_RECONCILIATION_REQUIRED")

    state = job["state"]
    if action == "resume":
        if state == "BLOCKED_AUTHORITY":
            raise JobError("BLOCKED_AUTHORITY")
        if state == "READY":
            return job.copy()
        if state in {"ASSIGNED", "RUNNING"}:
            if state == "RUNNING" and now < job["lease_expires"]:
                raise JobError("JOB_PENDING")
            return _next(job, "READY")
    if action == "uncertain" and state in {"ASSIGNED", "RUNNING"}:
        return _next(job, "ASSIGNED") | {"reconcile_required": True}
    if action == "cancel" and state not in _TERMINAL:
        if state == "RUNNING":
            _require_lease(job, token, now)
        elif token is not None:
            raise JobError("STALE_REVISION", "JOB_LEASE_STALE")
        return _next(job, "CANCELLED")

    if action == "start" and state == "ASSIGNED":
        if not _token(token):
            raise JobError("INVALID_INPUT")
        return job | {"state": "RUNNING", "lease_token": token,
                      "lease_expires": now + ttl, "heartbeat_at": now}
    if action in {"heartbeat", "validate", "fail"} and state == "RUNNING":
        _require_lease(job, token, now)
        if action == "heartbeat":
            return job | {"lease_expires": now + ttl, "heartbeat_at": now}
        return _next(job, "RESULT_VALIDATED" if action == "validate" else "FAILED")

    next_state = _DIRECT_TRANSITIONS.get((state, action))
    if next_state is not None:
        return _next(job, next_state)
    raise JobError("UNSUPPORTED_CAPABILITY")
