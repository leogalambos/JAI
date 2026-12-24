# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Pass existing host receipts through authentication, MCP, assurance and the native Fabric writer."""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
import json
from pathlib import Path

import pytest

from governed_fixtures import GovernedHarness, lc, op
import governed_layered
from test_web_authority import _host_sign, authority_lab, protected_tmp_path
from test_web_authentication import _HEADER, certificate, idp
from test_web_mcp_b0 import _args, _listed, _service, inputs, local, routing_bundle
from test_web_mcp_http import _listener, _request, _result, _rpc, inspector, settings
from assurance.profiles import ENDORSEMENTS
from authority.relay import ReceiptGrant, ReceiptRelay
from daemon.native import NativeBinding, NativeBridge

TOOL = "jai_submit_receipt"
ENGAGEMENT = "a" * 32


@pytest.fixture
def tmp_path(protected_tmp_path):
    """Exercise the native receipt boundary with protected synthetic paths."""
    return protected_tmp_path


@pytest.fixture
def enrolled(tmp_path, authority_lab):
    now, keys, trust = authority_lab
    workspace = tmp_path / "synthetic-host"
    journal = workspace / "journal"
    host = GovernedHarness(journal, None, engagement="authority-fixture")
    host.bootstrap()
    _, subject, _ = host.qualified_answer()
    binding = NativeBinding("tenant-a", "owner", ENGAGEMENT, host.engagement, host.path.name, "default")
    bridge = NativeBridge(journal, (binding,))
    grants = tuple(ReceiptGrant(binding, purpose, op.sha((trust / (purpose + ".json")).read_bytes()))
                   for purpose in ("delivery-accept", "delivery-release"))
    return now, keys, trust, workspace, host.store, subject, ReceiptRelay(bridge, grants)


def _arguments(prepared, receipt):
    message = prepared["message"]
    return _args({"handle": message["request_id"], "expected_head": message["expected_head"],
                  "receipt_json": receipt}, engagement=ENGAGEMENT)


def _signed(workspace, prepared, key, monkeypatch, capsys, answer="APPROVE"):
    receipt = _host_sign(monkeypatch, Path(prepared["package"]), prepared["request"], workspace, key, answer, capsys)
    return receipt.read_text(encoding="utf-8")


def _edited(receipt, **fields):
    return json.dumps(json.loads(receipt) | fields)


def _qualified_b1(host, now):
    host.profiles["fixture-client"] = "B1"
    host.now = int(now)
    host.observed_at = int(now)
    host.carrier = {"kind": "native", "configuration": "configured", "assignment": "a" * 64}
    context_base = host.context

    def context(principal, target):
        context = context_base(principal, target)
        if target.request_sha256 and host.independent_endorsements:
            context["endorsements"] = [
                {"kind": kind, "outcome": "PASS", "request_sha256": target.request_sha256,
                 "reference": "synthetic-" + kind, "expires_at": host.now + 50}
                for kind in sorted(ENDORSEMENTS.get(target.operation, ()))
            ]
        return context

    host.context = context
    host.independent_endorsements = False


def test_mcp_relays_native_acceptance_and_release_with_distinct_assurance_gates(
        settings, certificate, inspector, enrolled, monkeypatch, capsys):
    local, idp = settings
    now, keys, trust, workspace, store, subject, relay = enrolled
    _qualified_b1(local, now[0])
    idp.document["scope"] = "receipt:submit"

    with _listener(settings, certificate, receipt_relay=relay, requests_per_minute=160) as (port, url, service):
        assert _listed(service, _HEADER).keys() == {TOOL}
        assert service._caller(_HEADER)[0].kind == "operator"

        def call(arguments, code=None):
            http, response, _ = _request(port, certificate, _rpc("tools/call", {"name": TOOL, "arguments": arguments}))
            assert http == 200
            return _result(response["result"], code)

        accepted = accepted_args = accepted_head = None
        for action, flag in (("accept", "accepted"), ("release", "release_eligible")):
            purpose = "delivery-" + action
            basis = store.evaluate(subject)
            decision = {"action": action, "reason": "Authorize the exact synthetic output.",
                        "subject": subject, "closure_hash": basis["closure_hash"]}
            if action == "release":
                decision["acceptance"], = basis["acceptances"]
            prepared = governed_layered.prepare_human_package(store, decision, purpose)
            receipt = _signed(workspace, prepared, keys[purpose], monkeypatch, capsys)
            assert f'"issued_at": {now[0]}' in receipt
            args = _arguments(prepared, receipt)
            before = store.read().head
            local.independent_endorsements = False
            call(args, "BLOCKED_AUTHORITY")
            assert not (Path(prepared["package"]) / "proof.json").exists()
            local.independent_endorsements = True
            local.profiles["fixture-client"] = "B0"
            call(args, "BLOCKED_AUTHORITY")
            local.profiles["fixture-client"] = "B1"
            if accepted is not None:
                call(_arguments(prepared, accepted), "BLOCKED_AUTHORITY")
            pin = trust / (purpose + ".json")
            original = pin.read_bytes()
            revoked = json.loads(original)
            revoked["keys"][0]["state"] = "revoked"
            pin.write_bytes(op.canonical(revoked))
            call(args, "BLOCKED_AUTHORITY")
            pin.write_bytes(original)
            assert store.read().head == before and not store.evaluate(subject)[flag]
            applied = _result(inspector("relay-" + action, url, TOOL, args))["data"]
            assert applied["status"] == "applied"
            assert call(args)["data"]["status"] == "already_applied"
            assert store.evaluate(subject)[flag]
            if action == "accept":
                accepted, accepted_args, accepted_head = receipt, args, applied["native_head"]
        assert call(accepted_args)["data"] == {"status": "already_applied", "native_head": accepted_head}


def test_mcp_lifecycle_requires_owned_request_scope_and_current_verified_receipt(
        local, idp, authority_lab, tmp_path, monkeypatch, capsys):
    from test_web_authentication import _auth

    now, keys, trust = authority_lab
    workspace = tmp_path / "synthetic-host"
    journal = workspace / "journal"
    session, _ = governed_layered.LayeredSession.create(
        home=journal, engagement="authority-fixture", task=b"Review an incident checklist.",
        provider_name="codex", work_item="checklist", deadline_ms=int(now[0] * 1000) + 180000, limit_ms=60000)
    assignment = session.next()["prepared"]["members"][0]["packet"]["assignment"]
    store = session.store
    binding = NativeBinding("tenant-a", "owner", ENGAGEMENT, store.engagement, store.path.name, "default")
    bridge = NativeBridge(journal, (binding,))
    pin = trust / "delivery-change.json"
    relay = ReceiptRelay(bridge, (ReceiptGrant(binding, "delivery-change", op.sha(pin.read_bytes())),))
    local.now = local.observed_at = int(now[0])
    idp.enrollment = replace(idp.enrollment, operations=frozenset({TOOL}))
    idp.document["scope"] = "receipt:submit"
    service = _service(local, authenticator=_auth(idp), receipt_relay=relay)
    decision = {"action": "terminate", "reason": "Withdraw the exact synthetic assignment.",
                "subjects": [assignment]}
    prepared = session.prepare_human(decision)
    competing = session.prepare_human(decision)
    receipt = _signed(workspace, prepared, keys["delivery-change"], monkeypatch, capsys)
    other_receipt = _signed(workspace, competing, keys["delivery-change"], monkeypatch, capsys)
    args = _arguments(prepared, receipt)
    before = store.read().head

    def call(arguments, code=None):
        result = service.call_tool(_HEADER, TOOL, arguments)
        if code:
            assert result["error"]["code"] == code, result
        else:
            assert result["status"] == "ok", result
        return result

    idp.document["scope"] = "engagement:write"
    call(args, "FORBIDDEN")
    idp.document["scope"] = "receipt:submit"
    idp.enrollment = replace(idp.enrollment, subject="other")
    idp.document["sub"] = "other"
    call(args, "NOT_FOUND")
    idp.enrollment = replace(idp.enrollment, subject="owner")
    idp.document["sub"] = "owner"
    call(_arguments(prepared, _edited(receipt, signature="AA==")), "BLOCKED_AUTHORITY")
    duplicate = receipt.replace('"accepted": true', '"accepted": false, "accepted": true')
    assert duplicate != receipt
    call(_arguments(prepared, duplicate), "INVALID_INPUT")
    call(_arguments(prepared, _edited(receipt, issued_at=int(now[0]))), "BLOCKED_AUTHORITY")
    now[0] = prepared["request"]["expires_at"]
    call(args, "BLOCKED_AUTHORITY")
    now[0] = float(local.now)
    assert store.read().head == before

    with ThreadPoolExecutor(max_workers=2) as workers:
        results = list(workers.map(call, (args, args)))
    assert {row["data"]["status"] for row in results} == {"applied", "already_applied"}
    assert len({row["data"]["native_head"] for row in results}) == 1
    call(_arguments(competing, other_receipt), "STALE_REVISION")
    call(_arguments(prepared, _edited(receipt, signature="AA==")), "BLOCKED_AUTHORITY")
    state = lc.Store(store.path, store.engagement).read()
    assert state.states[("default", assignment["version_id"])]["validity"] != "valid"
