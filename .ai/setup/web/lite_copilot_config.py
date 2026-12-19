# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Generate copy-ready Copilot Agent Builder fields from Modular catalogue records."""

from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
import re

from adapters.copilot import MAX_MEMBERS
from distribution_naming import platform_archive_name, platform_stem


_PREFIX = "jai-lite-modular-"
_ID = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
_RELEASE = re.compile(r"[0-9]{2}\.(?:0[1-9]|1[0-2])\.[0-9]+")
_MAX_AGENT_SKILLS = 8
_MAX_AGENT_FILES = 350
_PLANNING_FILES = 300
MAX_APP_BYTES = 10_000_000
# Allow room for the two manifests and icons when grouping stored skill ZIPs.
_APP_METADATA_RESERVE = 131_072
_FIELD_LIMITS = {"Name": 30, "Description": 1000, "Instructions": 8000}

_INTRO = ("JAI Lite Modular for Microsoft Copilot Agent Builder. Copy the following fields into the agent editor. "
          "This setup document is a human-readable configuration guide. Microsoft import and activation "
          "interoperability remain NOT_OBSERVED.")
_INSTRUCTIONS = (
    "Select the relevant installed JAI skill using its activation description and the user's intended deliverable. "
    "Follow its professional methods, reference selection, constraints, role and workflow definitions. "
    "Keep each owned workflow intact, using its supporting roles and canonical handoffs. Respect guards and "
    "human decision ownership. Ask for clarification when intent, scope or an applicable variant is ambiguous. "
    "Distinguish facts, assumptions and recommendations. Disclose missing evidence, unavailable references and "
    "unsupported requests. Label results as DRAFT and preserve the skill's advisory assurance limitations. "
    "Refer native execution, independent verification, formal acceptance or authorised release tasks to the "
    "responsible human or native JAI environment as applicable."
)
_KNOWLEDGE = (
    "No additional knowledge source is necessary for the packaged JAI methodology. User-provided documents "
    "and authorised enterprise knowledge sources are optional. Add them only when relevant to the task "
    "and permitted by the organisation's access policies."
)
_SETTINGS = (
    "Use the default icon or an appropriate custom icon. Keep the default available model. Enable additional "
    "capabilities only when useful for the selected task and permitted by your organisation. Ordinary JAI Lite "
    "advisory work requires no external connectors or enterprise data access."
)


def _one_line(value):
    return " ".join(value.split())


def module_prompts(index):
    """Select up to three starter prompts from a module's scoped routing index.

    Args:
        index: Common Modular routing index with owned workflows and classified roles.
    Returns:
        Ordered list of plain-text prompts for draft workflow planning and role deliverables.
    Raises:
        ValueError: The module has an owned workflow without a canonical expected outcome.
    """
    workflows = index["entries"]["workflow"]
    roles = index["entries"]["role"]
    primary = [row for _, row in sorted(roles.items())
               if row["module_role"] == "primary" and row["deliverables"]]
    primary.sort(key=lambda row: row["status"] != "DRAFT_ONLY")
    workflow_count = 2 if primary else 3
    prompts = []
    for _, row in sorted(workflows.items())[:workflow_count]:
        if not row["deliverables"] or not row["deliverables"][0].strip():
            raise ValueError(f"owned workflow {row['id']} needs a canonical expected outcome")
        outcome = _one_line(row["deliverables"][0]).rstrip(".")
        prompts.append(f'For {_one_line(row["name"])}, prepare a draft workflow plan covering evidence, '
                       f'handoffs and human decisions toward the expected outcome “{outcome}”.')
    for row in primary[:3 - len(prompts)]:
        deliverable = _one_line(row["deliverables"][0]).rstrip(".")
        name = _one_line(row["name"])
        if row["status"] == "DRAFT_ONLY":
            prompts.append(f'Use the {name} role to draft its expected deliverable ({deliverable}) from my evidence. '
                           "Identify assumptions and missing evidence.")
        else:
            prompts.append(f'Prepare a draft handoff to the {name} role for {deliverable}. '
                           "Identify the applicable guards, evidence and required authority.")
    if not prompts:
        skills = index["entries"].get("skill", {})
        for key, row in sorted(skills.items()):
            if not row["categories"]:
                prompts.append(f'Assess the applicability of the {key} source skill to my request and '
                               "identify the relevant advisory references and human or native handoff.")
            if len(prompts) == 3:
                break
    return prompts


def _modules(catalogue):
    if catalogue["target"] != "copilot" or not _RELEASE.fullmatch(catalogue["release"]):
        raise ValueError("Agent Builder setup requires a versioned Copilot catalogue")
    rows = {}
    for row in catalogue["modules"]:
        identifier = row["id"]
        expected = platform_archive_name(_PREFIX.removesuffix('-'), catalogue['release'], 'copilot', module=identifier)
        if (not _ID.fullmatch(identifier) or identifier in rows or row["archive"] != expected
                or row["area"] not in catalogue["areas"]):
            raise ValueError(f"invalid Copilot module identity or archive: {identifier}")
        if type(row["members"]) is not int or not 1 <= row["members"] <= MAX_MEMBERS:
            raise ValueError(f"invalid Copilot module file count: {identifier}")
        rows[identifier] = row
    if not rows:
        raise ValueError("Agent Builder setup requires at least one module")
    return rows


def _file_count(group):
    return sum(row["members"] for row in group)


def _embedded_bytes(rows):
    # A canonical stored ZIP has 22 bytes for its end record. The enclosing
    # app ZIP adds the skill directory prefix to each local and central name.
    return sum(max(0, row.get("archive_bytes", 0) - 22)
               + 2 * len(f'skills/{_PREFIX}{row["id"]}/') * row["members"] for row in rows)


def _fits(group, row):
    return (len(group) + 1 <= _MAX_AGENT_SKILLS
            and _file_count(group) + row["members"] <= min(_PLANNING_FILES, _MAX_AGENT_FILES)
            and _embedded_bytes([*group, row]) + _APP_METADATA_RESERVE <= MAX_APP_BYTES)


def _connections(group, row):
    # Role overlap is evidence of a shared workflow dependency since primary role
    # ownership is unique in the canonical Modular partition.
    return sum(len(row["roles"].keys() & other["roles"].keys()) for other in group)


def _group_key(group):
    return tuple(sorted(row["id"] for row in group))


def _best_group(candidates, row):
    return min(candidates, key=lambda group: (-_connections(group, row),
                                               _PLANNING_FILES - _file_count(group), _group_key(group)))


def recommended_groups(catalogue):
    """Partition a complete Copilot family into capacity-bounded professional agents.

    Assign whole modules once, preferring the canonical professional area and shared
    role dependencies. A singleton may join a related area if capacity permits.

    Args:
        catalogue: Complete Copilot catalogue with file counts derived from built ZIPs.
    Returns:
        Ordered group records with module IDs, professional areas and used/unused capacity.
    Raises:
        ValueError: The catalogue is incomplete, inconsistent or a module cannot fit.
    """
    if not catalogue["complete_family"]:
        raise ValueError("recommended agents require the complete module family")
    rows = _modules(catalogue)
    groups = []
    for area in sorted(catalogue["areas"]):
        area_groups = []
        for row in sorted((row for row in rows.values() if row["area"] == area),
                          key=lambda row: (-row["members"], row["id"])):
            candidates = [group for group in area_groups if _fits(group, row)]
            if candidates:
                _best_group(candidates, row).append(row)
            else:
                if not _fits([], row):
                    raise ValueError(f'Copilot module {row["id"]} exceeds the complete agent planning capacity')
                area_groups.append([row])
        groups.extend(area_groups)

    # A cross-area combination is useful when it shares workflow dependencies.
    # Leave unrelated singletons as individual recommendations.
    for group in sorted(groups, key=_group_key):
        if group not in groups or len(group) != 1:
            continue
        row = group[0]
        candidates = [other for other in groups if other is not group and _fits(other, row)
                      and _connections(other, row)]
        if candidates:
            _best_group(candidates, row).append(row)
            groups.remove(group)

    result = []
    for group in sorted(groups, key=_group_key):
        count, skills = _file_count(group), len(group)
        if count > min(_PLANNING_FILES, _MAX_AGENT_FILES) or skills > _MAX_AGENT_SKILLS:
            raise ValueError("recommended agent exceeds its capacity")
        result.append({
            "modules": list(_group_key(group)), "areas": sorted({row["area"] for row in group}),
            "files": count, "skills": skills,
            "unused_planning_files": _PLANNING_FILES - count,
            "unused_provider_files": _MAX_AGENT_FILES - count,
            "unused_skills": _MAX_AGENT_SKILLS - skills,
        })
    if Counter(module for group in result for module in group["modules"]) != Counter(rows.keys()):
        raise ValueError("recommended agents must cover each module exactly once")
    return result


def _agent_name(label, suffix=""):
    words = label.replace(",", "").split()
    name = f'JAI {" ".join(words)}{suffix}'
    if len(name) <= _FIELD_LIMITS["Name"]:
        return name
    abbreviations = {"Technical": "Tech", "Architecture": "Arch", "Infrastructure": "Infra",
                     "Cybersecurity": "Cyber", "Management": "Mgmt", "Operations": "Ops"}
    words = [abbreviations.get(word, word) for word in words]
    while len(words) > 2 and len(f'JAI {" ".join(words)}{suffix}') > _FIELD_LIMITS["Name"]:
        words.pop(-2)
    budget = _FIELD_LIMITS["Name"] - len("JAI ") - len(suffix)
    return f'JAI {" ".join(words)[:budget].rstrip()}{suffix}'


def _module_label(identifier):
    return " ".join(word.upper() if word in {"ai", "ux", "it"} else word.title()
                    for word in identifier.split("-"))


def _starter_prompts(rows):
    prompts = []
    # Round-robin across modules gives broader groups representative starting tasks.
    for position in range(3):
        for row in rows:
            values = row["starter_prompts"]
            if position < len(values):
                prompts.append(_one_line(values[position]))
    return prompts[:4]


@dataclass(frozen=True)
class AgentConfiguration:
    """The common copy-ready and complete-app metadata for one agent identity."""

    identifier: str
    kind: str
    modules: tuple
    archives: tuple
    name: str
    description: str
    instructions: str
    prompts: tuple


def _configuration(identifier, kind, name, description, rows):
    prompts = _starter_prompts(rows)
    if not prompts or any(not prompt or len(prompt) > 4000 for prompt in prompts):
        raise ValueError(f"Copilot agent {name} requires representative starter prompts within 4,000 characters")
    for key, value in (("Name", name), ("Description", description), ("Instructions", _INSTRUCTIONS)):
        if not 1 <= len(value) <= _FIELD_LIMITS[key]:
            raise ValueError(f"Copilot agent {key} exceeds the documented {_FIELD_LIMITS[key]}-character limit")
    return AgentConfiguration(identifier, kind, tuple(row["id"] for row in rows),
                              tuple(row["archive"] for row in rows), name, description, _INSTRUCTIONS, tuple(prompts))


def _sections(configuration):
    fields = {
        "Name": configuration.name, "Description": configuration.description, "Instructions": configuration.instructions,
        "Knowledge": _KNOWLEDGE, "Skills": "\n".join(configuration.archives),
        "Starter Prompts": "\n".join("- " + prompt for prompt in configuration.prompts),
        "Optional Settings": _SETTINGS,
    }
    return "\n\n".join(f"[{key}]\n{value}" for key, value in fields.items()) + "\n"


def _combined_description(rows):
    prefix = "Professional advisory guidance and draft support using JAI Lite Modular for "
    description = prefix + ", ".join(_one_line(row["title"]) for row in rows) + "."
    if len(description) > _FIELD_LIMITS["Description"]:
        description = prefix + ", ".join(_module_label(row["id"]) for row in rows) + "."
    return description


def _individual_configuration(row):
    identifier = row["id"]
    if identifier.startswith(("recommended-", "custom-", "module-")):
        identifier = "module-" + identifier
    return _configuration(identifier, "selected", _agent_name(_module_label(row["id"])),
                          _one_line(row["description"]), [row])


def _recommended_configurations(catalogue, rows):
    groups = recommended_groups(catalogue)
    labels = [min(Counter(rows[key]["area"] for key in group["modules"]).items(),
                  key=lambda item: (-item[1], item[0]))[0] for group in groups]
    counts, occurrences, names, identifiers = Counter(labels), Counter(), set(), set()
    for area, group in zip(labels, groups):
        occurrences[area] += 1
        members = [rows[key] for key in group["modules"]]
        suffix = f" {occurrences[area]}" if counts[area] > 1 else ""
        name = _agent_name(catalogue["areas"][area], suffix)
        identifier = "recommended-" + area
        if occurrences[area] > 1:
            digest = sha256("\0".join(group["modules"]).encode()).hexdigest()[:20]
            identifier += "-" + digest
        if name in names or identifier in identifiers:
            raise ValueError(f"recommended Copilot agent identity collision: {name}")
        names.add(name)
        identifiers.add(identifier)
        yield group, _configuration(identifier, "recommended", name, _combined_description(members), members)


def agent_configurations(catalogue, mode):
    """Return the same agent metadata used by the setup documents for complete apps.

    Args:
        catalogue: Generated Copilot catalogue with exact selected module records.
        mode: 'recommended' for a complete family or 'selected' for one custom combination.
    Returns:
        Tuple of AgentConfiguration records with deterministic application keys.
    Raises:
        ValueError: A group cannot fit or the caller selected an unsupported mode.
    """
    rows = _modules(catalogue)
    if mode == "recommended":
        return tuple(configuration for _, configuration in _recommended_configurations(catalogue, rows))
    if mode != "selected":
        raise ValueError("unsupported Copilot agent mode")
    members = [rows[key] for key in sorted(rows)]
    if len(members) == 1:
        return (_individual_configuration(members[0]),)
    if len(members) > _MAX_AGENT_SKILLS or _file_count(members) > _PLANNING_FILES:
        detail = ", ".join(f'{row["id"]} ({row["members"]} files)' for row in members)
        raise ValueError(f"selected Copilot agent exceeds {_MAX_AGENT_SKILLS} skills or {_PLANNING_FILES} files: {detail}")
    key = sha256("\0".join(sorted(rows)).encode()).hexdigest()
    name = _agent_name(" & ".join(_module_label(row["id"]) for row in members), f" {key[:6]}")
    return (_configuration("custom-" + key[:20], "selected", name, _combined_description(members), members),)


def _combined_document(catalogue, rows):
    lines = [f'# JAI Lite Modular {catalogue["release"]} recommended Copilot agents', "", _INTRO, "",
             f"Use up to {_MAX_AGENT_SKILLS} skills and {_MAX_AGENT_FILES} files per agent. "
             f"The JAI planning budget is {_PLANNING_FILES} files to leave capacity for growth. "
             "Resources copied into separate skill ZIPs count each time. Groups cover every module once. "
             "Upload each listed ZIP directly into Skills.", ""]
    for group, configuration in _recommended_configurations(catalogue, rows):
        skill_label = "skill" if group["skills"] == 1 else "skills"
        lines += [f"## {configuration.name}", "", ", ".join(catalogue["areas"][key] for key in group["areas"]), "",
                  f'{group["skills"]} {skill_label} and {group["files"]} files. '
                  f'Unused capacity is {group["unused_skills"]} skill slots, '
                  f'{group["unused_planning_files"]} files within the JAI budget and '
                  f'{group["unused_provider_files"]} files within the provider limit.', "",
                  "```text", _sections(configuration).rstrip(), "```", ""]
    return "\n".join(lines).encode("utf-8")


def build_configs(catalogue):
    """Build deterministic UTF-8 Agent Builder setup documents for a Copilot export.

    Args:
        catalogue: Copilot catalogue with canonical scope and starter prompt metadata.
    Returns:
        Filename-to-bytes map containing one .conf per ZIP and a combined Markdown
        guide for a complete family. Partial exports contain the selected .conf files.
    Raises:
        ValueError: A module identity, filename, capacity or generated field is invalid.
    """
    rows = _modules(catalogue)
    outputs, names = {}, set()
    for row in sorted(rows.values(), key=lambda item: item["id"]):
        configuration = _individual_configuration(row)
        if configuration.name in names:
            raise ValueError(f"individual Copilot agent name collision: {configuration.name}")
        names.add(configuration.name)
        filename = row["archive"].removesuffix(".zip") + ".conf"
        outputs[filename] = (_INTRO + "\n\n" + _sections(configuration)).encode("utf-8")
    if catalogue["complete_family"]:
        filename = platform_stem(_PREFIX.removesuffix('-'), catalogue['release'], 'copilot') + '.agents.md'
        outputs[filename] = _combined_document(catalogue, rows)
    return outputs
