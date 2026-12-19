# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Verify offline installer integration for ChatGPT Work MCP distributions."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from zipfile import ZipFile

import pytest

from test_installer import ROOT, installer
from test_installer_lite import installer_command


pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="B-read export requires POSIX file access")
EXPORT = "--export-chatgpt-mcp-read-only"
REMOVE = "--remove-chatgpt-mcp-read-only-export"
DEFAULT = Path("house/exports/chatgpt-mcp-b-read")
WORKFLOW_EXPORT = "--export-chatgpt-persistent-workflow-management"
WORKFLOW_REMOVE = "--remove-chatgpt-persistent-workflow-management-export"
WORKFLOW_DEFAULT = Path("house/exports/chatgpt-persistent-workflow-management")


@pytest.fixture
def offline_cli(tmp_path):
    support = tmp_path / "audit"
    support.mkdir()
    (support / "sitecustomize.py").write_text(
        'import sys\n'
        'def enforce(event, args):\n'
        '    if (event.startswith("socket.") or event in {"os.system", "os.exec", "os.posix_spawn", "webbrowser.open"}\n'
        '            or (event == "subprocess.Popen" and args[0] != "git")):\n'
        '        raise AssertionError(f"Unexpected operation during local export: {event}")\n'
        'sys.addaudithook(enforce)\n'
        'print("Offline audit active", file=sys.stderr)\n',
        encoding="utf-8",
    )
    env = {
        **os.environ,
        "PYTHONPATH": str(support),
        "HOME": str(tmp_path / "home"),
        "AI_IT_HOME": str(tmp_path / "ai"),
        "AI_IT_HOUSE": str(tmp_path / "house"),
        "CLAUDE_HOME": str(tmp_path / "claude"),
        "CODEX_HOME": str(tmp_path / "codex"),
        "JAI_PYTHON": sys.executable,
    }
    for name in ("OPENAI_API_KEY", "JAI_TUNNEL_ID", "PYTHONDONTWRITEBYTECODE"):
        env.pop(name, None)

    def invoke(script, *args, source=ROOT):
        result = subprocess.run(
            ["sh", str(source / script), *map(str, args)],
            cwd=tmp_path, env=env, capture_output=True, text=True, timeout=120,
        )
        assert "Offline audit active" in result.stderr
        return result

    return invoke


def _contents(directory):
    return {path.name: path.read_bytes() for path in directory.iterdir()}


@pytest.mark.skipif(sys.platform != "linux", reason="Governed preview export requires Linux")
def test_governed_preview_exports_and_uninstalls_offline(tmp_path, offline_cli):
    destination = tmp_path / "governed-preview"
    export = "--export-jai-governed-workflow-execution-preview"
    remove = "--remove-jai-governed-workflow-execution-preview-export"
    preview = offline_cli("install.sh", export, destination, "--dry-run")
    assert preview.returncode == 0, preview.stderr
    assert "offline preview" in preview.stdout.lower()
    assert not destination.exists()

    exported = offline_cli("install.sh", export, destination)
    assert exported.returncode == 0, exported.stderr
    assert "cannot be bound or activated" in exported.stdout
    assert json.loads((destination / "manifest.json").read_bytes())["status"] == "PREVIEW"
    assert (destination / "jai-governed-workflow-execution-26.12.4-preview-chatgpt.zip").is_file()

    removal = offline_cli("uninstall.sh", remove, destination)
    assert removal.returncode == 0, removal.stderr
    assert not destination.exists() or not list(destination.iterdir())


def test_governed_preview_option_preserves_existing_modular_prefixes(tmp_path, monkeypatch):
    from test_uninstaller import uninstaller

    def export_modular(pkg, path, *, dry_run, **kwargs):
        assert (pkg, path, dry_run) == (ROOT, tmp_path, True)
        return 0

    def remove_modular(path, *, dry_run, profile):
        assert (path, dry_run, profile) == (tmp_path, True, uninstaller._MODULAR_PROFILE)
        return 0

    monkeypatch.setattr(installer, "_export_lite_modular", export_modular)
    monkeypatch.setattr(sys, "argv", ["install.sh", "--export-jai-", str(tmp_path), "--dry-run"])
    assert installer.main() == 0
    monkeypatch.setattr(uninstaller, "_remove_portable_export", remove_modular)
    monkeypatch.setattr(sys, "argv", ["uninstall.sh", "--remove-jai-", str(tmp_path), "--dry-run"])
    assert uninstaller.main() == 0


def test_export_matches_canonical_distribution_and_works_from_universal_source(tmp_path, offline_cli):
    from release_bundle import build

    checkout_dir = tmp_path / "explicit export"
    result = offline_cli("install.sh", EXPORT, checkout_dir.name)
    assert result.returncode == 0, result.stderr
    files = _contents(checkout_dir)
    version = (ROOT / "VERSION").read_text().strip()
    name = f"jai-read-only-mcp-{version}-chatgpt.zip"
    assert files.keys() == {name, "manifest.json", "envelope.json", "sbom.cdx.json", "SHA256SUMS"}
    assert all(str(checkout_dir / item) in result.stdout for item in files)
    assert "Read-only" in result.stdout
    assert files["SHA256SUMS"].decode("ascii").splitlines() == [
        f"{hashlib.sha256(files[item]).hexdigest()}  {item}" for item in sorted(files.keys() - {"SHA256SUMS"})
    ]
    manifest = json.loads(files["manifest.json"])
    assert (manifest["host"], manifest["surface"], manifest["profile"]) == ("chatgpt", "work", "B-read")
    assert manifest["qualification"] == "UNQUALIFIED"
    with ZipFile(checkout_dir / name) as archive:
        assert archive.testzip() is None
        assert ".app.json" not in archive.namelist()
        provider = json.loads(archive.read("plugin.json"))
        assert provider["extensions"]["com.openai"]["interface"]["displayName"] == "JAI with read-only access"
        assert json.loads(archive.read("skills/jai-b-read/references/capabilities.json"))["connection"] == "unbound"

    verification = subprocess.run(
        [sys.executable, "-B", "-P", "-m", "mcp_package", "--root", str(ROOT),
         "verify", "--distribution", str(checkout_dir)],
        env={
            **os.environ,
            "PYTHONPATH": os.pathsep.join(map(str, (ROOT / ".ai/setup/web", ROOT / ".ai/runtime/tools"))),
        },
        capture_output=True, text=True, timeout=120,
    )
    assert verification.returncode == 0, verification.stderr

    unzip = shutil.which("unzip")
    if not unzip:
        pytest.skip("Universal source export qualification requires unzip to preserve executable modes")
    archive_path = build(ROOT, tmp_path / "dist")["archive"]
    extraction = tmp_path / "source"
    subprocess.run([unzip, "-q", archive_path, "-d", str(extraction)], check=True)
    source, = extraction.iterdir()
    assert not (source / ".git").exists()
    result = offline_cli("install.sh", "--export-chatgpt-mcp-b-read", source=source)
    assert result.returncode == 0, result.stderr
    assert _contents(tmp_path / DEFAULT) == files


@pytest.mark.parametrize(("explicit", "selector"), [
    (False, EXPORT),
    (True, "--export-chatgpt-mcp-b-rea"),
    (True, "--export-chatgpt-mcp-"),
])
def test_export_dry_run_is_offline_and_creates_no_files(tmp_path, offline_cli, explicit, selector):
    destination = tmp_path / ("export" if explicit else DEFAULT)
    args = [destination] if explicit else []
    result = offline_cli("install.sh", selector, *args, "--dry-run")
    assert result.returncode == 0, result.stderr
    assert "Dry run" in result.stdout
    assert str(destination / "SHA256SUMS") in result.stdout
    assert {path.relative_to(tmp_path).as_posix() for path in tmp_path.rglob("*")} == {
        "audit", "audit/sitecustomize.py",
    }


@pytest.mark.parametrize("flags", [
    ["--force"], ["--codex-only"], ["--export-chatgpt-lite"], ["--export-chatgpt-mcp-b0"],
])
def test_export_rejects_mixed_and_unsupported_modes(installer_command, tmp_path, flags):
    result = installer_command(EXPORT, tmp_path / "export", *flags)
    assert result.returncode == 2, result.stderr
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("legacy_selector", ["--e", "--export-chatgpt"])
def test_legacy_lite_prefix_dispatches_to_lite(tmp_path, monkeypatch, legacy_selector):
    destination = tmp_path / "lite"
    monkeypatch.setattr(sys, "argv", ["install.sh", f"{legacy_selector}={destination}", "--dry-run"])

    def export_lite(pkg, path, *, dry_run):
        assert (pkg, path, dry_run) == (ROOT, destination, True)
        return 0

    monkeypatch.setattr(installer, "_export_chatgpt_lite", export_lite)
    assert installer.main() == 0


def test_export_preserves_occupied_destination_and_rejects_escaped_default(installer_command, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "notes").write_bytes(b"keep")
    occupied = tmp_path / "occupied"
    occupied.symlink_to(outside, target_is_directory=True)
    assert installer_command(EXPORT, occupied).returncode == 2
    assert occupied.is_symlink()
    house = tmp_path / "house"
    house.mkdir()
    (house / "exports").symlink_to(outside, target_is_directory=True)
    assert installer_command(EXPORT).returncode != 0
    assert installer_command(EXPORT, tmp_path / "missing" / "export").returncode == 1
    assert _contents(outside) == {"notes": b"keep"}


@pytest.mark.parametrize("failure", ["write", "checksum"])
def test_export_failure_rolls_back_default_destination(tmp_path, monkeypatch, capsys, failure):
    house = tmp_path / "house"
    monkeypatch.setenv("AI_IT_HOUSE", str(house))
    monkeypatch.setattr(sys, "argv", ["install.sh", EXPORT])
    write = installer.atomic_write

    def write_sidecar(path, data):
        if path.name == "manifest.json" and failure == "write":
            raise OSError("injected write failure")
        write(path, b"wrong bytes" if path.name == "manifest.json" else data)

    monkeypatch.setattr(installer, "atomic_write", write_sidecar)
    assert installer.main() == 1
    error = capsys.readouterr().err
    assert ("injected write failure" if failure == "write" else "Checksum verification failed") in error
    assert list(tmp_path.iterdir()) == []


def test_cleanup_handles_only_owned_files_after_preview(tmp_path, offline_cli):
    house = tmp_path / "house"
    lite = house / "exports/chatgpt-lite"
    lite.mkdir(parents=True)
    lite_state = lite / "SHA256SUMS"
    native_state = house / "install-state.json"
    lite_state.write_bytes(b"prior Lite state")
    native_state.write_bytes(b"prior native state")
    result = offline_cli("install.sh", EXPORT)
    assert result.returncode == 0, result.stderr
    destination = tmp_path / DEFAULT
    baseline = _contents(destination)
    version = (ROOT / "VERSION").read_text().strip()
    assert set(baseline) == {f"jai-read-only-mcp-{version}-chatgpt.zip", "manifest.json", "envelope.json",
                             "sbom.cdx.json", "SHA256SUMS"}
    result = offline_cli("uninstall.sh", "--remove-chatgpt-mcp-b-read-export", destination, "--dry-run")
    assert result.returncode == 0, result.stderr
    assert _contents(destination) == baseline
    assert offline_cli("uninstall.sh", "--remove-chatgpt-mcp-", destination, "--dry-run").returncode == 0
    assert _contents(destination) == baseline
    lite_cleanup = offline_cli("uninstall.sh", "--remove-chatgpt", destination)
    assert lite_cleanup.returncode == 1
    assert "Lite export cleanup" in lite_cleanup.stderr
    assert _contents(destination) == baseline

    checksums = destination / "SHA256SUMS"
    checksums.write_bytes(baseline["SHA256SUMS"].replace(b"manifest.json", b"../manifest.json"))
    assert offline_cli("uninstall.sh", REMOVE, destination).returncode == 1
    assert _contents(destination).keys() == baseline.keys()
    checksums.write_bytes(baseline["SHA256SUMS"])

    modified = destination / "manifest.json"
    modified.write_bytes(b"user edits")
    missing = destination / "envelope.json"
    missing.unlink()
    missing.symlink_to(native_state)
    extra = destination / "notes.txt"
    extra.write_bytes(b"retained")
    assert offline_cli("uninstall.sh", REMOVE, destination).returncode == 0
    assert set(destination.iterdir()) == {checksums, extra, missing, modified}
    assert missing.is_symlink()
    assert modified.read_bytes() == b"user edits"
    assert extra.read_bytes() == b"retained"
    assert native_state.read_bytes() == b"prior native state"
    assert lite_state.read_bytes() == b"prior Lite state"

    modified.write_bytes(baseline[modified.name])
    missing.unlink()
    extra.unlink()
    assert offline_cli("uninstall.sh", REMOVE, destination).returncode == 0
    assert not destination.exists()


def test_workflow_export_matches_canonical_distribution(tmp_path, offline_cli):
    preview = offline_cli("install.sh", WORKFLOW_EXPORT, "--dry-run")
    assert preview.returncode == 0, preview.stderr
    destination = tmp_path / WORKFLOW_DEFAULT
    assert str(destination / "SHA256SUMS") in preview.stdout
    assert not (tmp_path / "house").exists()

    read_only = tmp_path / DEFAULT
    read_only.mkdir(parents=True)
    existing = read_only / "SHA256SUMS"
    existing.write_bytes(b"prior read-only export")
    result = offline_cli("install.sh", WORKFLOW_EXPORT)
    assert result.returncode == 0, result.stderr
    assert "Checksum verification passed" in result.stdout
    files = _contents(destination)
    version = (ROOT / "VERSION").read_text().strip()
    name = f"jai-persistent-workflow-management-{version}-chatgpt.zip"
    assert files.keys() == {name, "manifest.json", "envelope.json", "sbom.cdx.json", "SHA256SUMS"}
    assert files["SHA256SUMS"].decode("ascii").splitlines() == [
        f"{hashlib.sha256(files[item]).hexdigest()}  {item}" for item in sorted(files.keys() - {"SHA256SUMS"})
    ]
    assert json.loads(files["manifest.json"])["profile"] == "B0"
    verification = subprocess.run(
        [sys.executable, "-B", "-P", "-m", "mcp_package", "--root", str(ROOT),
         "--product", "persistent-workflow-management", "verify", "--distribution", str(destination)],
        env={
            **os.environ,
            "PYTHONPATH": os.pathsep.join(map(str, (ROOT / ".ai/setup/web", ROOT / ".ai/runtime/tools"))),
        },
        capture_output=True, text=True, timeout=120,
    )
    assert verification.returncode == 0, verification.stderr

    assert offline_cli("install.sh", WORKFLOW_EXPORT).returncode == 2
    assert offline_cli("uninstall.sh", REMOVE, destination).returncode == 1
    assert offline_cli("uninstall.sh", WORKFLOW_REMOVE, destination, "--dry-run").returncode == 0
    assert _contents(destination) == files
    assert offline_cli("uninstall.sh", WORKFLOW_REMOVE, destination).returncode == 0
    assert not destination.exists()
    assert existing.read_bytes() == b"prior read-only export"


def test_workflow_export_rolls_back_on_checksum_mismatch(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("AI_IT_HOUSE", str(tmp_path / "house"))
    monkeypatch.setattr(sys, "argv", ["install.sh", WORKFLOW_EXPORT])
    write = installer.atomic_write

    def write_sidecar(path, data):
        write(path, b"wrong bytes" if path.name == "manifest.json" else data)

    monkeypatch.setattr(installer, "atomic_write", write_sidecar)
    assert installer.main() == 1
    assert "Checksum verification failed for manifest.json" in capsys.readouterr().err
    assert not list(tmp_path.iterdir())


def test_governed_candidate_common_export_and_removal(tmp_path, offline_cli):
    destination = tmp_path / "governed-candidate"
    export = "--export-jai-governed-workflow-execution"
    remove = "--remove-jai-governed-workflow-execution-export"
    dry = offline_cli("install.sh", export, destination, "--dry-run")
    assert dry.returncode == 0, dry.stderr
    assert not destination.exists()
    result = offline_cli("install.sh", export, destination)
    assert result.returncode == 0, result.stderr
    manifest = json.loads((destination / "manifest.json").read_bytes())
    assert manifest["status"] == "PRODUCTION_CANDIDATE" and manifest["qualification"] == "UNQUALIFIED"
    version = (ROOT / "VERSION").read_text().strip()
    assert (destination / f"jai-governed-workflow-execution-{version}-chatgpt.zip").is_file()
    assert "cannot activate" in result.stdout
    removal = offline_cli("uninstall.sh", remove, destination)
    assert removal.returncode == 0, removal.stderr
    assert not destination.exists() or not list(destination.iterdir())
