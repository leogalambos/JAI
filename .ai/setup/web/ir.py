# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Portable reader and validator for the versioned canonical build inventory."""

from __future__ import annotations

import hashlib
import json
from pathlib import PurePosixPath
import re
import unicodedata

VERSION = "jai-web-build-ir/1"
MANIFEST_VERSION = "jai-web-build-ir-manifest/1"
GENERATOR = "1.0.0"
KINDS = frozenset({
    "agent", "artifact-contract", "category", "command", "policy", "role",
    "runtime-contract", "schema", "selection-contract", "skill", "workflow",
})
EXPORT = frozenset({"candidate", "native-only", "reference-only", "upstream-notice"})
_HASH = re.compile(r"[0-9a-f]{64}")
_ID = re.compile(r"[a-z0-9][a-z0-9_.:/-]*")
_DEVICES = {"CON", "PRN", "AUX", "NUL"} | {
    f"{device}{digit}" for device in ("COM", "LPT") for digit in "123456789¹²³"
}
_PRIVATE_NAMES = {
    ".git", ".fabric", ".findings", ".claude", ".codex", ".ssh", ".aws", ".gnupg",
    ".secrets", "inbox", "out", "dist", "build", "auth.json", "credentials",
    "credentials.json", "id_rsa", "id_ed25519", ".npmrc", ".pypirc", ".netrc",
    "settings-security.xml", ".claude.json", "install-state.json", "ledger.jsonl",
}
_PRIVATE_TEXT = re.compile(
    r"(?m)^[ \t]*-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----[ \t]*$"
    r"|\b(?:sk-proj-|ghp_|github_pat_)[a-zA-Z0-9_-]{20,}|\bAKIA[A-Z0-9]{16}\b"
)


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def encode(value):
    """Serialize a JSON value to sorted, compact UTF-8 bytes with one final LF.

    Args:
        value: JSON-compatible value with finite numbers.
    Returns:
        Exact bytes used for IR, manifest and structured digest domains.
    Raises:
        TypeError, ValueError: The value is not canonically encodable.
    """
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
            + "\n").encode("utf-8")


def _decode(raw):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ValueError(f"duplicate JSON key {key!r}")
            result[key] = value
        return result

    def constant(token):
        raise ValueError(f"invalid JSON number {token}")

    return json.loads(raw.decode("utf-8"), object_pairs_hook=pairs, parse_constant=constant)


def _path(value):
    if not isinstance(value, str) or not value:
        raise ValueError("expected a relative resource path")
    path = PurePosixPath(value)
    if (path.is_absolute() or path.as_posix() != value
            or any(c in value for c in '\\:<>\"|?*')
            or any(ord(c) < 32 or ord(c) == 127 for c in value)):
        raise ValueError(f"unsafe resource path {value!r}")
    if value.startswith(".ai/runtime/trust/"):
        raise ValueError(f"private runtime trust path {value!r}")
    for part in value.split("/"):
        lower = part.casefold()
        if (part in {"", ".", ".."} or part.rstrip(" .") != part
                or part.split(".")[0].upper() in _DEVICES or lower in _PRIVATE_NAMES
                or lower.startswith(".env") or lower.endswith(
                    (".pem", ".key", ".p12", ".pfx", ".jsonl", ".zip", ".log"))):
            raise ValueError(f"unsafe or private resource path {value!r}")
    return value


def _text(value):
    if not isinstance(value, str) or "\x00" in value or _PRIVATE_TEXT.search(value):
        raise ValueError("invalid or credential-shaped resource content")
    return value


def _keys(value, names):
    if not isinstance(value, dict) or set(value) != set(names.split()):
        raise ValueError(f"expected exactly these JSON properties: {names}")


def _identifier(value):
    if not isinstance(value, str) or not _ID.fullmatch(value):
        raise ValueError(f"invalid typed identity {value!r}")


def _digest(value):
    if not isinstance(value, str) or not _HASH.fullmatch(value):
        raise ValueError("invalid SHA-256 digest")


def _unique(values):
    if not isinstance(values, list) or not all(isinstance(item, str) for item in values):
        raise ValueError("expected a list of string identities")
    if values != sorted(set(values)):
        raise ValueError("duplicate or unordered identities")


def _paths(registry):
    if not isinstance(registry, dict) or not registry:
        raise ValueError("empty or malformed path registry")
    folded = set()
    for path in registry:
        key = unicodedata.normalize("NFC", _path(path)).casefold()
        if key in folded:
            raise ValueError(f"duplicate portable path {path!r}")
        folded.add(key)


def _member(value, registry):
    if not isinstance(value, str) or value not in registry:
        raise ValueError(f"unresolved resource or identity {value!r}")


def _license(value, licenses):
    _member(value.get("license"), licenses)
    if value.get("export") not in EXPORT:
        raise ValueError("invalid or missing export decision")
    if (value["license"] != "BSD-4-Clause" and value["export"] == "candidate"):
        raise ValueError("candidate with unresolved upstream distribution restrictions")


def _source_paths(paths, sources):
    _unique(paths)
    if not paths:
        raise ValueError("empty source lineage")
    for path in paths:
        _member(path, sources)


def _validate_sources(ir):
    sources, resources, licenses = ir["sources"], ir["resources"], ir["licenses"]
    _paths(sources)
    _paths(resources)
    if not isinstance(licenses, dict) or set(licenses) != {"BSD-4-Clause", "MIT"}:
        raise ValueError("missing or unsupported license attribution")
    for license_id, notices in licenses.items():
        _source_paths(notices, sources)
        if any(sources[path].get("license") != license_id for path in notices):
            raise ValueError("license notice and source attribution disagree")
    for row in sources.values():
        _keys(row, "sha256 bytes license export")
        _digest(row["sha256"])
        _license(row, licenses)
        if type(row["bytes"]) is not int or row["bytes"] < 0:
            raise ValueError("invalid source byte count")
    for path, row in resources.items():
        _keys(row, "origin source_paths sha256 bytes content license export")
        _source_paths(row["source_paths"], sources)
        _digest(row["sha256"])
        _license(row, licenses)
        if {sources[p]["license"] for p in row["source_paths"]} != {row["license"]}:
            raise ValueError("conflicting resource provenance licenses")
        if type(row["bytes"]) is not int or row["bytes"] < 0:
            raise ValueError("invalid resource byte count")
        if row["origin"] == "source":
            if row["source_paths"] != [path] or any(
                row[key] != sources[path][key] for key in ("sha256", "bytes", "license", "export")
            ):
                raise ValueError("source resource provenance mismatch")
        elif row["origin"] != "derived" or row["content"] is None:
            raise ValueError("invalid derived resource provenance")
        if row["content"] is not None:
            raw = _text(row["content"]).encode("utf-8")
            if len(raw) != row["bytes"] or _sha(raw) != row["sha256"]:
                raise ValueError("resource byte digest mismatch")
        elif row["export"] == "candidate":
            raise ValueError("candidate resource lacks exact content")


def _target(target, registry, *, endpoint=False):
    _keys(target, "kind id")
    kind, identifier = target["kind"], target["id"]
    _identifier(identifier)
    if kind in {"role", "agent"}:
        _member(identifier, registry[kind])
    elif kind == "dynamic-specialist":
        if identifier != "owning-specialist":
            raise ValueError("unsupported dynamic specialist selector")
    elif kind == "external-human":
        if identifier != "named-authority":
            raise ValueError("unsupported external human target")
    elif kind != "engagement-binding" or not endpoint:
        raise ValueError(f"invalid typed workflow target {kind!r}")


def _endpoint(value, records):
    if value is None:
        return None
    if not isinstance(value, str):
        raise ValueError("invalid workflow endpoint")
    prefix, _, local = value.partition(":")
    if prefix == "agent" and local in records["agent"]:
        return {"kind": "agent", "id": local}
    if prefix == "engagement" and local:
        return {"kind": "engagement-binding", "id": local}
    if value in records["role"]:
        return {"kind": "role", "id": value}
    raise ValueError(f"unresolved variant endpoint {value!r}")


def _workflow(workflow, registry):
    steps = workflow["steps"]
    if not isinstance(steps, list) or not steps:
        raise ValueError("workflow has no ordered steps")
    for number, step in enumerate(steps, 1):
        if type(step["step"]) is not int or step["step"] != number:
            raise ValueError("duplicate or unordered workflow steps")
        target = step["target"]
        _target(target, registry)
        skill, operator = step["skill"], step["operator_agent"]
        if skill == "external":
            expected = ("external-human", "human", "advise")
        elif skill == "dynamic":
            expected = ("dynamic-specialist", "role-author", "author")
        elif skill == "agent":
            expected = ("agent", step["slug"], step["tool_tier"])
        else:
            expected = ("role", operator, step["tool_tier"])
        if (target["kind"], operator, step["tool_tier"]) != expected or target["id"] != step["slug"]:
            raise ValueError("workflow target disagrees with canonical step")
        if skill not in {"external", "dynamic", "agent"}:
            if registry["role"][target["id"]]["data"]["native"]["skill"] != skill:
                raise ValueError("workflow target skill mismatch")
        if expected[0] != "external-human":
            _member(operator, registry["agent"])
        if not isinstance(step["acceptance"], dict) or not isinstance(step["handoff_content_contract"], dict):
            raise ValueError("workflow step lacks an acceptance contract")
        acceptance = step["acceptance"]
        if (acceptance["handoff_id"] != f'{workflow["key"]}:{number}'
                or acceptance["handoff_content_contract"] != step["handoff_content_contract"]
                or acceptance["variant_bindings"] != step["variant_bindings"]
                or acceptance["acceptance_criterion"] != step["gate"]):
            raise ValueError("workflow step and registered acceptance disagree")
        for contract in acceptance["contract_ids"]:
            _member(contract, registry["artifact-contract"])
        for variant in step["variant_bindings"].values():
            for contract in variant["contract_ids"]:
                _member(contract, registry["artifact-contract"])
            next_step = variant["next_step"]
            if next_step is not None and (type(next_step) is not int or not 1 <= next_step <= len(steps)):
                raise ValueError("missing workflow continuation")
        expected_variants = {
            name: {end: _endpoint(value.get(end), registry) for end in ("producer_role", "receiving_role")}
            for name, value in step["variant_bindings"].items()
        }
        if expected_variants != step["variant_targets"]:
            raise ValueError("variant targets disagree with the canonical bindings")
        for variant in step["variant_targets"].values():
            for target in variant.values():
                if target is not None:
                    _target(target, registry, endpoint=True)


def _role(identifier, record, registry, resources):
    data = record["data"]
    native, lineage = data["native"], data["lineage"]
    _member(native["skill"], registry["skill"])
    _member(native["operator_agent"], registry["agent"])
    _member(data["category_id"], registry["category"])
    _digest(data["native_instruction_sha256"])
    if native["slug"] != identifier or not record["reference"]:
        raise ValueError("role identity or instruction missing")
    if record["reference"] != ".ai/" + native["path"] or lineage["projection_path"] != native["path"]:
        raise ValueError("role instruction path mismatch")
    resource = resources[record["reference"]]
    if lineage["instruction_sha256"] != resource["sha256"]:
        raise ValueError("role instruction lineage digest mismatch")
    if (lineage["source_root"] + "/" + lineage["source_path"] not in record["source_paths"]
            or lineage["professional_parent"] != (lineage["ancestry"][-1] if lineage["ancestry"] else None)):
        raise ValueError("role parent or root provenance mismatch")
    for ancestor in lineage["ancestry"]:
        _member(ancestor, registry["role"])
    if (lineage["professional_parent"] and
            registry["role"][lineage["professional_parent"]]["data"]["lineage"]["ancestry"] != lineage["ancestry"][:-1]):
        raise ValueError("invalid or cyclic role ancestry")
    for cid in data["artifact_contract_ids"]:
        _member(cid, registry["artifact-contract"])
    raw = resource["content"].encode("utf-8")
    for section in [data["scope"], data["activation"], *lineage.get("context_sections", [])]:
        start, end = section["start"], section["end"]
        if (type(start) is not int or type(end) is not int or not 0 <= start < end <= len(raw)
                or _sha(raw[start:end]) != section["sha256"]):
            raise ValueError("invalid role scope or knowledge section digest")


def _validate_records(ir):
    registry = ir["records"]
    if not isinstance(registry, dict) or set(registry) != KINDS:
        raise ValueError("invalid typed registry namespaces")
    for kind, entries in registry.items():
        if not isinstance(entries, dict):
            raise ValueError("invalid typed registry")
        for identifier, record in entries.items():
            _identifier(identifier)
            _keys(record, "source_paths reference resources export data data_sha256")
            _source_paths(record["source_paths"], ir["sources"])
            _unique(record["resources"])
            for resource in record["resources"]:
                _member(resource, ir["resources"])
            if record["reference"] is not None:
                _member(record["reference"], record["resources"])
            if record["export"] not in EXPORT or not isinstance(record["data"], dict):
                raise ValueError("invalid record export or data")
            if _sha(encode(record["data"])) != record["data_sha256"]:
                raise ValueError("record data digest mismatch")
    for identifier, record in registry["role"].items():
        _role(identifier, record, registry, ir["resources"])
        lineage = record["data"]["lineage"]
        if ir["sources"][lineage["source_root"] + "/" + lineage["source_path"]]["sha256"] != lineage["source_sha256"]:
            raise ValueError("role authoritative source digest mismatch")
    for identifier, record in registry["workflow"].items():
        if record["data"]["key"] != identifier:
            raise ValueError("workflow identity mismatch")
        _workflow(record["data"], registry)
    for identifier, record in registry["artifact-contract"].items():
        if record["data"]["id"] != identifier:
            raise ValueError("artifact contract identity mismatch")
        _member(record["data"]["role_slug"], registry["role"])
    index = registry["selection-contract"].get("by-role-slug")
    if not index or index["data"]["instruction_sha256_by_role"] != {
        slug: record["data"]["lineage"]["instruction_sha256"] for slug, record in registry["role"].items()
    }:
        raise ValueError("role digest index disagrees with effective references")
    indexed = []
    for identifier, record in registry["category"].items():
        members = record["data"]["roles"]
        if not isinstance(members, list) or not members or len(members) != len(set(members)):
            raise ValueError("invalid or duplicate category members")
        for slug in members:
            _member(slug, registry["role"])
            if registry["role"][slug]["data"]["category_id"] != identifier:
                raise ValueError("category index disagrees with role")
        indexed.extend(members)
    if set(indexed) != registry["role"].keys():
        raise ValueError("category index does not cover the effective catalogue")
    for kind in ("role", "workflow", "skill", "category", "command"):
        if not registry[kind]:
            raise ValueError(f"missing canonical {kind} registry")


def validate(ir):
    """Validate a decoded v1 inventory without Git or build dependencies.

    Args:
        ir: Decoded JSON inventory.
    Returns:
        The validated inventory.
    Raises:
        ValueError: Invalid version, record shape, identity, provenance or digest.
    """
    try:
        _keys(ir, "schema_version generator_version package sources licenses resources records")
        if ir["schema_version"] != VERSION or ir["generator_version"] != GENERATOR:
            raise ValueError("unsupported inventory version")
        package = ir["package"]
        _keys(package, "release revision state source_sha256")
        if not isinstance(package["release"], str) or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", package["release"]):
            raise ValueError("invalid product release")
        revision = package["revision"]
        if revision is None:
            if package["state"] != "unversioned":
                raise ValueError("missing source revision")
        elif not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", revision) or package["state"] not in {"clean", "dirty"}:
            raise ValueError("invalid source revision or state")
        _validate_sources(ir)
        if _sha(encode(ir["sources"])) != package["source_sha256"]:
            raise ValueError("source manifest digest mismatch")
        _validate_records(ir)
        return ir
    except (AttributeError, KeyError, TypeError, UnicodeError, RecursionError) as error:
        raise ValueError("malformed canonical inventory") from error


def load(raw, manifest):
    """Verify exact artifact bytes and return a validated v1 inventory.

    Args:
        raw: Inventory UTF-8 bytes.
        manifest: Separate UTF-8 digest envelope bytes.
    Returns:
        Decoded validated inventory. Authenticity depends on trusted digest delivery.
    Raises:
        ValueError: Malformed, noncanonical, incompatible or inconsistent artifacts.
    """
    envelope = _decode(manifest)
    _keys(envelope, "schema_version ir_sha256 source_sha256")
    if (envelope["schema_version"] != MANIFEST_VERSION or envelope["ir_sha256"] != _sha(raw)
            or encode(envelope) != manifest):
        raise ValueError("invalid inventory digest envelope")
    ir = validate(_decode(raw))
    if encode(ir) != raw or ir["package"]["source_sha256"] != envelope["source_sha256"]:
        raise ValueError("noncanonical inventory or stale source digest")
    return ir


def lookup(ir, kind, identifier):
    """Resolve an exact typed identifier in a previously validated inventory.

    Args:
        ir: Inventory returned by load, validate or the build compiler.
        kind: Registry namespace.
        identifier: Exact stable ID in that namespace.
    Returns:
        Record with provenance and its resource, or None for a registry-only reference.
    Raises:
        KeyError: The kind or exact identity is unknown.
    """
    record = ir["records"][kind][identifier]
    path = record["reference"]
    return {"record": record, "resource": ir["resources"][path] if path is not None else None}
