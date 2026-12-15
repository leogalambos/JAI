# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Exercise the daemon's read boundary against the real Fabric journal and lock."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import os
from pathlib import Path
import sys
from threading import Event

import pytest

from governed_fixtures import GovernedHarness, delivery, lc

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".ai/setup/web"))

from daemon.native import NativeBinding, NativeBridge, NativeViewError


_ENGAGEMENT = "d3941f25-69f2-4c80-a765-4811d196266f"


@pytest.fixture
def enrolled(tmp_path, monkeypatch):
    harness = GovernedHarness(tmp_path / "native", monkeypatch)
    harness.bootstrap()
    binding = NativeBinding("tenant-a", "subject-a", _ENGAGEMENT, harness.engagement,
                            harness.path.name, harness.scope)
    return harness, binding


def _read_error(bridge, binding, code, reason):
    with pytest.raises(NativeViewError) as failure:
        bridge.status(binding)
    assert failure.value.code == code
    assert failure.value.reason == reason
    assert str(failure.value) == reason


def test_native_status_uses_current_verified_head_after_native_write(enrolled):
    harness, binding = enrolled
    bridge = NativeBridge(harness.directory, (binding,))
    exact = bridge.binding("tenant-a", "subject-a", _ENGAGEMENT)
    assert exact is binding
    first = bridge.status(exact)
    assert first["native_engagement"] == harness.engagement
    assert first["native_scope"] == harness.scope
    assert sum(first["assignment_counts"].values()) == 0

    harness.assignment("fixture-setter", "setter")
    before = harness.path.read_bytes()
    filenames = sorted(harness.directory.iterdir())
    second = bridge.status(exact)
    assert second["native_head"] == harness.store.read().head
    assert second["native_head"] != first["native_head"]
    assert sum(second["assignment_counts"].values()) == 1
    assert harness.path.read_bytes() == before
    assert sorted(harness.directory.iterdir()) == filenames
    assert harness._human_signer is None


def test_verification_projects_exact_native_assessment_without_authority(enrolled):
    harness, binding = enrolled
    subject = harness.input_a
    binding = replace(binding, verification_target=(subject["logical_id"], subject["version_id"]))
    bridge = NativeBridge(harness.directory, (binding,))
    before = harness.path.read_bytes()
    basis = harness.store.current_basis({
        "protocol": delivery.PROTOCOL, "subject": subject, "assessment_scope": harness.scope,
    })
    result = bridge.verify(binding)
    assert result == {"native_head": basis["head"], "subject": subject, "eligibility": {
        key: basis["eligibility"][key] for key in ("qualified", "accepted", "release_eligible")
    }}
    assert not result["eligibility"]["accepted"]
    assert not result["eligibility"]["release_eligible"]
    assert harness.path.read_bytes() == before
    assert harness._human_signer is None


def test_verification_without_an_enrolled_target_is_unavailable(enrolled):
    harness, binding = enrolled
    bridge = NativeBridge(harness.directory, (binding,))
    with pytest.raises(NativeViewError) as failure:
        bridge.verify(binding)
    assert failure.value.code == "UNSUPPORTED_CAPABILITY"
    assert failure.value.reason == "NATIVE_VERIFICATION_TARGET_UNAVAILABLE"


def test_native_view_requires_the_exact_enrolled_tenant_subject_and_object(enrolled):
    harness, binding = enrolled
    bridge = NativeBridge(harness.directory, (binding,))
    assert bridge.binding("tenant-b", binding.subject, binding.engagement) is None
    assert bridge.binding(binding.tenant, "subject-b", binding.engagement) is None
    assert bridge.binding(binding.tenant, binding.subject, "unknown-engagement") is None
    _read_error(bridge, replace(binding), "NOT_FOUND", "NATIVE_VIEW_NOT_FOUND")
    with pytest.raises(ValueError):
        NativeBridge(harness.directory, (binding, replace(binding, engagement="duplicate")))


@pytest.mark.parametrize("filename", ["", "/tmp/bad.jsonl", "../bad.jsonl", "dir/bad.jsonl",
                                      "dir\\bad.jsonl", "bad.jsonl\x00", "a" * 129 + ".jsonl"])
def test_native_enrollment_rejects_nonlocal_or_unbounded_journal_names(enrolled, filename):
    harness, binding = enrolled
    with pytest.raises(ValueError):
        NativeBridge(harness.directory, (replace(binding, relative_ledger=filename),))


def test_native_enrollment_rejects_linked_or_publicly_writable_root(enrolled):
    harness, binding = enrolled
    link = harness.directory.parent / "native-link"
    link.symlink_to(harness.directory, target_is_directory=True)
    with pytest.raises(ValueError):
        NativeBridge(link, (binding,))
    harness.directory.chmod(0o777)
    with pytest.raises(ValueError):
        NativeBridge(harness.directory, (binding,))


@pytest.mark.parametrize("substitution", ["symlink", "hardlink", "fifo"])
def test_native_read_rejects_substituted_nonprivate_journal(enrolled, substitution):
    harness, binding = enrolled
    bridge = NativeBridge(harness.directory, (binding,))
    outside = harness.directory.parent / "outside-journal"
    harness.path.rename(outside)
    original = outside.read_bytes()
    if substitution == "symlink":
        harness.path.symlink_to(outside)
    elif substitution == "hardlink":
        os.link(outside, harness.path)
    else:
        os.mkfifo(harness.path)
    _read_error(bridge, binding, "INTEGRITY_FAILURE", "NATIVE_VIEW_INTEGRITY_FAILURE")
    assert outside.read_bytes() == original


def test_native_read_rejects_linked_blob_directory_when_replaying_cold_history(enrolled):
    harness, binding = enrolled
    outside = harness.directory.parent / "outside-material"
    harness.store.material.rename(outside)
    harness.store.material.symlink_to(outside, target_is_directory=True)
    bridge = NativeBridge(harness.directory, (binding,))
    _read_error(bridge, binding, "INTEGRITY_FAILURE", "NATIVE_VIEW_INTEGRITY_FAILURE")
    assert harness.store.material.is_symlink()


def test_native_read_does_not_conflate_wrong_native_identity_or_unenrolled_scope(enrolled):
    harness, binding = enrolled
    wrong_id = replace(binding, native_id="unknown-native")
    wrong_scope = replace(binding, scope="unregistered-scope")
    _read_error(NativeBridge(harness.directory, (wrong_id,)), wrong_id,
                "INTEGRITY_FAILURE", "NATIVE_VIEW_INTEGRITY_FAILURE")
    _read_error(NativeBridge(harness.directory, (wrong_scope,)), wrong_scope,
                "INTEGRITY_FAILURE", "NATIVE_SCOPE_NOT_VERIFIED")
    assert harness.store.read().engagement == binding.native_id


def test_native_verification_redacts_tampered_journal_after_checkpoint(enrolled):
    harness, binding = enrolled
    bridge = NativeBridge(harness.directory, (binding,))
    assert bridge.status(binding)["native_head"] == harness.store.read().head
    foreign = b"private synthetic diagnostic\n"
    with harness.path.open("ab") as stream:
        stream.write(foreign)
    _read_error(bridge, binding, "INTEGRITY_FAILURE", "NATIVE_VIEW_INTEGRITY_FAILURE")
    assert harness.path.read_bytes().endswith(foreign)


def test_native_writer_lock_returns_pending_and_allows_later_read(enrolled):
    harness, binding = enrolled
    bridge = NativeBridge(harness.directory, (binding,))
    held, release = Event(), Event()

    def writer():
        with lc.store_lock(harness.path):
            held.set()
            assert release.wait(5)

    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(writer)
        try:
            assert held.wait(5)
            _read_error(bridge, binding, "JOB_PENDING", "NATIVE_JOURNAL_BUSY")
        finally:
            release.set()
        future.result()
    assert bridge.status(binding)["native_head"] == harness.store.read().head


@pytest.mark.parametrize("crash_point", ["intent", "append", "receipt"])
def test_native_pending_append_waits_for_native_reconciliation(enrolled, monkeypatch, crash_point):
    harness, binding = enrolled
    bridge = NativeBridge(harness.directory, (binding,))
    control = harness.message("control_event", {
        "event": "renew_control", "previous_context": harness.controller_context,
        "profile_use": {"ref": harness.profile, "use_scope": harness.scope},
    })
    control["context"] = None
    control["message_id"] = delivery.message_id(control)
    before = harness.path.read_bytes()
    before_head = harness.store.read().head
    pending = harness.path.with_name(harness.path.name + ".append-pending")
    unlink = Path.unlink
    append = harness.store._append
    synchronize = harness.store._sync_directory

    def lose_writer_after_intent():
        synchronize()
        raise OSError("Synthetic failure after writing native append intent")

    def lose_writer_after_append(path, *args, **kwargs):
        if path == pending:
            raise OSError("Synthetic failure after appending the journal row")
        return unlink(path, *args, **kwargs)

    def lose_writer_before_receipt(*args, **kwargs):
        append(*args, **kwargs)
        raise OSError("Synthetic failure before the native response")

    with monkeypatch.context() as fault:
        if crash_point == "intent":
            fault.setattr(harness.store, "_sync_directory", lose_writer_after_intent)
        elif crash_point == "append":
            fault.setattr(Path, "unlink", lose_writer_after_append)
        else:
            fault.setattr(harness.store, "_append", lose_writer_before_receipt)
        assert harness.store.submit(control)["status"] == "rejected"

    after_fault = harness.path.read_bytes()
    if crash_point == "intent":
        assert after_fault == before
    else:
        assert after_fault.startswith(before) and len(after_fault.splitlines()) == len(before.splitlines()) + 1
    if crash_point != "receipt":
        intent = pending.read_bytes()
        _read_error(bridge, binding, "JOB_PENDING", "NATIVE_APPEND_REQUIRES_RECONCILIATION")
        assert pending.read_bytes() == intent and harness.path.read_bytes() == after_fault
    else:
        assert not pending.exists() and bridge.status(binding)["native_head"] != before_head

    completion = harness.store.submit(control)
    assert completion["status"] == ("committed" if crash_point == "intent" else "already_committed")
    assert not pending.exists()
    assert bridge.status(binding)["native_head"] == completion["receipt"]["after_head"]
    committed = harness.path.read_bytes()
    assert len(committed.splitlines()) == len(before.splitlines()) + 1
    assert harness.store.submit(control)["status"] == "already_committed"
    assert harness.path.read_bytes() == committed
