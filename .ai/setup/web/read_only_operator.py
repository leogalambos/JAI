# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Prepare, check and operate the private ChatGPT Work read-only deployment."""

import argparse
from datetime import datetime, timezone
from fcntl import flock, LOCK_EX, LOCK_NB
from importlib.metadata import distributions, version
from io import BytesIO
from pathlib import Path
import os
import platform
import re
import stat
import sqlite3
import subprocess
import sys
import tempfile
import time
from zipfile import ZipFile

from assurance.profiles import command_matrix, profile_matrix
from daemon.store import LocalState
import ir
import mcp_binding
import mcp_package
from adapters.chatgpt import ChatGPTMCPAdapter
from mcp_b0.read_probe import _listener, _private_bytes
from routing import compiler

ROOT = Path(__file__).resolve().parents[3]
SUPERVISOR = Path(__file__).with_name("read-only-supervisor.sh")
CONFIG_FILES = ("daemon.json", "tunnel.json", "runtime-manifest.json")
TOOL_SOURCES = {
    "route.py": ".ai/setup/web/routing/route.py",
    "ir.py": ".ai/setup/web/ir.py",
    "role_context_contract.py": ".ai/runtime/tools/role_context_contract.py",
}


def _utc(value):
    try:
        dt = datetime.fromisoformat(value)
        if dt.utcoffset() != timezone.utc.utcoffset(None):
            raise ValueError
        return int(dt.timestamp())
    except (ValueError, OverflowError) as error:
        raise argparse.ArgumentTypeError("Use a UTC time such as 2026-12-17T17:00:00Z.") from error


def _identifier(value):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}", value):
        raise argparse.ArgumentTypeError("Enter the identifier assigned by OpenAI.")
    return value


def _json_file(path, data):
    with path.open("xb") as stream:
        stream.write(ir.encode(data))


def _digest(path):
    return ir._sha(path.read_bytes())


def _private_directory(path):
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise ValueError("The deployment directory must be owned by this user with mode 0700.")
    return path.resolve()


def _package(directory):
    plan, adapter, options = mcp_package.package_plan(ROOT)
    return mcp_package._verify(directory, plan, adapter, options), options


def _openssl(directory, *arguments):
    result = subprocess.run(
        ("openssl", *arguments), cwd=directory, check=False, capture_output=True, timeout=20,
    )
    if result.returncode:
        raise ValueError(f"OpenSSL {arguments[0]} failed while preparing local certificates.")
    return result.stdout


def _certificates(directory):
    directory.mkdir(mode=0o700)
    common = ("-newkey", "ec", "-pkeyopt", "ec_paramgen_curve:prime256v1", "-noenc")
    _openssl(directory, "req", "-x509", *common, "-days", "2", "-subj", "/CN=JAI Local CA",
             "-addext", "basicConstraints=critical,CA:TRUE", "-addext",
             "keyUsage=critical,keyCertSign,cRLSign", "-keyout", "ca.key", "-out", "ca.pem")
    _openssl(directory, "req", "-new", *common, "-subj", "/CN=JAI Read Only",
             "-keyout", "server.key", "-out", "server.csr")
    (directory / "server.ext").write_text(
        "basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature\n"
        "extendedKeyUsage=serverAuth\nsubjectAltName=IP:127.0.0.1\n", encoding="ascii",
    )
    _openssl(directory, "x509", "-req", "-in", "server.csr", "-CA", "ca.pem", "-CAkey", "ca.key",
             "-CAcreateserial", "-days", "2", "-extfile", "server.ext", "-out", "server.pem")
    _openssl(directory, "req", "-x509", *common, "-days", "2", "-subj", "/CN=JAI Tunnel Adapter",
             "-addext", "basicConstraints=critical,CA:FALSE", "-addext",
             "keyUsage=critical,digitalSignature", "-addext", "extendedKeyUsage=clientAuth",
             "-keyout", "adapter.key", "-out", "adapter.pem")
    _openssl(directory, "verify", "-purpose", "sslserver", "-verify_ip", "127.0.0.1",
             "-CAfile", "ca.pem", "server.pem")
    _openssl(directory, "verify", "-purpose", "sslclient", "-CAfile", "adapter.pem", "adapter.pem")
    # These short-lived certificates are never renewed from this local CA.
    (directory / "ca.key").unlink()
    return ir._sha(_openssl(directory, "x509", "-in", "adapter.pem", "-outform", "DER"))


def _runtime(source_files, wheel_lock):
    names = {re.sub(r"[-_.]+", "-", item.metadata["Name"]).lower() for item in distributions()}
    versions = {name: version(name) for name in sorted(names)}
    sources = {path: _digest(ROOT / path) for path in source_files}
    runtime = {
        "python_version": platform.python_version(),
        "platform": platform.platform(),
        "python_executable_sha256": _digest(Path(sys.executable)),
        "distributions": versions,
        "source_files": sources,
    }
    if wheel_lock:
        runtime["wheel_lock_sha256"] = _digest(wheel_lock)
    return runtime


def _local_data(stage, args, package, options):
    with ZipFile(BytesIO(package.archive)) as archive:
        capability = ir._decode(archive.read(ChatGPTMCPAdapter.capability_path))
    rules = capability["external_runtime"]
    runtime = _runtime(rules["source_files"], args.wheel_lock)
    if runtime["source_files"] != rules["source_files"] or any(
        runtime["distributions"].get(name) != expected
        for name, expected in rules["admitted_direct_versions"].items()
    ):
        raise ValueError("Use the release source and Python dependencies that match the verified ZIP.")
    (raw, manifest) = options["inventory"]
    snapshot = ir.load(raw, manifest)
    source = snapshot["package"]["source_sha256"]
    if source != capability["source_sha256"]:
        raise ValueError("The runtime catalogue must come from the verified release source.")
    ir_dir = stage / "ir"
    ir_dir.mkdir()
    (ir_dir / "canonical-ir.json").write_bytes(raw)
    (ir_dir / "ir-manifest.json").write_bytes(manifest)
    matrices = {
        "schema_version": "jai-web-design-matrices/1", "canonical_source_sha256": source,
        "profiles": profile_matrix(), "commands": {"work": command_matrix(snapshot, {})},
    }
    files = compiler.build_plan(
        snapshot, ir_sha256=ir._sha(raw), matrices=matrices,
        tool_sources={name: (ROOT / path).read_bytes() for name, path in TOOL_SOURCES.items()},
    )
    for name, data in files.items():
        member = stage / "catalogue" / name
        member.parent.mkdir(parents=True, exist_ok=True)
        member.write_bytes(data)
    state_dir = stage / "state"
    state_dir.mkdir()
    if args.fixture_snapshot:
        state = LocalState.restore(state_dir, args.fixture_snapshot.read_bytes(), args.fixture_snapshot_sha256)
    else:
        state = LocalState(state_dir)
    _json_file(stage / "runtime-manifest.json", runtime)
    return {
        "source": source, "policy": capability["policy_sha256"],
        "catalogue": ir._sha(files["manifest.json"]), "state": ir._sha(state.snapshot()),
        "runtime": _digest(stage / "runtime-manifest.json"),
    }


def _configurations(target, args, pins, cert_sha, access_sha, credential):
    tls = target / "tls"
    resource = f"https://127.0.0.1:{args.port}/jai/mcp"
    daemon = {
        "schema_version": "jai-web-read-probe/1", "profile": "B-read",
        "deployment": {
            "schema_version": "jai-web-deployment/1", "auth_mode": "private-tunnel-single-user",
            "exposure": "private-tunnel", "resource": resource, "bind": "127.0.0.1", "port": args.port,
        },
        "enrollment": {"tenant": args.tenant or "fixture", "subject": args.subject or "synthetic-owner"},
        "tunnel": {
            "connection_id": args.tunnel, "access_boundary_sha256": access_sha,
            "client_certificate": str(tls / "adapter.pem"), "client_certificate_sha256": cert_sha,
            "discard_x_forwarded": True,
        },
        "pins": pins, "probe_until": args.until, "ir_directory": str(target / "ir"),
        "catalogue_directory": str(target / "catalogue"), "state_directory": str(target / "state"),
        "tls_certificate": str(tls / "server.pem"), "tls_key": str(tls / "server.key"),
    }
    tunnel = {
        "config_version": 1, "ca_bundle": str(tls / "ca.pem"),
        "control_plane": {
            "base_url": "https://api.openai.com", "organization_id": args.organization,
            "tunnel_id": args.tunnel, "api_key": f"file:{credential}",
            "poll_channels": ["main"], "max_inflight_requests": 1, "poll_timeout": "10s",
        },
        "mcp": {
            "server_urls": [{
                "channel": "main", "url": resource,
                "client_cert": str(tls / "adapter.pem"), "client_key": str(tls / "adapter.key"),
            }],
            "oauth_discovery": "disabled", "startup_wait_timeout": "15s", "max_concurrent_requests": 1,
        },
        "health": {"unix_socket": str(target / "health.sock")}, "admin_ui": {"enabled": False},
        "cloudflared": {"managed": False}, "log": {"format": "struct-text", "level": "warn", "http_raw_unsafe": False},
    }
    return daemon, tunnel


def _prepare(args):
    now = int(time.time())
    if (not now < args.until <= now + 86_400
            or not args.approved_from < args.until <= args.approved_from + 86_400
            or not 1 <= args.port <= 65535):
        raise ValueError("Use an available local port and a UTC end time within the next 24 hours.")
    if bool(args.fixture_snapshot) != bool(args.fixture_snapshot_sha256) or (
        args.fixture_snapshot and not (args.tenant and args.subject)
    ):
        raise ValueError("Restoring a synthetic fixture snapshot requires its approved digest, tenant and subject.")
    target = args.run.absolute()
    parent = target.parent.resolve(strict=True)
    target = parent / target.name
    if os.path.lexists(target) or len(os.fsencode(target / "health.sock")) >= 108:
        raise ValueError("Use a fresh deployment directory with a short path.")
    credential = args.credential_file.absolute()
    if not _private_bytes(credential, 8192).strip():
        raise ValueError("The restricted tunnel credential file is empty.")
    review = _private_bytes(args.access_record.absolute(), 65_536)
    if not review.strip():
        raise ValueError("Provide the completed private access review.")
    package, options = _package(args.distribution)
    with tempfile.TemporaryDirectory(prefix=".jai-read-only-", dir=parent) as temporary:
        stage = Path(temporary) / "deployment"
        stage.mkdir(mode=0o700)
        pins = _local_data(stage, args, package, options)
        cert_sha = _certificates(stage / "tls")
        daemon, tunnel = _configurations(target, args, pins, cert_sha, ir._sha(review), credential)
        _json_file(stage / "daemon.json", daemon)
        _json_file(stage / "tunnel.json", tunnel)
        _json_file(stage / "deployment.json", {
            "distribution": str(args.distribution.resolve()), "artifact_sha256": package.sha256,
            "wheel_lock": str(args.wheel_lock.resolve()) if args.wheel_lock else None,
            "approved_from": args.approved_from,
            "reviewed_inputs": {name: _digest(stage / name) for name in CONFIG_FILES},
        })
        target.mkdir(mode=0o700)
        try:
            stage.rename(target)
        except OSError:
            target.rmdir()
            raise
    print(f"Prepared private deployment in {target}. Run doctor before starting it.")


def _config(run):
    meta = ir._decode(_private_bytes(run / "deployment.json", 16_384))
    for name in CONFIG_FILES:
        if ir._sha(_private_bytes(run / name, 65_536)) != meta["reviewed_inputs"][name]:
            raise ValueError("The prepared inputs have changed. Prepare a new deployment.")
    return meta, ir._decode((run / "daemon.json").read_bytes())


def _doctor(run):
    meta, daemon = _config(run)
    expected_runtime = ir._decode((run / "runtime-manifest.json").read_bytes())
    wheel_lock = Path(meta["wheel_lock"]) if meta["wheel_lock"] else None
    if _runtime(expected_runtime["source_files"], wheel_lock) != expected_runtime:
        raise ValueError("The serving source or Python environment has changed. Prepare a new deployment.")
    _, boundary = _listener(run / "daemon.json", None, clock=lambda: int(time.time()), approved_edge=False)
    return meta, daemon, boundary


def _start(run, args):
    meta, daemon, boundary = _doctor(run)
    if not meta["approved_from"] <= int(time.time()) < daemon["probe_until"]:
        raise ValueError("The reviewed deployment window is closed.")
    if boundary["boundary_sha256"] != args.boundary_sha256:
        raise ValueError("Doctor reports a different boundary from the operator-approved digest.")
    client = args.tunnel_client.resolve(strict=True)
    if _digest(client) != args.client_sha256:
        raise ValueError("The tunnel client differs from the verified binary.")
    credential = ir._decode((run / "tunnel.json").read_bytes())["control_plane"]["api_key"]
    if not _private_bytes(Path(credential.removeprefix("file:")), 8192).strip():
        raise ValueError("The restricted tunnel credential file is empty.")
    env = {key: os.environ[key] for key in ("PATH", "HOME", "LANG", "LC_ALL") if key in os.environ}
    env |= {
        "PYTHONPATH": os.pathsep.join(map(str, (ROOT / ".ai/setup/web", ROOT / ".ai/runtime/tools"))),
        "JAI_BOUNDARY": args.boundary_sha256,
        "JAI_RUN": str(run), "JAI_PYTHON": sys.executable, "JAI_TLS": str(run / "tls"),
        "JAI_CONFIG": str(run / "daemon.json"), "JAI_TUNNEL_CLIENT": str(client),
        "JAI_RESOURCE": daemon["deployment"]["resource"],
    }
    descriptor = os.open(run / "service.lock", os.O_CREAT | os.O_NOFOLLOW | os.O_RDWR, 0o600)
    try:
        try:
            flock(descriptor, LOCK_EX | LOCK_NB)
        except BlockingIOError as error:
            raise ValueError("This deployment already has a running supervisor.") from error
        if os.path.lexists(run / "health.sock"):
            raise ValueError("The health socket path is occupied. Prepare a fresh deployment.")
        os.set_inheritable(descriptor, True)
        os.execvpe("bash", ["bash", str(SUPERVISOR)], env)
    finally:
        os.close(descriptor)


def _records(run, args):
    meta, daemon, boundary = _doctor(run)
    now = int(time.time())
    if not mcp_binding._CONNECTION.fullmatch(args.connection):
        raise ValueError("Use the ChatGPT connection ID returned during registration.")
    if not meta["approved_from"] <= now < daemon["probe_until"]:
        raise ValueError("The registration must fall within the reviewed deployment window.")
    pins = daemon["pins"]
    common = {
        "host": "chatgpt", "surface": "work", "profile": "B-read", "plan": args.plan,
        "workspace_type": args.workspace_type, "host_version": args.host_version,
        "artifact_sha256": meta["artifact_sha256"], "source_sha256": pins["source"],
        "policy_sha256": pins["policy"], "catalogue_sha256": pins["catalogue"],
        "state_sha256": pins["state"], "runtime_sha256": pins["runtime"],
        "workspace_sha256": ir._sha(_private_bytes(args.workspace_record.absolute(), 65_536)),
        "owner_sha256": ir._sha(_private_bytes(args.owner_record.absolute(), 65_536)),
        "access_evidence_sha256": daemon["tunnel"]["access_boundary_sha256"],
        "deployment_authentication": boundary,
    }
    records = {
        "deployment-scope.json": common | {
            "schema_version": "jai-chatgpt-mcp-deployment-scope/1",
            "approved_from": meta["approved_from"], "approved_until": daemon["probe_until"],
        },
        "registration.json": common | {
            "schema_version": "jai-chatgpt-mcp-registration/1", "connection_id": args.connection,
            "acquisition": "chatgpt-registered-mcp-browser-url", "observed_at": now,
            "expires_at": daemon["probe_until"],
        },
    }
    target = run / "records"
    with tempfile.TemporaryDirectory(prefix=".records-", dir=run) as temporary:
        directory = Path(temporary) / "records"
        directory.mkdir(mode=0o700)
        for name, data in records.items():
            _json_file(directory / name, data)
        target.mkdir(mode=0o700)
        try:
            directory.rename(target)
        except OSError:
            target.rmdir()
            raise
    for name in records:
        print(f"{_digest(target / name)}  {target / name}")
    print("Review both records and retain their approved digests before binding.")


def _bind(run, args):
    meta, _ = _config(run)
    package, _ = _package(Path(meta["distribution"]))
    if package.sha256 != meta["artifact_sha256"]:
        raise ValueError("The ZIP differs from the prepared deployment.")
    files = mcp_binding.prepare(
        package, run / "records" / "registration.json", args.registration_sha256,
        deployment_scope=run / "records" / "deployment-scope.json", scope_sha256=args.scope_sha256,
        runtime_manifest=run / "runtime-manifest.json",
    )
    output = run / "private-binding"
    if args.command == "bind":
        mcp_binding.write_private(output, files)
    mcp_binding.verify_private(output, files)
    print(f"Verified private plugin mapping in {output}.")


def main(argv=None):
    """Run explicit local operator commands and return zero on success or two on refusal."""
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("prepare", "doctor", "start", "binding-records", "bind", "verify-binding"):
        commands.add_parser(name).add_argument("--run", required=True, type=Path)
    commands.add_parser("verify-package").add_argument("--distribution", required=True, type=Path)
    prepare = commands.choices["prepare"]
    for field in ("distribution", "credential-file", "access-record"):
        prepare.add_argument(f"--{field}", required=True, type=Path)
    for field in ("organization", "tunnel"):
        prepare.add_argument(f"--{field}", required=True, type=_identifier)
    prepare.add_argument("--from", dest="approved_from", required=True, type=_utc)
    prepare.add_argument("--until", required=True, type=_utc)
    prepare.add_argument("--port", default=18791, type=int)
    prepare.add_argument("--fixture-snapshot", type=Path)
    prepare.add_argument("--fixture-snapshot-sha256")
    prepare.add_argument("--tenant")
    prepare.add_argument("--subject")
    prepare.add_argument("--wheel-lock", type=Path)
    start = commands.choices["start"]
    start.add_argument("--tunnel-client", required=True, type=Path)
    start.add_argument("--client-sha256", required=True)
    start.add_argument("--boundary-sha256", required=True)
    records = commands.choices["binding-records"]
    records.add_argument("--connection", required=True, type=_identifier)
    records.add_argument("--workspace-record", required=True, type=Path)
    records.add_argument("--owner-record", required=True, type=Path)
    for field in ("plan", "workspace-type", "host-version"):
        records.add_argument(f"--{field}")
    for name in ("bind", "verify-binding"):
        commands.choices[name].add_argument("--registration-sha256", required=True)
        commands.choices[name].add_argument("--scope-sha256", required=True)
    args = parser.parse_args(argv)
    previous_umask = os.umask(0o077)
    try:
        if not sys.platform.startswith("linux") or os.getuid() == 0:
            raise ValueError("Run as a non-root operator on Linux.")
        if args.command == "verify-package":
            package, _ = _package(args.distribution)
            print(f"Verified read-only ZIP and sidecars: {package.sha256}")
            return 0
        if args.command == "prepare":
            _prepare(args)
            return 0
        run = _private_directory(args.run)
        if args.command == "doctor":
            _, _, boundary = _doctor(run)
            print(ir.encode(boundary).decode(), end="")
        elif args.command == "start":
            _start(run, args)
        elif args.command == "binding-records":
            _records(run, args)
        else:
            _bind(run, args)
        return 0
    except (KeyError, OSError, RuntimeError, ValueError, sqlite3.Error, subprocess.SubprocessError) as error:
        print(f"Read-only deployment refused: {error}", file=sys.stderr)
        return 2
    finally:
        os.umask(previous_umask)


if __name__ == "__main__":
    raise SystemExit(main())
