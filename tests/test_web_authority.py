# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Compare the native host signer, binder and writer on disposable public proofs."""

import copy
import importlib.util
import json
from pathlib import Path
import sys
import time
from tempfile import TemporaryDirectory

import pytest

from governed_fixtures import GovernedHarness, HUMAN, HumanSigner, delivery, lc, op
import governed_layered as layered

ROOT = Path(__file__).resolve().parents[1]
FABRIC = ROOT / ".ai/runtime/fabric/fabric.py"
_NATURAL_KEY_LOADER = op.trusted_keys


@pytest.fixture
def protected_tmp_path():
    """Use private build paths for actual administrator ancestry checks."""
    root = ROOT / 'build'
    root.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=root, prefix='.authority-test-') as directory:
        yield Path(directory)


@pytest.fixture
def authority_lab(protected_tmp_path, monkeypatch):
    """Keep disposable trust material under the same ancestry required by the relay."""
    tmp_path = protected_tmp_path
    now = [1_800_000_000.0]
    monkeypatch.setattr(time, "time", lambda: now[0])
    trust = tmp_path / "synthetic-trust"
    trust.mkdir(mode=0o700)
    keys = {}
    for purpose, capability in op.PURPOSE_CAPABILITIES.items():
        if purpose not in op.GOVERNED_DECISIONS:
            continue
        fixture = HumanSigner(tmp_path / "external-test-signers" / purpose, monkeypatch)
        ring = fixture.trusted_keys(purpose)
        ring["keys"][0].update(capabilities=[capability], engagements=["authority-fixture"])
        (trust / (purpose + ".json")).write_bytes(op.canonical(ring))
        keys[purpose] = fixture.keys["human"]["private"]
    monkeypatch.setattr(op, "trusted_keys", _NATURAL_KEY_LOADER)
    monkeypatch.setattr(op, "trust_path", lambda purpose=None: trust / (str(purpose) + ".json"))
    return now, keys, trust


def _output_fixture_package(workspace, host, action, subject):
    basis = host.store.evaluate(subject)
    payload = {"action": action, "reason": "Synthetic exact output decision.", "subject": subject,
               "closure_hash": basis["closure_hash"], "authority_proof": lc.ZERO}
    if action == "release":
        payload["acceptance"] = basis["acceptances"][0]
    message = host.message("decision", payload, sender=HUMAN, expected_head=host.store.read().head)
    package = workspace / message["request_id"]
    package.mkdir()
    intent = delivery.action_descriptor(message, host.store.read().policy_digest(message))
    source = package / "intent.json"
    source.write_bytes(lc.canonical(intent))
    request = op.request("delivery-" + action, "Synthetic native protocol fixture", source, host.path,
                         {"intent": intent, "intent_digest": op.sha(source.read_bytes())}, ttl=60)
    (package / "request.json").write_bytes(op.canonical(request))
    (package / "unsigned-message.json").write_bytes(lc.canonical(message))
    return package, request


def _host_sign(monkeypatch, package, request, workspace, key, answer, capsys):
    argv = [str(Path(op.__file__)), "sign", str(package / "request.json"), "--workspace",
            str(workspace), "--key", str(key)]
    monkeypatch.setattr(sys, "argv", argv)
    # This fixture drives the actual console entry point without a host key or interactive human act.
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr("builtins.input", lambda prompt: answer + " " + request["request_id"])
    assert op.main() == 0
    inspection = capsys.readouterr().out
    assert request["request_id"] in inspection and request["request_hash"] in inspection
    return package / "receipts" / (request["request_id"] + ".json")


def _submit_fixture(monkeypatch, capsys, store, bound):
    spec = importlib.util.spec_from_file_location("fixture_fabric_cli", FABRIC)
    fabric = importlib.util.module_from_spec(spec)
    with monkeypatch.context() as isolated:
        isolated.setattr(sys, "path", sys.path.copy())
        spec.loader.exec_module(fabric)
    monkeypatch.setattr(fabric, "FABRIC_DIR", str(store.path.parent))
    exit_code = fabric.main(["submit", store.engagement, "--message", bound["message"],
                             "--authority-proof", bound["proof"]])
    return exit_code, json.loads(capsys.readouterr().out)


@pytest.mark.parametrize("purpose", ["delivery-change", "delivery-accept", "delivery-release"])
def test_native_signer_binding_and_fabric_replay(tmp_path, monkeypatch, capsys, authority_lab, purpose):
    now, keys, trust = authority_lab
    workspace = tmp_path / "synthetic-workspace"
    ledger_root = workspace / "journal"
    if purpose == "delivery-change":
        session, _ = layered.LayeredSession.create(
            home=ledger_root, engagement="authority-fixture", task=b"Review an incident checklist.",
            provider_name="codex", work_item="incident-checklist",
            deadline_ms=int(now[0] * 1000) + 180000, limit_ms=60000)
        issued = session.next()
        subject = issued["prepared"]["members"][0]["packet"]["assignment"]
        proposal = session.prepare_human(
            {"action": "terminate", "reason": "Withdraw the exact fixture assignment.",
             "subjects": [subject], "authority_proof": None}, purpose)
        assert proposal["status"] == "prepared"
        package = Path(proposal["package"])
        request = proposal["request"]
        store = session.store
    else:
        host = GovernedHarness(ledger_root, monkeypatch, engagement="authority-fixture")
        host.bootstrap()
        _, subject, _ = host.qualified_answer()
        if purpose == "delivery-release":
            approval_package, approval_request = _output_fixture_package(workspace, host, "accept", subject)
            approval = _host_sign(monkeypatch, approval_package, approval_request, workspace,
                                  keys["delivery-accept"], "APPROVE", capsys)
            approved = layered.bind_human(approval_package, approval)
            assert _submit_fixture(monkeypatch, capsys, host.store, approved)[0] == 0
        package, request = _output_fixture_package(workspace, host, purpose.removeprefix("delivery-"), subject)
        store = host.store

    before = store.read().head
    refusal = _host_sign(monkeypatch, package, request, workspace, keys[purpose], "DENY", capsys)
    receipt = json.loads(refusal.read_bytes())
    assert op.verify_receipt(request, receipt)["accepted"] is False
    with pytest.raises(delivery.ProtocolError):
        layered.bind_human(package, refusal)
    assert store.read().head == before and not (package / "message.json").exists()
    denial = refusal.with_name("synthetic-public-refusal.json")
    refusal.rename(denial)

    approval = _host_sign(monkeypatch, package, request, workspace, keys[purpose], "APPROVE", capsys)
    signed = json.loads(approval.read_bytes())
    assert op.verify_receipt(request, signed)["accepted"] is True
    other = next(p for p in keys if p != purpose)
    with pytest.raises(delivery.ProtocolError):
        delivery.verify_proof({"request": request, "receipt": signed}, other, int(now[0] * 1000))
    with pytest.raises(ValueError):
        op.verify_receipt(request, {**signed, "key_id": "f" * 64})
    with pytest.raises(ValueError):
        op.verify_receipt(request, {**signed, "signature": "AA=="})

    tampered = copy.deepcopy(request)
    tampered["parameters"]["intent"]["decision"]["reason"] = "Substituted rationale."
    with pytest.raises(ValueError):
        op.verify_receipt(tampered, signed)

    pin = trust / (purpose + ".json")
    original = pin.read_bytes()
    for field, value in (("state", "revoked"), ("engagements", ["elsewhere"]),
                         ("scopes", ["elsewhere"]), ("valid_from_ms", int(now[0] * 1000) + 1)):
        ring = json.loads(original)
        ring["keys"][0][field] = value
        pin.write_bytes(op.canonical(ring))
        with pytest.raises(ValueError):
            layered.bind_human(package, approval)
        assert store.read().head == before
    pin.write_bytes(b'{"schema_version":2}')
    with pytest.raises(ValueError):
        layered.bind_human(package, approval)
    pin.write_bytes(original)
    relocated = trust / "relocated-synthetic-keyring.json"
    pin.rename(relocated)
    pin.symlink_to(relocated)
    with pytest.raises(OSError):
        layered.bind_human(package, approval)
    pin.unlink()
    relocated.rename(pin)

    offset = now[0]
    now[0] = request["expires_at"]
    with pytest.raises(ValueError):
        layered.bind_human(package, approval)
    assert store.read().head == before
    now[0] = offset

    fresh = lc.Store(store.path, store.engagement)
    collision = package / "message.json"
    collision.write_bytes(b'{"synthetic":"conflict"}')
    with pytest.raises((OSError, ValueError)):
        layered.bind_human(package, approval)
    assert fresh.read().head == before
    collision.unlink()
    bound = layered.bind_human(package, approval)
    assert not bound["journal_submitted"] and fresh.read().head == before
    assert Path(bound["proof"]).read_bytes() == op.canonical({"request": request, "receipt": signed})
    assert layered.bind_human(package, approval) == bound
    code, result = _submit_fixture(monkeypatch, capsys, fresh, bound)
    assert code == 0 and result["status"] == "committed"
    cold = lc.Store(store.path, store.engagement)
    assert cold.read().head == result["receipt"]["after_head"] != before
    if purpose == "delivery-change":
        assert cold.read().states[("default", subject["version_id"])]["validity"] != "valid"
    else:
        flag = "accepted" if purpose == "delivery-accept" else "release_eligible"
        assert cold.evaluate(subject)[flag]
    code, replay = _submit_fixture(monkeypatch, capsys, cold, bound)
    assert code == 0 and replay["status"] == "already_committed"
    assert replay["receipt"] == result["receipt"]
    assert cold.read().head == result["receipt"]["after_head"]
    with pytest.raises(ValueError, match="predecessor changed"):
        layered.bind_human(package, approval)

    (tmp_path / "public-parity.json").write_bytes(op.canonical({
        "purpose": purpose, "public_keyring": json.loads(original), "request": request,
        "approval": signed, "refusal": receipt, "native_receipt": result["receipt"],
    }))
