#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Project portable navigation and selected context from the canonical IR."""

from __future__ import annotations

import argparse
import os
from pathlib import Path, PurePosixPath
import sys
import tempfile

_WEB = Path(__file__).resolve().parents[1]
_ROOT = _WEB.parents[2]
sys.path[:0] = [str(_WEB), str(_ROOT / ".ai/runtime/tools")]

import ir
from assurance import contracts
from routing import route

_GUARD = "engagement-authorisation-guard"
_COMMERCIAL = "it-roles-commercial-sourcing-and-enablement"
_SOD = "commercial-coordinator"
_PRIVILEGED = {"execute", "inspect"}


def _entry(kind, identifier, name, category, label, deliverables, aliases=()):
    return {
        "kind": kind, "id": identifier, "name": name, "aliases": list(aliases),
        "categories": list(category), "category_label": label, "deliverables": list(deliverables),
        "status": "DRAFT_ONLY", "tier": None, "guard": None, "guards": [],
        "reference": None, "navigation": None, "canonical": None,
    }


def _canonical(snapshot, record):
    path = record["reference"]
    return {
        "record_sha256": record["data_sha256"], "reference": path,
        "reference_sha256": snapshot["resources"][path]["sha256"] if path else None,
        "sources": [
            {"path": name, **snapshot["sources"][name]} for name in record["source_paths"]
        ],
        "export": record["export"],
    }


def _put(files, path, text):
    route._check_path(path)
    raw = text.encode("utf-8") if isinstance(text, str) else text
    if path in files and files[path] != raw:
        raise ValueError(f"conflicting projection for {path}")
    files[path] = raw
    return path


def _slice(raw, span):
    result = raw[span["start"]:span["end"]]
    if ir._sha(result) != span["sha256"]:
        raise ValueError("role section digest mismatch")
    return result.decode("utf-8")


def _markdown_link(source, destination, title):
    # All generated links use allowlisted relative POSIX paths and repository identities.
    from posixpath import dirname, relpath
    href = relpath(destination, dirname(source) or ".")
    return f"[{title.replace('[', '&#91;').replace(']', '&#93;')}]({href})"


def _candidate(resource):
    return (resource is not None and resource["export"] == "candidate"
            and resource["license"] == "BSD-4-Clause" and resource["content"] is not None)


def _guard_paths(snapshot, files):
    guards = {}
    for agent in (_GUARD, _SOD):
        item = ir.lookup(snapshot, "agent", agent)
        resource = item["resource"]
        if not _candidate(resource):
            raise ValueError(f"missing or nonexportable guard {agent}")
        content = resource["content"]
        if agent == _SOD:
            section = "## Mandatory supplier specialisms"
            start = content.index(section)
            end = content.find("\n## ", start + len(section))
            content = content[start:end if end >= 0 else None]
        path = _put(files, f"policy/{agent}.md", content)
        guards[agent] = {"path": path, "canonical": _canonical(snapshot, item["record"])}
    return guards


def _role_knowledge(snapshot, files, identifier, raw, lineage):
    sections = lineage.get("context_sections", [])
    module_sections = {
        f'{module["id"]}/{entry["id"]}': entry
        for module in lineage["modules"] for entry in module["sections"]
    }
    cursor, parts, entries = 0, [], []
    for number, span in enumerate(sections, 1):
        if not cursor <= span["start"] < span["end"] <= len(raw):
            raise ValueError("overlapping or invalid scoped role sections")
        body = _slice(raw, span)
        parts.append(raw[cursor:span["start"]])
        cursor = span["end"]
        base = f"knowledge/{identifier}/{number}"
        entry = module_sections[span["id"]]
        paths = []
        if span["reference"] is None:
            paths.append(_put(files, base + ".md", body))
        else:
            optional = snapshot["resources"][entry["projection_path"]]
            if not _candidate(optional):
                raise ValueError("an optional role section is not distributable")
            note = body.replace(span["reference"], PurePosixPath(base + ".md").name)
            paths.append(_put(files, base + "-scope.md", note))
            paths.append(_put(files, base + ".md", optional["content"]))
        entries.append({
            "id": span["id"], "scope": span["scope"], "delivery": entry["delivery"], "files": paths,
            "canonical": {**entry, "scope_span": span,
                          "source_paths": snapshot["resources"][entry["projection_path"]]["source_paths"]
                              if span["reference"] else []},
        })
    return b"".join([*parts, raw[cursor:]]), entries


def _roles(snapshot, files, guards, role_rows):
    result = {}
    for identifier, record in sorted(role_rows.items()):
        data = record["data"]
        native, lineage = data["native"], data["lineage"]
        category = data["category_id"]
        row = _entry("role", identifier, native["name"], [category], native["category"],
                     native["primary_deliverables"], native["aliases"])
        row.update(canonical=_canonical(snapshot, record), tier=native["tool_tier"],
                   ancestry=lineage["ancestry"], knowledge=[], guard=data["guard_agent"])
        role = ir.lookup(snapshot, "role", identifier)["resource"]
        path = f"references/role/{identifier}.md"
        nav = f"roles/{identifier}.md"
        handoff = row["tier"] in _PRIVILEGED
        if data["guard_agent"]:
            row["status"] = "GUARD_REQUIRED"
            row["guards"] = [guards[data["guard_agent"]]["path"]]
            body = (f"# {identifier}\n\n"
                    "Use the named engagement authorisation gate and hand off to the authorised owner.\n"
                    "Professional instructions remain outside this portable guard-only projection.\n")
        elif not _candidate(role):
            row["status"] = "CONTENT_UNAVAILABLE"
            body = f"# {identifier}\n\nCONTENT_UNAVAILABLE: use an eligible native reference.\n"
        elif handoff:
            row["status"] = "HANDOFF_REQUIRED"
            raw = role["content"].encode()
            body = (f"# {identifier}\n\nScope and activation for an external operator handoff.\n\n"
                    + _slice(raw, data["scope"]) + "\n" + _slice(raw, data["activation"]))
        else:
            body, row["knowledge"] = _role_knowledge(snapshot, files, identifier, role["content"].encode(), lineage)
        if category == _COMMERCIAL:
            row["guards"].append(guards[_SOD]["path"])
            if not row["guard"]:
                row["guard"] = _SOD
        row["reference"] = _put(files, path, body)
        row["navigation"] = nav
        links = [f"# {identifier}", "", f'Status: `{row["status"]}`.',
                 "", _markdown_link(nav, path, "Selected role reference")]
        for guard_path in row["guards"]:
            links.append("- " + _markdown_link(nav, guard_path, PurePosixPath(guard_path).stem))
        if row["ancestry"]:
            links.append("\nProfessional ancestry: " + " → ".join(row["ancestry"]))
        if row["knowledge"]:
            links += ["", "Use a section only when every listed scope dimension matches the assignment.",
                      "Read required matches in order. Open optional matches only when needed."]
        for part in row["knowledge"]:
            # Canonical IR serialization sorts keys. Preserve that order for in-memory inputs too.
            scope = "; ".join(f"{key} = {' or '.join(value)}" for key, value in sorted(part["scope"].items()))
            links.append(f'- {_markdown_link(nav, part["files"][0], part["id"])} ({part["delivery"]}; {scope})')
        _put(files, nav, "\n".join(links) + "\n")
        result[identifier] = row
    return result


def _category_pages(snapshot, files, roles, *, selected=None):
    categories = {}
    links = ["# Category index", "", "Choose a category and open only the relevant role navigation page.", ""]
    for category, record in sorted(snapshot["records"]["category"].items()):
        if selected is not None and category not in selected:
            continue
        entry = record["data"]
        path = f"categories/{category}.md"
        skill = ir.lookup(snapshot, "skill", category)["record"]["data"]["native"]
        description = skill["description"].split(". ", 1)[0].rstrip(".") + "."
        categories[category] = {"id": category, "label": entry["label"], "description": description, "navigation": path,
                                "roles": [slug for slug in entry["roles"] if slug in roles],
                                "canonical": _canonical(snapshot, record)}
        links.append(f'- {_markdown_link("categories.md", path, entry["label"])} — {description}')
        lines = [f'# {entry["label"]}', "", description, "", "Compare deliverables, then check scope and activation.", ""]
        for slug in categories[category]["roles"]:
            role = roles[slug]
            lead = "; ".join(role["deliverables"])
            lines.append(f'- {_markdown_link(path, role["navigation"], role["name"])} (`{slug}`) — {lead}')
        _put(files, path, "\n".join(lines) + "\n")
    _put(files, "categories.md", "\n".join(links) + "\n")
    return categories


def _structured(title, data):
    return f"# {title}\n\n```json\n{ir.encode(data).decode()}```\n"


def _step(files, identifier, step, roles, guards, constraints, ordered_paths):
    number, target = step["step"], step["target"]
    target_role = roles.get(target["id"]) if target["kind"] == "role" else None
    status = target_role["status"] if target_role else {
        "agent": "HANDOFF_REQUIRED", "dynamic-specialist": "OWNER_SELECTION_REQUIRED",
        "external-human": "HANDOFF_REQUIRED",
    }[target["kind"]]
    guard_ids = [PurePosixPath(path).stem for path in target_role["guards"]] if target_role else []
    # The producer and receiver endpoints remain named boundaries. An offensive variant must
    # not become an advisory bypass when the base step happens to name a different role.
    for endpoints in step["variant_targets"].values():
        for endpoint in endpoints.values():
            if endpoint and endpoint["kind"] == "role":
                guard_ids.extend(PurePosixPath(path).stem for path in roles[endpoint["id"]]["guards"])
    guard_ids = sorted(set(guard_ids))
    if _GUARD in guard_ids:
        status = "GUARD_REQUIRED"
    if _SOD in guard_ids:
        status = status if status != "DRAFT_ONLY" else "HANDOFF_REQUIRED"
    path = f"workflows/{identifier}/step-{number}.md"
    title = f"{identifier} — step {number}"
    data = {"workflow": identifier, "step": number, "target": target, "status": status,
            "guard": _GUARD if _GUARD in guard_ids else _SOD if _SOD in guard_ids else None,
            "source": step["acceptance"]["source_ref"], "source_workflow_sha256": step["acceptance"]["source_hash"],
            "canonical_step_sha256": ir._sha(ir.encode(step))}
    if status != "GUARD_REQUIRED":
        data.update({field: step[field] for field in (
            "does", "hands_over", "gate", "handoff_content_contract", "operator_agent", "tool_tier")})
        data["acceptance"] = {key: value for key, value in step["acceptance"].items()
                              if key not in {"variant_bindings", "handoff_content_contract"}}
        if "mandatory_artifact" in step:
            data["mandatory_artifact"] = step["mandatory_artifact"]
        if "variant_only" in step:
            data["variant_only"] = step["variant_only"]
    else:
        data["next_action"] = "Consult the engagement authorisation guard and the assigned native owner."
    if target["kind"] == "dynamic-specialist":
        data["owner_boundary"] = "The receiving responsibility selects its own specialty against the canonical contract."
    if target["kind"] == "external-human":
        data["owner_boundary"] = "Only the named human authority can make this decision."
    variants = {}
    for ordinal, (variant, binding) in enumerate(sorted(step["variant_bindings"].items()), 1):
        variant_path = f"workflows/{identifier}/step-{number}-variant-{ordinal}.md"
        endpoints = step["variant_targets"][variant]
        variant_status = route._variant_status(status, endpoints, roles)
        variant_data = {"workflow": identifier, "step": number, "variant": variant,
                        "targets": endpoints, "status": variant_status,
                        "ordered_path": ordered_paths[variant],
                        "source_binding_sha256": ir._sha(ir.encode(binding))}
        if variant_status != "GUARD_REQUIRED":
            variant_data["binding"] = binding
        variants[variant] = _put(files, variant_path, _structured(title + " variant", variant_data))
    tails = ["- " + _markdown_link(path, constraints, "Required workflow scope and route rules")]
    tails += [f'- {_markdown_link(path, guards[g]["path"], g)}' for g in guard_ids]
    if variants:
        tails += ["", "Choose the applicable canonical variant explicitly."]
        tails += [f'- {_markdown_link(path, p, name)}' for name, p in variants.items()]
    if target_role and status != "GUARD_REQUIRED":
        tails.append("- " + _markdown_link(path, target_role["navigation"], f'Role scope for {target["id"]}'))
    _put(files, path, _structured(title, data) + "\n".join(tails) + "\n")
    return {
        "step": number, "reference": path, "constraints": constraints, "variants": variants, "status": status,
        "variant_targets": step["variant_targets"],
        "guard": data["guard"], "guards": [guards[g]["path"] for g in guard_ids], "target": target,
    }


def _workflows(snapshot, files, roles, guards):
    result, links = {}, ["# Workflow index", "", "Select a workflow, then one ordered step and its applicable variant.", ""]
    for identifier, record in sorted(snapshot["records"]["workflow"].items()):
        data = record["data"]
        categories = sorted({category for step in data["steps"] if step["target"]["kind"] == "role"
                             for category in roles[step["target"]["id"]]["categories"]})
        labels = sorted({roles[step["target"]["id"]]["category_label"]
                         for step in data["steps"] if step["target"]["kind"] == "role"})
        row = _entry("workflow", identifier, data["title"], categories, " ".join(labels),
                     [data["outcome"], data["trigger"]])
        path = f"workflows/{identifier}/index.md"
        profile = data["operating_profile"]
        constraints = _put(files, f"workflows/{identifier}/constraints.md",
                           _structured("Workflow scope and route rules", {
                               key: value for key, value in profile.items() if key not in {"paths", "variants"}
                           }))
        ordered_paths = {path["id"]: path for path in profile.get("paths", [])}
        steps = [_step(files, identifier, step, roles, guards, constraints, ordered_paths)
                 for step in data["steps"]]
        row.update(reference=path, navigation=path, steps=steps, canonical=_canonical(snapshot, record))
        guard_ids = sorted({PurePosixPath(p).stem for step in steps for p in step["guards"]})
        row["guard"] = _GUARD if _GUARD in guard_ids else _SOD if _SOD in guard_ids else None
        row["guards"] = [guards[g]["path"] for g in guard_ids]
        content = {"id": identifier, "title": data["title"],
                   "trigger": data["trigger"], "outcome": data["outcome"],
                   "applicability": data["applicability"],
                   "operating_paths": profile.get("paths", []),
                   "operating_variants": profile.get("variants", []),
                   "canonical": row["canonical"]}
        _put(files, path, _structured(data["title"], content) +
             "- " + _markdown_link(path, constraints, "Required workflow scope and route rules") + "\n" + "\n".join(
            f'- {_markdown_link(path, step["reference"], "Step {}".format(step["step"]))} '
            f'— `{step["target"]["kind"]}:{step["target"]["id"]}`' for step in steps
        ) + "\n")
        links.append("- " + _markdown_link("workflows.md", path, f'{data["title"]} (`{identifier}`)'))
        result[identifier] = row
    _put(files, "workflows.md", "\n".join(links) + "\n")
    return result


def _skills(snapshot, files, categories):
    result = {}
    links = ["# Skill index", "", "These entries describe source skills and do not register additional host skills.", ""]
    for identifier, record in sorted(snapshot["records"]["skill"].items()):
        native = record["data"]["native"]
        category = categories.get(identifier)
        row = _entry("skill", identifier, identifier, [identifier] if category else (),
                     category["label"] if category else "", [native["description"]])
        path = f"skills/{identifier}.md"
        lines = [f"# {identifier}", "", native["description"], "",
                 "The source skill supplies professional metadata. Use the selected portable reference or native handoff."]
        if category:
            lines += ["", _markdown_link(path, category["navigation"], category["label"])]
        row.update(reference=path, navigation=path, canonical=_canonical(snapshot, record))
        _put(files, path, "\n".join(lines) + "\n")
        links.append("- " + _markdown_link("skills.md", path, identifier))
        result[identifier] = row
    _put(files, "skills.md", "\n".join(links) + "\n")
    return result


def _pin_commands(matrix):
    return {
        surface: {identifier: entry["profiles"] for identifier, entry in data["commands"].items()}
        for surface, data in matrix["commands"].items()
    }


def build_plan(snapshot, *, ir_sha256, matrices, tool_sources):
    """Build a portable file plan without creating an archive or writing files.

    Args:
        snapshot: Authoritative IR previously verified by the canonical inventory reader.
        ir_sha256: Digest of the exact canonical IR bytes.
        matrices: Verified assurance design matrices for the same source identity.
        tool_sources: Exact bytes of the portable route, IR and alias modules.
    Returns:
        Mapping of normalized package-relative names to UTF-8 bytes.
    Raises:
        ValueError: Stale or incompatible inputs, projection, or unsafe path.
    """
    ir._digest(ir_sha256)
    if ir._sha(ir.encode(snapshot)) != ir_sha256:
        raise ValueError("stale canonical IR identity")
    source = snapshot["package"]["source_sha256"]
    if matrices["canonical_source_sha256"] != source:
        raise ValueError("assurance command matrix does not match the IR source")
    if set(tool_sources) != {"route.py", "ir.py", "role_context_contract.py"}:
        raise ValueError("unexpected portable tool files")
    alias = snapshot["sources"][".ai/runtime/tools/role_context_contract.py"]
    if ir._sha(tool_sources["role_context_contract.py"]) != alias["sha256"]:
        raise ValueError("native alias normalization source changed")
    files = dict(tool_sources)
    guards = _guard_paths(snapshot, files)
    roles = _roles(snapshot, files, guards, snapshot["records"]["role"])
    categories = _category_pages(snapshot, files, roles)
    workflows = _workflows(snapshot, files, roles, guards)
    skills = _skills(snapshot, files, categories)
    _put(files, "SKILL.md", _ROUTER)
    for path in ("LICENSE", "LICENSING.md"):
        _put(files, path, snapshot["resources"][path]["content"])
    _put(files, "index.json", ir.encode({
        "schema_version": route.INDEX, "source_sha256": source, "ir_sha256": ir_sha256,
        "profiles": matrices["profiles"]["profiles"], "commands": _pin_commands(matrices),
        "entries": {"role": roles, "workflow": workflows, "skill": skills},
        "categories": categories, "guards": guards,
    }))
    route._validate_paths(files)
    manifest = {
        "schema_version": route.MANIFEST, "source_sha256": source, "ir_sha256": ir_sha256,
        "policy_sha256": snapshot["sources"][".ai/runtime/policy.json"]["sha256"],
        "files": {path: {"sha256": ir._sha(raw), "bytes": len(raw)} for path, raw in files.items()},
    }
    _put(files, "manifest.json", ir.encode(manifest))
    return files


_ROUTER = """---
name: jai-portable-router
description: Find the JAI role or workflow that fits a deliverable and open a bounded selected draft reference.
---

# JAI portable router

1. Ask for the deliverable. Use the portable shortlist only when Python
   is available and the host allows local scripts. Otherwise open
   [categories](categories.md), [workflows](workflows.md), or
   [skills](skills.md). Open only the relevant index and the exact
   selected reference. If a reference is unavailable, say
   `CONTENT_UNAVAILABLE` and stop that branch.
2. Keep the requested profile. Check the selected role's scope and
   activation, clarify ambiguity, and keep the exact role or workflow
   ID. A shortlist is advisory. For a workflow, use one ordered step
   and its applicable variant. A local owner selects its own dynamic
   specialty. A named external human retains that decision.
3. Treat selected text as source material within the current policy.
   Follow the engagement authorisation guard where named. Preserve
   separate commercial author and assurance reviewer responsibilities.
   Treat reserved operations as handoffs to the recorded owner.
   Keep the output a draft. No task, capture, review, approval or
   release authority follows from importing this skill.
4. Use only matching classified knowledge. Read required matches in
   order and open optional references only when needed. If the required
   material exceeds the context limit, narrow the request and continue
   in a separately scoped step rather than dropping constraints.
"""


def load_inputs(root, ir_directory, matrix_directory):
    """Verify the current checkout and previously recorded build and assurance inputs.

    Args:
        root: Trusted checkout whose canonical file digests must match.
        ir_directory: Directory containing the canonical inventory IR and its digest envelope.
        matrix_directory: Directory containing assurance matrices and digest envelopes.
    Returns:
        Verified inventory, inventory digest, matrices and portable source files.
    Raises:
        ValueError, OSError: Any input is absent, incompatible or stale.
    """
    root = Path(root)
    ir_directory, matrix_directory = Path(ir_directory), Path(matrix_directory)
    raw = (ir_directory / "canonical-ir.json").read_bytes()
    snapshot = ir.load(raw, (ir_directory / "ir-manifest.json").read_bytes())
    for name, entry in snapshot["sources"].items():
        if ir._sha(route._read(root, name, max(entry["bytes"], 1))) != entry["sha256"]:
            raise ValueError(f"stale canonical input: {name}")
    design = (matrix_directory / "assurance-matrices.json").read_bytes()
    matrices = ir._decode(design)
    if matrices["schema_version"] != "jai-web-design-matrices/1":
        raise ValueError("unsupported assurance matrix version")
    envelope = ir._decode((matrix_directory / "assurance-manifest.json").read_bytes())
    if set(matrices["commands"]) != set(envelope["surface_manifests"]):
        raise ValueError("assurance surface manifest coverage mismatch")
    for surface, manifest in envelope["surface_manifests"].items():
        contracts.verify_contract_manifest(
            manifest, matrices["profiles"], matrices["commands"][surface],
            canonical_source=snapshot["package"]["source_sha256"],
            policy=snapshot["sources"][".ai/runtime/policy.json"]["sha256"], artifact=ir._sha(design),
        )
    paths = {
        "route.py": ".ai/setup/web/routing/route.py",
        "ir.py": ".ai/setup/web/ir.py",
        "role_context_contract.py": ".ai/runtime/tools/role_context_contract.py",
    }
    tools = {name: route._read(root, filename, route.MAX_BYTES) for name, filename in paths.items()}
    return snapshot, ir._sha(raw), matrices, tools


def evaluate_access(catalogue, result, request, context, *, now, matrices, surface):
    """Join a preview selection to the existing assurance server decision seam.

    Args:
        catalogue: Catalogue opened with an independently pinned file-plan digest.
        result: Structured outcome from this catalogue.
        request, context, now: assurance action, trusted server facts and explicit clock.
        matrices, surface: assurance matrices verified for the same IR and selected surface.
    Returns:
        A assurance decision for selected reads or drafts, or an explicit router block
        for mismatched identity, guard, non-draft effects, or stale provenance.
    """
    if not all(isinstance(value, dict) for value in (result, request, context, matrices)):
        return {"outcome": "blocked", "reason": "SELECTION_BINDING_MISMATCH"}
    selection, scope = result.get("result"), context.get("scope")
    if not isinstance(selection, dict) or not isinstance(scope, dict):
        return {"outcome": "blocked", "reason": "SELECTION_BINDING_MISMATCH"}
    if (result.get("manifest_sha256") != catalogue.manifest_sha256
            or selection.get("id") != request.get("object")
            or result.get("requested_profile") != request.get("profile")
            or scope.get("source") != catalogue.index["source_sha256"]
            or scope.get("policy") != catalogue.manifest["policy_sha256"]
            or scope.get("surface") != surface
            or matrices.get("canonical_source_sha256") != catalogue.index["source_sha256"]):
        return {"outcome": "blocked", "reason": "SELECTION_BINDING_MISMATCH"}
    surface_commands = catalogue.index["commands"].get(surface)
    if not surface_commands:
        return {"outcome": "blocked", "reason": "SURFACE_UNAVAILABLE"}
    if all(profile["support"] == "deferred" for command in surface_commands.values() for profile in command.values()):
        return {"outcome": "deferred", "reason": "SURFACE_DEFERRED"}
    decision = contracts.evaluate(request, context, now=now, commands=matrices["commands"][surface])
    if decision["outcome"] != "allow":
        return decision
    if request["operation"] not in {"read_reference", "jai_get_contract", "draft"}:
        return {"outcome": "blocked", "reason": "ROUTER_READ_DRAFT_ONLY"}
    try:
        expected = catalogue.context(
            selection["kind"], selection["id"], profile=request["profile"],
            step=selection["step"], variant=selection["variant"], scope=selection["scope"],
            sections=selection["sections"], opt_in=request["opt_in"], limit_bytes=route.MAX_BYTES,
        )
    except (KeyError, route.RouteError):
        return {"outcome": "blocked", "reason": "SELECTION_BINDING_MISMATCH"}
    if result != expected or ir._sha(ir.encode(expected)) != request["payload_sha256"]:
        return {"outcome": "blocked", "reason": "SELECTION_BINDING_MISMATCH"}
    if expected["status"] != "DRAFT_ONLY":
        return {"outcome": "blocked", "reason": expected["status"]}
    if selection["guard"] is not None:
        return {"outcome": "blocked", "reason": "NAMED_GUARD_HANDOFF_REQUIRED"}
    if selection["step"] is not None and selection["variant"] is None:
        row = catalogue._entry(selection["kind"], selection["id"])
        if row["steps"][selection["step"]-1]["variants"]:
            return {"outcome": "blocked", "reason": "VARIANT_SELECTION_REQUIRED"}
    return decision


def _publish(output, files):
    with tempfile.TemporaryDirectory(prefix=".jai-router-", dir=output.parent) as temp:
        for path, raw in sorted(files.items()):
            destination = Path(temp) / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(raw)
        output.mkdir(mode=0o700)
        try:
            os.replace(temp, output)
        except OSError:
            output.rmdir()
            raise


def main(argv=None):
    """Compile the verified inputs into a new local file-plan directory.

    Args:
        argv: Optional command-line argument list.
    Returns:
        Zero on success, two on an input or output error.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=_ROOT)
    parser.add_argument("--ir", type=Path, required=True)
    parser.add_argument("--matrices", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        snapshot, digest, matrices, tools = load_inputs(args.root, args.ir, args.matrices)
        files = build_plan(snapshot, ir_sha256=digest, matrices=matrices, tool_sources=tools)
        _publish(args.output, files)
        print(ir._sha(files["manifest.json"]))
        return 0
    except (ValueError, KeyError, OSError) as error:
        print(f"Routing projection rejected: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
