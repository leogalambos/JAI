# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Verify Modular projection, coverage, capacity, lineage and exact import layouts."""

from collections import Counter
from copy import deepcopy
from io import BytesIO
import json
from pathlib import Path
from posixpath import dirname, join, normpath, relpath
import re
import subprocess
import sys
from zipfile import ZipFile

import pytest
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / ".ai/setup/web"
sys.path.insert(0, str(WEB))

import lite_modular as modular
import lite_package as lite
from routing import route


@pytest.fixture(scope="module")
def canonical():
    """Load the same routing projection consumed by Complete."""
    return lite._projection(ROOT)


@pytest.fixture(scope="module", params=modular._TARGETS)
def export(request):
    """Build all three complete families without provider access."""
    target = request.param
    version, files = modular.build_export(ROOT, target=target)
    suffix = "-" + target
    stem = f"jai-lite-modular-{version}{suffix}"
    return target, files, json.loads(files[stem + ".catalogue.json"])


def _members(raw):
    with ZipFile(BytesIO(raw)) as zipped:
        return {member.filename: zipped.read(member) for member in zipped.infolist()}


def _structured(text):
    return [json.loads(block) for block in re.findall(rb"^\x60{3}json\n(.*?)^\x60{3}", text, re.M | re.S)]


def _reader(files, module, directory):
    members = _members(files[module["archive"]])
    prefix = next(key.removesuffix("manifest.json") for key in members if key.endswith("catalogue/manifest.json"))
    for name, raw in members.items():
        if name.startswith(prefix):
            target = directory / name.removeprefix(prefix)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(raw)
    return route.Catalogue(directory, modular.ir._sha(members[prefix + "manifest.json"]))


def test_family_coverage_layout_and_lineage(export, canonical):
    """Compare every shipped identity, guard, step and variant to Complete."""
    target, files, catalogue = export
    observed = {kind: Counter() for kind in canonical.index["entries"]}
    schema = Draft202012Validator(json.loads((WEB / "package.schema.json").read_bytes()))
    names = set()
    for module in catalogue["modules"]:
        path = module["archive"]
        assert path == f'jai-lite-modular-{module["id"]}-{catalogue["release"]}-{target}.zip'
        name = module["skill_name"]
        assert name not in names and name.startswith("jai-lite-modular-")
        names.add(name)
        members = _members(files[path])
        assert len(members) == module["members"] <= catalogue["policy"]["max_members"] <= 100
        assert module["capacity_warning"] == (len(members) >= catalogue["policy"]["warn_members"])
        assert sum(map(len, members.values())) == module["uncompressed_bytes"]
        assert len(files[path]) == module["archive_bytes"]
        assert module["archive_sha256"] == modular.ir._sha(files[path])
        stem = path.removesuffix(".zip")
        manifest = json.loads(files[stem + ".manifest.json"])
        schema.validate(manifest)
        envelope = json.loads(files[stem + ".envelope.json"])
        assert envelope["manifest_sha256"] == modular.ir._sha(files[stem + ".manifest.json"])
        assert envelope["artifact_digest"] == module["archive_sha256"]
        declared = {file["path"]: file for file in manifest["files"]}
        qualified = manifest["provider_manifest"]
        if target == "chatgpt":
            root = f"skills/{name}/"
            assert json.loads(members["plugin.json"])["name"] == name
            assert set(members) - set(declared) == {qualified["path"]} == {"plugin.json"}
        elif target == "claude":
            root = name + "/"
            assert qualified is None and set(members) == set(declared)
            assert all(member.startswith(root) for member in members)
            assert root + "LICENSE" in members
        else:
            root = ""
            assert qualified is None and set(members) == set(declared)
            assert members["LICENSE.txt"] == (ROOT / "LICENSE").read_bytes()
            assert all(path.count("/") <= 2 for path in members)
            assert len(members) <= 90 and len(files[path]) <= 50_000_000
            assert max(map(len, members.values())) <= 25_000_000
            assert len(members["SKILL.md"].decode()) <= 20_000
        assert f"name: {name}".encode() in members[root + "SKILL.md"]
        assert b"OUT_OF_SCOPE" in members[root + "SKILL.md"]
        licence = {"chatgpt": "LICENSE", "claude": root + "LICENSE", "copilot": "LICENSE.txt"}[target]
        assert members[licence] == (ROOT / "LICENSE").read_bytes()
        catalogue_path = root + "references/catalogue/"
        logical_prefix = f"skills/{name}/references/catalogue/"
        paths = {row["logical_path"].removeprefix(logical_prefix): row["path"].removeprefix(catalogue_path)
                 for row in declared.values() if row["logical_path"].startswith(logical_prefix)}
        index = json.loads(members[catalogue_path + "index.json"])
        assert index["commands"] == canonical.index["commands"]
        assert index["guards"] == {key: value | {"path": paths[value["path"]]}
                                    for key, value in canonical.index["guards"].items()}
        for kind, entries in index["entries"].items():
            observed[kind].update(entries.keys())
            for key, row in entries.items():
                original = canonical.index["entries"][kind][key]
                assert row["canonical"] == original["canonical"]
                assert row["status"] == original["status"]
                if kind == "role":
                    assert row["knowledge"] == [part | {"files": [paths[path] for path in part["files"]]}
                                                for part in original["knowledge"]]
                    assert row["reference"] == row["navigation"]
                    for part in original["knowledge"]:
                        for reference in part["files"]:
                            expected = canonical.projected[reference]
                            if target == "copilot":
                                def replace(match):
                                    dest = normpath(join(dirname(reference), match[1].decode()))
                                    moved = paths.get(dest)
                                    if moved:
                                        relative = relpath(moved, dirname(paths[reference]) or ".")
                                        return b"](" + relative.encode() + b")"
                                    return match[0]
                                expected = re.sub(rb'\]\(([^)#]+)\)', replace, expected)
                            assert members[catalogue_path + paths[reference]] == expected
                    projection = declared[catalogue_path + row["reference"]]["projection"]
                    assert projection["components"][original["reference"]] == modular.ir._sha(
                        canonical.projected[original["reference"]])
                elif kind == "workflow":
                    assert modular._workflow_roles(row) <= index["entries"]["role"].keys()
                    assert len(row["steps"]) == len(original["steps"])
                    for step, original_step in zip(row["steps"], original["steps"]):
                        assert step["status"] == original_step["status"]
                        assert step["variant_targets"] == original_step["variant_targets"]
                        assert step["guards"] == [paths[path] for path in original_step["guards"]]
                        assert step["variants"] == dict.fromkeys(original_step["variants"], step["reference"])
                        expected = [original_step["reference"], *original_step["variants"].values()]
                        assert _structured(members[catalogue_path + step["reference"]]) == [
                            block for reference in expected for block in _structured(canonical.projected[reference])
                        ]
        assert set(manifest["role_ids"]) == set(index["entries"]["role"])
        assert set(manifest["workflow_ids"]) == set(index["entries"]["workflow"])
    for kind, counts in observed.items():
        assert counts.keys() == canonical.index["entries"][kind].keys()
        assert catalogue["coverage"][kind]["copies"] == sum(counts.values())
        assert catalogue["coverage"][kind]["duplicated"] == {key: count for key, count in counts.items() if count > 1}
    assert observed["workflow"] == dict.fromkeys(canonical.index["entries"]["workflow"], 1)


def test_copilot_config_files_and_local_script_resolution(export, tmp_path):
    """Configuration capacity uses actual ZIPs and the packaged reader runs locally."""
    target, files, catalogue = export
    if target != "copilot":
        return
    import lite_copilot_config as config

    generated = config.build_configs(catalogue)
    assert generated == {name: files[name] for name in generated}
    for row in catalogue["modules"]:
        with ZipFile(BytesIO(files[row["archive"]])) as bundle:
            assert len(bundle.infolist()) == row["members"]
        assert row["archive"].removesuffix(".zip") + ".conf" in generated
    example = next(row for row in catalogue["modules"] if row["id"] == "architecture")
    with ZipFile(BytesIO(files[example["archive"]])) as bundle:
        bundle.extractall(tmp_path)
    manifest = tmp_path / "references/catalogue/manifest.json"
    result = subprocess.run([sys.executable, "-E", "-S", str(tmp_path / "scripts/lite_route.py"),
                             "--manifest-sha256", modular.ir._sha(manifest.read_bytes()),
                             "context", "role", "enterprise-architect"],
                            capture_output=True, check=True)
    result = json.loads(result.stdout)
    assert result["qualification"] == "UNQUALIFIED/PREVIEW"
    assert result["result"]["files"]


def test_portable_routing_keeps_scoped_reads_and_missing_capability_handoffs(export, tmp_path):
    """A portable reader opens matching knowledge only and reports module scope."""
    _, files, catalogue = export
    row = next(item for item in catalogue["modules"] if item["id"] == "architecture")
    reader = _reader(files, row, tmp_path)
    role = reader.index["entries"]["role"]["cloud-architect"]
    part = next(entry for entry in role["knowledge"] if entry["delivery"] == "optional")
    scope = {name: values[0] for name, values in part["scope"].items()}
    assert not reader.context("role", role["id"], scope=scope)["result"]["knowledge"]
    result = reader.context("role", role["id"], scope=scope, sections=[part["id"]])
    assert [entry["id"] for entry in result["result"]["knowledge"]] == [part["id"]]
    assert set(part["files"]) <= {entry["path"] for entry in result["result"]["files"]}
    assert reader.shortlist("qqqzzzxxyy")["status"] == "OUT_OF_SCOPE"
    with pytest.raises(route.RouteError) as error:
        reader.context("workflow", "production-change")
    assert error.value.code == "OUT_OF_SCOPE"

    service = next(item for item in catalogue["modules"] if item["id"] == "service-design")
    reader = _reader(files, service, tmp_path / "service")
    workflow = "design-to-operational-readiness"
    base = reader.context("workflow", workflow, step=1)
    assert len(_structured(base["result"]["files"][0]["content"].encode())) == 1
    selected = reader.context("workflow", workflow, step=1, variant="aws-assessment")
    document = selected["result"]["files"][0]
    blocks = _structured(document["content"].encode())
    assert len(blocks) == 2 and blocks[1]["variant"] == "aws-assessment"
    assert document["member_sha256"] == reader.manifest["files"][document["path"]]["sha256"]
    assert document["sha256"] == modular.ir._sha(document["content"].encode())
    paths = {file["path"] for file in selected["result"]["files"]}
    roles = reader.index["entries"]["role"]
    assert roles["cloud-architect"]["reference"] in paths
    assert roles["solution-architect"]["reference"] not in paths
    schema = Draft202012Validator(json.loads((WEB / "routing/route.schema.json").read_bytes()))
    schema.validate(reader.index)
    schema.validate(selected)
    dependency = next(key for key, row in reader.index["entries"]["role"].items() if
                      row["module_role"] == "workflow-dependency")
    assert reader.shortlist(dependency)["result"]["candidates"][0]["module_role"] == "workflow-dependency"
    skill = reader.context("skill", "it-role-workflows")["result"]["files"][0]["content"]
    assert skill.count("## Source skill ") == 1
    assert "## Source skill it-role-workflows" in skill

    malformed = deepcopy(reader.index)
    step = malformed["entries"]["workflow"][workflow]["steps"][0]
    step["sections"]["base"][1] += 1
    with pytest.raises(route.RouteError, match="Invalid index"):
        route._validate_metadata(reader.manifest, malformed)


def test_partition_keeps_existing_roles_when_new_canonical_items_are_added(canonical):
    """A new workflow receives its own stable slot and new roles follow their category."""
    policy, _, _ = modular._policy(ROOT, None)
    partition = modular._partition(canonical.index, policy)
    changed = deepcopy(canonical.index)
    workflows = changed["entries"]["workflow"]
    workflows["synthetic-new-delivery"] = workflows["production-change"]
    roles = changed["entries"]["role"]
    roles["synthetic-technical-architect"] = roles["enterprise-architect"]
    after = modular._partition(changed, policy)
    assert after["architecture"].roles == partition["architecture"].roles | {"synthetic-technical-architect"}
    assert after["workflow-synthetic-new-delivery"].workflows == {"synthetic-new-delivery"}
    assert all(after[key].workflows == before.workflows for key, before in partition.items())


def test_application_security_methods_and_product_profiles(export, tmp_path):
    """Expose advisory profiles while retaining the execution-tier handoff."""
    _, files, catalogue = export
    module = next(row for row in catalogue['modules'] if row['id'] == 'application-security')
    assert set(module['workflows']) == {'application-security-control-assurance', 'dast-control-assurance'}
    manifest = json.loads(files[module['archive'].removesuffix('.zip') + '.manifest.json'])
    assert any(row['canonical_ref'] == '.ai/skills/it-role-workflows/references/dast-methodology.md'
               for row in manifest['files'])
    reader = _reader(files, module, tmp_path)
    members = _members(files[module['archive']])
    for role, product, query, profile, workflow in (
        ('static-application-security-testing-specialist', 'sonarqube', 'SonarQube source analysis',
         'sonarqube-sast-profile.md', 'application-security-control-assurance'),
        ('dynamic-application-security-testing-specialist', 'webinspect', 'OpenText WebInspect',
         'webinspect-dast-profile.md', 'dast-control-assurance'),
        ('software-composition-analysis-specialist', 'jfrog-xray', 'JFrog Xray',
         'xray-sca-profile.md', 'application-security-control-assurance'),
    ):
        assert module['roles'][role]['primary']
        assert reader.shortlist(role, kind='role')['result']['candidates'][0]['id'] == role
        assert reader.shortlist(query, kind='role')['result']['candidates'][0]['id'] == role
        assert reader.shortlist(product.replace('-', ' '), kind='role')['result']['candidates'][0]['id'] == role
        record = reader.index['entries']['role'][role]
        assert 'application-security-engineer' in record['ancestry']
        assert record['status'] == 'HANDOFF_REQUIRED' and not record['knowledge']
        with pytest.raises(route.RouteError) as error:
            reader.context('role', role, scope={'product': product})
        assert error.value.code == 'UNSUPPORTED_CAPABILITY'
        source = lite.inventory.ROLE_ASSESSMENT_REFERENCES[profile]
        declared = next(row for row in manifest['files'] if row['canonical_ref'] == source)
        assert members[declared['path']] == (ROOT / source).read_bytes()
        context = reader.context('workflow', workflow, step=1)
        assert any(profile in entry['content'] for entry in context['result']['files'])


def test_over_budget_modules_report_semantic_partition_inputs(tmp_path):
    """Reject a complete workflow or category over budget without writing an archive."""
    policy, _, _ = modular._policy(ROOT, None)
    path = tmp_path / "policy.json"
    policy.update(max_members=20, warn_members=19)
    path.write_text(json.dumps(policy))
    with pytest.raises(ValueError, match=r"architecture: .* ZIP members exceed .*workflow dependencies.*"
                                         r"Scoped knowledge members.*intact workflow.*ancestry branch"):
        modular.build_export(ROOT, modules=("architecture",), policy_path=path)
    policy["max_members"] = 101
    path.write_text(json.dumps(policy))
    with pytest.raises(ValueError, match=r"max_members <= 100"):
        modular.build_export(ROOT, policy_path=path)


def test_verify_requires_the_exact_archive_and_sidecars(tmp_path):
    """The verifier detects altered bytes and treats the export as one file set."""
    args = ["--root", str(ROOT), "verify", "--directory", str(tmp_path), "--module", "leadership"]
    _, files = modular.build_export(ROOT, modules=("leadership",))
    for name, data in files.items():
        (tmp_path / name).write_bytes(data)
    assert modular.main(args) == 0
    sidecar = next(name for name in files if name.endswith(".envelope.json"))
    (tmp_path / sidecar).write_bytes(b"{}")
    assert modular.main(args) == 1


def test_itsm_specialist_scope_and_product_references(export, tmp_path):
    """Qualify exact ITSM discovery and advisory reference provenance in each layout."""
    _, files, catalogue = export
    module = next(row for row in catalogue['modules'] if row['id'] == 'itsm-platform')
    workflow = 'itsm-platform-and-configuration-assurance'
    assert set(module['workflows']) == {workflow}
    reader = _reader(files, module, tmp_path)
    for slug, parent, availability in (
        ('itsm-platform-specialist', 'platform-engineer', 'HANDOFF_REQUIRED'),
        ('cmdb-and-service-mapping-specialist', 'configuration-manager', 'DRAFT_ONLY'),
        ('itsm-integration-and-automation-specialist', 'integration-architect', 'DRAFT_ONLY'),
    ):
        assert module['roles'][slug]['primary']
        assert reader.shortlist(slug, kind='role')['result']['candidates'][0]['id'] == slug
        record = reader.index['entries']['role'][slug]
        assert parent in record['ancestry']
        assert record['status'] == availability
    assert reader.shortlist(workflow, kind='workflow')['result']['candidates'][0]['id'] == workflow
    manifest = json.loads(files[module['archive'].removesuffix('.zip') + '.manifest.json'])
    for name in lite.inventory.ASSESSMENT_REFERENCES[workflow]:
        source = lite.inventory.ROLE_ASSESSMENT_REFERENCES[name]
        declared = next(row for row in manifest['files'] if row['canonical_ref'] == source)
        assert _members(files[module['archive']])[declared['path']] == (ROOT / source).read_bytes()
    context = reader.context('workflow', workflow, step=1)
    assert all(any(name in entry['content'] for entry in context['result']['files'])
               for name in lite.inventory.ASSESSMENT_REFERENCES[workflow])
