# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Exercise reviewed SABSA input gaps through the CLI and library persistence."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys
import json

import pytest


TOOL = Path(__file__).resolve().parents[1] / ".ai/runtime/tools/sabsa.py"


def _cli(command, lib, *args):
    return subprocess.run(
        [sys.executable, str(TOOL), command, str(lib), *map(str, args)],
        capture_output=True, text=True, check=False, timeout=20,
    )


def _report(lib, *options):
    result = _cli("input-gaps", lib, *options, "--json")
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


@pytest.fixture
def library(tmp_path):
    """Create an isolated library and synthetic evidence for the readiness review."""
    lib = tmp_path / "library"
    result = _cli("init", lib, "--name", "Neighbourhood library", "--organisation", "Fictional Borough",
                  "--scope", "Reading service", "--owner", "Programme owner")
    assert result.returncode == 0, result.stderr
    (lib / "00-sources" / "brief.md").write_text("An ordinary fictional brief.", encoding="utf-8")
    return lib


def _output(identifier, cell, artifact, *, required=False, field=None, prerequisites=()):
    return {"id": identifier, "cell": cell, "artifact": artifact, "field": field,
            "prerequisites": list(prerequisites), "required_for_approval": required}


def _input(identifier, needed, state, output, effect="creation"):
    return {"id": identifier, "needed": needed, "owner": "Service owner",
            "acceptable_source": "A current service record", "state": state,
            "basis": "Reviewed the fictional project brief and scoped evidence",
            "consumers": [{"output": output, "effect": effect}]}


@pytest.fixture
def assessment(tmp_path):
    """Provide a fictional assessment with separate creation and approval dependencies."""
    path = tmp_path / "review.json"
    data = {
        "format": "jai.sabsa-input-gaps/1",
        "scope": "Neighbourhood reading service",
        "inputs": [
            _input("calendar", "Agreed closure calendar", "missing", "schedule"),
            _input("coverage", "Confirmed staffing coverage", "unknown", "coverage"),
            _input("review", "Evidence of review", "missing", "inventory", "approval"),
            _input("branches", "Published branch list", "available", "inventory"),
            _input("route", "Mobile service route", "not-applicable", "inventory"),
        ],
        "outputs": [
            _output("service", "L5.2", "Continuity plan", required=True, prerequisites=("schedule",)),
            _output("schedule", "L4.6", "Closure schedule"),
            _output("coverage", "L4.4", "Role chart", field="out-of-hours coverage"),
            _output("inventory", "L4.1", "Branch inventory"),
        ],
    }
    path.write_text(json.dumps(data), encoding="utf-8")
    return path, data


def test_report_names_direct_and_transitive_consumers_and_approval_effects(library, assessment):
    """Resolve confirmed output prerequisites and retain input applicability states."""
    path, _ = assessment
    report = _report(library, "--assessment", path)
    rows = {row["id"]: row for row in report["outputs"]}
    assert not report["recorded"]
    assert rows["service"]["creation_blocked_by"] == ["calendar"]
    assert rows["service"]["approval_blocked_by"] == ["calendar"]
    assert rows["schedule"]["approval_blocked_by"] == []
    assert rows["coverage"]["field"] == "out-of-hours coverage"
    assert rows["coverage"]["creation_blocked_by"] == ["coverage"]
    assert rows["inventory"]["creation"] == "ready"
    assert rows["inventory"]["approval_blocked_by"] == ["review"]
    assert {row["state"] for row in report["inputs"]} == {"missing", "unknown", "available", "not-applicable"}
    assert not (library / ".sabsa").exists()
    result = _cli("input-gaps", library, "--assessment", path)
    assert "calendar [missing, decision open]: Agreed closure calendar" in result.stdout
    assert "L5.2 Continuity plan: creation blocked" in result.stdout
    assert "L4.1 Branch inventory: approval blocked" in result.stdout


def test_decisions_merge_across_writers_and_leave_approval_blocked(library, assessment):
    """Serialize explicit decisions and preserve the independent approval gate."""
    path, _ = assessment
    before = {item: item.read_bytes() for item in library.rglob("*") if item.is_file()}

    def choose(identifier):
        return _cli("input-gaps", library, "--assessment", path, "--continue-without", identifier)

    with ThreadPoolExecutor(max_workers=2) as executor:
        assert all(result.returncode == 0 for result in executor.map(choose, ["calendar", "coverage"]))
    report = _report(library)
    assert report["continue_without"] == ["calendar", "coverage"]
    rows = {row["id"]: row for row in report["outputs"]}
    assert rows["service"]["creation"] == "omit"
    assert rows["service"]["approval_blocked_by"] == ["calendar"]
    assert rows["coverage"]["creation"] == "omit"
    assert rows["inventory"]["creation"] == "ready"
    assert {item: item.read_bytes() for item in before} == before
    approval = _cli("approve", library, "--by", "Fictional fixture owner")
    assert approval.returncode == 1
    assert "L5.2 Continuity plan requires input(s): calendar" in approval.stdout
    assert "L4.1 Branch inventory requires input(s): review" in approval.stdout
    assert not (library / ".sabsa/approval.json").exists()


def test_preview_binds_source_basis_and_reassessment_restores_outputs(library, assessment):
    """Detect source changes and allow explicit replacement without continuations."""
    path, data = assessment
    previous = _report(library, "--assessment", path)
    (library / "00-sources" / "evaluation.md").write_text("Additional evidence.", encoding="utf-8")
    failed = _cli("input-gaps", library, "--assessment", path, "--continue-without", "calendar",
                  "--expect-source-basis", previous["source_basis"])
    assert failed.returncode == 2
    assert "reviewed source basis changed" in failed.stderr
    assert _report(library) == {"recorded": False}
    selected = _report(library, "--assessment", path, "--continue-without", "calendar")
    assert selected["recorded"]
    assert selected["continue_without"] == ["calendar"]
    (library / "00-sources" / "calendar.md").write_text("A newly issued calendar.", encoding="utf-8")
    old = _cli("input-gaps", library)
    assert old.returncode == 2
    assert "stale" in old.stderr
    for row in data["inputs"]:
        if row["state"] in {"missing", "unknown"}:
            row["state"] = "available"
    path.write_text(json.dumps(data), encoding="utf-8")
    replacement = _report(library, "--assessment", path, "--record")
    assert replacement["continue_without"] == []
    assert all(row["creation"] == "ready" and not row["approval_blocked_by"] for row in replacement["outputs"])
    assert _report(library) == replacement


@pytest.mark.parametrize("problem", ["cycle", "unknown target", "available input", "unreviewed replacement"])
def test_invalid_reviews_or_decisions_do_not_replace_the_current_plan(library, assessment, problem):
    """Keep the recorded plan when a proposed mutation is inconsistent."""
    path, data = assessment
    baseline = _report(library, "--assessment", path, "--continue-without", "calendar")
    decision = "coverage"
    if problem == "cycle":
        data["outputs"][1]["prerequisites"] = ["service"]
    if problem == "unknown target":
        data["inputs"][1]["consumers"][0]["output"] = "missing-output"
    if problem == "available input":
        decision = "branches"
    if problem == "unreviewed replacement":
        data["scope"] = "Other scope"
    path.write_text(json.dumps(data), encoding="utf-8")
    options = ["--record"] if problem != "unreviewed replacement" else []
    result = _cli("input-gaps", library, "--assessment", path, "--continue-without", decision, *options)
    assert result.returncode == 2
    assert _report(library) == baseline
