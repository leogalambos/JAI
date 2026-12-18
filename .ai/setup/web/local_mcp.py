# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Start an independently admitted local MCP process over standard input/output."""

import argparse
from contextlib import contextmanager, redirect_stdout
from hashlib import sha256
import json
import logging
import os
from pathlib import Path
import sqlite3
import sys
import time

_WEB = Path(__file__).resolve().parent
_ROOT = _WEB.parents[2]
_SCHEMA = "jai-web-mcp-local/1"
_AUTH_MODE = "local-stdio"
_FIELDS = {"schema_version", "profile", "enrollment", "scope", "connection", "listener_until", "native",
           "product_receipt", "ir_directory", "catalogue_directory", "state_directory"}
_MAX_MESSAGE_BYTES = 400_000


def _source_imports():
    # Isolated Python deliberately ignores PYTHONPATH. Resolve only maintained source modules.
    sys.path[:0] = [str(_WEB), str(_ROOT / ".ai/runtime/tools")]


def _read_configuration(path, files):
    import ir
    from workflow_listener import _pinned_bytes, _remote_operations

    raw = _pinned_bytes(path, 262_144, files)
    config = ir._decode(raw)
    if (type(config) is not dict or set(config) != _FIELDS or config["schema_version"] != _SCHEMA
            or type(config["scope"]) is not dict or tuple(config["scope"].get(name) for name in
            ("host", "surface", "plan")) != ("local-mcp", "stdio", "local")
            or config["scope"].get("carrier") is not None):
        raise ValueError("invalid local MCP configuration")
    return raw, config, _remote_operations(config)


def _product_scope(document, runtime_sha256, operations):
    from workflow_listener import _remote_product_scope

    return _remote_product_scope(document, runtime_sha256, operations) | {"auth_mode": _AUTH_MODE}


def _build(config_raw, document, operations, runtime, files, *, clock, admission_scope):
    import ir
    from assurance.contracts import _PLAN_UNKNOWN
    from assurance.profiles import OPERATIONS
    from authentication.oauth import Principal, _identifier
    from authentication.tunnel import TunnelAuthenticator
    from authentication.workflow_admission import admit, deployment_digest
    from scoped_qualification import validate_local_product
    from workflow_listener import (_AdmittedTransport, _DIGEST, _path, _pinned_bytes, _scoped_context,
                                   _scoped_inputs, _scoped_service)

    profile, connection, enrollment = document["profile"], document["connection"], document["enrollment"]
    uid = os.geteuid()
    now, until = clock(), document["listener_until"]
    scope = document["scope"]
    if (uid == 0 or os.getuid() != uid or type(connection) is not dict
            or set(connection) != {"id", "access_boundary_sha256"} or not _identifier(connection["id"])
            or type(connection["access_boundary_sha256"]) is not str
            or not _DIGEST.fullmatch(connection["access_boundary_sha256"])
            or type(enrollment) is not dict or set(enrollment) != {"tenant", "subject", "client_id"}
            or any(not _identifier(value) for value in enrollment.values())
            or scope.get("workspace") in _PLAN_UNKNOWN or not _identifier(scope.get("workspace"))
            or type(now) is not int or type(until) is not int or not now < until <= now + 86_400):
        raise ValueError("invalid local MCP connection identity or window")

    # The administrator grants a specific Unix account's local process boundary, not a clientInfo string.
    binding = {"schema_version": "jai-web-local-mcp-binding/1", "service_uid": uid,
               "connection": connection, "enrollment": enrollment, "profile": profile,
               "operations": sorted(operations), "authentication": _AUTH_MODE}
    binding_sha = sha256(ir.encode(binding)).hexdigest()
    boundary = {"schema_version": "jai-web-deployment-authentication/1", "mode": _AUTH_MODE,
                "boundary_sha256": binding_sha}
    runtime_sha = sha256(ir.encode(runtime)).hexdigest()
    scope, assurance, allowed = _scoped_context(document, boundary, runtime_sha, operations)
    product_record = ir._decode(_pinned_bytes(_path(document, "product_receipt"), 16_384, files))
    product = validate_local_product(product_record, _product_scope(document, runtime_sha, operations))
    if scope["fixture"] != product_record["witnesses"]["local_delta"]:
        raise ValueError("deployment does not identify accepted local product evidence")
    inputs = _scoped_inputs(document, scope, files, runtime)
    access = connection["access_boundary_sha256"]
    target = deployment_digest(scope, config_sha256=sha256(config_raw).hexdigest(),
                               product_sha256=product, binding_sha256=binding_sha)
    if admission_scope:
        return None, None, {"profile": profile, "deployment_sha256": target, "product_sha256": product,
                           "access_boundary_sha256": access, "service_uid": uid,
                           "deployment_authentication": boundary, "runtime_sha256": runtime_sha}
    admission = admit(scope, target, product, access, files=tuple(files), now=now,
                      listener_until=until, profile=profile, local=True)
    principal = Principal(enrollment["tenant"], enrollment["subject"], "jai-local-stdio", enrollment["client_id"],
                          frozenset(OPERATIONS[name].scope for name in operations), operations)
    # The existing proof resolver has no network dependency and only admits its own opaque marker.
    auth = _AdmittedTransport(TunnelAuthenticator(principal, deadline=until, clock=clock), admission, clock)
    service = _scoped_service(inputs, scope, assurance, allowed, profile, auth, admission, clock, until)
    return service, auth, scope


class _BoundedInput:
    def __init__(self, stream):
        self._stream = stream

    async def __aiter__(self):
        from anyio import to_thread
        from authentication.config import _invalid_constant, _pairs

        while True:
            line = await to_thread.run_sync(self._stream.readline, _MAX_MESSAGE_BYTES + 1)
            if not line:
                return
            if len(line) > _MAX_MESSAGE_BYTES or not line.endswith(b"\n"):
                raise ValueError("invalid stdio frame")
            decoded = line.decode("utf-8")
            # Reject the same ambiguous JSON accepted by neither JAI transport.
            if not isinstance(json.loads(decoded, object_pairs_hook=_pairs, parse_constant=_invalid_constant), dict):
                raise ValueError("invalid stdio frame")
            yield decoded


async def _serve(service, auth, stdin, stdout):
    from anyio import CapacityLimiter, wrap_file
    from mcp.server.stdio import stdio_server
    from mcp_b0.sdk import create_server

    server = create_server(service, auth.transport_proof, limiter=CapacityLimiter(4))
    async with stdio_server(stdin=_BoundedInput(stdin), stdout=wrap_file(stdout)) as (read, write):
        await server.run(read, write, server.create_initialization_options())


@contextmanager
def _protocol_stdio(*, restore):
    """Keep the original protocol descriptors separate from all incidental process I/O."""
    sys.stdout.flush()
    with os.fdopen(os.dup(0), "rb") as stdin, os.fdopen(os.dup(1), "w", encoding="utf-8") as stdout:
        with open(os.devnull, "rb") as empty:
            os.dup2(empty.fileno(), 0)
        os.dup2(2, 1)
        with redirect_stdout(sys.stderr):
            try:
                yield stdin, stdout
            finally:
                sys.stderr.flush()
                # The actual subprocess keeps diagnostics off the wire even during atexit.
                if restore:
                    os.dup2(stdin.fileno(), 0)
                    os.dup2(stdout.fileno(), 1)


def _execute(args, clock, streams=None):
    import ir
    from workflow_listener import product_runtime_manifest

    files = []
    raw, document, operations = _read_configuration(args.config.absolute(), files)
    runtime = product_runtime_manifest(profile=document["profile"], local_stdio=True)
    if args.command in ("runtime-manifest", "product-scope"):
        result = runtime if args.command == "runtime-manifest" else _product_scope(
            document, sha256(ir.encode(runtime)).hexdigest(), operations)
        print(ir.encode(result).decode().rstrip(), flush=True)
        return
    service, auth, scope = _build(raw, document, operations, runtime, files, clock=clock,
                                  admission_scope=args.command == "admission-scope")
    if args.command == "admission-scope":
        print(ir.encode(scope).decode().rstrip(), flush=True)
    elif args.command == "doctor":
        print("LOCAL_MCP_DOCTOR_OK (local startup checks)", flush=True)
        print("Runtime SHA-256 " + scope["runtime"], flush=True)
    else:
        import anyio

        anyio.run(_serve, service, auth, *streams)


def main(argv=None, *, clock=lambda: int(time.time())):
    """Run offline local MCP checks or the approved process's stdio server.

    Args:
        argv: Optional arguments to parse instead of process arguments.
        clock: Trusted integral UTC clock used for admission and current policy.
    Returns:
        Zero after success or orderly disconnect, two for a refused startup or transport failure.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("serve", "doctor", "admission-scope", "runtime-manifest", "product-scope"),
                        nargs="?", default="serve")
    parser.add_argument("--config", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        if argv is None and not sys.flags.isolated:
            raise ValueError("local MCP command requires isolated Python")
        if args.command == "serve":
            with _protocol_stdio(restore=argv is not None) as streams:
                _source_imports()
                logging.disable(logging.CRITICAL)
                _execute(args, clock, streams)
        else:
            _source_imports()
            _execute(args, clock)
    except (ImportError, OSError, ValueError, TypeError, KeyError, RecursionError, sqlite3.Error, ExceptionGroup):
        print("LOCAL_MCP_STARTUP_OR_TRANSPORT_REFUSED", file=sys.stderr, flush=True)
        return 2
    except KeyboardInterrupt:
        return 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
