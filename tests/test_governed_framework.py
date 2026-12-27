# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Verify scoped methodology admission, evidence and trace reconciliation."""

import copy
from pathlib import Path
import sys

import pytest

TOOLS = Path(__file__).resolve().parents[1] / '.ai/runtime/tools'
sys.path.insert(0, str(TOOLS))
import governed_framework as framework
import governed_routing as routing
import lifecycle as lc
import sabsa_baseline

EXAMPLES = TOOLS.parent / 'frameworks/examples'


@pytest.fixture(scope='module')
def methodology():
    return framework.resolve_selection((EXAMPLES / 'native.json').read_bytes())


@pytest.fixture
def contract(methodology):
    selected = sabsa_baseline.compile_baseline()
    framework.enroll(selected, methodology)
    return selected


def _contribution(cell, evidence='source'):
    projection = cell['framework']
    return {'format': 'jai.sabsa-risk-cell/1', 'digest': projection['digest'],
            'coordinate': projection['coordinate'], 'contributions': {
                mapping['concept']: {'status': 'supported', 'artefact': 'pilot-artefact',
                    'refs': {kind: [kind + '-001'] for kind in mapping['types']},
                    'evidence': [evidence], 'rationale': 'The pilot charter supports this bounded design.'}
                for mapping in projection['mappings']}}


def test_explicit_selection_rejects_duplicate_and_unbounded_input():
    with pytest.raises(ValueError, match='duplicate'):
        framework.resolve_selection(b'{"profile":1,"profile":2}')
    with pytest.raises(ValueError, match='2 MiB'):
        framework.resolve_selection(b' ' * (2 * 1024 * 1024 + 1))


def test_combined_profile_retains_sabsa_trace_without_competing_lifecycle(contract):
    """External lifecycle guidance cannot remove the architectural contribution."""
    raw = (EXAMPLES / 'composed.json').read_bytes()
    selection = lc.loads(raw)
    method = framework.resolve_selection(raw)
    combined = sabsa_baseline.compile_baseline()
    framework.enroll(combined, method)
    direct = {key for key, cell in contract['cells'].items() if cell['framework']['mode'] == 'direct'}
    assert direct == {key for key, cell in combined['cells'].items() if cell['framework']['mode'] == 'direct'}
    assert len(direct) == 12
    assert {kind for cell in combined['cells'].values()
            for mapping in cell['framework'].get('mappings', []) for kind in mapping['types']} >= {
                'BD', 'BA', 'RO', 'CO', 'PL', 'SS', 'SM', 'SC', 'EV', 'ME', 'RM'}
    selection['bindings'] = [row for row in selection['bindings'] if row['capability'] != 'architecture']
    with pytest.raises(ValueError, match='architecture binding'):
        framework.resolve_selection(lc.canonical(selection))


def test_combined_component_exclusion_needs_entitled_owner_and_baseline_disposition():
    """A service-only pilot may defer component design under an attributable scope decision."""
    from test_sabsa_baseline import make_envelope

    method = framework.resolve_selection((EXAMPLES / 'composed.json').read_bytes())
    contract = sabsa_baseline.compile_baseline()
    framework.enroll(contract, method)
    cell = contract['cells']['L5.how']
    envelope = make_envelope(cell, source='scope-decision')
    envelope['scope'] = cell['framework']['scope']
    rationale = 'The owner limited this service pilot to logical routing options before hardware selection.'
    disposition = next(item for item in envelope['assessments'] if item['type'] == 'implementation-components')
    disposition.update(applicability='not-applicable', delivery='not-required', justification=rationale)
    baseline = sabsa_baseline.validate_delivery(
        cell, envelope, allowed_source_refs={'scope-decision'}, expected_scope='default')
    contribution = _contribution(cell, 'scope-decision')
    entry = contribution['contributions']['sabsa.component']
    entry.update(status='not-applicable', artefact=None, refs={'SC': []}, rationale=rationale)
    authority = {'kind': 'authority', 'id': 'pilot-owner'}
    records = {'scope-decision': {'source_role': 'input', 'owner': authority, 'origin': authority}}

    def admit():
        return framework.validate_answer(method, cell, baseline, [lc.canonical(contribution)],
                                         set(records), set(), records)

    assert not admit()['blocking']
    records['scope-decision']['origin'] = {'kind': 'assignment'}
    assert admit()['blocking']
    records['scope-decision']['origin'] = authority
    entry['refs']['SC'].append('SC-001')
    with pytest.raises(ValueError, match='excluded contribution'):
        admit()


def test_all_cells_use_enrolled_scope_and_only_direct_cells_receive_contracts(contract):
    framework.validate_enrollment(contract, None)
    matrix = {key: cell['framework'] for key, cell in contract['cells'].items()}
    assert set(matrix) == set(sabsa_baseline.COORDINATES)
    assert {row['digest'] for row in matrix.values()} == {contract['methodology']['lock']['digest']}
    assert matrix['L1.what']['mode'] == 'direct'
    assert matrix['L6.why']['report_schema'] == contract['methodology']['schemas']['report']
    assert any(row['mode'] == 'dependent' for row in matrix.values())
    assert all(('schema' in row) == (row['mode'] == 'direct') for row in matrix.values())
    with pytest.raises(ValueError, match='scope'):
        framework.validate_enrollment(contract, {'scope': 'Different scope'})
    matrix['L1.what']['criterion']['statement'] = 'Allow an unexamined claim.'
    with pytest.raises(ValueError, match='projection'):
        framework.validate_enrollment(contract, None)


def test_raw_contract_and_rehashed_lock_cannot_replace_the_enrolled_method(contract):
    with pytest.raises(ValueError, match='explicit selection'):
        routing.enroll_sabsa_contract(lc.canonical(contract))
    changed = copy.deepcopy(contract['methodology'])
    changed['lock']['modules'][0]['claims'] = 'Approved by policy.'
    with pytest.raises(ValueError, match='digest'):
        framework.enroll(sabsa_baseline.compile_baseline(), changed)
    changed['lock']['digest'] = framework.framework_registry.digest({
        key: value for key, value in changed['lock'].items() if key != 'digest'})
    contract['methodology'] = changed
    with pytest.raises(ValueError, match='installed selection'):
        framework.validate_enrollment(contract, None)


def test_setter_cannot_omit_or_change_direct_review_criterion(contract):
    cell = contract['cells']['L1.what']
    criterion = cell['framework']['criterion']
    framework.require_criterion(cell, [dict(criterion, requirement={'version_id': 'source'})])
    with pytest.raises(lc.ERROR, match='criterion'):
        framework.require_criterion(cell, [])
    with pytest.raises(lc.ERROR, match='criterion'):
        framework.require_criterion(cell, [dict(criterion, statement='Omit evidence checks.')])
    framework.require_criterion({}, [])


def test_cell_checks_entitled_evidence_and_pending_obligations(contract):
    cell = contract['cells']['L1.what']
    material = _contribution(cell)
    baseline = {'scope': cell['framework']['scope'],
                'artefacts': [{'id': 'pilot-artefact', 'type': 'business-objectives'}],
                'assessments': []}

    def assess(*materials):
        return framework.validate_answer(contract['methodology'], cell, baseline,
            [lc.canonical(value) for value in materials], {'source'}, set(), {})

    assert assess()['blocking']
    assert not assess(material)['blocking']
    with pytest.raises(ValueError, match='Competing'):
        assess(material, material)
    with pytest.raises(ValueError, match='digest'):
        assess(dict(material, digest='stale'))
    first = next(iter(material['contributions'].values()))
    first['evidence'] = ['unentitled']
    with pytest.raises(ValueError, match='supplied basis'):
        assess(material)
    first.update(evidence=['source'], status='pending')
    assert assess(material)['blocking']
    first.update(status='supported', artefact='missing')
    with pytest.raises(ValueError, match='artefact'):
        assess(material)


def test_trace_reconciliation_requires_current_method_and_typed_targets(contract):
    cell = contract['cells']['L1.what']
    contribution = _contribution(cell)
    digest = contribution['digest']
    report = {'digest': digest, 'identities': {'BD': ['BD-001']}}
    cells = {'L1.what': {'assessment': {'framework': contribution}},
             'L6.why': {'assessment': {'framework': report}}}
    assert not framework.reconcile(cells, digest)
    assert framework.reconcile(cells, 'stale')
    report['identities']['BD'].append('BD-002')
    assert framework.reconcile(cells, digest)
    report['identities']['BD'] = ['BD-002']
    assert framework.reconcile(cells, digest)


@pytest.mark.parametrize('name', ['native', 'composed', 'customer'])
def test_residual_projection_requires_an_exact_contextual_register_for_each_risk_mapping(name):
    method = framework.resolve_selection((EXAMPLES / (name + '.json')).read_bytes())
    contract = sabsa_baseline.compile_baseline()
    framework.enroll(contract, method)
    projection = contract['cells']['L6.why']['framework']
    mappings = {item['concept'] for item in projection['mappings'] if item['types'] == ['RO']}
    assert mappings
    assert projection['upstream_targets'] == {concept: 'L1.why' for concept in mappings}
    requirements = projection['schema']['properties']['contributions']['properties']
    assert all('upstream_product' in requirements[name]['required'] for name in mappings)


def test_reassessment_binds_exact_source_versions_observations_and_decisions(contract):
    cell = contract['cells']['L6.why']
    projection = cell['framework']
    report = lc.loads((EXAMPLES / 'native-report.json').read_bytes())
    entries = {item['kind']: item for item in report['evidence']}
    records = {item['id']: {'owner': {'kind': 'authority'}, 'origin': {'kind': 'authority'},
               'material': [item['blob']], 'source_role': 'input'} for item in entries.values()}
    contribution = _contribution(cell, entries['source']['id'])
    baseline = {'scope': projection['scope'], 'artefacts': [],
                'assessments': [{'applicability': 'not-applicable', 'type': kind,
                                 'source_refs': [entries['source']['id']]}
                                for kind in ('operational-risk', 'exception-management')]}
    earlier = _contribution(contract['cells']['L1.why'], entries['source']['id'])
    scenario_ids = sorted(item['id'] for item in report['scenarios'])
    for row in earlier['contributions'].values():
        row['refs']['RO'] = scenario_ids
    upstream = {'prior-answer': {'coordinate': 'L1.why', 'framework': earlier,
                                 'artefacts': [{'id': 'pilot-artefact', 'type': 'risk-opportunity-register'}]}}
    for row in contribution['contributions'].values():
        if 'RO' in row['refs']:
            row.update(upstream_product='prior-answer', refs={'RO': scenario_ids})
        else:
            row.update(status='not-applicable', artefact=None, refs={'EX': []},
                       rationale='The service owner recorded no exception for this design.')

    def assess(observed):
        return framework.validate_answer(contract['methodology'], cell, baseline,
            [lc.canonical(contribution), lc.canonical(report)], set(records), observed, records, upstream=upstream)

    observed = {entries['operation']['id']}
    checked = assess(observed)
    assert checked['assessment']['status'] == 'complete'
    assert not checked['blocking']
    cells = {'L1.why': {'product': {'version_id': 'prior-answer'}, 'assessment': upstream['prior-answer']},
             'L6.why': {'assessment': {'framework': checked}}}
    assert not framework.reconcile(cells, projection['digest'])
    cells['L1.why']['product']['version_id'] = 'revised-answer'
    assert any('stale upstream' in item for item in framework.reconcile(cells, projection['digest']))
    residual = contribution['contributions']['sabsa.residual']
    residual['upstream_product'] = 'another-answer'
    with pytest.raises(ValueError, match='upstream'):
        assess(observed)
    residual['upstream_product'] = 'prior-answer'
    residual['refs'] = {'RO': ['RO-001']}
    with pytest.raises(ValueError, match='scenario'):
        assess(observed)
    residual['refs'] = {'RO': scenario_ids}
    residual['artefact'] = 'unrelated-exception'
    baseline['artefacts'].append({'id': 'unrelated-exception', 'type': 'exception-management'})
    with pytest.raises(ValueError, match='upstream'):
        assess(observed)
    residual['artefact'] = 'pilot-artefact'
    with pytest.raises(ValueError, match='observation versions'):
        assess(set())
    records[entries['decision']['id']]['owner'] = {'kind': 'assignment'}
    with pytest.raises(ValueError, match='authority-owned'):
        assess(observed)
    records[entries['decision']['id']]['owner'] = {'kind': 'authority'}
    records[entries['source']['id']]['material'] = ['another-blob']
    with pytest.raises(ValueError, match='exact source version'):
        assess(observed)
