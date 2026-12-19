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


def _checksums(destination, variant='-chatgpt'):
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
        f'{plugin}-{_RELEASE}-chatgpt.zip' for plugin in expected_plugins
    }
    for plugin in expected_plugins:
        stem = f'{plugin}-{_RELEASE}-chatgpt'
        assert f'ZIP: {destination / (stem + ".zip")}' in result.stdout
        with ZipFile(destination / f'{stem}.zip') as bundle:
            assert json.loads(bundle.read('plugin.json'))['name'] == plugin
            assert f'skills/{plugin}/SKILL.md' in bundle.namelist()
        envelope = json.loads((destination / f'{stem}.envelope.json').read_bytes())
        assert envelope['artifact_digest'] == entries[f'{stem}.zip']
        assert envelope['manifest_sha256'] == entries[f'{stem}.manifest.json']
    previous = {path.name: (path.stat().st_ino, path.stat().st_mtime_ns) for path in destination.iterdir()}
    repeated = installer_command(*command)
    assert repeated.returncode == 0, repeated.stderr
    assert 'Unchanged:' in repeated.stdout
    assert {path.name: (path.stat().st_ino, path.stat().st_mtime_ns) for path in destination.iterdir()} == previous
    assert _cleanup(destination, '--dry-run').returncode == 0
    _checksums(destination)
    modified = destination / f'{_FAMILY}-{_RELEASE}-chatgpt.catalogue.md'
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
    _, entries = _checksums(destination, '-claude')
    name = f'{_FAMILY}-leadership'
    assert {member for member in entries if member.endswith('.zip')} == {f'{name}-{_RELEASE}-claude.zip'}
    with ZipFile(destination / f'{name}-{_RELEASE}-claude.zip') as bundle:
        assert f'{name}/SKILL.md' in bundle.namelist()
        assert 'plugin.json' not in bundle.namelist()
    assert not (tmp_path / 'house/install-state.json').exists()
    assert not (tmp_path / 'codex').exists()
    assert not (tmp_path / 'claude').exists()
    cleanup = _cleanup(destination)
    assert cleanup.returncode == 0, cleanup.stderr
    assert not destination.exists()


@_POSIX
def test_modular_exports_copilot_config_and_preserves_modified_setup(installer_command, tmp_path):
    destination = tmp_path / 'copilot export'
    options = ('--export-jai-lite-modular', destination, '--modular-target', 'copilot', '--module', 'leadership')
    assert installer_command(*options, '--dry-run').returncode == 0
    assert not list(tmp_path.iterdir())
    result = installer_command(*options)
    assert result.returncode == 0, result.stderr
    checksums, entries = _checksums(destination, '-copilot')
    stem = f'{_FAMILY}-leadership-{_RELEASE}-copilot'
    assert {name for name in entries if name.endswith('.conf')} == {stem + '.conf'}
    assert {name for name in entries if name.endswith('.zip')} == {stem + '.zip'}
    with ZipFile(destination / (stem + '.zip')) as bundle:
        assert 'SKILL.md' in bundle.namelist()
    configuration = destination / (stem + '.conf')
    original = configuration.read_bytes()
    configuration.write_bytes(original + b'\nlocal setup notes\n')
    unrelated = destination / 'unrelated.txt'
    unrelated.write_bytes(b'local notes')
    assert _cleanup(destination, '--dry-run').returncode == 0
    assert _cleanup(destination).returncode == 0
    assert set(destination.iterdir()) == {configuration, unrelated, checksums}
    configuration.write_bytes(original)
    assert _cleanup(destination).returncode == 0
    assert set(destination.iterdir()) == {unrelated}


@_POSIX
@pytest.mark.parametrize(('platform', 'alias'), [('chatgpt', 'chatgpt-work'), ('claude', 'standalone-skill')])
def test_modular_aliases_export_identical_platform_packages(installer_command, tmp_path, platform, alias):
    results = []
    for target in (platform, alias):
        destination = tmp_path / target
        result = installer_command('--export-jai-lite-modular', destination, '--module', 'leadership',
                                   '--modular-target', target)
        assert result.returncode == 0, result.stderr
        results.append({path.name: path.read_bytes() for path in destination.iterdir()})
    assert results[0] == results[1]


@_POSIX
@pytest.mark.parametrize('target,agent_mode', [
    pytest.param('standalone-skill', None, id='standalone-skill'),
    pytest.param('copilot', None, id='copilot'),
    pytest.param('copilot', 'selected', id='copilot-agent'),
])
def test_modular_installer_rebuilds_from_universal_archive(installer_command, tmp_path, target, agent_mode):
    from release_bundle import build

    checkout_export = tmp_path / 'checkout'
    options = ('--module', 'architecture', '--modular-target', target)
    if agent_mode:
        options += ('--modular-agent', agent_mode)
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
    ('--export-chatgpt-lite', '--force'),
    ('--export-jai-lite-modular', '--modular-agent', 'selected'),
    ('--export-jai-lite-modular', '--modular-target', 'copilot', '--modular-agent', 'selected'),
    ('--export-jai-lite-modular', '--modular-target', 'copilot', '--modular-agent', 'recommended', '--module', 'leadership'),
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
@pytest.mark.parametrize('variant', ['', '-skill', '-copilot'])
def test_modular_cleanup_preserves_historical_ownership_and_removes_combined_setup(tmp_path, variant):
    destination = tmp_path / 'export'
    destination.mkdir()
    family = f'{_FAMILY}-{_RELEASE}{variant}'
    stem = f'{_FAMILY}-leadership-{_RELEASE}{variant}'
    names = {family + '.catalogue.json', family + '.catalogue.md', stem + '.zip',
             stem + '.manifest.json', stem + '.envelope.json'}
    if variant == '-copilot':
        names.update({stem + '.conf', family + '.agents.md'})
    for name in names:
        (destination / name).write_bytes(name.encode())
    unrelated = destination / 'unrelated.conf'
    unrelated.write_bytes(b'local configuration')
    checksum = destination / (family + '.sha256')
    checksum.write_text(''.join(f'{hashlib.sha256(name.encode()).hexdigest()}  {name}\n' for name in sorted(names)),
                        encoding='ascii')
    assert _cleanup(destination, '--dry-run').returncode == 0
    assert set(destination.iterdir()) == {destination / name for name in names} | {checksum, unrelated}
    assert _cleanup(destination).returncode == 0
    assert set(destination.iterdir()) == {unrelated}


@_POSIX
def test_modular_installer_rolls_back_after_staged_checksum_failure(tmp_path, monkeypatch, capsys):
    house = tmp_path / 'house'
    destination = house / 'exports/jai-lite-modular'
    policy_path = tmp_path / 'policy.json'
    archive = f'{_FAMILY}-leadership-{_RELEASE}-copilot.zip'
    configuration = archive.removesuffix('.zip') + '.conf'

    def build_export(root, *, modules, target, policy_path):
        assert (root, modules, target, policy_path) == (ROOT, ('leadership',), 'copilot', tmp_path / 'policy.json')
        # Complete fixture bytes were created before replacing the module import.
        return _RELEASE, files


    monkeypatch.syspath_prepend(str(ROOT / '.ai/setup/web'))
    from test_modular_export import fixture_files
    import ir
    from modular_export import _checksums
    from lite_modular import _catalogue_markdown
    files = fixture_files('leadership', target='copilot')
    catalogue_name = f'{_FAMILY}-{_RELEASE}-copilot.catalogue.json'
    catalogue = json.loads(files[catalogue_name])
    catalogue['modules'][0].update(members=80, capacity_warning=True)
    files[catalogue_name] = ir.encode(catalogue)
    files[catalogue_name.replace('.json', '.md')] = _catalogue_markdown(catalogue)
    checksum_name = catalogue_name.replace('.catalogue.json', '.sha256')
    files.pop(checksum_name)
    files[checksum_name] = _checksums(files)
    monkeypatch.setitem(sys.modules, 'lite_modular', SimpleNamespace(build_export=build_export))
    assert installer._export_lite_modular(
        ROOT, destination, dry_run=True, modules=('leadership',), target='copilot',
        policy_path=policy_path, default_house=house,
    ) == 0
    assert f'Capacity warning: {archive} contains 80 ZIP members.' in capsys.readouterr().out
    assert not list(tmp_path.iterdir())
    write = installer.atomic_write
    monkeypatch.setattr(installer, 'atomic_write', lambda path, data: write(
        path, data + b'corrupt' if path.name == configuration else data))
    assert installer._export_lite_modular(
        ROOT, destination, dry_run=False, modules=('leadership',), target='copilot',
        policy_path=policy_path, default_house=house,
    ) == 1
    assert f'Checksum verification failed for {configuration}' in capsys.readouterr().err
    assert not list(tmp_path.iterdir())


@_POSIX
def test_modular_incremental_complete_agent_and_other_platforms(installer_command, tmp_path):
    destination = tmp_path / 'mixed export'
    destination.mkdir()
    unrelated = destination / 'notes.txt'
    unrelated.write_bytes(b'local notes')
    command = ('--export-jai-lite-modular', destination, '--module', 'architecture')
    for target in ('chatgpt', 'claude'):
        result = installer_command(*command, '--modular-target', target)
        assert result.returncode == 0, result.stderr
    options = (*command, '--modular-target', 'copilot', '--modular-agent', 'selected')
    preview = installer_command(*options, '--dry-run')
    assert preview.returncode == 0, preview.stderr
    assert not list(destination.glob('*-copilot.zip'))
    result = installer_command(*options)
    assert result.returncode == 0, result.stderr
    agent = destination / f'jai-lite-agent-architecture-{_RELEASE}-copilot.zip'
    assert agent.is_file()
    before = agent.stat().st_mtime_ns
    result = installer_command('--export-jai-lite-modular', destination, '--module', 'leadership',
                               '--modular-target', 'copilot')
    assert result.returncode == 0, result.stderr
    assert agent.stat().st_mtime_ns == before
    catalogue = json.loads((destination / f'{_FAMILY}-{_RELEASE}-copilot.catalogue.json').read_bytes())
    assert {row['id'] for row in catalogue['modules']} == {'architecture', 'leadership'}
    assert {row['archive'] for row in catalogue['agents']} == {agent.name}
    for checksum in destination.glob('*.sha256'):
        for line in checksum.read_text().splitlines():
            digest, name = line.split('  ', 1)
            assert hashlib.sha256((destination / name).read_bytes()).hexdigest() == digest
    assert len(list(destination.glob('*.sha256'))) == 3
    assert _cleanup(destination, '--dry-run').returncode == 0
    assert agent.is_file()
    assert _cleanup(destination).returncode == 0
    assert set(destination.iterdir()) == {unrelated}
