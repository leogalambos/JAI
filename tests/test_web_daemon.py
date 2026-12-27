# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Exercise the local daemon with real SQLite, canonical IR and native fixtures."""

import base64
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import hashlib
import json
import multiprocessing
import os
from pathlib import Path
import sqlite3
import sys
from threading import Barrier, Event
from uuid import uuid4

import pytest
from jsonschema import Draft202012Validator

from governed_fixtures import GovernedHarness

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".ai/setup/web"))

from assurance.profiles import CAPABILITIES, OPERATIONS
from daemon.native import NativeBinding, NativeBridge
from daemon.service import Principal, Service
from daemon.store import LocalState
import inventory
import ir

pytestmark = pytest.mark.integration
NOW = 1_800_000_000


def _digest(raw):
    return hashlib.sha256(raw).hexdigest()


@pytest.fixture(scope="module")
def bundle():
    projected = inventory.compile_inventory(ROOT)
    raw = ir.encode(projected)
    source = projected["package"]["source_sha256"]
    manifest = ir.encode({"schema_version": ir.MANIFEST_VERSION, "ir_sha256": _digest(raw),
                          "source_sha256": source})
    return raw, manifest, source, sorted(projected["records"]["workflow"])[0]


class _Host:
    def __init__(self, bundle, path, *, native=None, fault=None):
        self.now = NOW
        self.policy_allowed = True
        self.revoked_objects = set()
        self.disposition = "active"
        self.observed_at = NOW
        self.source_override = None
        self.workspace = "synthetic-workspace"
        self.carrier = {"kind": "none", "configuration": "not-configured", "assignment": None}
        self.operator = Principal("tenant-a", "owner", "operator",
                                  frozenset(op.scope for op in OPERATIONS.values()), frozenset(OPERATIONS))
        self.sessions = {"owner": self.operator, "worker": replace(self.operator, kind="service"),
                         "reader": replace(self.operator, kind="reviewer"),
                         "other-tenant": replace(self.operator, tenant="tenant-b"),
                         "other-subject": replace(self.operator, subject="other")}
        self.state = LocalState(path)
        self.bundle = bundle
        self.native = native
        self.service = self.restart(fault=fault)

    def restart(self, *, fault=None, state=None, authenticate=None):
        raw, manifest, source, _ = self.bundle
        return Service(state or self.state, raw, manifest, source_sha256=source,
                       authenticate=authenticate or self.sessions.get, assurance_context=self.context,
                       native=self.native, clock=lambda: self.now, fault=fault)

    def context(self, principal, target):
        scope = {"host": "synthetic-provider", "surface": "local", "plan": "synthetic-plan",
                 "workspace": self.workspace, "host_version": "synthetic-version",
                 "source": self.source_override or target.source_sha256, "policy": target.policy_sha256,
                 **{key: _digest(key.encode()) for key in ("artifact", "fixture", "runtime", "carrier")}}
        available = {"support": "supported", "configuration": "configured", "availability": "available"}
        return {
            "schema_version": "jai-web-context/1", "scope": scope, "disposition": self.disposition,
            "design_profiles": ["B-read", "B0", "B1"], "configured_profiles": ["B-read", "B0", "B1"],
            "actor": None, "policy": {"allowed": self.policy_allowed and target.object_id not in self.revoked_objects,
                                     "guard": "not-required", "digest": scope["policy"]},
            "carrier": self.carrier,
            "capability_state": dict.fromkeys(CAPABILITIES, available),
            # Synthetic records exercise the assurance evaluation boundary without any host claim.
            "evidence": [
                {"id": "test-" + name, "capability": name, "scope": scope, "stage": "production",
                 "evidence_class": "LIVE_VERIFIED", "outcome": "PASS", "observation": "trace",
                 "observed_at": self.observed_at, "expires_at": self.observed_at + 100,
                 "evidence_refs": ["mock-observation"]}
                for name in CAPABILITIES
            ],
            "native_request_sha256": None, "authority": None, "endorsements": [],
            "draft_enabled": False, "api_enabled": False, "budget": None,
        }

    def create(self, key="create", **kwargs):
        return _request("jai_create_engagement", {"intent": "Synthetic draft", "workflow_id": self.bundle[3]},
                        key=key, revision=0, **kwargs)

    def engagement(self):
        return self.service.execute("owner", self.create())["data"]["engagement_id"]


@pytest.fixture
def host(bundle, tmp_path):
    return _Host(bundle, tmp_path / "state")


def _request(operation, payload=None, *, engagement=None, key=None, revision=None, profile="B0"):
    row = {"api_version": "jai-web-daemon/1", "operation": operation, "assurance_profile": profile,
           "payload": {} if payload is None else payload}
    if engagement is not None:
        row["engagement_id"] = engagement
    if key is not None:
        row.update(idempotency_key=key, expected_revision=revision)
    return row


def _submit(engagement, key, revision, draft="Synthetic result"):
    return _request("jai_submit_result", {"draft": draft}, engagement=engagement, key=key, revision=revision)


def _error(response, code, reason=None):
    assert response["status"] == "error", response
    assert response["data"] is None and response["revision"] is None
    assert response["error"]["code"] == code, response
    if reason:
        assert response["error"]["reason"] == reason


def test_read_profile_exposes_live_catalog_provenance_without_sqlite_mutation(host):
    status = host.service.execute("owner", _request("jai_capabilities", profile="B-read"))
    assert status["status"] == "ok", status
    assert "jai_submit_result" not in status["data"]["implemented_handlers"]
    before = host.state.snapshot()
    workflows = host.service.execute("owner", _request("jai_list_workflows", {"limit": 1}, profile="B-read"))
    selected = workflows["data"]["workflows"][0]
    contract = host.service.execute("owner", _request(
        "jai_get_contract", {"kind": "workflow", "id": selected["id"], "revision": selected["revision"]},
        profile="B-read",
    ))
    assert contract["data"]["record"]["data"]["title"] == selected["title"]
    assert contract["data"]["source_sha256"] == host.bundle[2]
    _error(host.service.execute("owner", host.create(profile="B-read")), "UNSUPPORTED_CAPABILITY", "PROFILE_CEILING")
    assert host.state.snapshot() == before


def test_catalog_response_cannot_change_validated_ir(host):
    request = _request("jai_get_contract", {"kind": "workflow", "id": host.bundle[3]}, profile="B-read")
    first = host.service.execute("owner", request)
    title = first["data"]["record"]["data"]["title"]
    first["data"]["record"]["data"]["title"] = "Unauthenticated replacement"
    second = host.service.execute("owner", request)
    assert second["data"]["record"]["data"]["title"] == title


def test_lookup_revision_covers_exact_resource_as_well_as_semantic_data(host):
    schema = json.loads((ROOT / ".ai/setup/web/daemon/service.schema.json").read_bytes())
    validator = Draft202012Validator(schema | {"$ref": "#/$defs/response"})

    def lookup(identifier, **pin):
        response = host.service.execute("owner", _request(
            "jai_get_contract", {"kind": "runtime-contract", "id": identifier, **pin}, profile="B-read"))
        validator.validate(response)
        return response

    first = lookup("docs/reference/installed-cli-guide.md")["data"]
    second = lookup("docs/reference/commands.md")["data"]
    expected = ["jai-web-daemon-contract/1", "runtime-contract", "docs/reference/installed-cli-guide.md",
                {"record": first["record"], "resource": first["resource"]}]
    assert first["revision"] == _digest(json.dumps(expected, ensure_ascii=False, sort_keys=True,
                                                   separators=(",", ":")).encode())
    assert first["record"]["data_sha256"] == second["record"]["data_sha256"]
    assert first["resource"] != second["resource"] and first["revision"] != second["revision"]
    _error(lookup("docs/reference/commands.md", revision=first["revision"]),
           "STALE_REVISION", "CONTRACT_REVISION_MISMATCH")


def test_closed_request_rejects_spoofing_path_traversal_and_oversize(host):
    engagement = host.engagement()
    status = _request("jai_get_status", engagement=engagement)
    for field in ("tenant", "user", "scopes", "caller", "readOnlyHint"):
        _error(host.service.execute("owner", status | {field: "EXAMPLE-SECRET"}), "INVALID_INPUT")
    for path in ("/tmp/file", "../file", "a" * 200):
        _error(host.service.execute("owner", status | {"engagement_id": path}), "INVALID_INPUT")
    for payload in ({"path": "/tmp/source"}, {"job_id": "../file"}, {"payload": "EXAMPLE-SECRET"}):
        response = host.service.execute("owner", status | {"payload": payload})
        _error(response, "INVALID_INPUT")
        assert "EXAMPLE-SECRET" not in json.dumps(response)
    oversized = _submit(engagement, "size", 1, "x" * 365_001)
    _error(host.service.execute("owner", oversized), "INVALID_INPUT")
    _error(host.service.execute(None, status), "UNAUTHENTICATED")


def test_cross_tenant_subject_and_unknown_engagement_have_same_error(host):
    engagement = host.engagement()
    status = _request("jai_get_status", engagement=engagement, profile="B-read")
    known_errors = [host.service.execute(session, status)["error"] for session in ("other-tenant", "other-subject")]
    unknown = host.service.execute("owner", status | {"engagement_id": uuid4().hex})
    _error(unknown, "NOT_FOUND")
    assert known_errors == [unknown["error"], unknown["error"]]


def test_foreign_draft_write_keeps_owner_revision_and_replay_unchanged(host):
    """A foreign writer cannot mutate or replay an owned draft, even with its correct revision."""
    raw, manifest, source, _ = host.bundle
    service = Service(host.state, raw, manifest, source_sha256=source, authenticate=host.sessions.get,
                      assurance_context=host.context, clock=lambda: host.now)
    assert service.policy_sha256 == ir.load(raw, manifest)["sources"][".ai/runtime/policy.json"]["sha256"]
    created = service.execute("owner", host.create())
    assert created["status"] == "ok"
    request = _submit(created["data"]["engagement_id"], "write", created["revision"])
    before = host.state.snapshot()
    denied = service.execute("other-subject", request)
    assert denied["error"]["code"] == "NOT_FOUND" and denied["data"] is None
    assert host.state.snapshot() == before
    accepted = service.execute("owner", request)
    assert accepted["revision"] == created["revision"] + 1
    assert service.execute("owner", request) == accepted
    assert service.execute("other-subject", request)["error"] == denied["error"]


def test_transaction_rolls_back_owner_revision_and_read_only_rejects_writes(host):
    """Both an aborted writer and a read-only connection must preserve committed state."""
    engagement = host.engagement()
    state = host.state
    before = state.snapshot()
    update = "UPDATE engagement SET revision = revision + 1 WHERE id = ?"
    with pytest.raises(RuntimeError, match="abort"):
        with LocalState.transaction(state, write=True) as db:
            assert db.execute(update, (engagement,)).rowcount == 1
            raise RuntimeError("abort")
    assert state.snapshot() == before
    with LocalState.transaction(state, write=False) as db:
        assert db.execute("PRAGMA query_only").fetchone()[0] == 1
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            db.execute(update, (engagement,))
        row = db.execute("SELECT subject, revision FROM engagement WHERE id = ?", (engagement,)).fetchone()
        assert row["subject"] == "owner" and row["revision"] == 1
    assert state.snapshot() == before


def test_assurance_native_and_authority_denials_have_no_effect(host):
    engagement = host.engagement()
    before = host.state.snapshot()
    for operation in ("admit_capture", "accept", "release", "jai_dispatch", "jai_cancel_job"):
        _error(host.service.execute("owner", _request(operation, engagement=engagement)),
               "UNSUPPORTED_CAPABILITY", "PROFILE_CEILING")
    _error(host.service.execute("owner", _request("apply_authority", engagement=engagement)),
           "NOT_FOUND", "RESOURCE_UNAVAILABLE")
    _error(host.service.execute("owner", _request("jai_dispatch", engagement=engagement, profile="B1")),
           "UNSUPPORTED_CAPABILITY", "CARRIER_NOT_READY")
    host.carrier = {"kind": "native", "configuration": "configured", "assignment": _digest(b"mock assignment")}
    _error(host.service.execute("owner", _request("jai_dispatch", engagement=engagement, profile="B1")),
           "UNSUPPORTED_CAPABILITY", "TRANSITION_UNAVAILABLE")
    _error(host.service.execute("owner", _request("jai_get_assignment", engagement=engagement)),
           "UNSUPPORTED_CAPABILITY", "TRANSITION_UNAVAILABLE")
    _error(host.service.execute("reader", _submit(engagement, "review", 1)), "NOT_FOUND")
    assert host.state.snapshot() == before


def test_assurance_stale_deferred_and_changed_source_are_rechecked(host):
    request = _request("jai_list_workflows", profile="B-read")
    host.now += 100
    _error(host.service.execute("owner", request), "UNSUPPORTED_CAPABILITY", "STALE_EVIDENCE")
    host.observed_at = host.now
    host.disposition = "deferred"
    _error(host.service.execute("owner", request), "UNSUPPORTED_CAPABILITY", "SURFACE_DEFERRED")
    host.disposition = "active"
    host.source_override = "0" * 64
    _error(host.service.execute("owner", request), "INTEGRITY_FAILURE", "POLICY_OR_SOURCE_STALE")
    raw, manifest, _, _ = host.bundle
    with pytest.raises(ValueError, match="source pin"):
        Service(host.state, raw, manifest, source_sha256=host.source_override,
                authenticate=host.sessions.get, assurance_context=host.context)


def test_distinct_idempotency_keys_contest_one_revision(host):
    engagement = host.engagement()
    barrier = Barrier(2)

    def submit(key):
        barrier.wait()
        return host.service.execute("owner", _submit(engagement, key, 1))

    with ThreadPoolExecutor(2) as pool:
        a, b = tuple(pool.map(submit, ("distinct-a", "distinct-b")))
    assert sorted(result["status"] for result in (a, b)) == ["error", "ok"]
    _error(next(result for result in (a, b) if result["error"]), "STALE_REVISION")
    with host.state.transaction(write=False) as db:
        assert db.execute("SELECT count(*) FROM job").fetchone()[0] == 1


def test_exact_concurrent_replay_once_with_collision_and_revocation(host):
    engagement = host.engagement()
    barrier = Barrier(2)
    request = _submit(engagement, "same", 1)

    def submit(_):
        barrier.wait()
        return host.service.execute("owner", request)

    with ThreadPoolExecutor(2) as pool:
        first, second = tuple(pool.map(submit, range(2)))
    assert first["status"] == "ok" and second == first
    with host.state.transaction(write=False) as db:
        assert db.execute("SELECT count(*) FROM job").fetchone()[0] == 1
        assert db.execute("SELECT count(*) FROM audit").fetchone()[0] == 2
    assert host.restart().execute("owner", request) == first
    _error(host.restart().execute("owner", _submit(engagement, "same", 1, "changed")),
           "INVALID_INPUT", "IDEMPOTENCY_CONFLICT")
    _error(host.restart().execute("owner", host.create("same")), "INVALID_INPUT", "IDEMPOTENCY_CONFLICT")
    host.policy_allowed = False
    _error(host.restart().execute("owner", request), "NOT_FOUND")
    host.policy_allowed = True
    host.revoked_objects.add(engagement)
    _error(host.restart().execute("owner", host.create()), "NOT_FOUND")


def test_replay_key_binds_to_exact_trusted_scope(host):
    request = host.create()
    created = host.service.execute("owner", request)
    assert created["status"] == "ok"
    host.workspace = "another-independently-qualified-workspace"
    _error(host.restart().execute("owner", request), "INVALID_INPUT", "IDEMPOTENCY_CONFLICT")
    with host.state.transaction(write=False) as db:
        assert db.execute("SELECT count(*) FROM engagement").fetchone()[0] == 1


def test_caller_revoked_while_waiting_for_real_sqlite_lock_cannot_commit(host):
    engagement = host.engagement()
    first_authentication = Event()

    def authenticate(session):
        principal = host.sessions.get(session)
        first_authentication.set()
        return principal

    service = host.restart(authenticate=authenticate)
    with ThreadPoolExecutor(1) as pool:
        with host.state.transaction(write=True) as db:
            pending = pool.submit(service.execute, "owner", _submit(engagement, "revoked", 1))
            assert first_authentication.wait(2)
            host.sessions.pop("owner")
            assert db.execute("SELECT count(*) FROM job").fetchone()[0] == 0
        _error(pending.result(timeout=3), "UNAUTHENTICATED", "SESSION_CHANGED")
    with host.state.transaction(write=False) as db:
        assert db.execute("SELECT count(*) FROM job").fetchone()[0] == 0


@pytest.mark.skipif(sys.platform != "linux", reason="POSIX process-death and SQLite lock qualification")
def test_independent_processes_use_same_writer_lock(bundle, tmp_path):
    state_dir = tmp_path / "state"
    host = _Host(bundle, state_dir)
    engagement = host.engagement()
    context = multiprocessing.get_context("fork")
    channels = [context.Pipe() for _ in range(2)]

    def submit(key, channel):
        worker = _Host(bundle, state_dir)
        channel.send("ready")
        assert channel.poll(10) and channel.recv() == "go"
        channel.send(worker.service.execute("owner", _submit(engagement, key, 1)))

    processes = [context.Process(target=submit, args=(key, child))
                 for key, (_, child) in zip(("p1", "p2"), channels)]
    for process in processes:
        process.start()
    try:
        for parent, _ in channels:
            assert parent.poll(15) and parent.recv() == "ready"
        for parent, _ in channels:
            parent.send("go")
        replies = []
        for parent, _ in channels:
            assert parent.poll(15)
            replies.append(parent.recv())
        for process in processes:
            process.join(timeout=10)
            assert process.exitcode == 0
    finally:
        for process in processes:
            if process.is_alive():
                process.kill()
                process.join()
        for parent, child in channels:
            parent.close()
            child.close()
    assert sorted(response["status"] for response in replies) == ["error", "ok"]
    _error(next(response for response in replies if response["error"]), "STALE_REVISION")


@pytest.mark.skipif(sys.platform != "linux", reason="POSIX process-death and SQLite lock qualification")
@pytest.mark.parametrize("crash_point,committed", [("before_effect", False), ("after_effect", False), ("after_commit", True)])
def test_process_death_recovers_local_effect_and_receipt_as_one_unit(host, crash_point, committed):
    engagement = host.engagement()
    request = _submit(engagement, "crash", 1)

    def crash(stage):
        if stage == crash_point:
            os._exit(73)

    context = multiprocessing.get_context("fork")
    child = context.Process(target=lambda: host.restart(fault=crash).execute("owner", request))
    child.start()
    try:
        child.join(timeout=15)
        assert child.exitcode == 73
    finally:
        if child.is_alive():
            child.kill()
            child.join()
    assert child.exitcode == 73
    with host.state.transaction(write=False) as db:
        assert db.execute("SELECT count(*) FROM job").fetchone()[0] == int(committed)
        assert db.execute("SELECT count(*) FROM replay").fetchone()[0] == 1 + int(committed)
    result = host.restart().execute("owner", request)
    assert result["status"] == "ok" and result["revision"] == 2
    assert host.restart().execute("owner", request) == result
    with host.state.transaction(write=False) as db:
        assert db.execute("SELECT count(*) FROM job").fetchone()[0] == 1


def _action(engagement, job, action, revision, *, token=None):
    payload = {"job_id": job, "action": action}
    if token is not None:
        payload["lease_token"] = token
    return _request("jai_resume", payload, engagement=engagement, key=uuid4().hex, revision=revision)


def test_draft_worker_leases_recover_after_expiry_without_authorizing_old_worker(host):
    engagement = host.engagement()
    issued = host.service.execute("owner", _submit(engagement, "draft", 1))
    job = issued["data"]["job"]["job_id"]
    start = _action(engagement, job, "start", 2)
    _error(host.service.execute("owner", start), "FORBIDDEN", "WORKER_REQUIRED")
    started = host.service.execute("worker", start)
    assert started["data"]["job"]["state"] == "RUNNING"
    _error(host.restart().execute("owner", start), "FORBIDDEN", "WORKER_REQUIRED")
    old_token = started["data"]["job"]["lease_token"]
    renew = _action(engagement, job, "heartbeat", 3, token=old_token)
    host.now += 10
    assert host.service.execute("worker", renew)["revision"] == 4
    _error(host.service.execute("owner", _action(engagement, job, "recover", 4)), "JOB_PENDING")
    host.now += 30
    recovered = host.restart().execute("owner", _action(engagement, job, "recover", 4))
    assert recovered["data"]["job"]["state"] == "READY"
    started = host.service.execute("worker", _action(engagement, job, "start", 5))
    token = started["data"]["job"]["lease_token"]
    _error(host.service.execute("worker", _action(engagement, job, "finish", 6, token=old_token)),
           "STALE_REVISION")
    final = host.service.execute("worker", _action(engagement, job, "finish", 6, token=token))
    assert final["data"]["job"]["state"] == "RESULT_VALIDATED" and final["revision"] == 7
    check = _request("jai_verify", {"job_id": job}, engagement=engagement, profile="B-read")
    data = host.service.execute("owner", check)["data"]
    assert data["checks"]["scope"] == "draft-integrity" and "lease_token" not in data["job"]


def test_worker_cancel_fences_result_and_survives_restart(host):
    engagement = host.engagement()
    job = host.service.execute("owner", _submit(engagement, "draft", 1))["data"]["job"]["job_id"]
    started = host.service.execute("worker", _action(engagement, job, "start", 2))
    token = started["data"]["job"]["lease_token"]
    _error(host.service.execute("worker", _action(engagement, job, "abort", 3, token="0" * 32)),
           "STALE_REVISION")
    abort = _action(engagement, job, "abort", 3, token=token)
    cancelled = host.service.execute("worker", abort)
    assert cancelled["data"]["job"]["state"] == "CANCELLED"
    assert host.restart().execute("worker", abort) == cancelled
    _error(host.service.execute("worker", _action(engagement, job, "finish", 4, token=token)),
           "UNSUPPORTED_CAPABILITY")


def test_staged_artifact_bound_to_owned_engagement_and_exact_bytes(host):
    engagement = host.engagement()
    another = host.service.execute("owner", host.create("another"))["data"]["engagement_id"]
    raw = b"Synthetic fixture\n"
    payload = {"media_type": "text/plain", "sha256": _digest(raw), "classification": "internal",
               "content": base64.b64encode(raw).decode()}
    importing = _request("jai_import_evidence", payload, engagement=engagement, key="import", revision=1)
    staged = host.service.execute("owner", importing)
    ref = staged["evidence_refs"][0]
    assert ref["status"] == "staged-untrusted"
    assert host.restart().execute("owner", importing) == staged
    locator = {"artifact_id": ref["artifact_id"], "sha256": _digest(raw)}
    read = _request("jai_get_artifact", locator, engagement=engagement, profile="B-read")
    _error(host.service.execute("owner", read | {"engagement_id": another}), "NOT_FOUND")
    assert base64.b64decode(host.service.execute("owner", read)["data"]["content"]) == raw
    _error(host.service.execute("owner", read | {"payload": locator | {"sha256": "0"*64}}), "INTEGRITY_FAILURE")
    with host.state.transaction(write=True) as db:
        db.execute("UPDATE artifact SET body = ?", (b"tampered",))
    _error(host.service.execute("owner", read), "INTEGRITY_FAILURE")


def test_restore_uses_exact_pinned_snapshot_and_rejects_incompatible_state(host, tmp_path):
    created = host.service.execute("owner", host.create())
    raw = host.state.snapshot()
    with pytest.raises(ValueError, match="digest"):
        LocalState.restore(tmp_path / "tampered", raw + b"bad", _digest(raw))
    foreign = sqlite3.connect(":memory:")
    try:
        foreign.execute("CREATE TABLE unrelated (id INTEGER)")
        invalid = foreign.serialize()
    finally:
        foreign.close()
    with pytest.raises(ValueError, match="incompatible"):
        LocalState.restore(tmp_path / "foreign", invalid, _digest(invalid))
    restored = LocalState.restore(tmp_path / "restored", raw, _digest(raw))
    assert host.restart(state=restored).execute("owner", host.create()) == created
    with pytest.raises(FileExistsError):
        LocalState.restore(tmp_path / "restored", raw, _digest(raw))


def test_durable_replay_detects_corrupted_response(host):
    host.engagement()
    with host.state.transaction(write=True) as db:
        db.execute("UPDATE replay SET response = 'damaged'")
    result = host.restart().execute("owner", host.create())
    assert result["error"]["reason"] == "REPLAY_DIGEST_MISMATCH"
    _error(result, "INTEGRITY_FAILURE")


@pytest.mark.parametrize("state,code", [
    ("invalid JSON", "INTEGRITY_FAILURE"), ('{"state":"unexpected"}', "INTEGRITY_FAILURE"),
    ('{"state":"BLOCKED_AUTHORITY","lease_token":null,"lease_expires":null,"heartbeat_at":null,"reconcile_required":false}',
     "BLOCKED_AUTHORITY"),
    ('{"state":"ASSIGNED","lease_token":null,"lease_expires":null,"heartbeat_at":null,"reconcile_required":true}',
     "INTEGRITY_FAILURE"),
])
def test_persisted_unknown_or_authority_blocked_job_cannot_resume(host, state, code):
    engagement = host.engagement()
    result = host.service.execute("owner", _submit(engagement, "draft", 1))
    job = result["data"]["job"]["job_id"]
    with host.state.transaction(write=True) as db:
        db.execute("UPDATE job SET state = ? WHERE id = ?", (state, job))
    response = host.service.execute("owner", _action(engagement, job, "recover", 2))
    assert response["error"]["code"] == code
    status = host.service.execute("owner", _request("jai_get_status", {"job_id": job}, engagement=engagement))
    if "reconcile_required" not in state:
        _error(status, "INTEGRITY_FAILURE", "JOB_STATE_INTEGRITY")
    else:
        assert status["revision"] == 2


def test_store_rejects_linked_state_root_and_unrecognized_schema(host, tmp_path):
    link = tmp_path / "linked-state"
    link.symlink_to(tmp_path / "state", target_is_directory=True)
    with pytest.raises(ValueError, match="non-symlink"):
        LocalState(link)
    with host.state.transaction(write=True) as db:
        db.execute("CREATE TABLE unexpected (id INTEGER)")
    with pytest.raises(ValueError, match="schema"):
        LocalState(tmp_path / "state")


def test_native_fixture_status_and_draft_write_through_same_service(bundle, tmp_path, monkeypatch):
    native = GovernedHarness(tmp_path / "native", monkeypatch)
    native.bootstrap()
    locator = uuid4().hex
    source = native.input_a
    enrollment = NativeBinding("tenant-a", "owner", locator, native.engagement, native.path.name, native.scope,
                               (source["logical_id"], source["version_id"]))
    bridge = NativeBridge(native.directory, (enrollment,))
    host = _Host(bundle, tmp_path / "state", native=bridge)
    journal = native.path.read_bytes()
    native_head = native.store.read().head
    before = host.state.snapshot()
    request = _request("jai_get_status", engagement=locator, profile="B-read")
    response = host.service.execute("owner", request)
    assert response["data"]["native_head"] == native_head and response["revision"] is None
    _error(host.service.execute("other-subject", request), "NOT_FOUND")
    verified = host.service.execute("owner", _request("jai_verify", engagement=locator, profile="B-read"))
    assert verified["data"]["subject"] == source and not verified["data"]["eligibility"]["accepted"]
    _error(host.service.execute("owner", _submit(locator, "native-attempt", 0)),
           "UNSUPPORTED_CAPABILITY", "NATIVE_TRANSITION_UNAVAILABLE")
    assert host.state.snapshot() == before
    draft = host.engagement()
    assert host.service.execute("owner", _submit(draft, "draft", 1))["revision"] == 2
    assert native.path.read_bytes() == journal and native.store.read().head == native_head
    assert native._human_signer is None
