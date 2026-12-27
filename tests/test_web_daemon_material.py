# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Exercise offline artifact quarantine and deterministic job transition boundaries."""

import base64
import hashlib
from io import BytesIO
from pathlib import Path
import random
import stat
import struct
import sys
import zipfile
import zlib

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".ai/setup/web"))

from daemon.jobs import JobError, new_job, transition, validate_job
from daemon.material import MAX_ARCHIVE_MEMBERS, MAX_ARTIFACT_BYTES, MAX_JSON_DEPTH, validate_artifact


def _payload(raw, media_type="text/plain"):
    return {"content": base64.b64encode(raw).decode("ascii"),
            "media_type": media_type, "sha256": hashlib.sha256(raw).hexdigest()}


def _zip(members, compression=zipfile.ZIP_STORED):
    raw = BytesIO()
    with zipfile.ZipFile(raw, "w", compression=compression) as archive:
        for name, content in members:
            archive.writestr(name, content)
    return raw.getvalue()


@pytest.mark.parametrize(("media_type", "content"), [
    ("text/plain", "Fixture résumé\n".encode()),
    ("application/json", b'{"value":1.5}'),
    # ZIP headers carry wall-clock timestamps. Keep collection identities stable.
    pytest.param("application/zip", _zip([("reports/entry.txt", b"fixture")]), id="zip-stored"),
    pytest.param("application/zip", _zip([("reports/entry.txt", b"fixture")], zipfile.ZIP_DEFLATED),
                 id="zip-deflated"),
])
def test_artifact_returns_exact_pinned_bytes(media_type, content):
    assert validate_artifact(_payload(content, media_type)) == content


def test_artifact_enforces_exact_raw_size_boundary():
    content = b"x" * MAX_ARTIFACT_BYTES
    assert validate_artifact(_payload(content)) == content
    with pytest.raises(ValueError, match="size"):
        validate_artifact(_payload(content + b"x"))


@pytest.mark.parametrize("updated", [
    {"tenant": "fixture-user"}, {"content": "Zh=="}, {"content": "\u00e9"}, {"content": ""},
    {"content": "Zg==="}, {"media_type": []}, {"media_type": "text/html"},
    {"sha256": ("f" * 64).upper()}, {"sha256": "0" * 64},
])
def test_artifact_metadata_cannot_change_exact_bytes_or_schema(updated):
    with pytest.raises(ValueError):
        validate_artifact(_payload(b"f") | updated)


@pytest.mark.parametrize(("media_type", "content"), [
    ("text/plain", b"\xffsecret-fixture"),
    ("text/plain", b"\x00secret-fixture"),
    ("application/json", b'{"secret-fixture":1,"secret-fixture":2}'),
    ("application/json", b'{"secret-fixture":1e9999}'),
    ("application/json", b'{"secret-fixture":NaN}'),
    ("application/json", rb'{"secret-fixture":"\ud800"}'),
    ("application/json", b"\xef\xbb\xbf{}"),
    pytest.param("application/json", b"[" * 10_000 + b"]" * 10_000, id="excessive-nesting"),
    ("application/zip", b"secret-fixture"),
])
def test_artifact_errors_omit_untrusted_content(media_type, content):
    with pytest.raises(ValueError, match="^Malformed or unsafe artifact content$"):
        validate_artifact(_payload(content, media_type))


def test_json_depth_counts_actual_containers_and_ignores_escaped_strings():
    inner = b'"\\"' + b"[" * MAX_JSON_DEPTH + b'"'
    allowed = b"[" * MAX_JSON_DEPTH + inner + b"]" * MAX_JSON_DEPTH
    assert validate_artifact(_payload(allowed, "application/json")) == allowed
    with pytest.raises(ValueError):
        validate_artifact(_payload(b"[" + allowed + b"]", "application/json"))


@pytest.mark.parametrize("name", [
    "/secret-fixture", "../secret-fixture", "nested/../secret-fixture",
    "C:secret-fixture", "nested\\secret-fixture", "nested//secret-fixture", "./secret-fixture",
    "nested/secret-fixture. ", "nested/CON.txt", "nested\uff0fsecret-fixture",
])
def test_archive_rejects_nonportable_paths(name):
    with pytest.raises(ValueError, match="^Malformed or unsafe artifact content$"):
        validate_artifact(_payload(_zip([(name, b"fixture")]), "application/zip"))


@pytest.mark.parametrize("paths", [
    ("Entry/fixture", "entry/report"), ("Entry", "entry"), ("a", "a/b"), ("a/b", "a"),
])
def test_archive_rejects_aliased_or_conflicting_paths(paths):
    with pytest.raises(ValueError):
        validate_artifact(_payload(_zip([(name, b"fixture") for name in paths]), "application/zip"))


def test_archive_rejects_duplicate_members_and_symlinks():
    with pytest.warns(UserWarning, match="Duplicate name"):
        duplicate = _zip([("entry", b"fixture"), ("entry", b"fixture")])
    symbolic = zipfile.ZipInfo("entry")
    symbolic.create_system = 3
    symbolic.external_attr = (stat.S_IFLNK | 0o777) << 16
    for archive in (duplicate, _zip([(symbolic, b"target")])):
        with pytest.raises(ValueError):
            validate_artifact(_payload(archive, "application/zip"))


def test_archive_rejects_invalid_counts_and_expansion():
    entries = [(f"{index}.txt", b"fixture") for index in range(MAX_ARCHIVE_MEMBERS)]
    assert validate_artifact(_payload(_zip(entries), "application/zip"))
    block = random.Random(7).randbytes(4096) * 64
    for archive in (
        _zip([]),
        _zip([*entries, ("excess", b"fixture")]),
        _zip([("compressible", b"x" * 100_000)], zipfile.ZIP_DEFLATED),
        _zip([(f"{i}.txt", block) for i in range(5)], zipfile.ZIP_DEFLATED),
    ):
        with pytest.raises(ValueError):
            validate_artifact(_payload(archive, "application/zip"))


def test_archive_rejects_crc_failure():
    raw = bytearray(_zip([("fixture", b"123456789")]))
    raw[30 + len("fixture")] = ord("x")
    with pytest.raises(ValueError):
        validate_artifact(_payload(raw, "application/zip"))


def test_archive_rejects_unsupported_compression_and_encryption():
    raw = _zip([("fixture", b"fixture")])
    compressed = bytearray(raw)
    encrypted = bytearray(raw)
    central = encrypted.index(b"PK\x01\x02")
    struct.pack_into("<H", compressed, 8, zipfile.ZIP_BZIP2)
    struct.pack_into("<H", compressed, central + 10, zipfile.ZIP_BZIP2)
    struct.pack_into("<H", encrypted, 6, 1)
    struct.pack_into("<H", encrypted, central + 8, 1)
    for raw in (compressed, encrypted):
        with pytest.raises(ValueError):
            validate_artifact(_payload(raw, "application/zip"))


def test_archive_rejects_deflate_hidden_behind_false_uncompressed_size():
    content = b"fixture" * 25
    raw = bytearray(_zip([("fixture", content)], zipfile.ZIP_DEFLATED))
    central = raw.index(b"PK\x01\x02")
    size = 4
    crc = zlib.crc32(content[:size])
    struct.pack_into("<I", raw, 14, crc)
    struct.pack_into("<I", raw, 22, size)
    struct.pack_into("<I", raw, central + 16, crc)
    struct.pack_into("<I", raw, central + 24, size)

    with pytest.raises(ValueError):
        validate_artifact(_payload(raw, "application/zip"))


def _advance(job, *actions):
    for action in actions:
        job = transition(job, action, now=100)
    return job


def _expect_error(code, job, action, **kwargs):
    with pytest.raises(JobError) as raised:
        transition(job, action, **({"now": 100} | kwargs))
    assert raised.value.code == code


def test_job_lease_heartbeat_validation_review_and_completion():
    created = new_job()
    assigned = _advance(created, "ready", "assign")
    token = "1" * 32
    running = transition(assigned, "start", now=100, token=token, ttl=4)
    heartbeat = transition(running, "heartbeat", now=103, token=token, ttl=5)
    assert heartbeat["lease_expires"] == 108
    assert heartbeat["heartbeat_at"] == 103
    result = transition(heartbeat, "validate", now=107, token=token)
    assert result["state"] == "RESULT_VALIDATED" and result["lease_token"] is None
    assert _advance(result, "review", "handoff", "complete")["state"] == "COMPLETED"
    assert created == new_job()


def test_expired_job_recovery_refuses_old_or_early_lease_updates():
    assigned = _advance(new_job(), "ready", "assign")
    old_token, new_token = "1" * 32, "2" * 32
    running = transition(assigned, "start", now=100, token=old_token, ttl=4)
    _expect_error("JOB_PENDING", running, "resume", now=103)
    _expect_error("STALE_REVISION", running, "heartbeat", now=104, token=old_token)

    recovered = transition(running, "resume", now=104)
    assert recovered["state"] == "READY" and recovered["lease_token"] is None
    assert transition(recovered, "resume", now=104) == recovered
    assigned = transition(recovered, "assign", now=104)
    running = transition(assigned, "start", now=104, token=new_token)
    _expect_error("STALE_REVISION", running, "validate", now=105, token=old_token)
    assert transition(running, "validate", now=105, token=new_token)["state"] == "RESULT_VALIDATED"


def test_cancel_fences_running_worker_and_unknown_outcomes_block_recovery():
    assigned = _advance(new_job(), "ready", "assign")
    token = "1" * 32
    _expect_error("STALE_REVISION", assigned, "cancel", token=token)
    running = transition(assigned, "start", now=100, token=token)
    _expect_error("STALE_REVISION", running, "cancel", now=101)
    _expect_error("STALE_REVISION", running, "cancel", now=101, token="2" * 32)
    _expect_error("STALE_REVISION", running, "cancel", now=130, token=token)
    cancelled = transition(running, "cancel", now=101, token=token)
    assert cancelled["state"] == "CANCELLED" and cancelled["lease_token"] is None
    _expect_error("UNSUPPORTED_CAPABILITY", cancelled, "validate", now=102, token=token)
    _expect_error("UNSUPPORTED_CAPABILITY", cancelled, "resume", now=102)

    uncertain = transition(running, "uncertain", now=101)
    assert uncertain["reconcile_required"]
    with pytest.raises(JobError) as raised:
        transition(uncertain, "resume", now=500)
    assert raised.value.code == "INTEGRITY_FAILURE"
    assert raised.value.reason == "JOB_RECONCILIATION_REQUIRED"
    _expect_error("INTEGRITY_FAILURE", uncertain, "cancel", now=500)


def test_authority_block_does_not_grant_resumption_or_completion():
    assigned = _advance(new_job(), "ready", "assign")
    token = "1" * 32
    running = transition(assigned, "start", now=100, token=token)
    result = transition(running, "validate", now=101, token=token)
    blocked = _advance(result, "review", "block_authority")
    _expect_error("BLOCKED_AUTHORITY", blocked, "resume")
    _expect_error("UNSUPPORTED_CAPABILITY", blocked, "complete")
    assert _advance(blocked, "deny")["state"] == "DENIED"


@pytest.mark.parametrize(("updated", "action", "options", "code"), [
    ({}, "start", {"ttl": 0}, "INVALID_INPUT"),
    ({}, "start", {"token": "invalid"}, "INVALID_INPUT"),
    ({}, "start", {"now": -1}, "INVALID_INPUT"),
    ({}, "dispatch", {}, "INVALID_INPUT"),
    ({"lease_expires": 123}, "resume", {}, "INTEGRITY_FAILURE"),
    ({"state": []}, "resume", {}, "INTEGRITY_FAILURE"),
])
def test_job_rejects_invalid_envelopes_clocks_actions_and_tokens(updated, action, options, code):
    assigned = _advance(new_job(), "ready", "assign")
    with pytest.raises(JobError) as raised:
        transition(assigned | updated, action, **({"now": 100} | options))
    assert raised.value.code == code


def test_job_failed_and_assigned_lost_worker_paths_are_distinct():
    assigned = _advance(new_job(), "ready", "assign")
    assert _advance(assigned, "resume")["state"] == "READY"
    token = "1" * 32
    running = transition(assigned, "start", now=100, token=token)
    assert transition(running, "fail", now=101, token=token)["state"] == "FAILED"


def test_job_validation_preserves_valid_envelope_and_rejects_bad_snapshot():
    job = new_job()
    assert validate_job(job) is job
    with pytest.raises(JobError) as raised:
        validate_job(job | {"reconcile_required": True})
    assert raised.value.reason == "JOB_STATE_INTEGRITY"
