# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Verify portable routing with a real IR and synthetic assurance facts."""

import copy
import json
from pathlib import Path
import posixpath
import re
import shutil
import subprocess
import sys

import pytest
from jsonschema import Draft202012Validator

from test_web_assurance import NOW, _scenario
from test_web_inventory import ROOT, WEB, _clone, _regenerate, ir, inventory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".ai/setup/web"))
from assurance.contracts import contract_manifest
from assurance.profiles import command_matrix, profile_matrix
from routing import compiler, route


def _tools(root):
    return {path.name: path.read_bytes() for path in (
        root / ".ai/setup/web/routing/route.py", root / ".ai/setup/web/ir.py",
        root / ".ai/runtime/tools/role_context_contract.py",
    )}


def _inputs(root):
    snapshot = inventory.compile_inventory(root)
    matrices = {
        "schema_version": "jai-web-design-matrices/1",
        "canonical_source_sha256": snapshot["package"]["source_sha256"],
        "profiles": profile_matrix(),
        "commands": {"work": command_matrix(snapshot, {}), "chat": command_matrix(snapshot, {}, disposition="deferred")},
    }
    return snapshot, ir._sha(ir.encode(snapshot)), matrices, _tools(root)


@pytest.fixture(scope="module")
def inputs():
    return _inputs(ROOT)


def _build(inputs):
    snapshot, digest, matrices, tools = inputs
    return compiler.build_plan(snapshot, ir_sha256=digest, matrices=matrices, tool_sources=tools)


@pytest.fixture(scope="module")
def bundle(inputs, tmp_path_factory):
    files = _build(inputs)
    root = tmp_path_factory.mktemp("routing") / "portable"
    compiler._publish(root, files)
    return root, ir._sha(files["manifest.json"]), files


@pytest.fixture
def catalogue(bundle):
    return route.Catalogue(*bundle[:2])


def _error(expected, call, *args, **kwargs):
    with pytest.raises(route.RouteError) as error:
        call(*args, **kwargs)
    assert error.value.code == expected


def test_golden(catalogue):
    corpus = json.loads((ROOT / "tests/fixtures/web-routing/golden.json").read_bytes())
    positive, passed, critical = 0, 0, 0
    for case in corpus:
        result = catalogue.shortlist(case["query"], kind=case["kind"])
        rows = result["result"]["candidates"]
        assert len(rows) <= route.MAX_CANDIDATES
        assert result["effective_profile"] is None
        found = set(case["expected"]) <= {row["id"] for row in rows}
        if case["expected"]:
            positive += 1
            passed += found
        if "status" in case:
            assert result["status"] == case["status"], case
        assert found, (case, rows)
        if case.get("critical"):
            critical += 1
            assert found and rows[0]["id"] in case["expected"]
            if "guard" in case:
                assert rows[0]["guard"] == case["guard"]
            if "selected_status" in case:
                assert rows[0]["status"] == case["selected_status"]
        assert all(row["matched"] for row in rows)
    assert passed == positive
    print(f"golden top-k: {passed}/{positive}; critical routes: {critical}/{critical}; total: {len(corpus)}")
    assert len(catalogue.reads) == 2


def test_shortlist_boundaries(catalogue):
    """Bound the result set and preserve ambiguity even when only one item is returned."""
    result = route.Catalogue.shortlist(catalogue, "sdet", limit=1)
    assert result["status"] == "AMBIGUOUS_ROLE"
    assert [row["id"] for row in result["result"]["candidates"]] == ["android-test-automation-specialist"]
    category = "it-roles-quality-and-testing"
    rows = catalogue.shortlist("test", category=category)["result"]["candidates"]
    assert rows and all(category in row["categories"] for row in rows)
    assert catalogue.shortlist("irrelevant", role_override="enterprise-architect")["result"]["candidates"][0]["id"] == "enterprise-architect"
    normalized = catalogue.shortlist("  ＥＮＴＥＲＰＲＩＳＥ　ＡＲＣＨＩＴＥＣＴ  ")
    assert [row["id"] for row in normalized["result"]["candidates"]] == ["enterprise-architect"]
    _error("INVALID_ID", catalogue.shortlist, "enterprise", role_override="Enterprise Architect")
    _error("INVALID_QUERY", catalogue.shortlist, "enterprise", limit=6)
    for query in ("$(touch sentinel)", "`touch sentinel`", "https://example.test", "a" * 513, "\udcff", "a\0b"):
        _error("INVALID_QUERY", catalogue.shortlist, query)


def test_exact_routes_and_sources(catalogue, inputs):
    snapshot = inputs[0]
    for kind in ("role", "workflow", "skill"):
        assert catalogue.index["entries"][kind].keys() == snapshot["records"][kind].keys()
        for identifier, record in snapshot["records"][kind].items():
            entry = catalogue.index["entries"][kind][identifier]
            assert entry["canonical"] is not None
            assert entry["canonical"]["record_sha256"] == record["data_sha256"]
            assert entry["reference"] in catalogue.manifest["files"]
            if kind == "workflow":
                assert [step["target"] for step in entry["steps"]] == [step["target"] for step in record["data"]["steps"]]
                for step in entry["steps"]:
                    assert step["reference"] in catalogue.manifest["files"]
                    assert all(path in catalogue.manifest["files"] for path in step["variants"].values())
    identity = "chief-information-officer"
    result = catalogue.context("role", identity)
    reference = ir.lookup(snapshot, "role", identity)["resource"]
    assert result["result"]["files"][0]["content"] == reference["content"]
    assert result["result"]["files"][0]["sha256"] == reference["sha256"]
    assert len(catalogue.reads) == 3
    assert len(ir.encode(result)) <= route.DEFAULT_BYTES


def test_scope_and_order(catalogue):
    role = "diligent-highbond-grc-specialist"
    row = catalogue.index["entries"]["role"][role]
    scope = {"activity": "evidence-workpapers", "product": "diligent-one-platform"}
    required, optional = row["knowledge"]
    ordinary = catalogue.context("role", role)
    scoped = catalogue.context("role", role, scope=scope)
    explicit = catalogue.context("role", role, scope=scope, sections=[optional["id"]])
    assert [file["path"] for file in ordinary["result"]["files"]] == [row["reference"]]
    assert [file["path"] for file in scoped["result"]["files"]] == [row["reference"], *required["files"]]
    assert [file["path"] for file in explicit["result"]["files"]] == [row["reference"], *required["files"], *optional["files"]]
    assert explicit["result"]["knowledge"][0]["id"] == required["id"]
    assert row["ancestry"]
    _error("UNSUPPORTED_CAPABILITY", catalogue.context, "role", role, sections=[optional["id"]])
    _error("INVALID_ID", catalogue.context, "role", role, scope={"task": "https://example.test"})


def test_workflow_and_ownership(catalogue, inputs):
    dynamic = catalogue.context("workflow", "semantic-to-enterprise-publication", step=1, variant="draft")
    assert dynamic["status"] == "OWNER_SELECTION_REQUIRED"
    assert dynamic["result"]["target"] == {"kind": "dynamic-specialist", "id": "owning-specialist"}
    human = catalogue.context("workflow", "semantic-to-enterprise-publication", step=5, variant="release-candidate")
    assert human["result"]["target"]["kind"] == "external-human"
    assert human["status"] == "HANDOFF_REQUIRED"
    assert catalogue.context("workflow", "semantic-to-enterprise-publication", step=2)["result"]["target"]["kind"] == "agent"
    workflow = "production-change"
    step = inputs[0]["records"]["workflow"][workflow]["data"]["steps"][0]
    result = catalogue.context("workflow", workflow, step=1, variant="normal/aws")
    contents = [file["content"] for file in result["result"]["files"]]
    assert ir._sha(ir.encode(step)) in contents[0]
    assert ir._sha(ir.encode(step["variant_bindings"]["normal/aws"])) in contents[2]
    assert inputs[0]["records"]["workflow"][workflow]["data"]["operating_profile"]["context_policy"] in contents[1]
    assert result["result"]["variant_targets"] == step["variant_targets"]["normal/aws"]
    assert len(contents) <= 3
    assert len(ir.encode(result)) <= route.DEFAULT_BYTES
    _error("INVALID_ID", catalogue.context, "workflow", workflow, step=0)
    _error("INVALID_ID", catalogue.context, "workflow", workflow, step=1, variant="../../path")


def test_variant_context_includes_only_its_actual_draft_producer(catalogue):
    roles = catalogue.index["entries"]["role"]
    result = catalogue.context("workflow", "design-to-operational-readiness", step=1, variant="aws-assessment")
    paths = [file["path"] for file in result["result"]["files"]]
    assert result["status"] == "DRAFT_ONLY"
    assert result["result"]["variant_targets"]["producer_role"]["id"] == "cloud-architect"
    assert roles["cloud-architect"]["reference"] in paths
    assert roles["solution-architect"]["reference"] not in paths
    assert roles["security-assurance-and-measurement-architect"]["reference"] not in paths
    knowledge = roles["cloud-architect"]["knowledge"]
    part = next(entry for entry in knowledge if entry["delivery"] == "optional")
    assert set(part["files"]).isdisjoint(paths)
    scope = {name: values[0] for name, values in part["scope"].items()}
    selected = catalogue.context("workflow", "design-to-operational-readiness", step=1,
                                 variant="aws-assessment", scope=scope, sections=[part["id"]],
                                 limit_bytes=route.MAX_BYTES)
    assert set(part["files"]) <= {file["path"] for file in selected["result"]["files"]}
    _error("UNSUPPORTED_CAPABILITY", catalogue.context, "workflow", "design-to-operational-readiness",
           step=1, variant="aws-assessment", sections=[part["id"]])
    _error("CONTEXT_OVERFLOW", catalogue.context, "workflow", "design-to-operational-readiness",
           step=1, variant="aws-assessment", limit_bytes=1000)


def test_large_scale_pipeline_discovery(catalogue):
    """Distinguish pipeline delivery from policy, database operations and modelling."""
    slug = 'large-scale-data-processing-specialist'
    row = catalogue.index['entries']['role'][slug]
    assert row['ancestry'] == ['data-engineer']
    for query in (slug, 'MapReduce Specialist', 'External Memory Algorithms Specialist',
                  'High-Throughput Data Processing Engineer', 'Big Data Processing Specialist',
                  'Large-Scale Batch and Stream Processing Specialist',
                  'optimize large-scale data pipelines with shuffle',
                  'optimize a data pipeline for files larger than memory',
                  'design streaming aggregation with bounded state',
                  'external sorting of large datasets', 'large CSV file processing'):
        assert catalogue.shortlist(query)['result']['candidates'][0]['id'] == slug
    for query in ('data governance policy', 'database administration', 'semantic modelling for reporting'):
        assert catalogue.shortlist(query)['result']['candidates'][0]['id'] != slug
    assert catalogue.context('role', slug)['status'] == 'HANDOFF_REQUIRED'
    _error('UNSUPPORTED_CAPABILITY', catalogue.context, 'role', slug,
           scope={'method': 'large-scale-data-processing'},
           sections=['methods/large-scale-data-processing/cost'])


def test_large_data_algorithm_selection(catalogue):
    """Find the specialist and preserve the portable execute-tier handoff."""
    slug = "large-scale-data-algorithms-engineer"
    for query in (slug, "transform a large file with bounded-memory streaming",
                  "design out-of-core processing for high-cardinality joins",
                  "join two files larger than memory", "deduplicate a 100 GB collection",
                  "document similarity detection by pairwise comparison"):
        candidates = catalogue.shortlist(query)["result"]["candidates"]
        assert candidates[0]["id"] == slug
    small = catalogue.shortlist("software engineer for a small input validation fix")
    assert small["result"]["candidates"][0]["id"] != slug
    row = catalogue.index["entries"]["role"][slug]
    assert row["ancestry"] == ["senior-software-engineer"]
    method = "large-scale-data-algorithms"
    section = f"methods/{method}/algorithm-selection"
    handoff = catalogue.context("role", slug)
    assert handoff["status"] == "HANDOFF_REQUIRED"
    assert not handoff["result"]["knowledge"]
    _error("UNSUPPORTED_CAPABILITY", catalogue.context, "role", slug,
           scope={"method": method}, sections=[section])


def test_enterprise_zero_trust_knowledge_is_task_scoped_and_preserves_role_boundaries(catalogue):
    """Expose the enterprise method to each drafting duty and retain engineering handoffs."""
    roles = catalogue.index["entries"]["role"]
    module = "methods/zero-trust/resource-access/"
    for slug in ("application-architect", "cloud-architect", "data-architect",
                 "identity-and-access-management-architect", "network-architect", "security-architect",
                 "security-assurance-and-measurement-architect", "transformation-manager"):
        row = roles[slug]
        sections = {part["id"]: part for part in row["knowledge"] if part["id"].startswith(module)}
        scoped = sections[module + "scoped-guidance"]
        transition = sections[module + "transition-and-reversal"]
        assert scoped["delivery"] == transition["delivery"] == "optional"
        assert set(scoped["scope"]["task"]) == {
            "zero-trust-migration", "zero-trust-greenfield", "zero-trust-assessment",
        }
        assert transition["scope"]["task"] == ["zero-trust-migration"]
        ordinary = catalogue.context("role", slug)
        assert set(scoped["files"]).isdisjoint(file["path"] for file in ordinary["result"]["files"])
        assessment = catalogue.context("role", slug, scope={"task": "zero-trust-assessment"},
                                       sections=[scoped["id"]], limit_bytes=route.MAX_BYTES)
        content = "\n".join(file["content"] for file in assessment["result"]["files"])
        assert "SP 800-207A" in content and "independent measurement" in content
        _error("UNSUPPORTED_CAPABILITY", catalogue.context, "role", slug,
               scope={"task": "zero-trust-assessment"}, sections=[transition["id"]])
    for slug in ("network-engineer", "cloud-security-engineer", "security-engineer"):
        assert catalogue.context("role", slug)["status"] == "HANDOFF_REQUIRED"


def test_guard_and_design_ceilings(catalogue, inputs):
    guard = "engagement-authorisation-guard"
    for role, record in inputs[0]["records"]["role"].items():
        if record["data"]["guard_agent"] != guard:
            continue
        selected = catalogue.context("role", role)
        assert selected["status"] == "GUARD_REQUIRED"
        assert selected["result"]["guard"] == guard
        assert [f["path"] for f in selected["result"]["files"]] == [f"references/role/{role}.md", f"policy/{guard}.md"]
        assert "Professional instructions remain outside" in selected["result"]["files"][0]["content"]
    protected = next((w["id"], s["step"]) for w in catalogue.index["entries"]["workflow"].values()
                     for s in w["steps"] if s["status"] == "GUARD_REQUIRED")
    selected = catalogue.context("workflow", protected[0], step=protected[1])
    assert selected["status"] == "GUARD_REQUIRED"
    assert '"does"' not in selected["result"]["files"][0]["content"]
    assert catalogue.context("role", "supplier-commercial-deal-manager")["result"]["guard"] == "commercial-coordinator"
    assert route.Catalogue.command(catalogue, "publish", profile="A")["status"] == "DRAFT_ONLY"
    assert catalogue.command("fabric-report", profile="A")["status"] == "UNSUPPORTED_CAPABILITY"
    assert catalogue.command("publish", profile="B-read")["status"] == "UNSUPPORTED_CAPABILITY"
    assert catalogue.command("guide", surface="chat")["status"] == "DEFERRED"
    assert catalogue.command("guide", profile="C", opt_in=True)["qualification"] == "UNQUALIFIED/PREVIEW"
    _error("UNSUPPORTED_CAPABILITY", catalogue.command, "guide", profile="C")


def test_markdown_and_relocation(catalogue, bundle, inputs, tmp_path):
    root, digest, files = bundle
    assert _build(inputs) == files
    relocated = tmp_path / "move-here"
    shutil.copytree(root, relocated)
    command = [sys.executable, "-S", str(relocated / "route.py"), "--manifest-sha256", digest]
    result = subprocess.run([*command, "context", "role", "enterprise-architect"], check=True, capture_output=True)
    expect = catalogue.context("role", "enterprise-architect")
    assert result.stdout == ir.encode(expect)
    invalid = subprocess.run([*command, "shortlist", b"\xff"], capture_output=True)
    assert invalid.returncode == 2 and ir._decode(invalid.stdout)["status"] == "INVALID_QUERY"
    navigation = ["SKILL.md", "categories.md", "skills.md", "workflows.md"]
    navigation += [row["navigation"] for row in catalogue.index["categories"].values()]
    for group in catalogue.index["entries"].values():
        for row in group.values():
            navigation.append(row["navigation"])
            navigation.extend(step["reference"] for step in row.get("steps", []))
    all_links = {}
    for page in set(navigation):
        destinations = re.findall(r"\]\(([^ )]+)\)", files[page].decode())
        all_links[page] = {posixpath.normpath(posixpath.join(posixpath.dirname(page), dest)) for dest in destinations}
        assert all_links[page] <= files.keys(), page
    page = "roles/enterprise-architect.md"
    assert page in all_links["categories/it-roles-architecture.md"]
    assert expect["result"]["files"][0]["path"] in all_links[page]
    assert len([name for name in files if name.endswith("/SKILL.md") or name == "SKILL.md"]) == 1
    _error("UNSUPPORTED_CAPABILITY", catalogue.context, "role", "enterprise-architect", script_available=False)
    _error("CONTENT_UNAVAILABLE", catalogue.context, "role", "enterprise-architect", references_available=False)


def test_untrusted_files_and_bounds(catalogue, bundle, tmp_path):
    for identifier in ("https://example.test", "../LICENSE", "C:/license", "/tmp/file", "missing-id"):
        _error("INVALID_ID", catalogue.context, "role", identifier)
    _error("CONTEXT_OVERFLOW", catalogue.context, "role", "enterprise-architect", limit_bytes=32)
    assert len(catalogue.reads) == 2
    root, digest, _ = bundle
    stage = tmp_path / "portable"
    shutil.copytree(root, stage)
    staged = route.Catalogue(stage, digest)
    role = "enterprise-architect"
    selected = stage / f"references/role/{role}.md"
    selected.write_bytes(selected.read_bytes() + b"x")
    _error("STALE_DIGEST", staged.context, "role", role)
    selected.unlink()
    _error("CONTENT_UNAVAILABLE", staged.context, "role", role)
    selected.symlink_to(root / selected.relative_to(stage))
    _error("CONTENT_UNAVAILABLE", staged.context, "role", role)
    manifest = copy.deepcopy(catalogue.manifest)
    for unsafe in ("../escape", "/absolute", "C:/drive", "INDEX.JSON", "index.json/child", "REFERENCES/other"):
        bad = copy.deepcopy(manifest)
        bad["files"][unsafe] = bad["files"]["index.json"]
        raw = ir.encode(bad)
        (stage / "manifest.json").write_bytes(raw)
        _error("INVALID_MANIFEST", route.Catalogue, stage, ir._sha(raw))
    raw = ir.encode({**manifest, "schema_version": "future/2"})
    (stage / "manifest.json").write_bytes(raw)
    _error("INVALID_MANIFEST", route.Catalogue, stage, ir._sha(raw))
    _error("STALE_DIGEST", route.Catalogue, stage, digest)


def test_versioned_schema(catalogue):
    raw = json.loads((WEB / "routing/route.schema.json").read_bytes())
    Draft202012Validator.check_schema(raw)
    validator = Draft202012Validator(raw)
    for item in (catalogue.manifest, catalogue.index, catalogue.shortlist("enterprise architecture"),
                 catalogue.context("workflow", "production-change", step=1, variant="normal/aws"),
                 catalogue.context("role", "enterprise-architect"), catalogue.command("guide"),
                 {"schema_version": route.RESULT, "status": "INVALID_ID", "message": "Use an exact ID."}):
        assert validator.is_valid(item), list(validator.iter_errors(item))


def test_isolated_canonical_edit(inputs, bundle, tmp_path):
    root = _clone(ROOT, tmp_path / "modified")
    identity = "chief-information-officer"
    path = root / ".ai/skills/it-roles-executive-and-leadership/references" / f"{identity}.md"
    marker = b"\nSynthetic source-change marker.\n"
    path.write_bytes(path.read_bytes() + marker)
    _regenerate(root)
    changed = _inputs(root)
    before = bundle[2][f"references/role/{identity}.md"]
    files = _build(changed)
    assert files["index.json"] != bundle[2]["index.json"]
    assert marker.strip() in files[f"references/role/{identity}.md"]
    assert marker.strip() not in before
    snapshot, digest, matrices, tools = inputs
    with pytest.raises(ValueError, match="stale canonical"):
        compiler.build_plan(snapshot, ir_sha256=changed[1], matrices=matrices, tool_sources=tools)
    with pytest.raises(ValueError, match="matrix"):
        compiler.build_plan(snapshot, ir_sha256=digest, matrices=changed[2], tool_sources=tools)


def test_verified_build_inputs(inputs, tmp_path):
    """Bind the compiled routing files to exact source and assurance inputs."""
    snapshot, digest, matrices, tools = inputs
    raw = ir.encode(matrices)
    (tmp_path / "canonical-ir.json").write_bytes(ir.encode(snapshot))
    (tmp_path / "ir-manifest.json").write_bytes(ir.encode({
        "schema_version": ir.MANIFEST_VERSION, "ir_sha256": digest,
        "source_sha256": snapshot["package"]["source_sha256"],
    }))
    matrix = tmp_path / "assurance-matrices.json"
    matrix.write_bytes(raw)
    manifests = {
        surface: contract_manifest(matrices["profiles"], commands, canonical_source=matrices["canonical_source_sha256"],
                                   policy=snapshot["sources"][".ai/runtime/policy.json"]["sha256"], artifact=ir._sha(raw))
        for surface, commands in matrices["commands"].items()
    }
    envelope = tmp_path / "assurance-manifest.json"
    envelope.write_bytes(ir.encode({"surface_manifests": manifests}))
    accepted = compiler.load_inputs(ROOT, tmp_path, tmp_path)
    assert accepted == (snapshot, digest, matrices, tools)
    files = compiler.build_plan(snapshot, ir_sha256=digest, matrices=matrices, tool_sources=tools)
    assert files == _build(accepted)
    assert files["route.py"] == tools["route.py"]
    matrix.write_bytes(raw + b" ")
    with pytest.raises(ValueError):
        compiler.load_inputs(ROOT, tmp_path, tmp_path)


def test_dummy_consumer_uses_existing_assurance(catalogue, inputs):
    """A read decision applies only to the exact selected object and current evidence."""
    matrices = inputs[2]
    selected = route.Catalogue.context(catalogue, "role", "enterprise-architect", profile="B-read")
    assert selected["manifest_sha256"] == catalogue.manifest_sha256
    request, facts = _scenario("B-read", "jai_get_contract")
    digest = ir._sha(ir.encode(selected))
    request.update(object="enterprise-architect", payload_sha256=digest)
    facts["actor"]["object"] = request["object"]
    facts["scope"].update(source=catalogue.index["source_sha256"], surface="work", policy=catalogue.manifest["policy_sha256"])
    facts["policy"]["digest"] = facts["scope"]["policy"]
    for proof in facts["evidence"]:
        proof["scope"] = dict(facts["scope"])
    def decide(result=selected, action=request, context=facts, now=NOW):
        return compiler.evaluate_access(catalogue, result, action, context, now=now, matrices=matrices, surface="work")
    current = compiler.evaluate_access(catalogue, selected, request, facts, now=NOW, matrices=matrices,
                                       surface="work")
    assert current["outcome"] == "allow", current
    assert decide(now=NOW + 21)["outcome"] in {"blocked", "deny"}
    assert decide(context={**facts, "evidence": []})["outcome"] in {"blocked", "deny"}
    assert decide(action={**request, "payload_sha256": "malformed"})["outcome"] in {"blocked", "deny"}
    assert decide(action={**request, "profile": "B1"})["reason"] == "SELECTION_BINDING_MISMATCH"
    assert decide(action={**request, "operation": "release"})["outcome"] in {"blocked", "deny"}
    assert decide(result={**selected, "manifest_sha256": "0"*64})["reason"] == "SELECTION_BINDING_MISMATCH"


@pytest.mark.parametrize(("workflow", "variant"), [
    ("design-to-operational-readiness", "terraform-readiness"),
    ("data-product-delivery", "nonpersonal"),
])
def test_selected_variant_restricts_advisory_base_step(catalogue, workflow, variant):
    result = catalogue.context("workflow", workflow, step=2, variant=variant)
    assert result["status"] == "HANDOFF_REQUIRED"
    path = catalogue.index["entries"]["workflow"][workflow]["steps"][1]["variants"][variant]
    page = next(file["content"] for file in result["result"]["files"] if file["path"] == path)
    assert '"status":"HANDOFF_REQUIRED"' in page
