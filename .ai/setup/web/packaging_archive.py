# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Build and validate deterministic offline packages from explicit byte plans."""

from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
import os
from pathlib import Path
import re
import stat
from tempfile import TemporaryDirectory
from types import MappingProxyType
from typing import Mapping, Protocol
import unicodedata
import zipfile

from assurance.contracts import capability_report, evaluate
from assurance.profiles import profile_matrix
import ir


_VERSION = "jai-web-archive/1"
_TIMESTAMP = (1980, 1, 1, 0, 0, 0)
_MODE = (stat.S_IFREG | 0o644) << 16
_IDENTIFIER = re.compile(r"[a-z0-9][a-z0-9-]{0,79}")
_QUALIFIED_ID = re.compile(r"[a-z0-9][a-z0-9_.-]{0,79}:[a-z0-9][a-z0-9_./-]{0,159}")
_PRIVATE = re.compile(
    r"(?im)\b(?:api[_-]?key|access[_-]?token|password|client[_-]?secret)\s*[:=]\s*['\"]?[^\s'\"<]{8,}"
    r"|\bBearer\s+[A-Za-z0-9_.-]{16,}"
    r"|(?:file://|(?<![\w/])/(?:home|Users|tmp|root|var|etc|mnt)/|\b[A-Z]:[\\/])"
)
_PRIVATE_SEGMENTS = frozenset({
    "trust", "secrets", "credentials", "ledger", "private", "restricted-standards", ".jai", ".agents",
})
_FORMAT = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.-]*(?:/[a-zA-Z0-9][a-zA-Z0-9_.-]*)?")
_NOTICES = {"BSD-4-Clause": "LICENSE", "MIT": "LICENSE-MIT.txt"}
_OMISSIONS = ("live-qualification", "authority", "release")


class PackagingError(ValueError):
    """Report a stable packaging failure code with a human-readable detail."""

    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(f"{code}: {message}")


@dataclass(frozen=True)
class AdapterSpec:
    """Declare one ZIP format, its manifest and output roots, and target pairs.

    Targets contain (surface, profile) pairs. Deferred surfaces take priority
    over target selection. Roots are top-level POSIX components. A format
    with no separate provider manifest uses None and models its entry point
    as a regular planned file.
    """

    host: str
    format: str
    manifest_path: str | None
    roots: tuple[str, ...]
    targets: tuple[tuple[str, str], ...]
    deferred_surfaces: tuple[str, ...] = ()


class Adapter(Protocol):
    """Map reviewed logical bytes into a deterministic provider ZIP layout."""

    spec: AdapterSpec

    def map_path(self, logical_path: str) -> str:
        """Return the single output path for a logical file without changing bytes."""
        ...

    def manifest(self) -> bytes | None:
        """Return the provider manifest bytes, or None for a manifestless format."""
        ...

    def validate(self, members: Mapping[str, bytes]) -> None:
        """Reject invalid layout, metadata or references by raising ValueError."""
        ...


@dataclass(frozen=True)
class ProjectionOrigin:
    """Pin a trusted generator's input member and contributing source paths.

    The member and bytes refer to the untransformed projection, when present.
    Generated members have neither. Sources name canonical IR or explicitly
    supplied build inputs. Components pin the other catalogue members merged
    into this projection.
    """

    member: str | None
    content: bytes | None
    sources: tuple[str, ...]
    components: tuple[tuple[str, bytes], ...] = ()


@dataclass(frozen=True)
class LogicalFile:
    """Pin one regular UTF-8 file and its source to exact SHA-256 digests.

    The source is an IR resource key or a caller-owned synthetic fixture path.
    A canonical ID, when present, is a typed IR identity (kind:id).
    A projected member declares its origin separately from its final bytes.
    """

    path: str
    content: bytes
    sha256: str
    source_path: str
    source_sha256: str
    license: str
    canonical_id: str | None = None
    projection: ProjectionOrigin | None = None


@dataclass(frozen=True)
class FilePlan:
    """Declare file lineage, command design support and required remote tools."""

    files: tuple[LogicalFile, ...]
    omissions: tuple[str, ...] = ()
    projection_inputs: tuple[tuple[str, bytes], ...] = ()
    command_map: tuple[tuple[str, str], ...] = ()
    required_tools: tuple[str, ...] = ()


@dataclass(frozen=True)
class Limits:
    """Bound ZIP member count, uncompressed bytes and optional ZIP wire bytes."""

    max_members: int = 2048
    max_bytes: int = 32 * 1024 * 1024
    max_wire_bytes: int | None = None


@dataclass(frozen=True)
class PackageResult:
    """Return canonical ZIP bytes, separate assurance metadata and digest envelope."""

    archive: bytes
    manifest: bytes
    envelope: bytes
    sha256: str


def select_adapter(host: str, adapters: Mapping[str, Adapter]) -> Adapter:
    """Return an exact registered adapter or raise PackagingError(UNKNOWN_HOST)."""
    adapter = adapters.get(host)
    if adapter is None or adapter.spec.host != host:
        raise PackagingError("UNKNOWN_HOST", "the requested host has no registered adapter")
    return adapter


def _sha(data):
    return sha256(data).hexdigest()


def _condition(ok, code, message):
    if not ok:
        raise PackagingError(code, message)


def _path(value, *, emitted=False):
    try:
        ir._path(value)
        portable = unicodedata.normalize("NFKC", value)
        ir._path(portable)
        _condition(
            unicodedata.normalize("NFC", value) == value
            and portable.count("/") == value.count("/")
            and len(value.encode("utf-8")) <= 240
            and not any(unicodedata.category(char).startswith("C") for char in value)
            and not _PRIVATE_SEGMENTS.intersection(portable.casefold().split("/"))
            and (not emitted or not any(part.startswith(".") for part in portable.split("/"))),
            "UNSAFE_PATH", "path is private or uses nonportable spelling",
        )
    except PackagingError:
        raise
    except ValueError as error:
        raise PackagingError("UNSAFE_PATH", "invalid portable resource path") from error
    return portable.casefold()


def _paths(paths, *, emitted=False):
    files, directories = {}, {}
    for path in paths:
        key = _path(path, emitted=emitted)
        _condition(key not in files and key not in directories, "PATH_COLLISION", "duplicate or aliased member path")
        files[key] = path
        parts = path.split("/")
        for depth in range(1, len(parts)):
            parent = "/".join(parts[:depth])
            parent_key = _path(parent, emitted=emitted)
            _condition(parent_key not in files and directories.setdefault(parent_key, parent) == parent,
                       "PATH_COLLISION", "ambiguous directory spelling or file/directory collision")


def _text(raw):
    _condition(type(raw) is bytes, "INVALID_FILE", "plan members must contain immutable bytes")
    try:
        text = ir._text(raw.decode("utf-8"))
    except ValueError as error:
        raise PackagingError("INVALID_FILE", "member is malformed UTF-8 or resembles a credential") from error
    _condition(not _PRIVATE.search(text), "PRIVATE_CONTENT", "member resembles private data or a local path")
    return text


def _load_inventory(inventory):
    if inventory is None:
        return None
    try:
        raw, manifest = inventory
        if type(raw) is not bytes or type(manifest) is not bytes:
            raise ValueError("expected immutable inventory bytes")
        return ir.load(raw, manifest)
    except (ValueError, TypeError) as error:
        raise PackagingError("INVALID_IR", "invalid canonical inventory or envelope") from error


def _projected_sources(file, snapshot, inputs):
    origin = file.projection
    _condition(snapshot is not None and type(origin) is ProjectionOrigin,
               "INVALID_PROVENANCE", "projected files require a validated inventory")
    _condition((origin.member is None and origin.content is None) or
               (origin.member is not None and type(origin.content) is bytes),
               "INVALID_PROVENANCE", "projection member and original bytes must occur together")
    if origin.member is not None:
        _path(origin.member)
    _paths(path for path, _ in origin.components)
    _condition(all(path != origin.member and type(raw) is bytes for path, raw in origin.components),
               "INVALID_PROVENANCE", "invalid consolidated projection components")
    _condition(type(origin.sources) is tuple and bool(origin.sources),
               "INVALID_PROVENANCE", "projected file must name its source inputs")
    _paths(origin.sources)
    sources = {}
    for path in origin.sources:
        source = snapshot["sources"].get(path)
        _condition(path in inputs or (source and source["license"] == file.license),
                   "INVALID_PROVENANCE", "unknown or incompatibly licensed projection source")
        sources[path] = inputs[path] if path in inputs else source["sha256"]
    resource = snapshot["resources"].get(file.source_path)
    _condition(file.source_path in sources or resource is not None,
               "INVALID_PROVENANCE", "unknown projection source reference")
    if resource is not None:
        _condition(resource["license"] == file.license and set(resource["source_paths"]) <= sources.keys(),
                   "INVALID_PROVENANCE", "projection omits canonical resource lineage")
    return sources


def _lineage(file, snapshot, inputs):
    _path(file.source_path)
    _condition(file.license in _NOTICES and file.sha256 == _sha(file.content),
               "INVALID_PROVENANCE", "invalid license or stale file digest")
    if file.projection is not None:
        sources = _projected_sources(file, snapshot, inputs)
    elif snapshot is None:
        fixture_source = file.source_path.startswith(("fixtures/", "tests/fixtures/work-preview/"))
        project_notice = file.source_path == file.path == "LICENSE" and file.license == "BSD-4-Clause"
        _condition((fixture_source or project_notice) and file.source_sha256 == file.sha256
                   and file.canonical_id is None, "INVALID_PROVENANCE",
                   "synthetic input must have a pinned fixture source and no canonical identity")
        return {file.source_path: file.source_sha256}
    else:
        resource = snapshot["resources"].get(file.source_path)
        notice = file.path == _NOTICES[file.license] and file.source_path in snapshot["licenses"][file.license]
        _condition(resource is not None and (resource["export"] == "candidate" or notice)
                   and file.license == resource["license"] and file.sha256 == resource["sha256"]
                   and resource["content"] is not None and file.content == resource["content"].encode("utf-8"),
                   "INVALID_PROVENANCE", "file differs from its exportable IR resource")
        sources = {}
        for path in resource["source_paths"]:
            _path(path)
            sources[path] = snapshot["sources"][path]["sha256"]
    source_digest = next(iter(sources.values())) if len(sources) == 1 else _sha(ir.encode(sources))
    _condition(file.source_sha256 == source_digest, "INVALID_PROVENANCE", "stale IR source digest")
    if file.canonical_id is not None:
        _condition(isinstance(file.canonical_id, str) and _QUALIFIED_ID.fullmatch(file.canonical_id),
                   "INVALID_PROVENANCE", "a typed canonical ID is required")
        kind, identifier = file.canonical_id.split(":", 1)
        try:
            record = ir.lookup(snapshot, kind, identifier)["record"]
        except KeyError as error:
            raise PackagingError("INVALID_PROVENANCE", "unknown canonical identity") from error
        reference = record["reference"] == file.source_path
        if file.projection is not None:
            reference = (reference or (record["reference"] is None and file.source_path in record["source_paths"]))
            reference = reference and set(record["source_paths"]) <= sources.keys()
        _condition(reference, "INVALID_PROVENANCE", "canonical identity and reference disagree")
    return sources


def _check_notices(files):
    for license_id in {file.license for file in files.values()}:
        notice = files.get(_NOTICES[license_id])
        _condition(notice is not None and notice.license == license_id,
                   "MISSING_LICENSE", f"missing {license_id} notice")
        text = notice.content.decode("utf-8")
        license_text = ("advertising materials" if license_id == "BSD-4-Clause" else "Permission is hereby granted")
        _condition("Copyright" in text and license_text.casefold() in text.casefold()
                   and "PROVIDED" in text.upper() and "WARRANT" in text.upper(),
                   "INVALID_LICENSE", "incomplete license notice")


def _check_target(spec, surface, profile, matrix):
    _condition(_IDENTIFIER.fullmatch(spec.host) and len(spec.format) <= 80 and _FORMAT.fullmatch(spec.format),
               "INVALID_LAYOUT", "adapter host or format identifier is invalid")
    _condition(surface not in spec.deferred_surfaces, "DEFERRED_SURFACE", "the requested surface is deferred")
    _condition((surface, profile) in spec.targets and profile in matrix["profiles"], "UNSUPPORTED_PROFILE",
               "the adapter has no preview for the exact surface/profile pair")
    _condition(profile in {"A", "B-read", "B0", "B1", "C"}, "UNSUPPORTED_PROFILE", "unsupported archive profile")
    _condition(profile != "B1" or (spec.host, surface) == ("chatgpt", "work"), "UNSUPPORTED_PROFILE",
               "the governed archive is an offline ChatGPT Work preview")
    _condition(profile != "C" or (spec.host, surface) in {("chatgpt", "work"), ("agent-skills", "standalone")},
               "UNSUPPORTED_PROFILE", "draft preview requires a portable skill target")
    _condition(profile in {"A", "C"} or spec.manifest_path is not None, "INVALID_LAYOUT",
               "a connected package requires its provider manifest")


def _preview_assurance(spec, surface, profile, source, artifact, matrix, fixture):
    policy = _sha(ir.encode(matrix))
    scope = {
        "host": spec.host, "surface": surface, "plan": "unknown", "workspace": "unknown",
        "host_version": "unknown", "source": source, "artifact": artifact, "policy": policy,
        "fixture": fixture, "runtime": None, "carrier": None,
    }
    context = {
        "schema_version": "jai-web-context/1", "scope": scope, "disposition": "active",
        "design_profiles": [profile], "configured_profiles": [], "capability_state": {},
        "evidence": [], "actor": None, "policy": {"allowed": False, "guard": "unverified", "digest": policy},
        "carrier": {"kind": "none", "configuration": "not-applicable", "assignment": None},
        "native_request_sha256": None, "authority": None, "endorsements": [], "draft_enabled": False,
        "api_enabled": False, "budget": None,
    }
    request = {
        "schema_version": "jai-web-request/1", "id": "offline-preview", "mode": "design",
        "profile": profile, "operation": "read_reference" if profile in {"A", "C"} else "jai_capabilities",
        "purpose": "read", "command": None,
        "tenant": "offline", "engagement": "offline", "object": "offline-preview", "revision": source,
        "payload_sha256": fixture, "origin": "ordinary", "carrier": "none", "opt_in": profile == "C",
    }
    # No time-dependent evidence is admitted at the offline boundary.
    decision = evaluate(request, context, now=0)
    _condition(decision["authorization"] == "preview-only" and not decision["effective_capabilities"],
               "ASSURANCE_DENIED", "assurance did not allow a design-only preview")
    return {
        "decision": decision["reason"], "authorization": decision["authorization"],
        "effective_capabilities": decision["effective_capabilities"],
        "profile_matrix_sha256": policy,
        "capabilities": capability_report(context, now=0),
    }


def _check_limits(limits):
    _condition(type(limits.max_members) is int and 1 <= limits.max_members < zipfile.ZIP_FILECOUNT_LIMIT
               and type(limits.max_bytes) is int and 1 <= limits.max_bytes <= 1024**3
               and (limits.max_wire_bytes is None or
                    (type(limits.max_wire_bytes) is int and 1 <= limits.max_wire_bytes <= 1024**3)),
               "INVALID_LIMIT", "ZIP limits must fit the supported non-Zip64 format")


def _command_map(plan, snapshot):
    _condition(type(plan.command_map) is tuple and (not plan.command_map or snapshot is not None),
               "INVALID_PLAN", "command declarations require canonical inventory")
    commands = {}
    for identifier, support in plan.command_map:
        _condition(isinstance(identifier, str) and identifier in snapshot["records"]["command"]
                   and identifier not in commands and support in ("supported", "draft-only", "unavailable", "deferred"),
                   "INVALID_PLAN", "unknown or duplicate command, or invalid design support")
        commands[identifier] = support
    return commands


def _collect(plan, adapter, limits, snapshot):
    spec = adapter.spec
    _check_limits(limits)
    _condition(type(plan.files) is tuple and 0 < len(plan.files)
               and len(plan.files) + (spec.manifest_path is not None) <= limits.max_members,
               "LIMIT_EXCEEDED", "empty plan or member count exceeds the declared limit")
    _condition(type(plan.omissions) is tuple and all(isinstance(item, str) and _IDENTIFIER.fullmatch(item)
                                                   for item in plan.omissions)
               and len(set(plan.omissions)) == len(plan.omissions),
               "INVALID_PLAN", "omissions must be unique feature identifiers")
    _paths((file.path for file in plan.files), emitted=True)
    try:
        manifest = adapter.manifest()
    except ValueError as error:
        raise PackagingError("INVALID_LAYOUT", "adapter rejected its provider metadata") from error
    _condition((manifest is None if spec.manifest_path is None else type(manifest) is bytes)
               and all(type(file.content) is bytes for file in plan.files),
               "INVALID_FILE", "plan members must contain immutable bytes")
    _condition(len(manifest or b"") + sum(len(file.content) for file in plan.files) <= limits.max_bytes,
               "LIMIT_EXCEEDED", "uncompressed member bytes exceed the declared limit")
    _condition(type(plan.projection_inputs) is tuple and (not plan.projection_inputs or snapshot is not None),
               "INVALID_PROVENANCE", "projection inputs require canonical inventory")
    _paths(path for path, _ in plan.projection_inputs)
    inputs = {}
    for path, content in plan.projection_inputs:
        _condition(path not in snapshot["sources"] and type(content) is bytes,
                   "INVALID_PROVENANCE", "non-IR projection inputs cannot shadow canonical sources")
        inputs[path] = _sha(content)
    members = {}
    if spec.manifest_path is not None:
        _text(manifest)
        members[spec.manifest_path] = manifest
    paths = list(members)
    files = {}
    file_records, identities = [], set()
    for file in plan.files:
        _text(file.content)
        sources = _lineage(file, snapshot, inputs)
        if file.canonical_id is not None:
            _condition(file.canonical_id not in identities, "DUPLICATE_ID", "duplicate canonical resource identity")
            identities.add(file.canonical_id)
        try:
            path = adapter.map_path(file.path)
        except ValueError as error:
            raise PackagingError("INVALID_LAYOUT", "adapter cannot map a planned resource") from error
        _path(path, emitted=True)
        _condition(path.split("/", 1)[0] in spec.roots, "INVALID_LAYOUT", "mapped member is outside adapter roots")
        paths.append(path)
        members[path] = file.content
        files[file.path] = file
        file_records.append({
            "path": path, "logical_path": file.path, "sha256": file.sha256,
            "canonical_ref": file.source_path, "canonical_id": file.canonical_id,
            "source_sha256": file.source_sha256, "sources": sources, "license": file.license,
        })
        if file.projection is not None:
            before = file.projection.content
            file_records[-1]["projection"] = {"path": file.projection.member,
                                               "sha256": _sha(before) if before is not None else None}
            if file.projection.components:
                file_records[-1]["projection"]["components"] = {
                    name: _sha(raw) for name, raw in file.projection.components
                }
    _paths(paths, emitted=True)
    _check_notices(files)
    try:
        adapter.validate(MappingProxyType(members))
    except ValueError as error:
        raise PackagingError("INVALID_LAYOUT", str(error)) from error
    return members, sorted(file_records, key=lambda row: row["path"])


def _zip(members):
    output = BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_STORED, allowZip64=False) as archive:
        for path, content in sorted(members.items()):
            info = zipfile.ZipInfo(path, date_time=_TIMESTAMP)
            info.create_system = 3
            info.external_attr = _MODE
            archive.writestr(info, content, compress_type=zipfile.ZIP_STORED)
    return output.getvalue()


def build(plan: FilePlan, adapter: Adapter, *, surface: str, profile: str,
          limits: Limits = Limits(), inventory: tuple[bytes, bytes] | None = None) -> PackageResult:
    """Build a reproducible unqualified distribution from a trusted plan.

    Args:
        plan: Selected files, their exact lineage and the required remote tools.
        adapter: Provider layout and validation for the exact target.
        surface: Host surface identifier.
        profile: The exact archive profile, including a governed candidate or preview.
        limits: Member count, uncompressed size and optional wire size limits.
        inventory: Exact canonical inventory and envelope bytes, required for MCP packages.
    Returns:
        Canonical ZIP bytes, assurance manifest and digest envelope.
    Raises:
        PackagingError: Unsupported target, invalid provenance, layout or assurance.
    """
    snapshot = _load_inventory(inventory)
    return _build(plan, adapter, surface, profile, limits, snapshot, profile_matrix(),
                  _sha(inventory[0]) if snapshot else None)


def build_many(plans, *, limits, inventory):
    """Yield packages for (plan, adapter, surface, profile) tuples.

    Args:
        plans: Iterable of plans with their exact adapters and target pairs.
        limits: Member and byte bounds applied separately to each package.
        inventory: Shared canonical inventory and envelope bytes, or None for fixtures.
    Yields:
        Validated package results in input order.
    Raises:
        PackagingError: The shared inventory or any package is invalid.
    """
    snapshot = _load_inventory(inventory)
    matrix = profile_matrix()
    digest = _sha(inventory[0]) if snapshot else None
    for plan, adapter, surface, profile in plans:
        yield _build(plan, adapter, surface, profile, limits, snapshot, matrix, digest)


def _build(plan, adapter, surface, profile, limits, snapshot, matrix, digest):
    spec = adapter.spec
    _check_target(spec, surface, profile, matrix)
    command_map = _command_map(plan, snapshot)
    ceiling = matrix["profiles"][profile]["operations"]
    tools = plan.required_tools
    governed_candidate = profile == "B1" and bool(getattr(adapter, "required_tools", ()))
    if profile in {"B-read", "B0"} or governed_candidate:
        _condition(snapshot is not None and not command_map and type(tools) is tuple and tools
                   and all(isinstance(tool, str) and tool in ceiling for tool in tools)
                   and tuple(sorted(set(tools))) == tools
                   and getattr(adapter, "required_tools", None) == tools,
                   "INVALID_PLAN",
                   f"{profile} requires canonical inventory and an exact "
                   f"{'read ' if profile == 'B-read' else 'workflow '}tool list")
        ceiling = list(tools)
    elif profile == "B1":
        _condition(snapshot is not None and not command_map and tools == ()
                   and getattr(adapter, "required_tools", None) == (), "INVALID_PLAN",
                   "the governed preview requires canonical inventory and no runtime tools")
        ceiling = []
    elif profile == "C":
        _condition(snapshot is not None and tools == () and not command_map, "INVALID_PLAN",
                   "draft preview requires canonical inventory and no remote tools or native command map")
    else:
        _condition(tools == (), "INVALID_PLAN", "profile A cannot require MCP tools")
    members, files = _collect(plan, adapter, limits, snapshot)
    archive = _zip(members)
    _condition(len(archive) <= _wire_limit(limits), "LIMIT_EXCEEDED", "ZIP exceeds its wire bound")
    archive_sha = _sha(archive)
    fixture = _sha(ir.encode(sorted((row["logical_path"], row["source_sha256"]) for row in files)))
    package = snapshot["package"] if snapshot else {}
    source = package.get("source_sha256", fixture)
    metadata = {
        "schema_version": "web-distribution/1",
        "status": "PREVIEW" if profile in {"A", "C"} or (profile == "B1" and not governed_candidate)
                  else "PRODUCTION_CANDIDATE", "qualification": "UNQUALIFIED",
        "generator_version": _VERSION, "release": adapter.version if governed_candidate else package.get("release"),
        "source_revision": package.get("revision"), "source_state": package.get("state"),
        "source_digest": source,
        "ir_sha256": digest,
        "ir_schema": snapshot["schema_version"] if snapshot else None,
        "host": spec.host, "surface": surface, "profile": profile, "format": spec.format,
        "assurance_ceiling": ceiling, "capability_test_ref": None,
        "assurance": _preview_assurance(spec, surface, profile, source, archive_sha, matrix, fixture),
        "files": files, "provider_manifest": (
            {"path": spec.manifest_path, "sha256": _sha(members[spec.manifest_path])}
            if spec.manifest_path is not None else None
        ),
        "role_ids": sorted(row["canonical_id"][5:] for row in files if (row["canonical_id"] or "").startswith("role:")),
        "workflow_ids": sorted(row["canonical_id"][9:] for row in files
                               if (row["canonical_id"] or "").startswith("workflow:")),
        "command_map": command_map, "required_tools": list(tools),
        "unavailable_features": sorted(set(
            (("live-qualification", "release") if profile == "B0" else _OMISSIONS) + plan.omissions)),
        "dependency_versions": {"archive": _VERSION, "assurance": matrix["schema_version"], "adapter": spec.format},
    }
    manifest = ir.encode(metadata)
    envelope = ir.encode({"schema_version": "jai-web-package-envelope/1", "artifact_digest": archive_sha,
                          "manifest_sha256": _sha(manifest)})
    return PackageResult(archive, manifest, envelope, archive_sha)


def _wire_limit(limits):
    _check_limits(limits)
    bound = limits.max_bytes + (limits.max_members * (76 + 2 * 240)) + 22
    return min(bound, limits.max_wire_bytes) if limits.max_wire_bytes is not None else bound


def validate_archive(raw: bytes, plan: FilePlan, adapter: Adapter, *, surface: str, profile: str,
                     limits: Limits = Limits(), inventory: tuple[bytes, bytes] | None = None) -> PackageResult:
    """Verify an untrusted ZIP against the exact canonical byte plan.

    The validator accepts only this format's deterministic serialization. It
    never parses or decompresses input ZIP members. Returns the checked package
    or raises PackagingError for changed content, malformed metadata or limits.
    """
    _condition(type(raw) is bytes and len(raw) <= _wire_limit(limits),
               "LIMIT_EXCEEDED", "ZIP exceeds its wire bound")
    expected = build(plan, adapter, surface=surface, profile=profile, limits=limits, inventory=inventory)
    _condition(raw == expected.archive, "INVALID_ARCHIVE", "ZIP differs from the canonical validated byte plan")
    return expected


def publish(plan: FilePlan, adapter: Adapter, output: Path, *, surface: str, profile: str,
            limits: Limits = Limits(), inventory: tuple[bytes, bytes] | None = None,
            archive: bytes | None = None) -> PackageResult:
    """Build and publish a new ZIP or publish supplied bytes after exact validation.

    Uses same-directory private staging and an atomic no-replace hard link.
    Returns the checked package. Raises PackagingError on invalid input or
    publication failure.
    """
    options = dict(surface=surface, profile=profile, limits=limits, inventory=inventory)
    if archive is None:
        result = build(plan, adapter, **options)
    else:
        result = validate_archive(archive, plan, adapter, **options)
    output = Path(output)
    try:
        with TemporaryDirectory(prefix=".web-package-", dir=output.parent) as temp:
            staged = Path(temp) / "archive.zip"
            with staged.open("xb") as stream:
                stream.write(result.archive)
                stream.flush()
                os.fsync(stream.fileno())
            _condition(staged.read_bytes() == result.archive, "INVALID_ARCHIVE", "staged ZIP differs from validated bytes")
            os.link(staged, output)
    except OSError as error:
        raise PackagingError("PUBLICATION_FAILED", f"could not publish archive: {error.strerror or error}") from error
    return result
