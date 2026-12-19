# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
# https://www.egothor.org
"""Verify Lite release assembly with a small installer-format export."""

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from zipfile import ZipFile, ZipInfo

import pytest


ROOT = Path(__file__).resolve().parents[1]
VERSION = "26.09.1"
STEM = f"jai-lite-complete-{VERSION}-chatgpt"
ARCHIVE = f"{STEM}.zip"
RELEASE_MANIFEST = f"{STEM}.release-manifest.json"
SCOPE = "8" * 64


def _sha256(data):
    return hashlib.sha256(data).hexdigest()


def _write_json(path, value):
    path.write_text(json.dumps(value), encoding="utf-8")


@pytest.fixture
def export(tmp_path):
    path = tmp_path / "export with spaces"
    path.mkdir()
    members = {"README.md": b"JAI Lite", "plugin.json": b'{"name":"jai-lite"}'}
    archive = path / ARCHIVE
    with ZipFile(archive, "w") as bundle:
        for name, data in members.items():
            bundle.writestr(ZipInfo(name), data)
    manifest = path / f"{STEM}.manifest.json"
    _write_json(manifest, {
        "release": VERSION, "source_revision": "a" * 40, "source_state": "clean", "source_digest": "b" * 64,
        "ir_sha256": "c" * 64, "profile": "A", "host": "chatgpt", "surface": "work",
        "files": [{"path": "README.md", "sha256": _sha256(members["README.md"]), "license": "BSD-4-Clause"}],
        "provider_manifest": {"path": "plugin.json", "sha256": _sha256(members["plugin.json"])},
    })
    envelope = path / f"{STEM}.envelope.json"
    _write_json(envelope, {
        "artifact_digest": _sha256(archive.read_bytes()),
        "manifest_sha256": _sha256(manifest.read_bytes()),
    })
    (path / "SHA256SUMS").write_text(
        "".join(f"{_sha256(member.read_bytes())}  {member.name}\n" for member in (archive, manifest, envelope)),
        encoding="ascii",
    )
    return path


def _files(directory):
    return {path.name: path.read_bytes() for path in directory.iterdir()}


def _assemble(export, *args):
    return subprocess.run(
        [sys.executable, "-B", str(ROOT / "scripts/prepare_lite_release.py"), "--export-dir", str(export), *args],
        text=True, capture_output=True, timeout=30,
    )


def test_assembles_reproducible_versioned_release_metadata(export, tmp_path):
    original = _files(export)
    duplicate = shutil.copytree(export, tmp_path / "duplicate")
    for path in (export, duplicate):
        result = _assemble(path)
        assert result.returncode == 0, result.stderr
    files = _files(export)
    assert files == _files(duplicate)
    assert set(files) == original.keys() | {
        RELEASE_MANIFEST, f"{STEM}.release-notes.md", f"{STEM}.spdx.json", f"{STEM}.sha256",
    }
    assert {name: files[name] for name in original} == original
    manifest = json.loads(files[RELEASE_MANIFEST])
    assert manifest["release"] == VERSION
    assert manifest["scope_sha256"] is None
    assert manifest["signature"] == {"status": "not-required"}
    assert manifest["qualification"] == {"status": "external-evidence-required"}
    assert manifest["target_scope"] == {
        "host": "chatgpt", "surface": "work", "profile": "A", "mode": "markdown-only",
    }
    assert manifest["provenance"]["baseline_revision"] == "a" * 40
    assert manifest["provenance"]["source_state"] == "clean"
    assert manifest["provenance"]["canonical_source_sha256"] == "b" * 64
    assert manifest["provenance"]["ir_sha256"] == "c" * 64
    assert {row["name"]: (row["bytes"], row["sha256"]) for row in manifest["artifacts"]} == {
        name: (len(data), _sha256(data)) for name, data in files.items() if name not in {RELEASE_MANIFEST, "SHA256SUMS"}
    }
    spdx = json.loads(files[f"{STEM}.spdx.json"])
    with ZipFile(export / ARCHIVE) as bundle:
        observed_members = {name: bundle.read(name) for name in bundle.namelist()}
    actual = {
        row["fileName"]: {item["algorithm"]: item["checksumValue"] for item in row["checksums"]}
        for row in spdx["files"]
    }
    assert actual == {
        "./" + path: {"SHA1": hashlib.sha1(data, usedforsecurity=False).hexdigest(), "SHA256": _sha256(data)}
        for path, data in observed_members.items()
    }
    package_inputs = "".join(sorted(digests["SHA1"] for digests in actual.values())).encode("ascii")
    assert spdx["packages"][0]["packageVerificationCode"] == {
        "packageVerificationCodeValue": hashlib.sha1(package_inputs, usedforsecurity=False).hexdigest(),
    }


def test_release_manifest_binds_exact_zip_to_supplied_scope(export):
    zip_sha256 = _sha256((export / ARCHIVE).read_bytes())
    result = _assemble(export, "--qualified-zip-sha256", zip_sha256, "--qualification-scope-sha256", SCOPE)
    assert result.returncode == 0, result.stderr
    manifest = json.loads((export / RELEASE_MANIFEST).read_bytes())
    assert manifest["scope_sha256"] == SCOPE
    assert manifest["qualification"] == {"status": "external-evidence-required"}


@pytest.mark.parametrize(("args", "message"), [
    (["--qualification-scope-sha256", SCOPE], "together"),
    (["--qualified-zip-sha256", "9" * 64], "together"),
    (["--qualified-zip-sha256", "not-a-sha", "--qualification-scope-sha256", SCOPE], "SHA-256"),
    (["--qualified-zip-sha256", "9" * 64, "--qualification-scope-sha256", SCOPE], "does not match"),
])
def test_rejects_unpaired_or_mismatched_qualification_binding(export, args, message):
    original = _files(export)
    result = _assemble(export, *args)
    assert result.returncode != 0
    assert message in result.stderr
    assert _files(export) == original


def test_rejects_export_with_modified_checksum_file(export):
    checksum = export / "SHA256SUMS"
    checksum.write_bytes(checksum.read_bytes().replace(b"  ", b" ", 1))
    original = _files(export)
    result = _assemble(export)
    assert result.returncode != 0
    assert "SHA256SUMS" in result.stderr
    assert _files(export) == original


def test_rejects_export_with_preexisting_release_metadata(export):
    (export / RELEASE_MANIFEST).write_bytes(b"existing release manifest")
    original = _files(export)
    result = _assemble(export)
    assert result.returncode != 0
    assert _files(export) == original


def test_release_verifier_accepts_only_matching_versioned_assets(export):
    assert _assemble(export).returncode == 0
    (export / "SHA256SUMS").unlink()
    command = [sys.executable, "-B", str(ROOT / "scripts/prepare_lite_release.py"),
               "--verify", str(export / RELEASE_MANIFEST), "--source-revision"]
    wrong_revision = subprocess.run([*command, "b" * 40], capture_output=True, text=True, timeout=30)
    assert wrong_revision.returncode == 1
    command.append("a" * 40)
    result = subprocess.run(command, capture_output=True, text=True, timeout=30)
    assert result.returncode == 0, result.stderr
    (export / f"{STEM}.spdx.json").write_text("{}")
    result = subprocess.run(command, capture_output=True, text=True, timeout=30)
    assert result.returncode == 1
    assert "release asset differs from manifest" in result.stderr


def test_legacy_export_metadata_remains_readable_without_renaming_bytes(export):
    original = _files(export)
    legacy_stem = f"jai-chatgpt-lite-{VERSION}"
    legacy_names = []
    for suffix in ("zip", "manifest.json", "envelope.json"):
        legacy_path = export / f"{legacy_stem}.{suffix}"
        (export / f"{STEM}.{suffix}").rename(legacy_path)
        legacy_names.append(legacy_path)
        assert legacy_path.read_bytes() == original[f"{STEM}.{suffix}"]
    (export / "SHA256SUMS").write_text(
        "".join(f"{_sha256(path.read_bytes())}  {path.name}\n" for path in legacy_names), encoding="ascii",
    )
    assert _assemble(export).returncode == 0
    result = subprocess.run(
        [sys.executable, "-B", str(ROOT / "scripts/prepare_lite_release.py"),
         "--verify", str(export / f"{legacy_stem}.release-manifest.json"), "--source-revision", "a" * 40],
        capture_output=True, text=True, timeout=30,
    )
    assert result.returncode == 0, result.stderr
    assert all(path.read_bytes() == original[f"{STEM}.{suffix}"]
               for path, suffix in zip(legacy_names, ("zip", "manifest.json", "envelope.json"), strict=True))
    spdx = json.loads((export / f"{legacy_stem}.spdx.json").read_bytes())
    assert spdx["packages"][0]["packageFileName"] == f"{legacy_stem}.zip"


def test_release_assembly_rejects_mixed_legacy_and_current_names(export):
    (export / f"jai-chatgpt-lite-{VERSION}.zip").write_bytes((export / ARCHIVE).read_bytes())
    original = _files(export)
    result = _assemble(export)
    assert result.returncode != 0
    assert "expected one versioned Lite ZIP" in result.stderr
    assert _files(export) == original
