# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Start the existing single-user daemon for a pinned, time-bounded B-read fixture."""

import argparse
from datetime import datetime, timezone
from hashlib import sha256
from importlib.metadata import version
import ipaddress
import json
import logging
import os
from pathlib import Path
import re
import sqlite3
import ssl
import stat
from tempfile import TemporaryFile
import time
from urllib.parse import urlsplit

from assurance.profiles import CEILINGS, OPERATIONS, PROFILE_REQUIREMENTS
from authentication.config import Deployment, PRIVATE_TUNNEL, _invalid_constant, _pairs
from authentication.ingress import discard_x_forwarded_metadata
from authentication.oauth import Authenticator, Enrollment, Principal, _identifier
from authentication.secrets import InjectedSecrets, Purpose, Secret
from authentication.tunnel import TunnelAuthenticator
from daemon.store import LocalState
import ir
from routing.route import Catalogue, _read

from .http import create_app
from .registry import tool_matrix
from .service import ToolService

_PROFILE = "B-read"
_READS = frozenset(name for name, row in tool_matrix()["operations"].items()
                   if "tool" in row and name in CEILINGS[_PROFILE] and OPERATIONS[name].effect == "read")
_SCOPES = frozenset(OPERATIONS[name].scope for name in _READS)
_AVAILABLE = {"support": "supported", "configuration": "configured", "availability": "available"}
_CAPABILITIES = PROFILE_REQUIREMENTS[_PROFILE].union(*(OPERATIONS[name].capabilities for name in _READS))
_PINS = {"source", "policy", "catalogue", "state", "runtime"}
_FIELDS = {"schema_version", "profile", "deployment", "enrollment", "pins", "probe_until",
           "ir_directory", "catalogue_directory", "state_directory", "tls_certificate", "tls_key"}
_OAUTH_FIELDS = {"secret_until", "idp_ca"}
_TUNNEL_FIELDS = {"connection_id", "access_boundary_sha256", "client_certificate", "client_certificate_sha256"}
_DIGEST = re.compile(r"[0-9a-f]{64}")
_MAX_IR_BYTES = 32 * 1024 * 1024
_MAX_IR_MANIFEST_BYTES = 1024 * 1024


def _path(config, field):
    value = Path(config[field])
    if not value.is_absolute():
        raise ValueError("absolute paths required")
    return value


def _private_bytes(path, limit):
    descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(descriptor, "rb") as stream:
        info = os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                or info.st_mode & 0o077 or info.st_nlink != 1):
            raise ValueError("private operator file required")
        raw = stream.read(limit + 1)
        if len(raw) > limit:
            raise ValueError("file too large")
        return raw


def _oauth(document, deployment, secret_path, approved_edge, clock, *, operations=_READS):
    identity, until, secret_until = document["enrollment"], document["probe_until"], document["secret_until"]
    if (secret_path is None or type(secret_until) is not int or secret_until < until
            or type(identity) is not dict or set(identity) != {"subject", "client_id", "tenant"}):
        raise ValueError("invalid OAuth enrollment or window")
    resource = urlsplit(deployment.resource)
    if deployment.browser_handoff is not None:
        raise ValueError("browser handoff unavailable")
    if deployment.exposure == "loopback":
        if resource.hostname not in {"localhost", deployment.bind} or resource.port != deployment.port:
            raise ValueError("resource differs from loopback listener")
    else:
        if not approved_edge:
            raise ValueError("approved edge required")
        try:
            address = ipaddress.ip_address(resource.hostname)
        except ValueError:
            pass
        else:
            if not address.is_global:
                raise ValueError("nonpublic resource address")

    enrollment = Enrollment(**identity, operations=operations)
    secret = Secret(_private_bytes(secret_path, 513).decode("ascii").removesuffix("\n"), secret_until)
    auth = Authenticator(
        deployment, InjectedSecrets(lambda purpose: secret if purpose is Purpose.OAUTH_INTROSPECTION else None),
        lambda: enrollment if clock() < until else None, clock=clock,
        cafile=str(_path(document, "idp_ca")) if document["idp_ca"] is not None else None,
    )
    if not auth.preflight():
        raise ValueError("authentication preflight refused")
    return auth


def _private_transport(document, deployment, tls, certificate, clock, *, profile=_PROFILE, operations=_READS):
    from cryptography import x509
    from cryptography.x509.oid import ExtendedKeyUsageOID
    from uvicorn.protocols.http.h11_impl import H11Protocol

    identity, tunnel = document["enrollment"], document["tunnel"]
    if (version("uvicorn") != "0.57.0"
            or type(identity) is not dict or set(identity) != {"subject", "tenant"}
            or not all(_identifier(value) for value in identity.values())
            or type(tunnel) is not dict or set(tunnel) - {"discard_x_forwarded"} != _TUNNEL_FIELDS
            or type(tunnel.get("discard_x_forwarded", False)) is not bool
            or not _identifier(tunnel["connection_id"])
            or not all(type(tunnel[key]) is str and _DIGEST.fullmatch(tunnel[key])
                       for key in ("access_boundary_sha256", "client_certificate_sha256"))):
        raise ValueError("invalid private tunnel enrollment")
    pem = _private_bytes(_path(tunnel, "client_certificate"), 16_384)
    if pem.count(b"-----BEGIN CERTIFICATE-----") != 1:
        raise ValueError("one dedicated adapter certificate required")
    der = ssl.PEM_cert_to_DER_cert(pem.decode("ascii"))
    fingerprint = sha256(der).hexdigest()
    leaf = x509.load_der_x509_certificate(der)
    try:
        usage = leaf.extensions.get_extension_for_class(x509.ExtendedKeyUsage).value
        is_ca = leaf.extensions.get_extension_for_class(x509.BasicConstraints).value.ca
    except x509.ExtensionNotFound:
        raise ValueError("adapter certificate constraints required") from None
    if (fingerprint != tunnel["client_certificate_sha256"] or is_ca
            or list(usage) != [ExtendedKeyUsageOID.CLIENT_AUTH]
            or not leaf.not_valid_before_utc <= datetime.fromtimestamp(clock(), timezone.utc)
            or leaf.not_valid_after_utc <= datetime.fromtimestamp(document["probe_until"], timezone.utc)):
        raise ValueError("invalid or mismatched adapter certificate")
    tls.load_verify_locations(cadata=pem.decode("ascii"))
    tls.verify_flags |= ssl.VERIFY_X509_PARTIAL_CHAIN
    tls.verify_mode = ssl.CERT_REQUIRED
    tls.options |= ssl.OP_NO_TICKET
    tls.num_tickets = 0

    scopes = frozenset(OPERATIONS[name].scope for name in operations)
    principal = Principal(**identity, issuer=PRIVATE_TUNNEL, client_id=tunnel["connection_id"],
                          scopes=scopes, operations=operations)
    auth = TunnelAuthenticator(principal, deadline=document["probe_until"], clock=clock)

    class _PinnedTunnelProtocol(H11Protocol):
        def connection_made(self, transport):
            super().connection_made(transport)
            session = transport.get_extra_info("ssl_object")
            peer = session.getpeercert(binary_form=True) if session is not None else None
            if peer is None or sha256(peer).hexdigest() != fingerprint:
                transport.abort()
                return
            # Uvicorn copies connection state into each request. The proof never enters shared lifespan state.
            self.app_state = self.app_state | {"jai_mcp_transport_proof": auth.transport_proof()}

    boundary = {
        "auth_mode": PRIVATE_TUNNEL, "profile": profile, "deployment": vars(deployment),
        "local_ingress": "loopback-pinned-mutual-tls", "principal": identity, "scopes": sorted(scopes),
        "operations": sorted(operations), "connection_id": tunnel["connection_id"],
        "access_boundary_sha256": tunnel["access_boundary_sha256"], "client_certificate_sha256": fingerprint,
        "server_chain_sha256": sha256(certificate).hexdigest(),
    }
    if tunnel.get("discard_x_forwarded"):
        boundary["discard_x_forwarded"] = True
    return auth, _PinnedTunnelProtocol, {
        "schema_version": "jai-web-deployment-authentication/1",
        "mode": PRIVATE_TUNNEL, "boundary_sha256": sha256(ir.encode(boundary)).hexdigest(),
    }


def _discard_forwarding_on_verified_hop(app, transport_proof):
    async def route(scope, receive, send):
        if (scope["type"] == "http"
                and scope.get("state", {}).get("jai_mcp_transport_proof") is transport_proof):
            headers = discard_x_forwarded_metadata(scope["headers"])
            if headers is not scope["headers"]:
                scope = {**scope, "headers": headers}
        await app(scope, receive, send)

    return route


def _transport(document, deployment, secret_path, *, clock, approved_edge, profile, operations, bound_oauth=False):
    if os.getuid() == 0 or os.geteuid() == 0:
        raise ValueError("unprivileged MCP service account required")
    private = deployment.auth_mode == PRIVATE_TUNNEL
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.minimum_version = ssl.TLSVersion.TLSv1_2
    certificate, key = _path(document, "tls_certificate"), _path(document, "tls_key")
    key_info = key.lstat()
    if (not stat.S_ISREG(key_info.st_mode) or key_info.st_uid != os.getuid()
            or key_info.st_mode & 0o077 or key_info.st_nlink != 1):
        raise ValueError("private operator TLS key required")
    if private or profile != _PROFILE or bound_oauth:
        with certificate.open("rb") as chain:
            chain_bytes = chain.read(65_537)
        if len(chain_bytes) > 65_536:
            raise ValueError("server certificate chain too large")
        # OpenSSL requires a file path. Load the same bytes whose digest identifies the serving listener.
        with TemporaryFile() as chain:
            chain.write(chain_bytes)
            chain.flush()
            tls.load_cert_chain(f"/proc/self/fd/{chain.fileno()}", key, password=lambda: "")
    else:
        tls.load_cert_chain(certificate, key, password=lambda: "")
    if private:
        auth, protocol, authentication_scope = _private_transport(
            document, deployment, tls, chain_bytes, clock, profile=profile, operations=operations)
    else:
        auth = _oauth(document, deployment, secret_path, approved_edge, clock, operations=operations)
        protocol, authentication_scope = "h11", None
        if profile != _PROFILE or bound_oauth:
            boundary = {"auth_mode": deployment.auth_mode, "profile": profile, "deployment": vars(deployment),
                        "enrollment": document["enrollment"], "operations": sorted(operations),
                        "idp_ca_sha256": sorted(sha256(item).hexdigest()
                                               for item in auth._tls.get_ca_certs(binary_form=True)),
                        "server_chain_sha256": sha256(chain_bytes).hexdigest()}
            authentication_scope = {"schema_version": "jai-web-deployment-authentication/1",
                                    "mode": deployment.auth_mode,
                                    "boundary_sha256": sha256(ir.encode(boundary)).hexdigest()}

    return auth, protocol, authentication_scope, tls, certificate


def _server(app, deployment, protocol, tls, certificate):
    import uvicorn

    config = uvicorn.Config(
        app, host=deployment.bind, port=deployment.port, interface="asgi3", http=protocol, ws="none",
        lifespan="on", access_log=False, log_config=None, proxy_headers=False, server_header=False,
        limit_concurrency=deployment.max_inflight + 1, h11_max_incomplete_event_size=16_384,
        timeout_keep_alive=2, timeout_graceful_shutdown=deployment.request_timeout_seconds,
        ssl_certfile=str(certificate), ssl_context_factory=lambda _config, _default_factory: tls,
    )
    config.load()
    return uvicorn.Server(config)



def _listener(config_path, secret_path, *, clock, approved_edge):
    document = json.loads(_private_bytes(config_path, 16_384), object_pairs_hook=_pairs,
                          parse_constant=_invalid_constant)
    if type(document) is not dict or not _FIELDS <= document.keys():
        raise ValueError("invalid probe configuration")
    deployment = Deployment.from_json(ir.encode(document["deployment"]))
    private = deployment.auth_mode == PRIVATE_TUNNEL
    fields = _FIELDS | ({"tunnel"} if private else _OAUTH_FIELDS)
    if (document.keys() != fields or document["schema_version"] != "jai-web-read-probe/1"
            or document["profile"] != _PROFILE or (private and (secret_path is not None or approved_edge))):
        raise ValueError("invalid probe configuration")
    now, until = clock(), document["probe_until"]
    if type(until) is not int or not now < until <= now + 86_400:
        raise ValueError("invalid probe window")
    pins = document["pins"]
    if (type(pins) is not dict or set(pins) != _PINS
            or any(type(value) is not str or not _DIGEST.fullmatch(value) for value in pins.values())):
        raise ValueError("invalid pins")

    auth, protocol, authentication_scope, tls, certificate = _transport(
        document, deployment, secret_path, clock=clock, approved_edge=approved_edge,
        profile=_PROFILE, operations=_READS)

    directory = _path(document, "ir_directory")
    raw = _read(directory, "canonical-ir.json", _MAX_IR_BYTES)
    manifest = _read(directory, "ir-manifest.json", _MAX_IR_MANIFEST_BYTES)
    catalogue = Catalogue(_path(document, "catalogue_directory"), pins["catalogue"])
    if catalogue.manifest["policy_sha256"] != pins["policy"]:
        raise ValueError("policy pin mismatch")
    state_directory = _path(document, "state_directory")
    if not (state_directory / "daemon.sqlite3").is_file():
        raise ValueError("prepare a synthetic fixture database first")
    state = LocalState(state_directory)
    if sha256(state.snapshot()).hexdigest() != pins["state"]:
        raise ValueError("fixture state pin mismatch")

    scope = {
        "host": "chatgpt", "surface": "work", "plan": "unknown", "workspace": "unknown", "host_version": "unknown",
        "source": pins["source"], "policy": pins["policy"], "artifact": pins["catalogue"],
        "fixture": pins["state"], "runtime": pins["runtime"], "carrier": None,
    }
    if authentication_scope is not None:
        scope["deployment_authentication"] = authentication_scope

    def context(_principal, target):
        return {
            "schema_version": "jai-web-context/1", "scope": scope, "disposition": "active",
            "design_profiles": [_PROFILE], "configured_profiles": [_PROFILE], "actor": None,
            "policy": {"allowed": target.operation in _READS, "guard": "not-required", "digest": pins["policy"]},
            "carrier": {"kind": "none", "configuration": "not-configured", "assignment": None},
            "capability_state": dict.fromkeys(_CAPABILITIES, _AVAILABLE), "evidence": [],
            "native_request_sha256": None, "authority": None, "endorsements": [], "budget": None,
            "draft_enabled": False, "api_enabled": False,
        }

    service = ToolService(state, raw, manifest, catalogue=catalogue, source_sha256=pins["source"],
                          authenticator=auth, profile_for=lambda _principal: _PROFILE,
                          assurance_context=context, clock=clock, read_probe_until=until)
    app = create_app(deployment, auth, service, resource_scopes=None if private else _SCOPES)
    if private and document["tunnel"].get("discard_x_forwarded"):
        app = _discard_forwarding_on_verified_hop(app, auth.transport_proof())
    return _server(app, deployment, protocol, tls, certificate), authentication_scope


def main(argv: list[str] | None = None, *, clock=lambda: int(time.time())) -> int:
    """Check or run the foreground loopback TLS listener using explicit operator files.

    Doctor runs local startup checks without binding a socket or calling the IdP.
    Serve uses the same checks and runs until SIGINT or SIGTERM. Invalid settings
    return 2 with a redacted diagnostic. A private tunnel doctor also prints its
    versioned deployment binding. argv overrides command-line arguments.
    The clock supplies integral UTC seconds.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("doctor", "serve"))
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--introspection-secret-file", type=Path)
    parser.add_argument("--approved-edge", action="store_true")
    args = parser.parse_args(argv)
    try:
        listener, authentication_scope = _listener(args.config, args.introspection_secret_file, clock=clock,
                                                   approved_edge=args.approved_edge)
    except (ImportError, OSError, ValueError, TypeError, RecursionError, sqlite3.Error):
        print("B_READ_STARTUP_REFUSED", flush=True)
        return 2
    if args.command == "doctor":
        print("B_READ_DOCTOR_OK (local startup checks)", flush=True)
        if authentication_scope is not None:
            print(ir.encode(authentication_scope).decode().rstrip(), flush=True)
        return 0
    if authentication_scope is not None:
        print(ir.encode(authentication_scope).decode().rstrip(), flush=True)
    logging.disable(logging.CRITICAL)
    try:
        listener.run()
    except (OSError, SystemExit):
        print("B_READ_STARTUP_REFUSED", flush=True)
        return 2
    return 0 if listener.started else 2


if __name__ == "__main__":
    raise SystemExit(main())
