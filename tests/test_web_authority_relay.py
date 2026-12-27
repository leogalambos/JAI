# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Verify the public receipt relay against disposable native signer and Fabric state."""

from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import sys

import pytest

from governed_fixtures import lc, op
from test_web_authority import _host_sign, authority_lab, protected_tmp_path
import governed_layered

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".ai/setup/web"))

from authority.relay import ReceiptGrant, ReceiptRelay
from daemon.native import NativeBinding, NativeBridge, NativeViewError


@pytest.fixture
def relay_fixture(tmp_path, authority_lab):
    now, keys, trust = authority_lab
    workspace = tmp_path / "synthetic-workspace"
    journal = workspace / "journal"
    session, _ = governed_layered.LayeredSession.create(
        home=journal, engagement="authority-fixture", task=b"Review an incident checklist.",
        provider_name="codex", work_item="incident-checklist",
        deadline_ms=int(now[0] * 1000) + 180000, limit_ms=60000)
    assignment = session.next()["prepared"]["members"][0]["packet"]["assignment"]
    binding = NativeBinding("tenant", "owner", "engagement", session.store.engagement,
                            session.store.path.name, "default")
    bridge = NativeBridge(journal, (binding,))
    purpose = "delivery-change"
    keyring = trust / (purpose + ".json")
    relay = ReceiptRelay(bridge, (ReceiptGrant(binding, purpose, op.sha(keyring.read_bytes())),))
    payload = {"action": "terminate", "reason": "Withdraw the exact fixture assignment.",
               "subjects": [assignment]}
    prepared = session.prepare_human(payload, purpose)
    return session.store, binding, relay, prepared, workspace, keys[purpose], keyring, now


def _submit(fixture, receipt, authorize):
    _, binding, relay, prepared, *_ = fixture
    message = prepared["message"]
    return relay.submit(binding, message["request_id"], message["expected_head"], receipt, authorize)


def _sign(fixture, monkeypatch, capsys, answer):
    _, _, _, prepared, workspace, key, *_ = fixture
    receipt = _host_sign(monkeypatch, Path(prepared["package"]), prepared["request"], workspace,
                         key, answer, capsys)
    return json.loads(receipt.read_bytes())


@pytest.mark.integration
@pytest.mark.security
def test_native_relay_checks_transport_permission_again_for_exact_replay(relay_fixture, monkeypatch, capsys):
    store, binding, relay, prepared, _, _, keyring, _ = relay_fixture
    receipt = _sign(relay_fixture, monkeypatch, capsys, "APPROVE")
    visits = []

    def authorize(purpose, exact, proof, replay):
        visits.append(replay)
        assert purpose == prepared["request"]["kind"]
        assert exact == prepared["request"] and proof == receipt
        return True

    assert relay.binding("tenant", "owner", "engagement") is binding
    with pytest.raises(NativeViewError) as error:
        _submit(relay_fixture, receipt, lambda *args: False)
    assert error.value.code == "FORBIDDEN"
    assert store.read().head == prepared["message"]["expected_head"]
    assert not (Path(prepared["package"]) / "proof.json").exists()
    with ThreadPoolExecutor(max_workers=2) as workers:
        attempts = [workers.submit(_submit, relay_fixture, receipt, authorize) for _ in range(2)]
        results = [attempt.result() for attempt in attempts]
    head = store.read().head
    assert sorted(result["status"] for result in results) == ["already_applied", "applied"]
    assert all(result["native_head"] == head for result in results)
    assert visits == [False, True]
    cold = ReceiptRelay(NativeBridge(store.path.parent, (binding,)),
                        (ReceiptGrant(binding, "delivery-change", op.sha(keyring.read_bytes())),))
    message = prepared["message"]
    retry = cold.submit(binding, message["request_id"], message["expected_head"], receipt, authorize)
    assert retry == {"status": "already_applied", "native_head": head}
    with pytest.raises(NativeViewError) as error:
        _submit(relay_fixture, receipt, lambda *args: False)
    assert error.value.code == "FORBIDDEN"
    assert lc.Store(store.path, store.engagement).read().head == head


@pytest.mark.integration
@pytest.mark.security
def test_native_relay_keeps_rejected_proofs_and_denials_out_of_fabric(relay_fixture, monkeypatch, capsys):
    """Keep the original journal head on refusal, forged input and stale authority."""
    store, binding, relay, prepared, _, _, keyring, now = relay_fixture
    before = store.read().head
    original = keyring.read_bytes()
    refused = _sign(relay_fixture, monkeypatch, capsys, "DENY")
    assert ReceiptRelay.binding(relay, binding.tenant, "foreign", binding.engagement) is None
    message = prepared["message"]
    result = ReceiptRelay.submit(relay, binding, message["request_id"], message["expected_head"],
                                 refused, lambda *args: True)
    assert result == {"status": "denied", "native_head": before}
    assert not (Path(prepared["package"]) / "proof.json").exists()
    forged = dict(refused, accepted=True)
    with pytest.raises(NativeViewError) as error:
        _submit(relay_fixture, forged, lambda *args: True)
    assert error.value.code == "BLOCKED_AUTHORITY"
    keyring.write_bytes(b'{"tampered":true}')
    with pytest.raises(NativeViewError) as error:
        _submit(relay_fixture, refused, lambda *args: True)
    assert error.value.code == "BLOCKED_AUTHORITY"
    keyring.write_bytes(original)
    now[0] = prepared["request"]["expires_at"]
    with pytest.raises(NativeViewError) as error:
        _submit(relay_fixture, refused, lambda *args: True)
    assert error.value.code == "BLOCKED_AUTHORITY"
    assert store.read().head == before


def test_native_relay_preserves_exact_receipt_across_append_reconciliation(relay_fixture, monkeypatch, capsys):
    store, _, _, prepared, *_ = relay_fixture
    receipt = _sign(relay_fixture, monkeypatch, capsys, "APPROVE")
    pending = store.path.with_name(store.path.name + ".append-pending")
    original_unlink = os.unlink

    def interrupt(path, *args, **kwargs):
        if Path(path) == pending:
            raise OSError("synthetic interruption after durable Fabric append")
        return original_unlink(path, *args, **kwargs)

    with monkeypatch.context() as fault:
        fault.setattr(os, "unlink", interrupt)
        with pytest.raises(NativeViewError) as error:
            _submit(relay_fixture, receipt, lambda *args: True)
        assert error.value.code == "JOB_PENDING"
    assert pending.is_file()
    with pytest.raises(NativeViewError) as error:
        _submit(relay_fixture, receipt, lambda *args: True)
    assert error.value.code == "JOB_PENDING"

    package = Path(prepared["package"])
    cold = lc.Store(store.path, store.engagement)
    recovered = cold.submit(op.regular(package / "message.json"), op.regular(package / "proof.json"))
    assert recovered["status"] == "already_committed" and not pending.exists()
    exact = _submit(relay_fixture, receipt, lambda *args: True)
    assert exact == {"status": "already_applied", "native_head": recovered["receipt"]["after_head"]}


def test_native_relay_rejects_an_ordinary_writable_journal(relay_fixture, monkeypatch, capsys):
    store, *_ = relay_fixture
    receipt = _sign(relay_fixture, monkeypatch, capsys, "APPROVE")
    before = store.read().head
    store.path.chmod(0o660)
    with pytest.raises(NativeViewError) as error:
        _submit(relay_fixture, receipt, lambda *args: True)
    assert error.value.code == "INTEGRITY_FAILURE"
    assert store.read().head == before
