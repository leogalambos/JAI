# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Validate the modular release handoff using small, exact installer-export fixtures."""

from hashlib import sha256
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from scripts import prepare_lite_modular_release as release


REVISION = "a" * 40


def _json(value):
    return json.dumps(value, sort_keys=True).encode()


def _sha(data):
    return sha256(data).hexdigest()


def export_fixture(directory, version, target, modules, *, revision=REVISION):
    """Write a small synthetic complete family with the installer export filenames and digests."""
    suffix, host, surface, package_format = release._FORMATS[target]
    stem = f"jai-lite-modular-{version}{suffix}"
    provenance = {
        "source_revision": revision, "source_state": "clean",
        "source_digest": "a" * 64, "ir_sha256": "b" * 64,
    }
    catalogue = {
        "schema_version": "jai-lite-modular-catalogue/1", "target": target,
        "qualification": "unqualified", "complete_family": True, "release": version,
        "source": {"release": version, "state": "clean", "revision": revision, "source_sha256": "a" * 64},
        "ir_sha256": "b" * 64, "policy_sha256": "c" * 64,
        "policy": {"max_members": 90, "warn_members": 80},
        "coverage": {"role": {"expected": 1, "covered": 1, "copies": len(modules), "duplicated": {}}},
        "areas": {"architecture": "Architecture, Data, AI & Innovation"}, "modules": [],
    }
    outputs = {}
    for module in modules:
        name = f"jai-lite-modular-{module}-{version}{suffix}"
        zip_bytes = f"{name} synthetic ZIP".encode()
        sidecar = _json({"release": version, "host": host, "surface": surface, "format": package_format}
                        | provenance)
        outputs.update({
            name + ".zip": zip_bytes, name + ".manifest.json": sidecar,
            name + ".envelope.json": _json({"schema_version": "jai-web-package-envelope/1",
                                           "artifact_digest": _sha(zip_bytes), "manifest_sha256": _sha(sidecar)}),
        })
        catalogue["modules"].append({
            "id": module, "archive": name + ".zip", "archive_bytes": len(zip_bytes), "members": 12,
            "skill_name": f"jai-lite-modular-{module}", "archive_sha256": _sha(zip_bytes),
            "area": "architecture", "title": module.replace("-", " ").title(), "capacity_warning": False,
            "roles": {"architect": {"name": "Architect", "primary": True, "status": "DRAFT_ONLY"}},
            "workflows": {"design-review": {"title": "Design review", "steps": 2, "guard": None}},
            "categories": ["architecture"], "source_skills": [], "guards": [], "scoped_knowledge": {},
        })
    outputs[stem + ".catalogue.json"] = _json(catalogue)
    outputs[stem + ".catalogue.md"] = b"# Fixture catalogue\n"
    outputs[stem + ".sha256"] = "".join(
        f"{_sha(raw)}  {name}\n" for name, raw in sorted(outputs.items())
    ).encode()
    directory.mkdir()
    for name, raw in outputs.items():
        (directory / name).write_bytes(raw)
    return outputs


@pytest.fixture
def prepared(tmp_path):
    """Return both verified-input fixtures and a fresh public output location."""
    version = "27.01.4"
    work = tmp_path / "work"
    skills = tmp_path / "skills"
    public = tmp_path / "dist"
    public.mkdir()
    for path, target in ((work, "chatgpt-work"), (skills, "standalone-skill")):
        export_fixture(path, version, target, ["architecture", "quality-engineering"])
    return work, skills, public, version


def test_assemble_and_verify_preserve_exact_payloads_and_bind_provenance(prepared):
    """Expose both formats, exact verification files and a complete public index."""
    work, skills, public, version = prepared
    preserved = public / f"jai-chatgpt-lite-{version}.zip"
    preserved.write_bytes(b"Complete fixture")
    names = release.assemble(work, skills, public, version, source_revision=REVISION)
    assert names == release.verify(public, version, source_revision=REVISION)
    assert set(names) == {path.name for path in public.iterdir()} - {preserved.name}
    for path in [*work.iterdir(), *skills.iterdir()]:
        assert (public / path.name).read_bytes() == path.read_bytes()
    record = json.loads((public / f"jai-lite-modular-{version}.release-manifest.json").read_bytes())
    assert record["provenance"]["source_revision"] == REVISION
    assert {row["name"] for row in record["artifacts"]} == set(names) - {
        f"jai-lite-modular-{version}.release-manifest.json",
    }
    page = (public / f"jai-lite-modular-{version}.modules.md").read_text()
    for formats in record["modules"].values():
        assert all(archive in page for archive in formats.values())
    assert preserved.read_bytes() == b"Complete fixture"
    with pytest.raises(ValueError, match="already exist"):
        release.assemble(work, skills, public, version)


@pytest.mark.parametrize("difference", ["source", "module"])
def test_assemble_rejects_disagreement_across_formats_without_writing(prepared, difference):
    """One valid format cannot silently substitute for a complete matched release."""
    work, _, public, version = prepared
    other = public.parent / "other-skills"
    ids = ["architecture", "quality-engineering"] if difference == "source" else ["architecture"]
    revision = "b" * 40 if difference == "source" else REVISION
    export_fixture(other, version, "standalone-skill", ids, revision=revision)
    with pytest.raises(ValueError, match="same modules from one canonical source"):
        release.assemble(work, other, public, version)
    assert not list(public.iterdir())


def test_verify_rejects_missing_tampered_or_extra_assets_and_wrong_revision(prepared):
    """Fail closed across upload, download and source identity boundaries."""
    work, skills, public, version = prepared
    names = release.assemble(work, skills, public, version)
    with pytest.raises(ValueError, match="selected clean source revision"):
        release.verify(public, version, source_revision="b" * 40)

    envelope = public / next(name for name in names if name.endswith(".envelope.json"))
    original = envelope.read_bytes()
    envelope.unlink()
    with pytest.raises(ValueError, match="expected regular release asset"):
        release.verify(public, version)
    envelope.write_bytes(_json({"artifact_digest": "other", "manifest_sha256": "other"}))
    with pytest.raises(ValueError, match="do not agree"):
        release.verify(public, version)
    envelope.write_bytes(original)

    extra = public / f"jai-lite-modular-unlisted-{version}.zip"
    extra.write_bytes(b"Unlisted asset")
    with pytest.raises(ValueError, match="complete modular publication asset set"):
        release.verify(public, version)


def test_cli_lists_the_same_verified_modular_assets(prepared, capsys):
    """Supply the publication shell with checked flat names and no extra output."""
    work, skills, public, version = prepared
    args = ["--directory", str(public), "--release", version, "--source-revision", REVISION]
    assert release.main(["assemble", "--work-dir", str(work), "--standalone-dir", str(skills), *args]) == 0
    assembled = capsys.readouterr().out.splitlines()
    assert release.main(["verify", *args]) == 0
    assert capsys.readouterr().out.splitlines() == assembled
