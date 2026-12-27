# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Verify file-change and test-run decisions against isolated hook state."""

from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".ai/runtime/hooks"))
import code_gate


@pytest.fixture
def project(tmp_path, monkeypatch):
    """Keep simulated hook state and code changes outside the real project."""
    root = tmp_path / "project"
    root.mkdir()
    (root / "requirements.txt").touch()
    monkeypatch.setattr(code_gate, "STATE_DIR", str(tmp_path / "gate"))
    return root


def test_state_is_session_scoped_and_discards_resolved_entries(project):
    """Retain unresolved entries across events and clean up empty state."""
    session = "worker/one"
    path = Path(code_gate.state_path(session))
    assert path == project.parent / "gate" / "worker_one.json"
    assert code_gate.load_state(session)["seq"] == 0
    code_gate.save_state(session, {"doc": {"a": [], "b": ["missing"]}, "seq": 7})
    assert code_gate.load_state(session)["doc"] == {"b": ["missing"]}
    assert code_gate.load_state("another")["doc"] == {}
    code_gate.save_state(session, {"doc": {"b": []}})
    assert not path.exists()
    path.write_text("{", encoding="utf-8")
    assert code_gate.load_state(session)["runs"] == {}


@pytest.mark.parametrize("provider", [".ai", ".claude", ".codex"])
def test_opt_out_is_marker_specific_and_inherited(project, provider):
    """Find a project marker for a nested source file without disabling both checks."""
    source = project / "src" / "module.py"
    source.parent.mkdir()
    source.touch()
    marker = project / provider / "no-doc-check"
    marker.parent.mkdir()
    marker.touch()
    assert code_gate.opted_out(source, "no-doc-check")
    assert not code_gate.opted_out(source, "no-test-check")


def test_patch_targets_and_edited_ranges_preserve_file_boundaries(project):
    """Interpret patch headers and repeated edits, ignoring unchanged lines."""
    source = project / "module.py"
    source.write_text("before\na\nb\ngap\na\nb\n", encoding="utf-8")
    patch = "\n".join(("*** Update File: module.py", "*** Add File: new.py",
                        "*** Delete File: gone.py", "+*** Update File: example.py"))
    assert code_gate.patch_paths(patch, str(project)) == [
        str(source), str(project / "new.py"), str(project / "gone.py")]
    assert code_gate.edited_ranges(source, "Write", {}) is None
    assert code_gate.edited_ranges(source, "Edit", {"new_string": "a\nb"}) == [(2, 3)]
    assert code_gate.edited_ranges(source, "MultiEdit", {
        "edits": [{"new_string": "a\nb"}, {"new_string": "missing"}]}) == [(2, 3), (5, 6)]
    assert code_gate.edited_ranges(project / "gone.py", "Edit", {}) == []


def test_remember_preserves_only_outstanding_errors_and_describe_limits_output(project):
    """Report new errors once, retain older errors and drop fixed or advisory entries."""
    path = str(project / "module.py")
    entries = [{"severity": "error", "key": str(i), "line": i, "message": f"issue {i}"}
               for i in range(1, 17)]
    warning = {"severity": "warning", "key": "advice", "line": 1, "message": "review"}
    bucket = {path: ["fixed", "1"]}
    code_gate.remember(bucket, path, [entries[0], entries[1], warning], entries)
    assert bucket[path] == ["1", "2"]
    report = code_gate.describe(path, entries)
    assert "must fix" in report and "1 more" in report and "issue 16" not in report
    assert "consider" in code_gate.describe(path, [warning])
    code_gate.remember(bucket, path, [], [entries[1]])
    assert bucket[path] == ["2"]


def test_write_and_run_events_require_fresh_passing_tests(project, capsys):
    """Exercise the actual checkers and reject skipped, failed or stale run evidence."""
    source = project / "price.py"
    source.write_text('"""Price rules."""\n\ndef total():\n    """Return the fixed fee."""\n    return 7\n')
    state = code_gate.load_state("review")
    event = {"tool_name": "Write", "tool_input": {"file_path": str(source)}}
    assert code_gate.on_write(event, state) == 2
    assert state["test"][str(source)]
    assert "must fix" in capsys.readouterr().err
    assert code_gate.on_stop({}, state, "review") == 2
    assert "not been run since" in capsys.readouterr().err
    run = {"cwd": str(project), "tool_input": {"command": "mvn test -DskipTests"}}
    assert code_gate.on_command(run, state, False) == 0
    assert state["runs"] == {}
    run["tool_input"]["command"] = "python3 -m pytest"
    run["tool_response"] = {"exit_code": 1}
    assert code_gate.on_command(run, state, False) == 0
    assert code_gate.on_stop({}, state, "review") == 2
    assert "last test run failed" in capsys.readouterr().err
    run["tool_response"] = {"exit_code": 0}
    assert code_gate.on_command(run, state, False) == 0
    assert code_gate.on_write(event, state) == 2
    assert code_gate.on_stop({}, state, "review") == 2
    assert "not been run since" in capsys.readouterr().err


def test_successful_stop_clears_persisted_state(project):
    """A passing run after the latest edit clears an otherwise clean session."""
    state = code_gate.load_state("clean")
    state["seq"] = 1
    state["changed"][str(project)] = 1
    code_gate.save_state("clean", state)
    event = {"cwd": str(project), "tool_input": {"command": "pytest"},
             "tool_response": {"exit_code": 0}}
    assert code_gate.on_command(event, state, False) == 0
    assert code_gate.on_stop({}, state, "clean") == 0
    assert not Path(code_gate.state_path("clean")).exists()
