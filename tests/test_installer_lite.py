# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
# https://www.egothor.org
"""Verify the installer boundary for the private Work Lite distribution."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from types import SimpleNamespace
from zipfile import ZipFile

import pytest

from test_installer import ROOT, installer


@pytest.fixture
def installer_command(tmp_path):
    command = [str(ROOT / "install.sh")]
    if sys.platform == "win32":
        bash = shutil.which("bash")
        if not bash:
            pytest.skip("install.sh test requires Bash on Windows")
        command.insert(0, bash)
    env = {
        **os.environ,
        "HOME": str(tmp_path / "home"),
        "USERPROFILE": str(tmp_path / "home"),
        "AI_IT_HOME": str(tmp_path / "ai"),
        "AI_IT_HOUSE": str(tmp_path / "house"),
        "CLAUDE_HOME": str(tmp_path / "claude"),
        "CODEX_HOME": str(tmp_path / "codex"),
        "JAI_PYTHON": sys.executable,
    }
    env.pop("PYTHONDONTWRITEBYTECODE", None)

    def invoke(*args, homes=None):
        configured = env.copy()
        if homes is not None:
            for name in ("AI_IT_HOME", "AI_IT_HOUSE"):
                configured.pop(name)
            configured.update(homes)
        return subprocess.run(
            [*command, *map(str, args)],
            cwd=tmp_path, env=configured, capture_output=True, text=True, timeout=120,
        )

    return invoke


@pytest.mark.skipif(sys.platform == "win32", reason="Lite production secure source reader requires POSIX dir_fd")
def test_installer_exports_work_lite_with_exact_sidecars(installer_command, tmp_path):
    destination = tmp_path / "export with spaces"
    result = installer_command("--export-chatgpt-lite", destination.name)
    assert result.returncode == 0, result.stderr
    version = (ROOT / "VERSION").read_text().strip()
    stem = f"jai-lite-complete-{version}-chatgpt"
    archive, manifest, envelope = (
        destination / f"{stem}.{suffix}" for suffix in ("zip", "manifest.json", "envelope.json")
    )
    checksums = destination / "SHA256SUMS"
    assert set(destination.iterdir()) == {archive, manifest, envelope, checksums}
    for path in destination.iterdir():
        assert str(path) in result.stdout
    assert f"ChatGPT Work Lite {version}" in result.stdout
    assert "Export complete." in result.stdout
    assert "upload the ZIP as a private plugin" in result.stdout
    expected_checksums = {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in (archive, manifest, envelope)
    }
    assert checksums.read_text() == "".join(
        f"{digest}  {name}\n" for name, digest in expected_checksums.items()
    )
    proof = json.loads(envelope.read_bytes())
    assert proof["artifact_digest"] == expected_checksums[archive.name]
    assert proof["manifest_sha256"] == expected_checksums[manifest.name]
    metadata = json.loads(manifest.read_bytes())
    assert (metadata["host"], metadata["surface"], metadata["profile"]) == ("chatgpt", "work", "A")
    assert metadata["qualification"] == "UNQUALIFIED"
    assert metadata["release"] == version
    with ZipFile(archive) as plugin:
        assert json.loads(plugin.read("plugin.json"))["version"] == version
        assert "skills/jai-lite/SKILL.md" in plugin.namelist()
        assert set(plugin.namelist()) == {
            metadata["provider_manifest"]["path"], *(row["path"] for row in metadata["files"]),
        }
    assert set(tmp_path.iterdir()) == {destination}

    verification = subprocess.run(
        [sys.executable, "-B", str(ROOT / ".ai/setup/web/lite_package.py"), "--root", str(ROOT),
         "verify", "--archive", str(archive), "--manifest", str(manifest), "--envelope", str(envelope)],
        capture_output=True, text=True, timeout=120,
    )
    assert verification.returncode == 0, verification.stderr


@pytest.mark.skipif(sys.platform == "win32", reason="Lite production secure source reader requires POSIX dir_fd")
@pytest.mark.parametrize(("homes", "house"), [
    ({}, "home/.ai/it-role-house"),
    ({"AI_IT_HOME": "~/custom ai"}, "home/custom ai/it-role-house"),
    ({"AI_IT_HOME": "unused ai", "AI_IT_HOUSE": "custom house"}, "custom house"),
])
def test_installer_lite_defaults_to_resolved_installation_house(installer_command, tmp_path, homes, house):
    result = installer_command("--export-chatgpt-lite", homes=homes)
    assert result.returncode == 0, result.stderr
    destination = tmp_path / house / "exports/chatgpt-lite"
    archive = destination / f"jai-lite-complete-{(ROOT / 'VERSION').read_text().strip()}-chatgpt.zip"
    assert archive.is_file()
    assert f"ZIP: {archive}" in result.stdout
    assert "Export complete." in result.stdout
    assert not (tmp_path / "unused ai").exists()
    for path in ("claude", "codex", f"{house}/install-state.json"):
        assert not (tmp_path / path).exists()


@pytest.mark.skipif(sys.platform == "win32", reason="Lite production secure source reader requires POSIX dir_fd")
@pytest.mark.parametrize("explicit", [False, True])
def test_installer_lite_dry_run_writes_no_outputs(installer_command, tmp_path, explicit):
    destination = tmp_path / ("export" if explicit else "house/exports/chatgpt-lite")
    args = [destination] if explicit else []
    result = installer_command("--export-chatgpt-lite", *args, "--dry-run")
    assert result.returncode == 0, result.stderr
    assert "package built and validated" in result.stdout
    assert str(destination / "SHA256SUMS") in result.stdout
    assert "Checksum verification passed" not in result.stdout
    assert "private plugin" not in result.stdout
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("explicit", [False, True])
def test_installer_lite_conflict_preserves_existing_export(installer_command, tmp_path, explicit):
    destination = tmp_path / ("export" if explicit else "house/exports/chatgpt-lite")
    destination.mkdir(parents=True)
    existing = destination / "SHA256SUMS"
    existing.write_bytes(b"previous export")
    args = [destination] if explicit else []
    result = installer_command("--export-chatgpt-lite", *args)
    assert result.returncode == 2
    assert "Lite export conflict" in result.stderr
    assert list(destination.iterdir()) == [existing]
    assert existing.read_bytes() == b"previous export"


@pytest.mark.skipif(sys.platform == "win32", reason="Lite production secure source reader requires POSIX dir_fd")
def test_default_lite_export_supports_existing_checksum_cleanup(installer_command, tmp_path):
    result = installer_command("--export-chatgpt-lite")
    assert result.returncode == 0, result.stderr
    destination = tmp_path / "house/exports/chatgpt-lite"
    command = [sys.executable, str(ROOT / ".ai/setup/uninstaller.py"), "--remove-chatgpt-lite-export", str(destination)]
    preview = subprocess.run([*command, "--dry-run"], capture_output=True, text=True, timeout=30)
    assert preview.returncode == 0, preview.stderr
    assert len(list(destination.iterdir())) == 4
    cleanup = subprocess.run(command, capture_output=True, text=True, timeout=30)
    assert cleanup.returncode == 0, cleanup.stderr
    assert not destination.exists()


def test_installer_lite_reports_missing_parent(installer_command, tmp_path):
    result = installer_command("--export-chatgpt-lite", tmp_path / "missing" / "export")
    assert result.returncode == 1
    assert "Lite export failed" in result.stderr
    assert list(tmp_path.iterdir()) == []


def test_installer_lite_help_describes_default_and_explicit_destination(installer_command):
    result = installer_command("--help")
    assert result.returncode == 0, result.stderr
    assert "--export-chatgpt-lite [DIRECTORY]" in result.stdout
    assert "AI_IT_HOUSE/exports/chatgpt-lite" in result.stdout


@pytest.mark.parametrize("selector", ["--export-chatgpt-lite", "--export-chatgpt-lit", "--export-jai-lite-modular"])
def test_shell_lite_mode_avoids_bytecode_writes(tmp_path, selector):
    bash = shutil.which("bash")
    if not bash:
        pytest.skip("install.sh wrapper requires Bash")
    interpreter = tmp_path / "python probe"
    interpreter.write_text('#!/bin/sh\nprintf "%s\\n" "$PYTHONDONTWRITEBYTECODE" "$@"\n')
    interpreter.chmod(0o700)
    env = {**os.environ, "JAI_PYTHON": str(interpreter)}
    env.pop("PYTHONDONTWRITEBYTECODE", None)
    option = f"{selector}=out/preview"
    result = subprocess.run([bash, str(ROOT / "install.sh"), option, "--dry-run"], env=env,
                            capture_output=True, text=True, check=True, timeout=30)
    assert result.stdout.splitlines() == ["1", str(ROOT / ".ai/setup/installer.py"), option, "--dry-run"]


@pytest.mark.parametrize("flags", [
    ["--codex-only"], ["--claude-only"], ["--force"], ["--model-config", "models.json"],
    ["--export-profile", "B1"],
])
def test_installer_lite_rejects_native_and_unsupported_options(installer_command, tmp_path, flags):
    result = installer_command("--export-chatgpt-lite", tmp_path / "export", *flags)
    assert result.returncode == 2
    assert "error:" in result.stderr
    assert list(tmp_path.iterdir()) == []


def test_installer_lite_rolls_back_after_write_failure(tmp_path, monkeypatch, capsys):
    destination = tmp_path / "export"
    package = SimpleNamespace(archive=b"zip", manifest=b'{"release":"26.12.0"}', envelope=b"envelope")
    monkeypatch.setitem(sys.modules, "lite_package", SimpleNamespace(build_lite=lambda _: package))
    write = installer.atomic_write

    def fail_second(path, data):
        if path.name.endswith(".manifest.json"):
            assert tuple(path.parent.iterdir()) == (path.parent / "jai-lite-complete-26.12.0-chatgpt.zip",)
            assert not destination.exists()
            raise OSError("injected write failure")
        write(path, data)

    monkeypatch.setattr(installer, "atomic_write", fail_second)
    assert installer._export_chatgpt_lite(ROOT, destination, dry_run=False) == 1
    assert "injected write failure" in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == []


def test_installer_lite_exports_without_rereading_staged_checksums(tmp_path, monkeypatch):
    house = tmp_path / "new home" / "house"
    destination = house / "exports/chatgpt-lite"
    package = SimpleNamespace(archive=b"zip", manifest=b'{"release":"26.12.0"}', envelope=b"envelope")
    monkeypatch.setitem(sys.modules, "lite_package", SimpleNamespace(build_lite=lambda _: package))

    def reject_readback(path):
        pytest.fail(f"Lite export tried to hash staged output {path.name}")

    monkeypatch.setattr(installer, "sha_file", reject_readback)
    assert installer._export_chatgpt_lite(ROOT, destination, dry_run=False, default_house=house) == 0
    stem = "jai-lite-complete-26.12.0-chatgpt"
    expected = {stem + ".zip": package.archive, stem + ".manifest.json": package.manifest,
                stem + ".envelope.json": package.envelope}
    assert {name: (destination / name).read_bytes() for name in expected} == expected
    assert (destination / "SHA256SUMS").read_text() == "".join(
        f"{hashlib.sha256(data).hexdigest()}  {name}\n" for name, data in expected.items()
    )

@pytest.mark.skipif(sys.platform == "win32", reason="archive export requires POSIX file access")
def test_universal_archive_preserves_exact_checkout_lite_export(tmp_path):
    """The shipped installer must rebuild the same archive and provenance without Git."""
    from release_bundle import build
    from test_web_lite_package import lite_package

    outputs = build(ROOT, tmp_path / "dist")
    with ZipFile(outputs["archive"]) as archive:
        members = {name.split("/", 1)[1] for name in archive.namelist()}
    assert ".ai/setup/source-identity.json" in members
    assert not any(name.split("/")[0] in {"INBOX", "out", "build"} for name in members)
    assert not any(name.startswith(("tests/fixtures/", ".ai/setup/web/fixtures/"))
                   for name in members)
    assert not any(name in members for name in (".codex/config.toml", "AGENTS.md", "SBOM.spdx.json"))
    extraction = tmp_path / "extracted"
    extract = shutil.which("unzip")
    if not extract:
        pytest.skip("archive installation test requires unzip to preserve executable modes")
    subprocess.run([extract, "-q", outputs["archive"], "-d", str(extraction)], check=True)
    source, = extraction.iterdir()
    assert not (source / ".git").exists()
    license_check = subprocess.run(
        [sys.executable, "-B", str(source / ".ai/runtime/tools/license_check.py"), str(source)],
        capture_output=True, text=True, timeout=60,
    )
    assert license_check.returncode == 0, license_check.stdout + license_check.stderr
    env = {**os.environ, "AI_IT_HOUSE": str(tmp_path / "house"),
           "CODEX_HOME": str(tmp_path / "codex"), "CLAUDE_HOME": str(tmp_path / "claude"),
           "JAI_PYTHON": sys.executable, "PYTHONDONTWRITEBYTECODE": "1"}

    def invoke(script, *args):
        command = [str(source / script), *map(str, args)]
        if script == "uninstall.sh":
            command.insert(0, "sh")
        return subprocess.run(command, cwd=source, env=env,
                              capture_output=True, text=True, timeout=180)

    for args in (("--dry-run",), (), ()):
        result = invoke("install.sh", *args)
        assert result.returncode == 0, result.stdout + result.stderr
    explicit = tmp_path / "explicit"
    assert invoke("install.sh", "--export-chatgpt-lite", explicit, "--dry-run").returncode == 0
    assert not explicit.exists()
    result = invoke("install.sh", "--export-chatgpt-lite")
    assert result.returncode == 0, result.stdout + result.stderr
    default = tmp_path / "house/exports/chatgpt-lite"
    result = invoke("install.sh", "--export-chatgpt-lite", explicit)
    assert result.returncode == 0, result.stdout + result.stderr
    expected = lite_package.build_lite(ROOT)
    for directory in (default, explicit):
        stem = f"jai-lite-complete-{(ROOT / 'VERSION').read_text().strip()}-chatgpt"
        assert (directory / f"{stem}.zip").read_bytes() == expected.archive
        assert (directory / f"{stem}.manifest.json").read_bytes() == expected.manifest
        assert (directory / f"{stem}.envelope.json").read_bytes() == expected.envelope
    assert invoke("install.sh", "--export-chatgpt-lite", explicit).returncode == 2
    assert invoke("uninstall.sh", "--remove-chatgpt-lite-export", explicit, "--dry-run").returncode == 0
    assert explicit.is_dir()
    assert invoke("uninstall.sh", "--remove-chatgpt-lite-export", explicit).returncode == 0
    assert not explicit.exists()

    identity = source / ".ai/setup/source-identity.json"
    original_identity = identity.read_bytes()
    provenance = json.loads(original_identity)
    provenance["package"]["source_sha256"] = "0" * 64
    identity.write_text(json.dumps(provenance), encoding="utf-8")
    result = invoke("install.sh", "--export-chatgpt-lite", explicit)
    assert result.returncode == 1
    assert "archive source identity does not match the canonical inputs" in result.stderr
    assert not explicit.exists()

    identity.write_bytes(original_identity)
    generator = source / ".ai/setup/web/lite_package.py"
    generator.write_bytes(generator.read_bytes() + b"\n# Changed build input.\n")
    result = invoke("install.sh", "--export-chatgpt-lite", explicit)
    assert result.returncode == 1
    assert "archive source identity does not match the build input" in result.stderr
    assert not explicit.exists()
