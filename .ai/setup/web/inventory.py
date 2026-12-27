#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Compile provider-neutral build inventory from the maintained JAI source tree."""

from __future__ import annotations

import argparse
import json
from collections import defaultdict
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tempfile

import ir

_ROOT = Path(__file__).resolve().parents[3]
_RUNTIME = ".ai/runtime/"
_LIBRARY = ".ai/role-library/"
_ROLES = _RUNTIME + "roles.json"
_WORKFLOWS = _RUNTIME + "workflows.json"
_POLICY = _RUNTIME + "policy.json"
_CONTRACTS = _RUNTIME + "artifacts/contracts/role-deliverables.v3.json"
_AGENTS = _RUNTIME + "agents/agent-contracts.json"
_SCHEMA = _RUNTIME + "schema/schema-registry.json"
_ACCEPTANCE = _RUNTIME + "content/workflow-acceptance.json"
_BINDINGS = _RUNTIME + "content/migrations/26.10.5-binding-map.json"
_VENDOR = _RUNTIME + "ea/vendor/archimate-3.2/"
_RELEASE = "RELEASE-SCOPE.json"
_RELEASE_SCHEMA = _RUNTIME + "schema/release-scope.schema.json"
_PROJECT_LICENSE = "BSD-4-Clause"
LITE_BRAND_SOURCE = "docs/assets/images/logo-mark.svg"
FRAMEWORK_SOURCE = _RUNTIME + "frameworks/modules.json"
# Advisory assessment requires local evidence guidance when external fetches are unavailable.
ASSESSMENT_REFERENCE_ROOT = ".ai/skills/it-role-workflows/references/"
# Explicit advisory references for specialist engineering handoffs. The sources
# remain owned by the composed method/product knowledge library.
ROLE_ASSESSMENT_REFERENCES = {
    "itsm-platform-evidence.md": _LIBRARY + "knowledge/methods/itsm/itsm-platform-evidence.md",
    "itsm-cmdb-evidence.md": _LIBRARY + "knowledge/methods/itsm/itsm-cmdb-evidence.md",
    "itsm-integration-evidence.md": _LIBRARY + "knowledge/methods/itsm/itsm-integration-evidence.md",
    "servicenow-itsm-profile.md": _LIBRARY + "knowledge/products/servicenow/itsm/platform-profile.md",
    "jira-service-management-profile.md": _LIBRARY + "knowledge/products/atlassian/jira-service-management/platform-profile.md",
    "bmc-helix-itsm-profile.md": _LIBRARY + "knowledge/products/bmc/helix-itsm/platform-profile.md",
    "sast-evidence.md": _LIBRARY + "knowledge/methods/application-security/sast-evidence.md",
    "dast-evidence.md": _LIBRARY + "knowledge/methods/application-security/dast-evidence.md",
    "sca-evidence.md": _LIBRARY + "knowledge/methods/application-security/sca-evidence.md",
    "sonarqube-sast-profile.md": _LIBRARY + "knowledge/products/sonarsource/sonarqube/sast-profile.md",
    "webinspect-dast-profile.md": _LIBRARY + "knowledge/products/opentext/webinspect/dast-profile.md",
    "xray-sca-profile.md": _LIBRARY + "knowledge/products/jfrog/xray/sca-profile.md",
}
_COMMON_ASSESSMENT_REFERENCES = (
    "technical-security-evidence-assessment.md", "technical-security-evidence-methods.v1.json",
)
ASSESSMENT_REFERENCES = {
    "itsm-platform-and-configuration-assurance": (
        "itsm-platform-evidence.md", "itsm-cmdb-evidence.md", "itsm-integration-evidence.md",
        "servicenow-itsm-profile.md", "jira-service-management-profile.md", "bmc-helix-itsm-profile.md"),
    "dast-control-assurance": ("dast-methodology.md", "dast-evidence.md", "webinspect-dast-profile.md"),
    "application-security-control-assurance": ("sast-evidence.md", "sca-evidence.md",
        "sonarqube-sast-profile.md", "xray-sca-profile.md"),
    "technical-security-evidence-assessment": _COMMON_ASSESSMENT_REFERENCES,
    "network-security-segmentation-assessment": (*_COMMON_ASSESSMENT_REFERENCES,
        "network-segmentation-methods.md", "banking-ict-assessment-applicability.md"),
    "fraud-monitoring-platform-security-assessment": (*_COMMON_ASSESSMENT_REFERENCES,
        "fraud-monitoring-assessment-method.md", "banking-ict-assessment-applicability.md",
        "feedzai-assessment-profile.md", "feedzai-assessment-profile.v1.json"),
}
_PORTABLE_ASSESSMENT_DATA = frozenset(
    ASSESSMENT_REFERENCE_ROOT + name for names in ASSESSMENT_REFERENCES.values()
    for name in names if name.endswith(".json")
)
_RUNTIME_FILES = {
    "tools/framework_registry.py", "tools/framework_risk.py", "tools/governed_framework.py",
    "frameworks/registry.schema.json", "frameworks/risk.schema.json", "frameworks/criteria.schema.json",
    "fabric/fabric.py", "tools/artifacts.py", "tools/content_spec.py", "tools/content_workflow.py",
    "tools/governed_claude_transport.py", "tools/governed_claude_mcp_bridge.py",
    "tools/governed_codex_carrier.py", "tools/governed_delivery.py",
    "tools/governed_dispatch.py", "tools/governed_local_budget.py", "tools/governed_native.py",
    "tools/governed_native_provider.py", "tools/governed_routing.py", "tools/governed_sabsa.py",
    "tools/governed_sabsa_baseline.py", "tools/governed_sabsa_entry.py", "tools/governed_workflow.py", "tools/lifecycle.py",
    "tools/operator_actions.py", "tools/operator_keys.py", "tools/publication.py",
    "tools/repository.py", "tools/role_context_contract.py", "tools/sabsa_baseline.py", "tools/schema_check.py",
    "tools/schema_resolver.py", "tools/workflow_role_selection.py", "tools/workflow_specialist_profiles.py",
    "models/model-registry.json", "knowledge/infrastructure-role-guidance.json",
    "policy/managed-policy.json", "artifacts/contracts/commercial-specialists.native-v3.json",
    "artifacts/contracts/role-deliverables.v2.json",
}
# These build-time inputs affect portable exports even when absent from their catalogues.
BUILD_SOURCE_PATHS = frozenset({
    ".ai/setup/web/adapters/chatgpt.py", ".ai/setup/web/adapters/work_references.py",
    ".ai/setup/web/assurance/contracts.py", ".ai/setup/web/assurance/contract.schema.json",
    ".ai/setup/web/assurance/profiles.py", ".ai/setup/web/inventory.py",
    ".ai/setup/web/ir.py", ".ai/setup/web/ir.schema.json", ".ai/setup/web/lite_package.py",
    ".ai/setup/web/distribution_naming.py",
    ".ai/setup/web/lite_modular.py", ".ai/setup/web/lite-modular-policy.json",
    ".ai/setup/web/sabsa_draft_package.py", ".ai/setup/web/sabsa_draft_state.py",
    ".ai/setup/web/sabsa-draft-checkpoint.schema.json", ".ai/runtime/sabsa/governed-catalogue.json",
    ".ai/runtime/tools/sabsa_authoring.py", ".ai/runtime/sabsa/baseline-delivery-profile.json",
    ".ai/setup/web/adapters/standalone_skill.py", ".ai/setup/web/adapters/copilot.py",
    ".ai/setup/web/lite_copilot_config.py",
    ".ai/setup/web/adapters/copilot_agent.py", ".ai/setup/web/adapters/copilot_assets/color.png",
    ".ai/setup/web/adapters/copilot_assets/outline.png",
    ".ai/setup/web/packaging_archive.py", ".ai/setup/web/package.schema.json",
    ".ai/setup/web/routing/compiler.py", ".ai/setup/web/routing/route.py",
    ".ai/setup/web/routing/route.schema.json", ".ai/runtime/tools/provider_projection.py",
    ".ai/runtime/tools/release_bundle.py", "tools/compose_role_library.py",
    "tools/generate_infrastructure_guidance.py",
})
_SCOPE_SECTIONS = re.compile(rb"(?m)^## ([12])[.)] [^\n]+\n")
_HEADING = re.compile(rb"(?m)^## ")
_REL_LINK = re.compile(r"\]\(<?((?:\.{1,2}/|references/|knowledge/)[^>)\s#]+)")
_CAPS = {"advise": set(), "author": {"materialize"}, "inspect": {"measure"},
         "execute": {"materialize", "measure"}}


def _local_imports():
    # Build modules come from this compiler's checkout, never from the input tree or a user home.
    directories = [str(_ROOT / name) for name in ("tools", ".ai/runtime/tools")]
    sys.path[:0] = [directory for directory in directories if directory not in sys.path]
    from compose_role_library import compose
    from content_workflow import load_bindings
    from generate_infrastructure_guidance import render_projections
    from release_bundle import _read_resource
    from schema_resolver import release_scope
    from provider_projection import split_frontmatter
    return compose, load_bindings, render_projections, _read_resource, release_scope, split_frontmatter


class _Sources:
    def __init__(self, root, reader):
        self.root = root
        self.reader = reader
        self.manifest = {}
        self.raw = {}
        self.resources = {}
        self.records = {kind: {} for kind in sorted(ir.KINDS)}

    def read(self, path, *, license_id=_PROJECT_LICENSE, export="reference-only"):
        ir._path(path)
        if path not in self.raw:
            raw, _ = self.reader(self.root, path)
            ir._text(raw.decode("utf-8"))
            self.raw[path] = raw
            self.manifest[path] = {"sha256": ir._sha(raw), "bytes": len(raw), "license": license_id, "export": export}
        elif self.manifest[path]["license"] != license_id:
            raise ValueError(f"conflicting source license for {path}")
        return self.raw[path]

    def document(self, path):
        return ir._decode(self.read(path))

    def dir(self, path, suffixes, *, recursive=True):
        ir._path(path)
        for parent in PurePosixPath(path).parents:
            if (self.root / parent).is_symlink():
                raise ValueError(f"symbolic link in source directory {path}")
        directory = self.root / path
        if directory.is_symlink() or not directory.is_dir():
            raise ValueError(f"unsafe or missing source directory {path}")

        def fail(error):
            raise error

        for base, directories, files in os.walk(directory, followlinks=False, onerror=fail):
            for name in sorted(directories + files):
                child = Path(base) / name
                if child.is_symlink():
                    raise ValueError(f"symbolic link in source directory {child.relative_to(self.root)}")
                if child.name == "__pycache__":
                    continue
                ir._path(child.relative_to(self.root).as_posix())
            directories[:] = sorted(n for n in directories if recursive and n != "__pycache__")
            for name in sorted(files):
                file = Path(base) / name
                if file.suffix in suffixes:
                    yield file.relative_to(self.root).as_posix()

    def asset(self, path, *, export="candidate", license_id=_PROJECT_LICENSE, include=True):
        raw = self.read(path, license_id=license_id, export=export)
        if path.endswith(".json"):
            ir._decode(raw)
        # A first read may have been for validation only. A declared resource supplies its export decision.
        existing = self.resources.get(path)
        if existing:
            if existing["export"] != export or (existing["content"] is not None) != include:
                raise ValueError(f"conflicting resource decision for {path}")
            return path
        self.manifest[path]["export"] = export
        self.resources[path] = {
            **self.manifest[path], "origin": "source", "source_paths": [path],
            "content": raw.decode() if include else None,
        }
        return path

    def derived(self, path, raw, sources):
        ir._path(path)
        row = {
            "origin": "derived", "source_paths": sorted(set(sources)), "sha256": ir._sha(raw),
            "bytes": len(raw), "content": ir._text(raw.decode()), "license": _PROJECT_LICENSE,
            "export": "candidate",
        }
        if path in self.resources and self.resources[path] != row:
            raise ValueError(f"conflicting derived resource provenance for {path}")
        self.resources[path] = row
        return path

    def record(self, kind, identifier, data, sources, *, reference=None, resources=(), export="reference-only"):
        ir._identifier(identifier)
        entries = self.records[kind]
        if identifier in entries:
            raise ValueError(f"duplicate {kind} identity {identifier}")
        entries[identifier] = {
            "source_paths": sorted(set(sources)), "reference": reference,
            "resources": sorted(set(resources) | ({reference} if reference else set())),
            "data": data, "data_sha256": ir._sha(ir.encode(data)), "export": export,
        }


def _index(rows, key, label):
    result = {}
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"missing or invalid {label} registry")
    for row in rows:
        identifier = row[key]
        ir._identifier(identifier)
        if identifier in result:
            raise ValueError(f"duplicate {label} identity {identifier}")
        result[identifier] = row
    return result


def _span(raw, start, end):
    return {"start": start, "end": end, "sha256": ir._sha(raw[start:end])}


def _role_sections(raw):
    sections = {}
    for match in _SCOPE_SECTIONS.finditer(raw):
        name = "scope" if match[1] == b"1" else "activation"
        end = _HEADING.search(raw, match.end())
        if name in sections:
            raise ValueError(f"ambiguous role section {name}")
        sections[name] = _span(raw, match.start(), end.start() if end else len(raw))
    if sections.keys() != {"scope", "activation"}:
        raise ValueError("role scope or activation is missing")
    return sections


def _licenses(sources):
    standard = ["LICENSE", "LICENSING.md", _RUNTIME + "LICENSE", _RUNTIME + "LICENSE-POLICY.md"]
    for path in standard:
        sources.asset(path, export="reference-only")
    if sources.raw["LICENSE"] != sources.raw[_RUNTIME + "LICENSE"]:
        raise ValueError("published and runtime project licenses disagree")
    vendor = sources.document(_VENDOR + "provenance.json")
    if vendor.get("licence") != "MIT" or "License.txt" not in vendor["files"]:
        raise ValueError("unsupported upstream attribution")
    for name, binding in vendor["files"].items():
        if PurePosixPath(name).name != name:
            raise ValueError("unexpected upstream member identity")
        path = sources.asset(_VENDOR + name, license_id="MIT", export="upstream-notice", include=name == "License.txt")
        if sources.manifest[path]["sha256"] != binding["sha256"]:
            raise ValueError("upstream provenance digest mismatch")
    sources.record("runtime-contract", "archimate-upstream-attribution", vendor, [_VENDOR + "provenance.json"],
                   resources=[_VENDOR + n for n in vendor["files"]], export="upstream-notice")
    return {"BSD-4-Clause": sorted(standard), "MIT": [_VENDOR + "License.txt"]}


def _registries(sources, frontmatter):
    assets = defaultdict(list)
    for path in sources.dir(".ai/skills", {".md", ".py", ".json"}):
        skill = PurePosixPath(path).parts[2]
        native = Path(path).suffix != ".md" and path not in _PORTABLE_ASSESSMENT_DATA
        sources.asset(path, export="native-only" if native else "candidate", include=not native)
        assets[skill].append(path)
    for skill, files in assets.items():
        path = f".ai/skills/{skill}/SKILL.md"
        if path not in files:
            raise ValueError(f"missing entry for skill {skill}")
        metadata, _ = frontmatter(sources.raw[path].decode())
        if metadata.get("name") != skill or not metadata.get("description"):
            raise ValueError(f"missing or conflicting skill identity {skill}")
        sources.record("skill", skill, {"native": metadata, "source_assets": files}, [path],
                       reference=path, resources=files, export="candidate")
    contracts = _index(sources.document(_AGENTS)["contracts"], "id", "agent contract")
    for kind in ("agent", "command"):
        for path in sources.dir(f".ai/{kind}s", {".md"}, recursive=False):
            identifier = PurePosixPath(path).stem
            sources.asset(path)
            metadata, _ = frontmatter(sources.raw[path].decode())
            data = {"native": metadata}
            lineage = [path]
            if kind == "agent":
                data["contract"] = contracts.pop(identifier, None)
                if data["contract"] is not None:
                    lineage.append(_AGENTS)
                    for skill in data["contract"]["skills"]:
                        ir._member(skill, sources.records["skill"])
            else:
                # These are canonical command identities; the historical native aliases stay descriptive.
                data["aliases"] = [f"jai-{identifier}"] if identifier in {"profile", "stats"} else []
            sources.record(kind, identifier, data, lineage, reference=path, export="candidate")
    for identifier, contract in contracts.items():
        for skill in contract["skills"]:
            ir._member(skill, sources.records["skill"])
        sources.record("agent", identifier, {"native": None, "contract": contract}, [_AGENTS], export="native-only")


def _composition(sources, compose, render):
    source_paths = list(sources.dir(".ai/role-library", {".yaml", ".yml", ".md"}))
    for path in source_paths:
        sources.read(path)
    for tool in ("tools/compose_role_library.py", "tools/generate_infrastructure_guidance.py"):
        sources.read(tool, export="native-only")
    baseline = sources.document(_ROLES)
    rows = _index(baseline["roles"], "slug", "base role")
    for slug, role in rows.items():
        expected = f'.ai/skills/{role["skill"]}/references/{slug}.md'
        if ".ai/" + role["path"] != expected or expected not in sources.raw:
            raise ValueError(f"missing or unsafe baseline role reference for {slug}")
    compilation = compose(sources.root)
    for path, data in render(compilation, sources.root).items():
        if sources.read(path) != data.encode("utf-8"):
            raise ValueError(f"generated role projection drift: {path}")
    packaged = sources.document(".ai/setup/role-projection.json")
    return compilation, packaged


def _roles(sources, composition, packaged, policy):
    category_roles = defaultdict(list)
    role_rows = _index(composition.registry["roles"], "slug", "effective role")
    contract_rows = _index(sources.document(_CONTRACTS)["contracts"], "id", "artifact contract")
    for slug, row in role_rows.items():
        lineage = composition.manifest["roles"][slug]
        authority = lineage["source_root"] + "/" + lineage["source_path"]
        anchor_path = ".ai/" + role_rows[lineage["legacy_anchor"]]["path"]
        dependencies = {_ROLES, authority, anchor_path}
        for entry in lineage["inherited_definitions"]:
            dependencies.add(_LIBRARY + entry["source_path"])
        if lineage["source_kind"] == "composed":
            dependencies.update(
                _LIBRARY + name for name in ("scope-vocabulary.yaml", "migrations.yaml")
                if _LIBRARY + name in sources.raw
            )
        optional = []
        for module in lineage["modules"]:
            path = _LIBRARY + module["source_path"]
            dependencies.add(path)
            if ir._sha(sources.read(path)) != module["source_sha256"]:
                raise ValueError("knowledge module provenance mismatch")
            for section in module["sections"]:
                if "source_reference" in section:
                    reference = (PurePosixPath(path).parent / section["source_reference"]).as_posix()
                    dependencies.add(reference)
                    if ir._sha(sources.read(reference)) != section["reference_sha256"]:
                        raise ValueError("knowledge reference provenance mismatch")
                if "projection_path" in section:
                    projected = section["projection_path"]
                    optional.append(sources.derived(projected, composition.files[projected], [path, reference]))
        for source in dependencies:
            sources.read(source)
        path = ".ai/" + row["path"]
        raw = composition.instructions[slug]
        # An enriched legacy role keeps its source path while its effective bytes change.
        if path in sources.resources and sources.raw[path] != raw:
            del sources.resources[path]
        if path not in sources.resources:
            sources.derived(path, raw, dependencies)
        if sources.resources[path]["sha256"] != ir._sha(raw):
            raise ValueError("effective role projection mismatch")
        if ir._sha(sources.read(authority)) != lineage["source_sha256"]:
            raise ValueError("role composition source digest mismatch")
        artifact_ids = [f'{lineage["legacy_anchor"]}:{position}'
                        for position in range(1, len(row["primary_deliverables"]) + 1)]
        for cid in artifact_ids:
            ir._member(cid, contract_rows)
        skill, operator = row["skill"], row["operator_agent"]
        ir._member(skill, sources.records["skill"])
        ir._member(operator, sources.records["agent"])
        guarded = skill in policy["guarded_categories"]
        if guarded:
            ir._member("engagement-authorisation-guard", sources.records["agent"])
        for group in row["links"].values():
            for item in group:
                target = item.get("route_to", item)
                if target.get("kind") == "role" and "slug" in target:
                    ir._member(target["slug"], role_rows)
        category_roles[skill].append(slug)
        variant = packaged["provider"].get(row["path"])
        sources.record(
            "role", slug,
            {"native": row, "category_id": skill, "lineage": lineage, **_role_sections(raw),
             "artifact_contract_ids": artifact_ids, "guard_agent": "engagement-authorisation-guard" if guarded else None,
             "native_instruction_sha256": ir._sha(variant.encode()) if variant is not None else ir._sha(raw)},
            dependencies, reference=path, resources=optional, export="candidate",
        )
    for skill, slugs in category_roles.items():
        category = {(role_rows[slug]["category"], role_rows[slug]["category_index"]) for slug in slugs}
        if len(category) != 1:
            raise ValueError(f"conflicting role category {skill}")
        label, index = category.pop()
        skill_path = sources.records["skill"][skill]["reference"]
        sources.record("category", skill, {"label": label, "index": index, "roles": slugs,
                                           "native_discovery": packaged["discovery"].get(skill_path[4:], [])},
                       [_ROLES, skill_path, ".ai/setup/role-projection.json"], reference=skill_path, export="candidate")
    for relative in ("role-indexes/by-role-slug.json", "role-indexes/facets.json"):
        resource = _RUNTIME + relative
        # The native installer emits its own exact formatting of the packaged JSON values.
        value = packaged["runtime"][relative]
        raw = ir.encode(value)
        native = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode()
        sources.derived(resource, raw, [_ROLES, ".ai/setup/role-projection.json"])
        metadata = {"representation": "canonical-json", "native_sha256": ir._sha(native)}
        if relative == "role-indexes/by-role-slug.json":
            metadata["instruction_sha256_by_role"] = {
                slug: record["data"]["lineage"]["instruction_sha256"]
                for slug, record in sources.records["role"].items()
            }
        sources.record("selection-contract", PurePosixPath(relative).stem, metadata,
                       [_ROLES, ".ai/setup/role-projection.json"], reference=resource, export="candidate")


def _reference(sources, value):
    if not isinstance(value, str) or not value:
        raise ValueError("invalid artifact dependency")
    if value == "external" or value.startswith("external:"):
        return None
    relative, _, _ = value.partition(" ")
    path = _RUNTIME + relative
    if relative.startswith(("tools/", "publication/schema/", "ea/schema/", "artifacts/schema/")):
        return sources.asset(path, export="native-only" if relative.endswith(".py") else "reference-only",
                             include=not relative.endswith(".py"))
    raise ValueError("unknown artifact dependency namespace")


def _contracts(sources):
    document = sources.document(_CONTRACTS)
    contracts = _index(document["contracts"], "id", "artifact contract")
    if document["deliverable_count"] != len(contracts):
        raise ValueError("artifact contract registry count mismatch")
    for cid, contract in contracts.items():
        if not isinstance(contract["version"], str) or not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", contract["version"]):
            raise ValueError(f"invalid artifact contract version: {cid}")
        ir._member(contract["role_slug"], sources.records["role"])
        semantics = contract["jai"]["semantics"]
        realisation = contract["jai"]["realisation"]
        paths = [_reference(sources, item) for item in (semantics["schema_ref"], realisation["producer"],
                                                       realisation["renderer"])]
        sources.record("artifact-contract", cid, contract, [_CONTRACTS], resources=[p for p in paths if p])
    schema_registry = _index(
        [{"slug": re.sub(r"(?<!^)(?=[A-Z])", "-", row["name"]).lower(), **row}
         for row in sources.document(_SCHEMA)["schemas"]], "slug", "registered schema"
    )
    for slug, row in schema_registry.items():
        path = _RUNTIME + row["path"]
        if not path.startswith(_RUNTIME + "schema/") or sources.document(path).get("$id") != f'https://ai-it-house.local/{row["path"]}':
            raise ValueError(f"registered schema identity mismatch {slug}")
        sources.record("schema", slug, row, [_SCHEMA, path], reference=sources.asset(path, export="reference-only"))


def _workflows(sources, load_bindings):
    canonical = sources.document(_WORKFLOWS)
    workflows = _index(canonical["workflows"], "key", "workflow")
    if canonical["count"] != len(workflows):
        raise ValueError("workflow registry count mismatch")
    for key, workflow in workflows.items():
        if [step["step"] for step in workflow["steps"]] != list(range(1, len(workflow["steps"]) + 1)):
            raise ValueError(f"duplicate or unordered workflow steps in {key}")
    registry_path = _RUNTIME + "content/registry.json"
    registry = sources.document(registry_path)
    binding_path = _BINDINGS
    if isinstance(registry.get("bindings"), str):
        binding_path = _RUNTIME + "content/" + registry["bindings"]
    if not registry.get("bindings") or isinstance(registry.get("bindings"), str):
        sources.document(binding_path)
    lineage = [_WORKFLOWS, _ACCEPTANCE, registry_path]
    if binding_path in sources.raw:
        lineage.append(binding_path)
    sources.document(_ACCEPTANCE)
    catalog = load_bindings(sources.root)
    acceptance = {row["handoff_id"]: row for row in catalog["bindings"]}
    for key, workflow in workflows.items():
        reference = None
        if workflow.get("path"):
            reference = ".ai/" + workflow["path"]
            ir._member(reference, sources.resources)
        steps = []
        for step in workflow["steps"]:
            skill, slug, operator, tier = (step[field] for field in ("skill", "slug", "operator_agent", "tool_tier"))
            kind = {"agent": "agent", "dynamic": "dynamic-specialist", "external": "external-human"}.get(skill, "role")
            if kind == "role":
                ir._member(slug, sources.records["role"])
                native = sources.records["role"][slug]["data"]["native"]
                if native["skill"] != skill or not _CAPS[tier] <= _CAPS[native["tool_tier"]]:
                    raise ValueError(f"workflow role capability expansion in {key}")
            if kind != "external-human":
                ir._member(operator, sources.records["agent"])
            variants = {
                name: {end: ir._endpoint(value.get(end), sources.records) for end in ("producer_role", "receiving_role")}
                for name, value in step["variant_bindings"].items()
            }
            steps.append({**step, "target": {"kind": kind, "id": slug}, "variant_targets": variants,
                          "acceptance": acceptance[f'{key}:{step["step"]}']})
        sources.record("workflow", key, {**workflow, "steps": steps}, lineage + ([reference] if reference else []),
                       reference=reference, export="candidate")


def _schema_refs(node):
    if isinstance(node, dict):
        if "$ref" in node:
            yield node["$ref"]
        for child in node.values():
            yield from _schema_refs(child)
    elif isinstance(node, list):
        for child in node:
            yield from _schema_refs(child)


def _protocol(sources):
    prefix = _RUNTIME + "protocol/governed-delivery/v1/"
    documents = {path: sources.document(path) for path in sources.dir(prefix.rstrip("/"), {".json"}, recursive=False)}
    for path, document in documents.items():
        resources = []
        for ref in _schema_refs(document):
            filename, _, fragment = ref.partition("#")
            if filename and PurePosixPath(filename).name != filename:
                raise ValueError(f"nonlocal protocol schema reference in {path}")
            target = prefix + filename if filename else path
            ir._member(target, documents)
            pointed = documents[target]
            if fragment:
                if not fragment.startswith("/"):
                    raise ValueError(f"invalid protocol schema pointer in {path}")
                for component in fragment[1:].split("/"):
                    key = component.replace("~1", "/").replace("~0", "~")
                    pointed = pointed[int(key)] if isinstance(pointed, list) else pointed[key]
            resources.append(sources.asset(target, export="reference-only"))
        sources.record("runtime-contract", path.removeprefix(_RUNTIME), {}, [path],
                       reference=sources.asset(path, export="reference-only"), resources=resources)


def _runtime(sources):
    sources.record("runtime-contract", "frameworks/modules.json", {}, [FRAMEWORK_SOURCE],
                   reference=sources.asset(FRAMEWORK_SOURCE, export="reference-only"))
    for path in sorted(_RUNTIME + item for item in _RUNTIME_FILES):
        if path not in sources.resources:
            sources.asset(path, export="native-only", include=False)
        sources.record("runtime-contract", path.removeprefix(_RUNTIME), {}, [path],
                       reference=path, export="native-only")
    for directory in ("jai", "artifacts/schema"):
        for path in sources.dir(_RUNTIME + directory, {".json"}):
            sources.record("runtime-contract", path.removeprefix(_RUNTIME), {}, [path],
                           reference=sources.asset(path, export="reference-only"))
    _protocol(sources)
    for path in sources.dir(_LIBRARY.rstrip("/") + "/workflows", {".yaml", ".yml"}):
        sources.record("selection-contract", PurePosixPath(path).stem, {"binding": "engagement-scoped"},
                       [path], reference=sources.asset(path, export="reference-only"))
    for path in ("docs/reference/installed-cli-guide.md", "docs/reference/commands.md",
                 "docs/operations/human-authority.md", "docs/architecture/gen2-native-execution-bridge.md"):
        sources.record("runtime-contract", path, {}, [path], reference=sources.asset(path, export="reference-only"))


def framework_reference(snapshot, role=None):
    """Render the canonical advisory method reference for a role or SABSA Draft.

    Args:
        snapshot: Trusted build inventory with the original module catalogue.
        role: Exact role slug, or None for the full Draft reference.
    Returns:
        Markdown bytes with pinned descriptor identities and scoped checks.
        An unrelated role receives empty bytes.
    Raises:
        ValueError: Invalid or ambiguous canonical catalogue.
    """
    from framework_registry import overlay_index

    modules = ir._decode(snapshot["resources"][FRAMEWORK_SOURCE]["content"].encode())
    registrations = overlay_index(modules)
    lines = []
    for module in modules:
        registration = registrations[module["id"]]
        mappings = [(item, binding) for item, binding in zip(module["mappings"], registration["bindings"], strict=True)
                    if role is None or role in item["roles"]]
        if not mappings:
            continue
        identifier = module["id"]
        source = module["source"]
        digest = registration["digest"]
        lines.extend(["", f"### {identifier} {module['version']}", "",
                      f"Descriptor SHA-256 `{digest}`",
                      f"{source['id']} ({source['edition']}). {source['scope']}",
                      f"Source availability {source['availability']}. Support {module['support']}. "
                      f"Professional approval {module['approval']}.", ""])
        for item, binding in mappings:
            cells = ", ".join(item["cells"])
            lines.append(f"- **{binding['capability']}** · {cells} · `{item['unit']}`. "
                         f"{item['guidance']} Inputs include {', '.join(item['inputs'])}. "
                         f"Evidence includes {', '.join(item['evidence'])}. {' '.join(item['checks'])}")
    if not lines:
        return b""
    intro = [
        "", "## Advisory framework selection", "",
        "Confirm the scope, applicable obligations and exact source edition with the user. "
        "Choose one primary method per capability and assessment. Preserve applicable laws, "
        "contracts and policies. Record dependencies, conflicting obligations and missing "
        "inputs as pending. No external framework is required by this catalogue.",
        "Use the relevant entries for the selected output only. Keep risk and opportunity "
        "separate. Ask for the scale, decision table, evidence requirements and business "
        "tolerance. Leave unsupported ratings unknown. A proposal grants no risk acceptance.",
        "These original JAI interpretations provide advisory guidance only. Portable use "
        "grants no validator execution, independent review, signatures, governed writes, "
        "approval or release. Transfer the exact selection and inputs for native enrollment "
        "and independent review.",
    ]
    if role is None:
        intro.append(
            "For each selected module, use the Draft checkpoint standards mapping. Use the "
            "module ID as key, source ID and edition as title, module version as version and "
            "descriptor SHA-256 as reference. Record availability and link evidence IDs for "
            "the exact inputs, including any selection file, criteria and dependencies. "
            "Use missing for unavailable inputs. Attach standard IDs only to the relevant "
            "cells. Preserve pending facts in the draft and retain the original input files."
        )
    return ("\n".join(intro + lines) + "\n").encode()


def _markdown_references(sources):
    for path, row in sources.resources.items():
        if not (path.startswith((".ai/skills/", ".ai/commands/", ".ai/agents/")) and path.endswith(".md")):
            continue
        parent = PurePosixPath(path).parent
        for link in _REL_LINK.findall(row["content"]):
            # Maintained internal knowledge links may walk within their skill, but never outside the repository.
            parts = list(parent.parts)
            for part in PurePosixPath(link).parts:
                if part == "..":
                    if not parts:
                        raise ValueError(f"escaping Markdown reference in {path}")
                    parts.pop()
                else:
                    parts.append(part)
            target = "/".join(parts)
            ir._path(target)
            ir._member(target, sources.resources)


def _git(root):
    if not (root / ".git").exists():
        return None, "unversioned"
    env = {"PATH": os.defpath, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
           "GIT_OPTIONAL_LOCKS": "0"}
    def run(*args):
        return subprocess.check_output(["git", "--literal-pathspecs", "-C", str(root), *args],
                                       env=env, stderr=subprocess.DEVNULL, text=True).strip()
    if Path(run("rev-parse", "--show-toplevel")).resolve() != root:
        raise ValueError("Git metadata does not identify this source root")
    revision = run("rev-parse", "--verify", "HEAD")
    # Release provenance identifies the complete reviewed checkout, including
    # publication records and documentation outside the canonical catalogue.
    dirty = run("status", "--porcelain=v1", "--untracked-files=all")
    return revision, "dirty" if dirty else "clean"


def _source_identity(root, sources, reader, version):
    from release_bundle import SOURCE_IDENTITY

    digest = ir._sha(ir.encode(sources))
    revision, state = _git(root)
    package = {"release": version, "revision": revision, "state": state, "source_sha256": digest}
    if revision is not None or not os.path.lexists(root / SOURCE_IDENTITY):
        return package
    raw, _ = reader(root, SOURCE_IDENTITY)
    archive = ir._decode(raw)
    ir._keys(archive, "schema_version package build_sources")
    identity, build_sources = archive["package"], archive["build_sources"]
    ir._keys(identity, "release revision state source_sha256")
    if (archive["schema_version"] != "jai-universal-source-identity/1"
            or identity["release"] != version or identity["source_sha256"] != digest
            or not isinstance(build_sources, dict) or build_sources.keys() != BUILD_SOURCE_PATHS):
        raise ValueError("archive source identity does not match the canonical inputs")
    for path, digest in sorted(build_sources.items()):
        if ir._sha(reader(root, path)[0]) != digest:
            raise ValueError(f"archive source identity does not match the build input {path}")
    # Full inventory validation also checks the recorded revision and state.
    return identity


def compile_inventory(root):
    """Compile and validate a read-only build snapshot of the given release tree.

    Args:
        root: Repository root or equivalent full source release directory.
    Returns:
        Validated v1 inventory. No filesystem output is created.
    Raises:
        ValueError, OSError: Invalid, unavailable or changed authoritative inputs.
    """
    root = Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("inventory source must be a real directory")
    root = root.resolve()
    compose, load_bindings, render, reader, release_scope, frontmatter = _local_imports()
    sources = _Sources(root, reader)
    try:
        version = sources.read("VERSION").decode().strip()
        if sources.read(".ai/VERSION").decode().strip() != version:
            raise ValueError("inconsistent product and package releases")
        sources.document(_RELEASE_SCHEMA)
        sources.document(_RELEASE)
        scope = release_scope(root)
        sources.record("policy", "release-scope", scope, [_RELEASE, _RELEASE_SCHEMA],
                       reference=sources.asset(_RELEASE, export="reference-only"))
        licenses = _licenses(sources)
        _registries(sources, frontmatter)
        composition, packaged = _composition(sources, compose, render)
        policy = sources.document(_POLICY)
        sources.record("policy", "native-agent-policy", policy, [_POLICY],
                       reference=sources.asset(_POLICY, export="reference-only"))
        _roles(sources, composition, packaged, policy)
        for path in ROLE_ASSESSMENT_REFERENCES.values():
            sources.asset(path)
        _contracts(sources)
        _workflows(sources, load_bindings)
        _runtime(sources)
        sources.asset(LITE_BRAND_SOURCE)
        _markdown_references(sources)
        package = _source_identity(root, sources.manifest, reader, version)
        for path, raw in sources.raw.items():
            current, _ = reader(root, path)
            if current != raw:
                raise ValueError(f"source changed during compilation: {path}")
        return ir.validate({
            "schema_version": ir.VERSION, "generator_version": ir.GENERATOR,
            "package": package,
            "sources": sources.manifest, "licenses": licenses,
            "resources": sources.resources, "records": sources.records,
        })
    except (AttributeError, KeyError, TypeError, IndexError, UnicodeError, RecursionError) as error:
        raise ValueError("invalid canonical source registry or reference") from error


def _write(output, data):
    raw = ir.encode(data)
    envelope = ir.encode({"schema_version": ir.MANIFEST_VERSION, "ir_sha256": ir._sha(raw),
                          "source_sha256": data["package"]["source_sha256"]})
    # Stage in the destination filesystem. A second export cannot replace the first directory.
    with tempfile.TemporaryDirectory(prefix=".jai-ir-", dir=output.parent) as staged:
        names = {"canonical-ir.json": raw, "ir-manifest.json": envelope}
        for name, blob in names.items():
            (Path(staged) / name).write_bytes(blob)
        output.mkdir(mode=0o700)
        try:
            os.replace(staged, output)
        except OSError:
            output.rmdir()
            raise


def main(argv=None):
    """Compile, validate or look up a local inventory from the command line.

    Args:
        argv: CLI arguments, or None to use the current process arguments.
    Returns:
        Zero on success, or two on invalid input, lookup or output conflict.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    compile_args = commands.add_parser("compile")
    compile_args.add_argument("--root", type=Path, default=_ROOT)
    compile_args.add_argument("--output", type=Path, required=True, help="new directory under the caller's output root")
    for name in ("validate", "lookup"):
        consumer = commands.add_parser(name)
        consumer.add_argument("--bundle", type=Path, required=True)
        if name == "lookup":
            consumer.add_argument("kind", choices=sorted(ir.KINDS))
            consumer.add_argument("id")
    args = parser.parse_args(argv)
    try:
        if args.command == "compile":
            _write(args.output, compile_inventory(args.root))
        else:
            data = ir.load((args.bundle / "canonical-ir.json").read_bytes(),
                           (args.bundle / "ir-manifest.json").read_bytes())
            if args.command == "lookup":
                sys.stdout.buffer.write(ir.encode(ir.lookup(data, args.kind, args.id)))
        return 0
    except (ValueError, OSError, KeyError, subprocess.SubprocessError) as error:
        print(f"Inventory rejected: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
