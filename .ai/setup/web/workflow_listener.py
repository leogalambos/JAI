# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Serve persistent draft workflows using an explicit protected operator configuration."""

import argparse
from hashlib import file_digest, sha256
from importlib.metadata import distribution
from importlib.util import find_spec
import json
import logging
import os
from pathlib import Path
import platform
import re
import sqlite3
import stat
import sys
import time
from urllib.parse import urlsplit

from assurance.contracts import _PLAN_UNKNOWN, validate
from assurance.profiles import OPERATIONS, PROFILE_REQUIREMENTS
from authentication.config import Deployment, PRIVATE_TUNNEL, _invalid_constant, _pairs
from authentication.oauth import _identifier
from authentication.tunnel import TunnelAuthenticator
from authentication.workflow_admission import admit, deployment_digest, file_stamp, verify_product
from authority.relay import ReceiptGrant, ReceiptRelay
from daemon.native import NativeBinding, NativeBridge
from daemon.store import LocalState
import ir
from mcp_binding import _CONNECTION, read_workflow_binding
from mcp_package import _RUNTIME_DEPENDENCIES, _WORKFLOW_RUNTIME_INPUTS
from read_only_operator import ROOT, _runtime
from routing.route import Catalogue

from mcp_b0.http import create_app
from mcp_b0.read_probe import _discard_forwarding_on_verified_hop, _path, _private_bytes, _server, _transport
from mcp_b0.registry import tool_matrix
from mcp_b0.service import ToolService

_PROFILE = "B0"
_PURPOSE = "delivery-change"
_OPERATIONS = frozenset({
    "jai_capabilities", "jai_route", "jai_get_contract", "jai_list_workflows", "jai_get_status", "jai_verify",
    "jai_create_engagement", "jai_get_draft", "jai_submit_result", "jai_resume",
})
_EFFECT = frozenset({"jai_submit_receipt", "apply_authority"})
_FIELDS = {"schema_version", "deployment", "enrollment", "evidence", "scope", "listener_until", "native",
           "fixture_manifest", "ir_directory", "catalogue_directory", "state_directory", "tls_certificate", "tls_key"}
_DIGEST = re.compile(r"[0-9a-f]{64}")
_AVAILABLE = {"support": "supported", "configuration": "configured", "availability": "available"}
_FIXTURE_MARKER = ".workflow-qualification"
_WORKFLOW_RESOURCE_PATH = "/jai/workflows/mcp"
# Required Linux dependency closure of the admitted SDK, validation, and build tools.
_PRODUCT_DISTRIBUTIONS = (
    "annotated-types", "anyio", "attrs", "cffi", "click", "cryptography", "h11", "httpcore2", "httpx2", "idna",
    "jsonschema", "jsonschema-specifications", "markdown", "mcp", "mcp-types", "opentelemetry-api", "pycparser",
    "pydantic", "pydantic-core", "pyjwt", "python-multipart", "pyyaml", "referencing", "rpds-py", "sse-starlette",
    "starlette", "truststore", "typing-extensions", "typing-inspection", "uvicorn",
)


def _runtime_digest(enrollment):
    web = ROOT / ".ai/setup/web"
    sources = [web / name for name in ("workflow_listener.py", "ir.py", "ir.schema.json",
                                       "requirements-read-only.txt")]
    for package in ("assurance", "authentication", "authority", "daemon", "mcp_b0", "routing"):
        sources.extend(path for path in (web / package).iterdir() if path.suffix in {".py", ".json"})
    if enrollment is not None:
        sources.extend((ROOT / ".ai/runtime/tools").glob("*.py"))
        sources.extend((ROOT / ".ai/runtime/protocol/governed-delivery/v1").rglob("*.json"))
    runtime = _pinned_runtime(sorted(path.relative_to(ROOT).as_posix() for path in sources))
    if enrollment is not None:
        from operator_actions import openssl_executable

        runtime["native_verifier_sha256"] = _sha_file(Path(openssl_executable()))
        runtime["lifecycle_enrollment"] = {"root": enrollment["root"], "purpose": _PURPOSE,
                                           "bindings": sorted(enrollment["bindings"], key=lambda row: row["engagement"])}
    return sha256(ir.encode(runtime)).hexdigest()


def _pinned_runtime(paths):
    runtime = _runtime(paths, None)
    if any(runtime["distributions"].get(name) != expected for name, expected in _RUNTIME_DEPENDENCIES.items()):
        raise ValueError("the available MCP dependencies differ from the admitted versions")
    runtime["dependency_files"] = {}
    for name in sorted(_RUNTIME_DEPENDENCIES):
        spec = find_spec(name.replace("-", "_"))
        if spec is None or spec.origin is None:
            raise ValueError("the installed MCP dependency location is unavailable")
        directory = Path(spec.origin).parent
        runtime["dependency_files"][name] = {
            entry.relative_to(directory).as_posix(): _sha_file(entry)
            for entry in directory.rglob("*") if entry.suffix in {".py", ".so", ".pyd"}
        }
    return runtime



def _distribution_files(name, item):
    suffixes = {".py", ".so", ".json", ".pem", ".crt"}
    files = {entry.as_posix(): _sha_file(item.locate_file(entry)) for entry in item.files or ()
             if entry.suffix in suffixes and ".." not in entry.parts}
    # Linux system packages may provide distribution metadata without a wheel RECORD.
    fallback = {"pyyaml": ["yaml"], "attrs": ["attrs", "attr"]}
    modules = [] if files else fallback.get(name, [name.replace("-", "_")])
    if name == "cffi":
        modules.append("_cffi_backend")
    for module in modules:
        spec = find_spec(module)
        if spec is None or spec.origin is None:
            raise ValueError("the installed runtime dependency location is unavailable")
        origin = Path(spec.origin)
        if spec.submodule_search_locations is not None:
            files.update({f"{module}/{entry.relative_to(origin.parent).as_posix()}": _sha_file(entry)
                          for entry in origin.parent.rglob("*") if entry.suffix in suffixes})
        else:
            files[origin.name] = _sha_file(origin)
    return files


def product_runtime_manifest():
    """Return exact serving-code, dependency and native verifier pins for the unbound product."""
    from operator_actions import openssl_executable

    web = ROOT / ".ai/setup/web"
    files = set(_WORKFLOW_RUNTIME_INPUTS)
    files.update((web / name).relative_to(ROOT).as_posix() for name in (
        "adapters/chatgpt.py", "packaging_archive.py", "package.schema.json", "inventory.py",
    ))
    for name in ("assurance", "authentication", "authority", "daemon", "mcp_b0", "routing"):
        files.update(path.relative_to(ROOT).as_posix() for path in (web / name).iterdir()
                     if path.suffix in {".py", ".json"})
    for path in (ROOT / ".ai/runtime/tools").glob("*.py"):
        files.add(path.relative_to(ROOT).as_posix())
    for path in (ROOT / ".ai/runtime/protocol/governed-delivery/v1").rglob("*.json"):
        files.add(path.relative_to(ROOT).as_posix())
    if platform.system() != "Linux":
        raise ValueError("the managed workflow product is qualified on Linux")
    dependencies = {name: distribution(name) for name in _PRODUCT_DISTRIBUTIONS}
    versions = {name: item.version for name, item in dependencies.items()}
    if any(versions[name] != expected for name, expected in _RUNTIME_DEPENDENCIES.items()):
        raise ValueError("the available MCP dependencies differ from the admitted versions")
    dependency_files = {name: _distribution_files(name, item) for name, item in dependencies.items()}
    return {"platform": f"Linux-{platform.machine()}", "python_version": platform.python_version(),
            "python_executable_sha256": _sha_file(Path(sys.executable)),
            "source_files": {name: _sha_file(ROOT / name) for name in sorted(files)},
            "distributions": versions, "dependency_files": dependency_files,
            "native_verifier_sha256": _sha_file(Path(openssl_executable()))}


def product_runtime_digest():
    """Return the digest of the installed product's canonical runtime manifest."""
    return sha256(ir.encode(product_runtime_manifest())).hexdigest()


def product_tool_schema_digest():
    """Return the digest of the exact exposed tool descriptors with native enrollment available."""
    operations = tool_matrix()["operations"]
    tools = {name: operations[name]["tool"] for name in _OPERATIONS | {"jai_submit_receipt"}}
    return sha256(ir.encode(tools)).hexdigest()


def _sha_file(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def _scope(document, boundary, runtime_digest):
    scope = document["scope"]
    if (not isinstance(scope, dict) or scope.get("deployment_authentication") not in (None, boundary)
            or (scope.get("host"), scope.get("surface")) != ("chatgpt", "work")
            or scope.get("runtime") not in (None, runtime_digest) or scope.get("carrier") is not None):
        raise ValueError("deployment assurance scope differs from the serving boundary")
    return scope | {"deployment_authentication": boundary, "runtime": runtime_digest}


def _native(document, fixture_root):
    enrollment = document["native"]
    if enrollment is None:
        return None, None
    if type(enrollment) is not dict or set(enrollment) != {"root", "bindings"}:
        raise ValueError("invalid native enrollment")
    root = _path(enrollment, "root")
    if fixture_root is not None and root != fixture_root / "journal":
        raise ValueError("a qualification listener needs its own native fixture directory")
    records = enrollment["bindings"]
    if type(records) is not list or not 1 <= len(records) <= 64:
        raise ValueError("invalid native binding count")
    grants = []
    principal = document["enrollment"]
    for row in records:
        if (type(row) is not dict or set(row) != {"engagement", "native_id", "ledger", "scope", "trust_sha256"}
                or type(row["engagement"]) is not str or re.fullmatch(r"[a-f0-9]{32}", row["engagement"]) is None
                or type(row["trust_sha256"]) is not str or _DIGEST.fullmatch(row["trust_sha256"]) is None):
            raise ValueError("invalid native binding")
        binding = NativeBinding(principal["tenant"], principal["subject"], row["engagement"],
                                row["native_id"], row["ledger"], row["scope"])
        grants.append(ReceiptGrant(binding, _PURPOSE, row["trust_sha256"]))
    bridge = NativeBridge(root, tuple(grant.binding for grant in grants))
    return bridge, ReceiptRelay(bridge, tuple(grants))


def _initialize_fixture(state_directory, scope, manifest, enrollment, native):
    marker = state_directory / _FIXTURE_MARKER
    expected = ir.encode(scope)
    if state_directory.exists():
        if state_directory.resolve() != state_directory or _private_bytes(marker, 16_384) != expected:
            raise ValueError("the existing state was not initialized for this exact fixture")
        return
    declared = manifest.get("native_journals")
    journals = {}
    if native is not None:
        for row in enrollment["bindings"]:
            journal = Path(enrollment["root"]) / row["ledger"]
            with native._operator.regular_descriptor(journal, os.O_RDONLY | os.O_NONBLOCK) as descriptor:
                with os.fdopen(descriptor, "rb", closefd=False) as stream:
                    journals[row["ledger"]] = file_digest(stream, "sha256").hexdigest()
    if declared != journals:
        raise ValueError("the initial native fixture journals differ from the manifest")
    state_directory.mkdir(mode=0o700)
    with os.fdopen(os.open(marker, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as stream:
        stream.write(expected)
        stream.flush()
        os.fsync(stream.fileno())



class _AdmittedTransport(TunnelAuthenticator):
    def __init__(self, transport, admission, clock):
        self._transport = transport
        self._admission = admission
        self._clock = clock

    def transport_proof(self):
        return self._transport.transport_proof()

    def authenticate(self, proof):
        principal = self._transport.authenticate(proof)
        return principal if principal is not None and self._admission.current(self._clock()) else None


def _pinned_bytes(path, limit, files):
    before = file_stamp(path)
    raw = _private_bytes(path, limit)
    if file_stamp(path) != before:
        raise ValueError("private admission input changed while reading")
    files.append((path, before))
    return raw


def _binding(path, document, scope, product, runtime, now, files):
    raw, registered, capability = read_workflow_binding(path, lambda member, limit: _pinned_bytes(member, limit, files))
    expected_sources = {name: runtime["source_files"][name] for name in _WORKFLOW_RUNTIME_INPUTS}
    requirements = capability["external_runtime"]
    if (requirements["source_files"] != expected_sources
            or requirements["admitted_direct_versions"] != _RUNTIME_DEPENDENCIES
            or sha256(ir.encode(capability["tools"])).hexdigest() != product_tool_schema_digest()):
        raise ValueError("the bound artifact differs from the qualified product")
    tunnel, enrollment = document["tunnel"], document["enrollment"]
    expected = {
        "schema_version": "jai-chatgpt-mcp-registration/2", "host": "chatgpt", "surface": "work",
        "profile": _PROFILE, "product_sha256": product, "runtime_sha256": sha256(ir.encode(runtime)).hexdigest(),
        "source_sha256": scope["source"], "policy_sha256": scope["policy"], "catalogue_sha256": scope["artifact"],
        "workspace_sha256": sha256(scope["workspace"].encode()).hexdigest(),
        "owner_sha256": sha256(enrollment["subject"].encode()).hexdigest(),
        "deployment_authentication": scope["deployment_authentication"], "plan": scope["plan"],
        "access_evidence_sha256": tunnel["access_boundary_sha256"],
        "connection_id": tunnel["connection_id"], "tunnel_id": document["tunnel_id"],
    }
    start, end = registered["observed_at"], registered["expires_at"]
    if (any(registered.get(key) != value for key, value in expected.items())
            or (registered.get("host_version") or "unobserved") != scope["host_version"]
            or not _DIGEST.fullmatch(registered["artifact_sha256"])
            or type(start) is not int or type(end) is not int
            or not 0 <= start <= now < document["listener_until"] <= end <= start + 86_400):
        raise ValueError("binding differs from the protected workflow listener")
    return sha256(raw).hexdigest()


def _build(config_path, secret_path, *, clock, approved_edge, qualification_fixture=False,
           admission_scope=False):
    files = []
    config_raw = _private_bytes(config_path, 262_144)
    document = json.loads(config_raw, object_pairs_hook=_pairs, parse_constant=_invalid_constant)
    if type(document) is not dict or not _FIELDS <= document.keys() or type(document["scope"]) is not dict:
        raise ValueError("invalid workflow configuration")
    deployment = Deployment.from_json(ir.encode(document["deployment"]))
    private = deployment.auth_mode == PRIVATE_TUNNEL
    fields = _FIELDS | ({"tunnel"} if private else {"secret_until", "idp_ca"})
    scoped = document["schema_version"] == "jai-web-persistent-workflow/2"
    if scoped:
        fields |= {"binding_path", "product_receipt", "tunnel_id"}
    if (set(document) != fields
            or not scoped and document["schema_version"] != "jai-web-persistent-workflow/1"
            or scoped and (not private or qualification_fixture or document["evidence"]
                           or not _identifier(document["tunnel_id"]))
            or private and not scoped and not qualification_fixture
            or admission_scope and not scoped
            or (private and (secret_path is not None or approved_edge))
            or (not private and document["idp_ca"] is None)
            or qualification_fixture != (document["fixture_manifest"] is not None)):
        raise ValueError("invalid workflow configuration")
    now, until = clock(), document["listener_until"]
    if type(until) is not int or not now < until <= now + 86_400:
        raise ValueError("invalid listener window")

    operations = _OPERATIONS
    if document["native"] is not None:
        operations |= {"jai_submit_receipt"}
    scopes = frozenset(OPERATIONS[name].scope for name in operations)
    if scoped:
        if any(document["scope"].get(field) in _PLAN_UNKNOWN for field in ("plan", "workspace")):
            raise ValueError("managed workflow admission needs the observed plan and workspace")
        if (urlsplit(deployment.resource).path != _WORKFLOW_RESOURCE_PATH
                or type(document["tunnel"]) is not dict
                or type(document["tunnel"].get("connection_id")) is not str
                or not _CONNECTION.fullmatch(document["tunnel"]["connection_id"])):
            raise ValueError("the managed workflow listener requires its dedicated resource and app connection")
        if _pinned_bytes(config_path, 262_144, files) != config_raw:
            raise ValueError("workflow configuration changed during startup")
        monitored = [_path(document, key) for key in ("tls_certificate", "tls_key")]
        monitored.append(_path(document["tunnel"], "client_certificate"))
        files.extend((path, file_stamp(path)) for path in monitored)
    auth, protocol, boundary, tls, certificate = _transport(
        document | {"probe_until": until}, deployment, secret_path, clock=clock,
        approved_edge=approved_edge, profile=_PROFILE, operations=operations)
    fixture_root = None
    fixture_manifest = None
    state_directory = _path(document, "state_directory")
    if document["fixture_manifest"] is not None:
        fixture = _path(document, "fixture_manifest")
        fixture_root = fixture.parent
        info = fixture_root.lstat()
        fixture_bytes = _private_bytes(fixture, 16_384)
        if (fixture_root.resolve() != fixture_root or state_directory != fixture_root / "state"
                or not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077
                or sha256(fixture_bytes).hexdigest() != document["scope"].get("fixture")
                or document["evidence"]):
            raise ValueError("qualification requires a separate pinned fixture and empty evidence")
        fixture_manifest = json.loads(fixture_bytes, object_pairs_hook=_pairs, parse_constant=_invalid_constant)
        if (type(fixture_manifest) is not dict or set(fixture_manifest) != {"label", "native_journals"}
                or type(fixture_manifest["label"]) is not str or not fixture_manifest["label"]):
            raise ValueError("invalid workflow fixture manifest")
    elif (not scoped and not document["evidence"]) or (state_directory / _FIXTURE_MARKER).exists():
        raise ValueError("a managed listener requires scoped qualification evidence")

    native, relay = _native(document, fixture_root)
    if scoped:
        runtime_manifest = product_runtime_manifest()
        product_runtime = sha256(ir.encode(runtime_manifest)).hexdigest()
        instance_runtime = sha256(ir.encode({
            "product_runtime_sha256": product_runtime, "native_enrollment": document["native"],
        })).hexdigest()
    else:
        instance_runtime = _runtime_digest(document["native"])
    scope = _scope(document, boundary, instance_runtime)
    directory = _path(document, "ir_directory")
    ir_path, manifest_path = directory / "canonical-ir.json", directory / "ir-manifest.json"
    catalogue_path = _path(document, "catalogue_directory")
    if scoped:
        monitored = (ir_path, manifest_path, catalogue_path / "manifest.json", catalogue_path / "index.json")
        files.extend((path, file_stamp(path)) for path in monitored)
    raw, manifest = ir_path.read_bytes(), manifest_path.read_bytes()
    catalogue = Catalogue(catalogue_path, scope["artifact"])
    if catalogue.manifest["policy_sha256"] != scope["policy"]:
        raise ValueError("policy pin mismatch")
    allowed = operations | (_EFFECT if document["native"] is not None else frozenset())
    capabilities = PROFILE_REQUIREMENTS[_PROFILE].union(*(OPERATIONS[name].capabilities for name in allowed))
    assurance = {
        "schema_version": "jai-web-context/1", "scope": scope, "disposition": "active",
        "design_profiles": [_PROFILE], "configured_profiles": [_PROFILE], "actor": None,
        "policy": {"allowed": False, "guard": "not-required", "digest": scope["policy"]},
        "carrier": {"kind": "none", "configuration": "not-configured", "assignment": None},
        "capability_state": dict.fromkeys(capabilities, _AVAILABLE), "evidence": document["evidence"],
        "native_request_sha256": None, "authority": None, "endorsements": [], "budget": None,
        "draft_enabled": False, "api_enabled": False,
    }
    validate("context", assurance)
    workflow_admission = None
    if scoped:
        inventory = ir.load(raw, manifest)
        if (catalogue.manifest["source_sha256"], catalogue.manifest["ir_sha256"],
                inventory["package"]["source_sha256"], inventory["sources"][".ai/runtime/policy.json"]["sha256"]) != (
                    scope["source"], sha256(raw).hexdigest(), scope["source"], scope["policy"]):
            raise ValueError("workflow product inventory lineage differs from its approval scope")
        product_record = ir._decode(_pinned_bytes(_path(document, "product_receipt"), 16_384, files))
        product = verify_product(product_record, scope, product_runtime, product_tool_schema_digest())
        if scope["fixture"] != product_record["witnesses"]["local_delta"]:
            raise ValueError("assurance context does not identify the accepted local product evidence")
        if admission_scope and document["binding_path"] is None:
            return None, {"product_sha256": product, "runtime_sha256": product_runtime,
                          "deployment_authentication": boundary}
        binding = _binding(_path(document, "binding_path"), document, scope, product, runtime_manifest, now, files)
        access = document["tunnel"]["access_boundary_sha256"]
        target = deployment_digest(scope, config_sha256=sha256(config_raw).hexdigest(),
                                   product_sha256=product, binding_sha256=binding)
        if admission_scope:
            return None, {"deployment_sha256": target, "product_sha256": product,
                          "access_boundary_sha256": access, "service_uid": os.geteuid(),
                          "deployment_authentication": boundary, "runtime_sha256": product_runtime}
        if document["native"] is not None:
            from operator_actions import openssl_executable

            verifier = Path(openssl_executable())
            stamp = file_stamp(verifier)
            if _sha_file(verifier) != runtime_manifest["native_verifier_sha256"]:
                raise ValueError("installed native verifier changed")
            files.append((verifier, stamp))
        workflow_admission = admit(scope, target, product, access, files=tuple(files),
                                   now=now, listener_until=until)
        auth = _AdmittedTransport(auth, workflow_admission, clock)

    def context(_principal, target):
        return assurance | {"policy": assurance["policy"] | {
            "allowed": target.operation in allowed and clock() < until}}

    if fixture_manifest is not None:
        _initialize_fixture(state_directory, scope, fixture_manifest, document["native"], native)
    service = ToolService(LocalState(state_directory), raw, manifest, catalogue=catalogue, source_sha256=scope["source"],
                          authenticator=auth, profile_for=lambda _principal: _PROFILE,
                          assurance_context=context, native=native, receipt_relay=relay, clock=clock,
                          workflow_probe_until=until if fixture_root is not None else None,
                          workflow_admission=workflow_admission)
    app = create_app(deployment, auth, service, resource_scopes=None if private else scopes)
    if private and document["tunnel"].get("discard_x_forwarded"):
        app = _discard_forwarding_on_verified_hop(app, auth.transport_proof())
    listener = _server(app, deployment, protocol, tls, certificate)
    if scoped:
        # Managed operation uses the product's pinned runtime, including the standard event loop.
        listener.config.loop = "asyncio"
    return listener, scope


def main(argv: list[str] | None = None, *, clock=lambda: int(time.time())) -> int:
    """Check configuration or run the protected persistent workflow listener.

    Args:
        argv: Optional command-line arguments instead of the process arguments.
        clock: Trusted integral UTC clock for listener windows and policy.
    Returns:
        Zero on successful local checks or serving, or two on startup refusal.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("doctor", "serve", "admission-scope"))
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--introspection-secret-file", type=Path)
    parser.add_argument("--approved-edge", action="store_true")
    parser.add_argument("--qualification-fixture", action="store_true")
    args = parser.parse_args(argv)
    try:
        listener, scope = _build(args.config.absolute(), args.introspection_secret_file, clock=clock,
                                 approved_edge=args.approved_edge, qualification_fixture=args.qualification_fixture,
                                 admission_scope=args.command == "admission-scope")
    except (ImportError, OSError, ValueError, TypeError, KeyError, RecursionError, sqlite3.Error):
        print("PERSISTENT_WORKFLOW_STARTUP_REFUSED", flush=True)
        return 2
    if args.command == "admission-scope":
        print(ir.encode(scope).decode().rstrip(), flush=True)
        return 0
    if args.command == "doctor":
        print("PERSISTENT_WORKFLOW_DOCTOR_OK (local startup checks)", flush=True)
        print("Runtime SHA-256 " + scope["runtime"], flush=True)
        print(ir.encode(scope["deployment_authentication"]).decode().rstrip(), flush=True)
        return 0
    logging.disable(logging.CRITICAL)
    try:
        listener.run()
    except (OSError, SystemExit):
        print("PERSISTENT_WORKFLOW_STARTUP_REFUSED", flush=True)
        return 2
    return 0 if listener.started else 2


if __name__ == "__main__":
    raise SystemExit(main())
