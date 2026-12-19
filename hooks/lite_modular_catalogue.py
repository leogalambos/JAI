# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
# https://www.egothor.org
"""Publish the generated JAI Lite Modular catalogue in the public product manual."""

import importlib.util
import json
import os
from pathlib import Path
import sys


_ROOT = Path(__file__).resolve().parents[1]
_PAGE = "getting-started/jai-lite-modular-catalogue.md"
_MARKER = "{{ JAI_LITE_MODULAR_CATALOGUE }}"
_TARGETS = ("chatgpt", "claude", "copilot")
_RENDERER = importlib.util.spec_from_file_location(
    "jai_render_lite_modular_catalogue", _ROOT / "scripts/render_lite_modular_catalogue.py",
)
_RENDER_MODULE = importlib.util.module_from_spec(_RENDERER)
_RENDERER.loader.exec_module(_RENDER_MODULE)


def _build_catalogues(release, names):
    module_path = str(_ROOT / ".ai/setup/web")
    tool_path = str(_ROOT / ".ai/runtime/tools")
    original = sys.path[:]
    sys.path[:0] = [module_path, tool_path]
    try:
        from lite_modular import build_export

        catalogues = []
        for target, name in names:
            options = {"agent_mode": "recommended"} if target == "copilot" else {}
            version, files = build_export(_ROOT, target=target, **options)
            if version != release:
                raise ValueError("the generated Modular catalogue differs from the manual's release")
            catalogues.append(json.loads(files[name]))
        return catalogues
    finally:
        sys.path[:] = original


def on_page_markdown(markdown, *, page, config, files):
    """Render the catalogue page from the tagged outputs or current source.

    Args:
        markdown: Source page text, containing the catalogue marker on the catalogue page.
        page: MkDocs page being processed.
        config: Active MkDocs configuration.
        files: MkDocs file collection.
    Returns:
        Markdown with the marker expanded for the catalogue page.
    Raises:
        OSError, ValueError: The release artefacts or catalogue are invalid.
    """
    if page.file.src_uri != _PAGE:
        return markdown
    if markdown.count(_MARKER) != 1:
        raise ValueError("the Modular catalogue page must contain its generated-content marker once")
    release = (_ROOT / "VERSION").read_text(encoding="utf-8").strip()
    names = [(target, f"jai-lite-modular-{release}-{target}.catalogue.json") for target in _TARGETS]
    release_dir = os.environ.get("JAI_LITE_MODULAR_RELEASE_DIR")
    if release_dir:
        rendered = (Path(release_dir) / f"jai-lite-modular-{release}.modules.md").read_text(encoding="utf-8")
        if not rendered.startswith(f"# JAI Lite Modular {release}\n"):
            raise ValueError("the supplied Modular catalogue differs from the manual's release")
    else:
        rendered = _RENDER_MODULE.render_catalogue(*_build_catalogues(release, names))
        heading, body = rendered.split("\n", 1)
        rendered = (heading + "\n\nThis catalogue is generated from the current source checkout. "
                    "During development, the version can match an earlier published release whose asset "
                    "names differ. Use offline export until a matching release is published.\n" + body)
    return markdown.replace(_MARKER, rendered.rstrip())
