# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Exercise real authenticated introspection, deployment guards and native policy composition."""

import base64
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import ssl
import subprocess
import sys
from threading import Event, Thread
from urllib.parse import parse_qs

import pytest

from test_web_assurance import NOW, _scenario, _sha
from test_web_daemon import _Host, _error, bundle

WEB = Path(__file__).resolve().parents[1] / ".ai/setup/web"
sys.path.insert(0, str(WEB))

from authentication.config import Deployment, main
from authentication.ingress import Ingress, Rejected, check_browser_proof, discard_x_forwarded_metadata
from authentication.oauth import Authenticator, Enrollment, Principal
from authentication.policy import Authorization, ObjectPolicy
from authentication.secrets import InjectedSecrets, Purpose, Secret, introspection_secret
from authentication.secrets import SecretStore
from inspect import signature
from authentication.tunnel import TunnelAuthenticator
from daemon.service import Principal as DaemonPrincipal


# Synthetic opaque handles and Basic fixture inputs have no real account or key material.
_HEADER = "Bearer synthetic-access-handle"
_SECRET = "test-introspection-credential:+"
_ENROLLMENT = Enrollment("owner", "fixture-client", "tenant-a", frozenset({
    "jai_get_status", "jai_list_workflows", "jai_submit_result", "jai_create_engagement", "jai_dispatch",
}))


@pytest.fixture(scope="module")
def certificate(tmp_path_factory):
    path = tmp_path_factory.mktemp("introspection-tls")
    cert, key = path / "cert.pem", path / "key.pem"
    subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2",
                    "-subj", "/CN=localhost", "-addext", "subjectAltName=DNS:localhost,IP:127.0.0.1",
                    "-keyout", str(key), "-out", str(cert)], check=True, capture_output=True)
    return cert, key


@pytest.fixture
def idp(certificate):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_POST(self):
            supplied = self.headers.get("Authorization", "")
            assert supplied.startswith("Basic ")
            identity = base64.b64decode(supplied.removeprefix("Basic ")).decode("ascii")
            inputs = parse_qs(self.rfile.read(int(self.headers["Content-Length"])).decode("ascii"))
            self.server.calls.append((self.path, identity, inputs))
            if self.server.delay:
                self.server.started.set()
                self.server.release.wait(timeout=10)
            status = self.server.status
            document = self.server.document
            if (identity != "resource-server:test-introspection-credential%3A%2B"
                    or inputs != {"token": ["synthetic-access-handle"], "token_type_hint": ["access_token"]}):
                status, document = 401, {}
            self.send_response(status)
            if status == 302:
                self.send_header("Location", "https://never-contact.example.invalid/oauth/introspect")
            self.send_header("Content-Type", "application/json")
            for name, value in self.server.response_headers:
                self.send_header(name, value)
            self.end_headers()
            body = document if type(document) is bytes else json.dumps(document).encode()
            try:
                self.wfile.write(body)
            except (BrokenPipeError, OSError):
                pass

    cert, key = certificate
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.load_cert_chain(cert, key)
    server.socket = tls.wrap_socket(server.socket, server_side=True)
    base = f"https://127.0.0.1:{server.server_port}"
    server.config = Deployment("jai-web-deployment/1", base, base + "/oauth/introspect",
                               "https://localhost:18791/mcp", "resource-server")
    server.cafile = str(cert)
    server.calls = []
    server.status = 200
    server.response_headers = []
    server.delay = False
    server.started, server.release = Event(), Event()
    server.now = NOW
    server.enrollment = _ENROLLMENT
    server.secret = Secret(_SECRET, NOW + 100)
    server.document = {"active": True, "iss": base, "aud": server.config.resource, "token_type": "Bearer",
                       "sub": "owner", "client_id": "fixture-client", "scope": "engagement:read",
                       "exp": NOW + 20, "iat": NOW - 4, "nbf": NOW - 3}
    thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.02})
    thread.start()
    try:
        yield server
    finally:
        server.release.set()
        server.shutdown()
        thread.join()
        server.server_close()


def _auth(idp, **settings):
    return Authenticator(replace(idp.config, **settings), InjectedSecrets(
        lambda purpose: idp.secret if purpose == Purpose.OAUTH_INTROSPECTION else None),
        lambda: idp.enrollment, clock=lambda: idp.now, cafile=idp.cafile)


def _config(**replacements):
    raw = json.loads((WEB / "authentication/deployment.example.json").read_bytes())
    return Deployment.from_json(json.dumps(raw | replacements).encode())


def test_authenticates_real_https_and_intersects_local_grants(idp):
    auth = _auth(idp)
    assert auth.preflight()
    first = auth.authenticate(_HEADER)
    assert (first.issuer, first.client_id, first.tenant, first.subject, first.kind) == (
        idp.config.issuer, "fixture-client", "tenant-a", "owner", "operator")
    assert first.scopes == {"engagement:read"} and first.operations == {"jai_get_status"}
    assert _SECRET not in repr(first) and _HEADER not in repr(first)
    assert idp.calls[0][0] == "/oauth/introspect"
    idp.document["aud"] = [idp.config.resource]
    assert auth.authenticate(_HEADER) == first
    idp.document["active"] = False
    assert auth.authenticate(_HEADER) is None
    assert len(idp.calls) == 3


@pytest.mark.parametrize("changes", [
    {"active": False}, {"active": 1}, {"token_type": "refresh_token"}, {"token_type": None},
    {"iss": "https://elsewhere.example.invalid"}, {"aud": "https://wrong.example.invalid/mcp"},
    {"aud": ["https://localhost:18791/mcp", "https://wrong.example.invalid/mcp"]},
    {"aud": "resource-server"}, {"resource": "https://wrong.example.invalid/mcp"},
    {"sub": "someone-else"}, {"client_id": "wrong-client"}, {"client_id": None},
    {"exp": NOW}, {"exp": None}, {"exp": float(NOW + 1)}, {"nbf": NOW + 1}, {"iat": NOW + 1},
    {"scope": "engagement:read *"}, {"scope": "engagement:read engagement:read"}, {"scope": "ENGAGEMENT:READ"},
    {"scope": "engagement:read  catalog:read"}, {"scope": ""}, {"cnf": {}},
])
def test_rejects_bad_introspection_claims(idp, changes):
    idp.document.update(changes)
    assert _auth(idp).authenticate(_HEADER) is None


@pytest.mark.parametrize("header", [
    None, "", "Basic synthetic", "Bearer", "Bearer bad value", "Bearer bad\r\nvalue",
    "Bearer " + "x" * 4097, "Bearer eyJhbGciOiJub25lIn0.e30.",
    "Bearer eyJhbGciOiJIUzI1NiJ9.e30.badsignature", {"issuer": "https://issuer.example.invalid"},
])
def test_rejects_missing_malformed_oversized_and_jwt_bearers_before_network(idp, header):
    assert _auth(idp).authenticate(header) is None
    assert idp.calls == []


@pytest.mark.parametrize("status,document", [
    (302, {}), (503, {}), (200, b'{"active":true,"active":false}'),
    (200, b'{' + b' ' * 8192 + b'}'), (200, b'["invalid"]'), (200, b'\xff'),
])
def test_rejects_redirect_and_introspection_failures(idp, status, document, caplog, capsys):
    idp.status, idp.document = status, document
    assert _auth(idp).authenticate(_HEADER) is None
    assert len(idp.calls) == 1
    assert not caplog.text
    captured = capsys.readouterr()
    assert captured.out == captured.err == ""


@pytest.mark.parametrize("headers", [
    [("Content-Length", "8000")],
    [("Content-Length", "999999")],
    [("Content-Length", "1"), ("Content-Length", "1")],
    [("Content-Length", "8000"), ("Transfer-Encoding", "chunked")],
])
def test_rejects_invalid_or_truncated_introspection_framing(idp, headers):
    idp.response_headers = headers
    assert _auth(idp).authenticate(_HEADER) is None


def test_rejects_non_json_constants_even_in_optional_claims(idp):
    idp.document["extension"] = float("nan")
    assert _auth(idp).authenticate(_HEADER) is None


def test_rejects_untrusted_tls_bad_client_secret_and_unknown_handle(idp):
    without_fixture_trust = Authenticator(idp.config, InjectedSecrets(lambda _: idp.secret), lambda: _ENROLLMENT)
    assert without_fixture_trust.authenticate(_HEADER) is None and idp.calls == []
    auth = _auth(idp)
    assert auth.authenticate("Bearer unknown-handle") is None
    idp.secret = Secret("revoked-client-secret", NOW + 10)
    assert auth.authenticate(_HEADER) is None
    assert len(idp.calls) == 2


def test_expires_and_revalidates_with_bounded_clock_skew(idp):
    auth = _auth(idp, clock_skew_seconds=2)
    idp.document["nbf"] = NOW + 2
    assert auth.authenticate(_HEADER) is not None
    idp.now -= 1
    assert auth.authenticate(_HEADER) is None
    idp.now = NOW + 21
    assert auth.authenticate(_HEADER) is not None
    idp.now += 1
    assert auth.authenticate(_HEADER) is None
    idp.now = NOW
    idp.enrollment = None
    assert auth.authenticate(_HEADER) is None and not auth.preflight()
    assert len(idp.calls) == 4


def test_timeout_and_outstanding_validation_are_bounded(idp):
    idp.delay = True
    auth = _auth(idp, max_inflight=1, introspection_timeout_seconds=1)
    result = []
    client = Thread(target=lambda: result.append(auth.authenticate(_HEADER)))
    client.start()
    try:
        assert idp.started.wait(timeout=5)
        assert auth.authenticate(_HEADER) is None
        client.join(timeout=3)
        assert not client.is_alive() and result == [None] and len(idp.calls) == 1
    finally:
        idp.release.set()
        client.join(timeout=5)


@pytest.mark.parametrize("change", ["tenant", "expiry", "rotation"])
def test_revocation_or_tenant_change_during_introspection_denies(idp, change):
    idp.delay = True
    auth = _auth(idp)
    result = []
    client = Thread(target=lambda: result.append(auth.authenticate(_HEADER)))
    client.start()
    try:
        assert idp.started.wait(timeout=2)
        if change == "tenant":
            idp.enrollment = replace(idp.enrollment, tenant="different-tenant")
        elif change == "expiry":
            idp.secret = Secret(_SECRET, NOW + 1)
            idp.now += 1
        else:
            idp.secret = Secret("rotated-fixture-secret", NOW + 100)
    finally:
        idp.release.set()
        client.join(timeout=4)
    assert result == [None]


def test_injected_credentials_have_distinct_purpose_expiry_and_opaque_errors(idp, caplog):
    def refusal(purpose):
        raise RuntimeError(f"Synthetic fixture diagnostic {_SECRET} {purpose}")
    store = InjectedSecrets(refusal)
    assert store.get(Purpose.OAUTH_INTROSPECTION) is None
    assert store.get("native-signing-key") is None
    assert introspection_secret(store, NOW) is None
    assert _SECRET not in repr(idp.secret)
    auth = _auth(idp)
    for secret in (None, Secret(_SECRET, NOW), Secret("newline\nvalue", NOW + 10)):
        idp.secret = secret
        assert not auth.preflight()
        assert auth.authenticate(_HEADER) is None
    assert not idp.calls and not caplog.text


@pytest.mark.parametrize("changes", [
    {"bind": "0.0.0.0"}, {"bind": "::"}, {"resource": "https://remote.example.invalid/mcp"},
    {"exposure": "private-tunnel"}, {"resource": "http://localhost/mcp"},
    {"resource": "https://localhost:443/mcp"}, {"resource": "https://localhost/mcp?token=synthetic"}, {"resource": "https://localhost/../mcp"},
    {"introspection_endpoint": "https://attacker.example.invalid/introspect"},
    {"introspection_endpoint": "http://idp.example.invalid/introspect"},
    {"introspection_endpoint": "https://idp.example.invalid/introspect#fragment"},
    {"issuer": "https://user@idp.example.invalid"}, {"issuer": "https://idp.example.invalid?oauth"},
    {"clock_skew_seconds": 31}, {"max_inflight": 1.0}, {"max_request_bytes": 4_000_000},
    {"request_timeout_seconds": 3}, {"unknown": "ignored"}, {"browser_handoff": None},
    {"introspection_client_secret": "fixture"},
])
def test_invalid_deployment_fails_closed(changes):
    with pytest.raises(ValueError, match="^INVALID_CONFIG$"):
        _config(**changes)


def test_config_loopback_defaults_metadata_and_doctor(tmp_path, capsys):
    """Bind the metadata to the validated resource, issuer and exact scope vocabulary."""
    deploy = _config()
    assert signature(SecretStore.get) == signature(InjectedSecrets.get)
    credential = Secret(_SECRET, NOW + 1)
    store = InjectedSecrets(lambda purpose: credential if purpose == Purpose.OAUTH_INTROSPECTION else None)
    assert store.get(Purpose.OAUTH_INTROSPECTION) is credential
    assert introspection_secret(store, NOW) == _SECRET
    assert introspection_secret(store, NOW + 1) is None
    assert deploy.bind == "127.0.0.1" and deploy.exposure == "loopback"
    metadata = deploy.protected_resource_metadata()
    assert metadata["resource"] == deploy.resource and metadata["authorization_servers"] == [deploy.issuer]
    assert metadata["bearer_methods_supported"] == ["header"] and "artifact:read" in metadata["scopes_supported"]
    nested = replace(deploy, resource="https://localhost:18791/jai/mcp")
    assert Deployment.protected_resource_metadata_url.fget(nested) == (
        "https://localhost:18791/.well-known/oauth-protected-resource/jai/mcp")
    assert nested.protected_resource_metadata_url == (
        "https://localhost:18791/.well-known/oauth-protected-resource/jai/mcp")
    assert Deployment.protected_resource_metadata(nested, scopes=frozenset({"catalog:read"}))[
        "scopes_supported"] == ["catalog:read"]
    with pytest.raises(ValueError, match="^INVALID_CONFIG$"):
        nested.protected_resource_metadata(scopes=frozenset({"unknown:read"}))
    example = WEB / "authentication/deployment.example.json"
    loaded = Deployment.from_json(example.read_bytes())
    assert loaded.resource == json.loads(example.read_bytes())["resource"]
    assert main([str(example)]) == 0
    assert capsys.readouterr().out == "OK (configuration only)\n"
    bad = tmp_path / "bad.json"
    bad.write_text('{"issuer":"first","issuer":"second"}')
    with pytest.raises(ValueError, match="INVALID_CONFIG"):
        Deployment.from_json(bad.read_bytes())
    assert main([str(bad)]) == 2
    assert main([str(tmp_path / "missing.json")]) == 2
    assert capsys.readouterr().out == "INVALID_CONFIG\n" * 2


@pytest.mark.parametrize("exposure", ["https-proxy", "private-tunnel"])
def test_remote_modes_require_explicit_https_and_keep_loopback_backend(exposure):
    deploy = _config(exposure=exposure, resource="https://relay.example.invalid/jai/mcp")
    assert deploy.bind == "127.0.0.1"
    with pytest.raises(ValueError, match="INVALID_CONFIG"):
        _config(exposure=exposure, resource="http://relay.example.invalid/jai/mcp")


def _admit(boundary, **replacements):
    return boundary.admit(**({"peer": "127.0.0.1", "method": "POST", "target": "/mcp",
                              "headers": [("Host", "localhost:18791"), ("Authorization", _HEADER)],
                              "body_bytes": 128} | replacements))


@pytest.mark.parametrize("changes", [
    {"peer": "192.0.2.1"}, {"peer": "malformed"}, {"target": "/mcp?access_token=synthetic"},
    {"target": "https://localhost:18791/mcp"}, {"method": "OPTIONS"}, {"body_bytes": 365_001},
    {"headers": [("Host", "bad.example.invalid"), ("X-Forwarded-Host", "localhost:18791")]},
    {"headers": [("Host", "localhost:18791"), ("hOsT", "localhost:18791")]},
    {"headers": [("Host", "localhost:18791"), ("Origin", "https://other.example.invalid")]},
    {"headers": [("Host", "localhost:18791"), ("Cookie", "session=fixture")]},
    {"headers": [("Host", "localhost:18791"), ("Authorization", "secret\r\nAuthorization")]},
    {"headers": [("Host", "localhost:18791"), ("Forwarded", "proto=https")]},
    {"headers": [("Host", "localhost:18791"), ("X-Forwarded-Proto", "https")]},
])
def test_ingress_rejects_ambiguous_or_untrusted_metadata(changes):
    with pytest.raises(Rejected, match="^(FORBIDDEN|INVALID_INPUT)$") as failure:
        with _admit(Ingress(_config()), **changes):
            pytest.fail("untrusted metadata admitted")
    assert len(failure.value.correlation_id) == 32


def test_ingress_rate_and_concurrency_with_controlled_clock():
    seconds = [0]
    ingress = Ingress(_config(requests_per_minute=2, max_inflight=1), clock=lambda: seconds[0])
    with Ingress.admit(ingress, peer="127.0.0.1", method="POST", target="/mcp",
                       headers=[("Host", "localhost:18791"), ("Authorization", _HEADER)],
                       body_bytes=128) as header:
        assert header == _HEADER
        with pytest.raises(Rejected, match="RATE_LIMITED"), _admit(ingress):
            pytest.fail("concurrent admission passed")
    with _admit(ingress):
        pass
    with pytest.raises(Rejected, match="RATE_LIMITED"), _admit(ingress):
        pytest.fail("rate limit passed")
    seconds[0] = 60
    with _admit(ingress):
        pass


def test_browser_requires_exact_origin_separate_session_and_atomic_bound_nonce():
    ingress = Ingress(_config(browser_handoff="https://127.0.0.1/authority/review"))
    route = {"browser": True, "target": "/authority/review"}
    headers = [("Host", "127.0.0.1"), ("Origin", "https://127.0.0.1"), ("Cookie", "session=fixture")]
    nonce = "n" * 32
    basis = _sha("review")
    session = object()
    pending = {(session, nonce, basis)}

    def consume(session, nonce, basis):
        try:
            pending.remove((session, nonce, basis))
            return True
        except KeyError:
            return False

    with _admit(ingress, **route, headers=headers) as bearer:
        assert bearer is None
        with pytest.raises(Rejected, match="FORBIDDEN"):
            check_browser_proof(None, nonce, basis=basis, consume=consume)
        with pytest.raises(Rejected, match="FORBIDDEN"):
            check_browser_proof(session, nonce, basis=_sha("other"), consume=consume)
        check_browser_proof(session, nonce, basis=basis, consume=consume)
        with pytest.raises(Rejected, match="FORBIDDEN"):
            check_browser_proof(session, nonce, basis=basis, consume=consume)
    for rejected_headers in (headers[:1], headers + [("Authorization", _HEADER)],
                             [headers[0], ("Origin", "https://localhost:18791")]):
        with pytest.raises(Rejected, match="FORBIDDEN"), _admit(ingress, **route, headers=rejected_headers):
            pytest.fail("browser handoff accepted unsafe metadata")


def _policy(idp, profile="B-read", operation="jai_get_status", **changes):
    request, context = _scenario(profile, operation)
    target = ObjectPolicy("tenant-a", "owner", request["engagement"], request["object"], request["revision"], context)
    objects = {(request["engagement"], request["object"]): replace(target, **changes)}
    boundary = Authorization(_auth(idp), lambda principal, op, engagement, obj: objects.get((engagement, obj)),
                             clock=lambda: idp.now)
    args = {"operation": operation, "profile": profile, "engagement": request["engagement"],
            "object_id": request["object"], "revision": request["revision"], "payload_sha256": request["payload_sha256"]}
    return boundary, args, context


def test_standalone_boundary_checks_scope_actor_and_opaque_object_visibility(idp):
    boundary, args, context = _policy(idp)
    context["actor"]["subject"] = "spoofed-issuer-user"
    allowed = boundary.authorize(_HEADER, **args)
    assert allowed.code == "AUTHORIZED" and allowed.principal.subject == "owner"
    assert boundary.authorize({"sub": "owner", "iss": idp.config.issuer}, **args).code == "UNAUTHENTICATED"
    assert boundary.authorize(_HEADER, **(args | {"object_id": "unknown"})).code == "NOT_FOUND"
    for other in ({"tenant": "someone-elses-tenant"}, {"owner": "someone-else"},
                  {"engagement": "different-engagement"}, {"object_id": "different-object"}):
        foreign, other_args, _ = _policy(idp, **other)
        denied = foreign.authorize(_HEADER, **other_args)
        assert denied.code == "NOT_FOUND" and denied.principal is None
    assert boundary.authorize(_HEADER, **(args | {"operation": "jai_sign"})).code == "UNSUPPORTED_CAPABILITY"
    assert boundary.authorize(None, **(args | {"operation": "jai_submit_result"})).code == "UNAUTHENTICATED"
    idp.document["scope"] = "catalog:read"
    assert boundary.authorize(_HEADER, **args).code == "FORBIDDEN"


def test_scope_and_profile_do_not_grant_mutation_capture_or_authority(idp):
    boundary, args, _ = _policy(idp, "B-read", "jai_submit_result")
    assert boundary.authorize(_HEADER, **args).code == "FORBIDDEN"
    idp.document["scope"] = "engagement:write receipt:submit job:dispatch"
    assert boundary.authorize(_HEADER, **args).code == "FORBIDDEN"
    b0, b0_args, _ = _policy(idp, "B0", "jai_submit_result")
    assert b0.authorize(_HEADER, **b0_args).code == "AUTHORIZED"
    for operation in ("admit_capture", "admit_independent_review", "apply_authority", "accept", "release"):
        assert b0.authorize(_HEADER, **(b0_args | {"operation": operation})).code == "FORBIDDEN"
    b1, b1_args, context = _policy(idp, "B1", "jai_dispatch")
    context["carrier"] = {"kind": "none", "configuration": "not-configured", "assignment": None}
    assert b1.authorize(_HEADER, **b1_args).code == "UNSUPPORTED_CAPABILITY"


def test_current_policy_revision_and_host_evidence_are_required(idp):
    boundary, args, context = _policy(idp)
    assert boundary.authorize(_HEADER, **(args | {"revision": _sha("stale")})).code == "STALE_REVISION"
    context["policy"]["allowed"] = False
    assert boundary.authorize(_HEADER, **args).code == "NOT_FOUND"
    assert boundary.authorize(_HEADER, **(args | {"revision": _sha("stale")})).code == "NOT_FOUND"
    for object_id in (args["object_id"], "unknown"):
        assert boundary.authorize(_HEADER, **(args | {"object_id": object_id, "revision": "bad"})).code == "INVALID_INPUT"
    context["policy"]["allowed"] = True
    for proof in context["evidence"]:
        proof["expires_at"] = NOW
    assert boundary.authorize(_HEADER, **args).code == "UNSUPPORTED_CAPABILITY"
    context["evidence"] = []
    assert boundary.authorize(_HEADER, **args).code == "UNSUPPORTED_CAPABILITY"


def test_lookup_failure_is_redacted(idp, caplog):
    _, args, _ = _policy(idp)

    def refusal(*_):
        raise RuntimeError(f"{_SECRET} {_HEADER}")

    response = Authorization(_auth(idp), refusal).authorize(_HEADER, **args)
    assert response.code == "NOT_FOUND"
    assert _SECRET not in repr(response) and _HEADER not in repr(response)
    assert not caplog.text


def test_unmodified_daemon_contract_reauthenticates_before_cached_result(idp, bundle, tmp_path):
    idp.document["scope"] = "engagement:write"
    auth = _auth(idp)
    host = _Host(bundle, tmp_path / "authentication-integration")

    def adapt(session):
        principal = auth.authenticate(session)
        if principal is not None:
            return DaemonPrincipal(principal.tenant, principal.subject, principal.kind,
                                   principal.scopes, principal.operations)
        return None

    service = host.restart(authenticate=adapt)
    request = host.create()
    result = service.execute(_HEADER, request)
    assert result["status"] == "ok" and len(idp.calls) == 2
    assert service.execute(_HEADER, request) == result and len(idp.calls) == 4
    _error(service.execute(_HEADER, request | {"tenant": "forged"}), "INVALID_INPUT")
    idp.document["active"] = False
    _error(service.execute(_HEADER, request), "UNAUTHENTICATED")
    idp.document["active"] = True
    host.policy_allowed = False
    assert service.execute(_HEADER, request)["status"] == "error"


def test_malformed_bearers_stop_before_enrollment_or_introspection(monkeypatch):
    """Reject malformed input before any clock, secret, enrollment or network lookup."""
    calls = []

    def unexpected(*args):
        calls.append(args)
        pytest.fail('Malformed input reached an authentication dependency')

    auth = Authenticator(_config(), InjectedSecrets(unexpected), unexpected, clock=unexpected)
    monkeypatch.setattr(auth, '_inspect', unexpected)
    assert Authenticator.authenticate(auth, 'Bearer malformed token') is None
    assert auth.authenticate('Bearer opaque\r\nvalue') is None
    assert auth.authenticate('Bearer ' + 'x' * 4097) is None
    assert auth.authenticate('Bearer one.two.three') is None
    assert auth.authenticate('Basic local') is None
    assert auth.authenticate(None) is None
    assert calls == []


def test_preflight_requires_live_oauth_secret_and_current_enrollment(monkeypatch):
    """Local startup checks must reject expiry and revocation without introspection."""
    now = [10]
    enrollment = [_ENROLLMENT]
    credentials = {Purpose.OAUTH_INTROSPECTION: Secret(_SECRET, 11),
                   Purpose.PROVIDER_API: Secret("provider-fixture", 100)}
    store = InjectedSecrets(credentials.get)
    auth = Authenticator(_config(), store, lambda: enrollment[0], clock=lambda: now[0])
    monkeypatch.setattr(auth, "_inspect", lambda *args: pytest.fail("unexpected introspection"))
    assert auth.preflight() is True
    now[0] = 11
    assert auth.preflight() is False
    credentials[Purpose.OAUTH_INTROSPECTION] = Secret(_SECRET, 12)
    enrollment[0] = None
    assert auth.preflight() is False


def test_tunnel_proof_is_listener_bound_and_cannot_disclose_foreign_objects():
    """Enforce transport identity, object ownership and exclusive expiry offline."""
    now = [10]
    principal = Principal("tenant-a", "owner", "private", "listener",
                          frozenset({"engagement:read"}), frozenset({"jai_get_status"}))
    tunnel = TunnelAuthenticator(principal, deadline=11, clock=lambda: now[0])
    other = TunnelAuthenticator(principal, deadline=11, clock=lambda: now[0])
    proof = tunnel.transport_proof()
    assert tunnel.authenticate(proof) is principal
    assert other.authenticate(proof) is None
    request, context = _scenario("B-read", "jai_get_status")
    foreign = ObjectPolicy("tenant-a", "other", request["engagement"], request["object"],
                           request["revision"], context)
    boundary = Authorization(tunnel, lambda *args: foreign)
    args = {"operation": "jai_get_status", "profile": "B-read", "engagement": request["engagement"],
            "object_id": request["object"], "revision": request["revision"], "payload_sha256": request["payload_sha256"]}
    denied = boundary.authorize(proof, **args)
    assert denied.code == "NOT_FOUND" and denied.principal is None
    now[0] = 11
    assert tunnel.authenticate(proof) is None
    expired = boundary.authorize(proof, **args)
    assert expired.code == "UNAUTHENTICATED" and expired.principal is None


def test_forwarded_metadata_cannot_replace_the_ingress_credential():
    """Discard well-formed forwarding metadata and retain ambiguity for rejection."""
    headers = [(b"Host", b"localhost:18791"), (b"Authorization", _HEADER.encode("ascii"))]
    forwarded = headers + [(b"X-Forwarded-Host", b"untrusted.invalid")]
    filtered = discard_x_forwarded_metadata(forwarded)
    assert filtered == headers
    duplicate = forwarded + [(b"x-forwarded-host", b"localhost:18791")]
    assert discard_x_forwarded_metadata(duplicate) == duplicate
    ingress = Ingress(_config())
    with Ingress.admit(ingress, peer="127.0.0.1", method="POST", target="/mcp", body_bytes=128,
                       headers=[(name.decode(), value.decode()) for name, value in filtered]) as credential:
        assert credential == _HEADER
    with pytest.raises(Rejected, match="FORBIDDEN|INVALID_INPUT"):
        with ingress.admit(peer="127.0.0.1", method="POST", target="/mcp", body_bytes=128,
                           headers=[(name.decode(), value.decode()) for name, value in duplicate]):
            pytest.fail("ambiguous forwarding metadata admitted")
