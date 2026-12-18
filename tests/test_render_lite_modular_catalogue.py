# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
# https://www.egothor.org
"""Verify that the public renderer joins the layouts without changing module scope."""

import copy
import json

import pytest

from scripts.render_lite_modular_catalogue import main, render_catalogue


@pytest.fixture
def catalogue_pair():
    release = "26.12.3"
    work = {
        "schema_version": "jai-lite-modular-catalogue/1",
        "target": "chatgpt-work",
        "complete_family": True,
        "release": release,
        "source": {"revision": "private-provenance-placeholder"},
        "ir_sha256": "1" * 64,
        "policy_sha256": "2" * 64,
        "coverage": {},
        "areas": {"architecture": "Architecture, Data, AI & Innovation"},
        "modules": [
            {
                "id": "test-architecture",
                "title": "Architecture planning",
                "description": "Draft guidance for architecture planning. Typical drafts include architecture review.",
                "area": "architecture",
                "skill_name": "jai-lite-modular-test-architecture",
                "archive": f"jai-lite-modular-test-architecture-{release}.zip",
                "members": 83,
                "archive_bytes": 2049,
                "workflows": {"example-workflow": {"title": "Architecture review", "steps": 2, "guard": "example"}},
                "roles": {
                    "planner": {"name": "Architecture [Planner]", "primary": True, "status": "DRAFT_ONLY"},
                    "reviewer": {"name": "Reviewer", "primary": False, "status": "HANDOFF_REQUIRED"},
                },
            },
        ],
    }
    standalone = copy.deepcopy(work)
    standalone["target"] = "standalone-skill"
    row = standalone["modules"][0]
    row.update(
        archive=f"jai-lite-modular-test-architecture-{release}-skill.zip",
        members=81, archive_bytes=2048,
    )
    return work, standalone


def test_render_catalogue_exposes_links_counts_and_roles_without_internal_metadata(catalogue_pair):
    rendered = render_catalogue(*catalogue_pair)
    assert "**1 thematic module** across **1 professional area**" in rendered
    base = "https://github.com/leogalambos/JAI/releases/download/release@26.12.3"
    assert f"[ZIP]({base}/jai-lite-modular-test-architecture-26.12.3.zip) · 83 files · 3 KiB" in rendered
    assert f"[ZIP]({base}/jai-lite-modular-test-architecture-26.12.3-skill.zip) · 81 files · 2 KiB" in rendered
    assert f"[release SHA-256 checksums]({base}/jai-release-26.12.3.sha256)" in rendered
    assert f"[optional verification archive]({base}/jai-lite-modular-26.12.3.verification.zip)" in rendered
    assert rendered.count(".sha256)") == 1
    assert ".release-manifest.json)" not in rendered
    guide = "https://leogalambos.github.io/JAI/getting-started/jai-lite-modular/"
    assert f"[ChatGPT Work plugin guide]({guide}#import-in-chatgpt-work)" in rendered
    assert f"[Claude custom skill guide]({guide}#import-a-custom-skill-in-claude)" in rendered
    assert f"[personal skill evaluation guide]({guide}#evaluate-a-personal-skill-in-microsoft-365-copilot-chat)" in rendered
    assert "For Microsoft 365 Copilot Chat, follow the repacking steps" in rendered
    assert "Architecture review (2 steps with a guarded handoff)" in rendered
    assert catalogue_pair[0]["modules"][0]["description"] in rendered
    assert "Selection depends on account capabilities" in rendered
    assert r"**Draft guidance** — Architecture \[Planner\]" in rendered
    assert "**Specialist handoff** — Reviewer" in rendered
    assert "Microsoft Copilot import compatibility is unverified" in rendered
    assert "**AI** means artificial intelligence." in rendered
    assert "**KiB** means kibibytes" in rendered
    assert "**DAST**" not in rendered
    assert all(value not in rendered for value in ("private-provenance-placeholder", "DRAFT_ONLY", "HANDOFF_REQUIRED"))



def test_current_release_links_shared_verification_archive(catalogue_pair):
    work, standalone = catalogue_pair
    for catalogue in (work, standalone):
        catalogue["release"] = "26.12.4"
        for row in catalogue["modules"]:
            row["archive"] = row["archive"].replace("26.12.3", "26.12.4")
    rendered = render_catalogue(work, standalone)
    assert "/release@26.12.4/jai-release-26.12.4.verification.zip" in rendered
    assert "jai-lite-modular-26.12.4.verification.zip" not in rendered


@pytest.mark.parametrize("difference", ["release", "scope", "description", "archive", "incomplete"])
def test_render_catalogue_rejects_mismatched_family(catalogue_pair, difference):
    work, standalone = catalogue_pair
    if difference == "release":
        standalone["release"] = "26.12.2"
    elif difference == "scope":
        standalone["modules"][0]["roles"].clear()
    elif difference == "description":
        standalone["modules"][0]["description"] = "Unrelated guidance."
    elif difference == "archive":
        standalone["modules"][0]["archive"] = "../archive.zip"
    else:
        standalone["complete_family"] = False
    with pytest.raises(ValueError, match="catalogue"):
        render_catalogue(work, standalone)


def test_main_renders_release_asset_and_refuses_to_replace_it(catalogue_pair, tmp_path):
    work, standalone = catalogue_pair
    work_path, standalone_path = [tmp_path / name for name in ("work.json", "skill.json")]
    output = tmp_path / "modules.md"
    work_path.write_text(json.dumps(work), encoding="utf-8")
    standalone_path.write_text(json.dumps(standalone), encoding="utf-8")
    base = "https://downloads.example.org/testing"
    args = ["--work-catalogue", str(work_path), "--standalone-catalogue", str(standalone_path),
            "--release-base", base, "--output", str(output)]
    assert main(args) == 0
    expected = render_catalogue(work, standalone, release_base=base)
    assert output.read_text(encoding="utf-8") == expected
    with pytest.raises(SystemExit) as error:
        main(args)
    assert error.value.code == 1
    assert output.read_text(encoding="utf-8") == expected
