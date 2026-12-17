# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Check the standalone skill adapter's layout and reference boundaries."""

from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".ai/setup/web"))

from adapters.standalone_skill import StandaloneSkillAdapter


def test_standalone_skill_adapter():
    """Require one named skill folder, its licence and contained references."""
    name = "jai-lite-modular-test"
    adapter = StandaloneSkillAdapter(name)
    entry = adapter.map_path(f"skills/{name}/SKILL.md")
    license_path = adapter.map_path("LICENSE")
    skill = f"---\nname: {name}\ndescription: Test layout.\n---\n\n".encode()
    assert adapter.spec.roots == (name,)
    assert adapter.spec.manifest_path is None
    assert adapter.manifest() is None
    reference = adapter.map_path(f"skills/{name}/references/fixture.md")
    valid = {entry: skill + b"[Fixture](references/fixture.md)\n", license_path: b"Fixture",
             reference: b"# Fixture\n"}
    adapter.validate(valid)
    with pytest.raises(ValueError, match="requires SKILL.md and its licence"):
        adapter.validate({entry: valid[entry]})
    with pytest.raises(ValueError, match="unexpected standalone skill resource"):
        adapter.validate(valid | {"plugin.json": b"{}"})
    with pytest.raises(ValueError, match="escapes its skill"):
        adapter.validate(valid | {entry: skill + b"[External local file](../external.md)\n"})
    with pytest.raises(ValueError, match="files from the same skill"):
        adapter.map_path("skills/another-skill/SKILL.md")
    with pytest.raises(ValueError, match="invalid standalone skill identity"):
        StandaloneSkillAdapter("Bad_Name")
