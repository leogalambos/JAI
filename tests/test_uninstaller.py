# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
# https://www.egothor.org
"""Verify manifest-based cleanup and native uninstall helpers."""

import hashlib
import importlib.util
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
ENTRY = ROOT / ".ai/setup/uninstaller.py"
spec = importlib.util.spec_from_file_location("tested_uninstaller", ENTRY)
uninstaller = importlib.util.module_from_spec(spec)
spec.loader.exec_module(uninstaller)


@pytest.fixture
def lite_export(tmp_path):
    directory = tmp_path / "export"
    directory.mkdir()
    rows = []
    for suffix in ("zip", "manifest.json", "envelope.json"):
        path = directory / f"jai-chatgpt-lite-26.12.0.{suffix}"
        payload = suffix.encode()
        path.write_bytes(payload)
        rows.append(f"{hashlib.sha256(payload).hexdigest()}  {path.name}\n")
    (directory / "SHA256SUMS").write_text("".join(rows))
    return directory


def invoke(monkeypatch, directory, *flags):
    monkeypatch.setattr(sys, "argv", [str(ENTRY), "--remove-chatgpt-lite-export", str(directory), *flags])
    return uninstaller.main()


def test_cleanup_removes_export_after_dry_run(lite_export, monkeypatch):
    before = {path.name: path.read_bytes() for path in lite_export.iterdir()}
    assert invoke(monkeypatch, lite_export, "--dry-run") == 0
    assert {path.name: path.read_bytes() for path in lite_export.iterdir()} == before
    assert invoke(monkeypatch, lite_export) == 0
    assert not lite_export.exists()


def test_cleanup_preserves_modified_and_unowned_files(lite_export, monkeypatch):
    modified = lite_export / "jai-chatgpt-lite-26.12.0.zip"
    extra = lite_export / "notes.txt"
    modified.write_bytes(b"edited")
    extra.write_bytes(b"private notes")
    assert invoke(monkeypatch, lite_export) == 0
    assert set(lite_export.iterdir()) == {modified, extra, lite_export / "SHA256SUMS"}
    assert modified.read_bytes() == b"edited"
    assert extra.read_bytes() == b"private notes"


def test_cleanup_rejects_malformed_checksum_manifest(lite_export, monkeypatch):
    checksums = lite_export / "SHA256SUMS"
    checksums.write_text(checksums.read_text().replace("jai-chatgpt-lite-26.12.0.zip", "../other.zip"))
    assert invoke(monkeypatch, lite_export) == 1
    assert len(list(lite_export.iterdir())) == 4


def test_native_uninstall_file_helpers(tmp_path):
    path = tmp_path / "settings.json"
    assert uninstaller.load(path, {}) == {}
    assert uninstaller.sha(path) is None
    uninstaller.atomic(path, '{"owned": true}')
    assert uninstaller.load(path, {}) == {"owned": True}
    assert uninstaller.sha(path) == hashlib.sha256(path.read_bytes()).hexdigest()
    uninstaller.atomic(path, "{}")
    assert json.loads(path.read_bytes()) == {}


def test_native_uninstall_preserves_unmanaged_settings_and_text():
    owned = {"hooks": [{"command": "owned"}]}
    other = {"hooks": [{"command": "retained"}]}
    assert uninstaller.cmds(owned) == {"owned"}
    settings = {"hooks": {"Stop": [owned, other]}, "theme": "dark"}
    assert uninstaller.remove_recorded(settings, {"hooks": {"Stop": ["owned"]}}) == {
        "hooks": {"Stop": [other]}, "theme": "dark",
    }
    assert uninstaller.remove_block("personal\n", "begin", "end") == "personal\n"
    assert uninstaller.remove_block("personal\nbegin\nmanaged\nend", "begin", "end") == "personal\n"


def test_legacy_hook_record_preserves_other_commands_and_missing_event():
    settings = {"hooks": {"Stop": [{"matcher": "all", "hooks": [
        {"command": "owned"}, {"command": "personal"}]}]}}
    record = {"hooks": {"Stop": ["owned"], "PreToolUse": ["already-removed"]}}
    assert uninstaller.remove_recorded(settings, record) == {
        "hooks": {"Stop": [{"matcher": "all", "hooks": [{"command": "personal"}]}]}}
    assert uninstaller.remove_recorded({}, record) == {}


def test_legacy_hook_record_preserves_ambiguous_matches():
    settings = {"hooks": {"Stop": [
        {"matcher": "first", "hooks": [{"command": "shared"}]},
        {"matcher": "second", "hooks": [{"command": "shared"}]}]}}
    assert uninstaller.remove_recorded(settings, {"hooks": {"Stop": ["shared"]}}) == settings
