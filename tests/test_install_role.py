# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Verify standalone promotion against a synthetic role library and private destinations."""

import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".ai/runtime/scripts"))
import install_role


@pytest.fixture
def library(tmp_path, monkeypatch):
    """Prepare a disposable reference and its category checker without installing globally."""
    role = {
        "slug": "service-reviewer", "name": "Service Reviewer", "category": "Assurance",
        "mission": "Review service evidence.", "primary_deliverables": ["Review", "Decision record"],
        "path": "skills/assurance/references/service-reviewer.md", "skill": "assurance",
        "tool_tier": "read", "operator_agent": "role-advisor", "allowed_tools": "Read, Grep",
        "aliases": ["Service assessor"], "reference_frameworks": [],
    }
    catalogue = tmp_path / "it-role-library" / "roles.json"
    catalogue.parent.mkdir()
    catalogue.write_text(json.dumps({"roles": [role]}), encoding="utf-8")
    source = tmp_path / role["path"]
    source.parent.mkdir(parents=True)
    source.write_text("> Reference file\n\nReview the evidence.\n"
                      "python3 ../scripts/check_gates.py --skill .\n", encoding="utf-8")
    checker = source.parents[1] / "scripts" / "check_gates.py"
    checker.parent.mkdir()
    checker.write_text('"""Synthetic checker fixture."""\n', encoding="utf-8")
    monkeypatch.setenv("AI_IT_HOUSE", str(tmp_path))
    return tmp_path, role


def test_default_root_prefers_local_install_then_selected_house(library, monkeypatch):
    """Resolve the script's installation only when its matching catalogue exists."""
    root, role = library
    script = root / "it-role-library/scripts/install_role.py"
    monkeypatch.setattr(install_role, "__file__", str(script))
    monkeypatch.setenv("AI_IT_HOUSE", str(root / "other"))
    assert install_role.default_root() == str(root)
    assert install_role.load(root) == [role]
    with pytest.raises(SystemExit, match="no catalogue"):
        install_role.load(root / "other")
    (root / "it-role-library/roles.json").unlink()
    assert install_role.default_root() == str(root / "other")


def test_role_selection_dry_run_and_existing_target_protection(library, monkeypatch, capsys):
    """Check search, preview, scoped installation and refusal to overwrite an existing skill."""
    root, role = library
    dest = root / "skills" / role["slug"]
    monkeypatch.setattr(sys, "argv", ["install_role", "--root", str(root), "--list", "ASSURANCE"])
    assert install_role.main() == 0
    assert role["slug"] in capsys.readouterr().out
    args = ["install_role", "--root", str(root), role["slug"]]
    monkeypatch.setattr(sys, "argv", args + ["--dry-run"])
    assert install_role.main() == 0
    assert not dest.exists()
    monkeypatch.setattr(sys, "argv", args)
    assert install_role.main() == 0
    target = dest / "SKILL.md"
    installed = target.read_text(encoding="utf-8")
    assert "allowed-tools: Read, Grep" in installed
    assert "Review the evidence." in installed and "Reference file" not in installed
    assert "python3 scripts/check_gates.py --skill SKILL.md" in installed
    checker = dest / "scripts/check_gates.py"
    assert checker.read_bytes() == (root / "skills/assurance/scripts/check_gates.py").read_bytes()
    with pytest.raises(SystemExit, match="already exists"):
        install_role.main()
    assert target.read_text(encoding="utf-8") == installed


def test_missing_role_and_reference_leave_destination_untouched(library, monkeypatch):
    """Refuse substring promotion and missing source material before creating files."""
    root, role = library
    args = ["install_role", "--root", str(root)]
    monkeypatch.setattr(sys, "argv", args + ["service"])
    with pytest.raises(SystemExit, match="did you mean: service-reviewer"):
        install_role.main()
    (root / role["path"]).unlink()
    monkeypatch.setattr(sys, "argv", args + [role["slug"]])
    with pytest.raises(SystemExit, match="reference file missing"):
        install_role.main()
    assert not (root / "skills" / role["slug"]).exists()
