# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
# https://www.egothor.org
"""Exercise the MkDocs catalogue hook with release inputs and source builds."""

import json
import sys
from types import SimpleNamespace

import pytest

import hooks.lite_modular_catalogue as hook
from scripts.render_lite_modular_catalogue import render_catalogue
from test_render_lite_modular_catalogue import catalogue_pair, catalogue_platforms, catalogue_with_agents


_PAGE = SimpleNamespace(file=SimpleNamespace(src_uri=hook._PAGE))


def _render(page=_PAGE, markdown=hook._MARKER):
    return hook.on_page_markdown(markdown, page=page, config=None, files=None)


def _catalogue_files(*catalogues):
    version = catalogues[0]["release"]
    return {
        f'jai-lite-modular-{version}-{catalogue["target"]}.catalogue.json': json.dumps(catalogue).encode()
        for catalogue in catalogues
    }


@pytest.mark.parametrize("prebuilt", [False, True])
def test_on_page_markdown_renders_exact_release_platforms(catalogue_with_agents, tmp_path, monkeypatch, prebuilt):
    work, standalone, copilot = catalogue_with_agents
    release = work["release"]
    (tmp_path / "VERSION").write_text(release + "\n", encoding="utf-8")
    monkeypatch.setattr(hook, "_ROOT", tmp_path)
    exports = _catalogue_files(work, standalone, copilot)
    if prebuilt:
        monkeypatch.setenv("JAI_LITE_MODULAR_RELEASE_DIR", str(tmp_path))
        (tmp_path / f"jai-lite-modular-{release}.modules.md").write_text(
            render_catalogue(work, standalone, copilot), encoding="utf-8"
        )
    else:
        monkeypatch.delenv("JAI_LITE_MODULAR_RELEASE_DIR", raising=False)
    invocations = []

    def build_export(root, *, target, agent_mode=None):
        invocations.append((target, agent_mode))
        assert root == tmp_path
        return release, exports

    monkeypatch.setitem(sys.modules, "lite_modular", SimpleNamespace(build_export=build_export))
    before = sys.path[:]
    rendered = hook.on_page_markdown(hook._MARKER, page=_PAGE, config=None, files=None)
    expected = render_catalogue(work, standalone, copilot).rstrip()
    if prebuilt:
        assert rendered == expected
    else:
        assert "During development, the version can match an earlier published release" in rendered
        assert rendered.split("\n\n", 2)[2] == expected.split("\n\n", 1)[1]
    assert invocations == ([] if prebuilt else [("chatgpt", None), ("claude", None), ("copilot", "recommended")])
    assert sys.path == before


def test_on_page_markdown_leaves_other_pages_alone():
    other_page = SimpleNamespace(file=SimpleNamespace(src_uri="index.md"))
    assert hook.on_page_markdown("# Example", page=other_page, config=None, files=None) == "# Example"


def test_on_page_markdown_rejects_marker_drift():
    with pytest.raises(ValueError, match="marker once"):
        _render(markdown="# A different page")


def test_on_page_markdown_rejects_stale_release_catalogue(catalogue_pair, tmp_path, monkeypatch):
    release = catalogue_pair[0]["release"]
    (tmp_path / "VERSION").write_text(release + "\n", encoding="utf-8")
    monkeypatch.setattr(hook, "_ROOT", tmp_path)
    monkeypatch.setenv("JAI_LITE_MODULAR_RELEASE_DIR", str(tmp_path))
    (tmp_path / f"jai-lite-modular-{release}.modules.md").write_text("# JAI Lite Modular 26.12.2\n",
                                                                    encoding="utf-8")
    with pytest.raises(ValueError, match="differs from the manual's release"):
        _render()
