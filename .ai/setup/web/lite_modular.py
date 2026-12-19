#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Build and verify capacity-bounded thematic projections of JAI Lite."""

import argparse
from collections import Counter
from copy import deepcopy
from dataclasses import dataclass
from io import BytesIO
from itertools import combinations, product
import json
from pathlib import Path
from posixpath import dirname, join, normpath, relpath
import re
import sys
from urllib.parse import urlsplit
from zipfile import ZipFile

import distribution_naming
import ir
import lite_package as lite
import packaging_archive as archive
from adapters import chatgpt, copilot, standalone_skill
from routing import compiler, route


_PREFIX = "jai-lite-modular-"
_WEB = ".ai/setup/web/"
_POLICY = _WEB + "lite-modular-policy.json"
_IMPLEMENTATION = _WEB + "lite_modular.py"
_NAMING = _WEB + "distribution_naming.py"
_STANDALONE = _WEB + "adapters/standalone_skill.py"
_COPILOT = _WEB + "adapters/copilot.py"
_COPILOT_CONFIG = _WEB + "lite_copilot_config.py"
_CATEGORY_PREFIX = "it-roles-"
_CEILING = 100
_TARGETS = ("chatgpt", "claude", "copilot")
_TARGET_ALIASES = {"chatgpt-work": "chatgpt", "standalone-skill": "claude"}
_NAVIGATION = "navigation.md"
_GLOBAL_PAGES = {
    "categories.md": "Categories", "role-ids.md": "Exact roles", "skills.md": "Source skills",
    "workflows.md": "Workflows", "commands.md": "Commands",
}
_ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_DESCRIPTION_LIMIT = 200


@dataclass(frozen=True)
class _Module:
    identifier: str
    area: str
    title: str
    categories: tuple
    roles: frozenset
    workflows: frozenset
    skills: frozenset


def _identifier(value):
    if not isinstance(value, str) or not _ID.fullmatch(value):
        raise ValueError(f"invalid modular classification ID: {value!r}")
    return value


def _title(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 160 or not value.isprintable():
        raise ValueError("invalid modular classification title")
    if any(char in value for char in "<>|`[]\\"):
        raise ValueError("modular titles must be plain text")
    return value


def _ids(values):
    if not isinstance(values, list) or len({_identifier(value) for value in values}) != len(values):
        raise ValueError("modular policy lists must contain unique canonical IDs")
    return values


def _policy(root, policy_path):
    path = root / _POLICY if policy_path is None else Path(policy_path)
    raw = route._read_checked(path.parent, path.name, route.MAX_BYTES)
    policy = ir._decode(raw)
    ir._keys(policy, "schema_version max_members warn_members max_uncompressed_bytes max_archive_bytes "
                     "partitioning areas modules")
    if policy["schema_version"] != "jai-lite-modular-policy/1" or policy["partitioning"] != "stable-explicit":
        raise ValueError("unsupported modular policy or semantic partitioning mode")
    maximum, warning = policy["max_members"], policy["warn_members"]
    if not (type(warning) is int and type(maximum) is int and 1 <= warning <= maximum <= _CEILING):
        raise ValueError(f"require 1 <= warn_members <= max_members <= {_CEILING}")
    limits = archive.Limits(maximum, policy["max_uncompressed_bytes"], policy["max_archive_bytes"])
    archive._check_limits(limits)
    if limits.max_wire_bytes is None:
        raise ValueError("modular policy must set a ZIP byte limit")
    if not isinstance(policy["areas"], dict) or not isinstance(policy["modules"], dict):
        raise ValueError("modular policy needs area and module maps")
    for key, title in policy["areas"].items():
        _identifier(key)
        _title(title)
    return policy, raw, limits


def _workflow_roles(workflow):
    return {
        endpoint["id"] for step in workflow["steps"]
        for endpoint in (step["target"], *(entry for targets in step["variant_targets"].values()
                                          for entry in targets.values()))
        if endpoint and endpoint["kind"] == "role"
    }


def _claim(owners, identifiers, available, module):
    for identifier in identifiers:
        if identifier in owners or identifier not in available:
            raise ValueError(f"{module} classifies a duplicate or unknown canonical ID: {identifier}")
        owners[identifier] = module


def _partition(index, policy):
    entries, categories = index["entries"], index["categories"]
    modules = {}
    category_owner, workflow_owner, skill_owner, split_roles = {}, {}, {}, {}
    for key, spec in sorted(policy["modules"].items()):
        if not chatgpt._name(_PREFIX + _identifier(key)):
            raise ValueError(f"module ID exceeds the skill name bound: {key}")
        if not isinstance(spec, dict):
            raise ValueError(f"expected a module classification object for {key}")
        required = "area title categories workflows skills"
        ir._keys(spec, required + (" role_branches" if "role_branches" in spec else ""))
        if _identifier(spec["area"]) not in policy["areas"]:
            raise ValueError(f"unknown thematic area for {key}")
        _title(spec["title"])
        _claim(category_owner, [_CATEGORY_PREFIX + value for value in _ids(spec["categories"])], categories, key)
        _claim(workflow_owner, _ids(spec["workflows"]), entries["workflow"], key)
        _claim(skill_owner, _ids(spec["skills"]), entries["skill"].keys() - categories.keys(), key)
        _claim(split_roles, _ids(spec.get("role_branches", [])), entries["role"], key)
        modules[key] = (spec["area"], spec["title"])
    missing = categories.keys() - category_owner.keys()
    if missing:
        raise ValueError("assign canonical categories to a stable thematic module: " + ", ".join(sorted(missing)))

    role_owner = {}
    for identifier, role in entries["role"].items():
        branch = next((name for name in (identifier, *reversed(role["ancestry"])) if name in split_roles), None)
        role_owner[identifier] = split_roles[branch] if branch else category_owner[role["categories"][0]]

    for identifier in sorted(entries["workflow"].keys() - workflow_owner.keys()):
        dependencies = _workflow_roles(entries["workflow"][identifier])
        votes = Counter(modules[role_owner[role]][0] for role in dependencies)
        if not votes:
            raise ValueError(f"classify {identifier} in the policy: its workflow has no fixed role endpoint")
        key = "workflow-" + identifier
        if key in modules or not chatgpt._name(_PREFIX + key):
            raise ValueError(f"assign {identifier} an explicit module ID in the policy")
        area = min(votes, key=lambda value: (-votes[value], value))
        modules[key] = (area, entries["workflow"][identifier]["name"])
        workflow_owner[identifier] = key

    shared_skills = entries["skill"].keys() - categories.keys() - skill_owner.keys()
    result = {}
    for identifier, (area, title) in sorted(modules.items()):
        role_ids = frozenset(role for role, owner in role_owner.items() if owner == identifier)
        workflow_ids = frozenset(key for key, owner in workflow_owner.items() if owner == identifier)
        skill_ids = frozenset(key for key, owner in skill_owner.items() if owner == identifier)
        category_ids = tuple(key for key, owner in sorted(category_owner.items()) if owner == identifier)
        if not (role_ids or workflow_ids or skill_ids):
            raise ValueError(f"module {identifier} has no professional scope")
        result[identifier] = _Module(identifier, area, title, category_ids, role_ids, workflow_ids,
                                     skill_ids | shared_skills)
    return result


def _phrase(text):
    phrase = " ".join(text.split()).strip(" .")
    first = re.match(r"[A-Za-z]+", phrase)
    return phrase[:1].lower() + phrase[1:] if first and first[0].istitle() else phrase


def _workflow_labels(row):
    name = _phrase(row["name"])
    acronyms = {token.lower(): token for token in re.findall(r"\b[A-Z][A-Z0-9]+\b", row["name"])}
    shorter = " ".join(acronyms.get(word, word) for word in row["id"].split("-"))
    return (name, shorter) if len(shorter) < len(name) else (name,)


def _fit_description(scope, workflows, outputs):
    first_fitting = scope
    for count in (2, 1, 0):
        for choices in combinations(workflows, count):
            for labels in product(*choices):
                text = f'{scope} Use for {" or ".join(labels)}.' if labels else scope
                if len(text) > _DESCRIPTION_LIMIT:
                    continue
                if first_fitting == scope:
                    first_fitting = text
                for output in outputs:
                    if output and output.casefold() not in text.casefold():
                        candidate = f"{text} Typical drafts include {output}."
                        if len(candidate) <= _DESCRIPTION_LIMIT:
                            return candidate
    return first_fitting


def _description(source, module):
    entries = source.index["entries"]
    title = _phrase(module.title)
    if len(title) > _DESCRIPTION_LIMIT - len("Draft guidance for ."):
        title = module.identifier.replace("-", " ")
    scope = f"Draft guidance for {title}."
    topics = route._tokens(module.title)
    for category in module.categories:
        topics |= route._tokens(source.index["categories"][category]["label"])

    owned = [entries["workflow"][key] for key in sorted(module.workflows)]
    workflows = [_workflow_labels(row) for row in owned if _phrase(row["name"]).casefold() not in title.casefold()]
    workflows.sort(key=lambda labels: (-len(route._tokens(labels[0]) & topics), len(labels[0]), labels[0]))
    outputs = {}
    for key in sorted(module.roles):
        row = entries["role"][key]
        if row["status"] != "DRAFT_ONLY":
            continue
        mission = source.snapshot["records"]["role"][key]["data"]["native"]["mission"]
        responsibility = route._tokens(" ".join((row["name"], mission, *row["aliases"])))
        for value in row["deliverables"]:
            phrase = _phrase(value)
            terms = route._tokens(phrase)
            score = 2 * len(terms & topics) + len(terms & topics & responsibility)
            outputs[phrase] = max(score, outputs.get(phrase, 0))
    if not outputs:
        for row in owned:
            steps = source.snapshot["records"]["workflow"][row["id"]]["data"]["steps"]
            unguarded = [step["step"] for step in row["steps"] if step["status"] != "GUARD_REQUIRED"]
            for number in unguarded:
                step = steps[number - 1]
                value = step.get("mandatory_artifact") or (step["handoff_content_contract"] or {}).get("subject")
                if isinstance(value, str) and ";" not in value:
                    phrase = _phrase(value)
                    outputs[phrase] = len(route._tokens(phrase) & topics)

    ranked_outputs = sorted(outputs, key=lambda value: (-outputs[value], len(value), value))
    return _fit_description(scope, workflows, ranked_outputs)


def _role_scope(index):
    path = "role-ids.md"
    groups = {"primary": [], "workflow-dependency": []}
    for key, row in index["entries"]["role"].items():
        name = f'{row["name"]} (`{key}`)'
        line = "- " + lite._link(path, row["navigation"], name)
        if row["module_role"] == "primary":
            fields = [", ".join(row["aliases"])] if row["aliases"] else []
            if row["status"] == "DRAFT_ONLY" and row["deliverables"]:
                fields.append(row["deliverables"][0])
            if row["status"] in {"GUARD_REQUIRED", "HANDOFF_REQUIRED"}:
                fields.append("Follow the named handoff and any required guard")
            if fields:
                line += " — " + ". ".join(fields) + "."
        groups[row["module_role"]].append(line)
    lines = ["# Exact role lookup", "", "### Primary roles", "",
             *(groups["primary"] or ["Start with an owned workflow in this module."]), "",
             "### Supporting roles for owned workflows", "",
             "Open these references when an owned workflow calls for them.", "",
             *(groups["workflow-dependency"] or ["This module has no additional supporting roles."]), ""]
    return "\n".join(lines).encode()


def _scope(source, module):
    roles = module.roles | frozenset().union(
        *(_workflow_roles(source.index["entries"]["workflow"][key]) for key in module.workflows)
    )
    categories = set(module.categories) | {category for key in roles
                                          for category in source.index["entries"]["role"][key]["categories"]}
    selections = {"role": roles, "workflow": module.workflows, "skill": module.skills | categories}
    index = {key: value for key, value in source.index.items() if key not in {"entries", "categories"}}
    index["module"] = module.identifier
    index["entries"] = {kind: {key: deepcopy(source.index["entries"][kind][key]) for key in sorted(ids)}
                        for kind, ids in selections.items()}
    files = {}
    index["categories"] = compiler._category_pages(source.snapshot, files, index["entries"]["role"],
                                                  selected=categories)
    for kind, label in (("skill", "Skill"), ("workflow", "Workflow")):
        path = kind + "s.md"
        files[path] = (f"# {label} index\n\n" + "\n".join(
            "- " + lite._link(path, entry["navigation"], f'{entry["name"]} (`{entry["id"]}`)')
            for entry in index["entries"][kind].values()
        ) + "\n").encode()
    files.update(lite._selection_pages(source.before | files, index, source.command_map))
    assessment_pages, _ = lite._assessment_pages(source.snapshot, index, source.before | files)
    files.update(assessment_pages)
    for key, row in index["entries"]["role"].items():
        primary = key in module.roles
        row["module_role"] = "primary" if primary else "workflow-dependency"
        files[row["navigation"]] = source.projected[row["navigation"]] + (
            b"\nThis role belongs to the module's primary scope.\n" if primary else
            b"\nThis module includes this role as a workflow dependency. Follow its canonical scope and guard.\n"
        )
    files["role-ids.md"] = _role_scope(index)
    return index, files


def _layout(index):
    sections = {path: (_NAVIGATION, title) for path, title in _GLOBAL_PAGES.items()}
    for key, row in index["categories"].items():
        sections[row["navigation"]] = (_NAVIGATION, "Category " + key)
        row["navigation"] = _NAVIGATION
    for key, row in index["entries"]["skill"].items():
        sections[row["navigation"]] = (_NAVIGATION, "Source skill " + key)
        row["section"] = row["navigation"]
        row["reference"] = row["navigation"] = _NAVIGATION
    for row in index["entries"]["role"].values():
        sections[row["reference"]] = (row["navigation"], "Role reference")
        row["reference"] = row["navigation"]
    for row in index["entries"]["workflow"].values():
        for step in row["steps"]:
            if step["variants"]:
                step["sections"] = {"base": step["reference"], "variants": dict(step["variants"])}
            for number, (variant, path) in enumerate(step["variants"].items(), 1):
                sections[path] = (step["reference"], f"Variant {number}")
                step["variants"][variant] = step["reference"]
    return sections


def _rewrite(text, source, destination, sections, *, relocate=False):
    def replace(match):
        position = 1 if match[1] is not None else 2
        link = match[position]
        url = urlsplit(link)
        if url.scheme or url.netloc or not url.path:
            return match[0]
        target = normpath(join(dirname(source), url.path))
        if target == normpath(join(dirname(destination), url.path)) and target not in sections:
            return match[0]
        path, heading = sections.get(target, (target, None))
        fragment = url.fragment or (heading.lower().replace(" ", "-") if heading else "")
        relative = "" if path == destination and fragment else relpath(path, dirname(destination) or ".")
        new = relative + (f"#{fragment}" if fragment else "")
        begin, end = match.start(position) - match.start(), match.end(position) - match.start()
        return match[0][:begin] + new + match[0][end:]

    # Fenced workflow bindings and role examples are data, even when they quote a Markdown link.
    lines = []
    fence = None
    for line in text.splitlines(keepends=True):
        marker = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        if marker:
            if fence is None:
                fence = marker[1]
            elif marker[1].startswith(fence):
                fence = None
        elif fence is None:
            line = chatgpt._MARKDOWN_LINK.sub(replace, line)
            line = chatgpt._MARKDOWN_DEFINITION.sub(replace, line)
            if relocate:
                line = chatgpt._RESOURCE_CODE.sub(replace, line)
        lines.append(line)
    return "".join(lines)


def _entry(source, module, name, description):
    text = lite._ENTRY.format(catalogue=lite._CATALOGUE, release=source.snapshot["package"]["release"],
                             source=source.snapshot["package"]["source_sha256"])
    _, _, body = text.split("---\n", 2)
    text = f"---\nname: {name}\ndescription: {json.dumps(description, ensure_ascii=False)}\n---\n{body}"
    text = text.replace("# JAI Lite for Work", "# JAI Lite Modular\n\n" + module.title, 1)
    start = text.index("1. Use the supplied deliverable")
    end = text.index("3. Open only")
    catalogue = lite._CATALOGUE
    text = text[:start] + f"""## When to use this module

Use the [owned workflow index]({catalogue}/workflows.md) and [primary roles]({catalogue}/role-ids.md)
to decide whether this module covers the request. Supporting roles, scoped knowledge, shared
policies and security guards provide context for selected work. Open a supporting role when
an owned workflow calls for it, and follow its canonical scope and guard.

1. Prefer an exact owned workflow or primary role ID. Compare names, aliases,
   expected deliverables and scope before selecting. For explicit source skill or command
   requests, check the [source skill index]({catalogue}/skills.md) or [command guide]({catalogue}/commands.md).
   Shared references and commands do not extend the module's primary scope.
2. If the intent is ambiguous, ask which deliverable or workflow the user needs.
   Report `AMBIGUOUS_ROLE` for conflicting role matches or `AMBIGUOUS` for other
   conflicting matches. For an out-of-scope request, report `OUT_OF_SCOPE`. Use the
   public module catalogue to identify a suitable module, or suggest a native JAI handoff.
   If a request spans modules, leave each workflow with its owner. Draft the in-scope
   portion and identify the remaining work so the user can select the appropriate
   module if needed. Use the local workflow's supporting roles for its handoffs.
   The host controls activation and any further selection.
""" + text[end:]
    text = text.replace("Open the\n   selected step and exact applicable variant.",
                        "Open the\n   selected step and use only its exact applicable variant section.")
    text = text.replace("These Markdown instructions provide the complete Lite path.",
                        "These Markdown instructions and references cover this module's advisory scope.")
    for path, title in _GLOBAL_PAGES.items():
        text = text.replace(f"/{path})", f"/{_NAVIGATION}#{title.lower().replace(' ', '-')})")
    return text.encode()


def _relocate_index(index, paths):
    """Project only reference fields, leaving canonical provenance and identities intact."""
    for row in index["categories"].values():
        row["navigation"] = paths[row["navigation"]]
    # All modules share the canonical guard map before layout projection.
    index["guards"] = deepcopy(index["guards"])
    for guard in index["guards"].values():
        guard["path"] = paths[guard["path"]]
    for entries in index["entries"].values():
        for row in entries.values():
            for field in ("reference", "navigation"):
                row[field] = paths[row[field]]
            row["guards"] = [paths[path] for path in row["guards"]]
            for part in row.get("knowledge", []):
                part["files"] = [paths[path] for path in part["files"]]
            for step in row.get("steps", []):
                for field in ("reference", "constraints"):
                    step[field] = paths[step[field]]
                step["guards"] = [paths[path] for path in step["guards"]]
                step["variants"] = {key: paths[path] for key, path in step["variants"].items()}


def _logical_files(source, module, build_inputs, description, *, target):
    index, scoped = _scope(source, module)
    origins = lite._origins(source.snapshot, index)
    sections = _layout(index)
    names = {path for path in origins if path != "SKILL.md"}
    relocation = None
    links = sections
    if target == "copilot":
        destinations = (names - sections.keys()) | {path for path, _ in sections.values()}
        relocation = copilot.catalogue_paths(destinations | {"index.json", "manifest.json"})
        links = {path: (relocation[destination], heading) for path, (destination, heading) in sections.items()}
        links.update({path: (relocation[path], None) for path in destinations - sections.keys()})
    fragments = source.projected | scoped
    blocks, contributors, spans = {}, {}, {}
    for path in [*sorted(names - sections.keys()), *sections]:
        destination, heading = sections.get(path, (path, None))
        raw = fragments[path].decode()
        if path.endswith(".md"):
            emitted = relocation[destination] if relocation is not None else destination
            raw = _rewrite(raw, path, emitted, links, relocate=relocation is not None)
        block = (f"\n## {heading}\n\n{raw}" if heading else raw).encode()
        member = blocks.setdefault(destination, bytearray())
        spans[path] = [len(member), len(member) + len(block)]
        member.extend(block)
        contributors.setdefault(destination, []).append(path)
    for row in index["entries"]["skill"].values():
        row["section"] = spans[row["section"]]
    for row in index["entries"]["workflow"].values():
        for step in row["steps"]:
            if "sections" in step:
                scope = step["sections"]
                step["sections"] = {"base": spans[scope["base"]], "variants": {
                    key: spans[path] for key, path in scope["variants"].items()
                }}
    files = {path: bytes(raw) for path, raw in blocks.items()}
    if relocation is not None:
        _relocate_index(index, relocation)
    files["index.json"] = ir.encode(index)
    emitted_files = {relocation[path]: raw for path, raw in files.items()} if relocation is not None else files
    manifest = source.manifest | {"files": lite._member_records(emitted_files)}
    route._validate_manifest(manifest)
    route._validate_metadata(manifest, index)
    files["manifest.json"] = ir.encode(manifest)

    name = _PREFIX + module.identifier
    skill = "skills/" + name
    common_sources = {_IMPLEMENTATION, _POLICY, ".ai/runtime/policy.json", *build_inputs}
    activation_sources = common_sources | set().union(*(
        lite._record_sources(source.snapshot, source.index["entries"][kind][key]["canonical"])
        for kind, keys in (("role", module.roles), ("workflow", module.workflows)) for key in keys
    ), *(
        lite._record_sources(source.snapshot, source.index["categories"][key]["canonical"])
        for key in module.categories
    ))
    merged = {}
    for path, paths in contributors.items():
        primary = next((origins[key] for key in paths if origins[key][2] and key.startswith("references/role/")),
                       origins[paths[0]])
        reference, _, identity = primary
        sources = set().union(*(origins[key][1] for key in paths))
        build_sources = {_IMPLEMENTATION, _POLICY}
        if relocation is not None:
            build_sources.add(_COPILOT)
        merged[path] = (reference, sources | build_sources, identity)
    all_sources = set().union(*(row[1] for row in merged.values())) | common_sources
    for path in ("index.json", "manifest.json"):
        merged[path] = (_IMPLEMENTATION, all_sources, None)
    projected = [
        lite._logical(source.snapshot, source.projected, build_inputs, path, f"{skill}/{lite._CATALOGUE}/{path}",
                      raw, merged[path], components=(key for key in contributors.get(path, ()) if key != path))
        for path, raw in files.items()
    ]
    entry = _entry(source, module, name, description)
    if relocation is not None:
        entry += (b"\nThe optional local Python reader in `scripts/lite_route.py` has no verified "
                  b"Copilot runtime support. Follow the Markdown instructions and references when "
                  b"script execution is unavailable.\n")
    projected.append(lite._logical(source.snapshot, {}, build_inputs, "SKILL.md", skill + "/SKILL.md",
                                   entry,
                                   (_IMPLEMENTATION, activation_sources, None)))
    for path, reference in lite._TOOLS.items():
        projected.append(lite._logical(source.snapshot, source.before, build_inputs, path, f"{skill}/scripts/{path}",
                                       source.before[path], (reference, {reference}, None)))
    projected.append(lite._logical(source.snapshot, {}, build_inputs, "lite_route.py", skill + "/scripts/lite_route.py",
                                   lite._LAUNCHER.encode(), (lite._IMPLEMENTATION, {lite._TOOLS["route.py"]}, None)))
    raw = source.before["LICENSE"]
    projected.append(archive.LogicalFile("LICENSE", raw, ir._sha(raw), "LICENSE", ir._sha(raw), "BSD-4-Clause"))
    return projected, index, relocation


def _archive_plan(source, module, target, limits, build_inputs, description):
    files, index, relocation = _logical_files(source, module, build_inputs, description, target=target)
    name = _PREFIX + module.identifier
    if target == "chatgpt":
        logo = source.snapshot["resources"][lite.inventory.LITE_BRAND_SOURCE]
        files.append(archive.LogicalFile(chatgpt.LITE_ICON_PATH, logo["content"].encode(), logo["sha256"],
                                         lite.inventory.LITE_BRAND_SOURCE, logo["sha256"], logo["license"]))
        version = ".".join(str(int(part)) for part in source.snapshot["package"]["release"].split("."))
        adapter = chatgpt.ChatGPTAdapter(name, version, description, lite=True)
        surface = "work"
        omissions = lite._OMISSIONS
    elif target == "claude":
        adapter = standalone_skill.StandaloneSkillAdapter(name)
        surface = "standalone"
        omissions = tuple(item for item in lite._OMISSIONS if item != "standalone-skill")
    else:
        adapter = copilot.CopilotSkillAdapter(name, relocation)
        surface = "skill"
        omissions = tuple(item for item in lite._OMISSIONS if item != "chat")
    count = len(files) + (adapter.spec.manifest_path is not None)
    if count > limits.max_members:
        _budget_error(module, index, count, limits)
    plan = archive.FilePlan(tuple(files), omissions, tuple(sorted(build_inputs.items())), source.command_map)
    return (plan, adapter, surface, "A"), index


def _budget_error(module, index, count, limits):
    roles = index["entries"]["role"]
    workflows = index["entries"]["workflow"]
    knowledge = Counter({key: sum(len(part["files"]) for part in row["knowledge"])
                         for key, row in roles.items() if row["knowledge"]})
    workflow_cost = {key: len(row["steps"]) + 2 for key, row in workflows.items()}
    raise ValueError(
        f"{module.identifier}: {count} ZIP members exceed the {limits.max_members} member budget. "
        f"Roles: {len(roles)} including {len(roles) - len(module.roles)} workflow dependencies. "
        f"Scoped knowledge members by role: {dict(knowledge.most_common())}. "
        f"Workflow members by workflow: {workflow_cost}. "
        "Give an intact workflow, canonical category or role ancestry branch its own stable module ID "
        "in the policy and keep its dependency closure. If one workflow alone exceeds the budget, "
        "review its step projection and scoped resources without dropping dependencies."
    )


def _module_record(module, index, package, policy, description):
    with ZipFile(BytesIO(package.archive)) as bundle:
        members = bundle.infolist()
    counts = {
        "members": len(members), "uncompressed_bytes": sum(item.file_size for item in members),
        "compressed_member_bytes": sum(item.compress_size for item in members),
        "archive_bytes": len(package.archive),
        "max_directory_depth": max(item.filename.count("/") for item in members),
        "max_member_bytes": max(item.file_size for item in members),
    }
    entries = index["entries"]
    return {
        "id": module.identifier, "skill_name": _PREFIX + module.identifier,
        "area": module.area, "title": module.title, "description": description, **counts,
        "primary_categories": [index["categories"][key]["label"] for key in module.categories],
        "capacity_warning": counts["members"] >= policy["warn_members"],
        "roles": {key: {"name": row["name"], "status": row["status"], "primary": key in module.roles}
                  for key, row in entries["role"].items()},
        "workflows": {key: {"title": row["name"], "steps": len(row["steps"]), "guard": row["guard"]}
                      for key, row in entries["workflow"].items()},
        "source_skills": sorted(entries["skill"]),
        "categories": sorted(index["categories"]),
        "guards": sorted(index["guards"]),
        "scoped_knowledge": {key: [part["id"] for part in row["knowledge"]]
                             for key, row in entries["role"].items() if row["knowledge"]},
        "archive_sha256": package.sha256,
    }


def _catalogue(source, modules, target, policy, selected, raw_policy):
    expected = {key: set(entries) for key, entries in source.index["entries"].items()}
    expected.update(command=set(dict(source.command_map)), guard=set(source.index["guards"]))
    expected["knowledge"] = {f'{key}:{part["id"]}' for key, row in source.index["entries"]["role"].items()
                             for part in row["knowledge"]}
    coverage = {key: Counter() for key in expected}
    for _, index, _ in modules:
        for key in ("role", "skill", "workflow"):
            coverage[key].update(index["entries"][key].keys())
        coverage["command"].update(index["commands"]["work"].keys())
        coverage["guard"].update(index["guards"].keys())
        coverage["knowledge"].update(f'{key}:{part["id"]}' for key, row in index["entries"]["role"].items()
                                     for part in row["knowledge"])
    if not selected and any(set(coverage[key]) != ids for key, ids in expected.items()):
        missing = {key: sorted(ids - coverage[key].keys()) for key, ids in expected.items()}
        raise ValueError(f"modular distribution fails canonical inventory coverage: {missing}")
    return {
        "schema_version": "jai-lite-modular-catalogue/1", "target": target,
        "qualification": "unqualified", "complete_family": not selected,
        "release": source.snapshot["package"]["release"],
        "source": source.snapshot["package"], "ir_sha256": ir._sha(source.inventory[0]),
        "policy_sha256": ir._sha(raw_policy),
        "policy": {key: policy[key] for key in ("max_members", "warn_members", "partitioning",
                                               "max_archive_bytes", "max_uncompressed_bytes")}
                  | {"external_member_ceiling": _CEILING},
        "areas": policy["areas"], "modules": [record for _, _, record in modules],
        "coverage": {key: {"expected": len(ids), "covered": len(coverage[key]),
                           "copies": sum(coverage[key].values()),
                           "duplicated": {item: count for item, count in sorted(coverage[key].items()) if count > 1}}
                     for key, ids in expected.items()},
    }


def _catalogue_markdown(catalogue):
    target = catalogue["target"]
    title = {"chatgpt": "ChatGPT Work plugins", "claude": "Claude standalone Agent Skills",
             "copilot": "Microsoft Copilot skills"}[target]
    install = {
        "chatgpt": "Upload the module ZIP as a private plugin in an eligible ChatGPT Work workspace.",
        "claude": "Upload the ZIP using your host's standalone skill import control, or extract its single skill "
                  "folder into a host-supported Agent Skills directory.",
        "copilot": "Upload the module ZIP directly as a personal skill if eligible, or use Agent Builder and "
                   "copy the fields from the matching Copilot configuration file.",
    }
    lines = [
        f'# JAI Lite Modular {catalogue["release"]}', "", f"Format for this catalogue is **{title}**.", "",
        "These packages provide professional guidance and draft support within their listed scope.",
        "Install one or several modules from the same JAI release. Where supported, your AI host may select "
        "enabled modules from the request. Selection depends on your account and settings and can vary.",
        "Choose Complete for broad coverage or relevant modules for targeted work. For a multi-part request, "
        "select the owning modules as needed. Supporting roles, policies and guard references serve owned work.",
        "Use the named handoff for guarded work or for capabilities outside the installed scope.", "",
        "## Install", "",
        "1. Verify the downloads using the supplied versioned SHA-256 file.",
        "2. " + install[target],
        "3. Select the skill by name if the host misses a relevant module or you want an explicit choice.", "",
        "The layouts and links pass offline validation. This build carries no live provider qualification.",
        "Live Microsoft Copilot import and activation are NOT_OBSERVED.", "",
        "| Module | Professional scope | ZIP members |",
        "| --- | --- | ---: |",
    ]
    if catalogue.get("agents"):
        lines[-2:] = ["## Complete Copilot agent packages", "",
                  "Each application ZIP contains the selected skills and prepared agent metadata. "
                  "Import requires an eligible Microsoft tenant and applicable app upload permissions. "
                  "Live provider interoperability remains NOT_OBSERVED.", "",
                  "| Agent | Included modules | Skill files | Package bytes | App package |",
                  "| --- | --- | ---: | ---: | --- |"]
        for agent in catalogue["agents"]:
            lines.append(f'| {agent["name"]} | {", ".join(agent["modules"])} | {agent["skill_members"]} | '
                         f'{agent["archive_bytes"]} | `{agent["archive"]}` |')
        lines += ["", "## Modular skill packages", "", "| Module | Professional scope | ZIP members |",
                  "| --- | --- | ---: |"]
    for row in catalogue["modules"]:
        warning = " (capacity warning)" if row["capacity_warning"] else ""
        lines.append(f'| `{row["id"]}` | {row["title"]} | {row["members"]}{warning} |')
    for row in catalogue["modules"]:
        lines += ["", f'## {row["title"]}', "", catalogue["areas"][row["area"]], "",
                  row["description"], "",
                  f'Import `{row["archive"]}` and select `{row["skill_name"]}`.', "",
                  "### Workflows", ""]
        lines.extend(f'- {workflow["title"]} (`{key}`, {workflow["steps"]} steps)'
                     for key, workflow in row["workflows"].items())
        if not row["workflows"]:
            lines.append("This module supplies role and source skill references.")
        lines += ["", "### Roles", ""]
        for key, role in row["roles"].items():
            scope = "primary scope" if role["primary"] else "workflow dependency"
            lines.append(f'- {role["name"]} (`{key}`, {scope}, `{role["status"]}`)')
        if not row["roles"]:
            lines.append("Follow the owning specialist and human handoffs named in the workflow.")
        lines += ["", "### Source skills", "", ", ".join(f"`{key}`" for key in row["source_skills"])]
    return ("\n".join(lines) + "\n").encode()


def build_export(root, *, modules=(), target="chatgpt-work", policy_path=None, agent_mode=None):
    """Build the selected JAI Lite Modular archives and exact verification files.

    Args:
        root: Trusted checkout or full universal release tree.
        modules: Unique module IDs, or empty for complete canonical coverage.
        target: ChatGPT, Claude or Copilot layout, including historical selector aliases.
        policy_path: Optional capacity and semantic classification policy override.
        agent_mode: None for skills only, 'selected' for one selected Copilot app or
            'recommended' for all recommended Copilot apps.
    Returns:
        The release string and a flat mapping of export filenames to bytes.
    Raises:
        ValueError, OSError: An invalid request, source, closure, format or capacity.
    """
    target = _TARGET_ALIASES.get(target, target)
    wanted = tuple(modules)
    if target not in _TARGETS:
        raise ValueError("unknown modular target")
    if (agent_mode not in (None, "selected", "recommended")
            or agent_mode is not None and target != "copilot"
            or agent_mode == "selected" and not wanted
            or agent_mode == "recommended" and wanted):
        raise ValueError("Copilot agent mode selected requires explicit modules; recommended requires the complete family")
    root = Path(root).resolve()
    policy, raw_policy, limits = _policy(root, policy_path)
    if target == "copilot":
        policy = policy | {"max_members": min(policy["max_members"], copilot.MAX_MEMBERS),
                           "warn_members": min(policy["warn_members"], copilot.WARN_MEMBERS),
                           "max_archive_bytes": min(policy["max_archive_bytes"], copilot.MAX_ARCHIVE_BYTES),
                           "max_uncompressed_bytes": min(policy["max_uncompressed_bytes"], copilot.MAX_ARCHIVE_BYTES)}
        limits = archive.Limits(policy["max_members"], policy["max_uncompressed_bytes"], policy["max_archive_bytes"])
    source = lite._projection(root)
    partition = _partition(source.index, policy)
    if len(set(wanted)) != len(wanted) or set(wanted) - partition.keys():
        raise ValueError("select unique module IDs from: " + ", ".join(partition))
    selected = [partition[key] for key in sorted(wanted or partition.keys())]
    inputs = source.build_inputs | {_POLICY: raw_policy}
    generators = [(_IMPLEMENTATION, __file__), (_NAMING, distribution_naming.__file__),
                  (_STANDALONE, standalone_skill.__file__)]
    if target == "copilot":
        import lite_copilot_config as copilot_config
        generators.extend([(_COPILOT, copilot.__file__), (_COPILOT_CONFIG, copilot_config.__file__)])
    for path, loaded_from in generators:
        inputs[path] = route._read(root, path, route.MAX_BYTES)
        if inputs[path] != Path(loaded_from).read_bytes():
            raise ValueError(f"source tree generator differs from the running generator: {path}")
    descriptions = [_description(source, module) for module in selected]
    plans = [_archive_plan(source, module, target, limits, inputs, description)
             for module, description in zip(selected, descriptions)]
    results = archive.build_many((plan for plan, _ in plans), limits=limits, inventory=source.inventory)
    release = source.snapshot["package"]["release"]
    files, records = {}, []
    for module, ((plan, _, _, _), index), description in zip(selected, plans, descriptions):
        try:
            package = next(results)
        except archive.PackagingError as error:
            if error.code == "LIMIT_EXCEEDED":
                largest = sorted(plan.files, key=lambda file: (-len(file.content), file.path))[:5]
                detail = ", ".join(f"{file.path} ({len(file.content)} bytes)" for file in largest)
                raise ValueError(f"{module.identifier}: {error}. Largest planned members: {detail}. "
                                 "Move an intact workflow or a canonical role branch to its own stable module ID.") from error
            raise ValueError(f"{module.identifier}: {error}") from error
        name = distribution_naming.platform_stem(_PREFIX.removesuffix("-"), release, target,
                                                  module=module.identifier)
        record = _module_record(module, index, package, policy, description) | {"archive": name + ".zip"}
        if target == "copilot":
            record["starter_prompts"] = copilot_config.module_prompts(index)
        records.append((module, index, record))
        files.update({name + ".zip": package.archive, name + ".manifest.json": package.manifest,
                      name + ".envelope.json": package.envelope})
    catalogue = _catalogue(source, records, target, policy, bool(wanted), raw_policy)
    catalogue["module_inventory"] = sorted(partition)
    if target == "copilot":
        catalogue["policy"].update(max_directory_depth=copilot.MAX_DIRECTORY_DEPTH,
                                   max_file_bytes=copilot.MAX_FILE_BYTES,
                                   max_instruction_characters=copilot.MAX_INSTRUCTION_CHARACTERS)
        files.update(copilot_config.build_configs(catalogue))
        if agent_mode is not None:
            from adapters import copilot_agent
            catalogue["agents"], app_files = copilot_agent.build_agents(root, catalogue, files, agent_mode)
            files.update(app_files)
    stem = distribution_naming.platform_stem(_PREFIX.removesuffix("-"), release, target)
    files[f"{stem}.catalogue.json"] = ir.encode(catalogue)
    files[f"{stem}.catalogue.md"] = _catalogue_markdown(catalogue)
    files[f"{stem}.sha256"] = "".join(f"{ir._sha(raw)}  {name}\n" for name, raw in sorted(files.items())).encode()
    return release, files


def main(argv=None):
    """Verify an export byte for byte against its selected canonical source plan.

    Args:
        argv: Optional arguments selecting root, existing export and build options.
    Returns:
        Zero for an exact match, one for an invalid source or export.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    actions = parser.add_subparsers(dest="action", required=True)
    verify = actions.add_parser("verify")
    verify.add_argument("--directory", type=Path, required=True)
    verify.add_argument("--module", action="append", default=[])
    verify.add_argument("--target", choices=(*_TARGETS, *_TARGET_ALIASES), default=_TARGETS[0])
    verify.add_argument("--policy", type=Path)
    verify.add_argument("--agent-mode", choices=("selected", "recommended"))
    args = parser.parse_args(argv)
    try:
        version, files = build_export(args.root, modules=args.module, target=args.target,
                                      policy_path=args.policy, agent_mode=args.agent_mode)
        directory = args.directory
        if directory.is_symlink() or {path.name for path in directory.iterdir()} != files.keys():
            raise ValueError("export directory differs from the canonical file set")
        for name, expected in files.items():
            if route._read_checked(directory, name, len(expected)) != expected:
                raise ValueError(f"{name} differs from the canonical export")
    except (OSError, ValueError) as error:
        print(f"Modular export rejected: {error}", file=sys.stderr)
        return 1
    print(f"Verified JAI Lite Modular {version} {args.target}: {len(files)} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
