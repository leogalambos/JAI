#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
# https://www.egothor.org
"""Render platform-specific JAI Lite Modular catalogues as one public Markdown page."""

import argparse
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '.ai/setup/web'))
from distribution_naming import platform_archive_name


_REPOSITORY = "https://github.com/leogalambos/JAI"
_INSTALL_GUIDE = "https://leogalambos.github.io/JAI/getting-started/jai-lite-modular/"
_RELEASE = re.compile(r"[0-9]{2}\.(?:0[1-9]|1[0-2])\.[0-9]+")
_MODULE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_ARCHIVE_FIELDS = {
    "archive", "archive_sha256", "archive_bytes", "members", "capacity_warning",
    "compressed_member_bytes", "uncompressed_bytes", "starter_prompts",
    "max_directory_depth", "max_member_bytes",
}
_ROLE_LABELS = {
    "DRAFT_ONLY": "Draft guidance",
    "HANDOFF_REQUIRED": "Specialist handoff",
    "GUARD_REQUIRED": "Authorization required",
    "CONTENT_UNAVAILABLE": "Native reference required",
}
_TERMS = {
    "AI": "artificial intelligence",
    "API": "application programming interface",
    "CI/CD": "continuous integration and continuous delivery",
    "CRM": "customer relationship management",
    "DAST": "dynamic application security testing",
    "DevSecOps": "security integrated into software development and operations",
    "ERP": "enterprise resource planning",
    "GRC": "governance, risk and compliance",
    "IT": "information technology",
    "KiB": "kibibytes, or 1,024 bytes each",
    "LLMOps": "operations for large language models",
    "ML": "machine learning",
    "MLOps": "operations for machine learning systems",
    "PKI": "public key infrastructure",
    "SABSA": "Sherwood Applied Business Security Architecture",
    "SIAM": "service integration and management",
    "SIEM": "security information and event management",
    "SOC": "security operations center",
    "UX": "user experience",
}
_MARKUP = re.compile(r"[\\`*_[\]<>|]")


def _text(value):
    return _MARKUP.sub(lambda match: "\\" + match[0], " ".join(value.split()))


def _paired_modules(work, standalone, copilot=None):
    common = ("release", "source", "ir_sha256", "policy_sha256", "areas", "coverage")
    formats = ((work, "chatgpt-work", ""), (standalone, "standalone-skill", "-skill"))
    if copilot is not None:
        formats = ((work, "chatgpt", "-chatgpt"), (standalone, "claude", "-claude"),
                   (copilot, "copilot", "-copilot"))
    release = work["release"]
    if not _RELEASE.fullmatch(release):
        raise ValueError("invalid catalogue release version")
    by_target = []
    for catalogue, target, suffix in formats:
        if (catalogue["target"] != target or catalogue["schema_version"] != "jai-lite-modular-catalogue/1"
                or not catalogue["complete_family"] or any(catalogue[key] != work[key] for key in common)):
            raise ValueError("the platform catalogues must describe the same complete release family")
        rows = {}
        for row in catalogue["modules"]:
            module = row["id"]
            if not _MODULE.fullmatch(module) or module in rows:
                raise ValueError(f"invalid or duplicate catalogue module: {module}")
            name = f"jai-lite-modular-{module}"
            expected_archive = (platform_archive_name(name, release, target) if copilot is not None
                                else f"{name}-{release}{suffix}.zip")
            if row["skill_name"] != name or row["archive"] != expected_archive:
                raise ValueError(f"catalogue archive identity differs for {module}")
            rows[module] = row
        by_target.append(rows)
    work_rows = by_target[0]
    for rows in by_target[1:]:
        if not work_rows or work_rows.keys() != rows.keys():
            raise ValueError("the catalogue layouts must cover the same modules")
        for module, row in work_rows.items():
            if ({key: value for key, value in row.items() if key not in _ARCHIVE_FIELDS}
                    != {key: value for key, value in rows[module].items() if key not in _ARCHIVE_FIELDS}):
                raise ValueError(f"catalogue scope differs between archive layouts for {module}")
    return by_target


def _download(row, base):
    size = (row["archive_bytes"] + 1023) // 1024
    return f'[ZIP]({base}/{row["archive"]}) · {row["members"]} files · {size:,} KiB'


def _agent_downloads(catalogue, modules, base):
    # Release recommendations cover each module once. The agent ZIP includes
    # app metadata in addition to the actual skill members listed here.
    agents = catalogue.get("agents", [])
    if not agents:
        return []
    lines = ["### Complete preconfigured agents", "",
             "Download a complete Copilot agent app package to install the prepared instructions "
             "and embedded skills together where your tenant permits app installation.", "",
             "| Agent | Included modules | Skill files | Download |",
             "| --- | --- | ---: | --- |"]
    names, covered = set(), set()
    for row in sorted(agents, key=lambda item: item["id"]):
        identifier, selected = row["id"], row["modules"]
        archive = platform_archive_name('jai-lite-agent', catalogue['release'], 'copilot', module=identifier)
        if (row["kind"] != "recommended" or not _MODULE.fullmatch(identifier)
                or identifier in names or row["archive"] != archive
                or not selected or len(selected) != len(set(selected))
                or set(selected) - modules.keys() or covered.intersection(selected)):
            raise ValueError(f"invalid recommended agent catalogue identity or scope: {identifier}")
        names.add(identifier)
        covered.update(selected)
        scope = ", ".join(_text(modules[key]["title"]) for key in selected)
        lines.append(f'| {_text(row["name"])} | {scope} | {row["skill_members"]} | {_download(row, base)} |')
    if covered != modules.keys():
        raise ValueError("recommended agent catalogue does not cover every module")
    lines.extend(["", f"[Install a complete agent]({_INSTALL_GUIDE}#c-install-a-complete-preconfigured-agent) "
                  "or export a custom combination offline using the module IDs below.", ""])
    return lines


def _details(row):
    workflows = row["workflows"].values()
    lines = [f'### {_text(row["title"])}', ""]
    if "description" in row:
        lines += [_text(row["description"]), ""]
    lines += [f'Select `{row["skill_name"]}` after import.', ""]
    if workflows:
        lines += ["**Owned workflows**", ""]
        for workflow in sorted(workflows, key=lambda item: item["title"].casefold()):
            handoff = " with a guarded handoff" if workflow["guard"] else ""
            lines.append(f'- {_text(workflow["title"])} ({workflow["steps"]} steps{handoff})')
        lines.append("")
    for primary, heading in ((True, "Primary roles"), (False, "Roles included for workflow steps")):
        roles = sorted((role for role in row["roles"].values() if role["primary"] == primary),
                       key=lambda role: role["name"].casefold())
        if roles:
            lines += [f"**{heading}**", ""]
            for status, label in _ROLE_LABELS.items():
                names = ", ".join(_text(role["name"]) for role in roles if role["status"] == status)
                if names:
                    lines.append(f"- **{label}** — {names}")
            if {role["status"] for role in roles} - _ROLE_LABELS.keys():
                raise ValueError(f'unknown role status in {row["id"]}')
            lines.append("")
    return lines


def render_catalogue(work: dict, standalone: dict, copilot: dict | None = None, *,
                     release_base: str | None = None) -> str:
    """Return public Markdown from the full, validated platform catalogues.

    Args:
        work: Catalogue for the ChatGPT Work plugin export.
        standalone: Catalogue for the corresponding standalone skill export.
        copilot: Copilot catalogue, omitted only for historical two-format inputs.
        release_base: Base URL for downloads, defaulting to the tagged GitHub Release.
    Returns:
        Markdown with module scope, workflows, role guidance and format-specific downloads.
    Raises:
        KeyError, TypeError, ValueError: Inputs lack required data or their release families disagree.
    """
    platform_rows = _paired_modules(work, standalone, copilot)
    work_rows = platform_rows[0]
    version = work["release"]
    base = (release_base or f"{_REPOSITORY}/releases/download/release@{version}").rstrip("/")
    areas = work["areas"]
    ordered = sorted(work_rows.values(), key=lambda row: (areas[row["area"]], row["title"]))
    module_count, area_count = len(work_rows), len({row['area'] for row in ordered})
    lines = [
        f"# JAI Lite Modular {version}", "",
        f"The catalogue contains **{module_count} thematic {'module' if module_count == 1 else 'modules'}** across "
        f"**{area_count} professional {'area' if area_count == 1 else 'areas'}**. Each module has "
        f"{len(platform_rows)} import formats.", "",
        "Install the module that covers the professional guidance or workflow draft you need. "
        "Install one or several modules from the same JAI release. For each module, choose one ZIP format "
        "for your platform's import method. Each workflow includes the roles "
        "it uses from other areas. Supporting roles, policies and guards serve the owning workflow.", "",
        "## Choose a module", "",
        "| Professional scope | ChatGPT Work plugin | Standalone skill |",
        "| --- | --- | --- |",
    ]
    if copilot is not None:
        lines[-2:] = ["| Professional scope | ChatGPT | Claude | Copilot | Copilot setup |",
                      "| --- | --- | --- | --- | --- |"]
        coverage = work["coverage"]
        roles, workflows = coverage["role"]["covered"], coverage["workflow"]["covered"]
        lines[2] += (f' The modules cover **{roles} professional {"role" if roles == 1 else "roles"}** and '
                     f'**{workflows} enterprise {"workflow" if workflows == 1 else "workflows"}**.')
    for row in ordered:
        downloads = [_download(rows[row["id"]], base) for rows in platform_rows]
        if copilot is not None:
            config = platform_rows[2][row["id"]]["archive"].removesuffix(".zip") + ".conf"
            downloads.append(f"[Setup]({base}/{config})")
        lines.append(f'| {_text(row["title"])} | ' + " | ".join(downloads) + " |")
    verification_prefix = "jai-lite-modular" if version == "26.12.3" else "jai-release"
    copilot_guide = (
        "For the historical Microsoft 365 Copilot Chat personal skill evaluation, see the "
        f"[layout and limitations]({_INSTALL_GUIDE}#evaluate-a-personal-skill-in-microsoft-365-copilot-chat)."
        if copilot is None else
        f"For Copilot, follow the [personal skill upload or Agent Builder guide]({_INSTALL_GUIDE}#install-in-microsoft-copilot)."
    )
    downloads = "the selected ZIP" if copilot is None else "the selected ZIP and any Copilot setup documents"
    install = "You can install your module using just its own ZIP." if copilot is None else (
        "Upload the ZIP directly. For Agent Builder, also use the prepared setup configuration."
    )
    lines += [
        "", "## Install", "",
        f"1. Check {downloads} against the [release SHA-256 checksums]({base}/jai-release-{version}.sha256). "
        f"The [optional verification archive]({base}/{verification_prefix}-{version}.verification.zip) "
        "contains the package manifests, provenance records and detailed checksums for every format. "
        + install,
        f"2. Follow the [ChatGPT Work plugin guide]({_INSTALL_GUIDE}#import-in-chatgpt-work) or "
        f"[Claude custom skill guide]({_INSTALL_GUIDE}#import-a-custom-skill-in-claude) for your download. "
        + copilot_guide,
        "3. An eligible host may select an enabled module from your request. Selection depends on account "
        "capabilities and settings and can vary. Choose a module by name if needed. For a multi-part request, "
        "follow the handoff or select the module that owns the next part.", "",
        "Choose Complete for the whole library or Modular for the areas you use. This avoids duplicate guidance "
        "when both installations offer the same role or workflow.", "",
        "The archive layouts and local references were checked offline. Live provider "
        "qualification is separate. Microsoft Copilot import compatibility is unverified.", "",
    ]
    if copilot is not None:
        lines.extend(["## Recommended Copilot agents", "",
                      f"Use the [combined setup configurations]({base}/jai-lite-modular-{version}-copilot.agents.md) "
                      "for broader professional areas. Recommended agents stay within the 300-file JAI planning "
                      "budget and the provider's eight-skill and 350-file limits.", ""])
        lines.extend(_agent_downloads(copilot, platform_rows[2], base))
    current_area = None
    for row in ordered:
        if row["area"] != current_area:
            current_area = row["area"]
            lines.extend([f"## {_text(areas[current_area])}", ""])
        lines.extend(_details(row))
    body = "\n".join(lines)
    lines += ["## Common abbreviations", ""]
    lines.extend(f"- **{term}** means {meaning}." for term, meaning in _TERMS.items()
                 if re.search(rf"\b{re.escape(term)}\b", body))
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    """Read platform export JSON files and write a fresh Markdown release asset.

    Args:
        argv: Optional command-line arguments selecting input and output paths.
    Returns:
        Zero after the catalogue is written.
    Raises:
        SystemExit: Arguments, inputs or output creation are invalid.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work-catalogue", type=Path, required=True)
    parser.add_argument("--standalone-catalogue", type=Path, required=True)
    parser.add_argument("--copilot-catalogue", type=Path)
    parser.add_argument("--release-base")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        work = json.loads(args.work_catalogue.read_text(encoding="utf-8"))
        standalone = json.loads(args.standalone_catalogue.read_text(encoding="utf-8"))
        copilot = json.loads(args.copilot_catalogue.read_text(encoding="utf-8")) if args.copilot_catalogue else None
        markdown = render_catalogue(work, standalone, copilot, release_base=args.release_base)
        with args.output.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(markdown)
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.exit(1, f"Modular catalogue rendering failed: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
