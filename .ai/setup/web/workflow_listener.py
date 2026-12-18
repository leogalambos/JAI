# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Serve persistent and governed workflows using protected operator configuration."""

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
from threading import local
import time
from urllib.parse import urlsplit

from assurance.contracts import _PLAN_UNKNOWN, validate
from assurance.profiles import OPERATIONS, PROFILE_REQUIREMENTS
from authentication.config import Deployment, OAUTH, PRIVATE_TUNNEL, _invalid_constant, _pairs
from authentication.oauth import _identifier
from authentication.tunnel import TunnelAuthenticator
from authentication.workflow_admission import admit, deployment_digest, file_stamp, verify_product
from authority.relay import ReceiptGrant, ReceiptRelay
from daemon.native import NativeBinding, NativeBridge
from daemon.store import LocalState
import ir
from mcp_binding import _CONNECTION, read_workflow_binding
from mcp_package import _GOVERNED_RUNTIME_INPUTS, _RUNTIME_DEPENDENCIES, _WORKFLOW_RUNTIME_INPUTS
from read_only_operator import ROOT, _runtime
from routing.route import Catalogue, _read

from mcp_b0.http import create_app
from mcp_b0.read_probe import (_MAX_IR_BYTES, _MAX_IR_MANIFEST_BYTES, _READS, _discard_forwarding_on_verified_hop,
                               _path, _private_bytes, _server, _transport)
from mcp_b0.registry import API_VERSION, MAX_RESPONSE_BYTES, governed_tool_contracts, tool_matrix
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
_READ_RESOURCE_PATH = "/jai/read/mcp"
_REMOTE_SCHEMA = "jai-web-mcp-remote/1"
_GOVERNED_RESOURCE_PATH = "/jai/governed/mcp"
_GOVERNED_REMOTE_SCHEMA = "jai-web-governed-remote/1"
_GOVERNED_PURPOSES = ("delivery-change", "delivery-accept", "delivery-release")
_GOVERNED_OPERATIONS = frozenset(governed_tool_contracts())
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


def product_runtime_manifest(*, profile="B0", remote=False, local_stdio=False):
    """Return exact serving-code, dependency and native verifier pins for the selected profile.

    Args:
        profile: Exact capability profile for the serving listener.
        remote: Include the remote client adapter used by the OAuth listener.
        local_stdio: Include the isolated local MCP process entry point.
    """
    from operator_actions import openssl_executable

    web = ROOT / ".ai/setup/web"
    if remote and local_stdio or profile not in (("B-read", "B0") if remote or local_stdio else ("B0", "B1")):
        raise ValueError("invalid workflow runtime profile")
    files = set(_GOVERNED_RUNTIME_INPUTS if profile == "B1" else _WORKFLOW_RUNTIME_INPUTS)
    files.update((web / name).relative_to(ROOT).as_posix() for name in (
        "adapters/chatgpt.py", "packaging_archive.py", "package.schema.json", "inventory.py",
    ))
    if remote:
        from adapters.remote import REMOTE_ADAPTER_SOURCES

        files.update((web / name).relative_to(ROOT).as_posix() for name in REMOTE_ADAPTER_SOURCES)
    if local_stdio:
        files.add((web / "local_mcp.py").relative_to(ROOT).as_posix())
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


def product_runtime_digest(*, profile="B0"):
    """Return the digest of the installed product's canonical runtime manifest for profile."""
    return sha256(ir.encode(product_runtime_manifest(profile=profile))).hexdigest()


def product_tool_schema_digest():
    """Return the digest of the exact exposed tool descriptors with native enrollment available."""
    operations = tool_matrix()["operations"]
    tools = {name: operations[name]["tool"] for name in _OPERATIONS | {"jai_submit_receipt"}}
    return sha256(ir.encode(tools)).hexdigest()


def _remote_tool_schema_digest(operations):
    matrix = tool_matrix()["operations"]
    return sha256(ir.encode({name: matrix[name]["tool"] for name in operations})).hexdigest()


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


def _native(document, fixture_root, *, profile="B0"):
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
    grants, bindings = [], []
    principal = document["enrollment"]
    for row in records:
        fields = {"engagement", "native_id", "ledger", "scope", "trust_sha256"}
        if profile == "B1":
            fields.add("session_sha256")
        if (type(row) is not dict or set(row) != fields
                or type(row["engagement"]) is not str or re.fullmatch(r"[a-f0-9]{32}", row["engagement"]) is None
                ):
            raise ValueError("invalid native binding")
        binding = NativeBinding(principal["tenant"], principal["subject"], row["engagement"],
                                row["native_id"], row["ledger"], row["scope"])
        pins = row["trust_sha256"] if profile == "B1" else {_PURPOSE: row["trust_sha256"]}
        purposes = set(_GOVERNED_PURPOSES) if profile == "B1" else {_PURPOSE}
        if (type(pins) is not dict or set(pins) != purposes
                or any(type(pin) is not str or _DIGEST.fullmatch(pin) is None for pin in pins.values())
                or len(set(pins.values())) != len(purposes)):
            raise ValueError("invalid purpose-separated native enrollment")
        bindings.append(binding)
        grants.extend(ReceiptGrant(binding, purpose, pin) for purpose, pin in pins.items())
    bridge = NativeBridge(root, tuple(bindings))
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


class _AdmittedOAuth:
    def __init__(self, authenticator, admission, clock):
        self._authenticator = authenticator
        self._admission = admission
        self._clock = clock

    def authenticate(self, authorization):
        principal = self._authenticator.authenticate(authorization)
        return principal if principal is not None and self._admission.current(self._clock()) else None


def _pinned_bytes(path, limit, files):
    before = file_stamp(path)
    raw = _private_bytes(path, limit)
    if file_stamp(path) != before:
        raise ValueError("private admission input changed while reading")
    files.append((path, before))
    return raw


def _binding(path, document, scope, product, runtime, now, files, *, distribution_scope=None):
    profile = "B1" if distribution_scope is not None else "B0"
    raw, registered, capability = read_workflow_binding(path, lambda member, limit: _pinned_bytes(member, limit, files),
                                                       profile=profile)
    paths = _GOVERNED_RUNTIME_INPUTS if profile == "B1" else _WORKFLOW_RUNTIME_INPUTS
    expected_sources = {name: runtime["source_files"][name] for name in paths}
    tools_digest = (sha256(ir.encode(governed_tool_contracts())).hexdigest()
                    if profile == "B1" else product_tool_schema_digest())
    requirements = capability["external_runtime"]
    if (requirements["source_files"] != expected_sources
            or requirements["admitted_direct_versions"] != _RUNTIME_DEPENDENCIES
            or sha256(ir.encode(capability["tools"])).hexdigest() != tools_digest):
        raise ValueError("the bound artifact differs from the qualified product")
    tunnel, enrollment = document["tunnel"], document["enrollment"]
    expected = {
        "schema_version": "jai-chatgpt-mcp-registration/3" if profile == "B1" else "jai-chatgpt-mcp-registration/2",
        "host": "chatgpt", "surface": "work",
        "profile": profile, "product_sha256": product, "runtime_sha256": sha256(ir.encode(runtime)).hexdigest(),
        "source_sha256": scope["source"], "policy_sha256": scope["policy"], "catalogue_sha256": scope["artifact"],
        "workspace_sha256": sha256(scope["workspace"].encode()).hexdigest(),
        "owner_sha256": sha256(enrollment["subject"].encode()).hexdigest(),
        "deployment_authentication": scope["deployment_authentication"], "plan": scope["plan"],
        "access_evidence_sha256": tunnel["access_boundary_sha256"],
        "connection_id": tunnel["connection_id"], "tunnel_id": document["tunnel_id"],
    }
    if distribution_scope is not None:
        expected.update(artifact_sha256=distribution_scope["artifact_sha256"],
                        binding_contract_sha256=distribution_scope["binding_contract_sha256"])
    start, end = registered["observed_at"], registered["expires_at"]
    if (any(registered.get(key) != value for key, value in expected.items())
            or (registered.get("host_version") or "unobserved") != scope["host_version"]
            or not _DIGEST.fullmatch(registered["artifact_sha256"])
            or type(start) is not int or type(end) is not int
            or not 0 <= start <= now < document["listener_until"] <= end <= start + 86_400):
        raise ValueError("binding differs from the protected workflow listener")
    return sha256(raw).hexdigest()


def _governed_qualification(records, runtime, scope, *, now, listener_until):
    """Join the typed product, trusted execution and exact released distribution chain."""
    from scoped_qualification import validate_completion, validate_scope
    from release_readiness import _offline_completion

    names = ("mcp-host-support", "native-carrier", "trusted-admission",
             "mcp-production", "installer-verification", "release-qualification")
    if type(records) is not dict or set(records) != set(names) | {"release-evidence"}:
        raise ValueError("complete governed qualification chain required")
    pins = {}
    for name in names:
        record = records[name]
        if record["task_id"] != name or record["scope"]["profile"] != "B1":
            raise ValueError("invalid governed qualification identity")
        pins[name] = (_offline_completion(record) if name == "release-qualification"
                      else validate_completion(record))
    product = records[names[0]]["scope"]
    source_files = {name: runtime["source_files"][name] for name in _GOVERNED_RUNTIME_INPUTS}
    external = {"entry_point": "workflow_listener", "mcp_api": API_VERSION,
                "admitted_direct_versions": _RUNTIME_DEPENDENCIES, "max_tool_response_bytes": MAX_RESPONSE_BYTES,
                "source_files": source_files}
    ingress = {name: digest for name, digest in source_files.items()
               if "/authentication/" in name or name.endswith("/mcp_b0/ingress.py")}
    expected = {"source_sha256": scope["source"], "policy_sha256": scope["policy"],
                "runtime_sha256": ir._sha(ir.encode(external)),
                "dependency_sha256": ir._sha(ir.encode(_RUNTIME_DEPENDENCIES)),
                "tool_schema_sha256": ir._sha(ir.encode(governed_tool_contracts())),
                "ingress_sha256": ir._sha(ir.encode(ingress))}
    if any(product[key] != value for key, value in expected.items()):
        raise ValueError("qualified governed product differs from installed serving runtime")
    distribution_scope = records["mcp-production"]["scope"]
    trusted = records["trusted-admission"]["witnesses"]
    distributed = records["mcp-production"]["witnesses"]
    if (any(records[name]["scope"] != product for name in names[1:3])
            or any(records[name]["scope"] != distribution_scope for name in names[4:])
            or distribution_scope["product_scope_sha256"] != validate_scope(product)
            or trusted["native_carrier"] != pins["native-carrier"]
            or trusted["native_authority"] != records["mcp-host-support"]["witnesses"]["native_authority"]
            or any(distributed[key] != trusted[key] for key in ("native_authority", "mcp_transport"))
            or distributed["product"] != pins["mcp-host-support"]
            or records["installer-verification"]["witnesses"]["distribution"] != pins["mcp-production"]
            or records["release-qualification"]["installer_sha256"] != pins["installer-verification"]):
        raise ValueError("governed qualification chain does not join the exact product and distribution")
    evidence = records["release-evidence"]
    if (type(evidence) is not dict or evidence.keys() != {
            "schema_version", "scope", "verified_at", "expires_at", "predecessors", "criteria"}
            or evidence["schema_version"] != "jai-web-distribution-release-evidence/2"
            or evidence["scope"] != distribution_scope
            or ir._sha(ir.encode(evidence)) != records["release-qualification"]["qualification_evidence_sha256"]
            or evidence["predecessors"] != {name: pins[name] for name in names[:-1]}
            or type(evidence["verified_at"]) is not int or type(evidence["expires_at"]) is not int
            or not evidence["verified_at"] <= now < listener_until <= evidence["expires_at"]
            or type(evidence["criteria"]) is not dict or set(evidence["criteria"]) != set("ABCDEFGH")
            or any(type(pin) is not str or _DIGEST.fullmatch(pin) is None for pin in evidence["criteria"].values())
            or evidence["criteria"]["C"] != pins["mcp-production"]
            or evidence["criteria"]["D"] != pins["native-carrier"]
            or evidence["criteria"]["E"] != trusted["authority_parity"]):
        raise ValueError("exact current governed release gate evidence required")
    return pins["mcp-host-support"], distribution_scope, pins["native-carrier"]


def _carrier_settings(settings, *, provider_secret=None, clock=None):
    """Resolve an explicitly selected execution route from protected deployment settings."""
    from carrier.codex import CodexLaunchContext
    from carrier.claude import ClaudeLaunchContext
    from carrier.native_limits import NativeExecutionLimits
    from daemon.jobs import MAX_LEASE_SECONDS

    if type(settings) is not dict:
        raise ValueError("native carrier configuration required")
    provider = settings.get("provider", "codex")
    routes = {"codex": (CodexLaunchContext, ("codex_home",), ()),
              "claude": (ClaudeLaunchContext, ("backend",), ("backend_sha256",))}
    if provider in ("openai-api", "anthropic-api"):
        from carrier.openai_api import OpenAILaunchContext
        from carrier.anthropic_api import AnthropicLaunchContext

        constructor, account_fields = (OpenAILaunchContext, ("project_id", "organization_id")) if provider == "openai-api" else (
            AnthropicLaunchContext, ("workspace_id",))
        api_fields = (*account_fields, "model", "max_requests", "max_tool_calls",
                      "max_input_tokens", "max_output_tokens", "max_rate_retries", "retry_backoff_seconds")
        ceilings = ("max_tokens", "max_reworks", "max_concurrent", "max_turn_seconds")
        required = set(api_fields + ceilings) | {"provider", "enabled", "workspace", "limits", "secret_until", "accounting"}
        if (set(settings) != required or settings["enabled"] is not True or provider_secret is None or clock is None
                or type(settings["secret_until"]) is not int or clock() >= settings["secret_until"]
                or any(type(settings[key]) is not int or settings[key] < (0 if key == "max_reworks" else 1)
                       for key in ceilings)
                or settings["max_turn_seconds"] > MAX_LEASE_SECONDS or settings["max_concurrent"] > 64):
            raise ValueError("explicit enabled API carrier and finite operator-selected controls required")
        configured_accounting = _api_accounting_settings(settings["accounting"])
        values = {key: settings[key] for key in api_fields}
        if type(values["model"]) is dict:
            values["model"] = tuple(sorted(values["model"].items()))
        context = constructor(workspace=_path(settings, "workspace"), secret_store=provider_secret, **values)
        if configured_accounting is not None:
            policy, prices = configured_accounting
            document = policy.document()
            if document["provider"] != provider or document["project"] != context.project_id:
                raise ValueError("API accounting policy differs from the authorized project")
            for price in prices:
                quote = price.document()
                if quote["provider"] != provider or quote["model"] != dict(context.model).get(quote["workload"]):
                    raise ValueError("API price snapshot differs from the authorized model")
        return provider, context, NativeExecutionLimits(**settings["limits"])
    if provider_secret is not None:
        raise ValueError("API credentials require the explicitly enabled API carrier")
    if type(provider) is not str or provider not in routes:
        raise ValueError("unsupported native execution provider")
    constructor, provider_paths, provider_pins = routes[provider]
    paths = ("binary", "home", "workspace", *provider_paths)
    pins = ("binary_sha256", "interface_version", "account_sha256", *provider_pins)
    ceilings = ("max_tokens", "max_reworks", "max_concurrent", "max_turn_seconds")
    required = set(paths + pins + ceilings) | {"limits"}
    if (set(settings) - {"provider"} != required
            or any(type(settings[key]) is not int or settings[key] < (0 if key == "max_reworks" else 1)
                   for key in ceilings)
            or settings["max_turn_seconds"] > MAX_LEASE_SECONDS or settings["max_concurrent"] > 64):
        raise ValueError("finite operator-selected native execution controls required")
    limits = NativeExecutionLimits(**settings["limits"])
    launch_context = constructor(**{key: _path(settings, key) for key in paths},
                                 **{key: settings[key] for key in pins})
    return provider, launch_context, limits


def _api_accounting_settings(accounting):
    from carrier.budget import BudgetPolicy, Pricing

    if accounting is None:
        return None
    if type(accounting) is not dict or set(accounting) != {"policy", "prices"} or type(accounting["prices"]) is not list:
        raise ValueError("explicit API accounting policy and prices required")
    if not accounting["prices"]:
        raise ValueError("API accounting requires at least one price snapshot")
    return BudgetPolicy.from_dict(accounting["policy"]), tuple(Pricing.from_dict(price) for price in accounting["prices"])


def _provider_secret(path, expires_at, clock):
    from authentication.secrets import InjectedSecrets, Purpose, Secret

    if path is None or type(expires_at) is not int or clock() >= expires_at:
        raise ValueError("current protected API credential required")
    raw = _private_bytes(path, 513).decode("ascii").removesuffix("\n")
    if not 1 <= len(raw) <= 512 or any(not 33 <= ord(char) <= 126 for char in raw):
        raise ValueError("invalid protected API credential")
    secret = Secret(raw, expires_at)
    return InjectedSecrets(lambda purpose: secret if purpose is Purpose.PROVIDER_API else None)


def _build_governed(config_path, config_raw, document, *, clock, admission_scope, job_action=None,
                    secret_path=None, approved_edge=False, provider_secret_path=None):
    """Configure a protected listener for one separately admitted execution route."""
    from carrier.native_execution import NativeExecution
    from carrier.native_jobs import NativeJobs
    from daemon.jobs import JobError
    from governed_layered import LayeredSession
    from scoped_qualification import validate_api_carrier_route, validate_carrier_route, validate_remote_product

    remote = document["schema_version"] == _GOVERNED_REMOTE_SCHEMA
    fields = _FIELDS | {"qualification", "carrier"}
    fields |= {"connection", "product_receipt", "secret_until", "idp_ca"} if remote else {
        "tunnel", "tunnel_id", "binding_path"}
    if (set(document) != fields or document["fixture_manifest"] is not None or document["evidence"]
            or document["native"] is None):
        raise ValueError("exact governed production configuration required")
    deployment = Deployment.from_json(ir.encode(document["deployment"]))
    now, until = clock(), document["listener_until"]
    resource = urlsplit(deployment.resource)
    if (resource.path != _GOVERNED_RESOURCE_PATH
            or type(until) is not int or not now < until <= now + 86_400
            or any(document["scope"].get(key) in _PLAN_UNKNOWN for key in ("plan", "workspace"))
            or not _DIGEST.fullmatch(document["scope"]["carrier"])):
        raise ValueError("dedicated governed deployment required")
    if remote:
        client = _remote_client(document["scope"])
        connection = document["connection"]
        if (deployment.auth_mode != OAUTH or secret_path is None or os.getuid() == 0 or os.geteuid() == 0
                or type(connection) is not dict or set(connection) != {"id", "access_boundary_sha256"}
                or not _identifier(connection["id"]) or not _DIGEST.fullmatch(connection["access_boundary_sha256"])
                or deployment.exposure not in ("loopback", "https-proxy")
                or client["requires_remote_https"] and (deployment.exposure != "https-proxy" or resource.port is not None)):
            raise ValueError("invalid remote governed MCP connection")
    elif (deployment.auth_mode != PRIVATE_TUNNEL or secret_path is not None or approved_edge
          or not _identifier(document["tunnel_id"]) or not _CONNECTION.fullmatch(document["tunnel"]["connection_id"])
          or (document["scope"].get("host"), document["scope"].get("surface")) != ("chatgpt", "work")):
        raise ValueError("dedicated private governed deployment required")
    settings = document["carrier"]
    api = type(settings) is dict and settings.get("provider") in ("openai-api", "anthropic-api")
    credential_stamp = None
    credentials = None
    if api:
        if settings.get("enabled") is not True or provider_secret_path is None:
            raise ValueError("explicitly enabled API carrier and provider credential required")
        provider_secret_path = provider_secret_path.absolute()
        if (secret_path is not None and provider_secret_path == secret_path.absolute()
                or type(settings.get("secret_until")) is not int or settings["secret_until"] < until):
            raise ValueError("independent current provider API credential required")
        credential_stamp = file_stamp(provider_secret_path)
        credentials = _provider_secret(provider_secret_path, settings["secret_until"], clock)
        if file_stamp(provider_secret_path) != credential_stamp:
            raise ValueError("provider credential changed during startup")
    elif provider_secret_path is not None:
        raise ValueError("API credential supplied without enabled API carrier")
    provider, launch_context, limits = _carrier_settings(settings, provider_secret=credentials, clock=clock)

    files = []
    if _pinned_bytes(config_path, 262_144, files) != config_raw:
        raise ValueError("governed configuration changed during startup")
    if credential_stamp is not None:
        files.append((provider_secret_path, credential_stamp))
    monitored = [_path(document, key) for key in ("tls_certificate", "tls_key")]
    if remote:
        monitored.append(secret_path.absolute())
        if document["idp_ca"] is not None:
            monitored.append(_path(document, "idp_ca"))
    else:
        monitored.append(_path(document["tunnel"], "client_certificate"))
    files.extend((path, file_stamp(path)) for path in monitored)
    auth, protocol, boundary, tls, certificate = _transport(
        document | {"probe_until": until}, deployment, secret_path, clock=clock,
        approved_edge=approved_edge, profile="B1", operations=_GOVERNED_OPERATIONS, bound_oauth=remote)
    if remote:
        binding_pin = ir._sha(ir.encode({"schema_version": "jai-web-remote-mcp-binding/1", "client": client,
            "connection": connection, "resource": deployment.resource, "profile": "B1",
            "enrollment": document["enrollment"], "operations": sorted(_GOVERNED_OPERATIONS), "authentication": boundary}))
        boundary = boundary | {"boundary_sha256": binding_pin}
    runtime = product_runtime_manifest(profile="B1")
    runtime_pin = ir._sha(ir.encode(runtime))
    instance_pin = ir._sha(ir.encode({"product_runtime_sha256": runtime_pin,
                                     "native_enrollment": document["native"], "carrier": settings}))
    scope = document["scope"]
    if (scope.get("runtime") not in (None, instance_pin)
            or scope.get("deployment_authentication") not in (None, boundary)):
        raise ValueError("governed instance scope differs from the serving boundary")
    scope = scope | {"runtime": instance_pin, "deployment_authentication": boundary}
    qualification_raw = _pinned_bytes(_path(document, "qualification"), 131_072, files)
    records = ir._decode(qualification_raw)
    if type(records) is not dict:
        raise ValueError("complete governed qualification chain required")
    route = records.pop("carrier-route", None)
    api_route = records.pop("api-carrier-route", None)
    qualification_pin = ir._sha(qualification_raw)
    if api:
        if route is not None or records:
            raise ValueError("native route evidence cannot qualify API dispatch")
        product = validate_api_carrier_route(api_route, configuration_sha256=ir._sha(ir.encode(settings)),
                    carrier_sha256=scope["carrier"], runtime_sha256=runtime_pin, source_sha256=scope["source"],
                    policy_sha256=scope["policy"], tool_schema_sha256=ir._sha(ir.encode(governed_tool_contracts())),
                    now=now, listener_until=until, remote=remote, provider=provider)
        distribution_scope = api_route["distribution"]
        carrier_pin = api_route["witnesses"]["api_carrier"]
        authority_pin = api_route["witnesses"]["authority_parity"]
        fixture_pin = api_route["witnesses"]["local_delta"]
    else:
        if api_route is not None:
            raise ValueError("API qualification does not cover native execution")
        product, distribution_scope, carrier_pin = _governed_qualification(
            records, runtime, scope, now=now, listener_until=until)
        authority_pin = records["mcp-host-support"]["witnesses"]["native_authority"]
        fixture_pin = records["mcp-host-support"]["witnesses"]["local_delta"]
        if remote or provider != "codex" or route is not None:
            validate_carrier_route(route, provider=provider, configuration_sha256=ir._sha(ir.encode(settings)),
                                   carrier_sha256=scope["carrier"], native_carrier_sha256=carrier_pin)
    if remote:
        product_scope = _remote_product_scope(document | {"profile": "B1"}, runtime_pin, _GOVERNED_OPERATIONS)
        product_record = ir._decode(_pinned_bytes(_path(document, "product_receipt"), 16_384, files))
        remote_product = validate_remote_product(product_record, product_scope, carrier_kind="api" if api else "native")
        witnesses = product_record["witnesses"]
        if (witnesses["governed_product"] != product
                or witnesses["api_carrier" if api else "native_carrier"] != carrier_pin
                or witnesses["native_authority"] != authority_pin):
            raise ValueError("remote governed product lacks exact carrier and authority qualification lineage")
        qualification_pin = ir._sha(ir.encode([qualification_pin, remote_product]))
        product = remote_product
        fixture_pin = witnesses["local_delta"]
    if scope["fixture"] != fixture_pin:
        raise ValueError("governed assurance scope must identify the accepted local product evidence")
    native_root = _path(document["native"], "root")
    for row in document["native"]["bindings"]:
        native_id = row["native_id"]
        if (not _identifier(native_id) or "/" in native_id or "\\" in native_id
                or not _DIGEST.fullmatch(row["session_sha256"])):
            raise ValueError("invalid native session pin")
        locator = native_root / (native_id + ".session.json")
        stamp = file_stamp(locator)
        info = locator.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o022
                or _sha_file(locator) != row["session_sha256"] or file_stamp(locator) != stamp):
            raise ValueError("enrolled native session locator differs")
        files.append((locator, stamp))
    if not remote and admission_scope and document["binding_path"] is None:
        return None, {"product_sha256": product, "runtime_sha256": runtime_pin,
                      "deployment_authentication": boundary, "qualification_sha256": qualification_pin}
    if not remote:
        binding_pin = _binding(_path(document, "binding_path"), document, scope, product, runtime, now, files,
                               distribution_scope=distribution_scope)
    target = deployment_digest(scope, config_sha256=ir._sha(ir.encode([ir._sha(config_raw), qualification_pin])),
                               product_sha256=product, binding_sha256=binding_pin)
    access = (connection if remote else document["tunnel"])["access_boundary_sha256"]
    if admission_scope:
        result = {"deployment_sha256": target, "product_sha256": product, "access_boundary_sha256": access,
                  "service_uid": os.geteuid(), "deployment_authentication": boundary,
                  "runtime_sha256": runtime_pin, "qualification_sha256": qualification_pin}
        if remote:
            result["profile"] = "B1"
        if api:
            result["carrier_kind"] = "api"
        return None, result

    directory = _path(document, "ir_directory")
    catalogue_path = _path(document, "catalogue_directory")
    ir_path, manifest_path = directory / "canonical-ir.json", directory / "ir-manifest.json"
    raw = _pinned_bytes(ir_path, _MAX_IR_BYTES, files)
    manifest = _pinned_bytes(manifest_path, _MAX_IR_MANIFEST_BYTES, files)
    monitored = (catalogue_path / "manifest.json", catalogue_path / "index.json")
    files.extend((path, file_stamp(path)) for path in monitored)
    catalogue = Catalogue(catalogue_path, scope["artifact"])
    inventory = ir.load(raw, manifest)
    if (catalogue.manifest["source_sha256"], catalogue.manifest["ir_sha256"], catalogue.manifest["policy_sha256"],
            inventory["package"]["source_sha256"], inventory["sources"][".ai/runtime/policy.json"]["sha256"]) != (
            scope["source"], ir._sha(raw), scope["policy"], scope["source"], scope["policy"]):
        raise ValueError("governed inventory lineage differs")
    from operator_actions import openssl_executable

    verifier = Path(openssl_executable())
    if _sha_file(verifier) != runtime["native_verifier_sha256"]:
        raise ValueError("installed native verifier changed")
    files.append((verifier, file_stamp(verifier)))
    if not api:
        files.append((launch_context.binary, file_stamp(launch_context.binary)))
    # Validate executable provenance and isolated local paths before any provider process or account access.
    if provider == "codex":
        launch_context.peer()
    elif provider == "claude":
        files.append((launch_context.backend, file_stamp(launch_context.backend)))
        launch_context.validate_local()
        # The scoped broker starts a fresh process for every worker. Bind those
        # executable bytes and bridge source to the same current deployment.
        from governed_claude_transport import __file__ as transport_file

        bridge_name = ".ai/runtime/tools/governed_claude_mcp_bridge.py"
        bridge = Path(transport_file).resolve().with_name("governed_claude_mcp_bridge.py")
        if bridge != ROOT / bridge_name:
            raise ValueError("native Claude broker differs from installed runtime")
        python = Path(sys.executable).resolve(strict=True)
        for path, digest in ((bridge, runtime["source_files"][bridge_name]),
                             (python, runtime["python_executable_sha256"])):
            stamp = file_stamp(path)
            if _sha_file(path) != digest or file_stamp(path) != stamp:
                raise ValueError("native Claude broker runtime changed")
            files.append((path, stamp))
    native, relay = _native(document, None, profile="B1")
    purpose_pins = {}
    for (_, purpose), pin in relay._grants.items():
        if purpose_pins.setdefault(purpose, pin) != pin:
            raise ValueError("conflicting keyring pins for the same native purpose")
    for purpose, pin in purpose_pins.items():
        trust_path = native._operator.trust_path(purpose)
        stamp = file_stamp(trust_path)
        relay._pin(purpose, pin)
        if file_stamp(trust_path) != stamp:
            raise ValueError("enrolled authority trust changed during startup")
        files.append((trust_path, stamp))
    state_directory = _path(document, "state_directory")
    if provider == "claude":
        # The writable native login mount must never expose serving state,
        # authority, ingress credentials or installed product files.
        protected = (ROOT, native_root, state_directory, *(path for path, _ in files))
        if any(path.is_relative_to(launch_context.home) for path in protected):
            raise ValueError("native Claude login directory contains protected deployment resources")
    admission = admit(scope, target, product, access, files=tuple(files),
                      now=now, listener_until=until, profile="B1", qualification_sha256=qualification_pin, remote=remote,
                      carrier_kind="api" if api else "native")
    auth = _AdmittedOAuth(auth, admission, clock) if remote else _AdmittedTransport(auth, admission, clock)
    if (state_directory / _FIXTURE_MARKER).exists():
        raise ValueError("fixture state cannot serve production jobs")
    state = LocalState(state_directory, governed_jobs=True)
    jobs = NativeJobs(state, max_concurrent=settings["max_concurrent"], clock=clock)
    operator = document["enrollment"]
    allowed = _GOVERNED_OPERATIONS | {"apply_authority", "accept", "release"}
    capabilities = PROFILE_REQUIREMENTS["B1"].union(*(OPERATIONS[name].capabilities for name in allowed))
    carrier_kind = "api" if api else "native"
    carrier_facts = {"kind": carrier_kind, "configuration": "configured", "assignment": None}
    accounting = None
    if api:
        capabilities = capabilities | {"api-dispatch"}
        configured_accounting = _api_accounting_settings(settings["accounting"])
        carrier_facts["accounting"] = "reserved" if configured_accounting is not None else "operational-only"
        if configured_accounting is not None:
            from carrier.api_accounting import ApiAccounting
            from carrier.ledger import Ledger

            policy, prices = configured_accounting
            if policy.document()["tenant"] != operator["tenant"]:
                raise ValueError("API accounting policy differs from the enrolled tenant")
            capabilities = capabilities | {"budget-readiness"}
            accounting = ApiAccounting(Ledger(state_directory, clock=clock), policy, prices)
    assurance = {"schema_version": "jai-web-context/1", "scope": scope, "disposition": "active",
                 "design_profiles": ["B1"], "configured_profiles": ["B1"], "actor": None,
                 "policy": {"allowed": False, "guard": "not-required", "digest": scope["policy"]},
                 "carrier": carrier_facts,
                 "capability_state": dict.fromkeys(capabilities, _AVAILABLE), "evidence": [],
                 "native_request_sha256": None, "authority": None, "endorsements": [], "budget": None,
                 "draft_enabled": False, "api_enabled": api}
    validate("context", assurance)
    session_cache = local()

    def session_for(binding):
        enrollment = native.binding(binding.tenant, binding.caller, binding.engagement)
        if enrollment is None or binding.project != enrollment.native_id:
            raise JobError("NOT_FOUND")
        return open_session(enrollment)

    def open_session(enrollment):
        # Reuse a verified warm journal in each bounded service worker. Mutable
        # native broker run objects remain local while SQLite and Fabric locks
        # coordinate all service workers.
        if not hasattr(session_cache, "sessions"):
            session_cache.sessions = {}
        session = session_cache.sessions.get(enrollment.engagement)
        if session is None:
            locator = native._root / (enrollment.native_id + ".session.json")
            session = LayeredSession.open(locator)
            if (session.store.path != native._root / enrollment.relative_ledger
                    or session.store.engagement != enrollment.native_id
                    or not session.single_member):
                raise ValueError("native session differs from its enrolled journal")
            session.enable_worker_content()
            session_cache.sessions[enrollment.engagement] = session
        return session

    def permitted(operation, binding):
        enrollment = native.binding(binding.tenant, binding.caller, binding.engagement)
        return (enrollment is not None and binding.project == enrollment.native_id and operation in _GOVERNED_OPERATIONS
                and admission.current(clock()))

    def request_for(binding, operation, launch_pin):
        return {"schema_version": "jai-web-request/1", "id": binding.job, "mode": "live",
                "profile": "B1", "operation": operation, "purpose": OPERATIONS[operation].purpose,
                "tenant": binding.tenant, "engagement": binding.engagement, "object": binding.object,
                "revision": binding.revision, "payload_sha256": launch_pin, "origin": "ordinary",
                "carrier": carrier_kind, "command": None, "opt_in": True}

    def facts(assignment, authorized):
        return assurance | {"carrier": assurance["carrier"] | {"assignment": assignment},
                            "policy": assurance["policy"] | {"allowed": authorized}}

    def assurance_for(binding, request):
        return facts(binding.object, permitted(request["operation"], binding)) | {
            "actor": {key: request[key] for key in ("tenant", "engagement", "object", "revision")} | {
                "subject": binding.caller, "kind": "operator", "authenticated": True,
                "operations": sorted(_GOVERNED_OPERATIONS),
                "scopes": sorted({OPERATIONS[name].scope for name in _GOVERNED_OPERATIONS})}}

    execution = NativeExecution(jobs, inventory=inventory, launch_context=launch_context, session_for=session_for,
                                max_tokens=settings["max_tokens"], max_reworks=settings["max_reworks"],
                                authorize_job=permitted, request_for=request_for, assurance_for=assurance_for,
                                clock=clock, limits=limits, workflow_admission=admission, execution_provider=provider,
                                api_accounting=accounting)

    def context(principal, target):
        if target.engagement == "catalog":
            return facts(None, target.operation in _GOVERNED_OPERATIONS)
        enrollment = native.binding(principal.tenant, principal.subject, target.engagement)
        if enrollment is None or target.operation not in allowed:
            return facts(None, False)
        if target.operation in {"jai_dispatch", "jai_job_status", "jai_cancel_job"}:
            try:
                job = jobs.enrolled(principal.tenant, principal.subject, target.engagement, target.object_id)
            except JobError:
                return facts(None, False)
            return facts(job.binding.object, job.binding.revision == target.revision)
        return facts(None, True)

    if job_action is not None:
        operation, engagement, identifier, deadline = job_action
        enrollment = native.binding(operator["tenant"], operator["subject"], engagement)
        if enrollment is None:
            raise ValueError("unknown enrolled engagement")
        if operation == "enroll":
            if deadline > min(until, clock() + settings["max_turn_seconds"]):
                raise ValueError("job deadline exceeds current deployment allowance")
            job = execution.enroll(open_session(enrollment), identifier, tenant=enrollment.tenant,
                                   caller=enrollment.subject, engagement=engagement,
                                   project=enrollment.native_id, deadline=deadline)
        else:
            job = jobs.enrolled(enrollment.tenant, enrollment.subject, engagement, identifier)
            job = execution.reconcile(job.binding)
        return None, {"job_id": job.binding.job, "revision": job.binding.revision,
                      "state": job.envelope["state"], "reconciliation_required": job.envelope["reconcile_required"]}

    service = ToolService(state, raw, manifest, catalogue=catalogue, source_sha256=scope["source"],
                          authenticator=auth, profile_for=lambda _principal: "B1", assurance_context=context,
                          native=native, receipt_relay=relay, clock=clock,
                          governed_execution=execution, governed_admission=admission)
    scopes = frozenset(OPERATIONS[name].scope for name in _GOVERNED_OPERATIONS)
    app = (create_app(deployment, auth, service, resource_scopes=scopes, allow_governed=True)
           if remote else create_app(deployment, auth, service))
    if not remote and document["tunnel"].get("discard_x_forwarded"):
        app = _discard_forwarding_on_verified_hop(app, auth.transport_proof())
    listener = _server(app, deployment, protocol, tls, certificate)
    listener.config.loop = "asyncio"
    return listener, scope


def _remote_client(scope):
    from adapters.remote import remote_connection_metadata

    if type(scope) is not dict:
        raise ValueError("invalid remote MCP client scope")
    return remote_connection_metadata(scope.get("host"), scope.get("surface"))


def _remote_operations(document):
    profile = document["profile"]
    if profile == "B-read" and document["native"] is None:
        return _READS
    if profile == "B0":
        return _OPERATIONS if document["native"] is None else _OPERATIONS | {"jai_submit_receipt"}
    raise ValueError("unsupported remote capability profile or native enrollment")


def _remote_product_scope(document, runtime_sha256, operations):
    scope = document["scope"]
    tools = (ir._sha(ir.encode(governed_tool_contracts())) if document["profile"] == "B1"
             else _remote_tool_schema_digest(operations))
    return {"kind": "PRODUCT", "profile": document["profile"], "host": scope["host"],
            "surface": scope["surface"], "auth_mode": OAUTH, "source_sha256": scope["source"],
            "runtime_sha256": runtime_sha256, "tool_schema_sha256": tools,
            "policy_sha256": scope["policy"]}


def _scoped_context(document, boundary, product_runtime, operations):
    supplied_scope, profile = document["scope"], document["profile"]
    instance_runtime = sha256(ir.encode({"product_runtime_sha256": product_runtime,
                                         "native_enrollment": document["native"]})).hexdigest()
    if (supplied_scope.get("deployment_authentication") not in (None, boundary)
            or supplied_scope.get("runtime") not in (None, instance_runtime)):
        raise ValueError("deployment scope does not match the exact MCP listener")
    scope = supplied_scope | {"deployment_authentication": boundary, "runtime": instance_runtime}
    allowed = operations | (_EFFECT if document["native"] is not None else frozenset())
    capabilities = PROFILE_REQUIREMENTS[profile].union(*(OPERATIONS[name].capabilities for name in allowed))
    assurance = {
        "schema_version": "jai-web-context/1", "scope": scope, "disposition": "active",
        "design_profiles": [profile], "configured_profiles": [profile], "actor": None,
        "policy": {"allowed": False, "guard": "not-required", "digest": scope["policy"]},
        "carrier": {"kind": "none", "configuration": "not-configured", "assignment": None},
        "capability_state": dict.fromkeys(capabilities, _AVAILABLE), "evidence": [], "native_request_sha256": None,
        "authority": None, "endorsements": [], "budget": None, "draft_enabled": False, "api_enabled": False,
    }
    validate("context", assurance)
    return scope, assurance, allowed


def _scoped_inputs(document, scope, files, runtime):
    directory = _path(document, "ir_directory")
    ir_path, manifest_path = directory / "canonical-ir.json", directory / "ir-manifest.json"
    catalogue_path = _path(document, "catalogue_directory")
    raw = _pinned_bytes(ir_path, _MAX_IR_BYTES, files)
    manifest = _pinned_bytes(manifest_path, _MAX_IR_MANIFEST_BYTES, files)
    files.extend((path, file_stamp(path)) for path in
                 (catalogue_path / "manifest.json", catalogue_path / "index.json"))
    catalogue = Catalogue(catalogue_path, scope["artifact"])
    inventory = ir.load(raw, manifest)
    if (catalogue.manifest["source_sha256"], catalogue.manifest["ir_sha256"], catalogue.manifest["policy_sha256"],
            inventory["package"]["source_sha256"], inventory["sources"][".ai/runtime/policy.json"]["sha256"]) != (
                scope["source"], sha256(raw).hexdigest(), scope["policy"], scope["source"], scope["policy"]):
        raise ValueError("MCP catalogue lineage differs from its approval scope")
    state_directory = _path(document, "state_directory")
    if (state_directory.resolve() != state_directory or (state_directory / _FIXTURE_MARKER).exists()):
        raise ValueError("MCP listener needs a canonical managed state directory")
    native, relay = _native(document, None)
    if native is not None:
        from operator_actions import openssl_executable

        verifier = Path(openssl_executable())
        stamp = file_stamp(verifier)
        if _sha_file(verifier) != runtime["native_verifier_sha256"]:
            raise ValueError("installed native verifier changed")
        files.append((verifier, stamp))
    return raw, manifest, catalogue, state_directory, native, relay


def _scoped_service(inputs, scope, assurance, allowed, profile, auth, admission, clock, until):
    raw, manifest, catalogue, state_directory, native, relay = inputs

    def context(_principal, target):
        return assurance | {"policy": assurance["policy"] | {
            "allowed": target.operation in allowed and clock() < until}}

    return ToolService(LocalState(state_directory), raw, manifest, catalogue=catalogue, source_sha256=scope["source"],
                          authenticator=auth, profile_for=lambda _principal: profile, assurance_context=context,
                          native=native, receipt_relay=relay, clock=clock, workflow_admission=admission)


def _build_remote(config_path, config_raw, document, secret_path, *, clock, approved_edge, admission_scope):
    """Prepare one separately admitted OAuth connection over the existing MCP listener."""
    from scoped_qualification import validate_remote_product

    fields = (_FIELDS - {"fixture_manifest", "evidence"}) | {
        "profile", "connection", "product_receipt", "secret_until", "idp_ca",
    }
    if (set(document) != fields or document["profile"] not in ("B-read", "B0")
            or os.getuid() == 0 or os.geteuid() == 0 or secret_path is None):
        raise ValueError("invalid remote MCP configuration")
    profile, connection, supplied_scope = document["profile"], document["connection"], document["scope"]
    client = _remote_client(supplied_scope)
    if (type(connection) is not dict or set(connection) != {"id", "access_boundary_sha256"}
            or not _identifier(connection["id"]) or type(connection["access_boundary_sha256"]) is not str
            or not _DIGEST.fullmatch(connection["access_boundary_sha256"])
            or any(supplied_scope.get(field) in _PLAN_UNKNOWN for field in ("plan", "workspace"))
            or supplied_scope.get("carrier") is not None):
        raise ValueError("invalid remote MCP connection identity")
    deployment = Deployment.from_json(ir.encode(document["deployment"]))
    resource = urlsplit(deployment.resource)
    resource_path = _READ_RESOURCE_PATH if profile == "B-read" else _WORKFLOW_RESOURCE_PATH
    if (deployment.auth_mode != OAUTH or resource.path != resource_path
            or deployment.exposure not in ("loopback", "https-proxy")
            or client["requires_remote_https"] and (deployment.exposure != "https-proxy" or resource.port is not None)):
        raise ValueError("remote MCP resource or capability profile mismatch")
    now, until = clock(), document["listener_until"]
    if type(until) is not int or not now < until <= now + 86_400:
        raise ValueError("invalid listener window")

    operations = _remote_operations(document)
    scopes = frozenset(OPERATIONS[name].scope for name in operations)
    files = []
    if _pinned_bytes(config_path, 262_144, files) != config_raw:
        raise ValueError("remote configuration changed during startup")
    monitored = [_path(document, key) for key in ("tls_certificate", "tls_key")]
    monitored.append(secret_path.absolute())
    if document["idp_ca"] is not None:
        monitored.append(_path(document, "idp_ca"))
    files.extend((path, file_stamp(path)) for path in monitored)
    auth, protocol, boundary, tls, certificate = _transport(
        document | {"probe_until": until}, deployment, secret_path, clock=clock,
        approved_edge=approved_edge, profile=profile, operations=operations, bound_oauth=True)
    binding = {"schema_version": "jai-web-remote-mcp-binding/1", "client": client,
               "connection": connection, "resource": deployment.resource, "profile": profile,
               "enrollment": document["enrollment"], "operations": sorted(operations),
               "authentication": boundary}
    binding_sha = sha256(ir.encode(binding)).hexdigest()
    boundary = boundary | {"boundary_sha256": binding_sha}

    runtime = product_runtime_manifest(profile=profile, remote=True)
    product_runtime = sha256(ir.encode(runtime)).hexdigest()
    scope, assurance, allowed = _scoped_context(document, boundary, product_runtime, operations)
    product_scope = _remote_product_scope(document, product_runtime, operations)
    product_record = ir._decode(_pinned_bytes(_path(document, "product_receipt"), 16_384, files))
    product = validate_remote_product(product_record, product_scope)
    if scope["fixture"] != product_record["witnesses"]["local_delta"]:
        raise ValueError("deployment does not identify accepted local product evidence")

    inputs = _scoped_inputs(document, scope, files, runtime)
    access = connection["access_boundary_sha256"]
    target = deployment_digest(scope, config_sha256=sha256(config_raw).hexdigest(),
                               product_sha256=product, binding_sha256=binding_sha)
    if admission_scope:
        return None, {"profile": profile, "deployment_sha256": target, "product_sha256": product,
                      "access_boundary_sha256": access, "service_uid": os.geteuid(),
                      "deployment_authentication": boundary, "runtime_sha256": product_runtime}
    admission = admit(scope, target, product, access, files=tuple(files), now=now,
                      listener_until=until, profile=profile, remote=True)
    auth = _AdmittedOAuth(auth, admission, clock)

    service = _scoped_service(inputs, scope, assurance, allowed, profile, auth, admission, clock, until)
    listener = _server(create_app(deployment, auth, service, resource_scopes=scopes), deployment, protocol, tls, certificate)
    listener.config.loop = "asyncio"
    return listener, scope


def _build(config_path, secret_path, *, clock, approved_edge, qualification_fixture=False,
           admission_scope=False, job_action=None, provider_secret_path=None):
    files = []
    config_raw = _private_bytes(config_path, 262_144)
    document = json.loads(config_raw, object_pairs_hook=_pairs, parse_constant=_invalid_constant)
    if type(document) is not dict or type(document.get("scope")) is not dict:
        raise ValueError("invalid workflow configuration")
    if provider_secret_path is not None and document.get("schema_version") not in ("jai-web-governed-workflow/1", _GOVERNED_REMOTE_SCHEMA):
        raise ValueError("API credentials require the governed execution service")
    if document.get("schema_version") == _REMOTE_SCHEMA:
        if qualification_fixture or job_action is not None:
            raise ValueError("remote MCP deployment requires separate admission")
        return _build_remote(config_path, config_raw, document, secret_path, clock=clock,
                             approved_edge=approved_edge, admission_scope=admission_scope)
    if not _FIELDS <= document.keys():
        raise ValueError("invalid workflow configuration")
    if document["schema_version"] in ("jai-web-governed-workflow/1", _GOVERNED_REMOTE_SCHEMA):
        if qualification_fixture:
            raise ValueError("governed activation requires separate deployment admission")
        return _build_governed(config_path, config_raw, document, clock=clock,
                               admission_scope=admission_scope, job_action=job_action,
                               secret_path=secret_path, approved_edge=approved_edge,
                               provider_secret_path=provider_secret_path)
    if job_action is not None:
        raise ValueError("native job commands require the governed profile")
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
        raw = _pinned_bytes(ir_path, _MAX_IR_BYTES, files)
        manifest = _pinned_bytes(manifest_path, _MAX_IR_MANIFEST_BYTES, files)
        monitored = (catalogue_path / "manifest.json", catalogue_path / "index.json")
        files.extend((path, file_stamp(path)) for path in monitored)
    else:
        raw = _read(directory, ir_path.name, _MAX_IR_BYTES)
        manifest = _read(directory, manifest_path.name, _MAX_IR_MANIFEST_BYTES)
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
    parser.add_argument("command", choices=("doctor", "serve", "admission-scope", "runtime-manifest", "product-scope",
                                             "enroll", "reconcile"))
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--introspection-secret-file", type=Path)
    parser.add_argument("--provider-api-secret-file", type=Path)
    parser.add_argument("--approved-edge", action="store_true")
    parser.add_argument("--qualification-fixture", action="store_true")
    parser.add_argument("--engagement-id")
    parser.add_argument("--invocation")
    parser.add_argument("--job-id")
    parser.add_argument("--deadline", type=int)
    args = parser.parse_args(argv)
    job_action = None
    if args.command == "enroll":
        if not args.engagement_id or not args.invocation or args.deadline is None or args.job_id is not None:
            parser.error("enroll requires engagement, invocation and original deadline")
        job_action = ("enroll", args.engagement_id, args.invocation, args.deadline)
    elif args.command == "reconcile":
        if not args.engagement_id or not args.job_id or args.invocation is not None or args.deadline is not None:
            parser.error("reconcile requires engagement and job ID")
        job_action = ("reconcile", args.engagement_id, args.job_id, None)
    elif any(value is not None for value in (args.engagement_id, args.invocation, args.job_id, args.deadline)):
        parser.error("job arguments require enroll or reconcile")
    try:
        if args.command in ("runtime-manifest", "product-scope"):
            document = ir._decode(_private_bytes(args.config.absolute(), 262_144))
            profiles = {"jai-web-persistent-workflow/2": "B0", "jai-web-governed-workflow/1": "B1"}
            if document["schema_version"] == _REMOTE_SCHEMA:
                _remote_client(document["scope"])
                operations = _remote_operations(document)
                runtime = product_runtime_manifest(profile=document["profile"], remote=True)
                result = (_remote_product_scope(document, sha256(ir.encode(runtime)).hexdigest(), operations)
                          if args.command == "product-scope" else runtime)
            elif document["schema_version"] == _GOVERNED_REMOTE_SCHEMA:
                _remote_client(document["scope"])
                runtime = product_runtime_manifest(profile="B1")
                result = (_remote_product_scope(document | {"profile": "B1"}, ir._sha(ir.encode(runtime)),
                                                _GOVERNED_OPERATIONS)
                          if args.command == "product-scope" else runtime)
            else:
                if args.command != "runtime-manifest":
                    raise ValueError("product-scope is for the remote MCP listener")
                result = product_runtime_manifest(profile=profiles[document["schema_version"]])
            print(ir.encode(result).decode().rstrip(), flush=True)
            return 0
        listener, scope = _build(args.config.absolute(), args.introspection_secret_file, clock=clock,
                                 approved_edge=args.approved_edge, qualification_fixture=args.qualification_fixture,
                                 admission_scope=args.command == "admission-scope", job_action=job_action,
                                 provider_secret_path=args.provider_api_secret_file)
    except (ImportError, OSError, ValueError, TypeError, KeyError, RecursionError, sqlite3.Error):
        print("PERSISTENT_WORKFLOW_STARTUP_REFUSED", flush=True)
        return 2
    if args.command == "admission-scope" or job_action is not None:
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
