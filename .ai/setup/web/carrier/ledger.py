# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Durable accounting for an optional metered carrier in a trusted local service."""

from contextlib import closing, contextmanager
from dataclasses import astuple, dataclass
import json
import os
from pathlib import Path
import sqlite3
import stat

from .budget import (
    BudgetPolicy, LedgerError, Pricing, _MAX_MONEY, _closed, _digest, _encode,
    _identifier, _integer, _pin, _token_count,
)

_APPLICATION_ID = 0x4A414942
_VERSION = 1
_SECONDS_PER_DAY = 86_400
_MAX_LAUNCH_LEASE = 300
_OBSERVATION = "jai-carrier-usage-observation/1"
_OBSERVATION_FIELDS = {
    "schema_version", "id", "sequence", "kind", "usage", "billed_micros", "evidence_sha256",
}
_USAGE_KINDS = {"progress", "final", "billing"}
_UNRESOLVED = {"unknown", "rate-limited", "credit-exhausted", "cancel-pending", "unavailable"}
_SCHEMA = (
    """CREATE TABLE account (
        tenant TEXT NOT NULL, provider TEXT NOT NULL, project TEXT NOT NULL,
        policy_sha256 TEXT NOT NULL, stop_reason TEXT, retry_at INTEGER NOT NULL DEFAULT 0,
        PRIMARY KEY (tenant, provider, project)
    ) STRICT""",
    """CREATE TABLE attempt (
        id TEXT PRIMARY KEY, tenant TEXT NOT NULL, provider TEXT NOT NULL, project TEXT NOT NULL,
        caller TEXT NOT NULL, carrier TEXT NOT NULL, engagement TEXT NOT NULL, job TEXT NOT NULL,
        attempt INTEGER NOT NULL, model TEXT NOT NULL, workload TEXT NOT NULL,
        input_sha256 TEXT NOT NULL, invocation_sha256 TEXT NOT NULL, policy TEXT NOT NULL, pricing TEXT NOT NULL,
        limits TEXT NOT NULL, estimated_tokens INTEGER NOT NULL, reserved_micros INTEGER NOT NULL,
        deadline INTEGER NOT NULL, expires_at INTEGER NOT NULL, created_at INTEGER NOT NULL,
        utc_day INTEGER NOT NULL, state TEXT NOT NULL CHECK(state IN ('reserved','pending','settled','released')),
        intent_at INTEGER, intent_expires_at INTEGER, closed_at INTEGER, condition TEXT,
        usage TEXT, estimated_micros INTEGER, billed_micros INTEGER, sequence INTEGER,
        breach INTEGER NOT NULL DEFAULT 0, UNIQUE (tenant, engagement, invocation_sha256),
        FOREIGN KEY (tenant, provider, project) REFERENCES account(tenant, provider, project)
    ) STRICT""",
    """CREATE INDEX attempt_day ON attempt(tenant,provider,project,utc_day)""",
    """CREATE INDEX attempt_active ON attempt(tenant,provider,project,state,utc_day)""",
    """CREATE INDEX attempt_engagement ON attempt(tenant,provider,project,engagement,caller,carrier,job)""",
    """CREATE TABLE observation (
        tenant TEXT NOT NULL, provider TEXT NOT NULL, project TEXT NOT NULL,
        id TEXT NOT NULL, attempt_id TEXT NOT NULL REFERENCES attempt(id), document TEXT NOT NULL,
        PRIMARY KEY (tenant, provider, project, id)
    ) STRICT""",
    """CREATE TABLE account_reconciliation (
        tenant TEXT NOT NULL, provider TEXT NOT NULL, project TEXT NOT NULL,
        evidence_sha256 TEXT NOT NULL, occurred_at INTEGER NOT NULL,
        previous_stop TEXT NOT NULL, PRIMARY KEY (tenant, provider, project, evidence_sha256),
        FOREIGN KEY (tenant, provider, project) REFERENCES account(tenant, provider, project)
    ) STRICT""",
)
_ACCOUNT = "tenant=? AND provider=? AND project=?"


@dataclass(frozen=True)
class Attempt:
    """Scoped identity for a single explicit launch attempt.

    Identifiers are opaque case-sensitive ASCII strings. Attempt numbering begins at one.
    Caller means the already authenticated and authorized subject. This record
    alone grants no permission. The ledger rejects invalid values on access.
    """

    tenant: str
    caller: str
    project: str
    carrier: str
    engagement: str
    job: str
    attempt: int

    @property
    def sha256(self) -> str:
        """Return the domain-separated attempt identity or raise LedgerError on invalid fields."""
        if (not all(_identifier(value) for value in astuple(self)[:-1])
                or not _integer(self.attempt, minimum=1)):
            raise LedgerError("INVALID_ATTEMPT")
        return _pin("jai-carrier-attempt/1:" + _encode(astuple(self)))


def _identity(key, input_sha256):
    if type(key) is not Attempt or not _digest(input_sha256):
        raise LedgerError("INVALID_ATTEMPT")
    return key.sha256


def _safe_file(root):
    root = Path(root).absolute()
    if root.resolve() != root:
        raise LedgerError("INVALID_LEDGER_DIRECTORY")
    root.mkdir(exist_ok=True, mode=0o700)
    directory = root.lstat()
    if not stat.S_ISDIR(directory.st_mode) or directory.st_uid != os.getuid() or directory.st_mode & 0o077:
        raise LedgerError("INVALID_LEDGER_DIRECTORY")
    path = root / "carrier-budget.sqlite3"
    fd = os.open(path, os.O_RDONLY | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        actual = os.fstat(fd)
        if (not stat.S_ISREG(actual.st_mode) or actual.st_nlink != 1
                or actual.st_uid != os.getuid() or actual.st_mode & 0o077):
            raise LedgerError("INVALID_LEDGER_FILE")
    finally:
        os.close(fd)
    return path


def _snapshot(row, now):
    state = dict(row)
    for field in ("policy", "pricing", "limits", "usage"):
        if state[field] is not None:
            state[field] = json.loads(state[field])
    state["breach"] = bool(state["breach"])
    state["charged_for_admission_micros"] = _charged(state)
    if state["state"] == "reserved":
        ready = now < state["expires_at"] and state["utc_day"] == now // _SECONDS_PER_DAY
        state["next_action"] = "claim-intent" if ready else "cancel-before-intent"
    elif state["state"] == "pending":
        state["next_action"] = "reconcile" if now >= state["intent_expires_at"] else "observe"
    else:
        state["next_action"] = "none"
    return state


def _charged(row):
    actual = max(row["estimated_micros"] or 0, row["billed_micros"] or 0)
    return max(row["reserved_micros"], actual) if row["state"] in {"reserved", "pending"} else actual


def _lookup(db, identity, input_sha256):
    row = db.execute("SELECT * FROM attempt WHERE id=?", (identity,)).fetchone()
    if row and row["input_sha256"] != input_sha256:
        raise LedgerError("IDEMPOTENCY_CONFLICT")
    return row


def _account(row):
    return row["tenant"], row["provider"], row["project"]


def _admit(db, account, now):
    row = db.execute("SELECT * FROM account WHERE " + _ACCOUNT, account).fetchone()
    if row and row["stop_reason"]:
        raise LedgerError(row["stop_reason"])
    if row and row["retry_at"] > now:
        raise LedgerError("PROVIDER_BACKOFF")
    return row


def _cap_usage(db, row, *, for_admission):
    account = _account(row)
    amounts = "state,reserved_micros,estimated_micros,billed_micros"
    day_scope = "utc_day<>?" if for_admission else "utc_day<?"
    day = db.execute(
        f"SELECT {amounts} FROM attempt WHERE {_ACCOUNT} AND utc_day=? UNION ALL "
        f"SELECT {amounts} FROM attempt WHERE {_ACCOUNT} AND state IN ('reserved','pending') AND {day_scope}",
        (*account, row["utc_day"], *account, row["utc_day"]),
    ).fetchall()
    engagement = db.execute(
        f"SELECT {amounts},caller,carrier,job FROM attempt WHERE {_ACCOUNT} AND engagement=?",
        (*account, row["engagement"]),
    ).fetchall()
    job = [entry for entry in engagement if (entry["caller"], entry["carrier"], entry["job"])
           == (row["caller"], row["carrier"], row["job"])]
    return (sum(map(_charged, job)), sum(map(_charged, engagement)), sum(map(_charged, day)),
            sum(entry["state"] in {"reserved", "pending"} for entry in day))


def _limit(policy, sums, incremental):
    for used, cap, code in zip(sums[:3], ("max_job_micros", "max_engagement_micros", "max_day_micros"),
                               ("JOB_CAP", "ENGAGEMENT_CAP", "DAY_CAP"), strict=True):
        if used + incremental > policy[cap]:
            return code
    return None


def _observe_shape(observation):
    if (not _closed(observation, _OBSERVATION_FIELDS) or observation["schema_version"] != _OBSERVATION
            or not _identifier(observation["id"]) or not _integer(observation["sequence"], minimum=1)
            or not _digest(observation["evidence_sha256"]) or type(observation["kind"]) is not str):
        raise LedgerError("INVALID_OBSERVATION")
    kind, usage, billed = observation["kind"], observation["usage"], observation["billed_micros"]
    if kind == "no-effect" or (kind in _UNRESOLVED and usage is None):
        if usage is not None or billed is not None:
            raise LedgerError("INVALID_OBSERVATION")
    elif (kind not in (_USAGE_KINDS | _UNRESOLVED) or type(usage) is not dict
          or (billed is not None and not _integer(billed, maximum=_MAX_MONEY))
          or (kind == "billing" and billed is None)):
        raise LedgerError("INVALID_OBSERVATION")


class Ledger:
    """Keep local reservations, intent and usage in one single-writer SQLite store.

    Root and its parents stay under trusted local service control. Use one
    ledger for all budget consumers of the configured provider projects. All
    methods are synchronous, require trusted service inputs and never contact
    providers. SQLite exceptions leave transaction outcomes to a fresh read.
    """

    def __init__(self, root: Path, *, clock):
        """Open a private root on a local locking filesystem and bind the UTC-second clock.

        Invalid directories, incompatible databases and SQLite failures raise.
        """
        self._file = _safe_file(root)
        self._clock = clock
        with self._transaction(write=True) as db:
            application = db.execute("PRAGMA application_id").fetchone()[0]
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if (application, version) == (0, 0) and not db.execute("SELECT 1 FROM sqlite_schema").fetchone():
                for statement in _SCHEMA:
                    db.execute(statement)
                db.execute(f"PRAGMA application_id={_APPLICATION_ID}")
                db.execute(f"PRAGMA user_version={_VERSION}")
            elif (application, version) != (_APPLICATION_ID, _VERSION):
                raise LedgerError("INCOMPATIBLE_LEDGER")

    @contextmanager
    def _transaction(self, *, write):
        with closing(sqlite3.connect(self._file.as_uri() + "?mode=rw", uri=True, timeout=5,
                                      isolation_level=None)) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys=ON")
            db.execute("PRAGMA trusted_schema=OFF")
            db.execute("PRAGMA synchronous=FULL")
            if not write:
                db.execute("PRAGMA query_only=ON")
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            with db:
                yield db

    def _now(self):
        now = self._clock()
        if not _integer(now):
            raise LedgerError("INVALID_CLOCK")
        return now

    def status(self, key: Attempt, *, input_sha256: str) -> dict | None:
        """Return a detached record for the exact identity and immutable input digest.

        `key` is the full attempt scope, and `input_sha256` binds the launch payload.
        Return None if unrecorded. Invalid or conflicting keys raise LedgerError.
        An expired intent remains pending and retains its full charge for admission.
        """
        identity = _identity(key, input_sha256)
        with self._transaction(write=False) as db:
            row = _lookup(db, identity, input_sha256)
            return _snapshot(row, self._now()) if row else None

    def reserve(self, key: Attempt, *, input_sha256: str, invocation_sha256: str, provider: str,
                model: str, workload: str, deadline: int, limits: dict, policy: BudgetPolicy | None,
                pricing: Pricing | None, authorize=None) -> dict:
        """Atomically reserve a bounded USD estimate, or replay the exact stored reservation.

        `key` is the attempt scope and `input_sha256` pins the launch payload.
        `invocation_sha256` pins one exact tenant/engagement issuance across
        job aliases and all callers, projects and carriers.
        `provider`, `model`, `workload`, epoch-second `deadline` and disjoint unit
        `limits` must match the supplied trusted `policy` and `pricing`.
        An optional `authorize` callback must return True over the row. Callback
        failures roll back. LedgerError reports disabled, stale, quota, replay
        or route violations. Duplicate admission occupies the original slot only.
        """
        identity = _identity(key, input_sha256)
        if not _digest(invocation_sha256):
            raise LedgerError("INVALID_INVOCATION")
        if policy is None or pricing is None:
            raise LedgerError("API_DISABLED")
        if type(policy) is not BudgetPolicy or type(pricing) is not Pricing:
            raise LedgerError("INVALID_BUDGET")
        policy = BudgetPolicy.from_dict(policy.document())
        config = policy.document()
        quote = Pricing.from_dict(pricing.document())
        price = quote.document()
        if not config["enabled"]:
            raise LedgerError("API_DISABLED")
        account = (key.tenant, provider, key.project)
        if ((config["tenant"], config["provider"], config["project"]) != account
                or (price["provider"], price["model"], price["workload"]) != (provider, model, workload)):
            raise LedgerError("MAPPING_MISMATCH")
        cost = quote.cost(limits)
        units = _token_count(limits)
        if (not _integer(deadline, minimum=1) or not units or units > config["max_tokens"]
                or not limits["output_tokens"] or ("request" in limits and limits["request"] < 1)):
            raise LedgerError("USAGE_LIMIT")
        with self._transaction(write=True) as db:
            now = self._now()
            existing = _lookup(db, identity, input_sha256)
            if existing is not None:
                saved = _snapshot(existing, now)
                if (saved["policy"], saved["pricing"], saved["deadline"], saved["limits"],
                        saved["invocation_sha256"]) != (config, price, deadline, limits, invocation_sha256):
                    raise LedgerError("IDEMPOTENCY_CONFLICT")
                if authorize is not None and authorize(saved) is not True:
                    raise LedgerError("RESERVATION_DENIED")
                return saved
            expires_at = min(deadline, config["expires_at"], price["expires_at"])
            if (not price["effective_at"] <= now < expires_at or deadline != expires_at
                    or deadline - now > config["max_seconds"]):
                raise LedgerError("STALE_OR_UNBOUNDED")
            account_state = _admit(db, account, now)
            if account_state is not None and account_state["policy_sha256"] != policy.sha256:
                raise LedgerError("BUDGET_POLICY_MISMATCH")
            self._retry(db, key, config, provider, model, workload, now)
            if db.execute("SELECT 1 FROM attempt WHERE tenant=? AND engagement=? AND invocation_sha256=?",
                          (key.tenant, key.engagement, invocation_sha256)).fetchone():
                raise LedgerError("INVOCATION_ALREADY_RESERVED")
            candidate = {
                "id": identity, "tenant": key.tenant, "provider": provider, "project": key.project,
                "caller": key.caller, "carrier": key.carrier, "engagement": key.engagement,
                "job": key.job, "attempt": key.attempt, "model": model, "workload": workload,
                "input_sha256": input_sha256, "invocation_sha256": invocation_sha256,
                "policy": _encode(config), "pricing": _encode(price),
                "limits": _encode(limits), "estimated_tokens": units, "reserved_micros": cost,
                "deadline": deadline, "expires_at": expires_at, "created_at": now,
                "utc_day": now // _SECONDS_PER_DAY, "state": "reserved",
            }
            sums = _cap_usage(db, candidate, for_admission=True)
            if cap := _limit(config, sums, cost):
                raise LedgerError(cap)
            if sums[3] >= config["max_slots"]:
                raise LedgerError("SLOT_CAP")
            if account_state is None:
                db.execute("INSERT INTO account(tenant,provider,project,policy_sha256) VALUES (?,?,?,?)",
                           (*account, policy.sha256))
            db.execute(f"INSERT INTO attempt({','.join(candidate)}) VALUES ({','.join('?' for _ in candidate)})",
                       tuple(candidate.values()))
            saved = _snapshot(_lookup(db, identity, input_sha256), now)
            if authorize is not None and authorize(saved) is not True:
                raise LedgerError("RESERVATION_DENIED")
            return saved

    @staticmethod
    def _retry(db, key, policy, provider, model, workload, now):
        if key.attempt > policy["max_attempts"]:
            raise LedgerError("ATTEMPT_CAP")
        if key.attempt == 1:
            return
        previous = Attempt(key.tenant, key.caller, key.project, key.carrier, key.engagement, key.job,
                           key.attempt - 1)
        row = db.execute("SELECT * FROM attempt WHERE id=?", (previous.sha256,)).fetchone()
        if (not row or row["state"] != "released"
                or (row["provider"], row["model"], row["workload"]) != (provider, model, workload)):
            raise LedgerError("RETRY_NOT_PROVEN_SAFE")
        if now < row["closed_at"] + policy["backoff_seconds"]:
            raise LedgerError("RETRY_BACKOFF")

    def intent(self, key: Attempt, *, input_sha256: str, authorize, lease_until: int | None = None) -> bool:
        """Claim a dispatch intent exactly once after fresh trusted authorization.

        `key` and `input_sha256` bind the persisted reservation. The `authorize`
        callback receives it under the writer lock and must return True.
        `lease_until` is an optional bounded UTC-second reconciliation marker
        clamped to the reservation's UTC day. Expiry never
        permits a duplicate effect or an automatic refund. Return False for
        an already-claimed or closed reservation. Rejections raise LedgerError.
        """
        identity = _identity(key, input_sha256)
        with self._transaction(write=True) as db:
            row = _lookup(db, identity, input_sha256)
            if row is None:
                raise LedgerError("RESERVATION_REQUIRED")
            if row["state"] != "reserved":
                return False
            now = self._now()
            _admit(db, _account(row), now)
            expires = row["expires_at"]
            if now >= expires or row["utc_day"] != now // _SECONDS_PER_DAY:
                raise LedgerError("STALE_RESERVATION")
            lease_request = min(now + 30, expires) if lease_until is None else lease_until
            if (not _integer(lease_request, minimum=now + 1, maximum=min(expires, now + _MAX_LAUNCH_LEASE))
                    or not callable(authorize) or authorize(_snapshot(row, now)) is not True):
                raise LedgerError("INTENT_DENIED")
            lease = min(lease_request, (row["utc_day"] + 1) * _SECONDS_PER_DAY)
            claimed_at = self._now()
            if not now <= claimed_at < lease or claimed_at // _SECONDS_PER_DAY != row["utc_day"]:
                raise LedgerError("STALE_RESERVATION")
            db.execute("UPDATE attempt SET state='pending',intent_at=?,intent_expires_at=? WHERE id=?",
                       (claimed_at, lease, identity))
            return True

    def dispatch_cutoff(self, key: Attempt, *, input_sha256: str) -> int:
        """Check committed account conditions for the winner immediately before dispatch.

        `key` and `input_sha256` bind the exact won intent. Return its exclusive UTC
        cutoff. Expiry, account holds, backoff and an already observed or missing
        intent raise LedgerError. This read supplies no new intent or retry right.
        The provider side effect occurs outside the database transaction.
        """
        identity = _identity(key, input_sha256)
        with self._transaction(write=False) as db:
            row = _lookup(db, identity, input_sha256)
            if row is None or row["state"] != "pending" or row["sequence"] is not None:
                raise LedgerError("PENDING_INTENT_REQUIRED")
            now = self._now()
            cutoff = row["intent_expires_at"]
            if not row["intent_at"] <= now < cutoff or now // _SECONDS_PER_DAY != row["utc_day"]:
                raise LedgerError("STALE_INTENT")
            _admit(db, _account(row), now)
            return cutoff

    def cancel_before_intent(self, key: Attempt, *, input_sha256: str) -> bool:
        """Release only a matching reservation whose dispatch intent cannot have won.

        `key` and `input_sha256` bind the persisted reservation. The writer lock
        makes this local proof and the pending transition mutually
        exclusive. Return False for missing or non-reserved attempts. Invalid or
        conflicting keys raise LedgerError.
        """
        identity = _identity(key, input_sha256)
        with self._transaction(write=True) as db:
            row = _lookup(db, identity, input_sha256)
            if row is None or row["state"] != "reserved":
                return False
            db.execute("UPDATE attempt SET state='released',closed_at=?,condition='local-no-intent' WHERE id=?",
                       (self._now(), identity))
            return True

    def observe(self, key: Attempt, *, input_sha256: str, observation: dict) -> dict:
        """Apply one trusted scope-bound cumulative carrier observation atomically.

        `key` and `input_sha256` bind the recorded attempt. The caller verifies
        the `observation` provider provenance and, for no-effect evidence,
        that no pending or delayed invocation can take effect. Only exact
        duplicate observation IDs replay. New sequence numbers must increase.
        A terminal final usage releases unused reservation. Subsequent billing
        can add known billed cost without altering the recorded usage estimate.
        Missing terminal usage retains the entire pending reservation.
        """
        identity = _identity(key, input_sha256)
        _observe_shape(observation)
        canonical = _encode(observation)
        with self._transaction(write=True) as db:
            row = _lookup(db, identity, input_sha256)
            if row is None:
                raise LedgerError("RESERVATION_REQUIRED")
            now = self._now()
            account = _account(row)
            previous = db.execute("SELECT * FROM observation WHERE " + _ACCOUNT + " AND id=?",
                                  (*account, observation["id"])).fetchone()
            if previous is not None:
                if (previous["attempt_id"], previous["document"]) != (identity, canonical):
                    raise LedgerError("OBSERVATION_CONFLICT")
                return _snapshot(row, now)
            kind = observation["kind"]
            if (row["state"] not in {"pending", "settled"} or
                    (row["state"] == "settled") != (kind == "billing")):
                raise LedgerError("OBSERVATION_NOT_APPLICABLE")
            if row["sequence"] is not None and observation["sequence"] <= row["sequence"]:
                raise LedgerError("STALE_OBSERVATION")
            saved = _snapshot(row, now)
            self._apply_observation(db, saved, observation, now)
            db.execute("INSERT INTO observation VALUES (?,?,?,?,?,?)",
                       (*account, observation["id"], identity, canonical))
            return _snapshot(_lookup(db, identity, input_sha256), now)

    @staticmethod
    def _apply_observation(db, row, observation, now):
        kind = observation["kind"]
        state, usage = row["state"], row["usage"]
        billed, estimated = row["billed_micros"], row["estimated_micros"]
        observed_billed = observation["billed_micros"]
        overshoot = False
        if observation["usage"] is not None:
            reported = observation["usage"]
            estimated = Pricing.from_dict(row["pricing"]).cost(reported)
            if (usage is not None and any(reported[unit] < count for unit, count in usage.items())
                    or kind == "billing" and reported != usage
                    or billed is not None and observed_billed is not None and observed_billed < billed):
                raise LedgerError("NON_MONOTONIC_USAGE")
            usage = reported
            billed = observed_billed if observed_billed is not None else billed
            overshoot = (max(estimated, billed or 0) > row["reserved_micros"]
                         or any(usage[unit] > limit for unit, limit in row["limits"].items()))
            if kind == "final":
                state = "settled"
        elif kind == "no-effect":
            if any((usage or {}).values()) or billed:
                raise LedgerError("USAGE_ALREADY_OBSERVED")
            state = "released"
        closed = now if row["state"] == "pending" and state in {"settled", "released"} else row["closed_at"]
        db.execute(
            "UPDATE attempt SET state=?,closed_at=?,condition=?,usage=?,estimated_micros=?,billed_micros=?,"
            "sequence=?,breach=? WHERE id=?",
            (state, closed, kind, _encode(usage) if usage is not None else None, estimated, billed,
             observation["sequence"], row["breach"] or overshoot, row["id"]),
        )
        account = _account(row)
        # Cumulative usage within the hold cannot increase exposure until after
        # unused funds have been released. Only late billing needs the cap query.
        breach = overshoot or (kind == "billing" and max(estimated, billed) > _charged(row)
                               and _limit(row["policy"], _cap_usage(db, row, for_admission=False), 0))
        if breach:
            db.execute("UPDATE attempt SET breach=1 WHERE id=?", (row["id"],))
            db.execute("UPDATE account SET stop_reason=CASE WHEN stop_reason IN "
                       "('CREDIT_EXHAUSTED','BUDGET_BREACH_AND_CREDIT_EXHAUSTED') "
                       "THEN 'BUDGET_BREACH_AND_CREDIT_EXHAUSTED' ELSE 'BUDGET_BREACH' END WHERE "
                       + _ACCOUNT, account)
        if kind == "credit-exhausted":
            db.execute("UPDATE account SET stop_reason=CASE WHEN stop_reason IN "
                       "('BUDGET_BREACH','BUDGET_BREACH_AND_CREDIT_EXHAUSTED') "
                       "THEN 'BUDGET_BREACH_AND_CREDIT_EXHAUSTED' ELSE 'CREDIT_EXHAUSTED' END WHERE "
                       + _ACCOUNT, account)
        if kind in {"rate-limited", "unavailable"}:
            db.execute("UPDATE account SET retry_at=MAX(retry_at,?) WHERE " + _ACCOUNT,
                       (now + row["policy"]["backoff_seconds"], *account))

    def reconcile_account(self, *, tenant: str, provider: str, project: str,
                          evidence_sha256: str, authorize) -> bool:
        """Clear a blocked project after committed attempts are resolved and explicit verification.

        `tenant`, `provider` and `project` identify the account. The `authorize`
        callback receives the stop reason and `evidence_sha256` and must return
        True. It is responsible for scope,
        authenticity and current authority. The digest is single-use per
        account. No usage, caps, history, account funds or retries are changed.
        Return False for an unblocked account or an exact already-consumed
        proof. Rejections raise LedgerError. carrier supplies no release authority.
        """
        account = (tenant, provider, project)
        if not all(map(_identifier, account)) or not _digest(evidence_sha256):
            raise LedgerError("INVALID_RECONCILIATION")
        with self._transaction(write=True) as db:
            prior = db.execute("SELECT 1 FROM account_reconciliation WHERE " + _ACCOUNT
                               + " AND evidence_sha256=?", (*account, evidence_sha256)).fetchone()
            current = db.execute("SELECT stop_reason FROM account WHERE " + _ACCOUNT, account).fetchone()
            if prior or current is None or current["stop_reason"] is None:
                return False
            pending = db.execute("SELECT 1 FROM attempt WHERE " + _ACCOUNT + " AND state='pending'",
                                 account).fetchone()
            reason = current["stop_reason"]
            if pending or not callable(authorize) or authorize(reason, evidence_sha256) is not True:
                raise LedgerError("RECONCILIATION_DENIED")
            db.execute("INSERT INTO account_reconciliation VALUES (?,?,?,?,?,?)",
                       (*account, evidence_sha256, self._now(), reason))
            db.execute("UPDATE account SET stop_reason=NULL WHERE " + _ACCOUNT, account)
            return True
