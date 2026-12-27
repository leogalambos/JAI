# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Exercise the local MCP product, machine approval and actual SDK subprocess transport."""

import json
from hashlib import sha256
import os
from pathlib import Path
import select
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / ".ai/setup/web"
TOOLS = ROOT / ".ai/runtime/tools"
sys.path.insert(0, str(WEB))

from test_web_authority import authority_lab, protected_tmp_path
from test_web_authority_relay import _sign, relay_fixture
from test_web_mcp_b0 import _args, _create, _service, inputs, local, routing_bundle
from test_web_daemon import NOW
from authentication import workflow_admission
import ir
from local_mcp import main
from mcp_b0.sdk import create_server
from scoped_qualification import validate_local_product
from workflow_listener import _READS, _remote_operations

pytestmark = pytest.mark.integration


def _private(path, value):
    path.touch(mode=0o600)
    path.write_bytes(ir.encode(value))


def _receipt(scope):
    witnesses = {"local_delta", "reused_common", "owner_decision"}
    if scope["profile"] == "B0":
        witnesses.add("native_authority")
    return {"schema_version": "jai-web-local-mcp-product/1", "status": "PASS",
            "acceptance_route": "COMPOSITIONAL", "local_protocol": "VERIFIED",
            "provider_observation": "NOT_OBSERVED", "scope": scope,
            "witnesses": dict.fromkeys(witnesses, "2" * 64)}


@pytest.mark.parametrize("profile", ["B-read", "B0"])
def test_local_product_receipt_requires_exact_local_scope_and_unobserved_provider(profile):
    scope = {"kind": "PRODUCT", "profile": profile, "host": "local-mcp", "surface": "stdio",
             "auth_mode": "local-stdio", **dict.fromkeys(("source_sha256", "runtime_sha256",
                                                          "tool_schema_sha256", "policy_sha256"), "1" * 64)}
    record = _receipt(scope)
    assert validate_local_product(record, scope) == ir._sha(ir.encode(record))
    for changed in ({"host": "anthropic"}, {"surface": "claude-desktop"}, {"auth_mode": "oauth"}, {"profile": "B1"},
                    {"runtime_sha256": "0" * 64}, {"policy_sha256": "x" * 64}):
        with pytest.raises(ValueError):
            validate_local_product(record, scope | changed)
    for changed in ({"provider_observation": "LIVE_VERIFIED"}, {"local_protocol": "UNVERIFIED"},
                    {"status": "PENDING"}, {"witnesses": {}}, {"schema_version": "jai-web-remote-mcp-product/1"}):
        with pytest.raises(ValueError):
            validate_local_product(record | changed, scope)


@pytest.fixture(scope="module")
def runtime_manifest():
    pytest.importorskip("mcp")
    from workflow_listener import product_runtime_manifest

    result = product_runtime_manifest(profile="B-read", local_stdio=True)
    assert ".ai/setup/web/local_mcp.py" in result["source_files"]
    assert ".ai/setup/web/mcp_b0/sdk.py" in result["source_files"]
    return result


def _configuration(profile, local, routing_bundle, tmp_path, native=None):
    raw, manifest, source, workflow = local.bundle
    ir_directory = tmp_path / "ir"
    ir_directory.mkdir(mode=0o700)
    for member, data in (("canonical-ir.json", raw), ("ir-manifest.json", manifest)):
        path = ir_directory / member
        path.touch(mode=0o600)
        path.write_bytes(data)
    path = tmp_path / "listener.json"
    engagement = _create(_service(local), workflow)["data"]["engagement_id"]
    foreign = local.service.execute("other-subject", local.create("foreign"))["data"]["engagement_id"]
    config = {
        "schema_version": "jai-web-mcp-local/1", "profile": profile,
        "scope": {"host": "local-mcp", "surface": "stdio", "plan": "local", "workspace": "fixture-workspace",
                  "host_version": "unobserved", "source": source, "policy": local.catalogue.manifest["policy_sha256"],
                  "artifact": routing_bundle[1], "fixture": "2" * 64, "runtime": None, "carrier": None},
        "enrollment": {"subject": "owner", "tenant": "tenant-a", "client_id": "local-fixture-client"},
        "connection": {"id": "fixture-local-connection", "access_boundary_sha256": "a" * 64},
        "listener_until": NOW + 100, "native": native, "product_receipt": str(tmp_path / "product.json"),
        "ir_directory": str(ir_directory), "catalogue_directory": str(routing_bundle[0]),
        "state_directory": str(tmp_path / "draft"),
    }
    _private(path, config)
    return path, config, (workflow, engagement, foreign)


def _qualify(path, config, runtime, monkeypatch, capsys):
    import workflow_listener as listener

    monkeypatch.setattr(listener, "product_runtime_manifest", lambda **kwargs: runtime)
    argv = ["--config", str(path)]
    assert main(["product-scope", *argv], clock=lambda: NOW) == 0
    scope = json.loads(capsys.readouterr().out)
    _private(Path(config["product_receipt"]), _receipt(scope))
    assert main(["admission-scope", *argv], clock=lambda: NOW) == 0
    pins = json.loads(capsys.readouterr().out)
    grant = {key: pins[key] for key in ("profile", "deployment_sha256", "product_sha256",
                                        "access_boundary_sha256", "service_uid")}
    return grant | {"schema_version": "jai-web-local-mcp-admission/1", "decision": "APPROVE",
                    "approved_from": NOW, "approved_until": config["listener_until"]}


@pytest.fixture
def sdk_errlog():
    """Keep subprocess diagnostics on stderr even if the SDK imported under capsys."""
    with os.fdopen(os.dup(2), "w") as stream:
        yield stream


@pytest.fixture
def tmp_path(protected_tmp_path):
    """Keep synthetic administrator and native input paths under protected ancestry."""
    return protected_tmp_path


def _anchor(profile, tmp_path, monkeypatch):
    path = tmp_path / "admin-approval.json"
    monkeypatch.setattr(workflow_admission, "_LOCAL_READ_APPROVAL" if profile == "B-read"
                        else "_LOCAL_WORKFLOW_APPROVAL", path)
    monkeypatch.setattr(workflow_admission, "_ADMIN_UID", os.getuid())
    return path


def _launcher(tmp_path, profile, approval, *, trust=None, signal_operation=False):
    script = tmp_path / "test-client-server.py"
    fixture_path = "_LOCAL_READ_APPROVAL" if profile == "B-read" else "_LOCAL_WORKFLOW_APPROVAL"
    # Test-only administrator simulation. The production executable provides no override.
    code = ["import atexit, os, sys, time", "atexit.register(lambda: print('FIXTURE_ATEXIT'))",
            "from pathlib import Path", f"sys.path[:0] = {[str(WEB), str(TOOLS)]!r}",
            "from authentication import workflow_admission", f"workflow_admission.{fixture_path} = Path({str(approval)!r})",
            "workflow_admission._ADMIN_UID = os.getuid()", f"time.time = lambda: {NOW}.0"]
    if trust is not None:
        code.extend(["import operator_actions", f"operator_actions.trust_path = lambda purpose=None: Path({str(trust)!r}) / (str(purpose) + '.json')"])
    if signal_operation:
        code.extend(["from mcp_b0.service import ToolService", "original = ToolService.call_tool",
                     "def announce(self, bearer, name, args):",
                     "    if name == 'jai_create_engagement': print('FIXTURE_OPERATION_STARTED', file=sys.stderr, flush=True)",
                     "    return original(self, bearer, name, args)", "ToolService.call_tool = announce"])
    code.extend(["from local_mcp import main", "raise SystemExit(main())"])
    script.write_text("\n".join(code) + "\n")
    return script


def _wire(script, config):
    from mcp.client.stdio import StdioServerParameters

    return StdioServerParameters(command=sys.executable, args=["-I", "-B", str(script), "--config", str(config)],
                                 env={"PYTHONPATH": "/nonexistent/fixture-path"})


def test_sdk_server_factory_refuses_governed_local_discovery(local):
    from types import SimpleNamespace

    server = create_server(_service(local), lambda: "owner")
    assert server.name == "JAI"
    with pytest.raises(ValueError, match="admitted connection"):
        create_server(SimpleNamespace(governed_configured=True), lambda: "owner")


@pytest.mark.security
def test_local_admission_refuses_changed_identity_runtime_scope_and_unprotected_inputs(
        local, routing_bundle, runtime_manifest, tmp_path, monkeypatch, capsys):
    path, config, _ = _configuration("B-read", local, routing_bundle, tmp_path)
    grant = _qualify(path, config, runtime_manifest, monkeypatch, capsys)
    anchor = _anchor("B-read", tmp_path, monkeypatch)
    argv = ["doctor", "--config", str(path)]
    check = lambda: main(argv, clock=lambda: NOW)
    assert check() == 2  # A local executable with no administrator approval has no access.
    _private(anchor, grant | {"service_uid": os.geteuid() + 1})
    assert check() == 2
    _private(anchor, grant | {"schema_version": "jai-web-remote-mcp-admission/1"})
    assert check() == 2
    _private(anchor, grant)
    assert check() == 0
    for changed in ({"connection": config["connection"] | {"id": "other-client"}},
                    {"enrollment": config["enrollment"] | {"tenant": "different"}},
                    {"scope": config["scope"] | {"runtime": "0" * 64}},
                    {"scope": config["scope"] | {"carrier": "0" * 64}},
                    {"scope": config["scope"] | {"host": "anthropic"}}, {"profile": "B1"},
                    {"native": {}}, {"tls_key": "unapproved"}):
        _private(path, config | changed)
        assert check() == 2
    _private(path, config)
    source = Path(config["ir_directory"]) / "canonical-ir.json"
    source.chmod(0o644)
    assert check() == 2
    source.chmod(0o600)
    path.chmod(0o644)
    assert check() == 2
    path.chmod(0o600)
    anchor.chmod(0o666)
    assert check() == 2
    anchor.chmod(0o600)
    assert main(argv, clock=lambda: NOW) == 0
    assert "LOCAL_MCP_DOCTOR_OK" in capsys.readouterr().out
    assert main(argv, clock=lambda: config["listener_until"]) == 2


@pytest.mark.security
@pytest.mark.parametrize("profile", ["B-read", "B0"])
def test_local_sdk_discovery_scoped_reads_workflow_recovery_and_revocation(
        profile, local, routing_bundle, runtime_manifest, tmp_path, monkeypatch, capsys, request, sdk_errlog):
    import anyio
    from mcp import ClientSession, types
    from mcp.client.stdio import stdio_client
    from mcp.shared.exceptions import MCPError

    native = trust = None
    if profile == "B0":
        fixture = request.getfixturevalue("relay_fixture")
        store, binding, _, prepared, _, _, keyring, _ = fixture
        native_id = "ab" * 16
        native = {"root": str(store.path.parent), "bindings": [{
            "engagement": native_id, "native_id": binding.native_id, "ledger": binding.relative_ledger,
            "scope": binding.scope, "trust_sha256": sha256(keyring.read_bytes()).hexdigest()}]}
        trust = keyring.parent
        receipt = _sign(fixture, monkeypatch, capsys, "APPROVE")
    path, config, (workflow, engagement, foreign) = _configuration(profile, local, routing_bundle, tmp_path, native)
    grant = _qualify(path, config, runtime_manifest, monkeypatch, capsys)
    anchor = _anchor(profile, tmp_path, monkeypatch)
    _private(anchor, grant)
    script = _launcher(tmp_path, profile, anchor, trust=trust)
    params = _wire(script, path)

    async def exercise():
        create = _args({"intent": "Test local MCP", "workflow_id": workflow}, key="local-create")
        async with stdio_client(params, errlog=sdk_errlog) as streams:
            async with ClientSession(*streams, client_info=types.Implementation(name="untrusted-identity", version="1")) as client:
                # The actual pinned SDK negotiates and discovers; the client name cannot select a principal.
                assert (await client.initialize()).server_info.name == "JAI"
                listed = {tool.name for tool in (await client.list_tools()).tools}
                assert listed == set(_remote_operations(config))
                assert (await client.call_tool("jai_list_workflows", _args())).structured_content["status"] == "ok"
                assert (await client.call_tool("jai_get_status", _args(engagement=engagement))).structured_content["status"] == "ok"
                assert (await client.call_tool("jai_get_status", _args(engagement=foreign))).is_error
                for operation in ("jai_dispatch", "accept", "release"):
                    assert (await client.call_tool(operation, _args())).is_error
                if profile == "B-read":
                    assert listed == _READS and len(listed) == 7
                    assert (await client.call_tool("jai_create_engagement", create)).is_error
                    assert (await client.call_tool("jai_submit_receipt", _args())).is_error
                else:
                    created = (await client.call_tool("jai_create_engagement", create)).structured_content
                    local_id = created["data"]["engagement_id"]
                    draft = _args({"draft": "Durable local draft"}, engagement=local_id, key="submit", revision=1)
                    result = (await client.call_tool("jai_submit_result", draft)).structured_content
                    job = result["data"]["job"]["job_id"]
                    payload = {"handle": prepared["message"]["request_id"],
                               "expected_head": prepared["message"]["expected_head"], "receipt_json": json.dumps(receipt)}
                    applied = await client.call_tool("jai_submit_receipt", _args(payload, engagement=native_id))
                    assert applied.structured_content["data"]["status"] == "applied"
                    assert store.read().head == applied.structured_content["data"]["native_head"]
                anchor.unlink()
                with pytest.raises(MCPError):
                    await client.list_tools()
        _private(anchor, grant)
        if profile == "B0":
            async with stdio_client(params, errlog=sdk_errlog) as streams:
                async with ClientSession(*streams) as client:
                    await client.initialize()
                    assert (await client.call_tool("jai_create_engagement", create)).structured_content == created
                    assert (await client.call_tool("jai_submit_result", draft)).structured_content == result
                    recovered = await client.call_tool("jai_get_draft", _args({"job_id": job}, engagement=local_id))
                    assert recovered.structured_content["data"]["content"] == "Durable local draft"
                    resumed = await client.call_tool("jai_resume", _args({"action": "validate", "job_id": job},
                                                                         engagement=local_id, revision=2, key="validate"))
                    assert resumed.structured_content["data"]["job"]["state"] == "RESULT_VALIDATED"

    anyio.run(exercise)


def _send(process, message):
    process.stdin.write(ir.encode(message))
    process.stdin.flush()


def _read_line(stream):
    assert select.select([stream], [], [], 15)[0], "local MCP process did not respond"
    return stream.readline()


def test_local_stdio_stdout_refusal_frame_limit_cancellation_and_restart(
        local, routing_bundle, runtime_manifest, tmp_path, monkeypatch, capsys, sdk_errlog):
    path, config, (workflow, _, _) = _configuration("B0", local, routing_bundle, tmp_path)
    grant = _qualify(path, config, runtime_manifest, monkeypatch, capsys)
    anchor = _anchor("B0", tmp_path, monkeypatch)
    script = _launcher(tmp_path, "B0", anchor, signal_operation=True)
    command = [sys.executable, "-I", "-B", str(script), "--config", str(path)]
    refused = subprocess.run(command, input=b"", capture_output=True, timeout=15)
    assert refused.returncode == 2 and not refused.stdout and b"REFUSED" in refused.stderr
    _private(anchor, grant)
    closed = subprocess.run(command, input=b"", capture_output=True, timeout=15)
    assert closed.returncode == 0 and not closed.stdout and b"FIXTURE_ATEXIT" in closed.stderr
    direct = [sys.executable, "-B", str(WEB / "local_mcp.py"), "product-scope", "--config", str(path)]
    unisolated = subprocess.run(direct, input=b"", capture_output=True, timeout=15)
    assert unisolated.returncode == 2 and not unisolated.stdout and b"REFUSED" in unisolated.stderr
    isolated = subprocess.run([direct[0], "-I", *direct[1:]], input=b"", capture_output=True, timeout=15)
    assert isolated.returncode == 0 and json.loads(isolated.stdout)["auth_mode"] == "local-stdio"
    for frame in (b"x" * 400_001 + b"\n", b'{"jsonrpc":"2.0","id":1,"method":"ping","method":"tools/call"}\n',
                  b'{"jsonrpc":"2.0","id":1,"method":"ping","params":{"value":NaN}}\n'):
        refused_frame = subprocess.run(command, input=frame, capture_output=True, timeout=15)
        assert refused_frame.returncode == 2 and not refused_frame.stdout
    create = _args({"intent": "Test cancelled write", "workflow_id": workflow}, key="cancelled-create")
    init = {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
        "protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "fixture", "version": "1"}}}
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as proc:
        _send(proc, init)
        assert json.loads(_read_line(proc.stdout))["result"]["serverInfo"]["name"] == "JAI"
        _send(proc, {"jsonrpc": "2.0", "method": "notifications/initialized"})
        with local.state.transaction(write=True):
            _send(proc, {"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                         "params": {"name": "jai_create_engagement", "arguments": create}})
            assert _read_line(proc.stderr).strip() == b"FIXTURE_OPERATION_STARTED"
            _send(proc, {"jsonrpc": "2.0", "method": "notifications/cancelled", "params": {"requestId": 2}})
            proc.stdin.close()
        assert proc.wait(timeout=15) in (0, 2)

    import anyio
    from mcp import ClientSession
    from mcp.client.stdio import stdio_client

    async def replay():
        async with stdio_client(_wire(script, path), errlog=sdk_errlog) as streams:
            async with ClientSession(*streams) as client:
                await client.initialize()
                first = await client.call_tool("jai_create_engagement", create)
                second = await client.call_tool("jai_create_engagement", create)
                assert first.structured_content["status"] == "ok" and first.structured_content == second.structured_content

    anyio.run(replay)
    with local.state.transaction(write=False) as db:
        assert db.execute("SELECT count(*) FROM engagement WHERE intent=?", ("Test cancelled write",)).fetchone()[0] == 1
