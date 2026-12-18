#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
# https://www.egothor.org
"""Render the two JAI Lite Modular export catalogues as one public Markdown page."""

import argparse
import json
from pathlib import Path
import re


_REPOSITORY = "https://github.com/leogalambos/JAI"
_INSTALL_GUIDE = "https://leogalambos.github.io/JAI/getting-started/jai-lite-modular/"
_RELEASE = re.compile(r"[0-9]{2}\.(?:0[1-9]|1[0-2])\.[0-9]+")
_MODULE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_ARCHIVE_FIELDS = {
    "archive", "archive_sha256", "archive_bytes", "members", "capacity_warning",
    "compressed_member_bytes", "uncompressed_bytes",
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


def _paired_modules(work, standalone):
    common = ("release", "source", "ir_sha256", "policy_sha256", "areas", "coverage")
    if (work["target"] != "chatgpt-work" or standalone["target"] != "standalone-skill"
            or any(item["schema_version"] != "jai-lite-modular-catalogue/1" or not item["complete_family"]
                   for item in (work, standalone))
            or any(work[key] != standalone[key] for key in common)):
        raise ValueError("the Work and standalone catalogues must describe the same complete release family")
    release = work["release"]
    if not _RELEASE.fullmatch(release):
        raise ValueError("invalid catalogue release version")
    by_target = []
    for catalogue, suffix in ((work, ""), (standalone, "-skill")):
        rows = {}
        for row in catalogue["modules"]:
            module = row["id"]
            if not _MODULE.fullmatch(module) or module in rows:
                raise ValueError(f"invalid or duplicate catalogue module: {module}")
            name = f"jai-lite-modular-{module}"
            if row["skill_name"] != name or row["archive"] != f"{name}-{release}{suffix}.zip":
                raise ValueError(f"catalogue archive identity differs for {module}")
            rows[module] = row
        by_target.append(rows)
    work_rows, standalone_rows = by_target
    if not work_rows or work_rows.keys() != standalone_rows.keys():
        raise ValueError("the two catalogue layouts must cover the same modules")
    for module, row in work_rows.items():
        counterpart = standalone_rows[module]
        if ({key: value for key, value in row.items() if key not in _ARCHIVE_FIELDS}
                != {key: value for key, value in counterpart.items() if key not in _ARCHIVE_FIELDS}):
            raise ValueError(f"catalogue scope differs between archive layouts for {module}")
    return work_rows, standalone_rows


def _download(row, base):
    size = (row["archive_bytes"] + 1023) // 1024
    return f'[ZIP]({base}/{row["archive"]}) · {row["members"]} files · {size:,} KiB'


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


def render_catalogue(work: dict, standalone: dict, *, release_base: str | None = None) -> str:
    """Return public Markdown from the full, validated catalogues for both layouts.

    Args:
        work: Catalogue for the ChatGPT Work plugin export.
        standalone: Catalogue for the corresponding standalone skill export.
        release_base: Base URL for downloads, defaulting to the tagged GitHub Release.
    Returns:
        Markdown with module scope, workflows, role guidance and format-specific downloads.
    Raises:
        KeyError, TypeError, ValueError: Inputs lack required data or their release families disagree.
    """
    work_rows, standalone_rows = _paired_modules(work, standalone)
    version = work["release"]
    base = (release_base or f"{_REPOSITORY}/releases/download/release@{version}").rstrip("/")
    areas = work["areas"]
    ordered = sorted(work_rows.values(), key=lambda row: (areas[row["area"]], row["title"]))
    module_count, area_count = len(work_rows), len({row['area'] for row in ordered})
    lines = [
        f"# JAI Lite Modular {version}", "",
        f"The catalogue contains **{module_count} thematic {'module' if module_count == 1 else 'modules'}** across "
        f"**{area_count} professional {'area' if area_count == 1 else 'areas'}**. Each module has two import formats.", "",
        "Install the module that covers the professional guidance or workflow draft you need. "
        "Install one or several modules from the same JAI release. For each module, choose one ZIP format "
        "for your platform's import method. Each workflow includes the roles "
        "it uses from other areas. Supporting roles, policies and guards serve the owning workflow.", "",
        "## Choose a module", "",
        "| Professional scope | ChatGPT Work plugin | Standalone skill |",
        "| --- | --- | --- |",
    ]
    for row in ordered:
        lines.append(f'| {_text(row["title"])} | {_download(row, base)} | '
                     f'{_download(standalone_rows[row["id"]], base)} |')
    verification_prefix = "jai-lite-modular" if version == "26.12.3" else "jai-release"
    lines += [
        "", "## Install", "",
        f"1. Check the selected ZIP against the [release SHA-256 checksums]({base}/jai-release-{version}.sha256). "
        f"The [optional verification archive]({base}/{verification_prefix}-{version}.verification.zip) "
        "contains the package manifests, provenance records and detailed checksums for both formats. "
        "You can install your module using just its own ZIP.",
        f"2. Follow the [ChatGPT Work plugin guide]({_INSTALL_GUIDE}#import-in-chatgpt-work) or "
        f"[Claude custom skill guide]({_INSTALL_GUIDE}#import-a-custom-skill-in-claude) for your download. "
        "For Microsoft 365 Copilot Chat, follow the repacking steps in the "
        f"[personal skill evaluation guide]({_INSTALL_GUIDE}#evaluate-a-personal-skill-in-microsoft-365-copilot-chat).",
        "3. An eligible host may select an enabled module from your request. Selection depends on account "
        "capabilities and settings and can vary. Choose a module by name if needed. For a multi-part request, "
        "follow the handoff or select the module that owns the next part.", "",
        "Choose Complete for the whole library or Modular for the areas you use. This avoids duplicate guidance "
        "when both installations offer the same role or workflow.", "",
        "The archive layouts and local references were checked offline. Live provider "
        "qualification is separate. Microsoft Copilot import compatibility is unverified.", "",
    ]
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
    """Read both export JSON files and write a fresh Markdown release asset.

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
    parser.add_argument("--release-base")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        work = json.loads(args.work_catalogue.read_text(encoding="utf-8"))
        standalone = json.loads(args.standalone_catalogue.read_text(encoding="utf-8"))
        markdown = render_catalogue(work, standalone, release_base=args.release_base)
        with args.output.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(markdown)
    except (OSError, KeyError, TypeError, ValueError) as error:
        parser.exit(1, f"Modular catalogue rendering failed: {error}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
