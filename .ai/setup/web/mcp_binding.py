# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Prepare a private ChatGPT MCP mapping from a verified registration observation."""

from io import BytesIO
import os
from pathlib import Path
import re
import stat
from time import time
from zipfile import ZipFile

from adapters.chatgpt import ChatGPTMCPAdapter
from assurance.contracts import validate
from authentication.config import PRIVATE_TUNNEL
import ir
from mcp_b0.read_probe import _private_bytes


_CONNECTION = re.compile(r"plugin_asdk_app_[0-9a-f]{32}")
_DIGEST = re.compile(r"[0-9a-f]{64}")
_LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9 ._+()/:-]{0,79}")
_TARGET = {"host": "chatgpt", "surface": "work", "profile": "B-read"}
_PINS = frozenset({
    "artifact_sha256", "source_sha256", "workspace_sha256", "owner_sha256", "runtime_sha256",
    "policy_sha256", "catalogue_sha256", "state_sha256", "access_evidence_sha256",
})
_SCOPE_JOIN = _PINS | _TARGET.keys() | {
    "deployment_authentication", "plan", "workspace_type", "host_version",
}
_SCOPE = _SCOPE_JOIN | {"schema_version", "approved_from", "approved_until"}
_OBSERVATION = _SCOPE_JOIN | {
    "schema_version", "connection_id", "acquisition", "observed_at", "expires_at",
}


def prepare(package, observation, observation_sha256, *, deployment_scope, scope_sha256, runtime_manifest, now=None):
    """Prepare exact private file bytes from a current owner-verified registration.

    Args:
        package: PackageResult from successful canonical archive and sidecar validation.
        observation: Private JSON file with the exact current host and runtime evidence pins.
        observation_sha256: Trusted digest of the independently verified observation.
        deployment_scope: Private owner-approved scope from the current host and daemon doctor.
        scope_sha256: Trusted digest of the independently verified deployment scope.
        runtime_manifest: Private verified deployed runtime manifest file.
        now: UTC epoch seconds. Defaults to the system clock.
    Returns:
        Mapping of relative private output paths to bytes for the binding and plugin.
    Raises:
        ValueError, OSError: An input is malformed, stale, out of scope or unreadable.
    """
    raw = _private_bytes(observation, 16_384)
    if ir._sha(raw) != observation_sha256:
        raise ValueError("registration observation differs from its trusted digest")
    observed = ir._decode(raw)
    if type(observed) is not dict or observed.keys() != _OBSERVATION:
        raise ValueError("invalid registration observation fields")
    if (observed["schema_version"] != "jai-chatgpt-mcp-registration/1"
            or observed["acquisition"] != "chatgpt-registered-mcp-browser-url"
            or any(observed[key] != value for key, value in _TARGET.items())):
        raise ValueError("registration does not apply to ChatGPT Work B-read")
    if (not isinstance(observed["connection_id"], str) or not _CONNECTION.fullmatch(observed["connection_id"])
            or any(not isinstance(observed[key], str) or not _DIGEST.fullmatch(observed[key]) for key in _PINS)
            or any(observed[key] is not None and
                   (not isinstance(observed[key], str) or not _LABEL.fullmatch(observed[key]))
                   for key in ("plan", "workspace_type", "host_version"))):
        raise ValueError("malformed registration ID, evidence digest or host metadata")
    auth = validate("deployment_authentication", observed["deployment_authentication"])
    if auth["mode"] != PRIVATE_TUNNEL:
        raise ValueError("the registration uses a different deployment or authentication mode")
    now = int(time()) if now is None else now
    start, end = observed["observed_at"], observed["expires_at"]
    if any(type(value) is not int for value in (start, end, now)) or not 0 <= start <= now < end <= start + 86400:
        raise ValueError("registration observation is stale or outside its approved window")

    scope_bytes = _private_bytes(deployment_scope, 16_384)
    if ir._sha(scope_bytes) != scope_sha256:
        raise ValueError("deployment scope differs from its trusted digest")
    scope = ir._decode(scope_bytes)
    if (type(scope) is not dict or scope.keys() != _SCOPE
            or scope["schema_version"] != "jai-chatgpt-mcp-deployment-scope/1"
            or any(scope[key] != observed[key] for key in _SCOPE_JOIN)):
        raise ValueError("registration differs from the approved deployment scope")
    approved_from, approved_until = scope["approved_from"], scope["approved_until"]
    if (any(type(value) is not int for value in (approved_from, approved_until))
            or not 0 <= approved_from <= start < end <= approved_until <= approved_from + 86400):
        raise ValueError("registration is outside the approved deployment window")

    manifest = ir._decode(package.manifest)
    if (any(manifest.get(key) != value for key, value in _TARGET.items())
            or manifest["status"] != "PRODUCTION_CANDIDATE"
            or observed["artifact_sha256"] != package.sha256
            or observed["source_sha256"] != manifest["source_digest"]):
        raise ValueError("registration does not match the production package")

    # The caller supplies verified canonical ZIP bytes. Never extract untrusted ZIPs.
    with ZipFile(BytesIO(package.archive)) as z:
        files = {f"plugin/{name}": z.read(name) for name in z.namelist()}
    capability = ir._decode(files["plugin/" + ChatGPTMCPAdapter.capability_path])
    runtime_bytes = _private_bytes(runtime_manifest, 65_536)
    if ir._sha(runtime_bytes) != observed["runtime_sha256"] or observed["policy_sha256"] != capability["policy_sha256"]:
        raise ValueError("registration has a different runtime or policy")
    runtime = ir._decode(runtime_bytes)
    expected_runtime = capability["external_runtime"]
    for field, expected in (("source_files", expected_runtime["source_files"]),
                            ("distributions", expected_runtime["admitted_direct_versions"])):
        if (type(runtime) is not dict or type(runtime.get(field)) is not dict
                or any(runtime[field].get(key) != value for key, value in expected.items())):
            raise ValueError("deployed runtime does not match the packaged dependencies")
    provider = ir._decode(files["plugin/plugin.json"])
    provider["extensions"]["com.openai"]["apps"] = "./.app.json"
    files["plugin/plugin.json"] = ir.encode(provider)
    files["plugin/.app.json"] = ir.encode({"apps": {"jai-b-read": {"id": observed["connection_id"]}}})
    files["binding.json"] = ir.encode({
        "schema_version": "jai-chatgpt-mcp-binding/1",
        "qualification": "UNQUALIFIED", "registration": observed,
        "observation_sha256": observation_sha256, "scope_sha256": scope_sha256,
        "manifest_sha256": ir._sha(package.manifest),
        "envelope_sha256": ir._sha(package.envelope),
        "bound_plugin_files": {name: ir._sha(data) for name, data in files.items()},
    })
    return files


def _directories(files):
    return {parent.as_posix() for name in files for parent in Path(name).parents if parent != Path(".")}


def write_private(directory, files):
    """Create a fresh, owner-only binding directory without modifying the generic ZIP.

    Args:
        directory: Fresh output path below an operator-controlled parent.
        files: Exact file map from prepare, including the binding completion marker.
    Raises:
        OSError: Existing target or failed write. A partial write has no binding marker.
    """
    directory = Path(directory)
    directory.mkdir(mode=0o700)
    for name in sorted(_directories(files)):
        (directory / name).mkdir(mode=0o700)
    for name in (*sorted(files.keys() - {"binding.json"}), "binding.json"):
        fd = os.open(directory / name, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "wb") as stream:
            stream.write(files[name])


def verify_private(directory, files):
    """Compare the private layout and all file bytes with a freshly validated binding.

    Args:
        directory: Existing private output directory.
        files: File map from prepare using the current trusted observation and clock.
    Raises:
        ValueError, OSError: Unexpected, unsafe, missing or different file or directory.
    """
    directory = Path(directory)
    dirs = _directories(files)
    for name in (".", *sorted(dirs)):
        parent = directory / name
        info = parent.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError("private binding directory required")
        expected = {Path(path).name for path in dirs | files.keys() if Path(path).parent == Path(name)}
        if {path.name for path in parent.iterdir()} != expected:
            raise ValueError("unexpected private binding directory members")
    for name, expected in files.items():
        if _private_bytes(directory / name, len(expected)) != expected:
            raise ValueError("private binding differs from the current verified registration")
