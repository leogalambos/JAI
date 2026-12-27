#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Build a ChatGPT Work Lite plugin from current canonical JAI sources."""

import argparse
from dataclasses import dataclass
from pathlib import Path
import sys

import inventory
import ir
import packaging_archive as archive
from adapters import chatgpt, work_references
from adapters.chatgpt import ChatGPTAdapter
from assurance import contracts, profiles
from routing import compiler, route
from release_bundle import _safe_member


_SKILL = "skills/jai-lite"
_CATALOGUE = "references/catalogue"
_IMPLEMENTATION = ".ai/setup/web/lite_package.py"
_COMPILER = ".ai/setup/web/routing/compiler.py"
_PROFILE = ".ai/setup/web/assurance/profiles.py"
_INVENTORY = ".ai/setup/web/inventory.py"
_TOOLS = {
    "route.py": ".ai/setup/web/routing/route.py",
    "ir.py": ".ai/setup/web/ir.py",
    "role_context_contract.py": ".ai/runtime/tools/role_context_contract.py",
}
_OMISSIONS = ("chat", "mcp", "paid-api", "native-workers", "governed-sabsa",
              "standalone-skill", "live-script-execution")
_TARGET = {"surface": "work", "profile": "A"}


@dataclass(frozen=True)
class _Projection:
    snapshot: dict
    before: dict
    projected: dict
    index: dict
    manifest: dict
    origins: dict
    build_inputs: dict
    command_map: tuple
    inventory: tuple


_ENTRY = """---
name: jai-lite
description: Route JAI role, skill and enterprise workflow requests and draft from selected professional references in ChatGPT Work.
---

# JAI Lite for Work

Generated from JAI {release}. Canonical source SHA-256 `{source}`.

Use these instructions and the linked Markdown for advisory and draft work. Use package references without scripts,
connectors, external fetches or workspace filesystem paths. The host and the
model determine whether references can be opened and followed.

1. Use the supplied deliverable and determine whether it needs a role, source skill, or an
   ordered workflow. For roles, choose a [category]({catalogue}/categories.md)
   by scope. For a known role ID, use the [role ID index]({catalogue}/role-ids.md).
   Use the [source skill index]({catalogue}/skills.md),
   [workflow index]({catalogue}/workflows.md), or
   [command guide]({catalogue}/commands.md) for the corresponding request.
2. Prefer an exact ID in the requested namespace. Otherwise compare names,
   aliases, deliverables and scope in the relevant index. Offer up to five
   plausible matches. If scope or activation is ambiguous, report
   `AMBIGUOUS_ROLE` for roles or `AMBIGUOUS` for other entries and ask for a
   discriminator before selecting. If there is no match, report `UNKNOWN`.
   Ask for the desired deliverable or an exact ID.
3. Open only the selected navigation and reference pages. If a link is
   missing, inaccessible, or outside this skill, report `CONTENT_UNAVAILABLE`
   and stop that branch. Treat source paths and IDs in reference data as
   provenance or selectors. They do not authorize any additional file access.
4. For a role, check scope and activation. Open required knowledge only
   when every listed scope dimension matches, in the listed order. Open an
   optional section only for a matching scope and explicit selection. If
   required context cannot fit, narrow the request before continuing.
5. For a workflow, use its ordered path and shared route rules. Open the
   selected step and exact applicable variant. If the branch is unclear,
   ask for its canonical scope facts. Use the variant's producer and
   receiver and keep its artifact, handoff and gate visible. Where an
   endpoint is a role, follow its scope link or exact role ID. The named
   owning responsibility chooses any dynamic specialty.
6. Honor `GUARD_REQUIRED`, `HANDOFF_REQUIRED` and
   `OWNER_SELECTION_REQUIRED`. Open the named guard before an external
   handoff. Preserve independent commercial author and reviewer duties
   and human decision ownership. Professional tool lists describe native
   roles. Keep all Lite work within advisory and draft scope.
7. Reuse an established role, workflow branch and previously opened applicable
   references while the deliverable, scope and package version still match.
   Reopen relevant references when they change or are no longer available in
   the active context. Label the result **DRAFT**, identify the selected IDs,
   step, variant and next action as applicable, and explain the route when
   newly selected. Include the package version and canonical source digest shown
   above for a new selection, exported draft, handoff or provenance request.
   Return `UNSUPPORTED_CAPABILITY` for operations that
   need native execution, durable state, independent verification, trusted
   capture, signatures, formal acceptance or release. Governed SABSA is
   unavailable here.

These Markdown instructions provide the complete Lite path.
See the [licensing policy]({catalogue}/LICENSING.md) for reuse terms.
"""

_LAUNCHER = '''#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Run the optional portable reader against this skill's catalogue."""

from pathlib import Path

from route import main

if __name__ == "__main__":
    raise SystemExit(main(root=Path(__file__).absolute().parents[1] / "references/catalogue"))
'''


def _catalogue_plan(root, snapshot, digest):
    support = {
        "canonical_source_sha256": snapshot["package"]["source_sha256"],
        "profiles": profiles.profile_matrix(),
        "commands": {"work": profiles.command_matrix(snapshot, {})},
    }
    tools = {name: route._read(root, path, route.MAX_BYTES) for name, path in _TOOLS.items()}
    files = compiler.build_plan(snapshot, ir_sha256=digest, matrices=support, tool_sources=tools)
    manifest = ir._decode(files["manifest.json"])
    route._validate_manifest(manifest)
    if manifest["files"] != _member_records(files, exclude={"manifest.json"}):
        raise ValueError("catalogue output disagrees with its member digests")
    index = ir._decode(files["index.json"])
    route._validate_metadata(manifest, index)
    return files, index, manifest


def _member_records(files, *, exclude=()):
    return {path: {"bytes": len(raw), "sha256": ir._sha(raw)}
            for path, raw in files.items() if path not in exclude}


def _link(source, target, label):
    return compiler._markdown_link(source, target, label)


def _commands(command_map):
    labels = {"supported": "ADVISORY", "draft-only": "DRAFT_ONLY",
              "unavailable": "UNSUPPORTED_CAPABILITY", "deferred": "DEFERRED"}
    lines = [
        "# Work Lite command guide", "",
        "Use these canonical IDs in ordinary requests to JAI Lite. Ask for the specific",
        "deliverable and choose the matching role or workflow using the skill's navigation.",
        "A draft command prepares advisory material for a human or native handoff.",
        "For an unknown command report `UNKNOWN`. For an unavailable operation report",
        "`UNSUPPORTED_CAPABILITY`. The table gives design support for profile A.", "",
        "| Command ID | Lite scope |", "| --- | --- |",
    ]
    for identifier, support in command_map:
        lines.append(f'| `{identifier}` | `{labels[support]}` |')
    return "\n".join(lines) + "\n"


def _selection_pages(files, index, command_map):
    entries = index["entries"]
    roles = entries["role"]
    pages = {
        "commands.md": _commands(command_map),
        "role-ids.md": "# Exact role IDs\n\n" + "\n".join(
            f'- {_link("role-ids.md", row["navigation"], identifier)}'
            for identifier, row in sorted(roles.items())
        ) + "\n",
    }
    for category in index["categories"].values():
        path = category["navigation"]
        aliases = [
            f'- {_link(path, roles[identifier]["navigation"], identifier)} — '
            + ", ".join(roles[identifier]["aliases"])
            for identifier in category["roles"] if roles[identifier]["aliases"]
        ]
        if aliases:
            pages[path] = files[path].decode() + "\n## Role aliases\n\n" + "\n".join(aliases) + "\n"
    for row in entries["skill"].values():
        if row["categories"]:
            continue
        path = row["navigation"]
        content = files[path].decode()
        if row["id"] == "it-role-workflows":
            content += "\n" + _link(path, "workflows.md", "Enterprise workflow index") + "\n"
        elif row["id"] == "governed-sabsa":
            row["status"] = "UNSUPPORTED_CAPABILITY"
            content += "\n`UNSUPPORTED_CAPABILITY` for governed SABSA in profile A.\n"
        else:
            row["status"] = "HANDOFF_REQUIRED"
            content += (
                "\n`HANDOFF_REQUIRED` for the native skill procedure. For Lite advisory work, "
                "choose a matching " + _link(path, "categories.md", "specialist category") + " or "
                + _link(path, "workflows.md", "enterprise workflow") + ".\n"
            )
        if row["id"] == "sabsa-library":
            content += (
                "\nUse the selected version of the [JAI SABSA Baseline Delivery Catalogue]"
                "(https://leogalambos.github.io/JAI/reference/sabsa-baseline-delivery-catalogue/) "
                "when that reference is available to the chat. Apply its scoped cell content, "
                "applicability and partial-delivery principles as advisory guidance. "
                "If unavailable, ask for the selected version and cell reference. "
                "JAI Lite provides advisory review; governed validation, independent review, "
                "cryptographic acceptance and release need the native runtime.\n"
            )
        pages[path] = content
    for workflow in entries["workflow"].values():
        for step in workflow["steps"]:
            if step["status"] == "GUARD_REQUIRED":
                continue
            for variant, path in step["variants"].items():
                links = [
                    f'- {name.replace("_", " ").capitalize()} scope — '
                    + _link(path, roles[endpoint["id"]]["navigation"], endpoint["id"])
                    for name, endpoint in sorted(step["variant_targets"][variant].items())
                    if endpoint and endpoint["kind"] == "role"
                ]
                if links:
                    pages[path] = files[path].decode() + "\n" + "\n".join(links) + "\n"
    return {path: text.encode("utf-8") for path, text in pages.items()}


def _assessment_pages(snapshot, index, files):
    """Project selected assessment guidance from unchanged canonical resources.

    Args:
        snapshot: Validated canonical resource inventory.
        index: The Complete or module-scoped navigation index.
        files: Original navigation and constraint pages to augment.
    Returns:
        Updated Markdown pages and the original source bytes of selected references.
        Referrals outside the selected workflows remain handoffs to another scope.
    """
    workflows = index["entries"]["workflow"]
    pages, originals = {}, {}
    for identifier, names in inventory.ASSESSMENT_REFERENCES.items():
        if identifier not in workflows:
            continue
        row = workflows[identifier]
        for name in names:
            path = "assessments/" + name
            source_path = inventory.ROLE_ASSESSMENT_REFERENCES.get(name, inventory.ASSESSMENT_REFERENCE_ROOT + name)
            source = snapshot["resources"][source_path]
            originals[path] = source["content"].encode("utf-8")
            pages[path] = originals[path]
        for path in {row["navigation"], *(step["constraints"] for step in row["steps"])}:
            links = ["\n## Applicable assessment references\n",
                     "Select the reference matching the assessment method and confirmed product scope. "
                     "Use the packaged guidance with authorized supplied evidence. "
                     "Commands describe a separate authorized native operator environment. "
                     "Lite supplies advisory guidance and cannot execute local analyses, validate permissions, "
                     "perform independent review, or grant authority. External citations identify sources.\n"]
            links.extend("- " + _link(path, "assessments/" + name, name) for name in names)
            pages[path] = files[path] + ("\n".join(links) + "\n").encode("utf-8")

    shared = "assessments/technical-security-evidence-assessment.md"
    if shared in pages:
        text = pages[shared].decode("utf-8")
        for target, label in (("dast-control-assurance", "DAST control assurance"),
                              ("vulnerability-to-remediation", "vulnerability to remediation")):
            link = f"[{label}]({target}.md)"
            replacement = (_link(shared, workflows[target]["navigation"], label) if target in workflows else
                           f"{label} (refer to its owning workflow outside this module)")
            text = text.replace(link, replacement)
        pages[shared] = text.encode("utf-8")
    return pages, originals


def _record_sources(snapshot, record):
    paths = {source["path"] for source in record["sources"]}
    ref = record["reference"]
    if ref:
        paths.update(snapshot["resources"][ref]["source_paths"])
    return paths


def _record_ref(record):
    return record["reference"] or record["sources"][0]["path"]


def _framework_roles(snapshot):
    modules = ir._decode(snapshot["resources"][inventory.FRAMEWORK_SOURCE]["content"].encode())
    return {role for module in modules for item in module["mappings"] for role in item["roles"]}


def _origins(snapshot, index):
    entries = index["entries"]
    roles = entries["role"]
    guards = {row["path"]: _record_sources(snapshot, row["canonical"]) for row in index["guards"].values()}
    origins = {row["path"]: (_record_ref(row["canonical"]), guards[row["path"]], None)
               for row in index["guards"].values()}
    role_sources = {}
    framework_roles = _framework_roles(snapshot)
    for identifier, row in roles.items():
        ref = _record_ref(row["canonical"])
        paths = _record_sources(snapshot, row["canonical"])
        for guard in row["guards"]:
            paths.update(guards[guard])
        role_sources[identifier] = paths
        origins[row["reference"]] = (ref, paths, f"role:{identifier}")
        navigation_sources = paths | {inventory.FRAMEWORK_SOURCE} if identifier in framework_roles else paths
        origins[row["navigation"]] = (ref, navigation_sources, None)
        for part in row["knowledge"]:
            sources = paths | set(part["canonical"]["source_paths"])
            origins.update({path: (ref, sources, None) for path in part["files"]})

    for identifier, row in index["categories"].items():
        canonical = row["canonical"]
        paths = _record_sources(snapshot, canonical)
        paths |= set().union(*(role_sources[role] for role in row["roles"]))
        paths |= _record_sources(snapshot, entries["skill"][identifier]["canonical"])
        origins[row["navigation"]] = (_record_ref(canonical), paths, None)

    for identifier, row in entries["skill"].items():
        canonical = row["canonical"]
        paths = _record_sources(snapshot, canonical)
        for category in row["categories"]:
            paths |= origins[index["categories"][category]["navigation"]][1]
        origins[row["navigation"]] = (_record_ref(canonical), paths, f"skill:{identifier}")

    for identifier, row in entries["workflow"].items():
        canonical = row["canonical"]
        ref = _record_ref(canonical)
        paths = _record_sources(snapshot, canonical)
        for name in inventory.ASSESSMENT_REFERENCES.get(identifier, ()):
            source = inventory.ROLE_ASSESSMENT_REFERENCES.get(name, inventory.ASSESSMENT_REFERENCE_ROOT + name)
            paths.add(source)
            origins["assessments/" + name] = (source, {source}, None)
        all_sources = paths.copy()
        for step in row["steps"]:
            targets = [step["target"], *(endpoint for endpoints in step["variant_targets"].values()
                                          for endpoint in endpoints.values() if endpoint)]
            sources = set().union(paths, *(role_sources[target["id"]]
                                           for target in targets if target["kind"] == "role"))
            sources.update(*(guards[path] for path in step["guards"]))
            all_sources.update(sources)
            origins[step["reference"]] = (ref, sources, None)
            origins[step["constraints"]] = (ref, paths, None)
            origins.update({path: (ref, sources, None) for path in step["variants"].values()})
        origins[row["navigation"]] = (ref, all_sources, f"workflow:{identifier}")

    for path, rows in (
        ("categories.md", index["categories"].values()),
        ("role-ids.md", roles.values()),
        ("skills.md", entries["skill"].values()),
        ("workflows.md", entries["workflow"].values()),
    ):
        origins[path] = (_COMPILER, set().union(*(origins[row["navigation"]][1] for row in rows)), None)
    commands = {source for row in snapshot["records"]["command"].values() for source in row["source_paths"]}
    origins["commands.md"] = (_PROFILE, commands | {_PROFILE}, None)
    origins["SKILL.md"] = (_IMPLEMENTATION, set(), None)
    origins["LICENSING.md"] = ("LICENSING.md", {"LICENSING.md"}, None)
    return origins


def _logical(snapshot, before, build_inputs, path, target, content, origin, *, components=()):
    reference, paths, identifier = origin
    sources = {}
    for source in paths | {_IMPLEMENTATION, _COMPILER}:
        if source in build_inputs:
            sources[source] = ir._sha(build_inputs[source])
        else:
            sources[source] = snapshot["sources"][source]["sha256"]
    projection = archive.ProjectionOrigin(
        path if path in before else None,
        before.get(path),
        tuple(sorted(sources)),
        tuple((name, before[name]) for name in sorted(components)),
    )
    return archive.LogicalFile(
        target, content, ir._sha(content), reference, ir._sha(ir.encode(sources)),
        "BSD-4-Clause", identifier, projection,
    )


def _projection(root):
    root = Path(root)
    snapshot = inventory.compile_inventory(root)
    raw = ir.encode(snapshot)
    digest = ir._sha(raw)
    envelope = ir.encode({"schema_version": ir.MANIFEST_VERSION, "ir_sha256": digest,
                          "source_sha256": snapshot["package"]["source_sha256"]})
    before, index, manifest = _catalogue_plan(root, snapshot, digest)
    generators = {_IMPLEMENTATION: __file__, _COMPILER: compiler.__file__,
                  _PROFILE: profiles.__file__, _INVENTORY: inventory.__file__,
                  _TOOLS["route.py"]: route.__file__, _TOOLS["ir.py"]: ir.__file__}
    for module in (archive, contracts, chatgpt, work_references):
        path = Path(module.__file__).resolve().relative_to(Path(__file__).resolve().parents[3])
        generators[path.as_posix()] = module.__file__
    build_inputs = {path: route._read(root, path, route.MAX_BYTES) for path in generators}
    for path, loaded_from in generators.items():
        if build_inputs[path] != Path(loaded_from).read_bytes():
            raise ValueError(f"source tree generator differs from the running generator: {path}")
    for name in ("route.py", "ir.py"):
        if build_inputs[_TOOLS[name]] != before[name]:
            raise ValueError("portable tool changed during compilation")

    projected = {path: content for path, content in before.items()
                 if path not in {*_TOOLS, "manifest.json", "LICENSE", "SKILL.md"}}
    if set(projected) & {"role-ids.md", "commands.md"}:
        raise ValueError("Lite navigation collides with a catalogue member")
    command_map = tuple(sorted((key, design["A"]["support"])
                               for key, design in index["commands"]["work"].items()))
    projected.update(_selection_pages(before, index, command_map))
    for role in sorted(_framework_roles(snapshot)):
        if role not in index["entries"]["role"]:
            raise ValueError(f"Unknown framework role {role}")
        path = index["entries"]["role"][role]["navigation"]
        projected[path] += inventory.framework_reference(snapshot, role)
    assessment_pages, assessment_originals = _assessment_pages(snapshot, index, projected)
    projected.update(assessment_pages)
    before.update(assessment_originals)
    index["profiles"] = {"A": index["profiles"]["A"]}
    index["commands"] = {"work": {key: {"A": profiles["A"]}
                                   for key, profiles in index["commands"]["work"].items()}}
    projected["index.json"] = ir.encode(index)
    manifest["files"] = _member_records(projected)
    route._validate_manifest(manifest)
    route._validate_metadata(manifest, index)
    projected["manifest.json"] = ir.encode(manifest)

    origins = _origins(snapshot, index)
    catalogue_sources = set().union(*(row[1] for row in origins.values()))
    catalogue_sources.update({".ai/runtime/policy.json", *_TOOLS.values(), *build_inputs})
    for path in ("index.json", "manifest.json"):
        origins[path] = (_COMPILER, catalogue_sources, None)
    if set(origins) != set(projected) | {"SKILL.md"}:
        raise ValueError("the Lite projection and its canonical origins do not cover the same members")
    return _Projection(snapshot, before, projected, index, manifest, origins, build_inputs,
                       command_map, (raw, envelope))


def _inputs(root):
    source = _projection(root)
    snapshot, before, projected = source.snapshot, source.before, source.projected
    origins, build_inputs, command_map = source.origins, source.build_inputs, source.command_map
    files = [_logical(snapshot, before, build_inputs, path, f"{_SKILL}/{_CATALOGUE}/{path}",
                      content, origins[path])
             for path, content in projected.items()]
    files.append(_logical(snapshot, before, build_inputs, "SKILL.md", f"{_SKILL}/SKILL.md",
                          _ENTRY.format(catalogue=_CATALOGUE, release=snapshot["package"]["release"],
                                        source=snapshot["package"]["source_sha256"]).encode(), origins["SKILL.md"]))
    for name, reference in _TOOLS.items():
        files.append(_logical(snapshot, before, build_inputs, name, f"{_SKILL}/scripts/{name}",
                              before[name], (reference, {reference}, None)))
    files.append(_logical(snapshot, before, build_inputs, "lite_route.py", f"{_SKILL}/scripts/lite_route.py",
                          _LAUNCHER.encode(), (_IMPLEMENTATION, {_TOOLS["route.py"]}, None)))
    notice = before["LICENSE"]
    files.append(archive.LogicalFile("LICENSE", notice, ir._sha(notice), "LICENSE",
                                     snapshot["sources"]["LICENSE"]["sha256"], "BSD-4-Clause"))
    logo = snapshot["resources"][inventory.LITE_BRAND_SOURCE]
    files.append(archive.LogicalFile(chatgpt.LITE_ICON_PATH, logo["content"].encode("utf-8"), logo["sha256"],
                                     inventory.LITE_BRAND_SOURCE, logo["sha256"], logo["license"]))
    plan = archive.FilePlan(tuple(files), _OMISSIONS, tuple(sorted(build_inputs.items())), command_map)
    version = ".".join(part.lstrip("0") or "0" for part in snapshot["package"]["release"].split("."))
    adapter = ChatGPTAdapter("jai-lite", version,
                             "JAI Lite advisory roles and enterprise workflows for ChatGPT Work.", lite=True)
    return plan, adapter, {"inventory": source.inventory, **_TARGET}


def build_lite(root):
    """Build and validate a reproducible Work Lite candidate in memory.

    Args:
        root: Trusted JAI source checkout or full release tree.
    Returns:
        archive package result with the ZIP, assurance manifest and digest envelope.
    Raises:
        ValueError, OSError: A source, transformation or package fails validation.
    """
    plan, adapter, options = _inputs(root)
    return archive.build(plan, adapter, **options)


def _read_artifact(path, limit):
    if not _safe_member(path.name):
        raise ValueError("invalid verification artifact name")
    return route._read_checked(path.parent, path.name, limit)


def main(argv=None):
    """Build a new ZIP or verify a ZIP and exact sidecars against canonical sources.

    Args:
        argv: Optional arguments selecting the source root, action and paths.
    Returns:
        Zero on success, one on source, archive or output rejection.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    actions = parser.add_subparsers(dest="action", required=True)
    build = actions.add_parser("build")
    build.add_argument("--output", type=Path, required=True)
    verify = actions.add_parser("verify")
    verify.add_argument("--archive", type=Path, required=True)
    verify.add_argument("--manifest", type=Path, required=True)
    verify.add_argument("--envelope", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        plan, adapter, options = _inputs(args.root)
        if args.action == "build":
            result = archive.publish(plan, adapter, args.output, **options)
        else:
            limit = archive._wire_limit(archive.Limits())
            result = archive.validate_archive(_read_artifact(args.archive, limit), plan, adapter, **options)
            if (_read_artifact(args.manifest, len(result.manifest)) != result.manifest
                    or _read_artifact(args.envelope, len(result.envelope)) != result.envelope):
                raise ValueError("package sidecars differ from the canonical build")
    except (ValueError, OSError) as error:
        print(f"Lite package rejected: {error}", file=sys.stderr)
        return 1
    sys.stdout.buffer.write(ir.encode({"manifest": ir._decode(result.manifest),
                                       "envelope": ir._decode(result.envelope)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
