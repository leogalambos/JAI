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


@pytest.fixture
def catalogue_platforms(catalogue_pair):
    work, standalone = copy.deepcopy(catalogue_pair)
    copilot = copy.deepcopy(standalone)
    for catalogue, platform in zip((work, standalone, copilot), ("chatgpt", "claude", "copilot")):
        catalogue["target"] = platform
        catalogue["coverage"] = {"role": {"covered": 2}, "workflow": {"covered": 1}}
        row = catalogue["modules"][0]
        row["archive"] = f'{row["skill_name"]}-{catalogue["release"]}-{platform}.zip'
    copilot["modules"][0].update(max_directory_depth=2, starter_prompts=["Draft a review."])
    return work, standalone, copilot


@pytest.fixture
def catalogue_with_agents(catalogue_platforms):
    work, standalone, copilot = catalogue_platforms
    copilot["agents"] = [{
        "id": "architecture", "name": "JAI Architecture", "kind": "recommended",
        "archive": f'jai-lite-agent-architecture-{copilot["release"]}-copilot.zip',
        "archive_bytes": 4096, "members": 85, "skill_members": 81,
        "modules": ["test-architecture"],
    }]
    return work, standalone, copilot


def test_complete_agent_catalogue_download(catalogue_with_agents):
    rendered = render_catalogue(*catalogue_with_agents)
    base = "https://github.com/leogalambos/JAI/releases/download/release@26.12.3"
    assert f"[ZIP]({base}/jai-lite-agent-architecture-26.12.3-copilot.zip) · 85 files · 4 KiB" in rendered
    assert "| JAI Architecture | Architecture planning | 81 |" in rendered
    assert "#c-install-a-complete-preconfigured-agent" in rendered


@pytest.mark.parametrize("field,value", [("archive", "../agent.zip"), ("kind", "selected"),
                                          ("modules", ["unknown-module"])])
def test_complete_agent_catalogue_rejects_bad_scope(catalogue_with_agents, field, value):
    catalogue_with_agents[2]["agents"][0][field] = value
    with pytest.raises(ValueError, match="recommended agent catalogue"):
        render_catalogue(*catalogue_with_agents)


def test_platform_catalogue_downloads_and_counts(catalogue_platforms):
    rendered = render_catalogue(*catalogue_platforms)
    base = "https://github.com/leogalambos/JAI/releases/download/release@26.12.3"
    for platform in ("chatgpt", "claude", "copilot"):
        assert f"[ZIP]({base}/jai-lite-modular-test-architecture-26.12.3-{platform}.zip)" in rendered
    assert f"[Setup]({base}/jai-lite-modular-test-architecture-26.12.3-copilot.conf)" in rendered
    assert f"({base}/jai-lite-modular-26.12.3-copilot.agents.md)" in rendered
    assert "**2 professional roles** and **1 enterprise workflow**" in rendered
    assert "#install-in-microsoft-copilot" in rendered
    assert "repacking" not in rendered


def test_platform_catalogue_rejects_copilot_scope_drift(catalogue_platforms):
    catalogue_platforms[2]["modules"][0]["workflows"].clear()
    with pytest.raises(ValueError, match="catalogue scope differs"):
        render_catalogue(*catalogue_platforms)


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
    assert f"[layout and limitations]({guide}#evaluate-a-personal-skill-in-microsoft-365-copilot-chat)" in rendered
    assert "For the historical Microsoft 365 Copilot Chat personal skill evaluation" in rendered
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
