# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
# https://www.egothor.org
"""Provider hook and permission ownership across upgrades and removal."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".ai/setup"))
from managed_config import hook_cmds, merge_snippet, remove_recorded_json


def test_hook_cmds_ignores_noncommand_and_empty_handlers():
    assert hook_cmds({"hooks": [None, {"type": "prompt"}, {"command": ""}, {"command": "managed"}]}) == {"managed"}


def test_merge_records_only_new_values_and_preexisting_combined_hooks():
    managed = {"matcher": "Read", "hooks": [{"command": "managed"}]}
    combined = {"matcher": "Read", "hooks": [{"command": "personal"}, {"command": "managed"}]}
    current = {"hooks": {"Stop": [combined]}, "permissions": {"allow": ["Read"]}}
    updated, record = merge_snippet(current, {"hooks": {"Stop": [managed]}, "permissions": {"allow": ["Read", "Write"]}})
    assert updated["hooks"] == current["hooks"]
    assert record["hooks"] == {}
    assert remove_recorded_json(updated, record) == current


def test_edited_exact_hook_entry_is_preserved_and_no_duplicate_is_added():
    managed = {"matcher": "Read", "hooks": [{"command": "managed"}]}
    desired = {"hooks": {"Stop": [managed]}}
    updated, record = merge_snippet({}, desired)
    updated["hooks"]["Stop"][0]["hooks"].append({"command": "personal"})
    preserved = remove_recorded_json(updated, record)
    assert preserved == updated
    assert merge_snippet(preserved, desired) == (updated, {"hooks": {}, "permissions": {}})
    assert desired == {"hooks": {"Stop": [managed]}}
