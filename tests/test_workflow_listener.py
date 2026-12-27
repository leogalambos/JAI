# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Exercise persistent workflow startup and authenticated writes over the installed SDK."""

from contextlib import closing, contextmanager
from hashlib import sha256
from http.client import HTTPSConnection
import json
import os
from pathlib import Path
import ssl
import sys
from tempfile import TemporaryDirectory
from threading import Event, Thread

import pytest

from test_mcp_package import workflow_package
from test_read_probe import probe, tunnel_certificates, tunnel_probe
from test_web_authentication import certificate, idp
from test_web_assurance import _proof
from test_web_authority import authority_lab
from test_web_authority_relay import _sign, relay_fixture
from test_web_mcp_b0 import _args, inputs, local, routing_bundle
from test_web_mcp_http import _request, _rpc
from test_web_codex_carrier import bound, inventory
from test_web_claude_carrier import boundary as claude_boundary
WEB = Path(__file__).resolve().parents[1] / ".ai/setup/web"
sys.path.insert(0, str(WEB))
from daemon.store import LocalState
import ir
from mcp_b0.registry import tool_matrix
from scoped_qualification import validate_scope
import workflow_listener
from workflow_listener import _build, main


pytestmark = pytest.mark.integration


def _configuration(base, config_path, *, fixture_root=None, native_journals=None):
    pins = base["pins"]
    if fixture_root is None:
        fixture_root = config_path.parent / "workflow-qualification"
        fixture_root.mkdir(mode=0o700)
    fixture = fixture_root / "manifest.json"
    fixture.touch(mode=0o600)
    fixture.write_text(json.dumps({"label": "disposable workflow test", "native_journals": native_journals or {}}))
    config = {key: value for key, value in base.items() if key not in {"profile", "pins", "probe_until"}}
    return config | {
        "schema_version": "jai-web-persistent-workflow/1",
        "scope": {"host": "chatgpt", "surface": "work", "plan": "fixture-plan", "workspace": "fixture-team",
                  "host_version": "fixture-host", "source": pins["source"], "policy": pins["policy"],
                  "artifact": pins["catalogue"], "fixture": sha256(fixture.read_bytes()).hexdigest(),
                  "runtime": None, "carrier": None},
        "listener_until": base["probe_until"], "state_directory": str(fixture_root / "state"),
        "fixture_manifest": str(fixture), "evidence": [], "native": None,
    }


@contextmanager
def _serve(path, secret, sock, idp, *, qualification=True, approved_edge=False):
    listener, _ = _build(path, secret, clock=lambda: idp.now, approved_edge=approved_edge,
                         qualification_fixture=qualification)
    started = Event()
    startup = listener.startup

    async def notify(sockets=None):
        await startup(sockets=sockets)
        started.set()

    listener.startup = notify
    thread = Thread(target=listener.run, kwargs={"sockets": [sock.dup()]}, daemon=True)
    thread.start()
    try:
        assert started.wait(8) and listener.started
        yield
    finally:
        listener.should_exit = True
        thread.join(8)
        assert not thread.is_alive()


def _call(invoke, tool, args, *, error=None):
    status, payload, _ = invoke(_rpc("tools/call", {"name": tool, "arguments": args}))
    assert status == 200 and payload["result"]["isError"] == bool(error), json.dumps(payload)
    envelope = payload["result"]["structuredContent"]
    if error:
        assert envelope["error"]["code"] == error
    return envelope


def _tunnel_request(sock, certificate, message, *, adapter, path="/jai/mcp"):
    context = ssl.create_default_context(cafile=str(certificate[0]))
    if adapter is not None:
        context.load_cert_chain(*adapter)
    with closing(HTTPSConnection("127.0.0.1", sock.getsockname()[1], context=context, timeout=5)) as client:
        headers = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
        client.request("POST", path, json.dumps(message), headers)
        response = client.getresponse()
        return response.status, json.loads(response.read()), response.getheader("WWW-Authenticate")


def test_workflow_doctor_requires_explicit_pinned_disposable_fixture(probe, idp, capsys):
    base, config_path, secret, _, _ = probe
    config = _configuration(base, config_path)
    argv = ["doctor", "--config", str(config_path), "--introspection-secret-file", str(secret)]
    clock = lambda: idp.now
    config_path.write_text(json.dumps(config))
    assert main(argv, clock=clock) == 2
    assert main([*argv, "--qualification-fixture"], clock=clock) == 0
    boundary = json.loads(capsys.readouterr().out.splitlines()[-1])
    assert boundary["mode"] == "oauth"
    for override in (
        {"state_directory": base["state_directory"]},
        {"scope": config["scope"] | {"fixture": "0" * 64}},
        {"scope": config["scope"] | {"runtime": "0" * 64}},
        {"scope": config["scope"] | {"deployment_authentication": boundary | {"boundary_sha256": "0" * 64}}},
        {"listener_until": idp.now},
        {"idp_ca": None},
        {"fixture_manifest": None},
    ):
        config_path.write_text(json.dumps(config | override))
        assert main([*argv, "--qualification-fixture"], clock=clock) == 2
    assert not idp.calls


def test_oauth_persistent_workflow_validates_and_replays_after_transport_restart(probe, idp, certificate):
    base, config_path, secret, sock, (workflow, *_) = probe
    config = _configuration(base, config_path)
    config_path.write_text(json.dumps(config))
    invoke = lambda body: _request(sock.getsockname()[1], certificate, body, target="/jai/mcp")
    with _serve(config_path, secret, sock, idp):
        http, wire, _ = invoke(_rpc("tools/list"))
        assert http == 200 and {"jai_create_engagement", "jai_get_draft", "jai_resume"} <= {
            entry["name"] for entry in wire["result"]["tools"]}
        created = _call(invoke, "jai_create_engagement", _args(
            {"intent": "Continue a checklist", "workflow_id": workflow}, key="create"))
        engagement = created["data"]["engagement_id"]
        args = _args({"draft": "Stored fixture draft"}, engagement=engagement, revision=1, key="result")
        submitted = _call(invoke, "jai_submit_result", args)
        job = submitted["data"]["job"]["job_id"]
        _call(invoke, "jai_submit_receipt", _args(), error="FORBIDDEN")

    with _serve(config_path, secret, sock, idp):
        assert _call(invoke, "jai_submit_result", args) == submitted
        jobs = _call(invoke, "jai_get_draft", _args(engagement=engagement))["data"]["jobs"]
        assert jobs == [job]
        draft = _call(invoke, "jai_get_draft", _args({"job_id": jobs[0]}, engagement=engagement))
        assert draft["data"]["content"] == "Stored fixture draft"
        validate = _args({"action": "validate", "job_id": job}, engagement=engagement, revision=2, key="resume")
        result = _call(invoke, "jai_resume", validate)
        assert result["data"]["job"]["state"] == "RESULT_VALIDATED" and result["revision"] == 3
        idp.document["scope"] = "catalog:read engagement:read"
        _call(invoke, "jai_resume", validate, error="FORBIDDEN")
        status = _call(invoke, "jai_get_status", _args({"job_id": job}, engagement=engagement))
        assert status["revision"] == 3


def test_managed_listener_requires_live_evidence_for_the_exact_deployment(probe, idp, certificate):
    base, config_path, secret, sock, (workflow, *_) = probe
    config = _configuration(base, config_path)
    config_path.write_text(json.dumps(config))
    _, scope = _build(config_path, secret, clock=lambda: idp.now, approved_edge=False, qualification_fixture=True)
    invoke = lambda body: _request(sock.getsockname()[1], certificate, body, target="/jai/mcp")
    config["state_directory"] = str(config_path.parent / "managed-state")
    state = LocalState(Path(config["state_directory"]))
    capabilities = {"activation", "transport-attach", "authentication", "read", "write", "persistence-recovery"}
    evidence = [_proof(cap, scope) | {"observed_at": idp.now - 1, "expires_at": idp.now + 10}
                for cap in sorted(capabilities)]
    config.update(fixture_manifest=None, evidence=evidence)
    config_path.write_text(json.dumps(config))
    with _serve(config_path, secret, sock, idp, qualification=False):
        assert _call(invoke, "jai_create_engagement", _args(
            {"intent": "Managed draft", "workflow_id": workflow}, key="create"))["revision"] == 1
    before = state.snapshot()
    # Keep every other prerequisite qualified while replacing the write witness.
    next(row for row in evidence if row["capability"] == "write")["evidence_class"] = "LOCAL_VERIFIED"
    config_path.write_text(json.dumps(config))
    with _serve(config_path, secret, sock, idp, qualification=False):
        _call(invoke, "jai_create_engagement", _args(
            {"intent": "Unsigned draft", "workflow_id": workflow}, key="create"), error="UNSUPPORTED_CAPABILITY")
    assert state.snapshot() == before


def test_exclusive_tunnel_requires_verified_hop_to_write(tunnel_probe, tunnel_certificates, idp, certificate):
    base, config_path, sock, (workflow, *_) = tunnel_probe
    config = _configuration(base, config_path)
    config_path.write_text(json.dumps(config))
    trust, foreign = tunnel_certificates
    message = _rpc("tools/list")
    with _serve(config_path, None, sock, idp):
        state = LocalState(Path(config["state_directory"]))
        before = state.snapshot()
        for adapter in (None, foreign):
            with pytest.raises(OSError):
                _tunnel_request(sock, certificate, message, adapter=adapter)
        assert state.snapshot() == before
        invoke = lambda body: _tunnel_request(sock, certificate, body, adapter=trust)
        created = _call(invoke, "jai_create_engagement", _args(
            {"intent": "Private persistent checklist", "workflow_id": workflow}, key="create"))
        assert created["revision"] == 1
        idp.now = config["listener_until"]
        assert invoke(message)[0] == 403


@pytest.mark.security
def test_tunnel_listener_relays_only_enrolled_native_lifecycle_receipts(
        tunnel_probe, tunnel_certificates, idp, certificate, relay_fixture, monkeypatch, capsys):
    base, config_path, sock, _ = tunnel_probe
    store, binding, _, prepared, workspace, _, keyring, _ = relay_fixture
    workspace.chmod(0o700)
    config = _configuration(base, config_path, fixture_root=workspace,
                            native_journals={store.path.name: sha256(store.path.read_bytes()).hexdigest()})
    engagement = "ab" * 16
    config["native"] = {"root": str(store.path.parent), "bindings": [{
        "engagement": engagement, "native_id": binding.native_id, "ledger": binding.relative_ledger,
        "scope": binding.scope, "trust_sha256": sha256(keyring.read_bytes()).hexdigest(),
    }]}
    config_path.write_text(json.dumps(config))
    invoke = lambda body: _tunnel_request(sock, certificate, body, adapter=tunnel_certificates[0])
    indirect = store.path.parent / "indirect.jsonl"
    indirect.symlink_to(store.path)
    pipe = store.path.parent / "pipe.jsonl"
    os.mkfifo(pipe)
    for path in (indirect, pipe):
        unsafe = {"root": str(store.path.parent),
                  "bindings": [config["native"]["bindings"][0] | {"ledger": path.name}]}
        config_path.write_text(json.dumps(config | {"native": unsafe}))
        argv = ["doctor", "--qualification-fixture", "--config", str(config_path)]
        assert main(argv, clock=lambda: idp.now) == 2
        assert not Path(config["state_directory"]).exists()
    config_path.write_text(json.dumps(config))
    receipt = _sign(relay_fixture, monkeypatch, capsys, "APPROVE")
    head = prepared["message"]["expected_head"]
    payload = {"handle": prepared["message"]["request_id"], "expected_head": head,
               "receipt_json": json.dumps(receipt)}
    with _serve(config_path, None, sock, idp):
        http, wire, _ = invoke(_rpc("tools/list"))
        assert http == 200 and "jai_submit_receipt" in {entry["name"] for entry in wire["result"]["tools"]}
        _call(invoke, "jai_submit_receipt", _args(payload, engagement="cd" * 16), error="NOT_FOUND")
        forged = payload | {"receipt_json": json.dumps(receipt | {"accepted": False})}
        _call(invoke, "jai_submit_receipt", _args(forged, engagement=engagement), error="BLOCKED_AUTHORITY")
        assert store.read().head == head
        applied = _call(invoke, "jai_submit_receipt", _args(payload, engagement=engagement))["data"]
        assert applied["status"] == "applied" and applied["native_head"] != head
    with _serve(config_path, None, sock, idp):
        replay = _call(invoke, "jai_submit_receipt", _args(payload, engagement=engagement))["data"]
        assert replay == applied | {"status": "already_applied"}
        status = _call(invoke, "jai_get_status", _args(engagement=engagement))["data"]
        assert store.read().head == status["native_head"] == applied["native_head"]


def _write_private(path, value):
    path.touch(mode=0o600)
    path.write_text(json.dumps(value))


def _remote_receipt(scope):
    witnesses = {"provider_documentation", "local_delta", "reused_common", "owner_decision"}
    if scope["profile"] in ("B0", "B1"):
        witnesses.add("native_authority")
    if scope["profile"] == "B1":
        witnesses.update({"governed_product", "native_carrier"})
    return {"schema_version": "jai-web-remote-mcp-product/1", "status": "PASS",
            "acceptance_route": "COMPOSITIONAL", "provider_compatibility": "DOCUMENTED",
            "provider_observation": "NOT_OBSERVED", "scope": scope,
            "witnesses": dict.fromkeys(witnesses, "2" * 64)}


@pytest.mark.parametrize("profile", ["B-read", "B0", "B1"])
def test_remote_product_receipt_is_scope_bound_and_never_promotes_provider_observations(profile):
    import ir
    from scoped_qualification import validate_remote_product

    scope = {"kind": "PRODUCT", "profile": profile, "host": "anthropic", "surface": "claude-web",
             "auth_mode": "oauth", **dict.fromkeys(("source_sha256", "runtime_sha256",
                                                     "tool_schema_sha256", "policy_sha256"), "1" * 64)}
    receipt = _remote_receipt(scope)
    assert validate_remote_product(receipt, scope) == ir._sha(ir.encode(receipt))
    for changed in ({"host": "chatgpt"}, {"profile": "B0" if profile == "B1" else "B1"},
                    {"auth_mode": "private-tunnel-single-user"},
                    {"runtime_sha256": "0" * 64}, {"tool_schema_sha256": "0" * 64}):
        with pytest.raises(ValueError):
            validate_remote_product(receipt, scope | changed)
    for changed in ({"provider_observation": "LIVE_VERIFIED"}, {"provider_compatibility": "UNSUPPORTED"},
                    {"status": "PENDING"}, {"witnesses": {}}):
        with pytest.raises(ValueError):
            validate_remote_product(receipt | changed, scope)


def test_product_scope_binds_exact_runtime_and_tool_schema(monkeypatch):
    """Derive both pins from the serving contract and reject an extra scope field."""
    manifest = workflow_listener.product_runtime_manifest(profile="B0")
    source = ".ai/setup/web/inventory.py"
    assert manifest["source_files"][source] == ir._sha((WEB / "inventory.py").read_bytes())
    monkeypatch.setattr(workflow_listener, "product_runtime_manifest", lambda *, profile: manifest)
    runtime = workflow_listener.product_runtime_digest(profile="B0")
    assert runtime == ir._sha(ir.encode(manifest))
    operations = tool_matrix()["operations"]
    tools = {name: operations[name]["tool"] for name in workflow_listener._OPERATIONS | {"jai_submit_receipt"}}
    schema = workflow_listener.product_tool_schema_digest()
    assert schema == ir._sha(ir.encode(tools))
    scope = {"schema_version": "jai-web-qualification-scope/1", "kind": "PRODUCT", "profile": "B0",
             "host": "chatgpt", "surface": "work", "auth_mode": "private-tunnel-single-user",
             "source_sha256": "a" * 64, "policy_sha256": "b" * 64,
             "runtime_sha256": runtime, "tool_schema_sha256": schema}
    assert validate_scope(scope) == ir._sha(ir.encode(scope))
    with pytest.raises(ValueError, match="invalid qualification scope identity"):
        validate_scope(scope | {"extra": True})


def test_native_carrier_route_requires_exact_observed_configured_provider():
    """Carrier evidence cannot be substituted across models, accounts or providers."""
    from scoped_qualification import validate_carrier_route
    import ir

    pins = {"provider": "claude", "configuration_sha256": "a" * 64,
            "carrier_sha256": "b" * 64, "native_carrier_sha256": "c" * 64}
    receipt = {"schema_version": "jai-web-native-carrier-route/1", "provider_observation": "LIVE_VERIFIED", **pins}
    assert validate_carrier_route(receipt, **pins) == ir._sha(ir.encode(receipt))
    for changed in ({"provider": "codex"}, {"configuration_sha256": "d" * 64},
                    {"carrier_sha256": "e" * 64}, {"native_carrier_sha256": "f" * 64},
                    {"provider_observation": "NOT_OBSERVED"}, {"extra": True}):
        with pytest.raises(ValueError):
            validate_carrier_route(receipt | changed, **pins)
    with pytest.raises(ValueError):
        validate_carrier_route(receipt | {"configuration_sha256": ""}, **(pins | {"configuration_sha256": ""}))


@pytest.mark.parametrize("provider", ["codex", "claude"])
def test_native_carrier_settings_are_explicit_and_closed(provider, tmp_path):
    """Carrier settings depend on the execution provider alone and reject route overrides."""
    from carrier.claude import ClaudeLaunchContext
    from carrier.codex import CodexLaunchContext
    from workflow_listener import _carrier_settings

    settings = {name: str(tmp_path / name) for name in ("binary", "home", "workspace")}
    settings.update(binary_sha256="1" * 64, account_sha256="2" * 64, interface_version="2.1.285",
                    max_tokens=5000, max_reworks=0, max_concurrent=1, max_turn_seconds=30, limits={})
    if provider == "codex":
        settings["codex_home"] = str(tmp_path / "codex-home")
        expected = CodexLaunchContext
        assert _carrier_settings(settings)[0] == "codex"
    else:
        settings.update(provider="claude", backend=str(tmp_path / "backend"), backend_sha256="3" * 64)
        expected = ClaudeLaunchContext
    selected, context, limits = _carrier_settings(settings | {"provider": provider})
    assert selected == provider and type(context) is expected and limits.max_concurrent == 1
    for changed in ({"provider": "unknown"}, {"provider": "claude" if provider == "codex" else "codex"},
                    {"model": "request-supplied"}, {"max_tokens": 0}, {"max_concurrent": 65},
                    {"home": "relative"}):
        with pytest.raises(ValueError):
            _carrier_settings(settings | changed)


@pytest.fixture
def admin_approval(monkeypatch):
    """Use actual protected-path checks under a temporary simulated administrator anchor."""
    from authentication import workflow_admission

    root = Path(__file__).resolve().parents[1] / "build"
    root.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=root, prefix=".workflow-admin-test-") as directory:
        approval = Path(directory) / "admin-approval.json"
        monkeypatch.setattr(workflow_admission, "_APPROVAL", approval)
        monkeypatch.setattr(workflow_admission, "_ADMIN_UID", os.getuid())
        yield approval


@pytest.mark.security
@pytest.mark.parametrize("profile,surface", [("B-read", "claude-web"), ("B0", "claude-web"),
                                             ("B-read", "claude-code")])
def test_remote_oauth_mcp_connection_admission_profile_and_revocation(
        profile, surface, probe, idp, certificate, admin_approval, monkeypatch, capsys, request):
    """Use a local IdP and TLS to exercise hosted and local client boundaries offline."""
    import ir
    import workflow_listener as listener
    from authentication import workflow_admission

    base, config_path, secret, sock, (workflow, engagement, _, _, _) = probe
    config = _configuration(base, config_path)
    config.pop("fixture_manifest")
    config.pop("evidence")
    product_path = config_path.parent / "remote-product.json"
    path = "/jai/read/mcp" if profile == "B-read" else "/jai/workflows/mcp"
    hosted = surface == "claude-web"
    host = "mcp.example.invalid" if hosted else f"127.0.0.1:{sock.getsockname()[1]}"
    resource = "https://" + host + path
    config.update(schema_version="jai-web-mcp-remote/1", profile=profile,
                  connection={"id": "fixture-claude-connection", "access_boundary_sha256": "a" * 64},
                  product_receipt=str(product_path), state_directory=base["state_directory"])
    for member in ("canonical-ir.json", "ir-manifest.json"):
        (Path(config["ir_directory"]) / member).chmod(0o600)
    config["scope"].update(host="anthropic", surface=surface, fixture="2" * 64, host_version="unobserved")
    config["deployment"].update(resource=resource, exposure="https-proxy" if hosted else "loopback")
    idp.document.update(aud=resource, client_id="claude-fixture-client", exp=config["listener_until"] + 100)
    config["enrollment"]["client_id"] = "claude-fixture-client"
    if profile == "B0":
        relay_fixture = request.getfixturevalue("relay_fixture")
        store, binding, _, prepared, _, _, keyring, _ = relay_fixture
        native_engagement = "ab" * 16
        config["native"] = {"root": str(store.path.parent), "bindings": [{
            "engagement": native_engagement, "native_id": binding.native_id, "ledger": binding.relative_ledger,
            "scope": binding.scope, "trust_sha256": sha256(keyring.read_bytes()).hexdigest(),
        }]}
    _write_private(config_path, config)
    clock = lambda: idp.now
    argv = ["--config", str(config_path), "--introspection-secret-file", str(secret)]
    if hosted:
        argv.append("--approved-edge")
    # Pin the actual installed runtime once; subsequent startup permutations reuse this immutable test input.
    assert main(["runtime-manifest", *argv], clock=clock) == 0
    runtime = json.loads(capsys.readouterr().out)
    assert ".ai/setup/web/adapters/anthropic.py" in runtime["source_files"]
    monkeypatch.setattr(listener, "product_runtime_manifest", lambda **kwargs: runtime)
    assert main(["product-scope", *argv], clock=clock) == 0
    product_scope = json.loads(capsys.readouterr().out)
    product = _remote_receipt(product_scope)
    _write_private(product_path, product)
    assert main(["admission-scope", *argv], clock=clock) == 0
    admission = json.loads(capsys.readouterr().out)
    assert admission["profile"] == profile and admission["runtime_sha256"] == ir._sha(ir.encode(runtime))
    assert not idp.calls
    approval = admin_approval.parent / ("remote-read.json" if profile == "B-read" else "remote-workflow.json")
    monkeypatch.setattr(workflow_admission, "_REMOTE_READ_APPROVAL" if profile == "B-read"
                        else "_REMOTE_WORKFLOW_APPROVAL", approval)
    grant = {key: admission[key] for key in ("profile", "deployment_sha256", "product_sha256",
                                             "access_boundary_sha256", "service_uid")}
    grant.update(schema_version="jai-web-remote-mcp-admission/1", decision="APPROVE",
                 approved_from=idp.now, approved_until=config["listener_until"])
    assert main(["doctor", *argv], clock=clock) == 2
    _write_private(admin_approval, grant)
    assert main(["doctor", *argv], clock=clock) == 2
    _write_private(approval, grant)
    if hosted:
        assert main(["doctor", *argv[:-1]], clock=clock) == 2
    wrong_transport = (f"https://127.0.0.1:{sock.getsockname()[1]}{path}", "loopback") if hosted else (
        "https://mcp.example.invalid" + path, "https-proxy")
    for changed in ({"connection": config["connection"] | {"id": "different"}},
                    {"scope": config["scope"] | {"surface": "claude-cowork"}},
                    {"enrollment": config["enrollment"] | {"client_id": "other-client"}},
                    {"profile": "B1"}, {"deployment": config["deployment"] | {
                        "resource": wrong_transport[0], "exposure": wrong_transport[1]}}):
        _write_private(config_path, config | changed)
        assert main(["doctor", *argv], clock=clock) == 2
    _write_private(config_path, config)
    grant_wrong = grant | {"profile": "B0" if profile == "B-read" else "B-read"}
    _write_private(approval, grant_wrong)
    assert main(["doctor", *argv], clock=clock) == 2
    _write_private(approval, grant)
    assert main(["doctor", *argv], clock=clock) == 0
    capsys.readouterr()
    assert not idp.calls

    def invoke(body, *, headers=None, method="POST", target=path):
        return _request(sock.getsockname()[1], certificate, body,
                        headers={"Host": host, **(headers or {})}, method=method, target=target)

    discovery = _rpc("tools/list")
    with _serve(config_path, secret, sock, idp, qualification=False, approved_edge=hosted):
        status, metadata, _ = invoke(b"", headers={"Authorization": None}, method="GET",
                                     target="/.well-known/oauth-protected-resource" + path)
        assert status == 200 and metadata["resource"] == resource
        assert ("engagement:write" in metadata["scopes_supported"]) == (profile == "B0")
        assert invoke(discovery, headers={"Authorization": None, "X-User": "owner"})[0] == 401
        status, initial, _ = invoke(_rpc("initialize", {"protocolVersion": "2025-11-25", "capabilities": {},
                                    "clientInfo": {"name": "untrusted-provider-label", "version": "1"}}))
        assert status == 200 and initial["result"]["protocolVersion"] == "2025-11-25"
        listed = {tool["name"] for tool in invoke(discovery)[1]["result"]["tools"]}
        assert listed == set(listener._remote_operations(config))
        _call(invoke, "jai_list_workflows", _args())
        assert _call(invoke, "jai_get_status", _args(engagement=engagement))["status"] == "ok"
        claims = idp.document.copy()
        for changed in ({"aud": "https://other.invalid"}, {"client_id": "openai-fixture"}, {"sub": "other"}):
            idp.document.update(changed)
            assert invoke(discovery, headers={"X-JAI-Provider": "anthropic"})[0] == 401
            idp.document = claims.copy()
        create = _args({"intent": "Test Claude connector", "workflow_id": workflow}, key="remote-create")
        if profile == "B-read":
            _call(invoke, "jai_create_engagement", create, error="FORBIDDEN")
            _call(invoke, "jai_submit_receipt", _args(), error="FORBIDDEN")
            idp.document["scope"] = "engagement:write receipt:submit"
            assert invoke(discovery)[1]["result"]["tools"] == []
            idp.document = claims.copy()
        else:
            created = _call(invoke, "jai_create_engagement", create)
            remote_engagement = created["data"]["engagement_id"]
            draft_args = _args({"draft": "Remote fixture draft"}, engagement=remote_engagement, key="submit", revision=1)
            submitted = _call(invoke, "jai_submit_result", draft_args)
            job = submitted["data"]["job"]["job_id"]
            receipt = _sign(relay_fixture, monkeypatch, capsys, "APPROVE")
            head = prepared["message"]["expected_head"]
            payload = {"handle": prepared["message"]["request_id"], "expected_head": head,
                       "receipt_json": json.dumps(receipt)}
            idp.document["scope"] = "catalog:read engagement:read"
            _call(invoke, "jai_create_engagement", create, error="FORBIDDEN")
            _call(invoke, "jai_submit_receipt", _args(payload, engagement=native_engagement), error="FORBIDDEN")
            assert store.read().head == head
            idp.document = claims.copy()
            apply = _call(invoke, "jai_submit_receipt", _args(payload, engagement=native_engagement))["data"]
            assert apply["status"] == "applied" and apply["native_head"] != head
        for operation in ("jai_dispatch", "accept", "release"):
            _call(invoke, operation, _args(), error="UNSUPPORTED_CAPABILITY")
        approval.unlink()
        assert invoke(discovery)[0] == 401
    _write_private(approval, grant)
    with _serve(config_path, secret, sock, idp, qualification=False, approved_edge=hosted):
        if profile == "B0":
            assert _call(invoke, "jai_create_engagement", create) == created
            assert _call(invoke, "jai_submit_result", draft_args) == submitted
            draft = _call(invoke, "jai_get_draft", _args({"job_id": job}, engagement=remote_engagement))
            assert draft["data"]["content"] == "Remote fixture draft"
            result = _call(invoke, "jai_resume", _args({"action": "validate", "job_id": job},
                           engagement=remote_engagement, revision=2, key="validate"))
            assert result["data"]["job"]["state"] == "RESULT_VALIDATED"
        idp.now = config["listener_until"]
        assert invoke(discovery)[0] == 401


@pytest.mark.parametrize("remote", [False, True])
@pytest.mark.parametrize("execution_provider", ["codex", "claude"])
def test_governed_listener_admits_exact_release_enrolls_and_dispatches(
        remote, execution_provider, tunnel_probe, probe, idp, admin_approval, monkeypatch, capsys, tmp_path, request):
    """Run the changed managed native serving path with a scripted provider and isolated approval."""
    import ir
    import mcp_binding
    import mcp_package
    import packaging_archive
    import workflow_listener as listener
    from authentication import workflow_admission
    from carrier.contracts import document_digest
    from scoped_qualification import validate_completion, validate_scope
    from test_web_release_readiness import _scoped_governed

    if execution_provider == "codex":
        worker = request.getfixturevalue("bound")
        invocation, deadline = worker.invocation, worker.launch["deadline"]
        capability_pin = document_digest("capabilities", worker.adapter.capabilities())
        dispatch_count = lambda: worker.peer.methods.count("turn/start")
        paths = ("binary", "home", "codex_home", "workspace")
        pins = ("binary_sha256", "account_sha256", "interface_version")
    else:
        worker = request.getfixturevalue("claude_boundary")
        invocation, deadline = worker.binding.invocation, worker.deadline
        capability_pin = worker.capability_pin
        dispatch_count = lambda: len(worker.invocations)
        paths = ("binary", "home", "workspace", "backend")
        pins = ("binary_sha256", "account_sha256", "interface_version", "backend_sha256")

    secret = None
    if remote:
        base, config_path, secret, sock, _ = probe
    else:
        base, config_path, _, _ = tunnel_probe
    config = _configuration(base, config_path)
    root = Path(__file__).resolve().parents[1]
    plan, adapter, options = mcp_package.package_plan(root, profile="B1", governed_candidate=True)
    package = packaging_archive.build(plan, adapter, **options)
    from io import BytesIO
    from zipfile import ZipFile
    with ZipFile(BytesIO(package.archive)) as packed:
        capability = ir._decode(packed.read(adapter.capability_path))
    runtime = listener.product_runtime_manifest(profile="B1")
    with pytest.raises(ValueError, match="invalid workflow runtime profile"):
        listener.product_runtime_digest(profile="invalid")
    monkeypatch.setattr(listener, "product_runtime_manifest", lambda *, profile="B0": runtime)
    runtime_pin = listener.product_runtime_digest(profile="B1")
    assert runtime_pin == ir._sha(ir.encode(runtime))
    # Test the actual permission separation in the new startup without any
    # new signature or provider operation. The old native signer/verifier
    # tests cover the purpose-specific cryptographic checks themselves.
    trust = admin_approval.parent / "public-trust"
    trust.mkdir(mode=0o700)
    trust_pins = {}
    import operator_actions
    for purpose in listener._GOVERNED_PURPOSES:
        path = trust / (purpose + ".json")
        path.write_text(purpose)
        path.chmod(0o600)
        trust_pins[purpose] = sha256(path.read_bytes()).hexdigest()
    monkeypatch.setattr(operator_actions, "trust_path", lambda purpose=None: trust / (purpose + ".json"))
    monkeypatch.setattr(workflow_admission, "_GOVERNED_APPROVAL", admin_approval)
    if remote:
        monkeypatch.setattr(workflow_admission, "_REMOTE_GOVERNED_APPROVAL", admin_approval)

    _, product, distribution, typed = _scoped_governed()
    records = {record["task_id"]: record for record in typed.values()}
    external = capability["external_runtime"]
    ingress = {key: value for key, value in external["source_files"].items()
               if "/authentication/" in key or key.endswith("/mcp_b0/ingress.py")}
    product.update(source_sha256=capability["source_sha256"], policy_sha256=capability["policy_sha256"],
                   runtime_sha256=ir._sha(ir.encode(external)),
                   tool_schema_sha256=ir._sha(ir.encode(capability["tools"])),
                   dependency_sha256=ir._sha(ir.encode(external["admitted_direct_versions"])),
                   ingress_sha256=ir._sha(ir.encode(ingress)))
    distribution.update(product_scope_sha256=validate_scope(product), artifact_sha256=package.sha256,
                        binding_contract_sha256=capability["binding_contract_sha256"])
    for name in ("mcp-host-support", "native-carrier", "trusted-admission"):
        records[name]["scope"] = product
    for name in ("mcp-production", "installer-verification"):
        records[name]["scope"] = distribution
    records["trusted-admission"]["witnesses"]["native_carrier"] = validate_completion(records["native-carrier"])
    records["mcp-production"]["witnesses"]["product"] = validate_completion(records["mcp-host-support"])
    records["installer-verification"]["witnesses"]["distribution"] = validate_completion(records["mcp-production"])
    release_evidence = {"schema_version": "jai-web-distribution-release-evidence/2", "scope": distribution,
        "verified_at": worker.now - 1, "expires_at": worker.now + 30,
        "predecessors": {name: validate_completion(record) for name, record in records.items()},
        "criteria": dict.fromkeys("ABCDEFGH", "f" * 64) | {
            "C": validate_completion(records["mcp-production"]), "D": validate_completion(records["native-carrier"]),
            "E": records["trusted-admission"]["witnesses"]["authority_parity"]}}
    records["release-qualification"] = {"schema_version": "jai-web-distribution-release-completion/2",
        "task_id": "release-qualification", "scope": distribution, "status": "PASS",
        "installer_sha256": validate_completion(records["installer-verification"]),
        "qualification_evidence_sha256": ir._sha(ir.encode(release_evidence))}
    records["release-evidence"] = release_evidence
    qualification_path = tmp_path / "qualification.json"
    _write_private(qualification_path, records)
    runtime_path = tmp_path / "runtime.json"
    _write_private(runtime_path, runtime)
    runtime_path.write_bytes(ir.encode(runtime))
    engagement = "b" * 32
    settings = {key: str(getattr(worker.context, key)) for key in paths}
    settings.update({key: getattr(worker.context, key) for key in pins})
    settings.update(max_tokens=5000, max_reworks=0, max_concurrent=1, max_turn_seconds=30, limits={})
    if remote or execution_provider != "codex":
        settings["provider"] = execution_provider
    config.update(schema_version="jai-web-governed-workflow/1", qualification=str(qualification_path),
                  tunnel_id="fixture-governed-tunnel", binding_path=None, fixture_manifest=None,
                  state_directory=str(tmp_path / "managed-governed"), listener_until=worker.now + 30,
                  carrier=settings, native={"root": str(worker.session.store.path.parent), "bindings": [{
                      "engagement": engagement, "native_id": worker.session.store.engagement,
                      "ledger": worker.session.store.path.name, "scope": "default", "trust_sha256": trust_pins,
                      "session_sha256": sha256(worker.session.locator.read_bytes()).hexdigest()}]})
    config["deployment"]["resource"] = config["deployment"]["resource"].replace("/jai/mcp", "/jai/governed/mcp")
    config["scope"].update(fixture=records["mcp-host-support"]["witnesses"]["local_delta"],
                           carrier=capability_pin)
    if remote or execution_provider != "codex":
        records["carrier-route"] = {
            "schema_version": "jai-web-native-carrier-route/1", "provider": execution_provider,
            "configuration_sha256": ir._sha(ir.encode(config["carrier"])),
            "carrier_sha256": config["scope"]["carrier"],
            "native_carrier_sha256": validate_completion(records["native-carrier"]),
            "provider_observation": "LIVE_VERIFIED",
        }
        _write_private(qualification_path, records)
    if remote:
        config.pop("binding_path")
        config.pop("tunnel_id")
        product_path = tmp_path / "remote-governed-product.json"
        config.update(schema_version="jai-web-governed-remote/1", product_receipt=str(product_path),
                      connection={"id": "fixture-remote-connection", "access_boundary_sha256": "a" * 64},
                      secret_until=worker.now + 50)
        config["scope"].update(host="anthropic", surface="claude-code", fixture="2" * 64)
        product_scope = listener._remote_product_scope(config | {"profile": "B1"}, runtime_pin,
                                                       listener._GOVERNED_OPERATIONS)
        remote_product = _remote_receipt(product_scope)
        remote_product["witnesses"].update(governed_product=validate_completion(records["mcp-host-support"]),
            native_carrier=validate_completion(records["native-carrier"]),
            native_authority=records["mcp-host-support"]["witnesses"]["native_authority"])
        _write_private(product_path, remote_product)
        idp.now = worker.now
        from assurance.profiles import OPERATIONS
        idp.document.update(aud=config["deployment"]["resource"], iat=worker.now - 1, nbf=worker.now - 1,
                            exp=config["listener_until"] + 10,
                            scope=" ".join({OPERATIONS[name].scope for name in listener._GOVERNED_OPERATIONS}))
    else:
        config["tunnel"]["connection_id"] = "plugin_asdk_app_" + "b" * 32
    _write_private(config_path, config)
    clock = lambda: worker.now
    args = ["--config", str(config_path)]
    if remote:
        args += ["--introspection-secret-file", str(secret)]
    assert main(["runtime-manifest", *args], clock=clock) == 0
    assert ir._sha(ir.encode(json.loads(capsys.readouterr().out))) == runtime_pin
    assert main(["admission-scope", *args], clock=clock) == 0
    preflight = json.loads(capsys.readouterr().out)
    assert preflight["runtime_sha256"] == runtime_pin
    assert not Path(config["state_directory"]).exists()
    if "carrier-route" in records:
        _write_private(qualification_path, {name: record for name, record in records.items() if name != "carrier-route"})
        assert main(["admission-scope", *args], clock=clock) == 2
        _write_private(qualification_path, records | {"carrier-route": records["carrier-route"] |
            {"provider_observation": "NOT_OBSERVED"}})
        assert main(["admission-scope", *args], clock=clock) == 2
        capsys.readouterr()
        _write_private(qualification_path, records)
    stale_evidence = release_evidence | {"expires_at": worker.now}
    _write_private(qualification_path, records | {"release-evidence": stale_evidence,
        "release-qualification": records["release-qualification"] |
            {"qualification_evidence_sha256": ir._sha(ir.encode(stale_evidence))}})
    assert main(["admission-scope", *args], clock=clock) == 2
    capsys.readouterr()
    _write_private(qualification_path, records)
    if not remote:
        observed = {"schema_version": "jai-chatgpt-mcp-registration/3", "host": "chatgpt", "surface": "work",
                "profile": "B1", "artifact_sha256": package.sha256, "product_sha256": preflight["product_sha256"],
                "runtime_sha256": runtime_pin, "source_sha256": config["scope"]["source"],
                "policy_sha256": config["scope"]["policy"], "catalogue_sha256": config["scope"]["artifact"],
                "workspace_sha256": ir._sha(config["scope"]["workspace"].encode()),
                "owner_sha256": ir._sha(config["enrollment"]["subject"].encode()),
                "deployment_authentication": preflight["deployment_authentication"], "plan": config["scope"]["plan"],
                "access_evidence_sha256": config["tunnel"]["access_boundary_sha256"],
                "connection_id": config["tunnel"]["connection_id"], "tunnel_id": config["tunnel_id"],
                "observed_at": worker.now, "expires_at": config["listener_until"],
                "acquisition": "chatgpt-registered-mcp-browser-url", "workspace_type": "Test",
                "host_version": config["scope"]["host_version"], "state_sha256": "5" * 64,
                "binding_contract_sha256": distribution["binding_contract_sha256"]}
        observation_path, approved_path = tmp_path / "observation.json", tmp_path / "approved.json"
        _write_private(observation_path, observed)
        approved = {key: value for key, value in observed.items()
                if key not in {"acquisition", "observed_at", "expires_at", "schema_version"}}
        approved.update(schema_version="jai-chatgpt-mcp-deployment-scope/3", approved_from=worker.now,
                    approved_until=config["listener_until"])
        _write_private(approved_path, approved)
        binding_files = mcp_binding.prepare(package, observation_path, ir._sha(observation_path.read_bytes()),
            deployment_scope=approved_path, scope_sha256=ir._sha(approved_path.read_bytes()),
            runtime_manifest=runtime_path, now=worker.now)
        binding_path = tmp_path / "private-binding"
        mcp_binding.write_private(binding_path, binding_files)
        config["binding_path"] = str(binding_path / "binding.json")
        _write_private(config_path, config)
    assert main(["admission-scope", *args], clock=clock) == 0
    target = json.loads(capsys.readouterr().out)
    assert main(["doctor", *args], clock=clock) == 2
    assert not Path(config["state_directory"]).exists()
    capsys.readouterr()
    grant = {key: target[key] for key in ("deployment_sha256", "product_sha256", "access_boundary_sha256",
                                         "service_uid", "qualification_sha256")}
    grant.update(schema_version="jai-web-governed-admission/2", decision="APPROVE",
                 approved_from=worker.now, approved_until=config["listener_until"])
    if remote:
        assert target["profile"] == "B1"
        grant.update(schema_version="jai-web-remote-governed-admission/1", profile=target["profile"])
    _write_private(admin_approval, grant)
    # A legacy product-only approval must not unlock managed execution.
    _write_private(admin_approval, {key: value for key, value in grant.items() if key != "qualification_sha256"}
                   | {"schema_version": "jai-web-governed-admission/1"})
    assert main(["doctor", *args], clock=clock) == 2
    capsys.readouterr()
    _write_private(admin_approval, grant)
    manifest_path = Path(config["ir_directory"]) / "ir-manifest.json"
    manifest_path.chmod(0o644)
    assert main(["doctor", *args], clock=clock) == 2
    assert not Path(config["state_directory"]).exists()
    capsys.readouterr()
    manifest_path.chmod(0o600)
    if execution_provider == "claude":
        nested_state = worker.context.home / "service-state"
        _write_private(config_path, config | {"state_directory": str(nested_state)})
        with pytest.raises(ValueError, match="login directory contains protected deployment resources"):
            _build(config_path, secret, clock=clock, approved_edge=False)
        assert not nested_state.exists()
        _write_private(config_path, config)
    _, issued = _build(config_path, secret, clock=clock, approved_edge=False,
                       job_action=("enroll", engagement, invocation, deadline))
    assert len(issued["job_id"]) == 32 and dispatch_count() == 0
    assembled = {}
    original_app = listener.create_app

    def capture_app(deployment, auth, service, **options):
        assembled.update(auth=auth, service=service)
        return original_app(deployment, auth, service, **options)

    monkeypatch.setattr(listener, "create_app", capture_app)
    assert main(["doctor", *args], clock=clock) == 0
    capsys.readouterr()
    service, auth = assembled["service"], assembled["auth"]
    token = "Bearer synthetic-access-handle" if remote else auth.transport_proof()
    assert set(tool["name"] for tool in service.list_tools(token)["data"]["tools"]) == set(capability["tools"])
    job = _args({"job_id": issued["job_id"], "revision": issued["revision"]}, engagement=engagement)
    assert service.call_tool(token, "jai_job_status", job)["status"] == "ok"
    assert service.call_tool(token, "jai_dispatch", job | {"engagement_id": "a" * 32})["status"] == "error"
    assert service.call_tool(token, "jai_dispatch", job | {"payload": job["payload"] | {
        "provider": "claude" if execution_provider == "codex" else "codex"}})["status"] == "error"
    if remote:
        def invoke(body, *, headers=None):
            return _request(sock.getsockname()[1], (Path(config["tls_certificate"]), Path(config["tls_key"])),
                            body, headers=headers, target="/jai/governed/mcp")

        with _serve(config_path, secret, sock, idp, qualification=False):
            assert invoke(_rpc("tools/list"), headers={"Authorization": None})[0] == 401
            response = invoke(_rpc("tools/list"))
            assert response[0] == 200 and {tool["name"] for tool in response[1]["result"]["tools"]} == set(capability["tools"])
            _call(invoke, "jai_dispatch", job | {"payload": job["payload"] | {"provider": "claude"}}, error="INVALID_INPUT")
            result = _call(invoke, "jai_dispatch", job)
    else:
        result = service.call_tool(token, "jai_dispatch", job)
    assert result["status"] == "ok", result
    assert result["data"]["capture_sha256"]
    assert service.call_tool(token, "jai_cancel_job", job)["data"] == result["data"]
    assert dispatch_count() == 1
    # Exercise the new managed authorization callback at the already verified
    # native binder boundary. This test deliberately performs no signing and
    # no Fabric authority effect; those are separately qualified mechanisms.
    effects = []
    purpose, action = "delivery-change", "terminate"

    def verified_callback(binding, handle, head, receipt, authorize):
        assert binding.engagement == engagement
        native_request = {"request_id": handle, "request_hash": "e" * 64,
                          "parameters": {"intent": {"decision": {"action": action}}}}
        assert authorize(purpose, native_request, receipt, False) is True
        effects.append(purpose)
        return {"status": "applied", "native_head": head}

    monkeypatch.setattr(service._receipt_relay, "submit", verified_callback)
    receipt_args = _args({"handle": "00000000-0000-4000-8000-000000000001", "expected_head": "1" * 64,
                          "receipt_json": json.dumps({"accepted": True, "expires_at": worker.now + 10})},
                         engagement=engagement)
    for purpose, action in (("delivery-change", "terminate"), ("delivery-accept", "accept"),
                            ("delivery-release", "release")):
        assert service.call_tool(token, "jai_submit_receipt", receipt_args)["status"] == "ok"
    purpose, action = "delivery-release", "accept"
    assert service.call_tool(token, "jai_submit_receipt", receipt_args)["error"]["code"] == "BLOCKED_AUTHORITY"
    assert effects == ["delivery-change", "delivery-accept", "delivery-release"]
    assert main(["reconcile", *args, "--engagement-id", engagement, "--job-id", issued["job_id"]], clock=clock) == 0
    assert json.loads(capsys.readouterr().out)["job_id"] == issued["job_id"]
    _write_private(admin_approval, grant | {"decision": "REVOKE"})
    assert service.call_tool(token, "jai_dispatch", job)["status"] == "error"
    assert service.call_tool(token, "jai_submit_receipt", receipt_args)["status"] == "error"
    _write_private(admin_approval, grant)
    assert service.call_tool(token, "jai_job_status", job)["status"] == "ok"
    if execution_provider == "claude":
        bridge = root / ".ai/runtime/tools/governed_claude_mcp_bridge.py"
        original_stamp = workflow_admission._stamp
        with monkeypatch.context() as changed:
            changed.setattr(workflow_admission, "_stamp", lambda path: (
                original_stamp(path) + (0,) if path == bridge else original_stamp(path)))
            assert service.call_tool(token, "jai_job_status", job)["status"] == "error"
        assert service.call_tool(token, "jai_job_status", job)["status"] == "ok"
    (trust / "delivery-release.json").write_text("Changed authority trust pin")
    assert service.call_tool(token, "jai_job_status", job)["status"] == "error"
    assert dispatch_count() == 1


@pytest.mark.security
def test_managed_compositional_admission_is_exact_and_revocable(
        tunnel_probe, tunnel_certificates, idp, certificate, admin_approval, workflow_package, capsys):
    """Use a synthetic binding and an isolated administrator anchor with no provider call."""
    import ir
    import mcp_binding
    from scoped_qualification import validate_completion
    from workflow_listener import product_runtime_manifest, product_tool_schema_digest

    base, config_path, sock, (workflow, *_) = tunnel_probe
    config = _configuration(base, config_path)
    product_path = config_path.parent / "product.json"
    binding = config_path.parent / "private-binding" / "binding.json"
    approval = admin_approval
    config.update(schema_version="jai-web-persistent-workflow/2", fixture_manifest=None,
                  state_directory=str(config_path.parent / "managed-state"), binding_path=None,
                  product_receipt=str(product_path), tunnel_id="synthetic-tunnel")
    path = "/jai/workflows/mcp"
    config["deployment"]["resource"] = config["deployment"]["resource"].replace("/jai/mcp", path)
    config["tunnel"]["connection_id"] = "plugin_asdk_app_" + "b" * 32
    config["scope"].update(fixture="2" * 64, host_version="unobserved")
    runtime_path = config_path.parent / "runtime.json"
    runtime_path.touch(mode=0o600)
    runtime_bytes = ir.encode(product_runtime_manifest())
    runtime_path.write_bytes(runtime_bytes)
    runtime = ir._sha(runtime_bytes)
    product = {
        "schema_version": "jai-web-scoped-completion/1", "task_id": "mcp-host-support",
        "dag_revision": 4, "status": "PASS", "acceptance_route": "COMPOSITIONAL",
        "scope": {"schema_version": "jai-web-qualification-scope/1", "kind": "PRODUCT", "profile": "B0",
                  "host": "chatgpt", "surface": "work", "auth_mode": "private-tunnel-single-user",
                  "source_sha256": config["scope"]["source"], "policy_sha256": config["scope"]["policy"],
                  "runtime_sha256": runtime, "tool_schema_sha256": product_tool_schema_digest()},
        "witnesses": dict.fromkeys(("read_host", "local_delta", "native_authority", "owner_decision",
                                    "compatibility"), "2" * 64),
        "limitations": dict.fromkeys(("chatgpt_write_discovery", "chatgpt_write_invocation",
                                       "host_write_approval_interface", "remote_lifecycle_update",
                                       "exact_zip_import", "exact_zip_attachment"), "NOT_OBSERVED"),
    }
    product_sha = validate_completion(product)
    _write_private(product_path, product)
    _write_private(config_path, config)

    clock = lambda: idp.now
    probe = ["--config", str(config_path)]
    assert main(["admission-scope", *probe], clock=clock) == 0
    preflight = json.loads(capsys.readouterr().out)
    assert preflight["product_sha256"] == product_sha
    assert preflight["runtime_sha256"] == runtime
    assert not Path(config["state_directory"]).exists()
    scope, tunnel = config["scope"], config["tunnel"]
    registered = {
        "schema_version": "jai-chatgpt-mcp-registration/2", "host": "chatgpt", "surface": "work", "profile": "B0",
        "artifact_sha256": workflow_package.sha256, "product_sha256": product_sha, "runtime_sha256": runtime,
        "source_sha256": scope["source"], "policy_sha256": scope["policy"], "catalogue_sha256": scope["artifact"],
        "workspace_sha256": ir._sha(scope["workspace"].encode()),
        "owner_sha256": ir._sha(config["enrollment"]["subject"].encode()),
        "deployment_authentication": preflight["deployment_authentication"], "plan": scope["plan"],
        "access_evidence_sha256": tunnel["access_boundary_sha256"],
        "connection_id": tunnel["connection_id"], "tunnel_id": config["tunnel_id"],
        "observed_at": idp.now, "expires_at": config["listener_until"],
        "acquisition": "chatgpt-registered-mcp-browser-url", "workspace_type": "Test", "host_version": None,
        "state_sha256": "5" * 64,
    }
    observed_path = config_path.parent / "observation.json"
    _write_private(observed_path, registered)
    approved_scope = {key: value for key, value in registered.items()
                      if key not in {"acquisition", "observed_at", "expires_at", "schema_version"}}
    approved_scope.update(schema_version="jai-chatgpt-mcp-deployment-scope/2",
                          approved_from=idp.now, approved_until=config["listener_until"])
    scope_path = config_path.parent / "approved-scope.json"
    _write_private(scope_path, approved_scope)
    binding_files = mcp_binding.prepare(
        workflow_package, observed_path, ir._sha(observed_path.read_bytes()), deployment_scope=scope_path,
        scope_sha256=ir._sha(scope_path.read_bytes()), runtime_manifest=runtime_path, now=idp.now)
    mcp_binding.write_private(binding.parent, binding_files)
    private_binding = ir._decode(binding_files["binding.json"])
    config["binding_path"] = str(binding)
    _write_private(config_path, config)
    assert main(["admission-scope", *probe], clock=clock) == 0
    candidate = json.loads(capsys.readouterr().out)

    def rejected():
        assert main(["doctor", *probe], clock=clock) == 2
        assert capsys.readouterr().out == "PERSISTENT_WORKFLOW_STARTUP_REFUSED\n"

    rejected()
    assert not Path(config["state_directory"]).exists()
    _write_private(config_path, config | {"deployment": base["deployment"]})
    rejected()
    _write_private(config_path, config)
    grant = {key: candidate[key] for key in ("deployment_sha256", "product_sha256",
                                             "access_boundary_sha256", "service_uid")}
    grant.update(schema_version="jai-web-workflow-admission/1", decision="APPROVE",
                 approved_from=idp.now, approved_until=config["listener_until"])
    for changed in (
        {"deployment_sha256": "0" * 64},
        {"product_sha256": "0" * 64},
        {"access_boundary_sha256": "0" * 64},
        {"service_uid": os.getuid() + 1},
        {"approved_from": idp.now + 1},
        {"approved_until": idp.now},
    ):
        _write_private(approval, grant | changed)
        rejected()
    _write_private(approval, grant)
    manifest_path = Path(config["ir_directory"]) / "ir-manifest.json"
    manifest_path.chmod(0o644)
    rejected()
    assert not Path(config["state_directory"]).exists()
    manifest_path.chmod(0o600)
    approval.chmod(0o666)
    rejected()
    approval.chmod(0o600)
    _write_private(product_path, product | {"scope": product["scope"] | {"kind": "DISTRIBUTION"}})
    rejected()
    _write_private(product_path, product)
    for field in ("connection_id", "tunnel_id", "owner_sha256", "runtime_sha256"):
        _write_private(binding, private_binding | {"registration": registered | {field: "different"}})
        rejected()
    binding.write_bytes(binding_files["binding.json"])
    member = binding.parent / "plugin" / ".app.json"
    member.write_bytes(b"{}")
    rejected()
    member.write_bytes(binding_files["plugin/.app.json"])
    assert not Path(config["state_directory"]).exists()

    invoke = lambda body: _tunnel_request(sock, certificate, body, adapter=tunnel_certificates[0], path=path)
    discovery = _rpc("tools/list")
    with _serve(config_path, None, sock, idp, qualification=False):
        status, wire, _ = invoke(discovery)
        assert status == 200 and "jai_create_engagement" in {tool["name"] for tool in wire["result"]["tools"]}
        assert _call(invoke, "jai_create_engagement", _args(
            {"intent": "Verify scoped deployment admission", "workflow_id": workflow}, key="create"))["revision"] == 1
        member.write_bytes(b"{}")
        assert invoke(discovery)[0] == 403
    member.write_bytes(binding_files["plugin/.app.json"])
    with _serve(config_path, None, sock, idp, qualification=False):
        assert invoke(discovery)[0] == 200
        approval.unlink()
        assert invoke(discovery)[0] == 403
    _write_private(approval, grant)
    with _serve(config_path, None, sock, idp, qualification=False):
        idp.now = grant["approved_until"]
        assert invoke(discovery)[0] == 403
    assert not idp.calls


@pytest.mark.parametrize("provider", ["openai-api", "anthropic-api"])
def test_api_carrier_settings_are_opt_in_closed_and_secret_separated(tmp_path, provider):
    """The API route requires independent protected credentials and explicit configuration."""
    from authentication.secrets import Purpose
    from workflow_listener import _carrier_settings, _provider_secret
    from carrier.openai_api import OpenAILaunchContext
    from carrier.anthropic_api import AnthropicLaunchContext

    secret_file = tmp_path / 'fixture-provider-credential'
    secret_file.write_text('fixture-credential\n')
    secret_file.chmod(0o600)
    now = lambda: 100
    store = _provider_secret(secret_file, 200, now)
    assert store.get(Purpose.OAUTH_INTROSPECTION) is None
    assert store.get(Purpose.PROVIDER_API).value == 'fixture-credential'
    account = {'project_id': 'proj_fixture', 'organization_id': None} if provider == 'openai-api' else {
        'workspace_id': 'wrkspc_fixture'}
    constructor = OpenAILaunchContext if provider == 'openai-api' else AnthropicLaunchContext
    settings = {'provider': provider, 'enabled': True, 'workspace': str(tmp_path), **account,
                'model': {name: 'model-fixture-' + name for name in ('light', 'standard', 'heavy', 'research')},
                'max_requests': 8, 'max_tool_calls': 2, 'max_input_tokens': 1000, 'max_output_tokens': 800,
                'max_rate_retries': 1, 'retry_backoff_seconds': 1, 'max_tokens': 5000,
                'max_reworks': 1, 'max_concurrent': 1, 'max_turn_seconds': 60, 'limits': {},
                'secret_until': 200, 'accounting': None}
    selected, context, limits = _carrier_settings(settings, provider_secret=store, clock=now)
    assert selected == provider and type(context) is constructor
    assert context.model_for('heavy') == 'model-fixture-heavy'
    assert limits.max_concurrent == 1 and 'fixture-credential' not in repr(context)
    with pytest.raises(ValueError):
        _carrier_settings(settings, clock=now)
    for changed in ({'enabled': False}, {'api_key': 'fixture'}, {'endpoint': 'https://other.invalid'},
                    {'secret_until': 100}, {'model': 'inherit'}, {'max_requests': 0},
                    {'accounting': {'policy': {}}}, {'provider': 'codex'},
                    {'provider': 'anthropic-api' if provider == 'openai-api' else 'openai-api'}):
        with pytest.raises(ValueError):
            _carrier_settings(settings | changed, provider_secret=store, clock=now)
    secret_file.chmod(0o644)
    with pytest.raises(ValueError):
        _provider_secret(secret_file, 200, now)
    secret_file.chmod(0o600)
    with pytest.raises(ValueError):
        _provider_secret(secret_file, 100, now)


@pytest.mark.parametrize("provider", ["openai-api", "anthropic-api"])
def test_api_qualification_requires_independent_observed_exact_route_witnesses(provider):
    """A native capture or unobserved API result cannot qualify the API carrier."""
    from scoped_qualification import validate_api_carrier_route
    import ir

    pins = {key + '_sha256': ir._sha(key.encode()) for key in ('configuration', 'carrier', 'runtime',
                                                             'source', 'policy', 'tool_schema')}
    scope = pins | {'now': 100, 'listener_until': 110, 'remote': True, 'provider': provider}
    witnesses = {key: ir._sha(key.encode()) for key in ('api_carrier', 'governed_service',
        'capability_declaration', 'author_capture', 'reviewer_capture', 'bounded_execution', 'authority_parity',
        'mcp_transport', 'local_delta')}
    record = {'schema_version': 'jai-web-api-carrier-route/1', 'provider': provider, 'status': 'PASS',
              'provider_observation': 'LIVE_VERIFIED', **pins, 'witnesses': witnesses,
              'verified_at': 90, 'expires_at': 120, 'distribution': None}
    assert validate_api_carrier_route(record, **scope) == ir._sha(ir.encode(record))
    for changes in ({'provider_observation': 'NOT_OBSERVED'}, {'provider': 'codex'},
                    {'provider': 'anthropic-api' if provider == 'openai-api' else 'openai-api'},
                    {'runtime_sha256': 'd' * 64}, {'status': 'BLOCKED'}, {'expires_at': 100},
                    {'witnesses': witnesses | {'reviewer_capture': witnesses['author_capture']}},
                    {'witnesses': {key: value for key, value in witnesses.items() if key != 'bounded_execution'}}):
        with pytest.raises(ValueError):
            validate_api_carrier_route(record | changes, **scope)
    with pytest.raises(ValueError):
        validate_api_carrier_route(None, **scope)
    with pytest.raises(ValueError):
        validate_api_carrier_route(record, **(scope | {'remote': False}))
    distribution = {'artifact_sha256': 'a' * 64, 'binding_contract_sha256': 'b' * 64}
    bound = record | {'distribution': distribution}
    assert validate_api_carrier_route(bound, **(scope | {'remote': False})) == ir._sha(ir.encode(bound))


def test_api_remote_product_keeps_mcp_observation_separate_from_api_qualification():
    """The provider-specific MCP receipt cannot substitute for or claim actual API execution."""
    from scoped_qualification import validate_remote_product
    import ir

    scope = {'kind': 'PRODUCT', 'profile': 'B1', 'host': 'claude', 'surface': 'web', 'auth_mode': 'oauth',
             **{name + '_sha256': ir._sha(name.encode()) for name in ('source', 'runtime', 'tool_schema', 'policy')}}
    witnesses = {name: ir._sha(name.encode()) for name in ('provider_documentation', 'local_delta', 'reused_common',
                 'owner_decision', 'native_authority', 'governed_product', 'api_carrier')}
    record = {'schema_version': 'jai-web-remote-mcp-product/2', 'carrier_kind': 'api', 'status': 'PASS',
              'acceptance_route': 'COMPOSITIONAL', 'provider_compatibility': 'DOCUMENTED',
              'provider_observation': 'NOT_OBSERVED', 'scope': scope, 'witnesses': witnesses}
    assert validate_remote_product(record, scope, carrier_kind='api') == ir._sha(ir.encode(record))
    with pytest.raises(ValueError):
        validate_remote_product(record, scope)
    with pytest.raises(ValueError):
        validate_remote_product(record | {'provider_observation': 'LIVE_VERIFIED'}, scope, carrier_kind='api')


@pytest.mark.parametrize("metered", [False, True])
@pytest.mark.parametrize("provider", ["openai-api", "anthropic-api"])
def test_api_managed_listener_uses_common_jobs_and_qualified_route(probe, idp, admin_approval,
                                                                monkeypatch, capsys, tmp_path, request, metered, provider):
    """Use locally scripted API responses with separate API and client admission witnesses."""
    import ir
    import operator_actions
    import workflow_listener as listener
    from authentication import workflow_admission
    from assurance.profiles import OPERATIONS
    from scoped_qualification import validate_api_carrier_route
    if provider == 'anthropic-api':
        from test_web_anthropic_carrier import AnthropicBoundary as ApiBoundary
    else:
        from test_web_openai_carrier import ApiBoundary

    base, config_path, oauth_secret, _, _ = probe
    worker_root = tmp_path / 'api-worker'
    worker_root.mkdir(mode=0o700)
    worker = ApiBoundary(worker_root, request.getfixturevalue('inventory'), monkeypatch)
    config = _configuration(base, config_path)
    now = lambda: worker.now
    provider_secret = tmp_path / 'provider-fixture-credential'
    provider_secret.write_text('fixture-secret-never-transmitted\n')
    provider_secret.chmod(0o600)
    qualification = tmp_path / 'api-qualification.json'
    receipt_path = tmp_path / 'api-remote-mcp.json'
    state_directory = tmp_path / 'api-service-state'
    trust = admin_approval.parent / 'api-public-trust'
    trust.mkdir(mode=0o700)
    trust_pins = {}
    for purpose in listener._GOVERNED_PURPOSES:
        path = trust / (purpose + '.json')
        path.write_text(purpose)
        path.chmod(0o600)
        trust_pins[purpose] = sha256(path.read_bytes()).hexdigest()
    monkeypatch.setattr(operator_actions, 'trust_path', lambda purpose=None: trust / (purpose + '.json'))
    monkeypatch.setattr(workflow_admission, '_REMOTE_GOVERNED_APPROVAL', admin_approval)
    engagement = 'b' * 32
    context = worker.context
    account = {'project_id': context.project_id, 'organization_id': context.organization_id} if provider == 'openai-api' else {
        'workspace_id': context.workspace_id}
    settings = {'provider': provider, 'enabled': True, 'workspace': str(context.workspace), **account,
                'model': dict(context.model), 'max_tokens': 5000, 'max_reworks': 3, 'max_concurrent': 1,
                'max_turn_seconds': 90, 'secret_until': worker.now + 100, 'accounting': None, 'limits': {},
                **{name: getattr(context, name) for name in ('max_requests', 'max_tool_calls', 'max_input_tokens',
                    'max_output_tokens', 'max_rate_retries', 'retry_backoff_seconds')}}
    if metered:
        settings['accounting'] = {'policy': {'schema_version': 'jai-carrier-budget-policy/1', 'enabled': True,
            'tenant': 'tenant-a', 'project': context.project_id, 'provider': provider, 'currency': 'USD',
            'expires_at': worker.now + 100, 'max_job_micros': 20_000_000, 'max_engagement_micros': 20_000_000,
            'max_day_micros': 20_000_000, 'max_slots': 1, 'max_tokens': 5000, 'max_seconds': 90,
            'max_attempts': 3, 'backoff_seconds': 2}, 'prices': [
                {'schema_version': 'jai-carrier-pricing/1', 'provider': provider, 'model': model,
                 'workload': workload, 'currency': 'USD', 'source': 'fixture-quote', 'source_sha256': 'a' * 64,
                 'effective_at': worker.now - 1, 'expires_at': worker.now + 100,
                 'rates_micros_per_million': {'input_tokens': 1_000_000, 'output_tokens': 1_000_000}}
                for workload, model in context.model]}
    config.update(schema_version='jai-web-governed-remote/1', qualification=str(qualification),
                  product_receipt=str(receipt_path), connection={'id': 'fixture-api-client', 'access_boundary_sha256': 'a' * 64},
                  fixture_manifest=None, state_directory=str(state_directory), listener_until=worker.deadline + 5,
                  secret_until=worker.deadline + 20, carrier=settings,
                  native={'root': str(worker.session.store.path.parent), 'bindings': [{
                      'engagement': engagement, 'native_id': worker.session.store.engagement,
                      'ledger': worker.session.store.path.name, 'scope': 'default', 'trust_sha256': trust_pins,
                      'session_sha256': sha256(worker.session.locator.read_bytes()).hexdigest()}]})
    config['deployment']['resource'] = config['deployment']['resource'].replace('/jai/mcp', '/jai/governed/mcp')
    config['scope'].update(host='anthropic', surface='claude-code', fixture='2' * 64, carrier=worker.capability_pin)
    runtime = listener.product_runtime_manifest(profile='B1')
    monkeypatch.setattr(listener, 'product_runtime_manifest', lambda *, profile='B0': runtime)
    runtime_pin = ir._sha(ir.encode(runtime))
    assert {'.ai/setup/web/carrier/openai_api.py', '.ai/setup/web/carrier/api_runtime.py',
            '.ai/setup/web/carrier/anthropic_api.py', '.ai/setup/web/carrier/api_accounting.py',
            '.ai/setup/web/carrier/native_base.py', '.ai/setup/web/carrier/registry.py'} <= runtime['source_files'].keys()
    pins = {'configuration_sha256': ir._sha(ir.encode(settings)), 'carrier_sha256': worker.capability_pin,
            'runtime_sha256': runtime_pin, 'source_sha256': config['scope']['source'],
            'policy_sha256': config['scope']['policy'], 'tool_schema_sha256': ir._sha(ir.encode(listener.governed_tool_contracts()))}
    witnesses = {key: ir._sha(key.encode()) for key in ('api_carrier', 'governed_service', 'capability_declaration',
                 'author_capture', 'reviewer_capture', 'bounded_execution', 'authority_parity', 'local_delta', 'mcp_transport')}
    route = {'schema_version': 'jai-web-api-carrier-route/1', 'provider': provider, 'status': 'PASS',
             'provider_observation': 'LIVE_VERIFIED', **pins, 'witnesses': witnesses, 'distribution': None,
             'verified_at': worker.now - 1, 'expires_at': config['listener_until']}
    product = validate_api_carrier_route(route, **pins, now=worker.now, listener_until=config['listener_until'],
                                         remote=True, provider=provider)
    product_scope = listener._remote_product_scope(config | {'profile': 'B1'}, runtime_pin, listener._GOVERNED_OPERATIONS)
    remote_product = _remote_receipt(product_scope)
    remote_product.update(schema_version='jai-web-remote-mcp-product/2', carrier_kind='api')
    remote_product['witnesses'].pop('native_carrier')
    remote_product['witnesses'].update(governed_product=product, api_carrier=witnesses['api_carrier'],
                                       native_authority=witnesses['authority_parity'])
    _write_private(receipt_path, remote_product)
    idp.now = worker.now
    idp.document.update(aud=config['deployment']['resource'], iat=worker.now - 1, nbf=worker.now - 1,
                        exp=config['listener_until'] + 10,
                        scope=' '.join({OPERATIONS[name].scope for name in listener._GOVERNED_OPERATIONS}))
    _write_private(config_path, config)
    args = ['--config', str(config_path), '--introspection-secret-file', str(oauth_secret),
            '--provider-api-secret-file', str(provider_secret)]
    _write_private(qualification, {'api-carrier-route': route | {'provider_observation': 'NOT_OBSERVED'}})
    assert main(['admission-scope', *args], clock=now) == 2
    assert not state_directory.exists() and not worker.requests
    capsys.readouterr()
    _write_private(qualification, {'api-carrier-route': route | {
        'provider': 'anthropic-api' if provider == 'openai-api' else 'openai-api'}})
    assert main(['admission-scope', *args], clock=now) == 2
    assert not state_directory.exists() and not worker.requests
    capsys.readouterr()
    _write_private(qualification, {'api-carrier-route': route})
    assert main(['admission-scope', *args], clock=now) == 0
    target = json.loads(capsys.readouterr().out)
    assert target['carrier_kind'] == 'api' and not state_directory.exists()
    assert main(['doctor', *args], clock=now) == 2
    capsys.readouterr()
    grant = {key: target[key] for key in ('deployment_sha256', 'product_sha256', 'access_boundary_sha256',
                                        'service_uid', 'qualification_sha256', 'carrier_kind', 'profile')}
    grant.update(schema_version='jai-web-remote-governed-admission/1', decision='APPROVE',
                 approved_from=worker.now, approved_until=config['listener_until'])
    _write_private(admin_approval, {key: value for key, value in grant.items() if key != 'carrier_kind'})
    assert main(['doctor', *args], clock=now) == 2
    capsys.readouterr()
    _write_private(admin_approval, grant)
    _, issued = _build(config_path, oauth_secret, clock=now, approved_edge=False, provider_secret_path=provider_secret,
                       job_action=('enroll', engagement, worker.binding.invocation, worker.deadline))
    assert not worker.requests
    assembled = {}
    original_app = listener.create_app

    def capture_app(deployment, auth, service, **options):
        assembled.update(service=service)
        return original_app(deployment, auth, service, **options)

    monkeypatch.setattr(listener, 'create_app', capture_app)
    assert main(['doctor', *args], clock=now) == 0
    service = assembled['service']
    token = 'Bearer synthetic-access-handle'
    assert {entry['name'] for entry in service.list_tools(token)['data']['tools']} == set(listener.governed_tool_contracts())
    job = _args({'job_id': issued['job_id'], 'revision': issued['revision']}, engagement=engagement)
    assert service.call_tool(token, 'jai_dispatch', job | {'payload': job['payload'] | {'model': 'foreign'}})['status'] == 'error'
    result = service.call_tool(token, 'jai_dispatch', job)
    assert result['status'] == 'ok' and result['data']['capture_sha256'], result
    dispatches = len(worker.requests)
    assert (state_directory / 'carrier-budget.sqlite3').exists() == metered
    assert service.call_tool(token, 'jai_dispatch', job)['data'] == result['data']
    assert len(worker.requests) == dispatches
    provider_secret.write_text('changed-credential\n')
    assert service.call_tool(token, 'jai_dispatch', job)['status'] == 'error'
    assert len(worker.requests) == dispatches
