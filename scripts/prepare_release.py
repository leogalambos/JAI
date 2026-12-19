#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Bind the complete public download set to reviewed source and qualification."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile

if __package__:
    from . import prepare_lite_modular_release as modular
    from .prepare_lite_release import _REVISION, _SHA256, _asset, _json_bytes, _verify, _write_release_metadata
else:
    import prepare_lite_modular_release as modular
    from prepare_lite_release import _REVISION, _SHA256, _asset, _json_bytes, _verify, _write_release_metadata


QUALIFICATION = '.ai/runtime/release/distribution-qualification.json'
FAMILIES = {
    'universal': ('source-contracts', 'local-offline-tests', 'public-documentation', 'archive-integrity'),
    'lite-complete': ('A', 'B', 'C', 'G', 'H'),
    'lite-modular': ('offline-layout', 'canonical-coverage', 'archive-integrity'),
    'read-only': ('A', 'B', 'C', 'D', 'F', 'G', 'H'),
    'persistent-workflow-management': tuple('ABCDEFGH'),
    'governed-workflow-execution': tuple('ABCDEFGH'),
}


def reviewed_source_digest(root):
    """Hash the exact reviewed public commit paths and bytes, excluding the record itself.

    Before tagging include new, unignored files intended for the final commit.
    After checkout the same digest covers the committed tree, independently of
    the Git revision allocated when the owner signs the commit.

    Args:
        root: Repository checkout containing the exact paths to review.
    Returns:
        SHA-256 of the sorted path, content and executable-mode identities.
    Raises:
        OSError: A reviewed source file cannot be read.
    """
    listing = subprocess.check_output(['git', '-C', str(root), 'ls-files', '-z',
                                       '--cached', '--others', '--exclude-standard'],
                                      env={**os.environ, 'GIT_OPTIONAL_LOCKS': '0'})
    paths = sorted(set(listing.decode().split('\0')) - {'', QUALIFICATION})
    entries = {}
    for name in paths:
        path = root / name
        if path.is_symlink():
            entries[name] = {'symlink': str(path.readlink())}
        else:
            entries[name] = {'sha256': _asset(path)['sha256'], 'executable': bool(path.stat().st_mode & 0o111)}
    return sha256(_json_bytes(entries)).hexdigest()


def _canonical_json(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode('utf-8')


def _canonical_identity(root):
    # Use the reviewed checkout's canonical compiler, in its own module context.
    source = str(root.resolve())
    env = {**os.environ, 'PYTHONPATH': os.pathsep.join(str(root.resolve() / path) for path in
                                                   ('.ai/setup/web', '.ai/runtime/tools'))}
    code = ('import sys; import inventory, ir; snapshot=inventory.compile_inventory(sys.argv[1]); '
            'print(ir.encode({"source_sha256": snapshot["package"]["source_sha256"], '
            '"ir_sha256": ir._sha(ir.encode(snapshot))}).decode(), end="")')
    return json.loads(subprocess.check_output([sys.executable, '-B', '-c', code, source], env=env))


def lite_component_digest(raw, source_digest, ir_digest, *, embedded_skills=False):
    """Normalize only the commit-derived IR identity in a canonical Lite ZIP.

    Args:
        raw: Exact verified Complete, Modular skill or declarative agent ZIP bytes.
        source_digest: Canonical source digest for the resident catalogue.
        ir_digest: Exact canonical inventory digest derived from the source state.
        embedded_skills: Whether the app package has one catalogue per embedded skill.
    Returns:
        SHA-256 of the canonical ZIP with the two IR fields and the dependent
        catalogue index digest normalized. All other ZIP bytes remain bound.
    Raises:
        ValueError: A noncanonical ZIP, catalogue identity or dependent hash.
    """
    members = _read_zip(raw)
    if raw != modular._verification_archive(members):
        raise ValueError('expected canonical Lite ZIP metadata')
    # Copilot skill ZIPs place SKILL.md and references/ at the archive root.
    indexes = [name for name in members if name == 'references/catalogue/index.json'
               or name.endswith('/references/catalogue/index.json')]
    if not _SHA256.fullmatch(source_digest) or not _SHA256.fullmatch(ir_digest):
        raise ValueError('expected exact Lite catalogue source and IR identities')
    if embedded_skills:
        if not indexes or any(not name.startswith('skills/jai-lite-modular-') or len(name.split('/')) != 5
                              for name in indexes):
            raise ValueError('expected one Lite catalogue per embedded Copilot skill')
    elif len(indexes) != 1:
        raise ValueError('expected one Lite catalogue with exact source and IR identities')
    for index_name in indexes:
        manifest_name = index_name.removesuffix('index.json') + 'manifest.json'
        index_raw, manifest_raw = members[index_name], members[manifest_name]
        index, manifest = json.loads(index_raw), json.loads(manifest_raw)
        if (index_raw != _canonical_json(index) or manifest_raw != _canonical_json(manifest)
                or (index['schema_version'], manifest['schema_version']) != ('jai-web-route-index/1', 'jai-web-route-manifest/1')
                or any(row['source_sha256'] != source_digest or row['ir_sha256'] != ir_digest for row in (index, manifest))
                or manifest['files']['index.json'] != {'bytes': len(index_raw), 'sha256': _digest(index_raw)}):
            raise ValueError('Lite archive catalogue source, IR or dependent index hash mismatch')
        index['ir_sha256'] = manifest['ir_sha256'] = '0' * 64
        normalized = _canonical_json(index)
        manifest['files']['index.json'] = {'bytes': len(normalized), 'sha256': _digest(normalized)}
        members[index_name], members[manifest_name] = normalized, _canonical_json(manifest)
    return _digest(modular._verification_archive(members))


def lite_component_pins(directory):
    """Return ZIP and configuration pins for a verified Lite export.

    Args:
        directory: Canonically verified Complete or Modular export directory.
    Returns:
        Maps of versioned installation ZIP names to exact and normalized SHA-256,
        and exact SHA-256 of any generated Copilot setup documents.
    Raises:
        ValueError: Artifact or manifest identity cannot be verified.
    """
    artifacts, components = {}, {}
    for path in sorted(directory.glob('*.zip')):
        manifest = json.loads(path.with_suffix('.manifest.json').read_bytes())
        raw = path.read_bytes()
        artifacts[path.name] = _digest(raw)
        components[path.name] = lite_component_digest(raw, manifest['source_digest'], manifest['ir_sha256'],
                                                     embedded_skills=modular._is_agent(path.name))
    if not artifacts:
        raise ValueError('no Lite installation ZIPs found')
    pins = {'artifact_sha256': artifacts, 'component_sha256': components}
    configurations = {path.name: _asset(path)['sha256'] for path in sorted(directory.iterdir())
                      if modular._is_configuration(path.name)}
    if configurations:
        pins['configuration_sha256'] = configurations
    return pins


def qualification(root, release):
    """Validate the signed-source admission projection and independent gate results.

    Args:
        root: Checkout with the retained public qualification record.
        release: Exact target version expected in that record.
    Returns:
        The record and a decision for each independently assessed distribution.
    Raises:
        ValueError: The record does not identify the reviewed source or inventory.
    """
    record = json.loads((root / QUALIFICATION).read_bytes())
    if (record.get('schema_version') != 'jai-distribution-qualification/1'
            or record.get('release') != release
            or record.get('reviewed_source_sha256') != reviewed_source_digest(root)
            or set(record.get('distributions', {})) != FAMILIES.keys()):
        raise ValueError('qualification does not identify the complete reviewed release source')
    decisions = {}
    for family, gates in FAMILIES.items():
        row = record['distributions'][family]
        results = row.get('gates', {})
        expected = set(gates)
        qualified = (row.get('status') == 'PASS' and set(results) == expected
                     and all(value == 'PASS' or (gate == 'C' and value == 'COMPOSITIONAL')
                             for gate, value in results.items())
                     and isinstance(row.get('lineage'), str) and bool(row['lineage'].strip()))
        pins = row.get('artifact_sha256', {})
        if not isinstance(pins, dict) or any(not _SHA256.fullmatch(str(value)) for value in pins.values()):
            qualified = False
        # All three server profiles ship stable provider ZIPs with exact pre-tag pins.
        if family in {'read-only', 'persistent-workflow-management', 'governed-workflow-execution'} and set(pins) != {_mcp_names(release)[family]}:
            qualified = False
        if family in {'lite-complete', 'lite-modular'}:
            components = row.get('component_sha256', {})
            if (not pins or set(pins) != set(components)
                    or not isinstance(components, dict)
                    or any(not _SHA256.fullmatch(str(value)) for value in components.values())
                    or (family == 'lite-complete' and set(pins) != {f'jai-chatgpt-lite-{release}.zip'})):
                qualified = False
        if family == 'lite-modular':
            configurations = row.get('configuration_sha256', {})
            if (not isinstance(configurations, dict) or not configurations
                    or any(not modular._is_configuration(name) or not _SHA256.fullmatch(str(digest))
                           for name, digest in configurations.items())
                    or not any(modular._is_agent(name) for name in pins)):
                qualified = False
        decisions[family] = 'PASS' if qualified else 'BLOCKED'
    return record, decisions


def _mcp_names(release):
    return {
        'read-only': f'jai-chatgpt-mcp-{release}.zip',
        'persistent-workflow-management': f'jai-persistent-workflow-management-{release}.zip',
        'governed-workflow-execution': f'jai-governed-workflow-execution-{release}.zip',
    }


def _core_names(release):
    return {f'ai-it-house-universal-{release}.zip', f'jai-chatgpt-lite-{release}.zip',
            f'jai-chatgpt-read-only-{release}.zip', *_mcp_names(release).values()} - {
                _mcp_names(release)['read-only']}


def _digest(raw):
    return sha256(raw).hexdigest()


def _package_records(records, release, revision, source_state, source_digest, ir_digest, family, archive):
    name = _mcp_names(release)[family]
    files = {path.removeprefix(family + '/'): raw for path, raw in records.items()
             if path.startswith(family + '/')}
    if set(files) != {'manifest.json', 'envelope.json', 'sbom.cdx.json', 'SHA256SUMS'}:
        raise ValueError(f'{family}: missing or extra verification records')
    manifest, envelope = (json.loads(files[key]) for key in ('manifest.json', 'envelope.json'))
    profile = {'read-only': 'B-read', 'persistent-workflow-management': 'B0', 'governed-workflow-execution': 'B1'}[family]
    if ((manifest['release'], manifest['source_revision'], manifest['source_state'], manifest['profile'],
         manifest['host'], manifest['surface'], manifest['source_digest'], manifest['ir_sha256']) != (
             release, revision, source_state, profile, 'chatgpt', 'work', source_digest, ir_digest)
            or envelope['artifact_digest'] != _digest(archive)
            or envelope['manifest_sha256'] != _digest(files['manifest.json'])):
        raise ValueError(f'{family}: package identity or envelope mismatch')
    content = {name: archive, **{key: value for key, value in files.items() if key != 'SHA256SUMS'}}
    if files['SHA256SUMS'] != _checksums(content):
        raise ValueError(f'{family}: package checksum mismatch')
    return name, _digest(archive)


def _checksums(data):
    return ''.join(f'{_digest(raw)}  {name}\n' for name, raw in sorted(data.items())).encode('ascii')


def _read_zip(raw):
    with ZipFile(BytesIO(raw)) as archive:
        names = archive.namelist()
        if len(set(names)) != len(names):
            raise ValueError('duplicate ZIP verification member')
        return {name: archive.read(name) for name in names}


def _validate_payloads(root, directory, release, revision, admission, records, *, source_state="clean"):
    """Check every public payload against exact source, sidecar and qualification pins."""
    if not _REVISION.fullmatch(revision):
        raise ValueError('expected full source revision')
    modular_records = {name.removeprefix('modular/'): data for name, data in records.items()
                       if name.startswith('modular/')}
    modular_assets = modular.verify(directory, release, source_revision=revision, verification_records=modular_records,
                                    source_state=source_state)
    expected = _core_names(release) | set(modular_assets)
    payloads = {name: (directory / name).read_bytes() for name in expected}
    # The universal source archive contains its canonical source identity.
    universal = f'ai-it-house-universal-{release}'
    with ZipFile(BytesIO(payloads[universal + '.zip'])) as archive:
        source = json.loads(archive.read(universal + '/.ai/setup/source-identity.json'))['package']
    if (source['release'], source['revision'], source['state']) != (release, revision, source_state):
        raise ValueError('universal archive source identity mismatch')
    source_digest = source['source_sha256']
    modular_manifest = json.loads(modular_records[f'jai-lite-modular-{release}.release-manifest.json'])
    if modular_manifest['provenance']['source_digest'] != source_digest:
        raise ValueError('Modular canonical source differs from the universal archive')
    ir_digest = modular_manifest['provenance']['ir_sha256']
    if _canonical_identity(root) != {'source_sha256': source_digest, 'ir_sha256': ir_digest}:
        raise ValueError('release catalogue does not identify the canonical source inventory')
    lite = f'jai-chatgpt-lite-{release}'
    with TemporaryDirectory() as working:
        staging = Path(working)
        for name, raw in records.items():
            if name.startswith('lite/') and '/' not in name.removeprefix('lite/'):
                (staging / name.removeprefix('lite/')).write_bytes(raw)
        (staging / (lite + '.zip')).write_bytes(payloads[lite + '.zip'])
        _verify(staging / (lite + '.release-manifest.json'), revision, source_state=source_state)
        lite_manifest = json.loads((staging / (lite + '.release-manifest.json')).read_bytes())
        if (lite_manifest['provenance']['canonical_source_sha256'] != source_digest
                or lite_manifest['provenance']['ir_sha256'] != ir_digest):
            raise ValueError('Lite canonical source or inventory differs from the release')
    readonly = _read_zip(payloads[f'jai-chatgpt-read-only-{release}.zip'])
    if set(readonly) != {_mcp_names(release)['read-only'], 'manifest.json', 'envelope.json', 'sbom.cdx.json', 'SHA256SUMS'}:
        raise ValueError('read-only archive inventory mismatch')
    for family, name in _mcp_names(release).items():
        archive = readonly[name] if family == 'read-only' else payloads[name]
        if family == 'read-only' and any(records.get(f'read-only/{key}') != value for key, value in readonly.items() if key != name):
            raise ValueError('read-only archive sidecar differs from verification records')
        identified, digest = _package_records(records, release, revision, source_state, source_digest, ir_digest, family, archive)
        pins = admission['distributions'][family].get('artifact_sha256', {})
        if (source_state == 'clean' or pins) and pins != {identified: digest}:
            raise ValueError(f'{family}: archive differs from the qualified candidate')
    lite_names = {'lite-complete': {lite + '.zip'},
                  'lite-modular': {name for name in modular_assets if name.endswith('.zip')}}
    for family, names in lite_names.items():
        qualified = admission['distributions'][family]
        pins = qualified.get('artifact_sha256', {})
        components = qualified.get('component_sha256', {})
        if set(pins) != names or set(components) != names:
            raise ValueError(f'{family}: qualification does not cover the complete installation ZIP inventory')
        for name in names:
            raw = payloads[name]
            if (source_state == 'dirty' and _digest(raw) != pins[name]
                    or lite_component_digest(raw, source_digest, ir_digest,
                                             embedded_skills=modular._is_agent(name)) != components[name]):
                raise ValueError(f'{family}: archive differs from the qualified components')
    configurations = {name: _digest(payloads[name]) for name in modular_assets if modular._is_configuration(name)}
    if admission['distributions']['lite-modular'].get('configuration_sha256') != configurations:
        raise ValueError('lite-modular: Copilot setup documents differ from the qualified components')
    for name, digest in admission['distributions']['universal'].get('artifact_sha256', {}).items():
        if name != universal + '.zip' or _digest(payloads[name]) != digest:
            raise ValueError('universal archive differs from the qualified candidate')
    expected_records = ({f'modular/{name}' for name in modular_records}
                        | {f'lite/{lite}.{suffix}' for suffix in ('sha256', 'manifest.json', 'envelope.json',
                                                                  'release-manifest.json', 'release-notes.md', 'spdx.json')}
                        | {'universal/SBOM.spdx.json', f'universal/{universal}.sha256', 'distribution-qualification.json'}
                        | {f'{family}/{name}' for family in _mcp_names(release)
                           for name in ('SHA256SUMS', 'manifest.json', 'envelope.json', 'sbom.cdx.json')})
    if set(records) != expected_records:
        raise ValueError('verification record inventory is incomplete or contains unexpected files')
    if records[f'universal/{universal}.sha256'] != _checksums({universal + '.zip': payloads[universal + '.zip']}):
        raise ValueError('universal archive checksum differs from its verification record')
    return payloads


def _manifest(payloads, records, release, revision, admission, decisions, *, source_state):
    return _json_bytes({
        'schema_version': ('jai-public-release-manifest/1' if source_state == 'clean'
                           else 'jai-local-release-candidate/1'),
        'release': release, 'source_revision': revision, 'source_state': source_state,
        ('release_tag' if source_state == 'clean' else 'intended_release_tag'): 'release@' + release,
        'qualification_decisions': decisions,
        'reviewed_source_sha256': admission['reviewed_source_sha256'],
        'qualification': admission['distributions'],
        'assets': {name: _digest(data) for name, data in sorted(payloads.items())},
        'records': {name: _digest(data) for name, data in sorted(records.items())},
    })


def _admission(root, release, *, local_candidate):
    record, decisions = qualification(root, release)
    if not local_candidate and any(value != 'PASS' for value in decisions.values()):
        raise ValueError(f'intended profile qualification incomplete: {decisions}')
    return record, decisions


def _source_state(root, revision, *, local_candidate):
    env = {**os.environ, 'GIT_OPTIONAL_LOCKS': '0'}
    head = subprocess.check_output(['git', '-C', str(root), 'rev-parse', 'HEAD'], env=env, text=True).strip()
    status = subprocess.check_output(['git', '-C', str(root), 'status', '--porcelain', '--untracked-files=all'], env=env)
    state = 'dirty' if status else 'clean'
    expected = 'dirty' if local_candidate else 'clean'
    if head != revision or state != expected:
        raise ValueError(f'expected the selected {expected} source revision')
    return state


def assemble(root, directory, release, revision, *, local_candidate=False):
    """Seal the verified installation ZIPs, catalogue and one shared verification archive.

    Args:
        root: Reviewed source checkout with the distribution qualification record.
        directory: Fresh canonical build outputs and internal verification records.
        release: Exact target release version.
        revision: Full source commit revision for all generated records.
        local_candidate: True only for actual dirty working-tree candidate verification.
    Returns:
        Sorted names of the exact public asset inventory.
    Raises:
        ValueError: Qualification, archive, source or manifest identity mismatch.
    """
    source_state = _source_state(root, revision, local_candidate=local_candidate)
    admission, decisions = _admission(root, release, local_candidate=local_candidate)
    modular_file = directory / f'jai-lite-modular-{release}.verification.zip'
    records = {f'modular/{name}': raw for name, raw in modular._read_verification(modular_file.read_bytes()).items()}
    record_dir = directory / 'verification'
    record_paths = list(record_dir.rglob('*'))
    if record_dir.is_symlink() or any(path.is_symlink() for path in record_paths):
        raise ValueError('verification record input must not contain symbolic links')
    records.update({path.relative_to(record_dir).as_posix(): path.read_bytes()
                    for path in record_paths if path.is_file()})
    records['distribution-qualification.json'] = _json_bytes(admission)
    payloads = _validate_payloads(root, directory, release, revision, admission, records, source_state=source_state)
    records['RELEASE-MANIFEST.json'] = _manifest(payloads, records, release, revision, admission, decisions, source_state=source_state)
    name = f'jai-release-{release}.verification.zip'
    verification = modular._verification_archive(records)
    _write_release_metadata(directory, {
        name: verification,
        f'jai-release-{release}.sha256': _checksums(payloads | {name: verification}),
    })
    modular_file.unlink()
    return sorted(payloads.keys() | {name, f'jai-release-{release}.sha256'})


def verify(root, directory, release, revision, *, local_candidate=False):
    """Validate the exact restored candidate set before any GitHub release creation.

    Args:
        root: Exact reviewed checkout with the distribution qualification record.
        directory: Restored candidate containing only intended public release assets.
        release: Exact target release version.
        revision: Full source commit revision for all generated records.
        local_candidate: True only for actual dirty working-tree candidate verification.
    Returns:
        Sorted names of the verified public asset inventory.
    Raises:
        ValueError: Qualification, archive, source, manifest or inventory mismatch.
    """
    source_state = _source_state(root, revision, local_candidate=local_candidate)
    admission, decisions = _admission(root, release, local_candidate=local_candidate)
    name = f'jai-release-{release}.verification.zip'
    raw = (directory / name).read_bytes()
    records = _read_zip(raw)
    if raw != modular._verification_archive(records):
        raise ValueError('verification archive differs from canonical format')
    manifest = records.pop('RELEASE-MANIFEST.json')
    if records.get('distribution-qualification.json') != _json_bytes(admission):
        raise ValueError('candidate qualification differs from reviewed source')
    payloads = _validate_payloads(root, directory, release, revision, admission, records, source_state=source_state)
    if manifest != _manifest(payloads, records, release, revision, admission, decisions, source_state=source_state):
        raise ValueError('candidate manifest does not bind the exact inventory and verification records')
    checksum = f'jai-release-{release}.sha256'
    names = payloads.keys() | {name, checksum}
    if {path.name for path in directory.iterdir()} != names or any(path.is_symlink() or not path.is_file() for path in directory.iterdir()):
        raise ValueError('candidate inventory does not match the complete public release')
    if (directory / checksum).read_bytes() != _checksums(payloads | {name: raw}):
        raise ValueError('candidate checksum list does not cover the exact public payloads')
    return sorted(names)


def authorize(root, release, revision, repository, event_path, event_name, actor):
    """Verify the authenticated owner tag-push and present public GitHub destination.

    This action reads the GitHub API using the Actions token and checks the
    local immutable event. It performs no publication or authority receipt act.

    Args:
        root: Exact reviewed source checkout and policy.
        release: Version from the clean release tag.
        revision: Full commit revision bound to generated assets.
        repository: Canonical GitHub owner/repository identifier.
        event_path: Trusted GitHub Actions push event payload.
        event_name: Trusted event name from the current workflow run.
        actor: Authenticated GitHub actor from that workflow run.
    Raises:
        ValueError: Source, owner, destination or tag authorization mismatch.
    """
    sys.path.insert(0, str(root.resolve() / '.ai/setup/web'))
    from release_readiness import validate_source_publication

    policy = json.loads((root / '.ai/setup/web/release-policy.json').read_bytes())
    canonical = policy['canonical_repository']
    if repository != canonical:
        raise ValueError('distribution destination differs from the canonical repository')
    event = json.loads(event_path.read_bytes())
    tag = 'release@' + release
    owner = canonical.split('/')[0]
    if (event_name != 'push' or event.get('ref') != 'refs/tags/' + tag
            or event.get('repository', {}).get('full_name') != repository
            or event.get('sender', {}).get('login') != owner or actor != owner
            or event.get('deleted') is not False):
        raise ValueError('missing authenticated owner release-tag push')
    after = event.get('after')
    if not isinstance(after, str) or not _REVISION.fullmatch(after):
        raise ValueError('invalid owner push source')
    event_commit = subprocess.check_output(['git', '-C', str(root), 'rev-parse', '--verify', after + '^{commit}'], text=True).strip()
    if event_commit != revision:
        raise ValueError('owner push identifies a different source revision')

    def api(path):
        return json.loads(subprocess.check_output(['gh', 'api', path], text=True))

    destination = api(f'repos/{repository}')
    if destination.get('full_name') != repository or destination.get('private') is not False:
        raise ValueError('distribution destination must be the canonical public repository')
    tag_source = api(f'repos/{repository}/commits/refs%2Ftags%2F{tag}')
    if tag_source.get('sha') != revision:
        raise ValueError('Release tag no longer identifies the verified source revision')
    verification = {'source_revision': revision, 'release_tag': tag,
                    'tagged_source': 'PASS', 'source_commit_signature': (
                        'PASS' if tag_source.get('commit', {}).get('verification', {}).get('verified') is True
                        and (tag_source.get('committer') or {}).get('login') == owner else 'FAIL')}
    authorisation = {'schema_version': 'jai-web-release-tag-authorisation/1', 'repository': repository,
                     'release_tag': tag, 'source_revision': revision, 'event': 'push',
                     'outcome': 'approve', 'owner': actor}
    missing = validate_source_publication(policy, release=release, source_revision=revision,
                                          destination=f'https://github.com/{repository}/releases',
                                          verification=verification, owner_authorisation=authorisation)
    if missing:
        raise ValueError(f'publication authorisation rejected: {missing}')


def main(argv=None):
    """Run the pre-tag source digest, assemble, verify or authorization checks.

    Args:
        argv: Optional command line arguments.
    Returns:
        Zero for a successful check and one for rejected inputs or qualification.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('source-digest', 'qualification', 'assemble', 'verify', 'authorize', 'lite-components'))
    parser.add_argument('--root', type=Path, default=Path('.'))
    parser.add_argument('--directory', type=Path)
    parser.add_argument('--release')
    parser.add_argument('--source-revision')
    parser.add_argument('--local-candidate', action='store_true',
                        help='verify the actual dirty working-tree candidate without publication readiness')
    args = parser.parse_args(argv)
    try:
        if args.action == 'source-digest':
            print(reviewed_source_digest(args.root))
        elif args.action == 'lite-components':
            print(json.dumps(lite_component_pins(args.directory), sort_keys=True))
        elif args.action == 'authorize':
            authorize(args.root, args.release, args.source_revision, os.environ['GH_REPO'],
                      Path(os.environ['GITHUB_EVENT_PATH']), os.environ['GITHUB_EVENT_NAME'],
                      os.environ['GITHUB_ACTOR'])
        elif args.action == 'qualification':
            _, decisions = qualification(args.root, args.release)
            print(json.dumps(decisions, sort_keys=True))
            return int(any(value != 'PASS' for value in decisions.values()))
        else:
            operation = assemble if args.action == 'assemble' else verify
            print(*operation(args.root, args.directory, args.release, args.source_revision,
                             local_candidate=args.local_candidate), sep='\n')
    except (AttributeError, BadZipFile, KeyError, OSError, subprocess.CalledProcessError, TypeError, ValueError) as error:
        parser.exit(1, f'Release rejected: {error}\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
