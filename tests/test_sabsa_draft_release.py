# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Verify draft package naming, equivalence and the local distribution boundary."""

from hashlib import sha256
import json
import os
from zipfile import ZipFile

import pytest

from test_installer import ROOT
from test_installer_lite import installer_command
from scripts import prepare_release as release
from scripts.prepare_lite_modular_release import _verification_archive


def draft_zip_fixture(platform, source, ir_digest, *, content=b'advisory candidate'):
    """Produce a synthetic deterministic archive with the actual role digest linkage."""
    prefix = ('skills/' if platform == 'chatgpt' else '') + 'jai-sabsa-draft/'
    role_path = prefix + 'references/roles/'
    encode = release._canonical_json
    index = encode({'schema_version': 'jai-web-route-index/1', 'source_sha256': source, 'ir_sha256': ir_digest})
    files = {'index.json': index, 'reference.md': b'professional instructions'}
    manifest = encode({'schema_version': 'jai-web-route-manifest/1', 'source_sha256': source, 'ir_sha256': ir_digest,
                       'files': {name: {'bytes': len(raw), 'sha256': sha256(raw).hexdigest()} for name, raw in files.items()}})
    discovery = b'{}'
    launcher = (f'if ir._sha(raw) != "{sha256(discovery).hexdigest()}":\n'
                f'return main(["--manifest-sha256", "{sha256(manifest).hexdigest()}"])\n').encode()
    members = {role_path + name: raw for name, raw in files.items()}
    members.update({role_path + 'manifest.json': manifest, role_path + 'discovery.json': discovery,
                    prefix + 'scripts/draft_role.py': launcher, prefix + 'SKILL.md': content})
    return _verification_archive(members)


@pytest.mark.parametrize('platform', ['chatgpt', 'claude'])
def test_sabsa_draft_component_digest_binds_content_and_exact_dependent_pins(platform):
    source, before, after = 'a' * 64, 'b' * 64, 'c' * 64
    first = draft_zip_fixture(platform, source, before)
    second = draft_zip_fixture(platform, source, after)
    digest = release.sabsa_draft_component_digest(first, source, before, platform=platform)
    assert first != second
    assert release.sabsa_draft_component_digest(second, source, after, platform=platform) == digest
    changed = draft_zip_fixture(platform, source, after, content=b'material change')
    assert release.sabsa_draft_component_digest(changed, source, after, platform=platform) != digest
    with pytest.raises(ValueError, match='IR identity mismatch'):
        release.sabsa_draft_component_digest(second, source, before, platform=platform)
    members = release._read_zip(second)
    launcher = next(name for name in members if name.endswith('draft_role.py'))
    members[launcher] = members[launcher].replace(b'--manifest-sha256', b'--manifest-other')
    with pytest.raises(ValueError, match='launcher pin mismatch'):
        release.sabsa_draft_component_digest(_verification_archive(members), source, after, platform=platform)
    members = release._read_zip(second)
    discovery = next(name for name in members if name.endswith('discovery.json'))
    members[discovery] = b'{"changed":true}'
    with pytest.raises(ValueError, match='launcher pin mismatch'):
        release.sabsa_draft_component_digest(_verification_archive(members), source, after, platform=platform)
    members = release._read_zip(second)
    reference = next(name for name in members if name.endswith('reference.md'))
    members[reference] += b'changed without pin'
    with pytest.raises(ValueError, match='member identity mismatch'):
        release.sabsa_draft_component_digest(_verification_archive(members), source, after, platform=platform)


def test_sabsa_draft_component_pins_select_exact_platform_names(tmp_path):
    version = '26.12.5'
    for platform, host, surface in release.SABSA_DRAFT_FORMATS.values():
        directory = tmp_path / platform
        directory.mkdir()
        name = f'jai-sabsa-draft-{version}-{platform}.zip'
        raw = draft_zip_fixture(platform, 'a' * 64, 'b' * 64)
        (directory / name).write_bytes(raw)
        manifest = release._canonical_json({'source_digest': 'a' * 64, 'ir_sha256': 'b' * 64,
                                           'profile': 'C', 'host': host, 'surface': surface, 'release': version})
        (directory / name.replace('.zip', '.manifest.json')).write_bytes(manifest)
        (directory / name.replace('.zip', '.envelope.json')).write_bytes(release._canonical_json({
            'schema_version': 'jai-web-package-envelope/1', 'artifact_digest': sha256(raw).hexdigest(),
            'manifest_sha256': sha256(manifest).hexdigest()}))
        (directory / name.replace('.zip', '.sha256')).write_bytes(release._checksums({name: raw}))
    pins = release.sabsa_draft_component_pins(tmp_path, release=version)
    assert set(pins) == {'sabsa-draft-chatgpt', 'sabsa-draft-claude'}
    for family, (platform, _, _) in release.SABSA_DRAFT_FORMATS.items():
        name = f'jai-sabsa-draft-{version}-{platform}.zip'
        path = tmp_path / platform / name
        assert pins[family]['artifact_sha256'] == {name: sha256(path.read_bytes()).hexdigest()}
        assert pins[family]['component_sha256'].keys() == {name}
    path.write_bytes(b'changed archive')
    with pytest.raises(ValueError, match='export identity or checksums mismatch'):
        release.sabsa_draft_component_pins(tmp_path, release=version)


@pytest.mark.skipif(os.name != 'posix', reason='Draft source reader requires POSIX file access')
@pytest.mark.parametrize(('platform', 'release_names'), [('chatgpt', False), ('claude', True)])
def test_installer_exports_selected_sabsa_draft_with_exact_records(installer_command, tmp_path, platform, release_names):
    destination = tmp_path / 'draft export'
    command = ('--export-jai-sabsa-draft', destination, '--sabsa-draft-target', platform,
               *(['--sabsa-draft-release-names'] if release_names else []))
    preview = installer_command(*command, '--dry-run')
    assert preview.returncode == 0, preview.stderr
    assert not destination.exists()
    result = installer_command(*command)
    assert result.returncode == 0, result.stderr
    assert 'DRAFT / INCOMPLETE — NOT GOVERNED' in result.stdout
    assert 'Checksum verification passed' in result.stdout
    version = (ROOT / 'VERSION').read_text().strip()
    stem = f'jai-sabsa-draft-{version}{"" if release_names else "-development"}-{platform}'
    assert {path.name for path in destination.iterdir()} == {stem + suffix for suffix in
                                                            ('.zip', '.manifest.json', '.envelope.json', '.sha256')}
    archive = destination / (stem + '.zip')
    manifest = (destination / (stem + '.manifest.json')).read_bytes()
    envelope = json.loads((destination / (stem + '.envelope.json')).read_bytes())
    assert envelope == {'schema_version': 'jai-web-package-envelope/1',
                        'artifact_digest': sha256(archive.read_bytes()).hexdigest(),
                        'manifest_sha256': sha256(manifest).hexdigest()}
    assert (destination / (stem + '.sha256')).read_bytes() == release._checksums({archive.name: archive.read_bytes()})
    assert json.loads(manifest)['profile'] == 'C'
    with ZipFile(archive) as packed:
        assert ('plugin.json' in packed.namelist()) == (platform == 'chatgpt')
    assert not (tmp_path / 'house/install-state.json').exists()
    assert installer_command(*command).returncode == 2


def test_draft_export_flags_require_draft_export(installer_command):
    assert installer_command('--sabsa-draft-target', 'chatgpt', '--dry-run').returncode == 2
    assert installer_command('--sabsa-draft-release-names', '--dry-run').returncode == 2
