# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Public deployment comparison preserves canonical capability ceilings."""

import importlib.util
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("deployment_comparison", ROOT / "hooks/deployment_comparison.py")
comparison = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(comparison)


def _page(uri="getting-started/deployment-options.md"):
    return SimpleNamespace(file=SimpleNamespace(src_uri=uri))


def test_rendered_matrix_includes_every_product_with_distinct_draft_assurance():
    page = _page()
    document = (ROOT / "docs" / page.file.src_uri).read_text()
    rendered = comparison.on_page_markdown(document, page=page, config=None, files=None)
    assert comparison._MARKER not in rendered
    for name, _ in comparison._PRODUCTS:
        assert rendered.count(f"| {name} |") >= 6
    assert rendered.count("| Native JAI for Codex and Claude Code |") >= 6
    assert "| JAI SABSA Draft | Portable JSON draft checkpoint" in rendered
    assert "| JAI SABSA Draft | Shared chat context. | Advisory review only. |" in rendered
    assert "| JAI SABSA Draft | Unsigned advisory decisions." in rendered
    assert "| JAI Lite Complete | Save chat drafts manually." in rendered
    assert "| JAI Lite Complete | Chat advice and drafts using packaged references." in rendered
    assert "| JAI with read-only access (MCP) | Shared chat context with server-scoped read authorization." in rendered
    assert "| JAI Persistent Workflow Management | Shared chat context with server-scoped draft and read authorization." in rendered
    assert "| JAI Governed Workflow Execution | Governed specialist assignments through the selected carrier." in rendered
    assert "| JAI Persistent Workflow Management | Verify and relay signed native lifecycle decisions" in rendered
    assert "| JAI Governed Workflow Execution | Verify signed lifecycle, acceptance and release" in rendered
    assert "| JAI Governed Workflow Execution | Assignment-specific isolated contexts using Codex (default), Claude Code, OpenAI API or Anthropic API" in rendered
    assert rendered.count("| OpenAI API |") == 1
    assert rendered.count("| Anthropic API |") == 1
    assert "| JAI with read-only access (MCP) | Inspect permitted authority records." in rendered
    assert all(line.count("|") <= 4 for line in rendered.splitlines() if line.startswith("|"))


def test_missing_or_duplicate_markers_rejected_only_on_comparison_page():
    for value in ("absent", comparison._MARKER * 2):
        with pytest.raises(ValueError):
            comparison.on_page_markdown(value, page=_page(), config=None, files=None)
        assert comparison.on_page_markdown(value, page=_page("other.md"), config=None, files=None) == value


def test_catalogue_counts_follow_product_and_carrier_registries(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / '.ai/setup/web'))
    monkeypatch.syspath_prepend(str(ROOT / '.ai/runtime/tools'))
    from carrier import registry

    source = f'{comparison._VARIANT_COUNT} variants, {comparison._CARRIER_COUNT} carriers'
    page = _page('other.md')
    assert comparison.on_page_markdown(source, page=page, config=None, files=None) == (
        f'{len(comparison._PRODUCTS) + 1} variants, {len(registry.CARRIERS)} carriers')
    monkeypatch.setattr(comparison, '_PRODUCTS', (('Example product', 'A'),))
    monkeypatch.setattr(registry, 'CARRIERS', {'example': object()})
    assert comparison.on_page_markdown(source, page=page, config=None, files=None) == '2 variants, 1 carriers'


def test_render_controls_tracks_the_canonical_operation_ceiling(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / ".ai/setup/web"))
    from assurance.profiles import profile_matrix

    matrix = profile_matrix()
    rendered = comparison.render_controls(matrix)
    assert "Portable JSON draft checkpoint across sessions or providers." in rendered
    matrix["profiles"]["A"]["operations"].remove("draft")
    assert "| JAI Lite Complete | Packaged reference access." in comparison.render_controls(matrix)
    matrix["profiles"]["C"]["operations"].remove("draft_checkpoint_import")
    revised = comparison.render_controls(matrix)
    assert "| JAI SABSA Draft | Save chat drafts manually." in revised
    del matrix["profiles"]["C"]
    with pytest.raises(KeyError):
        comparison.render_controls(matrix)
