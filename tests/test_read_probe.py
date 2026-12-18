# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Exercise the W00-M fixture launcher against real HTTPS and local daemon state."""

import base64
from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
from http.client import HTTPSConnection
from pathlib import Path
import json
import os
import socket
import ssl
from threading import Event, Thread

import pytest

from test_web_authentication import _HEADER, _SECRET, certificate, idp
from test_web_daemon import _request as _daemon_request
from test_web_mcp_b0 import _args, _create, _service, inputs, local, routing_bundle
from test_web_mcp_http import _request, _rpc
from assurance.contracts import evaluate
from authentication.config import Deployment, OAUTH, PRIVATE_TUNNEL
from authentication.ingress import discard_x_forwarded_metadata
from authentication.oauth import Principal
from authentication.tunnel import TunnelAuthenticator
from mcp_b0.read_probe import _listener, _transport, main
from mcp_b0.registry import tool_matrix
from test_web_assurance import NOW, _scenario

pytestmark = pytest.mark.integration
_READS = {"jai_capabilities", "jai_route", "jai_get_contract", "jai_list_workflows", "jai_get_status",
          "jai_verify", "jai_get_artifact"}


def test_tunnel_proof_matches_only_its_listener_and_expires_at_deadline():
    moment = NOW
    principal = Principal("tenant-a", "owner", "private-tunnel-single-user", "fixture", frozenset({"catalog:read"}),
                          frozenset({"jai_list_workflows"}))
    listener = TunnelAuthenticator(principal, deadline=NOW + 1, clock=lambda: moment)
    other = TunnelAuthenticator(principal, deadline=NOW + 1, clock=lambda: moment)
    proof = listener.transport_proof()
    assert listener.authenticate(proof) is principal
    assert listener.authenticate(other.transport_proof()) is None
    assert listener.authenticate("Bearer fixture") is None
    moment += 1
    assert listener.authenticate(proof) is None


@pytest.fixture
def probe(local, idp, certificate, tmp_path, routing_bundle):
    pytest.importorskip("mcp")
    pytest.importorskip("uvicorn")
    raw, manifest, source, workflow = local.bundle
    ir_directory = tmp_path / "ir"
    ir_directory.mkdir()
    for name, content in (("canonical-ir.json", raw), ("ir-manifest.json", manifest)):
        member = ir_directory / name
        member.touch(mode=0o600)
        member.write_bytes(content)
    secret = tmp_path / "introspection-secret"
    secret.write_text(_SECRET + "\n")
    secret.chmod(0o600)
    config_path = tmp_path / "probe.json"
    config_path.touch(mode=0o600)
    service = _service(local)
    engagement = _create(service, workflow)["data"]["engagement_id"]
    body = b"W00-M synthetic fixture"
    job = service.call_tool("owner", "jai_submit_result", _args(
        {"draft": body.decode()}, engagement=engagement, key="result", revision=1))["data"]["job"]["job_id"]
    ref = local.service.execute("owner", _daemon_request(
        "jai_import_evidence", {"content": base64.b64encode(body).decode(), "media_type": "text/plain",
                                "classification": "confidential", "sha256": sha256(body).hexdigest()},
        engagement=engagement, revision=2, key="stage"))["evidence_refs"][0]
    foreign = local.service.execute("other-subject", local.create("foreign"))["data"]["engagement_id"]
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        resource = f"https://127.0.0.1:{port}/jai/mcp"
        idp.document.update(aud=resource, scope="catalog:read engagement:read artifact:read engagement:write receipt:submit")
        config = {
            "schema_version": "jai-web-read-probe/1", "profile": "B-read",
            "deployment": vars(idp.config).copy() | {"resource": resource, "port": port, "requests_per_minute": 100},
            "enrollment": {"subject": "owner", "tenant": "tenant-a", "client_id": "fixture-client"},
            "pins": {"source": source, "policy": local.catalogue.manifest["policy_sha256"],
                     "catalogue": routing_bundle[1], "state": sha256(local.state.snapshot()).hexdigest(),
                     "runtime": sha256(b"synthetic runtime manifest").hexdigest()},
            "probe_until": idp.now + 50, "secret_until": idp.now + 100,
            "ir_directory": str(ir_directory), "catalogue_directory": str(routing_bundle[0]),
            "state_directory": str(tmp_path / "draft"), "tls_certificate": str(certificate[0]),
            "tls_key": str(certificate[1]), "idp_ca": str(certificate[0]),
        }
        del config["deployment"]["browser_handoff"]
        config_path.write_text(json.dumps(config))
        yield config, config_path, secret, sock, (workflow, engagement, job, ref, foreign)


@contextmanager
def _run(config_path, secret, sock, idp, *, approved_edge=False):
    listener, _ = _listener(config_path, secret, clock=lambda: idp.now, approved_edge=approved_edge)
    startup = listener.startup
    ready = Event()

    async def notify(sockets=None):
        await startup(sockets=sockets)
        ready.set()

    listener.startup = notify
    thread = Thread(target=listener.run, kwargs={"sockets": [sock.dup()]}, daemon=True)
    thread.start()
    try:
        assert ready.wait(8) and listener.started
        yield
    finally:
        listener.should_exit = True
        thread.join(8)
        assert not thread.is_alive()


@pytest.fixture(scope="module")
def tunnel_certificates(tmp_path_factory):
    from cryptography import x509
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives.hashes import SHA256
    from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

    root = tmp_path_factory.mktemp("b-read-adapter")
    certificates = []
    for serial, label in enumerate(("trusted-adapter", "untrusted-adapter"), start=1):
        private_key = ec.generate_private_key(ec.SECP256R1())
        name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, label)])
        leaf = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(private_key.public_key())
                .serial_number(serial)
                .not_valid_before(datetime(2020, 1, 1, tzinfo=timezone.utc))
                .not_valid_after(datetime(2090, 1, 1, tzinfo=timezone.utc))
                .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
                .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.CLIENT_AUTH]), critical=False)
                .sign(private_key, SHA256()))
        cert, key = root / f"{label}.pem", root / f"{label}-key.pem"
        cert.touch(mode=0o600)
        cert.write_bytes(leaf.public_bytes(serialization.Encoding.PEM))
        key.touch(mode=0o600)
        key.write_bytes(private_key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                                  serialization.NoEncryption()))
        certificates.append((cert, key))
    return certificates


@pytest.fixture
def tunnel_probe(probe, tunnel_certificates):
    oauth, config_path, _, sock, fixture = probe
    config = {key: value for key, value in oauth.items() if key not in {"secret_until", "idp_ca"}}
    config["deployment"] = {
        "schema_version": "jai-web-deployment/1", "auth_mode": PRIVATE_TUNNEL, "exposure": "private-tunnel",
        "resource": oauth["deployment"]["resource"], "port": oauth["deployment"]["port"],
    }
    config["enrollment"] = {"subject": "owner", "tenant": "tenant-a"}
    trusted, _ = tunnel_certificates
    leaf = ssl.PEM_cert_to_DER_cert(trusted[0].read_text())
    config["tunnel"] = {
        "connection_id": "synthetic-tunnel", "access_boundary_sha256": sha256(b"local adapter fixture").hexdigest(),
        "client_certificate": str(trusted[0]), "client_certificate_sha256": sha256(leaf).hexdigest(),
    }
    config_path.write_text(json.dumps(config))
    return config, config_path, sock, fixture


def test_tunnel_doctor_requires_explicit_consistent_isolated_deployment(tunnel_probe, idp, capsys):
    config, config_path, _, _ = tunnel_probe
    argv = ["doctor", "--config", str(config_path)]
    assert main(argv, clock=lambda: idp.now) == 0
    _, binding_line = capsys.readouterr().out.splitlines()
    binding = json.loads(binding_line)
    assert binding["schema_version"] == "jai-web-deployment-authentication/1"
    assert binding["mode"] == PRIVATE_TUNNEL and len(binding["boundary_sha256"]) == 64
    changed = config | {"tunnel": config["tunnel"] | {"access_boundary_sha256": "1" * 64}}
    config_path.write_text(json.dumps(changed))
    assert main(argv, clock=lambda: idp.now) == 0
    assert json.loads(capsys.readouterr().out.splitlines()[-1])["boundary_sha256"] != binding["boundary_sha256"]
    for override in (
            {"profile": "B0"}, {"idp_ca": None}, {"probe_until": idp.now},
            {"enrollment": config["enrollment"] | {"scopes": ["receipt:submit"]}}, {"tunnel": {}},
            {"tunnel": config["tunnel"] | {"client_certificate_sha256": "0"*64}},
            {"tunnel": config["tunnel"] | {"client_certificate": "/missing-adapter-cert.pem"}},
            *({"deployment": config["deployment"] | fields} for fields in (
                {"auth_mode": "oauth"}, {"auth_mode": "anonymous"}, {"exposure": "https-proxy"},
                {"bind": "0.0.0.0"}, {"port": config["deployment"]["port"] + 1},
                {"resource": "https://example.invalid/jai/mcp"}, {"issuer": "https://idp.invalid"},
                {"introspection_endpoint": "https://idp.invalid/introspect"},
            )),
    ):
        config_path.write_text(json.dumps(config | override))
        assert main(argv, clock=lambda: idp.now) == 2, override
        assert capsys.readouterr().out == "B_READ_STARTUP_REFUSED\n"
    config_path.write_text(json.dumps({key: value for key, value in config.items() if key != "tunnel"}))
    assert main(argv, clock=lambda: idp.now) == 2
    config_path.write_text(json.dumps(config))
    assert main(argv + ["--approved-edge"], clock=lambda: idp.now) == 2
    assert main(argv + ["--introspection-secret-file", "/unused"], clock=lambda: idp.now) == 2
    deployment = Deployment.from_json(json.dumps(config["deployment"]).encode())
    with pytest.raises(ValueError, match="INVALID_CONFIG"):
        deployment.protected_resource_metadata()
    assert not idp.calls


def test_private_tunnel_can_discard_x_forwarded_without_trusting_it(tunnel_probe, tunnel_certificates,
                                                                 idp, certificate):
    config, config_path, sock, _ = tunnel_probe
    _, default_scope = _listener(config_path, None, clock=lambda: idp.now, approved_edge=False)
    config["tunnel"]["discard_x_forwarded"] = False
    config_path.write_text(json.dumps(config))
    _, disabled_scope = _listener(config_path, None, clock=lambda: idp.now, approved_edge=False)
    assert disabled_scope == default_scope
    config["tunnel"]["discard_x_forwarded"] = "true"
    config_path.write_text(json.dumps(config))
    with pytest.raises(ValueError, match="invalid private tunnel enrollment"):
        _listener(config_path, None, clock=lambda: idp.now, approved_edge=False)
    config["tunnel"]["discard_x_forwarded"] = True
    config_path.write_text(json.dumps(config))
    _, compatibility_scope = _listener(config_path, None, clock=lambda: idp.now, approved_edge=False)
    assert compatibility_scope["boundary_sha256"] != default_scope["boundary_sha256"]
    port = config["deployment"]["port"]
    trusted, _ = tunnel_certificates
    context = ssl.create_default_context(cafile=str(certificate[0]))
    context.load_cert_chain(*trusted)
    forwarded = {"X-Forwarded-Host": "untrusted.invalid", "X-Forwarded-For": "203.0.113.8"}

    def request(method="tools/list", params=None, *, extra=(), tls=context, host=None):
        connection = HTTPSConnection("127.0.0.1", port, context=tls, timeout=5)
        try:
            connection.putrequest("POST", "/jai/mcp", skip_host=True)
            for name, value in (("Host", host or f"127.0.0.1:{port}"), ("Content-Type", "application/json"),
                                ("Accept", "application/json, text/event-stream"), *extra):
                connection.putheader(name, value)
            body = json.dumps(_rpc(method, params)).encode()
            connection.putheader("Content-Length", str(len(body)))
            connection.endheaders(body)
            response = connection.getresponse()
            return response.status, json.loads(response.read())
        finally:
            connection.close()

    extras = tuple(forwarded.items())
    with _run(config_path, None, sock, idp):
        initialize = {"protocolVersion": "2025-11-25", "capabilities": {},
                      "clientInfo": {"name": "synthetic", "version": "1"}}
        assert request("initialize", initialize, extra=extras)[0] == 200
        meta = {"io.modelcontextprotocol/protocolVersion": "2026-07-28",
                "io.modelcontextprotocol/clientCapabilities": {}}
        status, _ = request("server/discover", {"_meta": meta}, extra=extras + (
            ("MCP-Protocol-Version", "2026-07-28"), ("MCP-Method", "server/discover")))
        assert status == 200
        status, wire = request(extra=extras)
        assert status == 200 and {tool["name"] for tool in wire["result"]["tools"]} == _READS
        assert request(extra=extras + (("Forwarded", "for=203.0.113.8"),))[0] == 400
        assert request(extra=extras + (("X-Forwarded-Host", "duplicate.invalid"),))[0] == 400
        assert request(extra=extras + (("X-JAI-Principal", "forged"),))[0] == 403
        assert request(extra=(("X-Forwarded-Host", f"127.0.0.1:{port}"),), host="untrusted.invalid")[0] == 403
        uncredentialed = ssl.create_default_context(cafile=str(certificate[0]))
        with pytest.raises((ssl.SSLError, ConnectionResetError, BrokenPipeError)):
            request(extra=extras, tls=uncredentialed)
    assert not idp.calls


def test_discard_x_forwarded_metadata_preserves_header_limits():
    ordinary = [(b"host", b"127.0.0.1"), (b"forwarded", b"for=127.0.0.1")]
    metadata = (b"X-Forwarded-Proto", b"https")
    assert discard_x_forwarded_metadata(ordinary) is ordinary
    assert discard_x_forwarded_metadata([*ordinary, metadata]) == ordinary
    for rejected in (
        [metadata, (b"x-forwarded-proto", b"http")],
        [(b"x-forwarded- proto", b"https")],
        [(b"x-forwarded-proto", b"https\x00")],
        [(b"x-forwarded-for", b"0" * 16_384)],
        [metadata, *((f"x-{i}".encode(), b"") for i in range(40))],
    ):
        assert discard_x_forwarded_metadata(rejected) is rejected


def test_private_tunnel_local_tls_reads_denials_shutdown_and_restart(tunnel_probe, tunnel_certificates,
                                                                  local, idp, certificate):
    config, config_path, sock, fixture = tunnel_probe
    workflow, engagement, job, ref, foreign = fixture
    port = config["deployment"]["port"]
    before = local.state.snapshot()
    headers = {"Accept": "application/json, text/event-stream", "Content-Type": "application/json"}
    trusted, untrusted = tunnel_certificates

    def request(method="tools/list", params=None, *, credential=trusted, extra=None,
                target="/jai/mcp", verb="POST"):
        context = ssl.create_default_context(cafile=str(certificate[0]))
        if credential is not None:
            context.load_cert_chain(*credential)
        client = HTTPSConnection("127.0.0.1", port, context=context, timeout=5)
        try:
            client.request(verb, target, json.dumps(_rpc(method, params)), headers | (extra or {}))
            response = client.getresponse()
            return response.status, json.loads(response.read()), response.getheader("WWW-Authenticate")
        finally:
            client.close()

    def call(name, arguments=None, *, code=None):
        status, wire, challenge = request("tools/call", {"name": name, "arguments": arguments or _args()})
        assert status == 200 and challenge is None, wire
        result = wire["result"]
        assert result["isError"] == (code is not None)
        reply = result["structuredContent"]
        if code is not None:
            assert reply["error"]["code"] == code
        return reply

    with _run(config_path, None, sock, idp):
        for credential in (None, untrusted):
            with pytest.raises((ssl.SSLError, ConnectionResetError, BrokenPipeError)):
                request(credential=credential, extra={"Host": f"127.0.0.1:{port}", "X-Forwarded-Proto": "https"})
        for extra, code in (
                ({"Authorization": _HEADER}, 403), ({"X-User": "other-subject"}, 403),
                ({"X-JAI-Principal": "other-subject"}, 403), ({"Forwarded": "proto=https"}, 400),
                ({"X-Forwarded-For": "127.0.0.1"}, 400), ({"Origin": "https://other.invalid"}, 403),
                ({"Host": "other.invalid"}, 403),
        ):
            status, _, challenge = request(extra=extra)
            assert (status, challenge) == (code, None)
        assert request(target="/.well-known/oauth-protected-resource/jai/mcp", verb="GET")[::2] == (403, None)
        assert request(target="/jai/mcp?bypass=1")[0] == 403
        assert request("initialize", {"protocolVersion": "2025-11-25", "capabilities": {},
                                      "clientInfo": {"name": "local-adapter", "version": "1"}})[0] == 200
        assert {tool["name"] for tool in request()[1]["result"]["tools"]} == _READS
        capabilities = call("jai_capabilities")["data"]
        assert capabilities["qualification"] == "unqualified" and capabilities["native_writes"] is False
        selected, = call("jai_list_workflows", _args({"limit": 1}))["data"]["workflows"]
        assert selected["id"] == workflow
        contract = {"kind": "workflow", "id": workflow, "revision": selected["revision"]}
        assert call("jai_get_contract", _args(contract))["data"]["record_sha256"] == selected["digest"]
        route = call("jai_route", _args({"mode": "workflow", "query": workflow, "limit": 1}))
        assert route["data"]["result"]["candidates"][0]["id"] == workflow
        status_args = _args({"job_id": job}, engagement=engagement)
        observed = call("jai_get_status", status_args)
        assert observed["data"]["job"]["job_id"] == job
        assert call("jai_verify", status_args)["data"]["checks"]["draft_sha256"] == ref["sha256"]
        artifact = {"artifact_id": ref["artifact_id"], "sha256": ref["sha256"]}
        assert call("jai_get_artifact", _args(artifact, engagement=engagement))["evidence_refs"] == [ref]
        call("jai_get_status", _args(engagement=foreign), code="NOT_FOUND")
        status, forged, _ = request("tools/call", {
            "name": "jai_get_status", "arguments": _args(engagement=foreign) | {"subject": "other-subject"},
        })
        assert status == 200 and ("error" in forged or forged["result"]["isError"]), forged
        call("jai_get_contract", _args(contract | {"revision": "0"*64}), code="STALE_REVISION")
        call("jai_get_artifact", _args(artifact | {"sha256": "0"*64}, engagement=engagement), code="INTEGRITY_FAILURE")
        denied = {
            "jai_create_engagement": _args({"intent": "Synthetic probe", "workflow_id": workflow}, key="create"),
            "jai_submit_result": _args({"draft": "Synthetic probe"}, engagement=engagement, revision=3, key="write"),
            "jai_resume": _args({"job_id": job}, engagement=engagement, revision=3, key="resume"),
            "jai_submit_receipt": _args({"handle": "00000000-0000-4000-8000-000000000001",
                                         "expected_head": "0"*64, "receipt_json": "{}"}, engagement=engagement),
        }
        for name, row in tool_matrix()["operations"].items():
            if name not in _READS:
                call(name, denied.get(name), code="FORBIDDEN" if "tool" in row else "UNSUPPORTED_CAPABILITY")
        assert local.state.snapshot() == before

    with _run(config_path, None, sock, idp):
        restarted = call("jai_get_status", status_args)
        assert (restarted["revision"], restarted["data"]) == (observed["revision"], observed["data"])
        idp.now = config["probe_until"]
        assert request()[::2] == (403, None)
    sock.close()
    with pytest.raises(ConnectionRefusedError):
        request()
    assert local.state.snapshot() == before and not idp.calls


def _get(port, certificate, path, *, headers=None, method="GET"):
    client = HTTPSConnection("127.0.0.1", port, context=ssl.create_default_context(cafile=str(certificate[0])),
                             timeout=5)
    try:
        client.request(method, path, headers=headers or {})
        response = client.getresponse()
        data = response.read()
        return response.status, response.headers, json.loads(data) if data else None
    finally:
        client.close()



@pytest.mark.parametrize("uid,euid", [(0, 1000), (1000, 0), (0, 0)])
@pytest.mark.parametrize("auth_mode", [OAUTH, PRIVATE_TUNNEL])
def test_transport_rejects_root_before_loading_material(monkeypatch, uid, euid, auth_mode):
    from types import SimpleNamespace

    monkeypatch.setattr(os, "getuid", lambda: uid)
    monkeypatch.setattr(os, "geteuid", lambda: euid)
    with pytest.raises(ValueError, match="unprivileged"):
        _transport({}, SimpleNamespace(auth_mode=auth_mode), None, clock=lambda: NOW,
                   approved_edge=False, profile="B-read", operations=frozenset())


def test_legacy_probe_rejects_oversized_manifest_before_decoding(probe, idp):
    config, config_path, secret, _, _ = probe
    manifest = Path(config["ir_directory"]) / "ir-manifest.json"
    with manifest.open("r+b") as stream:
        stream.truncate(1024 * 1024 + 1)
    with pytest.raises(ValueError, match="read limit"):
        _listener(config_path, secret, clock=lambda: idp.now, approved_edge=False)

def test_main_checks_pins_credentials_and_edge_opt_in_before_start(probe, idp, capsys):
    config, config_path, secret, _, _ = probe
    argv = ["doctor", "--config", str(config_path), "--introspection-secret-file", str(secret)]
    assert main(argv, clock=lambda: idp.now) == 0
    assert "B_READ_DOCTOR_OK" in capsys.readouterr().out
    for changes in ({"profile": "B0"}, {"probe_until": idp.now}, {"secret_until": idp.now},
                    {"pins": config["pins"] | {"policy": "0"*64}},
                    {"pins": config["pins"] | {"source": "0"*64}},
                    {"pins": config["pins"] | {"catalogue": "0"*64}},
                    {"pins": config["pins"] | {"state": "0"*64}},
                    {"deployment": config["deployment"] | {"resource": "https://example.invalid/jai/mcp",
                                                             "exposure": "https-proxy"}},
                    {"deployment": config["deployment"] | {"bind": "0.0.0.0"}}):
        config_path.write_text(json.dumps(config | changes))
        assert main(argv, clock=lambda: idp.now) == 2, changes
    config_path.write_text(json.dumps(config))
    secret.chmod(0o644)
    assert main(argv, clock=lambda: idp.now) == 2
    secret.chmod(0o600)
    secret.write_text("")
    assert main(argv, clock=lambda: idp.now) == 2
    assert capsys.readouterr().out.splitlines() == ["B_READ_STARTUP_REFUSED"] * 11
    assert idp.calls == []


def test_pinned_read_probe_https_attach_discovery_denials_and_restart(probe, local, idp, certificate):
    config, config_path, secret, sock, fixture = probe
    workflow, engagement, job, ref, foreign = fixture
    port = config["deployment"]["port"]
    path = "/jai/mcp"
    metadata_path = "/.well-known/oauth-protected-resource" + path
    resource = config["deployment"]["resource"]
    before = local.state.snapshot()

    def rpc(method, params=None, headers=None):
        return _request(port, certificate, _rpc(method, params), target=path, headers=headers)

    def call(name, arguments=None):
        status, wire, session = rpc("tools/call", {"name": name, "arguments": arguments or _args()})
        assert status == 200 and session is None, wire
        answer = wire["result"]
        assert answer["isError"] == (answer["structuredContent"]["status"] == "error")
        return answer["structuredContent"]

    with _run(config_path, secret, sock, idp):
        status, headers, _ = _get(port, certificate, path, method="POST")
        scopes = "artifact:read catalog:read engagement:read"
        metadata_url = f"https://127.0.0.1:{port}{metadata_path}"
        assert status == 401 and headers["WWW-Authenticate"] == (
            f'Bearer resource_metadata="{metadata_url}", scope="{scopes}"')
        assert headers["Cache-Control"] == "no-store"
        status, headers, metadata = _get(port, certificate, metadata_path)
        assert status == 200 and headers["Cache-Control"] == "no-store"
        assert metadata == {"resource": resource, "authorization_servers": [idp.config.issuer],
                            "scopes_supported": scopes.split(), "bearer_methods_supported": ["header"]}
        assert idp.calls == []
        for target, headers, code in (
                (metadata_path + "?ignored=1", {}, 403), (metadata_path + "/", {}, 403),
                (metadata_path, {"Host": "other.invalid"}, 403),
                (metadata_path, {"Origin": "https://other.invalid"}, 403),
                (metadata_path, {"Forwarded": "proto=https"}, 400)):
            assert _get(port, certificate, target, headers=headers)[0] == code
        assert _get(port, certificate, metadata_path, method="POST")[0] == 403
        assert _get(port, certificate, path)[0] == 401
        status, headers, _ = _get(port, certificate, path, headers={"Authorization": _HEADER})
        assert status == 405 and headers["Allow"] == "POST"
        status, wire, session = rpc("initialize", {
            "protocolVersion": "2025-11-25", "capabilities": {}, "clientInfo": {"name": "fixture", "version": "1"},
        })
        assert status == 200 and session is None and wire["result"]["protocolVersion"] == "2025-11-25"
        status, wire, _ = rpc("tools/list")
        assert status == 200 and {row["name"] for row in wire["result"]["tools"]} == _READS
        capabilities = call("jai_capabilities")
        assert capabilities["assurance_profile"] == "B-read"
        assert capabilities["data"]["qualification"] == "unqualified"
        assert capabilities["data"]["available_tools"] == sorted(_READS)
        assert capabilities["data"]["native_writes"] is False
        assert capabilities["data"]["carrier"] == "none"
        assert {item["qualification"] for item in capabilities["data"]["readiness"].values()} == {"unqualified"}

        page = call("jai_list_workflows", _args({"limit": 1}))["data"]
        selected, = page["workflows"]
        assert selected["id"] == workflow and page["source_sha256"] == config["pins"]["source"]
        contract = call("jai_get_contract", _args({"kind": "workflow", "id": workflow,
                                                  "revision": selected["revision"]}))["data"]
        assert contract["record_sha256"] == selected["digest"]
        route = call("jai_route", _args({"mode": "workflow", "query": workflow, "limit": 1}))["data"]
        assert [row["id"] for row in route["result"]["candidates"]] == [workflow]

        status_args = _args({"job_id": job}, engagement=engagement)
        observed = call("jai_get_status", status_args)
        assert observed["revision"] == 3 and observed["data"]["job"]["state"] == "READY"
        assert call("jai_verify", status_args)["data"]["checks"]["draft_sha256"] == ref["sha256"]
        result = call("jai_get_artifact", _args({"artifact_id": ref["artifact_id"], "sha256": ref["sha256"]},
                                              engagement=engagement))
        assert result["data"] == {"transfer": "external-handoff-required"} and result["evidence_refs"] == [ref]
        assert "W00-M synthetic fixture" not in json.dumps(result)
        assert call("jai_get_status", _args(engagement=foreign))["error"]["code"] == "NOT_FOUND"
        denied_arguments = {
            "jai_create_engagement": _args({"intent": "Synthetic probe", "workflow_id": workflow}, key="create"),
            "jai_submit_result": _args({"draft": "Synthetic probe"}, engagement=engagement, revision=3, key="write"),
            "jai_resume": _args({"job_id": job}, engagement=engagement, revision=3, key="resume"),
            "jai_submit_receipt": _args({"handle": "00000000-0000-4000-8000-000000000001",
                                         "expected_head": "0"*64, "receipt_json": "{}"}, engagement=engagement),
        }
        for name, row in tool_matrix()["operations"].items():
            if name not in _READS:
                expected = "FORBIDDEN" if "tool" in row else "UNSUPPORTED_CAPABILITY"
                assert call(name, denied_arguments.get(name))["error"]["code"] == expected, name

        for changes in ({"active": False}, {"iss": "https://wrong.invalid"}, {"aud": "https://wrong.invalid"},
                        {"sub": "other"}, {"client_id": "other"}, {"resource": resource + "/other"},
                        {"exp": idp.now}):
            saved = idp.document.copy()
            idp.document.update(changes)
            assert rpc("tools/list")[0] == 401, changes
            idp.document = saved
        assert rpc("tools/list", headers={"Authorization": "Bearer unknown"})[0] == 401
        idp.document["scope"] = "catalog:read"
        assert call("jai_get_status", status_args)["error"]["code"] == "FORBIDDEN"
        assert local.state.snapshot() == before

    idp.document["scope"] = "catalog:read engagement:read artifact:read"
    with _run(config_path, secret, sock, idp):
        restarted = call("jai_get_status", status_args)
        assert (restarted["revision"], restarted["data"]) == (observed["revision"], observed["data"])
        idp.document["exp"] = config["probe_until"] + 30
        idp.now = config["probe_until"]
        assert rpc("tools/list")[0] == 401
    assert local.state.snapshot() == before


def test_evaluator_probe_is_current_and_cannot_qualify_or_mutate():
    request, context = _scenario("B-read", "jai_get_status")
    context["scope"].update(host="chatgpt", surface="work")
    context["evidence"] = []
    assert evaluate(request, context, now=NOW)["outcome"] == "blocked"
    result = evaluate(request, context, now=NOW, read_probe_until=NOW + 1)
    assert (result["outcome"], result["authorization"], result["qualification"]) == (
        "allow", "feasibility-only", "unqualified")
    assert result["verified_capabilities"] == []
    assert evaluate(request, context, now=NOW + 1, read_probe_until=NOW + 1)["outcome"] == "deny"
    context["policy"]["allowed"] = False
    assert evaluate(request, context, now=NOW, read_probe_until=NOW + 1)["reason"] == "NATIVE_POLICY_DENIED"
    request, context = _scenario("B0", "jai_submit_result")
    assert evaluate(request, context, now=NOW, read_probe_until=NOW + 1)["outcome"] == "deny"
