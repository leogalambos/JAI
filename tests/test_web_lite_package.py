# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Verify the production Lite build and its local consumption boundaries."""

from dataclasses import replace
from functools import cache
from io import BytesIO
import json
from pathlib import Path
import posixpath
import re
import stat
import subprocess
import sys
from zipfile import ZipFile

import pytest
from jsonschema import Draft202012Validator

from test_web_inventory import ROOT, WEB, _clone, _regenerate, ir

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".ai/setup/web"))
import lite_package
import packaging_archive as archive
from routing import route


SKILL = "skills/jai-lite"
CATALOGUE = f"{SKILL}/references/catalogue"
CLI = [sys.executable, "-B", str(WEB / "lite_package.py"), "--root", str(ROOT)]
ROLE = "enterprise-architect"
ROLE_PAGE = f"references/role/{ROLE}.md"
LINK = re.compile(r"\[[^\]\n]+\]\(([^\s)]+)\)")


@pytest.fixture(scope="module")
def package():
    return lite_package.build_lite(ROOT)


@pytest.fixture(scope="module")
def members(package):
    with ZipFile(BytesIO(package.archive)) as packed:
        return {name: packed.read(name) for name in packed.namelist()}


def test_canonical_lite_build(package, members):
    """The public builder reproduces the same exact bytes and portable identity."""
    assert lite_package.build_lite(ROOT).archive == package.archive
    metadata = json.loads(members["plugin.json"])
    assert set(metadata) == {"$schema", "name", "version", "description", "author", "homepage", "extensions"}
    assert metadata["name"] == "jai-lite"
    assert metadata["version"] == (ROOT / "VERSION").read_text().strip()
    assert metadata["author"] == {"name": "Leo Galambos"}
    assert metadata["homepage"] == "https://leogalambos.github.io/JAI/getting-started/chatgpt-lite/"
    assert metadata["extensions"] == {"com.openai": {"interface": {
        "developerName": "Leo Galambos",
        "websiteURL": metadata["homepage"],
        "category": "Productivity",
        "composerIcon": "./assets/logo-mark.svg",
        "logo": "./assets/logo-mark.svg",
    }}}
    assert members["assets/logo-mark.svg"] == (ROOT / "docs/assets/images/logo-mark.svg").read_bytes()
    assert members[f"{SKILL}/SKILL.md"].startswith(b"---\nname: jai-lite\n")
    assert set(members) - {"plugin.json", "LICENSE", "assets/logo-mark.svg"} == {
        key for key in members if key.startswith(f"{SKILL}/")
    }
    assert f"{CATALOGUE}/workflows/production-change/index.md" in members
    sabsa = members[f"{CATALOGUE}/skills/sabsa-library.md"].decode()
    assert "https://leogalambos.github.io/JAI/reference/sabsa-baseline-delivery-catalogue/" in sabsa
    assert "advisory review" in sabsa and "need the native runtime" in sabsa
    with ZipFile(BytesIO(package.archive)) as packed:
        assert packed.namelist() == sorted(members)
        assert all(stat.S_ISREG(info.external_attr >> 16) and info.date_time == (1980, 1, 1, 0, 0, 0)
                   for info in packed.infolist())


def test_advisory_methods_are_bound_to_matching_roles(package, members):
    source = lite_package.inventory.FRAMEWORK_SOURCE
    records = {row["path"]: row for row in json.loads(package.manifest)["files"]}
    for role in ("it-risk-manager", "security-risk-and-opportunity-architect"):
        page = f"{CATALOGUE}/roles/{role}.md"
        assert b"Advisory framework selection" in members[page]
        assert b"Descriptor SHA-256" in members[page]
        assert b"grants no validator execution" in members[page]
        assert records[page]["sources"][source] == ir._sha((ROOT / source).read_bytes())
    assert b"Advisory framework selection" not in members[f"{CATALOGUE}/roles/{ROLE}.md"]
    assert not any(path.endswith(("framework_registry.py", "framework_risk.py")) for path in members)


def test_complete_canonical_provenance(package, members):
    schema = json.loads((WEB / "package.schema.json").read_bytes())
    manifest = json.loads(package.manifest)
    envelope = json.loads(package.envelope)
    Draft202012Validator(schema).validate(manifest)
    assert envelope["manifest_sha256"] == ir._sha(package.manifest)
    assert envelope["artifact_digest"] == ir._sha(package.archive)
    assert manifest["qualification"] == "UNQUALIFIED"
    assert manifest["assurance"]["effective_capabilities"] == []
    assert not manifest["required_tools"]
    assert manifest["command_map"]["sabsa"] == "unavailable"
    assert {"mcp", "paid-api", "native-workers", "live-script-execution"} <= set(manifest["unavailable_features"])
    files = {row["path"]: row for row in manifest["files"]}
    assert set(files) == set(members) - {"plugin.json"}

    @cache
    def source_digest(source):
        return ir._sha((ROOT / source).read_bytes())

    for path, row in files.items():
        assert row["sha256"] == ir._sha(members[path])
        sources = row["sources"]
        assert sources
        for source, digest in sources.items():
            assert source_digest(source) == digest
        assert row["source_sha256"] == (next(iter(sources.values())) if len(sources) == 1
                                        else ir._sha(ir.encode(sources)))
        if path not in {"LICENSE", "assets/logo-mark.svg"}:
            assert "projection" in row
    logo = files["assets/logo-mark.svg"]
    assert logo["canonical_ref"] == "docs/assets/images/logo-mark.svg"
    assert logo["license"] == "BSD-4-Clause"
    index = json.loads(members[f"{CATALOGUE}/index.json"])
    assert manifest["command_map"] == {command: row["A"]["support"]
                                       for command, row in index["commands"]["work"].items()}
    for kind in ("role", "workflow", "skill"):
        assert {file["canonical_id"] for file in files.values()
                if (file["canonical_id"] or "").startswith(kind + ":")} == {
                    f"{kind}:{identifier}" for identifier in index["entries"][kind]}
    category = files[f"{CATALOGUE}/categories/it-roles-quality-and-testing.md"]
    assert category["projection"]["path"] == "categories/it-roles-quality-and-testing.md"
    assert category["projection"]["sha256"] != category["sha256"]
    assert files[f"{CATALOGUE}/{ROLE_PAGE}"]["projection"]["sha256"] == ir._sha(members[f"{CATALOGUE}/{ROLE_PAGE}"])
    assert files[f"{CATALOGUE}/commands.md"]["projection"] == {"path": None, "sha256": None}


def _follow(members, source, target):
    assert target in LINK.findall(members[source].decode())
    return posixpath.normpath(posixpath.join(posixpath.dirname(source), target))


def test_markdown_only_role_skill_and_workflow_context(members):
    entry = f"{SKILL}/SKILL.md"
    categories = _follow(members, entry, "references/catalogue/categories.md")
    architecture = _follow(members, categories, "categories/it-roles-architecture.md")
    role = _follow(members, architecture, f"../roles/{ROLE}.md")
    reference = _follow(members, role, f"../{ROLE_PAGE}")
    assert b"Scope boundary" in members[reference]
    assert b"Activation" in members[reference]

    skills = _follow(members, entry, "references/catalogue/skills.md")
    workflow_skill = _follow(members, skills, "skills/it-role-workflows.md")
    workflows = _follow(members, workflow_skill, "../workflows.md")
    overview = _follow(members, workflows, "workflows/production-change/index.md")
    step = _follow(members, overview, "step-1.md")
    constraints = _follow(members, step, "constraints.md")
    assert b"route rules" in members[constraints]
    variants = [target for target in LINK.findall(members[step].decode()) if "variant" in target]
    selected = next(_follow(members, step, target) for target in variants
                    if b'"variant":"normal/aws"' in members[_follow(members, step, target)])
    assert b'"ordered_path"' in members[selected] and b'"producer_role"' in members[selected]
    assert b'"receiving_role"' in members[selected]
    assert _follow(members, selected, "../../roles/ci-cd-platform-engineer.md") in members

    guard_page = _follow(members, f"{CATALOGUE}/roles/penetration-tester-api.md",
                         "../policy/engagement-authorisation-guard.md")
    assert b"GUARD_REQUIRED" in members[f"{CATALOGUE}/roles/penetration-tester-api.md"]
    assert b"authorisation" in members[guard_page]
    commercial = f"{CATALOGUE}/roles/supplier-commercial-deal-manager.md"
    assert _follow(members, commercial, "../policy/commercial-coordinator.md") in members
    scoped = f"{CATALOGUE}/roles/business-attribute-profiler.md"
    scope_note = _follow(members, scoped, "../knowledge/business-attribute-profiler/2-scope.md")
    assert b"optional" in members[scoped] and b"scope dimension" in members[scoped]
    assert b"traceability" in members[_follow(members, scope_note, "2.md")]


def test_markdown_only_failure_and_ambiguity_data(members):
    entry = f"{SKILL}/SKILL.md"
    commands = _follow(members, entry, "references/catalogue/commands.md")
    assert b"| `sabsa` | `UNSUPPORTED_CAPABILITY` |" in members[commands]
    assert b"| `review` | `DRAFT_ONLY` |" in members[commands]
    assert b"`UNKNOWN`" in members[entry]
    assert b"`AMBIGUOUS_ROLE`" in members[entry]
    assert b"`CONTENT_UNAVAILABLE`" in members[entry]
    quality = members[f"{CATALOGUE}/categories/it-roles-quality-and-testing.md"]
    aliases = [line for line in quality.lower().splitlines() if b"sdet" in line]
    assert any(b"android-test-automation-specialist" in line for line in aliases)
    assert any(b"test-automation-engineer" in line for line in aliases)


def test_bundled_router_uses_standard_library_and_relocated_catalogue(package, tmp_path):
    with ZipFile(BytesIO(package.archive)) as packed:
        packed.extractall(tmp_path)
    root = tmp_path / CATALOGUE
    digest = ir._sha((root / "manifest.json").read_bytes())
    helper = [sys.executable, "-B", "-S", str(tmp_path / SKILL / "scripts/lite_route.py"),
              "--manifest-sha256", digest]

    def run(*args, expected_exit=0):
        result = subprocess.run([*helper, *args], cwd=tmp_path, check=False, capture_output=True)
        assert result.returncode == expected_exit, result.stderr
        return json.loads(result.stdout)

    catalogue = route.Catalogue(root, digest)
    cases = json.loads((ROOT / "tests/fixtures/web-routing/golden.json").read_bytes())
    for case in cases:
        result = catalogue.shortlist(case["query"], kind=case["kind"])
        assert set(case["expected"]) <= {row["id"] for row in result["result"]["candidates"]}
        if "status" in case:
            assert result["status"] == case["status"]
    assert catalogue.reads == [("manifest.json", (root / "manifest.json").stat().st_size),
                               ("index.json", (root / "index.json").stat().st_size)]
    result = run("context", "role", ROLE)
    assert result["status"] == "DRAFT_ONLY"
    assert [row["path"] for row in result["result"]["files"]] == [ROLE_PAGE]
    workflow = run("context", "workflow", "production-change", "--step", "1", "--variant", "normal/aws")
    assert workflow["result"]["variant_targets"]["producer_role"]["kind"] == "role"
    assert run("command", "sabsa")["status"] == "UNSUPPORTED_CAPABILITY"
    assert run("context", "skill", "governed-sabsa")["status"] == "UNSUPPORTED_CAPABILITY"
    assert run("--profile", "B1", "shortlist", ROLE, expected_exit=2)["status"] == "UNSUPPORTED_CAPABILITY"
    assert run("context", "role", ROLE, "--script-unavailable", expected_exit=2)["status"] == "UNSUPPORTED_CAPABILITY"
    assert run("context", "role", ROLE, "--references-unavailable", expected_exit=2)["status"] == "CONTENT_UNAVAILABLE"
    selected = root / ROLE_PAGE
    selected.unlink()
    selected.symlink_to(ROOT / "LICENSE")
    assert run("context", "role", ROLE, expected_exit=2)["status"] == "CONTENT_UNAVAILABLE"


@pytest.fixture(scope="module")
def build_inputs():
    return lite_package._inputs(ROOT)


@pytest.mark.parametrize("damage,code", [
    ("missing-source", "INVALID_PROVENANCE"),
    ("partial-lineage", "INVALID_PROVENANCE"),
    ("digest", "INVALID_PROVENANCE"),
    ("missing-before", "INVALID_PROVENANCE"),
    ("canonical-id", "INVALID_PROVENANCE"),
    ("duplicate-id", "DUPLICATE_ID"),
    ("duplicate-path", "PATH_COLLISION"),
])
def test_archive_rejects_bad_lite_provenance_and_collisions(build_inputs, damage, code):
    plan, adapter, options = build_inputs
    role = next(file for file in plan.files if file.canonical_id == f"role:{ROLE}")
    notice = next(file for file in plan.files if file.path == "LICENSE")
    origin = role.projection
    files = (role, notice)
    if damage == "missing-source":
        files = (replace(role, projection=replace(origin, sources=origin.sources + ("unknown.md",))), notice)
    elif damage == "partial-lineage":
        retained = tuple(path for path in origin.sources if path in dict(plan.projection_inputs))
        sources = {path: ir._sha(dict(plan.projection_inputs)[path]) for path in retained}
        files = (replace(role, source_sha256=ir._sha(ir.encode(sources)),
                         projection=replace(origin, sources=retained)), notice)
    elif damage == "digest":
        files = (replace(role, source_sha256="0" * 64), notice)
    elif damage == "missing-before":
        files = (replace(role, projection=replace(origin, content=None)), notice)
    elif damage == "canonical-id":
        files = (replace(role, canonical_id="role:business-analyst"), notice)
    elif damage == "duplicate-id":
        files += (replace(role, path=f"{CATALOGUE}/duplicate.md"),)
    else:
        files += (replace(role, path=role.path.upper()),)
    with pytest.raises(archive.PackagingError) as error:
        archive.build(replace(plan, files=files), adapter, **options)
    assert error.value.code == code


@pytest.mark.parametrize("metadata", [
    b'{"name":"jai-lite","name":"jai-other"}',
    b'{"mcp":"unexpected"}',
    b'\xff',
])
def test_lite_adapter_rejects_manipulated_metadata(build_inputs, members, metadata):
    _, adapter, _ = build_inputs
    with pytest.raises(ValueError):
        adapter.validate(dict(members, **{"plugin.json": metadata}))


def test_lite_adapter_allows_a_package_without_scripts(build_inputs):
    _, adapter, _ = build_inputs
    assert adapter.validate({
        "plugin.json": adapter.manifest(),
        "LICENSE": (ROOT / "LICENSE").read_bytes(),
        "assets/logo-mark.svg": (ROOT / "docs/assets/images/logo-mark.svg").read_bytes(),
        f"{SKILL}/SKILL.md": b"---\nname: jai-lite\ndescription: Preview\n---\nRead [reference](references/example.md).\n",
        f"{SKILL}/references/example.md": b"# Example\n",
    }) is None


def test_lite_adapter_rejects_missing_referenced_logo(build_inputs, members):
    _, adapter, _ = build_inputs
    incomplete = {path: data for path, data in members.items() if path != "assets/logo-mark.svg"}
    with pytest.raises(ValueError, match="missing JAI Lite logo"):
        adapter.validate(incomplete)


def test_cli_build_and_verify_rejects_manipulated_sidecar(package, tmp_path):
    output = tmp_path / "package.zip"
    manifest = tmp_path / "manifest.json"
    envelope = tmp_path / "envelope.json"
    build = subprocess.run([*CLI, "build", "--output", str(output)], capture_output=True, check=True)
    assert output.read_bytes() == package.archive
    emitted = json.loads(build.stdout)
    manifest.write_bytes(ir.encode(emitted["manifest"]))
    envelope.write_bytes(ir.encode(emitted["envelope"]))
    verify = [*CLI, "verify", "--archive", str(output), "--manifest", str(manifest), "--envelope", str(envelope)]
    checked = subprocess.run(verify, capture_output=True, check=True)
    assert json.loads(checked.stdout) == emitted
    tampered = json.loads(package.manifest)
    tampered["files"][1]["source_sha256"] = "0" * 64
    manifest.write_bytes(ir.encode(tampered))
    result = subprocess.run(verify, capture_output=True)
    assert result.returncode == 1
    assert b"sidecars differ" in result.stderr


@pytest.mark.parametrize("file", ["routing/compiler.py", "routing/route.py", "ir.py"])
def test_rejects_lineage_from_a_different_generator(tmp_path, file):
    root = _clone(ROOT, tmp_path / "source")
    generator = root / ".ai/setup/web" / file
    generator.write_bytes(generator.read_bytes() + b"\n# Different generator for this fixture.\n")
    with pytest.raises(ValueError, match="differs from the running generator"):
        lite_package.build_lite(root)


def test_agent_plugins_version_normalizes_canonical_month_padding(tmp_path):
    root = _clone(ROOT, tmp_path / "source")
    for path in ("VERSION", ".ai/VERSION", ".ai/runtime/VERSION"):
        (root / path).write_text("26.09.0\n")
    result = lite_package.build_lite(root)
    with ZipFile(BytesIO(result.archive)) as packed:
        assert json.loads(packed.read("plugin.json"))["version"] == "26.9.0"
    assert json.loads(result.manifest)["release"] == "26.09.0"


def test_reproducibility_and_canonical_mutation(tmp_path):
    first = _clone(ROOT, tmp_path / "first")
    relocated = _clone(first, tmp_path / "relocated")
    original = lite_package.build_lite(first)
    assert original == lite_package.build_lite(relocated)

    identity = "chief-information-officer"
    source = f".ai/skills/it-roles-executive-and-leadership/references/{identity}.md"
    marker = b"\nsynthetic role update marker.\n"
    role_source = relocated / source
    role_source.write_bytes(role_source.read_bytes() + marker)
    _regenerate(relocated)
    changed = lite_package.build_lite(relocated)
    path = f"{CATALOGUE}/references/role/{identity}.md"
    with ZipFile(BytesIO(original.archive)) as old, ZipFile(BytesIO(changed.archive)) as new:
        assert marker not in old.read(path)
        assert marker in new.read(path)
    rows = {row["path"]: row for row in json.loads(changed.manifest)["files"]}
    assert rows[path]["sources"][source] == ir._sha(role_source.read_bytes())

    sys.path.insert(0, str(ROOT / ".ai/setup"))
    from installer import desired_outputs, load_model_registry

    common, claude, codex = (tmp_path / name for name in ("common", "claude", "codex"))
    outputs, _ = desired_outputs(relocated, {"codex", "claude"}, common, claude, codex,
                                 load_model_registry(relocated)[0])
    for native in (common, claude, codex):
        assert marker in outputs[str(native / source.removeprefix(".ai/"))]
    role_source.unlink()
    role_source.symlink_to(first / source)
    with pytest.raises((ValueError, OSError)):
        lite_package.build_lite(relocated)
