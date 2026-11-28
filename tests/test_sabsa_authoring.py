# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Verify read-only SABSA contract retrieval via the maintained CLI."""

import json
import subprocess
import sys
from pathlib import Path

import pytest


TOOL = Path(__file__).resolve().parents[1] / ".ai/runtime/tools/sabsa.py"
GUIDANCE = {
    1: "Define the public reading programme objective.",
    2: "Obtain branch readership figures from the library service.",
    3: "Provide a list of decisions and criteria.",
    4: "Use an objective identifier.",
    5: "Optional example content must stay outside the assignment.",
    6: "Assess every claimed objective against the mandate.",
    7: "Use the method index to discover applicable sources.",
}


def _invoke(manifest, cell, *options):
    return subprocess.run(
        [sys.executable, str(TOOL), "authoring-contract", str(manifest), cell, *options],
        capture_output=True, text=True, check=False, timeout=15,
    )


@pytest.fixture
def package(tmp_path):
    """Create a fictional authoring standard without actual project inputs."""
    manifest = tmp_path / "index.json"
    title = "L1.1 — Assignment"
    cell = {
        "path": "cell.md",
        "title": title,
        "primary_deliverable": "Decision register",
        "scope_discriminator": "Which decisions are needed to set the programme's scope?",
        "items": [{"template_id": "purpose", "output_fields": ["objective"]}],
        "deliverable_types": [{"type_id": "decision_register", "default_gate": "design"}],
        "candidate_method_source_ids": ["METHOD-01"],
        "section_route": {"example": "do not return"},
    }
    index = {
        "index_kind": "generic_assignment_templates",
        "standard_version": "sample-edition",
        "common_schema": "schema.json",
        "engagement_contract": "engagement.md",
        "cells": {
            "L1.1": cell,
            "L1.2": {"path": "unselected-file-may-be-absent.md"},
        },
    }
    manifest.write_text(json.dumps(index), encoding="utf-8")
    lines = [f"# {title}", "Preamble is not part of the contract."]
    for number, guidance in GUIDANCE.items():
        lines.extend([f"## {number}. Section", "", guidance])
    (tmp_path / cell["path"]).write_text("\n".join(lines), encoding="utf-8")
    (tmp_path / "schema.json").write_text('{"type": "object"}', encoding="utf-8")
    (tmp_path / "engagement.md").write_text("Settle scope with the accountable owner.", encoding="utf-8")
    return manifest, index


def test_cli_returns_only_selected_normative_contract(package):
    """Retrieve complete scoped guidance without modifying source assets."""
    manifest, _ = package
    before = {path.name: path.read_bytes() for path in manifest.parent.iterdir()}
    result = _invoke(manifest, "L1.1")
    assert result.returncode == 0, result.stderr
    contract = json.loads(result.stdout)
    assert contract["version"] == "sample-edition"
    assert contract["cell_id"] == "L1.1"
    assert contract["common_schema"] == {"type": "object"}
    assert contract["engagement"] == "Settle scope with the accountable owner."
    for number, section in zip((1, 2, 3, 4, 6, 7),
                               ("assignment", "inputs", "deliverables", "record_schema", "review", "method_discovery")):
        assert contract[section] == GUIDANCE[number]
    for excluded in (GUIDANCE[5], "Preamble", "section_route", "unselected-file", "cell.md"):
        assert excluded not in result.stdout
    assert contract["templates"]["items"] == [{"template_id": "purpose", "output_fields": ["objective"]}]
    assert {path.name: path.read_bytes() for path in manifest.parent.iterdir()} == before


def test_cli_can_project_only_the_requested_sections(package):
    """Leave shared assets unopened when the caller needs only cell guidance."""
    manifest, _ = package
    (manifest.parent / "schema.json").unlink()
    result = _invoke(manifest, "L1.1", "--section", "assignment", "--section", "review")
    assert result.returncode == 0, result.stderr
    assert json.loads(result.stdout) == {
        "version": "sample-edition", "cell_id": "L1.1",
        "assignment": GUIDANCE[1], "review": GUIDANCE[6],
    }


@pytest.mark.parametrize(("cell", "message"), [
    ("L0.1", "Expected a SABSA matrix coordinate"),
    ("L6.6", "missing the selected cell"),
])
def test_cli_rejects_invalid_or_unavailable_coordinates(package, cell, message):
    """Reject out-of-range and missing cells before returning partial guidance."""
    manifest, _ = package
    result = _invoke(manifest, cell)
    assert result.returncode == 2
    assert message in result.stderr
    assert not result.stdout


def test_cli_rejects_assets_outside_selected_package(package):
    """Reject traversal independently of the target file's existence."""
    manifest, index = package
    index["cells"]["L1.1"]["path"] = "../outside.md"
    manifest.write_text(json.dumps(index), encoding="utf-8")
    result = _invoke(manifest, "L1.1")
    assert result.returncode == 2
    assert "unavailable within the selected package" in result.stderr
    assert not result.stdout


def test_cli_rejects_incomplete_normative_chapter(package):
    """Reject guidance that cannot support independent review."""
    manifest, _ = package
    chapter = manifest.parent / "cell.md"
    chapter.write_text("# L1.1 — Assignment\n\n## 1. Assignment\nOnly the assignment.\n", encoding="utf-8")
    result = _invoke(manifest, "L1.1")
    assert result.returncode == 2
    assert "missing a normative section" in result.stderr
    assert not result.stdout


def _record_contract(package, reference="urn:sample:common"):
    manifest, _ = package
    chapter = manifest.parent / "cell.md"
    cell_schema = {
        "type": "object",
        "required": ["cell_id", "objective"],
        "properties": {"objective": {"$ref": reference + "#/$defs/objective"}},
    }
    common_schema = {
        "$id": "urn:sample:common",
        "$defs": {
            "objective": {
                "type": "object",
                "required": ["review_date"],
                "properties": {"review_date": {"type": "string", "format": "date"}},
            },
        },
    }
    chapter.write_text(chapter.read_text(encoding="utf-8").replace(
        GUIDANCE[4], "```json\n" + json.dumps(cell_schema) + "\n```"
    ), encoding="utf-8")
    (manifest.parent / "schema.json").write_text(json.dumps(common_schema), encoding="utf-8")
    return manifest


def _check_record(manifest, record):
    path = manifest.parent / "actual.json"
    path.write_text(json.dumps(record), encoding="utf-8")
    return subprocess.run(
        [sys.executable, str(TOOL), "check-authoring-record", str(manifest), "L1.1", str(path)],
        capture_output=True, text=True, check=False, timeout=15,
    )


def test_schema_check_resolves_common_schema_for_actual_envelope(package):
    """Validate an actual envelope and the formats defined in local references."""
    manifest = _record_contract(package)
    result = _check_record(manifest, {"cell_id": "L1.1", "objective": {"review_date": "2026-12-08"}})
    assert result.returncode == 0, result.stderr
    assert "meets the selected cell schema" in result.stdout


@pytest.mark.parametrize(("record", "message"), [
    ({"cell_id": "L1.2", "objective": {"review_date": "2026-12-08"}}, "identify the selected cell"),
    ({"cell_id": "L1.1", "objective": {}}, "$.objective (required)"),
    ({"cell_id": "L1.1", "objective": {"review_date": "soon"}}, "$.objective.review_date (format)"),
])
def test_schema_check_rejects_invalid_actual_envelopes(package, record, message):
    """Reject incomplete fields and unintended cell changes without approval."""
    manifest = _record_contract(package)
    result = _check_record(manifest, record)
    assert result.returncode == 2
    assert message in result.stderr
    assert not result.stdout


def test_schema_check_rejects_unresolved_external_reference(package):
    """A schema reference does not grant access to a network resource."""
    manifest = _record_contract(package, reference="https://example.invalid/schema")
    result = _check_record(manifest, {"cell_id": "L1.1", "objective": {"review_date": "2026-12-08"}})
    assert result.returncode == 2
    assert "resolve within the selected package" in result.stderr
    assert not result.stdout


def _compile(manifest):
    return subprocess.run(
        [sys.executable, str(TOOL), "compile-authoring-contract", str(manifest)],
        capture_output=True, text=True, check=False, timeout=15,
    )


def test_compile_maps_all_sabsa_cells_to_generic_layered_contract(package):
    """Keep authoring content scoped by the runtime's layer/question coordinate."""
    manifest, index = package
    root = manifest.parent
    exemplar = (root / "cell.md").read_text(encoding="utf-8")
    template = index["cells"]["L1.1"]
    coordinates = [f"L{layer}.{number}" for layer in range(1, 7) for number in range(1, 7)]
    index["cells"] = {}
    for coordinate in coordinates:
        name = f"{coordinate}.md"
        title = f"{coordinate} — Assignment"
        index["cells"][coordinate] = {
            **template, "path": name, "title": title, "scope_discriminator": "Scope. " * 110,
        }
        (root / name).write_text(exemplar.replace(template["title"], title), encoding="utf-8")
    manifest.write_text(json.dumps(index), encoding="utf-8")
    result = _compile(manifest)
    assert result.returncode == 0, result.stderr
    contract = json.loads(result.stdout)
    assert set(contract) == {"version", "protocol", "cells"}
    assert contract["protocol"] == "jai.authoring-contract/1"
    assert contract["version"] == "sample-edition"
    questions = ("what", "why", "how", "who", "where", "when")
    assert set(contract["cells"]) == {f"L{layer}.{question}" for layer in range(1, 7) for question in questions}
    assert contract["cells"]["L2.why"]["cell_id"] == "L2.2"
    cell = contract["cells"]["L6.when"]
    assert cell["cell_id"] == "L6.6"
    assert cell["assignment"] == GUIDANCE[1]
    assert len(cell["summary"]) == 512
    assert cell["summary"].startswith("L6.6 — Assignment\nDecision register\nScope.")
    assert GUIDANCE[5] not in result.stdout


def test_compile_rejects_a_partial_matrix(package):
    """Require complete field coverage at Layered enrollment."""
    manifest, _ = package
    result = _compile(manifest)
    assert result.returncode == 2
    assert "requires exactly 36 SABSA cells" in result.stderr
    assert not result.stdout
