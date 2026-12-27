# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Check offline archive format, provenance and publication boundaries."""

from copy import copy
from collections.abc import Mapping
from typing import get_args, get_origin
from dataclasses import replace
from hashlib import sha256
from inspect import getsource, signature
from io import BytesIO
import json
from pathlib import Path
import shutil
import stat
import subprocess
import sys
from textwrap import dedent
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile

import pytest
from jsonschema import Draft202012Validator


ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / ".ai/setup/web"
sys.path.insert(0, str(WEB))

import packaging_archive as archive
from packaging_archive import Adapter
import ir
import preview_package
from adapters.chatgpt import ChatGPTAdapter, ChatGPTMCPAdapter
from assurance.profiles import CEILINGS


SKILL = "skills/jai-preview/SKILL.md"
REFERENCE = "skills/jai-preview/references/example.md"
REFERENCE_INDEX = "skills/jai-preview/references/index.json"
SCRIPT = "skills/jai-preview/scripts/probe.py"
PLUGIN_SCHEMA = "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json"
TARGET = {"surface": "work", "profile": "A"}
FAKE_TARGET = {"surface": "desk", "profile": "A"}


class _FixtureAdapter:
    """Use a deliberately different root, manifest and path mapping."""

    spec = archive.AdapterSpec("test-host", "sample-zip/1", "identity.txt", ("payload", "LICENSE"), (("desk", "A"),))

    def map_path(self, path):
        """Retain the root notice and place the fixture below the payload root."""
        return path if path == "LICENSE" else f"payload/{path}"

    def manifest(self):
        """Return the exact plain-text identity used by this test fixture."""
        return b"fixture-identity=sample\n"

    def validate(self, members):
        """Reject any plan without the two fixture resources and identity file."""
        if set(members) != {"identity.txt", "payload/example.txt", "LICENSE"}:
            raise ValueError("fake host layout mismatch")
        if members["identity.txt"] != self.manifest():
            raise ValueError("fake host manifest mismatch")


def _sha(data):
    return sha256(data).hexdigest()


def _file(path, content):
    digest = _sha(content)
    return archive.LogicalFile(path, content, digest, f"fixtures/{path}", digest, "BSD-4-Clause")


def _plan(license_bytes):
    return archive.FilePlan((
        _file(SKILL, b"---\nname: jai-preview\ndescription: Preview fixture for offline validation.\n---\n"
                    b"# Fixture\nRead [example](references/example.md).\n"
                    b"Inspect `scripts/probe.py` only in the allowed sandbox.\n"),
        _file(REFERENCE, "# Example\nCafé is a reference marker.\n".encode()),
        _file(REFERENCE_INDEX, b'{"example":"example.md"}\n'),
        _file(SCRIPT, b'print("Synthetic preview")\n'),
        _file("LICENSE", license_bytes),
    ), ("live-qualification", "mcp"))


def _adapter():
    return ChatGPTAdapter("jai-preview", "0.1.0", "Synthetic JAI preview.")


@pytest.fixture
def plan():
    """Return the smallest fixture with a reference, inert script and BSD notice."""
    return _plan((ROOT / "LICENSE").read_bytes())


@pytest.fixture
def preview(plan):
    """Build the real adapter's preview through the common API."""
    return archive.build(plan, _adapter(), **TARGET)


def test_chatgpt_skill_manifest_and_path_reject_dangling_references(preview):
    """Bind the Work archive to the exact skill identity and its local reference."""
    adapter = ChatGPTAdapter("jai-preview", "0.1.0", "Synthetic JAI preview.")
    assert signature(Adapter.map_path) == signature(ChatGPTAdapter.map_path, eval_str=True)
    declared = signature(Adapter.manifest)
    concrete = signature(ChatGPTAdapter.manifest, eval_str=True)
    assert signature(Adapter.manifest).parameters == concrete.parameters
    assert declared.return_annotation == bytes | None and concrete.return_annotation == bytes
    declared = signature(Adapter.validate)
    concrete = signature(ChatGPTAdapter.validate, eval_str=True)
    assert signature(Adapter.validate).parameters.keys() == concrete.parameters.keys()
    assert tuple(declared.parameters) == ("self", "members")
    for method in (declared, concrete):
        annotation = method.parameters["members"].annotation
        assert get_origin(annotation) is Mapping and get_args(annotation) == (str, bytes)
        assert method.return_annotation is None
    manifest = adapter.manifest()
    assert json.loads(manifest) == {"$schema": PLUGIN_SCHEMA, "name": "jai-preview", "version": "0.1.0",
                                    "description": "Synthetic JAI preview."}
    assert adapter.map_path(REFERENCE) == REFERENCE
    members = _members(preview.archive)
    assert members["plugin.json"] == manifest
    adapter.validate(members)
    del members[REFERENCE]
    del members[REFERENCE_INDEX]
    with pytest.raises(ValueError) as rejected:
        adapter.validate(members)
    assert "example.md" in str(rejected.value)


def test_chatgpt_read_adapter_rejects_changed_capability_reference():
    """A read-only package cannot silently substitute a different capability document."""
    capabilities = b'{"operations":{"jai_get_status":{}}}'
    adapter = ChatGPTMCPAdapter("jai-b-read", "0.1.0", "Read-only fixture.", capabilities=capabilities)
    manifest = adapter.manifest()
    assert json.loads(manifest)["extensions"]["com.openai"]["interface"] == {
        "displayName": "JAI with read-only access", "capabilities": ["Read"]}
    members = {"plugin.json": manifest, "LICENSE": (ROOT / "LICENSE").read_bytes(),
               "skills/jai-b-read/SKILL.md": b"---\nname: jai-b-read\ndescription: Read-only fixture.\n---\nRead status.\n",
               "skills/jai-b-read/references/capabilities.json": capabilities}
    adapter.validate(members)
    members[adapter.capability_path] = b'{"operations":{}}'
    with pytest.raises(ValueError) as rejected:
        adapter.validate(members)
    assert str(rejected.value) == "invalid B-read capability reference"


def _members(raw):
    with ZipFile(BytesIO(raw)) as zipped:
        return {member.filename: zipped.read(member) for member in zipped.infolist()}


def _error(code, operation, *args, **kwargs):
    with pytest.raises(archive.PackagingError) as error:
        operation(*args, **kwargs)
    if code is not None:
        assert error.value.code == code
    return error.value.code


def _replace_file(plan, path, content):
    return replace(plan, files=tuple(_file(path, content) if file.path == path else file for file in plan.files))


def test_batched_build_matches_single_build_at_wire_and_member_limits(plan, preview):
    """Apply the exact physical bounds to every package in the shared build."""
    jobs = [(plan, _adapter(), "work", "A")] * 2
    member_count = len(_members(preview.archive))
    wire_bytes = len(preview.archive)
    limits = archive.Limits(max_members=member_count, max_wire_bytes=wire_bytes)
    assert list(archive.build_many(jobs, limits=limits, inventory=None)) == [preview, preview]
    with pytest.raises(archive.PackagingError, match="ZIP exceeds its wire bound"):
        list(archive.build_many(jobs, limits=replace(limits, max_wire_bytes=wire_bytes - 1), inventory=None))
    with pytest.raises(archive.PackagingError, match="member count"):
        list(archive.build_many(jobs, limits=replace(limits, max_members=member_count - 1), inventory=None))


@pytest.mark.parametrize("profile", ["B-read", "B0"])
def test_connected_format_still_requires_a_provider_manifest(plan, profile):
    """Keep connected target manifests mandatory after standalone support."""
    adapter = _FixtureAdapter()
    adapter.spec = replace(adapter.spec, targets=(("desk", profile),), manifest_path=None)
    with pytest.raises(archive.PackagingError, match="requires its provider manifest"):
        archive.build(plan, adapter, surface="desk", profile=profile)


def _write_zip(raw, extra=None, edit=None):
    stream = BytesIO()
    with ZipFile(BytesIO(raw)) as original, ZipFile(stream, "w") as changed:
        for info in original.infolist():
            content = original.read(info)
            if edit is not None:
                info, content = edit(copy(info), content)
            changed.writestr(info, content)
        if extra is not None:
            changed.writestr(*extra)
    return stream.getvalue()


def test_preview_matches_portable_plugin_shape(plan, preview):
    """Check the supported Agent Plugins 1.0 shape and original resource bytes."""
    members = _members(preview.archive)
    provider = json.loads(members.pop("plugin.json"))
    adapter = _adapter()
    assert adapter.map_path(SKILL) == SKILL
    assert json.loads(adapter.manifest()) == provider
    assert provider == {
        "$schema": PLUGIN_SCHEMA, "name": "jai-preview", "version": "0.1.0",
        "description": "Synthetic JAI preview.",
    }
    assert members == {file.path: file.content for file in plan.files}
    assert members[SKILL].decode().split("---\n", 2)[1].splitlines() == [
        "name: jai-preview", "description: Preview fixture for offline validation.",
    ]
    indexed = json.loads(members[REFERENCE_INDEX])["example"]
    assert indexed == "example.md" and (Path(REFERENCE_INDEX).parent / indexed).as_posix() in members
    assert members["LICENSE"] == (ROOT / "LICENSE").read_bytes()
    assert preview.sha256 == _sha(preview.archive)
    archive.validate_archive(preview.archive, plan, _adapter(), **TARGET)


def test_preview_envelope_binds_bytes_and_authority_ceiling(plan, preview):
    """Record provenance and the assurance ceiling while withholding qualification."""
    manifest = json.loads(preview.manifest)
    envelope = json.loads(preview.envelope)
    schema = json.loads((WEB / "package.schema.json").read_bytes())
    Draft202012Validator.check_schema(schema)
    manifest_validator = Draft202012Validator(schema)
    envelope_validator = Draft202012Validator({"$defs": schema["$defs"], "$ref": "#/$defs/envelope"})
    assert manifest_validator.is_valid(manifest)
    assert envelope_validator.is_valid(envelope)
    assert not manifest_validator.is_valid(manifest | {"grant": True})
    assert not envelope_validator.is_valid(envelope | {"grant": True})
    assert manifest["schema_version"] == "web-distribution/1"
    assert manifest["profile"] == "A"
    assert manifest["assurance_ceiling"] == sorted(CEILINGS["A"])
    assert manifest["status"] == "PREVIEW" and manifest["qualification"] == "UNQUALIFIED"
    assert manifest["capability_test_ref"] is None
    assert manifest["assurance"]["authorization"] == "preview-only"
    assert not manifest["assurance"]["effective_capabilities"]
    assert not manifest["required_tools"]
    assert {"mcp", "authority", "release", "live-qualification"} <= set(manifest["unavailable_features"])
    assert envelope["artifact_digest"] == preview.sha256
    assert envelope["manifest_sha256"] == _sha(preview.manifest)
    assert preview.sha256.encode() not in preview.archive
    declared = {file["path"]: file for file in manifest["files"]}
    for file in plan.files:
        row = declared[file.path]
        assert row["sha256"] == file.sha256
        assert row["source_sha256"] == file.source_sha256
        assert row["canonical_ref"] == file.source_path
        assert row["license"] == file.license


def test_independent_relocated_builds_match(tmp_path):
    """Invoke the CLI in separate processes with relocated source and staging."""
    results = []
    for location in ("original", "relocated source"):
        layout = tmp_path / location
        fixtures = "tests/fixtures/work-preview"
        shutil.copytree(ROOT / fixtures, layout / fixtures)
        shutil.copyfile(ROOT / "LICENSE", layout / "LICENSE")
        output = layout / "preview.zip"
        run = subprocess.run([sys.executable, "-B", str(ROOT / "tests/preview_package.py"),
                              "--root", str(layout), "--output", str(output)],
                             cwd=layout, check=True, capture_output=True)
        results.append((output.read_bytes(), json.loads(run.stdout)))
    first, second = results
    assert first == second
    raw, receipt = first
    assert receipt["envelope"]["artifact_digest"] == _sha(raw)
    assert str(tmp_path).encode() not in raw
    with ZipFile(BytesIO(raw)) as zipped:
        assert zipped.namelist() == sorted(zipped.namelist())
        assert zipped.comment == b""
        for info in zipped.infolist():
            assert info.date_time == (1980, 1, 1, 0, 0, 0)
            assert stat.S_IFMT(info.external_attr >> 16) == stat.S_IFREG
            assert stat.S_IMODE(info.external_attr >> 16) == 0o644
            assert info.compress_type == ZIP_STORED
            assert not info.extra and not info.comment


def test_archive_is_independent_of_plan_order(plan, preview):
    """Equivalent allowlists build the same archive and assurance metadata."""
    reordered = replace(plan, files=tuple(reversed(plan.files)))
    assert archive.build(reordered, _adapter(), **TARGET) == preview


def test_archive_uses_utf8_flag_for_non_ascii_member_names(plan):
    """Store portable accented member names in UTF-8 with the matching ZIP flag."""
    reference = "skills/jai-preview/references/café.md"
    extra = _file(reference, b"# UTF-8 name\n")
    extended = replace(plan, files=plan.files + (extra,))
    result = archive.build(extended, _adapter(), **TARGET)
    with ZipFile(BytesIO(result.archive)) as zipped:
        assert zipped.getinfo(reference).flag_bits == 0x800
        assert zipped.read(reference) == extra.content


def test_cli_refuses_source_symlink_outside_checkout(tmp_path):
    """A selected fixture source cannot alias a file outside the reviewed tree."""
    source = tmp_path / "source"
    fixtures = "tests/fixtures/work-preview"
    shutil.copytree(ROOT / fixtures, source / fixtures)
    shutil.copyfile(ROOT / "LICENSE", source / "LICENSE")
    original = source / fixtures / "references/greeting.md"
    outside = tmp_path / "external-marker.md"
    original.rename(outside)
    original.symlink_to(outside)
    output = tmp_path / "rejected.zip"
    assert preview_package.main(["--root", str(source), "--output", str(output)]) == 1
    assert not output.exists()


def test_changed_exact_bytes_change_archive_digest(plan, preview):
    """Bind fresh builds and validation to the declared byte snapshot."""
    revised = _replace_file(plan, REFERENCE, b"# New marker\n")
    result = archive.build(revised, _adapter(), **TARGET)
    assert _members(result.archive)[REFERENCE] == b"# New marker\n"
    assert result.sha256 == _sha(result.archive) != preview.sha256
    _error(None, archive.validate_archive, preview.archive, revised, _adapter(), **TARGET)


@pytest.mark.parametrize("surface,profile,error", [
    ("chat", "A", "DEFERRED_SURFACE"), ("other", "A", "UNSUPPORTED_PROFILE"),
    ("work", "B-read", "UNSUPPORTED_PROFILE"), ("work", "B0", "UNSUPPORTED_PROFILE"),
    ("work", "B1", "UNSUPPORTED_PROFILE"), ("work", "C", "UNSUPPORTED_PROFILE"),
    ("work", "unknown", "UNSUPPORTED_PROFILE"),
])
def test_rejected_targets_have_explicit_status(plan, surface, profile, error):
    """Reject other surfaces and profiles explicitly without a fallback artifact."""
    assert _error(error, archive.build, plan, _adapter(), surface=surface, profile=profile) == error


def test_host_registry_is_explicit():
    """Select an exact adapter identity or refuse an unknown registration."""
    adapter = _adapter()
    assert archive.select_adapter("chatgpt", {"chatgpt": adapter}) is adapter
    _error("UNKNOWN_HOST", archive.select_adapter, "unknown", {"chatgpt": adapter})


@pytest.mark.parametrize("path", [
    "../escape.md", "/absolute.md", "C:/drive.md", r"skills\escape.md",
    "skills/../escape.md", "skills/./dot.md", "skills/aux.txt", "skills/space. ",
    "private/record.md", "skills/.env", "skills/.git/config", "skills/trust/key.pem", "skills/ledger/state.txt",
])
def test_unportable_member_or_private_plan_paths_are_rejected(plan, path):
    """Check common containment and scope before materializing any planned member."""
    altered = replace(plan, files=plan.files + (_file(path, b"synthetic metadata"),))
    assert _error("UNSAFE_PATH", archive.build, altered, _adapter(), **TARGET) == "UNSAFE_PATH"


@pytest.mark.parametrize("alias", [REFERENCE.upper(), "skills/jai-preview/references/ｅxample.md"])
def test_plan_rejects_case_and_compatibility_aliases(plan, alias):
    """Treat portable case folding and Unicode compatibility aliases as collisions."""
    altered = replace(plan, files=plan.files + (_file(alias, b"# Alias\n"),))
    assert _error("PATH_COLLISION", archive.build, altered, _adapter(), **TARGET) == "PATH_COLLISION"


@pytest.mark.parametrize("file_edit", [
    {"sha256": "0" * 64}, {"source_sha256": "0" * 64}, {"license": "unknown"},
    {"source_path": "/local/build/file.md"}, {"source_path": "user-data/record.md"},
    {"source_path": "fixtures/.git/config"}, {"content": b"\xff"},
])
def test_invalid_resource_binding_is_rejected(plan, file_edit):
    """Reject stale exact bytes, nonportable provenance and unrecognized licensing."""
    file = next(item for item in plan.files if item.path == REFERENCE)
    if "content" in file_edit:
        file = _file(file.path, file_edit["content"])
    corrupted = replace(file, **file_edit)
    altered = replace(plan, files=tuple(corrupted if item.path == file.path else item for item in plan.files))
    with pytest.raises(archive.PackagingError):
        archive.build(altered, _adapter(), **TARGET)


def test_synthetic_credential_shape_is_rejected(plan):
    """Reject credential-shaped text after the logical plan has correctly pinned it."""
    altered = _replace_file(plan, REFERENCE, b"api_key=synthetic-fixture-value\n")
    with pytest.raises(archive.PackagingError):
        archive.build(altered, _adapter(), **TARGET)


@pytest.mark.parametrize("case", ["missing-reference", "missing-notice", "wrong-skill-id", "extra-skill-field"])
def test_plugin_layout_rejects_invalid_plans(plan, case):
    """Reject broken references or metadata even when member digests match."""
    skill = next(file.content for file in plan.files if file.path == SKILL)
    if case == "missing-reference":
        altered = _replace_file(plan, REFERENCE_INDEX, b'{"other":"missing.md"}\n')
    elif case == "missing-notice":
        altered = replace(plan, files=tuple(file for file in plan.files if file.path != "LICENSE"))
    elif case == "wrong-skill-id":
        altered = _replace_file(plan, SKILL, skill.replace(b"name: jai-preview", b"name: different-id"))
    else:
        altered = _replace_file(plan, SKILL, skill.replace(b"---\n# Fixture", b"allowed-tools: all\n---\n# Fixture"))
    with pytest.raises(archive.PackagingError):
        archive.build(altered, _adapter(), **TARGET)


@pytest.mark.parametrize("extra", [b"\xff", b"{", {"mcp": "fictional"},
                                   {"extensions": {"com.openai": {"interface": {"capabilities": ["Read"]}}}}])
def test_provider_manifest_rejects_invalid_shape_and_permission_labels(plan, preview, extra):
    """Reject malformed provider JSON and unrecognized permission-bearing fields."""
    members = _members(preview.archive)
    metadata = json.dumps(json.loads(members["plugin.json"]) | extra).encode() if isinstance(extra, dict) else extra
    members["plugin.json"] = metadata
    with pytest.raises(ValueError):
        _adapter().validate(members)
    modified = _write_zip(preview.archive, edit=lambda info, raw: (
        info, metadata if info.filename == "plugin.json" else raw,
    ))
    with pytest.raises(archive.PackagingError):
        archive.validate_archive(modified, plan, _adapter(), **TARGET)


@pytest.mark.parametrize("path", ["PLUGIN.JSON", "unexpected.txt", "../escape.txt", "/absolute.txt", r"a\b.txt"])
def test_archive_rejects_unexpected_or_unsafe_members(plan, preview, path):
    """Validate emitted member identity before accepting the serialized archive."""
    modified = _write_zip(preview.archive, extra=(path, b"inert"))
    with pytest.raises(archive.PackagingError):
        archive.validate_archive(modified, plan, _adapter(), **TARGET)


def test_archive_rejects_duplicate_members(plan, preview):
    """Reject duplicate members even if the second copy repeats the exact bytes."""
    with pytest.warns(UserWarning, match="Duplicate name"):
        modified = _write_zip(preview.archive, extra=(REFERENCE, _members(preview.archive)[REFERENCE]))
    with pytest.raises(archive.PackagingError):
        archive.validate_archive(modified, plan, _adapter(), **TARGET)


def test_archive_rejects_symlink_entries(plan, preview):
    """A UNIX symlink member cannot be accepted as a regular scoped resource."""
    def link(info, raw):
        if info.filename == REFERENCE:
            info.external_attr = (stat.S_IFLNK | 0o777) << 16
        return info, raw

    modified = _write_zip(preview.archive, edit=link)
    with pytest.raises(archive.PackagingError):
        archive.validate_archive(modified, plan, _adapter(), **TARGET)


def test_archive_rejects_compressed_and_encrypted_metadata(plan, preview):
    """Reject unexpected codec or encryption flags in the otherwise valid layout."""
    def compressed(info, raw):
        if info.filename == REFERENCE:
            info.compress_type = ZIP_DEFLATED
        return info, raw

    with pytest.raises(archive.PackagingError):
        archive.validate_archive(_write_zip(preview.archive, edit=compressed), plan, _adapter(), **TARGET)
    encrypted = bytearray(preview.archive)
    central = encrypted.index(b"PK\x01\x02")
    encrypted[central + 8] |= 1
    with pytest.raises(archive.PackagingError):
        archive.validate_archive(bytes(encrypted), plan, _adapter(), **TARGET)


def test_archive_limits_allow_exact_boundary_and_reject_one_past(plan, preview):
    """Enforce per-archive member and unpacked byte budgets at both entry points."""
    members = _members(preview.archive)
    size = sum(map(len, members.values()))
    limit = archive.Limits(max_members=len(members), max_bytes=size)
    assert archive.build(plan, _adapter(), limits=limit, **TARGET).archive == preview.archive
    archive.validate_archive(preview.archive, plan, _adapter(), limits=limit, **TARGET)
    for excess in (replace(limit, max_members=len(members) - 1), replace(limit, max_bytes=size - 1)):
        _error(None, archive.build, plan, _adapter(), limits=excess, **TARGET)
        _error(None, archive.validate_archive, preview.archive, plan, _adapter(), limits=excess, **TARGET)


def test_failed_staging_leaves_existing_artifact_and_cleans_up(tmp_path, plan, preview, monkeypatch):
    """Existing outputs survive refusal and a publication error removes staged files."""
    existing = tmp_path / "existing.zip"
    assert archive.publish(plan, _adapter(), existing, **TARGET) == preview
    altered_existing = existing.read_bytes()
    with pytest.raises(archive.PackagingError):
        archive.publish(plan, _adapter(), existing, **TARGET)
    _error("INVALID_ARCHIVE", archive.publish, plan, _adapter(), existing,
           archive=preview.archive + b"inert", **TARGET)

    def fail_link(*args, **kwargs):
        raise OSError("synthetic publication failure")

    monkeypatch.setattr(archive.os, "link", fail_link)
    output = tmp_path / "interrupted.zip"
    with pytest.raises(archive.PackagingError):
        archive.publish(plan, _adapter(), output, **TARGET)
    assert existing.read_bytes() == altered_existing == preview.archive
    assert list(tmp_path.iterdir()) == [existing]


def test_generic_adapter_builds_without_host_sdk_or_sibling_imports(tmp_path):
    """A separate process builds an archive under a different layout."""
    prefix = dedent("""
        from hashlib import sha256
        from pathlib import Path
        import sys

        class BlockProviderImports:
            def find_spec(self, name, path=None, target=None):
                if name.split('.')[0] in {'adapters', 'openai', 'anthropic', 'routing'}:
                    raise AssertionError(f'provider or sibling import attempted: {name}')

        sys.meta_path.insert(0, BlockProviderImports())
        sys.path.insert(0, sys.argv[1])
        import packaging_archive as archive
    """)
    suffix = dedent("""
        plan = archive.FilePlan((_file('example.txt', b'Hello from the test adapter.\\n'),
                                 _file('LICENSE', Path(sys.argv[2]).read_bytes())))
        adapter = _FixtureAdapter()
        result = archive.build(plan, adapter, surface='desk', profile='A')
        archive.validate_archive(result.archive, plan, adapter, surface='desk', profile='A')
        archive.publish(plan, adapter, Path(sys.argv[3]), surface='desk', profile='A', archive=result.archive)
        sys.stdout.buffer.write(result.manifest)
    """)
    program = prefix + getsource(_FixtureAdapter) + getsource(_sha) + getsource(_file) + suffix
    output = tmp_path / "generic.zip"
    completed = subprocess.run(
        [sys.executable, "-I", "-B", "-c", program, str(WEB), str(ROOT / "LICENSE"), str(output)],
        cwd=tmp_path, check=True, capture_output=True,
    )
    assert _members(output.read_bytes()) == {
        "identity.txt": b"fixture-identity=sample\n",
        "payload/example.txt": b"Hello from the test adapter.\n",
        "LICENSE": (ROOT / "LICENSE").read_bytes(),
    }
    manifest = json.loads(completed.stdout)
    assert manifest["profile"] == "A" and manifest["qualification"] == "UNQUALIFIED"


def test_current_inventory_lineage_is_bound_to_the_plan(tmp_path):
    """Consume actual canonical inventory bytes and reject a stale or misbound canonical identity."""
    bundle = tmp_path / "ir"
    subprocess.run([sys.executable, "-B", str(WEB / "inventory.py"), "compile", "--root", str(ROOT),
                    "--output", str(bundle)], cwd=tmp_path, check=True, capture_output=True)
    raw = (bundle / "canonical-ir.json").read_bytes()
    envelope = (bundle / "ir-manifest.json").read_bytes()
    snapshot = ir.load(raw, envelope)
    canonical = "chief-information-officer"
    exact = ir.lookup(snapshot, "role", canonical)
    reference = exact["record"]["reference"]
    resource = exact["resource"]
    sources = {path: snapshot["sources"][path]["sha256"] for path in resource["source_paths"]}
    source_digest = next(iter(sources.values())) if len(sources) == 1 else _sha(ir.encode(sources))
    role = archive.LogicalFile("example.txt", resource["content"].encode(), resource["sha256"],
                               reference, source_digest, resource["license"], f"role:{canonical}")
    license_file = replace(_file("LICENSE", (ROOT / "LICENSE").read_bytes()), source_path="LICENSE")
    plan = archive.FilePlan((role, license_file))
    result = archive.build(plan, _FixtureAdapter(), inventory=(raw, envelope), **FAKE_TARGET)
    manifest = json.loads(result.manifest)
    assert manifest["ir_sha256"] == _sha(raw)
    assert manifest["source_digest"] == snapshot["package"]["source_sha256"]
    assert manifest["role_ids"] == [canonical]
    assert _members(result.archive)["payload/example.txt"] == resource["content"].encode()
    packaged = next(file for file in manifest["files"] if file["canonical_id"] == f"role:{canonical}")
    assert packaged["canonical_ref"] == reference and packaged["sources"] == sources
    stale = replace(plan, files=(replace(role, canonical_id="role:enterprise-architect"), license_file))
    _error("INVALID_PROVENANCE", archive.build, stale, _FixtureAdapter(), inventory=(raw, envelope), **FAKE_TARGET)
    duplicate = replace(plan, files=plan.files + (replace(role, path="duplicate.txt"),))
    _error("DUPLICATE_ID", archive.build, duplicate, _FixtureAdapter(), inventory=(raw, envelope), **FAKE_TARGET)
    _error("INVALID_IR", archive.build, plan, _FixtureAdapter(), inventory=(raw + b"\n", envelope), **FAKE_TARGET)
