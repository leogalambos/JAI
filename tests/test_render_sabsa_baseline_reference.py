# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Check that the public baseline catalogue is an exact canonical projection."""

import copy
import json

import pytest

from scripts import render_sabsa_baseline_reference as renderer


@pytest.fixture
def profile():
    return json.loads(renderer._SOURCE.read_text(encoding="utf-8"))


def test_reference_covers_all_coordinates_and_full_content(profile):
    rendered = renderer.render_reference(profile)
    assert rendered.encode("utf-8") == renderer._OUTPUT.read_bytes()
    assert len(profile["cells"]) == 36
    for coordinate, cell in profile["cells"].items():
        assert f"## {coordinate} {cell['title']}" in rendered
        for artefact in cell["artefacts"]:
            assert f"Contract identity `{artefact['id']}`." in rendered
            for content in artefact["required_properties"].values():
                assert content in rendered
            for entry in artefact["conditional_properties"].values():
                assert entry["content"] in rendered
    assert rendered.count("### Through-life management") == 36


def test_reference_preserves_original_content_and_conditional_absence(profile):
    selected = copy.deepcopy(profile)
    selected["cells"] = {"L1.how": selected["cells"]["L1.how"]}
    assert all(not artefact["conditional_properties"] for artefact in selected["cells"]["L1.how"]["artefacts"])
    before = copy.deepcopy(selected)
    rendered = renderer.render_reference(selected)
    assert "## L1.how Contextual — How" in rendered
    assert "Conditional content" not in rendered
    assert "**Dependency**" in rendered
    assert selected == before


def test_reference_rejects_missing_required_information(profile):
    del profile["cells"]["L1.what"]["artefacts"][0]["partial_content"]
    with pytest.raises(KeyError, match="partial_content"):
        renderer.render_reference(profile)


def test_reference_cli_detects_stale_output(profile, tmp_path, monkeypatch):
    output = tmp_path / "baseline.md"
    matrix = tmp_path / "matrix.md"
    monkeypatch.setattr(renderer, "_MATRIX", matrix)
    output.write_text("stale", encoding="utf-8")
    monkeypatch.setattr(renderer, "_OUTPUT", output)
    monkeypatch.setattr(renderer, "_ROOT", tmp_path)
    monkeypatch.setattr("sys.argv", ["render_sabsa_baseline_reference.py", "--check"])
    assert renderer.main() == 1
    monkeypatch.setattr("sys.argv", ["render_sabsa_baseline_reference.py"])
    assert renderer.main() == 0
    assert output.read_bytes() == renderer.render_reference(profile).encode("utf-8")
    monkeypatch.setattr("sys.argv", ["render_sabsa_baseline_reference.py", "--check"])
    assert renderer.main() == 0
    matrix.write_text("stale", encoding="utf-8")
    assert renderer.main() == 1


def test_framework_reference_follows_enrolled_projections(profile):
    rendered = renderer.render_framework_reference()
    assert rendered.encode("utf-8") == renderer._MATRIX.read_bytes()
    for coordinate in profile["cells"]:
        assert rendered.count(f"| `{coordinate}` |") == 1
    for name in ("native", "composed", "customer"):
        assert f"**{name.capitalize()}**" in rendered
    for mode in ("direct", "dependent", "no-additional-obligation"):
        assert mode in rendered
    assert "jai.risk/1" in rendered
    assert "Threat" in rendered
    assert "pending" in rendered
