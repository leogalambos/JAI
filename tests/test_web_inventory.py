# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Exercise the neutral compiler against isolated authoritative source fixtures."""

from collections import Counter
import copy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / ".ai/setup/web"
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(WEB))

import inventory
import ir
from tools.compose_role_library import compose
from tools.generate_infrastructure_guidance import render_projections

CLI = [sys.executable, "-B", str(WEB / "inventory.py")]


def _bundle(data):
    raw = ir.encode(data)
    return raw, ir.encode({
        "schema_version": ir.MANIFEST_VERSION,
        "ir_sha256": hashlib.sha256(raw).hexdigest(),
        "source_sha256": data["package"]["source_sha256"],
    })


def _clone(root, output):
    output.mkdir()
    for path in (".ai", "tools", "docs/reference", "docs/operations", "docs/architecture"):
        shutil.copytree(root / path, output / path, symlinks=True,
                        ignore=shutil.ignore_patterns("__pycache__"))
    for name in ("LICENSE", "LICENSING.md", "VERSION", "RELEASE-SCOPE.json"):
        shutil.copy2(root / name, output / name)
    logo = output / inventory.LITE_BRAND_SOURCE
    logo.parent.mkdir(parents=True)
    shutil.copy2(root / inventory.LITE_BRAND_SOURCE, logo)
    return output


@pytest.fixture(scope="module")
def compiled():
    return inventory.compile_inventory(ROOT)


@pytest.fixture
def checkout(tmp_path):
    return _clone(ROOT, tmp_path / "source")


def _regenerate(root):
    subprocess.run([sys.executable, "-B", str(root / "tools/generate_infrastructure_guidance.py")],
                   cwd=root, check=True, capture_output=True)


def test_framework_reference_is_scoped_and_pinned(compiled):
    from framework_registry import digest

    raw = (ROOT / inventory.FRAMEWORK_SOURCE).read_bytes()
    modules = json.loads(raw)
    assert compiled["sources"][inventory.FRAMEWORK_SOURCE]["sha256"] == ir._sha(raw)
    draft = inventory.framework_reference(compiled).decode()
    risk = inventory.framework_reference(compiled, "it-risk-manager").decode()
    assert "## Advisory framework selection" in risk
    for module in modules:
        assert digest(module) in draft
        assert module["source"]["edition"] in draft
        for mapping in module["mappings"]:
            assert mapping["guidance"] in draft
            if "it-risk-manager" in mapping["roles"]:
                assert mapping["guidance"] in risk
    assert inventory.framework_reference(compiled, "chief-information-officer") == b""
    assert inventory.framework_reference(compiled, "unknown") == b""
    bad = {"resources": {inventory.FRAMEWORK_SOURCE: {"content": '[{"id":"invalid"}]'}}}
    with pytest.raises(ValueError):
        inventory.framework_reference(bad)


def test_native_projection_and_typed_id_parity(compiled, tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / ".ai/setup"))
    from installer import desired_outputs

    reference = compose(ROOT)
    assert set(compiled["records"]["role"]) == set(reference.instructions)
    assert len(reference.instructions) == 322
    assert 'large-scale-data-processing-specialist' in compiled["records"]["role"]
    workflows = compiled["records"]["workflow"]
    assert len(workflows) == 30
    steps = [step for workflow in workflows.values() for step in workflow["data"]["steps"]]
    assert Counter(step["target"]["kind"] for step in steps) == {
        "role": 261, "agent": 5, "dynamic-specialist": 1, "external-human": 9,
    }
    homes = [tmp_path / group for group in ("common", "claude", "codex")]
    models = json.loads((ROOT / ".ai/runtime/models/model-registry.json").read_bytes())
    outputs, _ = desired_outputs(ROOT, {"claude", "codex"}, *homes, models)
    for path in (inventory.FRAMEWORK_SOURCE, ".ai/runtime/frameworks/registry.schema.json",
                 ".ai/runtime/frameworks/risk.schema.json", ".ai/runtime/frameworks/criteria.schema.json",
                 ".ai/runtime/tools/framework_registry.py", ".ai/runtime/tools/framework_risk.py",
                 ".ai/runtime/tools/governed_framework.py"):
        assert outputs[str(homes[0] / path.removeprefix(".ai/runtime/"))] == (ROOT / path).read_bytes()
    for role, record in compiled["records"]["role"].items():
        selected = ir.lookup(compiled, "role", role)
        raw = selected["resource"]["content"].encode()
        assert raw == reference.instructions[role] == outputs[str(homes[0] / record["reference"][4:])]
        for home in homes[1:]:
            assert hashlib.sha256(outputs[str(home / record["reference"][4:])]).hexdigest() == record["data"]["native_instruction_sha256"]
        for path in record["resources"]:
            optional = compiled["resources"][path]["content"].encode()
            assert optional == outputs[str(homes[0] / path[4:])]
    assert not list(tmp_path.iterdir())
    assert any(r["data"]["lineage"].get("context_sections") and r["resources"]
               for r in compiled["records"]["role"].values())
    assert compiled["records"]["role"]["chief-information-officer"]["data"]["lineage"]["source_kind"] == "legacy-passthrough"
    assert compiled["records"]["command"]["stats"]["data"]["aliases"] == ["jai-stats"]
    assert compiled["records"]["agent"]["workflow-author"]["export"] == "native-only"
    assert any(r["data"]["guard_agent"] == "engagement-authorisation-guard"
               for r in compiled["records"]["role"].values())


def test_independent_relocated_builds_match(checkout, tmp_path):
    relocated = _clone(checkout, tmp_path / "relocated")
    first = inventory.compile_inventory(checkout)
    second = inventory.compile_inventory(relocated)
    assert _bundle(first) == _bundle(second)
    assert first["package"]["revision"] is None
    assert first["package"]["state"] == "unversioned"
    assert str(tmp_path).encode() not in _bundle(first)[0]


def test_source_provenance_includes_documentation_only_changes(tmp_path):
    """The release's source state covers every nonignored checkout path."""
    root = tmp_path / "source"
    root.mkdir()
    subprocess.run(["git", "init", "-q", str(root)], check=True)

    def git(*args):
        return subprocess.check_output(
            ["git", "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid", *args],
            cwd=root, text=True,
        ).strip()

    (root / ".gitignore").write_text("/build/\n")
    (root / "CHANGELOG.md").write_text("Reviewed release\n")
    git("add", ".gitignore", "CHANGELOG.md")
    git("commit", "-qm", "Baseline")
    revision = git("rev-parse", "HEAD")
    assert inventory._git(root) == (revision, "clean")
    (root / "build").mkdir()
    (root / "build" / "candidate.zip").write_bytes(b"fixture")
    assert inventory._git(root) == (revision, "clean")
    (root / "CHANGELOG.md").write_text("Reviewed updated release\n")
    assert inventory._git(root) == (revision, "dirty")


def test_unversioned_source_identity_binds_draft_export_inputs(compiled, checkout):
    # A universal archive carries this identity; exercise the relocated source
    # boundary without assembling a release archive or calling a provider.
    from release_bundle import SOURCE_IDENTITY

    assert {'.ai/setup/web/distribution_naming.py', '.ai/setup/web/sabsa_draft_package.py',
            '.ai/setup/web/sabsa_draft_state.py', '.ai/setup/web/sabsa-draft-checkpoint.schema.json',
            '.ai/runtime/sabsa/governed-catalogue.json', '.ai/runtime/tools/sabsa_authoring.py'} <= inventory.BUILD_SOURCE_PATHS
    identity = {'schema_version': 'jai-universal-source-identity/1', 'package': compiled['package'],
                'build_sources': {path: ir._sha((checkout / path).read_bytes())
                                  for path in inventory.BUILD_SOURCE_PATHS}}
    (checkout / SOURCE_IDENTITY).write_bytes(ir.encode(identity))
    assert _bundle(inventory.compile_inventory(checkout)) == _bundle(compiled)
    helper = checkout / '.ai/setup/web/sabsa_draft_state.py'
    helper.write_bytes(helper.read_bytes() + b'\n# source identity mutation\n')
    with pytest.raises(ValueError, match='does not match the build input'):
        inventory.compile_inventory(checkout)


def test_projection_renderer_accepts_relocated_source_and_rejects_missing_baseline(checkout):
    composition = compose(checkout)
    entries = render_projections(composition, checkout)
    assert all(data.encode() == (ROOT / path).read_bytes() for path, data in entries.items())
    guidance = json.loads(entries[".ai/runtime/knowledge/infrastructure-role-guidance.json"])
    migrated_path = next(iter(guidance["roles"]))
    (checkout / ".ai" / migrated_path).unlink()
    with pytest.raises(OSError):
        render_projections(composition, checkout)


def test_base_edit_updates_effective_reference_and_indexes(checkout):
    original = inventory.compile_inventory(checkout)
    old = ir.lookup(original, "role", "chief-information-officer")
    path = checkout / old["record"]["reference"]
    raw = path.read_bytes()
    marker = b"\nsynthetic base role propagation.\n"
    path.write_bytes(raw + marker)
    with pytest.raises(ValueError, match="generated role projection drift"):
        inventory.compile_inventory(checkout)
    _regenerate(checkout)
    changed = inventory.compile_inventory(checkout)
    new = ir.lookup(changed, "role", "chief-information-officer")
    assert new["resource"]["content"].encode() == raw + marker
    assert new["resource"]["sha256"] != old["resource"]["sha256"]
    assert changed["sources"][old["record"]["reference"]]["sha256"] == new["resource"]["sha256"]
    before_index = ir.lookup(original, "selection-contract", "by-role-slug")
    after_index = ir.lookup(changed, "selection-contract", "by-role-slug")
    assert before_index["record"]["data_sha256"] != after_index["record"]["data_sha256"]
    assert after_index["record"]["data"]["instruction_sha256_by_role"]["chief-information-officer"] == new["resource"]["sha256"]
    assert before_index["resource"] == after_index["resource"]


def test_additive_role_and_ancestry_update_after_regeneration(checkout):
    original_roles = set(inventory.compile_inventory(checkout)['records']['role'])
    path = checkout / ".ai/role-library/roles/baseline-audit-specialist.yaml"
    fixture = ROOT / "tests/fixtures/web-inventory/specialist.yaml"
    shutil.copyfile(fixture, path)
    with pytest.raises(ValueError, match="generated role projection drift"):
        inventory.compile_inventory(checkout)
    _regenerate(checkout)
    first = inventory.compile_inventory(checkout)
    first_role = ir.lookup(first, "role", path.stem)
    assert first_role["record"]["data"]["lineage"]["ancestry"] == ["chief-information-officer"]
    assert path.relative_to(checkout).as_posix() in first_role["record"]["source_paths"]
    assert set(first['records']['role']) == original_roles | {path.stem}
    path.write_text(path.read_text().replace("Synthetic capacity", "Synthetic operational capacity"))
    _regenerate(checkout)
    second = inventory.compile_inventory(checkout)
    second_role = ir.lookup(second, "role", path.stem)
    assert second_role["resource"]["sha256"] != first_role["resource"]["sha256"]
    assert "Synthetic operational capacity" in second_role["resource"]["content"]
    assert (ir.lookup(second, "role", "chief-information-officer") ==
            ir.lookup(first, "role", "chief-information-officer"))
    assert first["package"]["source_sha256"] != second["package"]["source_sha256"]


@pytest.mark.parametrize("kind", ["duplicate", "unknown", "absolute", "unsafe", "utf8", "workflow", "protocol"])
def test_invalid_sources_fail_without_output(checkout, tmp_path, kind):
    registry = checkout / ".ai/runtime/roles.json"
    if kind == "utf8":
        registry.write_bytes(b"\xff")
    elif kind == "protocol":
        path = checkout / ".ai/runtime/protocol/governed-delivery/v1/message.schema.json"
        value = json.loads(path.read_bytes())
        value["$ref"] = "missing.schema.json#/$defs/missing"
        path.write_text(json.dumps(value))
    elif kind == "workflow":
        path = checkout / ".ai/runtime/workflows.json"
        value = json.loads(path.read_bytes())
        value["workflows"][0]["steps"][0]["slug"] = "missing-workflow-role"
        path.write_text(json.dumps(value))
    else:
        value = json.loads(registry.read_bytes())
        row = value["roles"][0]
        if kind == "duplicate":
            value["roles"].append(copy.deepcopy(row))
            value["count"] += 1
        if kind == "unknown":
            row["slug"] = "missing-role"
        if kind == "absolute":
            row["path"] = "/missing/role.md"
        if kind == "unsafe":
            row["path"] = "skills/../outside.md"
        registry.write_text(json.dumps(value))
    output = tmp_path / "should-not-exist"
    result = subprocess.run([*CLI, "compile", "--root", str(checkout), "--output", str(output)],
                            capture_output=True)
    assert result.returncode == 2, result.stderr
    assert not output.exists()


def test_symlink_rejected_even_when_target_is_regular(checkout, tmp_path):
    outside = tmp_path / "external.md"
    outside.write_text("Synthetic external fixture.")
    path = checkout / ".ai/commands/guide.md"
    path.unlink()
    path.symlink_to(outside)
    with pytest.raises(ValueError, match="symbolic link"):
        inventory.compile_inventory(checkout)


def test_private_sources_are_excluded_and_credentials_rejected(checkout):
    token = "sk-proj-" + "SyntheticOnly" * 4
    (checkout / "INBOX").mkdir()
    (checkout / "INBOX/fixture.md").write_text(token)
    isolated = inventory.compile_inventory(checkout)
    assert all("INBOX" not in p for p in isolated["sources"])
    assert token.encode() not in _bundle(isolated)[0]
    command = checkout / ".ai/commands/guide.md"
    command.write_text(command.read_text() + "\n" + token + "\n")
    with pytest.raises(ValueError, match="credential-shaped"):
        inventory.compile_inventory(checkout)


@pytest.mark.parametrize("change", ["license", "export", "resource", "typed", "provenance", "unsafe", "version"])
def test_semantic_validator_rejects_resealed_invalid_data(compiled, change):
    data = copy.deepcopy(compiled)
    role = data["records"]["role"]["chief-information-officer"]
    if change == "license":
        data["sources"]["VERSION"].pop("license")
    elif change == "export":
        role.pop("export")
    elif change == "resource":
        data["resources"][role["reference"]]["content"] += " altered"
    elif change == "typed":
        row = data["records"]["workflow"]["idea-to-production"]
        row["data"]["steps"][0]["target"] = {"kind": "agent", "id": "role-author"}
        row["data_sha256"] = hashlib.sha256(ir.encode(row["data"])).hexdigest()
    elif change == "provenance":
        role["source_paths"] = [".ai/runtime/nonexistent.json"]
    elif change == "unsafe":
        data["sources"][".ai\\path.md"] = dict(data["sources"]["VERSION"])
    elif change == "version":
        data["schema_version"] = "jai-web-build-ir/2"
    data["package"]["source_sha256"] = hashlib.sha256(ir.encode(data["sources"])).hexdigest()
    with pytest.raises(ValueError):
        ir.load(*_bundle(data))


def test_validated_lookup_preserves_exact_record_and_resource_identity(compiled):
    """Bind the selected record to its resource and reject a changed source manifest."""
    validated = ir.validate(compiled)
    assert validated is compiled
    identifier = next(iter(compiled["records"]["role"]))
    result = ir.lookup(validated, "role", identifier)
    record = compiled["records"]["role"][identifier]
    assert result["record"] is record
    assert result["resource"] is compiled["resources"][record["reference"]]
    changed = compiled | {"package": compiled["package"] | {"source_sha256": "0" * 64}}
    with pytest.raises(ValueError) as rejected:
        ir.validate(changed)
    assert str(rejected.value) == "source manifest digest mismatch"


def test_reader_rejects_stale_envelope_and_unknown_typed_id(compiled):
    raw, manifest = _bundle(compiled)
    with pytest.raises(ValueError, match="digest envelope"):
        ir.load(raw + b" ", manifest)
    with pytest.raises(ValueError, match="duplicate JSON key"):
        ir.load(raw, b'{"schema_version":"x","schema_version":"y"}')
    with pytest.raises(KeyError):
        ir.lookup(compiled, "agent", "chief-information-officer")
    with pytest.raises(KeyError):
        ir.lookup(compiled, "role", "../guide")


def test_portable_consumer_and_atomic_output(compiled, tmp_path):
    schema = json.loads((WEB / "ir.schema.json").read_bytes())
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(compiled)
    _, manifest = _bundle(compiled)
    manifest_schema = {"$ref": "#/$defs/manifest", "$defs": schema["$defs"]}
    Draft202012Validator(manifest_schema).validate(json.loads(manifest))
    output = tmp_path / "bundle"
    assert inventory.main(["compile", "--root", str(ROOT), "--output", str(output)]) == 0
    before = {item.name: item.read_bytes() for item in output.iterdir()}
    assert inventory.main(["compile", "--root", str(ROOT), "--output", str(output)]) == 2
    assert {item.name: item.read_bytes() for item in output.iterdir()} == before
    shutil.copyfile(WEB / "ir.py", tmp_path / "ir.py")
    probe = (
        "import pathlib, ir, sys; "
        "p=pathlib.Path('bundle'); "
        "d=ir.load((p/'canonical-ir.json').read_bytes(),(p/'ir-manifest.json').read_bytes()); "
        "assert ir.lookup(d,'workflow','idea-to-production')['record']['data']['key']=='idea-to-production'; "
        "assert not {'inventory','yaml','jsonschema','openai','anthropic','mcp'}.intersection(sys.modules)"
    )
    subprocess.run([sys.executable, "-S", "-B", "-c", probe], cwd=tmp_path, check=True)
    result = subprocess.run([*CLI, "lookup", "--bundle", str(output), "command", "sabsa"],
                            capture_output=True, check=True)
    assert json.loads(result.stdout)["record"]["reference"] == ".ai/commands/sabsa.md"
