# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Verify portable SABSA Draft projection and offline package consumption."""

from io import BytesIO
import json
import re
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

import pytest
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / '.ai/setup/web'
sys.path.insert(0, str(ROOT / '.ai/runtime/tools'))
sys.path.insert(0, str(WEB))

import ir
import lifecycle
import sabsa_draft_package as draft
import sabsa_draft_state as state
from assurance import profiles
from routing import route
from test_sabsa_authoring import package as standard_fixture, GUIDANCE


@pytest.fixture(scope='module')
def packages():
    return draft.build_draft(ROOT)


@pytest.fixture(scope='module')
def plugin(packages):
    return next(value for name, value in packages.items() if name.endswith('-chatgpt.zip'))


def _members(package):
    with ZipFile(BytesIO(package.archive)) as packed:
        assert packed.testzip() is None
        assert packed.namelist() == sorted(packed.namelist())
        return {name: packed.read(name) for name in packed.namelist()}


def test_exact_canonical_cells_and_dependencies(plugin):
    prefix = 'skills/jai-sabsa-draft/references/'
    members = _members(plugin)
    matrix = json.loads(members[prefix + 'matrix.json'])
    catalogue = json.loads((ROOT / draft._CATALOGUE).read_bytes())
    expected = {(f"L{row['layer']}.{row['question']}", name): row for name, row in catalogue['groups'].items()
                if row['question'] in lifecycle.ROW_QUESTIONS}
    assert len(expected) == 36
    assert set(matrix['cells']) == {identifier for identifier, _ in expected}
    assert matrix['method_sources'] == catalogue['method_sources']
    assert matrix['canonical_sha256'] == ir._sha(ir.encode(matrix['canonical_sources']))
    for (identifier, name), row in expected.items():
        cell = matrix['cells'][identifier]
        layer, question = row['layer'], row['question']
        assert cell['purpose'] == row['purpose'] and cell['group'] == name
        assert cell['standard_cell_id'] == f'L{layer}.{lifecycle.ROW_QUESTIONS.index(question) + 1}'
        local = {f'L{layer}.{dependency}' for dependency in lifecycle.SABSA_ROW_RULES[layer].get(question, ())}
        adjacent = {f'L{layer - 1}.{item}' for item in lifecycle.ROW_QUESTIONS} if layer > 1 else set()
        assert set(cell['row_dependencies']) == local
        assert set(cell['handoff_dependencies']) == adjacent
        assert set(cell['dependencies']) == local | adjacent
        reference = members[prefix + cell['reference']].decode()
        assert draft._MARK in reference and row['purpose'] in reference
    assert len({cell['reference'] for cell in matrix['cells'].values()}) == 36


def test_baseline_advisory_projection_and_source_binding(packages):
    source = (ROOT / draft._BASELINE).read_bytes()
    baseline = lifecycle.loads(source)
    digest = ir._sha(lifecycle.canonical(baseline))
    for package in packages.values():
        members = _members(package)
        path = next(name for name in members if name.endswith('/references/matrix.json'))
        prefix = path.removesuffix('matrix.json')
        matrix = json.loads(members[path])
        assert matrix['baseline_profile'] == {
            'id': baseline['profile_id'], 'version': baseline['profile_version'], 'digest': digest}
        assert matrix['canonical_sources'][draft._BASELINE] == ir._sha(source)
        manifest_files = {file['path']: file for file in json.loads(package.manifest)['files']}
        standards = members[prefix + 'standards.md'].decode()
        assert digest in standards and 'structure and dependency state only' in standards
        assert 'verified independent review' in members[prefix.removesuffix('references/') + 'SKILL.md'].decode()
        for coordinate, spec in baseline['cells'].items():
            path = prefix + matrix['cells'][coordinate]['reference']
            page = members[path].decode()
            assert digest in page and spec['purpose'] in page
            assert spec['management_activity']['category'] in page
            assert 'Draft simulates advisory review only' in page
            for artefact in spec['artefacts']:
                assert artefact['id'] in page
                assert artefact['partial_content'] in page
                for content in artefact['required_properties'].values():
                    assert content in page
            assert manifest_files[path]['sources'][draft._BASELINE] == ir._sha(source)


def test_advisory_framework_references_and_input_transfer(packages):
    from framework_registry import digest

    source = draft.inventory.FRAMEWORK_SOURCE
    raw = (ROOT / source).read_bytes()
    modules = json.loads(raw)
    for package in packages.values():
        members = _members(package)
        path = next(name for name in members if name.endswith('/references/standards.md'))
        page = members[path].decode()
        assert 'Advisory framework selection' in page
        assert 'grants no validator execution' in page
        assert all(digest(module) in page for module in modules)
        record = next(row for row in json.loads(package.manifest)['files'] if row['path'] == path)
        assert record['sources'][source] == ir._sha(raw)
        assert not any(name.endswith(('framework_registry.py', 'framework_risk.py')) for name in members)
        matrix = json.loads(members[path.replace('standards.md', 'matrix.json')])
        module = modules[0]
        standard = {'title': module['source']['id'] + ' ' + module['source']['edition'],
                    'version': module['version'], 'reference': digest(module),
                    'availability': 'project-reference', 'evidence_ids': ['criteria']}
        evidence = {'criteria': {'reference': 'Synthetic service criteria', 'version': '1',
                                 'availability': 'missing', 'sha256': None}}
        checkpoint = state.new_checkpoint(matrix, {'id': 'example', 'scope': 'service', 'context': 'pilot'},
                                          standards={module['id']: standard}, evidence=evidence)
        saved = json.loads(state.export_checkpoint(checkpoint, matrix))
        transfer = state.native_evidence(saved, matrix)
        assert transfer['standards'] == checkpoint['standards']
        assert transfer['evidence'] == evidence
        assert transfer['trust'] == 'untrusted-input-reissue-assignments'


def test_baseline_change_retains_historical_checkpoint_interpretation():
    version = (ROOT / 'VERSION').read_text().strip()
    original, _ = draft._matrix(ROOT, version)
    checkpoint = state.new_checkpoint(original, {'id': 'baseline-test', 'scope': 'Test scope', 'context': 'Test context'})
    modified = lifecycle.loads((ROOT / draft._BASELINE).read_bytes())
    modified['profile_version'] = 'future-version'
    modified['cells']['L1.what']['purpose'] += ' New obligation.'
    current, _ = draft._matrix(ROOT, version, baseline_raw=lifecycle.canonical(modified))
    assert current['baseline_profile']['digest'] != original['baseline_profile']['digest']
    assert current['canonical_sha256'] != original['canonical_sha256']
    state.validate_checkpoint(checkpoint, original)
    with pytest.raises(ValueError, match='Incompatible checkpoint version or canonical references'):
        state.validate_checkpoint(checkpoint, current)


def test_both_target_layouts_and_manifest_integrity(packages):
    schema = Draft202012Validator(json.loads((WEB / 'package.schema.json').read_bytes()))
    policy = json.loads((WEB / 'lite-modular-policy.json').read_bytes())
    version = (ROOT / 'VERSION').read_text().strip()
    assert set(packages) == {f'jai-sabsa-draft-{version}-development-chatgpt.zip',
                             f'jai-sabsa-draft-{version}-development-claude.zip'}
    for name, package in packages.items():
        members = _members(package)
        manifest = json.loads(package.manifest)
        envelope = json.loads(package.envelope)
        schema.validate(manifest)
        assert manifest['status'] == 'PREVIEW' and manifest['qualification'] == 'UNQUALIFIED'
        assert manifest['profile'] == 'C'
        assert manifest['assurance']['authorization'] == 'preview-only'
        assert manifest['assurance']['effective_capabilities'] == []
        assert manifest['assurance_ceiling'] == sorted(profiles.CEILINGS['C'])
        assert manifest['required_tools'] == [] and manifest['command_map'] == {}
        assert envelope['artifact_digest'] == package.sha256 == ir._sha(package.archive)
        assert envelope['manifest_sha256'] == ir._sha(package.manifest)
        assert len(members) <= policy['max_members'] and len(package.archive) <= policy['max_archive_bytes']
        for row in manifest['files']:
            assert row['sha256'] == ir._sha(members[row['path']])
            assert all(ir._sha((ROOT / path).read_bytes()) == digest for path, digest in row['sources'].items())
        if name.endswith('-claude.zip'):
            assert manifest['surface'] == 'standalone' and manifest['provider_manifest'] is None
            assert all(path.startswith('jai-sabsa-draft/') for path in members)
        else:
            assert manifest['surface'] == 'work'
            metadata = json.loads(members['plugin.json'])
            assert metadata['name'] == 'jai-sabsa-draft' and 'capabilities' not in metadata['extensions']['com.openai']['interface']
            assert 'mcp' not in metadata and 'connector' not in metadata
            assert metadata['homepage'] == 'https://leogalambos.github.io/JAI/getting-started/jai-sabsa-draft/'
            assert metadata['extensions']['com.openai']['interface']['websiteURL'] == metadata['homepage']
        entry = next(raw.decode() for path, raw in members.items() if path.endswith('/SKILL.md'))
        assert 'explicitly selects JAI SABSA Draft' in entry
        assert draft._MARK in entry and 'UNSUPPORTED_CAPABILITY' in entry
        checkpoint = next(raw.decode() for path, raw in members.items() if path.endswith('/references/checkpoint.md'))
        assert 'cell-context references/matrix.json' in checkpoint and 'step references/matrix.json' in checkpoint
        assert '`predecessor_issues`' in checkpoint and 'justified deferrals' in next(
            raw.decode() for path, raw in members.items() if path.endswith('/references/workflow.md'))
        assert 'On text-only start' in checkpoint and 'null checksum' in checkpoint
        assert not any('restricted-standards' in path for path in members)


def test_reproducibility(packages):
    """Canonical JSON round trips must not alter projected scope text or archive bytes."""
    rebuilt = draft.build_draft(ROOT)
    assert rebuilt == packages
    snapshot = draft.inventory.compile_inventory(ROOT)
    encoded = ir.encode(snapshot)
    digest = ir._sha(encoded)
    assert draft._role_projection(snapshot, digest) == draft._role_projection(json.loads(encoded), digest)


def test_target_names_and_versioned_export(packages):
    version = (ROOT / 'VERSION').read_text().strip()
    assert draft.archive_name(version, 'chatgpt') in packages
    for target in ('chatgpt', 'claude'):
        assert draft.archive_name(version, target) == f'jai-sabsa-draft-{version}-development-{target}.zip'
        assert draft.archive_name(version, target, development=False) == f'jai-sabsa-draft-{version}-{target}.zip'
    release, files = draft.build_export(ROOT, development=False, targets=('chatgpt',))
    assert release == version
    name = f'jai-sabsa-draft-{version}-chatgpt.zip'
    stem = name.removesuffix('.zip')
    package = packages[f'jai-sabsa-draft-{version}-development-chatgpt.zip']
    assert files == {name: package.archive, stem + '.manifest.json': package.manifest,
                     stem + '.envelope.json': package.envelope,
                     stem + '.sha256': f'{package.sha256}  {name}\n'.encode()}


@pytest.mark.parametrize('targets', [(), ('copilot',), ('chatgpt', 'chatgpt')])
def test_draft_rejects_unavailable_or_ambiguous_platforms(targets):
    with pytest.raises(ValueError, match='target'):
        draft.build_draft(ROOT, targets=targets)
    with pytest.raises(ValueError, match='target'):
        draft.archive_name('26.12.5', 'copilot')


def test_progressive_role_context(plugin, tmp_path):
    members = _members(plugin)
    prefix = 'skills/jai-sabsa-draft/references/roles/'
    for path, data in members.items():
        if path.startswith(prefix):
            target = tmp_path / path.removeprefix(prefix)
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
    reader = route.Catalogue(tmp_path, ir._sha(members[prefix + 'manifest.json']))
    selection = 'business-security-architect-sabsa-contextual-layer'
    with pytest.raises(route.RouteError, match='explicit draft opt-in'):
        reader.shortlist(selection, profile='C')
    candidates = reader.shortlist(selection, profile='C', opt_in=True)
    assert candidates['result']['candidates'][0]['id'] == selection
    assert len(reader.reads) == 2  # Metadata is loaded once, before the selected reference.
    result = reader.context('role', selection, profile='C', opt_in=True)
    assert result['qualification'] == 'UNQUALIFIED/PREVIEW'
    assert [path for path, _ in reader.reads[2:]] == [f'references/role/{selection}.md']
    assert result['result']['content_bytes'] < sum(len(raw) for path, raw in members.items() if path.startswith(prefix))
    assert set(reader.index['entries']['role']) == set(json.loads(plugin.manifest)['role_ids'])
    with pytest.raises(route.RouteError, match='not present'):
        reader.context('role', selection, profile='A', opt_in=True)


def test_packaged_authoring_selector(plugin, tmp_path, standard_fixture):
    manifest, _ = standard_fixture
    script = tmp_path / 'draft_standard.py'
    script.write_bytes(_members(plugin)['skills/jai-sabsa-draft/scripts/draft_standard.py'])
    result = subprocess.run([sys.executable, str(script), str(manifest), 'L1.1', '--section', 'assignment'],
                            capture_output=True, text=True, check=True)
    payload = json.loads(result.stdout)
    assert payload['assurance'] == draft._MARK
    assert payload['contract'] == {'version': 'sample-edition', 'cell_id': 'L1.1', 'assignment': GUIDANCE[1]}


def test_text_checkpoint_template_and_packaged_validator(plugin, tmp_path):
    prefix = 'skills/jai-sabsa-draft/'
    members = _members(plugin)
    checkpoint_text = members[prefix + 'references/checkpoint.md']
    example = re.search(rb'```json\n(.*?)```', checkpoint_text, re.S).group(1)
    parsed = json.loads(example)
    matrix = json.loads(members[prefix + 'references/matrix.json'])
    assert parsed['checksum'] is None
    Draft202012Validator(json.loads(members[prefix + 'references/sabsa-draft-checkpoint.schema.json'])).validate(parsed)
    state.validate_checkpoint(parsed, matrix)
    for path in ('scripts/sabsa_draft_state.py', 'scripts/ir.py', 'references/matrix.json'):
        target = tmp_path / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(members[prefix + path])
    checkpoint = tmp_path / 'draft-state.json'
    checkpoint.write_bytes(example)
    command = [sys.executable, str(tmp_path / 'scripts/sabsa_draft_state.py'), 'validate',
               str(tmp_path / 'references/matrix.json'), str(checkpoint)]
    result = subprocess.run(command, capture_output=True, text=True, check=True)
    assert draft._MARK in result.stdout and 'unverified' in result.stdout.lower()
    assert checkpoint.read_bytes() == example


def test_cross_domain_discovery_covers_canonical_role_metadata(plugin, tmp_path):
    prefix = 'skills/jai-sabsa-draft/'
    members = _members(plugin)
    snapshot = draft.inventory.compile_inventory(ROOT)
    index = json.loads(members[prefix + 'references/roles/discovery.json'])
    assert set(index['roles']) == set(snapshot['records']['role'])
    assert set(index['categories']) == set(snapshot['records']['category'])
    bundled = set(json.loads(plugin.manifest)['role_ids'])
    for key, role in index['roles'].items():
        native = snapshot['records']['role'][key]['data']['native']
        assert role['deliverables'] == native['primary_deliverables']
        assert role['availability'] == ('packaged' if key in bundled else 'authorized-material-required')
    selected = 'enterprise-architect'
    assert selected in index['roles'] and selected not in bundled
    for path in ('scripts/draft_role.py', 'scripts/ir.py', 'scripts/role_context_contract.py',
                 'references/roles/discovery.json'):
        target = tmp_path / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(members[prefix + path])
    command = [sys.executable, str(tmp_path / 'scripts/draft_role.py'), 'discover', selected]
    result = subprocess.run(command, capture_output=True, text=True, check=True)
    data = json.loads(result.stdout)
    assert data['assurance'] == draft._MARK
    assert data['candidates'][0]['id'] == selected
    assert data['candidates'][0]['availability'] == 'authorized-material-required'
    for path in ('references/roles/index.json', 'references/roles/manifest.json'):
        (tmp_path / path).write_bytes(members[prefix + path])
    domain_role = 'business-security-architect-sabsa-contextual-layer'
    normal = subprocess.run([sys.executable, str(tmp_path / 'scripts/draft_role.py'), 'shortlist', domain_role],
                            capture_output=True, text=True, check=True)
    assert json.loads(normal.stdout)['result']['candidates'][0]['id'] == domain_role
    (tmp_path / 'references/roles/discovery.json').write_text('{}')
    failed = subprocess.run(command, capture_output=True, text=True)
    assert failed.returncode == 2 and json.loads(failed.stdout)['status'] == 'CONTENT_UNAVAILABLE'
