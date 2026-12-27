# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
# https://www.egothor.org
"""Registry intake, governance-free composition and captured identity boundaries."""
import copy
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
TOOLS = ROOT / '.ai/runtime/tools'
sys.path.insert(0, str(TOOLS))
import content_spec
import framework_registry as registry
import lifecycle as lc


@pytest.fixture(scope='module')
def content():
    """Share one enrolled DCS snapshot across the synthetic module cases."""
    return content_spec.ContentSpec()


def _module(ident='example.provenance', capability='control-mapping'):
    return {
        'schema': 'jai.module/1', 'id': ident, 'version': '1.0.0',
        'source': {'id': 'example.inventory', 'edition': '2026', 'reference': 'urn:example:inventory',
                   'scope': 'Asset provenance', 'availability': 'available', 'basis': 'guidance'},
        'category': 'overlay', 'capabilities': [capability], 'maintainer': 'Example',
        'license': 'BSD-4-Clause', 'origin': 'Synthetic fixture', 'claims': 'Advisory only',
        'support': 'implemented', 'approval': 'pending', 'requires': [], 'optional': [], 'conflicts': [],
        'excludes': [], 'applicability': {'jurisdictions': [], 'scopes': ['inventory']},
        'validator': None, 'mappings': [
            {'concept': 'inventory.provenance', 'unit': 'global.framework_applicability',
             'artifact': 'architecture-definition', 'roles': ['enterprise-architect'], 'types': [],
             'inputs': ['Inventory'], 'evidence': ['Asset source'], 'checks': ['Check ownership'],
             'cells': [], 'relations': [], 'guidance': 'Identify the inventory source.'}
        ]
    }


def _selection(*modules):
    return {'schema': 'jai.selection/1', 'profile': 'Inventory', 'scope': 'inventory',
            'jurisdiction': 'Example', 'bindings': [
                {'capability': module['capabilities'][0], 'id': module['id'], 'version': module['version'],
                 'edition': module['source']['edition'], 'digest': registry.digest(module),
                 'applicability': 'applicable', 'rationale': 'Verify ownership',
                 'authority': 'Inventory mandate', 'config': {}} for module in modules]}


def test_strict_json_and_canonical_digest(tmp_path):
    """Preserve normalized data and the exact local file ceiling."""
    path = tmp_path / 'input.json'
    path.write_bytes(b'{}' + b' ' * (2 * 1024 * 1024 - 2))
    assert registry.load(path) == {}
    path.write_bytes(path.read_bytes() + b' ')
    with pytest.raises(ValueError, match='2 MiB'):
        registry.load(path)
    assert registry.digest({'a': 'é', 'b': 1}) == registry.digest({'b': 1, 'a': 'e\u0301'})
    assert registry.digest([1, 2]) != registry.digest([2, 1])
    with pytest.raises(ValueError):
        registry.digest({'amount': 1.0})


@pytest.mark.parametrize('raw', [b'{"id":1,"id":2}', b'NaN', b'Infinity', b'1.0', b'!include file', b'\xff'])
def test_reject_unsafe_json(tmp_path, raw):
    path = tmp_path / 'untrusted.json'
    path.write_bytes(raw)
    with pytest.raises(ValueError):
        registry.load(path)


def test_reject_unsafe_paths(tmp_path):
    path = tmp_path / 'input.json'
    path.write_text('{}')
    link = tmp_path / 'link.json'
    link.symlink_to(path)
    for candidate in (link, tmp_path, tmp_path / '..' / tmp_path.name / path.name):
        with pytest.raises(ValueError, match='regular file'):
            registry.load(candidate)


def test_generated_overlay_index_is_exact(content):
    """Keep installed DCS registration bound to the exact module catalogue."""
    modules = registry.load(ROOT / '.ai/runtime/frameworks/modules.json')
    expected = registry.overlay_index(modules)
    assert content.registry['framework_overlays'] == expected
    assert registry.overlay_index(list(reversed(modules))) == expected
    with pytest.raises(ValueError, match='Duplicate module'):
        registry.overlay_index(modules + modules[:1])


@pytest.fixture(scope='module')
def composed(content):
    """Resolve the synthetic composition once for all role and DCS checks."""
    selection = registry.load(ROOT / '.ai/runtime/frameworks/examples/composed.json')
    return registry.resolve(selection, content=content)


@pytest.mark.parametrize('artifact', [
    'kind/risk-assessment', 'it-risk-manager:2', 'security-risk-and-opportunity-architect:1',
])
def test_effective_role_contract_preserves_dcs_and_adds_review(content, composed, artifact):
    """Bind the selected method to exact units without weakening the base contract."""
    from content_lint import _compiled_hash

    original = content.resolve(artifact)
    effective = content.resolve(artifact, methodology=composed)
    assert effective['compiled_spec_hash'] == _compiled_hash(effective)
    assert effective['resolution_hash'] != original['resolution_hash']
    assert effective['methodology']['digest'] == composed['digest']
    assert effective['methodology']['blockers'] == []
    assert effective['status'] == 'proposed'
    assert effective['production_ready'] is False
    active = {item['id']: item for item in effective['blueprint']['semantic_units']}
    assert len(active) == len(effective['blueprint']['semantic_units'])
    assert active['risk-assessment.scoring_method']['acceptance_predicate']['op'] == 'review'
    assert any('nist80030' in item['concept']
               for item in active['type/risk-assessment.evaluated_scenarios']['methodology'])
    for base in original['blueprint']['semantic_units']:
        unit = active[base['id']]
        assert base['acceptance_criteria'] == unit['acceptance_criteria'][:len(base['acceptance_criteria'])]
        assert base['obligation'] == unit['obligation']
        assert base['acceptance_predicate'] == unit['acceptance_predicate']


def test_unrelated_artifact_has_no_extra_obligations(content, composed):
    for artifact in ('it-risk-manager:1', 'enterprise-architect:1'):
        assert content.resolve(artifact, methodology=composed) == content.resolve(artifact)


def test_methodology_rejects_stale_dcs_and_overlay_metadata(content, composed, monkeypatch):
    monkeypatch.setitem(content.registry['framework_overlays']['jai.customer'], 'digest', '0' * 64)
    with pytest.raises(content_spec.SpecError, match='UNREGISTERED_FRAMEWORK'):
        content.resolve('it-risk-manager:2', methodology=composed)
    monkeypatch.undo()
    monkeypatch.setitem(content.specs['kind/risk-assessment'], 'purpose', 'Changed')
    with pytest.raises(content_spec.SpecError, match='STALE_FRAMEWORK_CONTRACT'):
        content.resolve('it-risk-manager:2', methodology=composed)


def _framework_model(result):
    payload = {'decision': 'Synthetic scope and mandate'}
    evidence = {'id': 'E-1', 'version': '1', 'payload': payload,
                'hash': content_spec.canonical_hash(payload), 'observed_at': '2026-01-01',
                'valid_until': '2026-12-31'}
    rows = [{**copy.deepcopy(reference), 'knowledge_status': 'known',
             'evidence_refs': ['E-1'], 'review': {'owner': 'Risk owner', 'change_trigger': 'Policy revision'}}
            for reference in result['methodology']['references']]
    return {'artifact_id': 'case:01', 'contract_id': result['artifact_id'],
            'document_kind': result['document_kind'], 'context': {},
            'compiled_spec_hash': result['compiled_spec_hash'], 'evaluation_date': '2026-04-01',
            'evidence': [evidence], 'semantic_units': {'framework_applicability': rows}}


@pytest.mark.parametrize('defect', ['abbreviated', 'authority', 'scope', 'rationale', 'evidence',
                                    'extra', 'source', 'method', 'owner', 'trigger', 'duplicate',
                                    'assumed', 'evidence_extra', 'tailoring'])
def test_framework_binding_requires_complete_consistent_context(content, composed, defect):
    from content_lint import evaluate

    result = content.resolve('it-risk-manager:2', methodology=composed)
    model = _framework_model(result)
    rows = model['semantic_units']['framework_applicability']
    row = rows[0]
    if defect == 'abbreviated':
        rows[0] = {key: row[key] for key in ('lock_digest', 'module', 'capability', 'edition',
                                             'module_digest', 'applicability', 'knowledge_status')}
    elif defect == 'extra':
        row['conformance'] = 'Certified'
    elif defect == 'evidence':
        row['evidence_refs'] = []
    elif defect == 'evidence_extra':
        row['evidence_refs'] = [{'id': 'E-1', 'version': '1', 'hash': model['evidence'][0]['hash'],
                                 'conformance': 'Certified'}]
    elif defect == 'assumed':
        row['knowledge_status'] = 'assumption'
    elif defect == 'tailoring':
        next(item for item in rows if item['capability'] == 'evaluation')['tailoring']['horizon_days'] = 90.0
    elif defect == 'source':
        row['source'] = {'reference': 'urn:other:source'}
    elif defect == 'method':
        row['method_mapping'] = []
    elif defect in ('owner', 'trigger'):
        row['review']['owner' if defect == 'owner' else 'change_trigger'] = ' '
    elif defect == 'duplicate':
        rows[1] = copy.deepcopy(row)
    else:
        row[defect] = 'Contradictory assertion'
    report = evaluate(model, result)
    assert any(item['rule_id'] == 'FRAMEWORK_BINDING_MISMATCH' for item in report['findings'])
    assert report['gate_verdict'] != 'CONTENT_PASS'


def test_cli_methodology_is_scoped_and_untrusted_output_rejected(content, composed, tmp_path):
    from content_lint import evaluate

    path = tmp_path / 'lock.json'
    path.write_bytes(lc.canonical(composed))
    command = [sys.executable, str(TOOLS / 'content_spec.py'), 'resolve', '--artifact-id', 'it-risk-manager:2',
               '--methodology', str(path)]
    result = lc.loads(subprocess.run(command, capture_output=True, check=True).stdout)
    assert result == content.resolve('it-risk-manager:2', methodology=composed)
    model = {'artifact_id': 'case:01', 'contract_id': result['artifact_id'],
             'document_kind': result['document_kind'], 'context': {},
             'compiled_spec_hash': result['compiled_spec_hash'], 'semantic_units': {}}
    report = evaluate(model, result)
    assert any(item['rule_id'] == 'FRAMEWORK_BINDING_MISMATCH' for item in report['findings'])
    model = _framework_model(result)
    report = evaluate(model, result)
    assert not any(item['rule_id'] == 'FRAMEWORK_BINDING_MISMATCH' for item in report['findings'])
    assert 'global.framework_applicability' in report['reviewer']['required_units']
    assert report['gate_verdict'] != 'CONTENT_PASS'
    model['semantic_units']['framework_applicability'][0]['lock_digest'] = '0' * 64
    result = content.resolve('it-risk-manager:2', methodology=composed)
    assert any(item['rule_id'] == 'FRAMEWORK_BINDING_MISMATCH' for item in evaluate(model, result)['findings'])


def test_pending_methodology_blocks_only_relevant_resolution(content, composed):
    selection = copy.deepcopy(composed['selection'])
    row = next(item for item in selection['bindings'] if item['capability'] == 'security-context')
    row['applicability'] = 'pending'
    lock = registry.resolve(selection, content=content)
    result = content.resolve('it-risk-manager:2', methodology=lock)
    assert result['methodology']['blockers']
    from content_lint import evaluate
    model = {'artifact_id': 'case:01', 'contract_id': result['artifact_id'],
             'document_kind': result['document_kind'], 'context': {},
             'compiled_spec_hash': result['compiled_spec_hash'], 'semantic_units': {}}
    report = evaluate(model, result)
    assert any(item['rule_id'] == 'FRAMEWORK_PENDING' for item in report['findings'])
    assert report['gate_verdict'] != 'CONTENT_PASS'
    assert content.resolve('enterprise-architect:1', methodology=lock) == content.resolve('enterprise-architect:1')


def test_non_risk_composition_and_replay(content, monkeypatch):
    origin = _module()
    consumer = _module('example.evidence', 'architecture')
    consumer['requires'] = [origin['id']]
    selection = _selection(origin, consumer)
    lock = registry.resolve(selection, [origin, consumer], content=content)
    assert lock['blockers'] == []
    assert lock['validators'] == {}
    assert len(lock['contracts']['architecture-definition']['units']) == 1
    assert len(list(registry.mappings(lock))) == 2
    assert registry.contracts(lock, role='enterprise-architect') == lock['contracts']
    assert registry.contracts(lock, coordinate='L1.why') == {}
    assert registry.contracts(lock, artifact='unrelated') == {}
    malformed = copy.deepcopy(lock)
    malformed['contracts'].clear()
    with pytest.raises(ValueError, match='Incomplete captured units'):
        registry.contracts(malformed)
    selection['bindings'].reverse()
    assert registry.resolve(selection, [consumer, origin], content=content) == lock
    origin['version'] = '2.0.0'
    with pytest.raises(ValueError, match='mismatch'):
        registry.resolve(selection, [consumer, origin], content=content)
    monkeypatch.setattr(registry, '_ROOT', Path('/unavailable'))
    registry.verify_lock(lock)
    lock['modules'][0]['claims'] = 'Changed'
    with pytest.raises(ValueError, match='digest mismatch'):
        registry.verify_lock(lock)
    lock['digest'] = registry.digest({key: value for key, value in lock.items() if key != 'digest'})
    with pytest.raises(ValueError, match='descriptor digest mismatch'):
        registry.verify_lock(lock)


def test_pending_and_excluded_have_no_active_mappings(content):
    one = _module()
    two = _module('example.uncertain', 'architecture')
    two['source']['availability'] = 'unavailable'
    selection = _selection(one, two)
    selection['bindings'][0]['applicability'] = 'excluded'
    selection['bindings'][1]['applicability'] = 'pending'
    lock = registry.resolve(selection, [one, two], content=content)
    assert len(lock['blockers']) == 2
    assert not list(registry.mappings(lock))
    assert [item['id'] for item, _ in registry.mappings(lock, include_pending=True)] == [two['id']]
    assert not lock['contracts']
    registry.verify_lock(lock)
    lock['registry_schema_digest'] = '0' * 64
    lock['digest'] = registry.digest({key: value for key, value in lock.items() if key != 'digest'})
    with pytest.raises(ValueError, match='Inconsistent methodology'):
        registry.verify_lock(lock)


@pytest.mark.parametrize('field,value', [
    ('schema', 'jai.module/2'), ('executable', 'evil.py'), ('validator', 'run/1'),
    ('support', 'candidate'), ('approval', 'approved'), ('capabilities', ['unknown']),
    ('id', '../manifest'), ('requires', ['absent.module']), ('version', 'latest'),
])
def test_reject_unsupported_descriptor(field, value):
    module = _module()
    module[field] = value
    with pytest.raises(ValueError):
        registry.resolve(_selection(module), [module])


@pytest.mark.parametrize('field,value', [
    ('id', 'example.unknown'), ('digest', '0' * 64), ('version', '2.0.0'),
    ('edition', '2027'), ('config', {'exec': 'shell'}), ('authority', ' '),
    ('applicability', 'assumed'),
])
def test_reject_unsupported_binding(field, value):
    module = _module()
    selection = _selection(module)
    selection['bindings'][0][field] = value
    with pytest.raises(ValueError):
        registry.resolve(selection, [module])


def test_reject_graph_and_provider_conflicts():
    one = _module()
    other = _module('example.other')
    with pytest.raises(ValueError, match='Duplicate module'):
        registry.resolve(_selection(one), [one, copy.deepcopy(one)])
    with pytest.raises(ValueError, match='one provider'):
        registry.resolve(_selection(one, other), [one, other])
    other['capabilities'] = ['architecture']
    other['requires'] = [one['id']]
    with pytest.raises(ValueError, match='explicitly bind'):
        registry.resolve(_selection(other), [one, other])
    one['requires'] = [other['id']]
    with pytest.raises(ValueError, match='cycle'):
        registry.resolve(_selection(one, other), [one, other])
    one['requires'] = []
    one['conflicts'] = [other['id']]
    with pytest.raises(ValueError, match='conflicts'):
        registry.resolve(_selection(one, other), [one, other])


@pytest.mark.parametrize('field,value', [
    ('artifact', 'absent'), ('unit', 'absent'), ('roles', ['absent']),
    ('types', ['absent']), ('relations', ['absent']), ('cells', ['L7.what']),
])
def test_reject_broken_references(content, field, value):
    module = _module()
    module['mappings'][0][field] = value
    with pytest.raises(ValueError):
        registry.resolve(_selection(module), [module], content=content)


def test_cli_exposes_exact_local_identity_and_fails_closed(tmp_path):
    command = [sys.executable, str(TOOLS / 'framework_registry.py')]
    result = subprocess.run([*command, 'list'], capture_output=True, check=True)
    catalogue = lc.loads(result.stdout)
    assert all(item['digest'] == registry.digest(item['module']) for item in catalogue)
    assert all(item['module']['approval'] == 'pending' for item in catalogue)
    path = tmp_path / 'bad.json'
    path.write_text('{"scope":"first","scope":"second"}')
    invalid = subprocess.run([*command, 'resolve', str(path)], capture_output=True, check=False)
    assert invalid.returncode == 2
    assert not invalid.stdout
    assert b'duplicate' in invalid.stderr
