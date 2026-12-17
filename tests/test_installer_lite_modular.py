# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
# https://www.egothor.org
"""Verify offline Modular selection, layout, staging and checksum-owned cleanup."""

import hashlib
import json
import os
import subprocess
import sys
from types import SimpleNamespace
from zipfile import ZipFile

import pytest

from test_installer import ROOT, installer
from test_installer_lite import installer_command


_RELEASE = (ROOT / 'VERSION').read_text(encoding='ascii').strip()
_FAMILY = 'jai-lite-modular'
_POSIX = pytest.mark.skipif(os.name != 'posix', reason='Modular export requires POSIX file access')


def _cleanup(destination, *args):
    return subprocess.run(
        ['sh', str(ROOT / 'uninstall.sh'), '--remove-jai-lite-modular-export', str(destination), *args],
        capture_output=True, text=True, timeout=30,
    )


def _checksums(destination, variant=''):
    path = destination / f'{_FAMILY}-{_RELEASE}{variant}.sha256'
    entries = dict(line.split('  ', 1)[::-1] for line in path.read_text(encoding='ascii').splitlines())
    assert set(entries) | {path.name} == {item.name for item in destination.iterdir()}
    for name, digest in entries.items():
        assert hashlib.sha256((destination / name).read_bytes()).hexdigest() == digest
    return path, entries


@_POSIX
def test_modular_exports_selected_plugins_and_cleans_only_owned_files(installer_command, tmp_path):
    destination = tmp_path / 'export with spaces'
    command = ('--export-jai-lite-modular', destination, '--module', 'leadership', '--module', 'architecture')
    preview = installer_command(*command, '--dry-run')
    assert preview.returncode == 0, preview.stderr
    assert not list(tmp_path.iterdir())
    result = installer_command(*command)
    assert result.returncode == 0, result.stderr
    assert 'Checksum verification passed' in result.stdout
    assert set(tmp_path.iterdir()) == {destination}
    checksums, entries = _checksums(destination)
    expected_plugins = {f'{_FAMILY}-{domain}' for domain in ('leadership', 'architecture')}
    assert {name for name in entries if name.endswith('.zip')} == {
        f'{plugin}-{_RELEASE}.zip' for plugin in expected_plugins
    }
    for plugin in expected_plugins:
        stem = f'{plugin}-{_RELEASE}'
        assert f'ZIP: {destination / (stem + ".zip")}' in result.stdout
        with ZipFile(destination / f'{stem}.zip') as bundle:
            assert json.loads(bundle.read('plugin.json'))['name'] == plugin
            assert f'skills/{plugin}/SKILL.md' in bundle.namelist()
        envelope = json.loads((destination / f'{stem}.envelope.json').read_bytes())
        assert envelope['artifact_digest'] == entries[f'{stem}.zip']
        assert envelope['manifest_sha256'] == entries[f'{stem}.manifest.json']
    conflict = installer_command(*command)
    assert conflict.returncode == 2, conflict.stderr
    assert _cleanup(destination, '--dry-run').returncode == 0
    _checksums(destination)
    modified = destination / f'{_FAMILY}-{_RELEASE}.catalogue.md'
    original = modified.read_bytes()
    modified.write_bytes(b'local notes')
    unrelated = destination / 'untracked.txt'
    unrelated.write_bytes(b'local notes')
    cleanup = _cleanup(destination)
    assert cleanup.returncode == 0, cleanup.stderr
    assert set(destination.iterdir()) == {modified, unrelated, checksums}
    assert modified.read_bytes() == unrelated.read_bytes() == b'local notes'
    modified.write_bytes(original)
    cleanup = _cleanup(destination)
    assert cleanup.returncode == 0, cleanup.stderr
    assert set(destination.iterdir()) == {unrelated}


@_POSIX
def test_modular_exports_standalone_skill_to_default_location(installer_command, tmp_path):
    result = installer_command('--export-jai-lite-modular', '--modular-target', 'standalone-skill',
                               '--module', 'leadership')
    assert result.returncode == 0, result.stderr
    destination = tmp_path / 'house/exports/jai-lite-modular'
    _, entries = _checksums(destination, '-skill')
    name = f'{_FAMILY}-leadership'
    assert {member for member in entries if member.endswith('.zip')} == {f'{name}-{_RELEASE}-skill.zip'}
    with ZipFile(destination / f'{name}-{_RELEASE}-skill.zip') as bundle:
        assert f'{name}/SKILL.md' in bundle.namelist()
        assert 'plugin.json' not in bundle.namelist()
    assert not (tmp_path / 'house/install-state.json').exists()
    assert not (tmp_path / 'codex').exists()
    assert not (tmp_path / 'claude').exists()
    cleanup = _cleanup(destination)
    assert cleanup.returncode == 0, cleanup.stderr
    assert not destination.exists()


@_POSIX
def test_modular_installer_rebuilds_from_universal_archive(installer_command, tmp_path):
    from release_bundle import build

    checkout_export = tmp_path / 'checkout'
    options = ('--module', 'architecture', '--modular-target', 'standalone-skill')
    expected = installer_command('--export-jai-lite-modular', checkout_export, *options)
    assert expected.returncode == 0, expected.stderr

    universal = build(ROOT, tmp_path / 'universal')
    extraction = tmp_path / 'extracted'
    with ZipFile(universal['archive']) as archive:
        archive.extractall(extraction)
    source, = extraction.iterdir()
    assert not (source / '.git').exists()
    rebuilt_export = tmp_path / 'rebuilt'
    rebuilt = subprocess.run(
        ['sh', str(source / 'install.sh'), '--export-jai-lite-modular', str(rebuilt_export), *options],
        cwd=source, env={**os.environ, 'JAI_PYTHON': sys.executable}, capture_output=True, text=True, timeout=120,
    )
    assert rebuilt.returncode == 0, rebuilt.stderr
    expected_files = {path.name: path.read_bytes() for path in checkout_export.iterdir()}
    assert {path.name: path.read_bytes() for path in rebuilt_export.iterdir()} == expected_files


@pytest.mark.parametrize('arguments', [
    ('--module', 'leadership'),
    ('--export-chatgpt-lite', '--modular-policy', 'policy.json'),
    ('--export-jai-lite-modular', '--force'),
    ('--export-jai-lite-modular', '--modular-target', 'copilot-plugin'),
    ('--export-jai-lite-modular', '--export-chatgpt-mcp-read-only'),
])
def test_modular_rejects_conflicting_options_before_writing(installer_command, tmp_path, arguments):
    result = installer_command(*arguments)
    assert result.returncode == 2
    assert 'error:' in result.stderr
    assert not list(tmp_path.iterdir())


@_POSIX
def test_modular_cleanup_refuses_unrelated_checksum_entry(tmp_path):
    destination = tmp_path / 'export'
    destination.mkdir()
    path = destination / 'unrelated.txt'
    path.write_bytes(b'data')
    checksum = destination / f'{_FAMILY}-{_RELEASE}.sha256'
    checksum.write_text(f'{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n', encoding='ascii')
    result = _cleanup(destination)
    assert result.returncode == 1
    assert 'invalid JAI Lite Modular export checksum manifest' in result.stderr
    assert set(destination.iterdir()) == {path, checksum}


@_POSIX
def test_modular_installer_rolls_back_after_staged_checksum_failure(tmp_path, monkeypatch, capsys):
    house = tmp_path / 'house'
    destination = house / 'exports/jai-lite-modular'
    policy_path = tmp_path / 'policy.json'
    archive = f'{_FAMILY}-leadership-{_RELEASE}.zip'

    def build_export(root, *, modules, target, policy_path):
        assert (root, modules, target, policy_path) == (ROOT, ('leadership',), 'chatgpt-work', tmp_path / 'policy.json')
        catalogue = {"modules": [{"archive": archive, "members": 80, "capacity_warning": True}]}
        return _RELEASE, {archive: b'deterministic archive',
                          f'{_FAMILY}-{_RELEASE}.catalogue.json': json.dumps(catalogue).encode()}

    monkeypatch.setitem(sys.modules, 'lite_modular', SimpleNamespace(build_export=build_export))
    assert installer._export_lite_modular(
        ROOT, destination, dry_run=True, modules=('leadership',), target='chatgpt-work',
        policy_path=policy_path, default_house=house,
    ) == 0
    assert f'Capacity warning: {archive} contains 80 ZIP members.' in capsys.readouterr().out
    assert not list(tmp_path.iterdir())
    write = installer.atomic_write
    monkeypatch.setattr(installer, 'atomic_write', lambda path, data: write(path, data + b'corrupt'))
    assert installer._export_lite_modular(
        ROOT, destination, dry_run=False, modules=('leadership',), target='chatgpt-work',
        policy_path=policy_path, default_house=house,
    ) == 1
    assert f'Checksum verification failed for {archive}' in capsys.readouterr().err
    assert not list(tmp_path.iterdir())
