# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Verify that native preparation produces signable output decision packages."""

import json
import os
from pathlib import Path

import pytest

from governed_fixtures import GovernedHarness, delivery, lc, op
import governed_layered as layered
from test_web_authority import _host_sign, _submit_fixture, authority_lab, protected_tmp_path


def test_native_output_packages_sign_bind_and_commit(tmp_path, monkeypatch, capsys, authority_lab):
    _, keys, trust = authority_lab
    workspace = tmp_path / "synthetic-output"
    host = GovernedHarness(workspace / "journal", monkeypatch, engagement="authority-fixture")
    host.bootstrap()
    _, subject, _ = host.qualified_answer()
    for action, flag in (("accept", "accepted"), ("release", "release_eligible")):
        purpose = "delivery-" + action
        basis = host.store.evaluate(subject)
        payload = {"action": action, "reason": "Authorize the exact qualified fixture output.",
                   "subject": subject, "closure_hash": basis["closure_hash"]}
        if action == "release":
            payload["acceptance"], = basis["acceptances"]
        before = host.store.read().head
        prepared = layered.prepare_human_package(host.store, payload, purpose)
        assert prepared["status"] == "prepared"
        assert prepared["authority_granted"] is False
        package = Path(prepared["package"])
        request = prepared["request"]
        assert op.validate_human_intent_request(request) == prepared["intent"]
        assert prepared["intent"]["decision"] == payload
        assert prepared["message"]["expected_head"] == before
        assert request["expires_at"] <= prepared["message"]["expires_at_ms"] / 1000
        approval = _host_sign(monkeypatch, package, request, workspace, keys[purpose], "APPROVE", capsys)
        signed = json.loads(approval.read_bytes())
        with pytest.raises(delivery.ProtocolError):
            delivery.verify_proof({"request": request, "receipt": signed}, "delivery-change",
                                  prepared["message"]["issued_at_ms"])
        if action == "accept":
            replace = os.replace

            def interrupted(source, target):
                if Path(target).name == "message.json":
                    raise OSError("synthetic process interruption")
                return replace(source, target)

            with monkeypatch.context() as fault:
                fault.setattr(os, "replace", interrupted)
                with pytest.raises(OSError, match="synthetic process interruption"):
                    layered.bind_human(package, approval)
            assert (package / "proof.json").is_file()
            assert not (package / "message.json").exists()
            assert host.store.read().head == before
        bound = layered.bind_human(package, approval)
        assert host.store.read().head == before and not host.store.evaluate(subject)[flag]
        committed = _submit_fixture(monkeypatch, capsys, host.store, bound)[1]
        assert committed["status"] == "committed"
        assert _submit_fixture(monkeypatch, capsys, host.store, bound)[1]["status"] == "already_committed"
        assert host.store.evaluate(subject)[flag]
        with pytest.raises(ValueError, match="predecessor changed"):
            layered.bind_human(package, approval)
        (tmp_path / (purpose + "-public-golden.json")).write_bytes(op.canonical({
            "request": request, "receipt": signed, "native_receipt": committed["receipt"],
            "public_keyring": json.loads((trust / (purpose + ".json")).read_bytes()),
        }))


def test_native_output_preparation_rejects_unqualified_basis_and_purpose(tmp_path, monkeypatch, authority_lab):
    host = GovernedHarness(tmp_path, monkeypatch, engagement="authority-fixture")
    host.bootstrap()
    _, subject, _ = host.qualified_answer()
    basis = host.store.evaluate(subject)
    accept = {"action": "accept", "reason": "Synthetic output decision.",
              "subject": subject, "closure_hash": basis["closure_hash"]}
    failures = (
        (accept, "delivery-change"),
        ({**accept, "closure_hash": lc.ZERO}, "delivery-accept"),
        ({**accept, "action": "release", "acceptance": subject}, "delivery-release"),
    )
    for payload, purpose in failures:
        with pytest.raises(delivery.ProtocolError):
            layered.prepare_human_package(host.store, payload, purpose)
    assert not list(tmp_path.glob("*.human"))


def test_output_preparation_requires_enrolled_governing_policy(tmp_path, monkeypatch, authority_lab):
    _, _, trust = authority_lab
    host = GovernedHarness(tmp_path, monkeypatch, engagement="authority-fixture")
    host.bootstrap()
    _, subject, _ = host.qualified_answer()
    accept = {"action": "accept", "reason": "Synthetic output decision.", "subject": subject,
              "closure_hash": host.store.evaluate(subject)["closure_hash"]}
    pin = trust / "delivery-accept.json"
    original = json.loads(pin.read_bytes())
    altered = {**original, "host_policy": {**original["host_policy"],
                                         "routing_policy_ids": ["different-policy"]}}
    pin.write_bytes(op.canonical(altered))
    with pytest.raises(delivery.ProtocolError, match="governing profile"):
        layered.prepare_human_package(host.store, accept, "delivery-accept")
    assert not list(tmp_path.glob("*.human"))

    pin.write_bytes(op.canonical(original))
    prepared = layered.prepare_human_package(host.store, accept, "delivery-accept")
    pin.write_bytes(op.canonical(altered))
    with pytest.raises(delivery.ProtocolError, match="governing profile"):
        op.validate_human_intent_request(prepared["request"])
