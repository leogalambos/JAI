# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Transport-independent draft service and authorized native read boundary."""

from __future__ import annotations

import base64
from copy import deepcopy
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import sqlite3
import time
from typing import Callable, TypedDict
from uuid import uuid4

from jsonschema import Draft202012Validator
from referencing import Registry, Resource

from assurance.contracts import capability_report, evaluate
from assurance.profiles import OPERATIONS
import ir

from .jobs import JobError, new_job, transition, validate_job
from .material import MAX_ARTIFACT_BASE64, validate_artifact
from .native import NativeBridge, NativeViewError
from .store import LocalState

_SCHEMA = json.loads(Path(__file__).with_name("service.schema.json").read_bytes())
_REGISTRY = Registry().with_resource(_SCHEMA["$id"], Resource.from_contents(_SCHEMA))
_REQUEST = Draft202012Validator({"$ref": _SCHEMA["$id"] + "#/$defs/request"}, registry=_REGISTRY)
_RESPONSE = Draft202012Validator({"$ref": _SCHEMA["$id"] + "#/$defs/response"}, registry=_REGISTRY)
_MAX_REQUEST_BYTES = MAX_ARTIFACT_BASE64 + 15_472
_DRAFT_PAGE_SIZE = 25
_DRAFT_CHUNK_CHARS = 4096
_MUTATIONS = frozenset({"jai_create_engagement", "jai_submit_result", "jai_resume", "jai_import_evidence"})
_READS = frozenset({"jai_capabilities", "jai_get_contract", "jai_list_workflows", "jai_get_status",
                    "jai_get_draft", "jai_verify", "jai_get_artifact"})
_CATALOG = frozenset({"jai_capabilities", "jai_get_contract", "jai_list_workflows"})
_ERRORS = {
    "UNAUTHENTICATED": "Authentication is required.",
    "FORBIDDEN": "The requested operation is unavailable to this caller.",
    "NOT_FOUND": "The requested resource is unavailable.",
    "STALE_REVISION": "The requested revision is no longer current.",
    "INVALID_INPUT": "The request does not match the operation contract.",
    "UNSUPPORTED_CAPABILITY": "The requested capability is unavailable.",
    "BLOCKED_AUTHORITY": "The operation is blocked by an authority boundary.",
    "JOB_PENDING": "The operation cannot proceed against the current job or lock state.",
    "INTEGRITY_FAILURE": "The current inputs or stored state could not be verified.",
    "BUDGET_EXCEEDED": "The requested operation exceeds the available budget.",
}


class ResponseError(TypedDict):
    """Redacted service error with a stable action or rejection reason."""

    code: str
    reason: str
    message: str
    retryable: bool


class ArtifactReference(TypedDict):
    """Immutable identity, integrity and quarantine metadata for a staged artifact."""

    artifact_id: str
    sha256: str
    bytes: int
    media_type: str
    classification: str
    imported_at: int
    status: str
    provenance: str


class Response(TypedDict):
    """JSON result with an assurance profile, correlation ID and optional typed error."""

    status: str
    revision: int | None
    assurance_profile: str | None
    data: dict | None
    evidence_refs: list[ArtifactReference]
    next_actions: list[str]
    correlation_id: str
    error: ResponseError | None


@dataclass(frozen=True)
class Principal:
    """Trusted authenticator output with the authorized namespace and grants."""

    tenant: str
    subject: str
    kind: str
    scopes: frozenset[str]
    operations: frozenset[str]


@dataclass(frozen=True)
class AuthorizationTarget:
    """Server-resolved identity and operation presented to the trusted policy adapter."""

    operation: str
    engagement: str
    object_id: str
    revision: int | str | None
    source_sha256: str
    policy_sha256: str
    request_sha256: str | None = None


class _Rejected(Exception):
    def __init__(self, code, reason, *, retryable=False):
        self.code, self.reason, self.retryable = code, reason, retryable


def _canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _response(profile, correlation, *, revision=None, data=None, evidence=(), actions=(), error=None):
    return Response(status="error" if error else "ok", revision=revision, assurance_profile=profile,
                    data=data, evidence_refs=list(evidence), next_actions=list(actions),
                    correlation_id=correlation, error=error)


def _missing():
    return _Rejected("NOT_FOUND", "RESOURCE_UNAVAILABLE")


def _job_state(row):
    try:
        state = json.loads(row["state"])
    except (ValueError, TypeError, RecursionError):
        raise _Rejected("INTEGRITY_FAILURE", "JOB_STATE_INTEGRITY") from None
    return validate_job(state)


def _draft_job(row):
    state = _job_state(row)
    return {"job_id": row["id"], "state": state["state"], "draft_sha256": row["digest"],
            "lease_expires": state["lease_expires"], "reconciliation_required": state["reconcile_required"]}


class Service:
    """Execute closed v1 requests with a trusted host authenticator and assurance policy facts."""

    def __init__(self, state: LocalState, inventory_bytes: bytes, manifest_bytes: bytes, *,
                 source_sha256: str, authenticate: Callable[[object], Principal | None],
                 assurance_context: Callable[[Principal, AuthorizationTarget], dict],
                 native: NativeBridge | None = None, clock: Callable[[], int] = lambda: int(time.time()),
                 fault: Callable[[str], None] | None = None, read_probe_until: int | None = None,
                 workflow_probe_until: int | None = None, workflow_admission=None):
        """Bind the runtime to owned state and an exact compiled input projection.

        Args:
            state: Private local envelope persistence.
            inventory_bytes: Canonical inventory consumed through the canonical inventory reader.
            manifest_bytes: canonical inventory v1 digest envelope.
            source_sha256: Expected current source digest pinned by the trusted bootstrap.
            authenticate: Validate an opaque transport session and resolve current principal grants.
            assurance_context: Resolve current assurance context and object policy from trusted local facts.
            native: Optional read-only native bridge with enrollment specified by the operator.
            clock: Trusted UTC wall clock returning integral seconds.
            fault: Optional trusted test seam at the local transaction boundaries.
            read_probe_until: Exclusive deadline for trusted synthetic W00-M B-read fixture reads.
            workflow_probe_until: Exclusive deadline for an operator-enrolled disposable workflow fixture.
            workflow_admission: Optional verified in-process deployment admission from the managed listener.
        Raises:
            ValueError: Incompatible, malformed or stale inventory.
        """
        if read_probe_until is not None and native is not None:
            raise ValueError("feasibility cannot use native bridges")
        self._state = state
        self._inventory = ir.load(inventory_bytes, manifest_bytes)
        self._source = self._inventory["package"]["source_sha256"]
        if self._source != source_sha256:
            raise ValueError("inventory differs from the current source pin")
        self._policy = self._inventory["sources"][".ai/runtime/policy.json"]["sha256"]
        self._authenticate = authenticate
        self._context = assurance_context
        self._native = native
        self._clock = clock
        self._fault = fault
        self._read_probe_until = read_probe_until
        self._workflow_probe_until = workflow_probe_until
        self._workflow_admission = workflow_admission


    @property
    def policy_sha256(self) -> str:
        """Return the immutable policy digest from this service's validated inventory."""
        return self._policy

    def execute(self, session: object, request: dict) -> Response:
        """Authorize and execute one closed request or return a redacted error.

        Args:
            session: Opaque host authentication handle, separate from request data.
            request: Parsed v1 JSON object. The transport must bound bytes before parsing.
        Returns:
            JSON-compatible service response. Successful exact retries return the stored response.
        Raises:
            Exception: Trusted callbacks and injected process-fault simulations may fail.
        """
        correlation = uuid4().hex
        profile = None
        try:
            principal = self._authenticate(session)
            if not isinstance(principal, Principal):
                raise _Rejected("UNAUTHENTICATED", "SESSION_REQUIRED")
            request, fingerprint = self._checked(request)
            profile = request["assurance_profile"]
            operation = request["operation"]
            write = operation in _MUTATIONS and profile == "B0"
            with self._state.transaction(write=write) as db:
                # A session or grant can change while waiting for the writer lock.
                current = self._authenticate(session)
                if (not isinstance(current, Principal)
                        or (current.tenant, current.subject, current.kind)
                        != (principal.tenant, principal.subject, principal.kind)):
                    raise _Rejected("UNAUTHENTICATED", "SESSION_CHANGED")
                principal = current
                response, committed = self._execute(db, principal, request, fingerprint, correlation)
                if not _RESPONSE.is_valid(response):
                    raise _Rejected("INTEGRITY_FAILURE", "RESPONSE_CONTRACT")
                response = deepcopy(response)
            if committed and self._fault:
                self._fault("after_commit")
            return response
        except sqlite3.Error as error:
            busy = (getattr(error, "sqlite_errorcode", 0) & 255) in {sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED}
            rejection = (_Rejected("JOB_PENDING", "STATE_LOCK_BUSY", retryable=True) if busy
                         else _Rejected("INTEGRITY_FAILURE", "STATE_STORAGE_ERROR"))
        except (NativeViewError, JobError, _Rejected) as error:
            rejection = error
        code = rejection.code
        return _response(profile, correlation, error={
            "code": code, "reason": rejection.reason, "message": _ERRORS[code],
            "retryable": getattr(rejection, "retryable", code == "JOB_PENDING"),
        })

    @staticmethod
    def _checked(request):
        try:
            if type(request) is not dict:
                raise ValueError("object required")
            raw = _canonical(request)
            if len(raw) > _MAX_REQUEST_BYTES:
                raise ValueError("request size")
            normalized = json.loads(raw)
            if not _REQUEST.is_valid(normalized):
                raise ValueError("request schema")
            if "expected_revision" in normalized and type(normalized["expected_revision"]) is not int:
                raise ValueError("revision type")
            for field in ("limit", "offset"):
                if field in normalized["payload"] and type(normalized["payload"][field]) is not int:
                    raise ValueError("pagination type")
        except (ValueError, TypeError, RecursionError):
            raise _Rejected("INVALID_INPUT", "REQUEST_SCHEMA") from None
        return normalized, _sha(raw)

    def _execute(self, db, principal, request, fingerprint, correlation):
        operation = request["operation"]
        profile = request["assurance_profile"]
        if operation not in OPERATIONS:
            raise _Rejected("UNSUPPORTED_CAPABILITY", "UNKNOWN_OPERATION")
        engagement = request.get("engagement_id")
        payload = request["payload"]
        row = binding = None
        if engagement is not None:
            row = db.execute(
                "SELECT * FROM engagement WHERE id = ? AND tenant = ? AND subject = ?",
                (engagement, principal.tenant, principal.subject),
            ).fetchone()
            if self._native and row is None:
                binding = self._native.binding(principal.tenant, principal.subject, engagement)
            if row is None and binding is None:
                raise _missing()
        object_id = payload.get("artifact_id") or payload.get("job_id") or engagement
        if operation in _CATALOG:
            object_id = _sha(_canonical([payload.get("kind"), payload.get("id"), operation]))
        revision = row["revision"] if row is not None else (0 if operation == "jai_create_engagement" else None)
        target = AuthorizationTarget(operation, engagement or "catalog", object_id or "new",
                                     revision, self._source, self._policy)
        now = self._clock()
        context = self._authorize(principal, target, request, fingerprint, now, correlation)
        if profile not in {"B-read", "B0"} or operation not in _READS | _MUTATIONS:
            raise _Rejected("UNSUPPORTED_CAPABILITY", "TRANSITION_UNAVAILABLE")
        if binding:
            if payload or operation not in {"jai_get_status", "jai_verify"}:
                raise _Rejected("UNSUPPORTED_CAPABILITY", "NATIVE_TRANSITION_UNAVAILABLE")
            read_native = self._native.status if operation == "jai_get_status" else self._native.verify
            return _response(profile, correlation, data=read_native(binding)), False
        if operation in _READS:
            return self._read(db, request, row, context, now, correlation), False
        if row is not None and row["source_digest"] != self._source:
            raise _Rejected("INTEGRITY_FAILURE", "DRAFT_SOURCE_STALE")
        if (operation == "jai_resume" and payload.get("action", "recover") not in {"recover", "validate"}
                and principal.kind != "service"):
            raise _Rejected("FORBIDDEN", "WORKER_REQUIRED")
        replay_digest = _sha(_canonical([fingerprint, principal.kind, context["scope"]]))
        stored = self._replay(db, principal, request["idempotency_key"], replay_digest)
        new_id = None
        if operation == "jai_create_engagement":
            new_id = uuid4().hex if stored is None else stored["data"]["engagement_id"]
            current = None
            if stored is not None:
                current = db.execute("SELECT revision FROM engagement WHERE id = ? AND tenant = ? AND subject = ?",
                                     (new_id, principal.tenant, principal.subject)).fetchone()
                if current is None:
                    raise _missing()
            created = AuthorizationTarget(operation, new_id, new_id,
                                          current["revision"] if current else 0, self._source, self._policy)
            self._authorize(principal, created, request, fingerprint, now, correlation)
        if stored is not None:
            return stored, False
        if revision != request["expected_revision"]:
            raise _Rejected("STALE_REVISION", "REVISION_MISMATCH")
        if self._fault:
            self._fault("before_effect")
        response = self._mutate(db, principal, request, row, new_id, now, correlation)
        if self._fault:
            self._fault("after_effect")
        raw = _canonical(response)
        db.execute("INSERT INTO replay VALUES (?, ?, ?, ?, ?, ?)",
                   (principal.tenant, principal.subject, request["idempotency_key"],
                    replay_digest, raw.decode(), _sha(raw)))
        db.execute("INSERT INTO audit VALUES (?, ?, ?, ?, ?)",
                   (correlation, operation, response["data"]["engagement_id"], response["revision"], now))
        return response, True

    def _authorize(self, principal, target, request, fingerprint, now, correlation):
        context = self._context(principal, target)
        if not isinstance(context, dict) or not isinstance(context.get("scope"), dict):
            if target.engagement != "catalog":
                raise _missing()
            raise _Rejected("FORBIDDEN", "POLICY_CONTEXT_UNAVAILABLE")
        if (context["scope"].get("source") != target.source_sha256
                or context["scope"].get("policy") != target.policy_sha256):
            raise _Rejected("INTEGRITY_FAILURE", "POLICY_OR_SOURCE_STALE")
        revision = _sha(_canonical([target.engagement, target.revision]))
        fields = {"tenant": principal.tenant, "engagement": target.engagement,
                  "object": target.object_id, "revision": revision}
        context = context | {
            "actor": fields | {"subject": principal.subject, "kind": principal.kind, "authenticated": True,
                               "scopes": sorted(principal.scopes), "operations": sorted(principal.operations)},
            "native_request_sha256": None, "authority": None, "endorsements": [], "budget": None,
        }
        profile = request["assurance_profile"]
        carrier = context.get("carrier")
        carrier_kind = carrier.get("kind", "none") if profile == "B1" and isinstance(carrier, dict) else "none"
        operation = OPERATIONS[target.operation]
        decision = evaluate({
            "schema_version": "jai-web-request/1", "id": correlation, "mode": "live",
            "profile": profile, "operation": target.operation, "purpose": operation.purpose,
            "command": None, "carrier": carrier_kind, "origin": "ordinary", "opt_in": False,
            "payload_sha256": fingerprint, **fields,
        }, context, now=now, read_probe_until=self._read_probe_until,
           workflow_probe_until=self._workflow_probe_until,
                            workflow_admission=self._workflow_admission)
        if decision["outcome"] != "allow":
            reason = decision["reason"]
            if reason in {"OPERATION_NOT_AUTHORIZED", "NATIVE_POLICY_DENIED", "PRINCIPAL_NOT_AUTHORIZED",
                          "OBJECT_NOT_AUTHORIZED", "REVIEWER_WRITE_DENIED", "INVALID_CONTEXT"}:
                if target.engagement != "catalog":
                    raise _missing()
                code = "FORBIDDEN"
            elif reason in {"CARRIER_NOT_READY", "PROFILE_CEILING", "PROFILE_NOT_CONFIGURED",
                            "CAPABILITY_NOT_AVAILABLE", "PROFILE_UNSUPPORTED", "SURFACE_DEFERRED"}:
                code = "UNSUPPORTED_CAPABILITY"
            elif operation.authority:
                code = "BLOCKED_AUTHORITY"
            else:
                code = "UNSUPPORTED_CAPABILITY"
            raise _Rejected(code, reason)
        return context

    @staticmethod
    def _replay(db, principal, key, fingerprint):
        record = db.execute("SELECT * FROM replay WHERE tenant = ? AND subject = ? AND key = ?",
                            (principal.tenant, principal.subject, key)).fetchone()
        if record is None:
            return None
        if fingerprint != record["input_digest"]:
            raise _Rejected("INVALID_INPUT", "IDEMPOTENCY_CONFLICT")
        if _sha(record["response"].encode()) != record["response_digest"]:
            raise _Rejected("INTEGRITY_FAILURE", "REPLAY_DIGEST_MISMATCH")
        return json.loads(record["response"])

    def _read(self, db, request, row, context, now, correlation):
        operation, payload = request["operation"], request["payload"]
        revision = None if row is None else row["revision"]
        evidence = []
        if operation == "jai_capabilities":
            profile = request["assurance_profile"]
            available = (_READS - {"jai_get_draft"} if profile == "B-read" else _READS | _MUTATIONS)
            data = {"api_version": "jai-web-daemon/1", "mode": "local", "native_writes": False,
                    "implemented_handlers": sorted(available), "readiness": capability_report(context, now=now)}
        elif operation == "jai_list_workflows":
            records = self._inventory["records"]["workflow"]
            selected = sorted(key for key in records if key > payload.get("after", ""))[:payload.get("limit", 25)]
            data = {"source_sha256": self._source, "workflows": [
                {"id": key, "title": records[key]["data"]["title"], "digest": records[key]["data_sha256"],
                 "revision": self._contract("workflow", key)["revision"]}
                for key in selected
            ]}
        elif operation == "jai_get_contract":
            data = self._contract(payload["kind"], payload["id"])
            if "revision" in payload and data["revision"] != payload["revision"]:
                raise _Rejected("STALE_REVISION", "CONTRACT_REVISION_MISMATCH")
        elif operation == "jai_get_artifact":
            artifact = db.execute("SELECT * FROM artifact WHERE id = ? AND engagement = ?",
                                  (payload["artifact_id"], row["id"])).fetchone()
            if artifact is None:
                raise _missing()
            if artifact["digest"] != payload["sha256"] or _sha(artifact["body"]) != artifact["digest"]:
                raise _Rejected("INTEGRITY_FAILURE", "ARTIFACT_DIGEST_MISMATCH")
            evidence = [self._artifact_ref(artifact)]
            data = {"content": base64.b64encode(artifact["body"]).decode("ascii")}
        elif operation == "jai_get_draft":
            data = self._read_draft(db, row, payload)
        else:
            data = {"engagement_id": row["id"], "mode": "draft", "source_sha256": row["source_digest"],
                    "workflow_id": row["workflow_id"], "phase": "draft"}
            if "job_id" in payload:
                job = self._job(db, row, payload["job_id"])
                data["job"] = _draft_job(job)
                if operation == "jai_verify":
                    data["checks"] = self._draft_checks(row, job)
            elif operation == "jai_verify":
                raise _Rejected("INVALID_INPUT", "DRAFT_JOB_REQUIRED")
            else:
                data["job_count"] = db.execute("SELECT count(*) FROM job WHERE engagement = ?",
                                               (row["id"],)).fetchone()[0]
        return _response(request["assurance_profile"], correlation, data=data, revision=revision, evidence=evidence)

    def _read_draft(self, db, engagement, payload):
        data = {"engagement_id": engagement["id"], "mode": "draft"}
        if "job_id" not in payload:
            rows = db.execute("SELECT id FROM job WHERE engagement = ? AND id > ? ORDER BY id LIMIT ?",
                              (engagement["id"], payload.get("after", ""), _DRAFT_PAGE_SIZE + 1)).fetchall()
            identifiers = [row["id"] for row in rows[:_DRAFT_PAGE_SIZE]]
            return data | {"jobs": identifiers, "next_after": identifiers[-1] if len(rows) > _DRAFT_PAGE_SIZE else None}
        job = self._job(db, engagement, payload["job_id"])
        self._draft_checks(engagement, job)
        draft = job["draft"]
        offset = payload.get("offset", 0)
        if offset >= len(draft):
            raise _Rejected("INVALID_INPUT", "DRAFT_OFFSET_OUT_OF_RANGE")
        end = offset + _DRAFT_CHUNK_CHARS
        return data | {"job": _draft_job(job), "content": draft[offset:end],
                       "next_offset": end if end < len(draft) else None}

    def _contract(self, kind, identifier):
        try:
            result = ir.lookup(self._inventory, kind, identifier)
        except KeyError:
            raise _missing() from None
        revision = _sha(_canonical(["jai-web-daemon-contract/1", kind, identifier, result]))
        return result | {"source_sha256": self._source, "revision": revision}

    @staticmethod
    def _job(db, engagement, identifier):
        job = db.execute("SELECT * FROM job WHERE engagement = ? AND id = ?", (engagement["id"], identifier)).fetchone()
        if job is None:
            raise _missing()
        return job

    def _draft_checks(self, engagement, job):
        raw = job["draft"].encode()
        if _sha(raw) != job["digest"] or engagement["source_digest"] != self._source:
            raise _Rejected("INTEGRITY_FAILURE", "DRAFT_DIGEST_OR_SOURCE_MISMATCH")
        record = self._contract("workflow", engagement["workflow_id"])["record"]
        return {"draft_sha256": job["digest"], "workflow_sha256": record["data_sha256"], "scope": "draft-integrity"}

    @staticmethod
    def _artifact_ref(artifact):
        return {"artifact_id": artifact["id"], "sha256": artifact["digest"], "bytes": len(artifact["body"]),
                "media_type": artifact["media_type"], "classification": artifact["classification"],
                "imported_at": artifact["imported_at"], "status": "staged-untrusted",
                "provenance": "authenticated-local-import"}

    def _mutate(self, db, principal, request, row, new_id, now, correlation):
        operation, payload = request["operation"], request["payload"]
        revision = request["expected_revision"] + 1
        identifier = row["id"] if row else new_id
        data = {"engagement_id": identifier, "mode": "draft"}
        evidence = []
        if operation == "jai_create_engagement":
            self._contract("workflow", payload["workflow_id"])
            db.execute("INSERT INTO engagement VALUES (?, ?, ?, ?, ?, ?, ?)",
                       (identifier, principal.tenant, principal.subject, revision,
                        payload["intent"], payload["workflow_id"], self._source))
        elif operation == "jai_submit_result":
            job_id = uuid4().hex
            state = transition(new_job(), "ready", now=now)
            draft = payload["draft"]
            digest = _sha(draft.encode())
            db.execute("INSERT INTO job VALUES (?, ?, ?, ?, ?)",
                       (job_id, identifier, _canonical(state).decode(), draft, digest))
            data["job"] = {"job_id": job_id, "state": state["state"], "draft_sha256": digest}
        elif operation == "jai_resume":
            data["job"] = self._advance_draft(db, row, payload, now)
        elif operation == "jai_import_evidence":
            try:
                raw = validate_artifact({key: payload[key] for key in ("content", "media_type", "sha256")})
            except ValueError:
                raise _Rejected("INVALID_INPUT", "ARTIFACT_REJECTED") from None
            artifact = {"id": uuid4().hex, "engagement": identifier, "media_type": payload["media_type"],
                        "classification": payload["classification"], "digest": payload["sha256"],
                        "imported_at": now, "body": raw}
            db.execute("INSERT INTO artifact VALUES (:id, :engagement, :media_type, :classification, :digest, :imported_at, :body)",
                       artifact)
            evidence = [self._artifact_ref(artifact)]
        if row:
            db.execute("UPDATE engagement SET revision = ? WHERE id = ?", (revision, identifier))
        return _response(request["assurance_profile"], correlation, revision=revision, data=data, evidence=evidence)

    def _advance_draft(self, db, engagement, payload, now):
        action = payload.get("action", "recover")
        token = payload.get("lease_token")
        if (token is not None) != (action in {"heartbeat", "finish", "abort"}):
            raise _Rejected("INVALID_INPUT", "LEASE_TOKEN_CONTRACT")
        job = self._job(db, engagement, payload["job_id"])
        state = _job_state(job)
        if action == "start":
            self._draft_checks(engagement, job)
            state = transition(state, "assign", now=now)
            state = transition(state, "start", now=now, token=uuid4().hex)
        elif action == "recover":
            state = transition(state, "resume", now=now)
        elif action == "validate":
            state = transition(state, "validate-draft", now=now)
            self._draft_checks(engagement, job)
        elif action == "finish":
            self._draft_checks(engagement, job)
            state = transition(state, "validate", now=now, token=token)
        else:
            state = transition(state, {"abort": "cancel", "heartbeat": "heartbeat"}[action], now=now, token=token)
        state_json = _canonical(state).decode()
        db.execute("UPDATE job SET state = ? WHERE id = ?", (state_json, job["id"]))
        data = _draft_job(dict(job) | {"state": state_json})
        if action == "start":
            data["lease_token"] = state["lease_token"]
        return data
