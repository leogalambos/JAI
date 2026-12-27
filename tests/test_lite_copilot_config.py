# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Verify deterministic, bounded human-readable Copilot agent configuration."""

from collections import Counter
from copy import deepcopy
from pathlib import Path
import re
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".ai/runtime/tools"))
sys.path.insert(0, str(ROOT / ".ai/setup/web"))

import lite_copilot_config as config


def _row(identifier, members, *, area="delivery", roles=()):
    return {
        "id": identifier, "area": area, "members": members,
        "title": identifier.replace("-", " ").capitalize(),
        "description": f"Draft guidance for {identifier}.",
        "archive": f"jai-lite-modular-{identifier}-26.12.5-copilot.zip",
        "roles": {key: {} for key in roles},
        "starter_prompts": [f"Draft the evidence checklist for {identifier}."],
    }


def _catalogue(rows, *, complete=True):
    return {"release": "26.12.5", "target": "copilot", "complete_family": complete,
            "areas": {"delivery": "Delivery", "security": "Security", "service": "Service"}, "modules": rows}


def _fields(raw):
    return dict(re.findall(r"^\[([^\n]+)]\n(.*?)(?=\n\n\[|\Z)", raw.strip(), flags=re.M | re.S))


def _index(workflows, roles):
    return {"entries": {"workflow": {row["id"]: row for row in workflows},
                        "role": {row["id"]: row for row in roles}}}


def _role(identifier, name, deliverable, *, status="DRAFT_ONLY", scope="primary"):
    return {"id": identifier, "name": name, "deliverables": [deliverable],
            "module_role": scope, "status": status}


def test_agent_configurations_reuse_individual_fields_and_stable_custom_keys():
    one = _catalogue([_row("architecture", 60)], complete=False)
    individual, = config.agent_configurations(one, "selected")
    fields = _fields(next(iter(config.build_configs(one).values())).decode())
    assert individual.identifier == "architecture"
    assert (individual.name, individual.description, individual.instructions) == (
        fields["Name"], fields["Description"], fields["Instructions"])
    assert ["- " + prompt for prompt in individual.prompts] == fields["Starter Prompts"].splitlines()
    rows = [_row("service", 90), _row("architecture", 70), _row("data", 70), _row("security", 70)]
    selected, = config.agent_configurations(_catalogue(rows, complete=False), "selected")
    assert selected == config.agent_configurations(_catalogue(list(reversed(rows)), complete=False), "selected")[0]
    assert selected.identifier.startswith("custom-")
    assert set(selected.modules) == {row["id"] for row in rows}
    with pytest.raises(ValueError, match="selected Copilot agent exceeds"):
        config.agent_configurations(_catalogue([*rows, _row("operations", 1)], complete=False), "selected")
    with pytest.raises(ValueError, match="unsupported Copilot agent mode"):
        config.agent_configurations(one, "other")


def test_recommended_groups_account_for_complete_app_size():
    rows = [_row("architecture", 50) | {"archive_bytes": 6_000_000},
            _row("data", 50) | {"archive_bytes": 6_000_000}]
    configurations = config.agent_configurations(_catalogue(rows), "recommended")
    assert len(configurations) == 2
    assert {item.modules for item in configurations} == {("architecture",), ("data",)}
    assert len({item.identifier for item in configurations}) == 2
    rows[0]["archive_bytes"] = config.MAX_APP_BYTES
    with pytest.raises(ValueError, match="architecture exceeds"):
        config.agent_configurations(_catalogue(rows), "recommended")


def test_starter_prompts_use_owned_outcomes_and_primary_role_deliverables():
    workflow = {"id": "production-change", "name": "Production change",
                "deliverables": ["Recorded change with a proven rollback path."]}
    index = _index([workflow], [
        _role("support", "Supporting role", "audit output", scope="workflow-dependency"),
        _role("analyst", "Business Analyst", "requirements specification"),
        _role("manager", "Risk Manager", "risk register"),
        _role("reviewer", "Assurance Reviewer", "assurance report", status="HANDOFF_REQUIRED"),
    ])
    prompts = config.module_prompts(index)
    assert len(prompts) == 3
    assert "Production change" in prompts[0]
    assert "Recorded change with a proven rollback path" in prompts[0]
    assert "Business Analyst" in prompts[1] and "requirements specification" in prompts[1]
    assert "Risk Manager" in prompts[2] and "risk register" in prompts[2]
    assert all("Supporting role" not in prompt for prompt in prompts)


def test_starter_prompt_for_guarded_role_only_requests_draft_handoff():
    index = _index([], [_role("specialist", "Security Specialist", "test plan", status="GUARD_REQUIRED")])
    prompts = config.module_prompts(index)
    assert len(prompts) == 1
    assert "draft handoff" in prompts[0] and "guards" in prompts[0] and "authority" in prompts[0]


def test_starter_prompt_rejects_workflow_missing_canonical_outcome():
    with pytest.raises(ValueError, match="canonical expected outcome"):
        config.module_prompts(_index([{"id": "invalid", "name": "Invalid", "deliverables": []}], []))


def test_source_skill_only_module_suggests_advisory_handoff():
    index = _index([], [])
    index["entries"]["skill"] = {"defect-analysis": {"categories": []}}
    assert config.module_prompts(index) == [
        "Assess the applicability of the defect-analysis source skill to my request and "
        "identify the relevant advisory references and human or native handoff."
    ]


def test_individual_setup_contains_exact_filename_and_copy_ready_fields():
    row = _row("technical-security-assessments", 80)
    files = config.build_configs(_catalogue([row], complete=False))
    assert list(files) == [row["archive"].replace(".zip", ".conf")]
    setup = next(iter(files.values())).decode("utf-8")
    fields = _fields(setup)
    assert set(fields) == {"Name", "Description", "Instructions", "Knowledge", "Skills", "Starter Prompts",
                           "Optional Settings"}
    assert 0 < len(fields["Name"]) <= 30
    assert "Security" in fields["Name"] and "Assessments" in fields["Name"]
    assert fields["Description"] == row["description"]
    assert len(fields["Instructions"]) < 2000
    assert "DRAFT" in fields["Instructions"] and "human decision" in fields["Instructions"]
    assert "No additional knowledge" in fields["Knowledge"] and "optional" in fields["Knowledge"]
    assert fields["Skills"] == row["archive"]
    assert row["starter_prompts"][0] in fields["Starter Prompts"]
    assert "no external connectors" in fields["Optional Settings"]
    assert "human-readable configuration guide" in setup and "NOT_OBSERVED" in setup


def test_description_length_limit_is_inclusive():
    row = _row("module", 1)
    row["description"] = "d" * 1000
    setup = next(iter(config.build_configs(_catalogue([row], complete=False)).values())).decode("utf-8")
    assert len(_fields(setup)["Description"]) == 1000
    row["description"] += "d"
    with pytest.raises(ValueError, match="1000-character limit"):
        config.build_configs(_catalogue([row], complete=False))


def test_missing_representative_prompts_are_rejected():
    row = _row("module", 2)
    row["starter_prompts"] = []
    with pytest.raises(ValueError, match="requires representative starter prompts"):
        config.build_configs(_catalogue([row], complete=False))


@pytest.mark.parametrize("count", [0, -1, 91, True])
def test_reject_invalid_individual_package_file_count(count):
    with pytest.raises(ValueError, match="file count"):
        config.build_configs(_catalogue([_row("module", count)]))


def test_reject_unexpected_archive_and_duplicate_module_ids():
    row = _row("module", 90)
    other = deepcopy(row)
    other["archive"] = "../" + row["archive"]
    with pytest.raises(ValueError, match="identity or archive"):
        config.build_configs(_catalogue([other]))
    with pytest.raises(ValueError, match="identity or archive"):
        config.build_configs(_catalogue([row, deepcopy(row)]))


def test_grouping_prefers_same_area_and_shared_dependency_at_capacity_boundary():
    rows = [_row("a", 90, roles=["shared"]), _row("b", 90), _row("c", 90), _row("d", 30),
            _row("e", 90, area="service", roles=["shared"]), _row("f", 90, area="service")]
    groups = config.recommended_groups(_catalogue(rows))
    assert groups == [
        {"modules": ["a", "b", "c", "d"], "areas": ["delivery"], "files": 300, "skills": 4,
         "unused_planning_files": 0, "unused_provider_files": 50, "unused_skills": 4},
        {"modules": ["e", "f"], "areas": ["service"], "files": 180, "skills": 2,
         "unused_planning_files": 120, "unused_provider_files": 170, "unused_skills": 6},
    ]
    assert config.recommended_groups(_catalogue(list(reversed(rows)))) == groups


def test_grouping_uses_shared_dependency_to_join_related_area_singleton():
    rows = [_row("a", 85), _row("b", 85, roles=["shared"]),
            _row("c", 85, area="security", roles=["shared"]), _row("d", 85, area="service")]
    groups = config.recommended_groups(_catalogue(rows))
    assert [group["modules"] for group in groups] == [["a", "b", "c"], ["d"]]
    assert groups[0]["areas"] == ["delivery", "security"]
    assert groups[0]["files"] == 255 and groups[0]["unused_provider_files"] == 95


def test_grouping_prefers_dependency_when_multiple_bins_have_capacity():
    rows = [_row("a", 90), _row("b", 90), _row("c", 90), _row("d", 90, roles=["shared"]),
            _row("e", 30, roles=["shared"])]
    groups = config.recommended_groups(_catalogue(rows))
    assert [group["modules"] for group in groups] == [["a", "b", "c"], ["d", "e"]]


def test_grouping_observes_skill_count_limit_and_cumulative_file_count():
    rows = [_row(f"module-{i}", 10) for i in range(9)]
    groups = config.recommended_groups(_catalogue(rows))
    assert [group["skills"] for group in groups] == [8, 1]
    assert [group["unused_skills"] for group in groups] == [0, 7]
    rows = [_row(f"module-{i}", 76) for i in range(5)]
    groups = config.recommended_groups(_catalogue(rows))
    assert [group["files"] for group in groups] == [228, 152]
    assert Counter(key for group in groups for key in group["modules"]) == Counter(row["id"] for row in rows)


def test_combined_configuration_is_deterministic_and_lists_every_skill_once():
    rows = [_row("module-a", 90), _row("module-b", 90), _row("module-c", 90), _row("module-d", 90)]
    catalogue = _catalogue(rows)
    outputs = config.build_configs(catalogue)
    assert outputs == config.build_configs(_catalogue(list(reversed(rows))))
    assert len(outputs) == len(rows) + 1
    doc = outputs["jai-lite-modular-26.12.5-copilot.agents.md"].decode("utf-8")
    assert "3 skills and 270 files" in doc and "30 files within the JAI budget" in doc
    assert "1 skill and 90 files" in doc
    blocks = re.findall(r"```text\n(.*?)\n```", doc, re.S)
    fields = [_fields(block) for block in blocks]
    assert len(fields) == 2 and fields[0]["Name"] != fields[1]["Name"]
    assert all(len(entry["Name"]) <= 30 and len(entry["Description"]) <= 1000
               and len(entry["Instructions"]) <= 8000 for entry in fields)
    names = [name for entry in fields for name in entry["Skills"].splitlines()]
    assert Counter(names) == Counter(row["archive"] for row in rows)


def test_recommended_agents_reject_partial_or_empty_catalogue():
    with pytest.raises(ValueError, match="complete module family"):
        config.recommended_groups(_catalogue([_row("module", 1)], complete=False))
    with pytest.raises(ValueError, match="at least one module"):
        config.recommended_groups(_catalogue([]))
