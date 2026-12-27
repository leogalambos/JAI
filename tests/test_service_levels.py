# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Check service objectives and release acceptance prerequisites against maintained data."""

import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".ai/runtime/tools"))
import service_levels


def test_maintained_service_levels_are_complete():
    """Check the currently packaged objectives and the reference contract flag."""
    data = service_levels.load(service_levels.SERVICE_LEVELS)
    assert len({row["id"] for row in data["slos"]}) >= 8
    assert isinstance(data["reference_sla"]["contractual"], bool)
    assert service_levels.validate() == []


def test_validation_rejects_missing_duplicate_and_unmeasurable_objectives(tmp_path, monkeypatch, capsys):
    """Require every release objective and a usable SLA and error budget."""
    data = service_levels.load(service_levels.SERVICE_LEVELS)
    data["slos"] = [row for row in data["slos"] if row["id"] != "SLO-REL-001"]
    row = data["slos"][0]
    data["slos"].append(dict(row))
    row.update(gate="I", name="", target=None, measurement="")
    data["reference_sla"] = {"contractual": "false", "response_targets": []}
    data["error_budget_policy"] = {}
    source = tmp_path / "service-levels.json"
    source.write_text(json.dumps(data), encoding="utf-8")
    monkeypatch.setattr(service_levels, "SERVICE_LEVELS", source)
    problems = service_levels.validate()
    assert "duplicate SLO IDs" in problems
    assert "required SLOs missing: ['SLO-REL-001']" in problems
    for reason in ("invalid gate I", "missing name", "missing target", "missing measurement"):
        assert f"{row['id']}: {reason}" in problems
    assert "reference_sla.contractual must be boolean" in problems
    assert "reference SLA response targets missing" in problems
    assert "error budget policy missing" in problems
    monkeypatch.setattr(sys, "argv", ["service_levels", "check"])
    with pytest.raises(SystemExit) as result:
        service_levels.main()
    assert result.value.code == 1
    assert "SLO-REL-001" in capsys.readouterr().out


def test_malformed_service_level_document_is_not_a_valid_default(tmp_path):
    """A broken JSON file cannot become an empty successful default."""
    path = tmp_path / "broken.json"
    path.write_text("{", encoding="utf-8")
    with pytest.raises(json.JSONDecodeError):
        service_levels.load(path)
