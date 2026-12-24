# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Deterministic tests of the pinned evidence-bounded delivery contract."""

import copy
import json
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '.ai/runtime/tools'))

import sabsa_baseline as baseline


@pytest.fixture(scope='module')
def contract():
    return baseline.compile_baseline()


def make_envelope(cell, source='source-example', *, use_scope='default'):
    """Return a limited-input envelope recording genuine unresolved applicability."""
    specification = cell['baseline']['specification']
    types = baseline._artefact_types(specification)
    envelope = {
        'format': baseline.FORMAT,
        'cell_id': cell['cell_id'],
        'profile_version': cell['baseline']['profile_version'],
        'profile_digest': cell['baseline']['profile_digest'],
        'use_scope': use_scope,
        'scope': 'Reading service in the fictional pilot branch',
        'purpose': 'Explore candidate controls and limitations for the reading service',
        'stage': 'exploration',
        'scope_source_refs': [source],
        'inventory_basis': 'partial',
        'required_types': [],
        'subjects': [], 'assessments': [], 'artefacts': [], 'gaps': [], 'relations': [],
    }
    for key in types:
        gap = 'gap-' + key
        envelope['assessments'].append({'type': key, 'subjects': [], 'applicability': 'undetermined',
            'sufficiency': 'undetermined', 'delivery': 'undetermined-applicability',
            'justification': 'The pilot brief does not identify subjects for this concern.',
            'source_refs': [source], 'artefacts': [], 'gaps': [gap]})
        envelope['gaps'].append({'id': gap, 'severity': 'informational', 'kind': 'information', 'affected_types': [key], 'subjects': [],
            'missing_information': 'The pilot brief does not describe this concern.',
            'consequence': 'The concern may require further activity if the scope is confirmed.',
            'affected_use': 'Exploratory analysis of the fictional pilot',
            'remediation': 'Review the service charter during discovery.', 'responsibility': None, 'source_refs': [source]})
    return envelope


def _provenance(status='proposed'):
    return {'status': status, 'source_refs': ['source-example'],
            'rationale': 'The fictional pilot charter supports this design proposal.'}


def _complete(cell, kind=None, *, partial=False):
    envelope = make_envelope(cell)
    types = baseline._artefact_types(cell['baseline']['specification'])
    key = kind or next(iter(types))
    spec = types[key]
    envelope['subjects'].append({'id': 'pilot-service', 'title': 'Pilot reading service', 'concerns': [key],
                                 'provenance': _provenance('reported')})
    row = next(item for item in envelope['assessments'] if item['type'] == key)
    row.update(subjects=['pilot-service'], applicability='applicable',
               sufficiency='partial' if partial else 'sufficient', delivery='partial' if partial else 'complete',
               justification='This concern is applicable to the chartered pilot service.', artefacts=['pilot-artefact'])
    gap_id = row['gaps'][0]
    if partial:
        next(item for item in envelope['gaps'] if item['id'] == gap_id)['subjects'] = ['pilot-service']
    else:
        envelope['gaps'] = [gap for gap in envelope['gaps'] if gap['id'] != gap_id]
        row['gaps'] = []
    fields = spec['partial_required_properties'] if partial else spec['required_properties']
    artefact = {'id': 'pilot-artefact', 'type': key, 'subjects': ['pilot-service'], 'revision': 'proposal-1',
                'properties': {field: {'value': 'Fictional specification for the pilot ' + field,
                                       'provenance': _provenance()} for field in fields},
                'conditional_dispositions': {}, 'lifecycle': 'target', 'claim': 'design',
                'justification': 'The charter identifies a legitimate design task for the pilot service.',
                'source_refs': ['source-example'], 'gaps': [gap_id] if partial else []}
    if not partial:
        # The fictional fixture exercises field presence, not the semantic
        # judgment that any actual requirement is appropriately excluded.
        artefact['conditional_dispositions'] = {field: {'result': 'not-applicable',
            'justification': 'The fictional pilot charter excludes this conditional requirement.',
            'source_refs': ['source-example']} for field in spec['conditional_properties']}
    envelope['artefacts'].append(artefact)
    upstream = cell['baseline']['specification']['relationships']['upstream']
    if upstream:
        envelope['relations'].append({'id': 'proposal-link', 'from_artefact': 'pilot-artefact',
             'target_cell': upstream[0], 'target_artefact': 'related-pilot-design', 'target_product': None,
             'type': 'refines', 'status': 'proposed', 'rationale': 'The dependency will be resolved during design integration.',
             'source_refs': ['source-example'], 'gaps': []})
    return envelope


def _validate(cell, envelope):
    return baseline.validate_delivery(cell, envelope, allowed_source_refs={'source-example'}, expected_scope='default')


@pytest.mark.parametrize('coordinate', baseline.COORDINATES)
def test_every_cell_accepts_meaningful_complete_and_partial_records(contract, coordinate):
    cell = contract['cells'][coordinate]
    complete = _validate(cell, _complete(cell))
    partial = _validate(cell, _complete(cell, partial=True))
    assert complete['assessment_coverage']['assessed'] == complete['assessment_coverage']['catalogue']
    assert complete['delivery_counts']['complete'] == 1
    assert partial['delivery_counts']['partial'] == 1
    assert not complete['blocking'] and not partial['blocking']
    baseline.require_admissible(partial)


@pytest.mark.parametrize('coordinate', baseline.COORDINATES)
def test_every_cell_rejects_all_unjustified_omissions_and_placeholders(contract, coordinate):
    cell = contract['cells'][coordinate]
    for kind, specification in baseline._artefact_types(cell['baseline']['specification']).items():
        envelope = _complete(cell, kind)
        assert _validate(cell, envelope)['delivery_counts']['complete'] == 1
        for field in specification['required_properties']:
            broken = copy.deepcopy(envelope)
            del broken['artefacts'][0]['properties'][field]
            with pytest.raises(ValueError, match='lacks required content'):
                _validate(cell, broken)
            broken = copy.deepcopy(envelope)
            broken['artefacts'][0]['properties'][field]['value'] = 'N/A'
            with pytest.raises(ValueError, match='substantive content'):
                _validate(cell, broken)
        for field in specification['conditional_properties']:
            broken = copy.deepcopy(envelope)
            del broken['artefacts'][0]['conditional_dispositions'][field]
            with pytest.raises(ValueError, match='lacks required content'):
                _validate(cell, broken)
        broken = copy.deepcopy(envelope)
        broken['artefacts'][0]['properties'].clear()
        with pytest.raises(ValueError):
            _validate(cell, broken)
        partial = _complete(cell, kind, partial=True)
        for field in specification['partial_required_properties']:
            broken = copy.deepcopy(partial)
            del broken['artefacts'][0]['properties'][field]
            with pytest.raises(ValueError, match='minimum useful'):
                _validate(cell, broken)


@pytest.mark.parametrize('coordinate', baseline.COORDINATES)
def test_every_cell_distinguishes_absent_undetermined_excluded_and_outside_scope(contract, coordinate):
    cell = contract['cells'][coordinate]
    envelope = make_envelope(cell)
    assert _validate(cell, envelope)['delivery_counts']['undetermined-applicability'] == len(envelope['assessments'])
    first = envelope['assessments'][0]
    first.update(applicability='applicable', sufficiency='insufficient', delivery='insufficient-information')
    assert _validate(cell, envelope)['delivery_counts']['insufficient-information'] == 1
    first['sufficiency'] = 'sufficient'
    with pytest.raises(ValueError, match='cannot be omitted'):
        _validate(cell, envelope)
    first.update(applicability='not-applicable', sufficiency='undetermined', delivery='not-required')
    assert _validate(cell, envelope)['delivery_counts']['not-required'] == 1
    first['source_refs'] = []
    with pytest.raises(ValueError, match='source references'):
        _validate(cell, envelope)
    first.update(applicability='outside-scope', source_refs=['source-example'])
    assert _validate(cell, envelope)['delivery_counts']['not-required'] == 1
    envelope['required_types'] = [first['type']]
    with pytest.raises(ValueError, match='Mandatory project artefact'):
        baseline.require_admissible(_validate(cell, envelope))


@pytest.mark.parametrize('coordinate', baseline.COORDINATES)
def test_every_cell_checks_subject_coverage_and_relation_integrity(contract, coordinate):
    cell = contract['cells'][coordinate]
    envelope = _complete(cell)
    second = copy.deepcopy(envelope['subjects'][0])
    second['id'] = 'second-pilot-service'
    envelope['subjects'].append(second)
    with pytest.raises(ValueError, match='lacks an assessment'):
        _validate(cell, envelope)
    envelope = _complete(cell)
    row = envelope['assessments'][0]
    row['subjects'] = []
    with pytest.raises(ValueError, match='must name its identifiable subject'):
        _validate(cell, envelope)
    envelope = _complete(cell)
    envelope['relations'].append({'id': 'bad-link', 'from_artefact': 'pilot-artefact',
         'target_cell': coordinate, 'target_artefact': 'absent-artefact', 'target_product': None,
         'type': 'refines', 'status': 'verified', 'rationale': 'Claimed link to a missing local subject.',
         'source_refs': ['source-example'], 'gaps': []})
    with pytest.raises(ValueError, match='unavailable identity'):
        _validate(cell, envelope)


def test_exact_scope_sources_version_and_single_material_envelope(contract):
    cell = contract['cells']['L1.what']
    envelope = _complete(cell)
    report = baseline.validate_material(cell, [b'Architecture narrative.', json.dumps(envelope).encode()],
        allowed_source_refs={'source-example'}, expected_scope='default')
    assert report['source_references_checked']
    for key, value in (('profile_digest', 'b' * 64), ('profile_version', 'previous'), ('use_scope', 'foreign')):
        broken = copy.deepcopy(envelope)
        broken[key] = value
        with pytest.raises(ValueError):
            _validate(cell, broken)
    broken = copy.deepcopy(envelope)
    broken['artefacts'][0]['properties'][next(iter(broken['artefacts'][0]['properties']))]['provenance']['source_refs'] = ['forged-source']
    with pytest.raises(ValueError, match='outside the supplied basis'):
        _validate(cell, broken)
    with pytest.raises(ValueError, match='exactly one'):
        baseline.validate_material(cell, [json.dumps(envelope).encode()] * 2)


def test_operational_claim_needs_observed_evidence_and_stage(contract):
    cell = contract['cells']['L6.how']
    envelope = _complete(cell)
    assert _validate(cell, envelope)['delivery_counts']['complete'] == 1
    artefact = envelope['artefacts'][0]
    artefact.update(claim='operational-effectiveness', lifecycle='assurance')
    with pytest.raises(ValueError, match='delivery stage'):
        _validate(cell, envelope)
    envelope['stage'] = 'operational-assurance'
    with pytest.raises(ValueError, match='observed property'):
        _validate(cell, envelope)
    property_value = next(iter(artefact['properties'].values()))
    property_value['provenance'] = _provenance('observed')
    property_value['provenance']['source_refs'] = []
    with pytest.raises(ValueError, match='source references'):
        _validate(cell, envelope)
    property_value['provenance']['source_refs'] = ['source-example']
    assert _validate(cell, envelope)['artefacts'][0]['claim'] == 'operational-effectiveness'


def test_custom_contract_preserves_content_and_cannot_replace_baseline(contract):
    custom = copy.deepcopy(contract)
    cell = custom['cells']['L1.what']
    cell.update(assignment='Specific client requirement', baseline={'profile_digest': 'fake'}, common_schema={'type': 'object'})
    merged = baseline.merge_baseline(custom)
    assert merged['cells']['L1.what']['assignment'] == 'Specific client requirement'
    assert merged['cells']['L1.what']['baseline']['profile_digest'] == contract['cells']['L1.what']['baseline']['profile_digest']
    envelope = make_envelope(merged['cells']['L1.what'])
    assert _validate(merged['cells']['L1.what'], envelope)['structural_valid']
    envelope['scope'] = ''
    with pytest.raises(ValueError):
        _validate(merged['cells']['L1.what'], envelope)


@pytest.mark.parametrize(('value', 'error'), [
    ({'kind': 'duration', 'value': 12, 'unit': 'percent'}, 'invalid duration'),
    ({'kind': 'duration', 'value': -1, 'unit': 's'}, 'invalid duration'),
    ({'kind': 'thresholds', 'unit': '%', 'direction': 'higher-is-better', 'target': 95, 'warning': 99, 'breach': 90}, 'threshold ordering'),
    ({'kind': 'measurement', 'unit': 'count', 'aggregation': 'meaningless', 'method': 'Count actual completed requests.'}, 'invalid aggregation'),
    ({'kind': 'duration-range', 'minimum': 15, 'maximum': 5, 'unit': 'min'}, 'invalid duration ordering'),
    ({'kind': 'time-budget', 'required_duration': 20, 'timeout': 10, 'total_budget': 60, 'unit': 's'}, 'invalid duration ordering'),
])
def test_structured_measurement_and_timing_constraints(contract, value, error):
    cell = contract['cells']['L6.how']
    envelope = _complete(cell)
    envelope['artefacts'][0]['properties']['specific_quantity'] = {'value': value, 'provenance': _provenance()}
    with pytest.raises(ValueError, match=error):
        _validate(cell, envelope)


def test_design_measurement_can_omit_actual_observation_but_effectiveness_cannot(contract):
    cell = contract['cells']['L6.how']
    envelope = _complete(cell, 'assurance-measurements')
    assert _validate(cell, envelope)['delivery_counts']['complete'] == 1
    envelope['stage'] = 'operational-assurance'
    artefact = envelope['artefacts'][0]
    artefact.update(lifecycle='assurance', claim='operational-effectiveness')
    artefact['properties']['metric']['provenance'] = _provenance('observed')
    with pytest.raises(ValueError, match='actual observation'):
        _validate(cell, envelope)
    artefact['conditional_dispositions'].pop('actual_observation')
    artefact['properties']['actual_observation'] = {'value': 'The pilot observed 24 completed requests.',
        'provenance': _provenance('proposed')}
    with pytest.raises(ValueError, match='observed provenance'):
        _validate(cell, envelope)
    artefact['properties']['actual_observation']['provenance'] = _provenance('observed')
    assert _validate(cell, envelope)['artefacts'][0]['claim'] == 'operational-effectiveness'


def test_related_measurement_units_and_observed_target_are_distinct(contract):
    cell = contract['cells']['L2.what']
    envelope = _complete(cell, 'business-attributes-profile')
    artefact = envelope['artefacts'][0]
    artefact['properties']['measurement'] = {'value': {'kind': 'measurement', 'unit': 'requests',
        'aggregation': 'count', 'method': 'Count verified requests per observation window.'}, 'provenance': _provenance()}
    target = {'value': {'kind': 'quantity', 'value': 12, 'unit': 'minutes'}, 'provenance': _provenance()}
    artefact['properties']['target'] = target
    with pytest.raises(ValueError, match='inconsistent units'):
        _validate(cell, envelope)
    target['value']['unit'] = 'requests'
    assert _validate(cell, envelope)['delivery_counts']['complete'] == 1
    target['provenance'] = _provenance('observed')
    with pytest.raises(ValueError, match='target or threshold'):
        _validate(cell, envelope)


def test_explicit_exception_authority_and_expiry_use_controlled_time(contract):
    cell = contract['cells']['L6.why']
    envelope = _complete(cell)
    exception = {'kind': 'exception', 'status': 'proposed'}
    artefact = envelope['artefacts'][0]
    artefact['properties']['specific_exception'] = {'value': exception, 'provenance': _provenance()}
    assert _validate(cell, envelope)['delivery_counts']['complete'] == 1
    exception.update(status='authorized', authorization_ref='authority-record', expires_at_ms=2000)
    with pytest.raises(ValueError, match='assessment time'):
        _validate(cell, envelope)
    with pytest.raises(ValueError, match='independently established exception authorization'):
        baseline.validate_delivery(cell, envelope, assessed_at_ms=1000)
    assert baseline.validate_delivery(cell, envelope, assessed_at_ms=1000,
        authorized_exception_refs={'authority-record'})['structural_valid']
    with pytest.raises(ValueError, match='expired exception'):
        baseline.validate_delivery(cell, envelope, assessed_at_ms=2000,
            authorized_exception_refs={'authority-record'})
    exception['status'] = 'expired'
    assert baseline.validate_delivery(cell, envelope, assessed_at_ms=2000)['structural_valid']


@pytest.mark.parametrize('placeholder', [True, False, 120, 'To be determined later', 'TBD after the meeting', 'unknown at present'])
def test_generic_scalar_and_delayed_placeholders_cannot_claim_complete_content(contract, placeholder):
    cell = contract['cells']['L1.what']
    envelope = _complete(cell)
    prop = next(iter(envelope['artefacts'][0]['properties'].values()))
    prop['value'] = placeholder
    with pytest.raises(ValueError, match='substantive'):
        _validate(cell, envelope)


def test_missing_downstream_justification_requires_an_affected_traceability_gap(contract):
    cell = contract['cells']['L2.what']
    envelope = _complete(cell, partial=True)
    envelope['relations'].clear()
    with pytest.raises(ValueError, match='explicit traceability gap'):
        _validate(cell, envelope)
    artefact = envelope['artefacts'][0]
    gap = next(item for item in envelope['gaps'] if item['id'] == artefact['gaps'][0])
    gap['kind'] = 'traceability'
    gap['trace'] = {'direction': 'backward', 'target_cells': ['L1.what']}
    assert _validate(cell, envelope)['delivery_counts']['partial'] == 1
    envelope['relations'].append({'id': 'unresolved-link', 'from_artefact': artefact['id'],
        'target_cell': 'L1.what', 'target_artefact': 'unknown-objective', 'target_product': None,
        'type': 'refines', 'status': 'unresolved', 'rationale': 'The exact objective identifier remains unresolved.',
        'source_refs': ['source-example'], 'gaps': [gap['id']]})
    assert _validate(cell, envelope)['relations'][0]['status'] == 'unresolved'
    gap['kind'] = 'information'
    del gap['trace']
    with pytest.raises(ValueError, match='traceability gap'):
        _validate(cell, envelope)


def test_observed_value_must_trace_to_identified_actual_evidence_when_available(contract):
    cell = contract['cells']['L1.what']
    envelope = _complete(cell)
    prop = next(iter(envelope['artefacts'][0]['properties'].values()))
    prop['provenance'] = _provenance('observed')
    with pytest.raises(ValueError, match='verified evidence basis'):
        baseline.validate_delivery(cell, envelope, observed_source_refs={'actual-evidence'},
            allowed_source_refs={'source-example', 'actual-evidence'})
    prop['provenance']['source_refs'].append('actual-evidence')
    report = baseline.validate_delivery(cell, envelope, observed_source_refs={'actual-evidence'},
        allowed_source_refs={'source-example', 'actual-evidence'})
    assert report['artefacts'][0]['observed_source_refs'] == ['actual-evidence']
    assert report['observed_evidence_references_checked']


def test_captured_baseline_schema_cannot_be_weakened(contract):
    cell = copy.deepcopy(contract['cells']['L1.what'])
    envelope = make_envelope(cell)
    cell['common_schema'] = {'type': 'object'}
    with pytest.raises(ValueError, match='schema differs'):
        _validate(cell, envelope)


def test_delivery_scope_validates_known_obligations_and_provisional_boundary(contract):
    import governed_routing as routing

    scope = {'format': 'jai.sabsa-engagement-scope/1', 'scope': 'Reading service in the pilot branch',
        'purpose': 'Conceptual assessment of the pilot', 'stage': 'conceptual',
        'required_types': {'L2.what': ['business-attributes-profile']},
        'subjects': {'L2.what': {'pilot-service': ['business-attributes-profile']}}}
    assert routing.delivery_scope(json.dumps(scope).encode(), contract) == scope
    assert routing.delivery_scope(None, contract) is None
    scope['required_types']['L2.what'].append('invented-type')
    with pytest.raises(ValueError, match='Invalid explicit SABSA obligations'):
        routing.delivery_scope(json.dumps(scope).encode(), contract)


@pytest.mark.parametrize('placeholder', [{'value': True}, {'kind': 'arbitrary', 'value': True},
                                         {'nested': {'value': False}}, [True, False], {'id': 'placeholder-id'},
                                         {'value': 'To be determined later'}])
def test_generic_nested_placeholders_cannot_claim_substantive_content(contract, placeholder):
    cell = contract['cells']['L1.what']
    envelope = _complete(cell)
    prop = next(iter(envelope['artefacts'][0]['properties'].values()))
    prop['value'] = placeholder
    with pytest.raises(ValueError, match='substantive'):
        _validate(cell, envelope)


def test_substantive_nested_record_preserves_configuration_and_validates_typed_values(contract):
    cell = contract['cells']['L1.what']
    envelope = _complete(cell)
    prop = next(iter(envelope['artefacts'][0]['properties'].values()))
    prop['value'] = {'description': 'The pilot must preserve loan service access during maintenance.',
                     'enabled': True, 'limits': [{'kind': 'duration', 'value': 12, 'unit': 'min'}]}
    assert _validate(cell, envelope)['delivery_counts']['complete'] == 1
    prop['value']['limits'][0]['unit'] = 'users'
    with pytest.raises(ValueError, match='invalid duration'):
        _validate(cell, envelope)
    prop['value']['limits'][0] = {'kind': 'observation', 'value': 12, 'unit': 'min'}
    with pytest.raises(ValueError, match='observed provenance'):
        _validate(cell, envelope)
    prop['value']['limits'][0] = {'kind': 'measurement', 'unit': 'count', 'aggregation': 'none',
                                 'method': 'Report individual observed request counts.'}
    assert _validate(cell, envelope)['delivery_counts']['complete'] == 1


def test_forward_trace_gap_and_exact_assessment_dispositions_are_reported(contract):
    cell = contract['cells']['L1.what']
    envelope = _complete(cell)
    artefact = envelope['artefacts'][0]
    row = next(item for item in envelope['assessments'] if item['type'] == artefact['type'])
    gap = {'id': 'forward-gap', 'kind': 'traceability', 'severity': 'non-blocking',
           'affected_types': [artefact['type']], 'subjects': ['pilot-service'],
           'trace': {'direction': 'forward', 'target_cells': ['L2.what']},
           'missing_information': 'The pilot attribute model has not yet been selected.',
           'consequence': 'The reading service quality remains unmeasured.',
           'affected_use': 'Conceptual product review', 'remediation': 'Develop and review the business attribute model.',
           'responsibility': 'Business architect', 'source_refs': ['source-example']}
    envelope['gaps'].append(gap)
    artefact['gaps'].append(gap['id'])
    row['gaps'].append(gap['id'])
    report = _validate(cell, envelope)
    assert row in report['assessments']
    assert gap in report['gaps']
    gap['trace']['direction'] = 'backward'
    with pytest.raises(ValueError, match='incompatible direction'):
        _validate(cell, envelope)
    gap['trace']['direction'] = 'bidirectional'
    with pytest.raises(ValueError, match='targets in both claimed directions'):
        _validate(cell, envelope)
    gap['trace']['direction'] = 'forward'
    gap['trace']['target_cells'] = []
    with pytest.raises(ValueError, match='affected target cells'):
        _validate(cell, envelope)


def test_grouped_partial_subjects_may_have_distinct_affected_gaps(contract):
    cell = contract['cells']['L1.what']
    envelope = _complete(cell, partial=True)
    artefact = envelope['artefacts'][0]
    row = next(item for item in envelope['assessments'] if item['type'] == artefact['type'])
    subject = copy.deepcopy(envelope['subjects'][0])
    subject.update(id='another-pilot-service', title='Another pilot reading service')
    envelope['subjects'].append(subject)
    row['subjects'].append(subject['id'])
    artefact['subjects'].append(subject['id'])
    with pytest.raises(ValueError, match='Limitations do not cover all unresolved assessed subjects'):
        _validate(cell, envelope)
    first_gap = next(item for item in envelope['gaps'] if item['id'] == artefact['gaps'][0])
    second_gap = copy.deepcopy(first_gap)
    second_gap.update(id='second-subject-gap', subjects=[subject['id']])
    envelope['gaps'].append(second_gap)
    row['gaps'].append(second_gap['id'])
    artefact['gaps'].append(second_gap['id'])
    assert _validate(cell, envelope)['delivery_counts']['partial'] == 1


def test_baseline_cli_profiles_and_standalone_structural_result(contract, tmp_path, capsys):
    assert baseline.main(['profile']) == 0
    assert set(json.loads(capsys.readouterr().out)['cells']) == set(baseline.COORDINATES)
    assert baseline.main(['profile', 'L1.1']) == 0
    assert json.loads(capsys.readouterr().out)['cell_id'] == 'L1.1'
    assert baseline.main(['profile', 'L7.what']) == 2
    assert 'Unknown SABSA baseline coordinate' in capsys.readouterr().err
    cell = contract['cells']['L1.what']
    record = tmp_path / 'answer.json'
    envelope = make_envelope(cell)
    record.write_text(json.dumps(envelope), encoding='utf-8')
    assert baseline.main(['check', 'L1.what', str(record)]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report['structural_valid'] and not report['source_references_checked']
    assert not report['observed_evidence_references_checked']
    assert 'accepted' not in report
    envelope['scope'] = ''
    record.write_text(json.dumps(envelope), encoding='utf-8')
    assert baseline.main(['check', 'L1.1', str(record)]) == 2
    assert 'schema' in capsys.readouterr().err


def _equivalent_envelope(cell, *, partial=False):
    envelope = _complete(cell, partial=partial)
    artefact = envelope['artefacts'][0]
    artefact['equivalent'] = {'product_version': 'accepted-product', 'artefact_id': artefact['id'], 'revision': artefact['revision']}
    artefact['properties'] = {}
    artefact['conditional_dispositions'] = {}
    artefact['source_refs'].append('accepted-product')
    return envelope


def test_exact_validated_equivalent_preserves_content_provenance_and_limitations(contract):
    cell = contract['cells']['L1.what']
    prior = _complete(cell)
    artefact = prior['artefacts'][0]
    limitation = {'id': 'retained-limitation', 'kind': 'information', 'severity': 'material',
                  'affected_types': [artefact['type']], 'subjects': artefact['subjects'],
                  'missing_information': 'External readership evidence remains unavailable.',
                  'consequence': 'The pilot objective cannot establish external readership coverage.',
                  'affected_use': 'Business objective assessment', 'remediation': 'Obtain authorised readership records.',
                  'responsibility': 'Business owner', 'source_refs': ['source-example']}
    prior['gaps'].append(limitation)
    artefact['gaps'].append(limitation['id'])
    source_report = _validate(cell, prior)
    current = _equivalent_envelope(cell)
    resolved = baseline.validate_delivery(cell, current, expected_scope='default',
        allowed_source_refs={'source-example', 'accepted-product'}, validated_equivalents={'accepted-product': source_report})
    reused = resolved['artefacts'][0]
    assert reused['delivery'] == 'complete'
    assert reused['equivalent'] == current['artefacts'][0]['equivalent']
    assert reused['provenance_statuses'] == source_report['artefacts'][0]['provenance_statuses']
    assert reused['equivalent_gaps'] == [{'product_version': 'accepted-product', 'gap': limitation}]
    assert resolved['material_limitations'] == ['equivalent/accepted-product/retained-limitation']
    with pytest.raises(ValueError, match='entitled independently validated'):
        baseline.validate_delivery(cell, current)
    with pytest.raises(ValueError):
        baseline.validate_delivery(cell, current, allowed_source_refs={'source-example'},
            validated_equivalents={'accepted-product': source_report})


def test_validated_equivalent_rejects_wrong_contract_identity_or_incomplete_prior_delivery(contract):
    cell = contract['cells']['L1.what']
    prior = _validate(cell, _complete(cell))
    current = _equivalent_envelope(cell)
    allowed = {'source-example', 'accepted-product'}
    for key, value in (('profile_digest', 'b' * 64), ('coordinate', 'L2.what'), ('use_scope', 'foreign'),
                       ('scope', 'Unrelated business boundary'), ('purpose', 'Unrelated decision purpose'),
                       ('source_references_checked', False)):
        broken = copy.deepcopy(prior)
        broken[key] = value
        with pytest.raises(ValueError, match='current baseline or governed scope'):
            baseline.validate_delivery(cell, current, allowed_source_refs=allowed, validated_equivalents={'accepted-product': broken})
    for key, value in (('revision', 'different-revision'), ('subjects', ['other-subject']), ('claim', 'current-description')):
        broken = copy.deepcopy(prior)
        broken['artefacts'][0][key] = value
        with pytest.raises(ValueError, match='identity, revision, type, claim or subject coverage'):
            baseline.validate_delivery(cell, current, allowed_source_refs=allowed, validated_equivalents={'accepted-product': broken})
    partial = _validate(cell, _complete(cell, partial=True))
    with pytest.raises(ValueError, match='insufficient delivery completeness'):
        baseline.validate_delivery(cell, current, allowed_source_refs=allowed, validated_equivalents={'accepted-product': partial})
    reused_partial = baseline.validate_delivery(cell, _equivalent_envelope(cell, partial=True),
        allowed_source_refs=allowed, validated_equivalents={'accepted-product': partial})
    assert reused_partial['artefacts'][0]['delivery'] == 'partial'
    current['artefacts'][0]['properties']['other'] = {'value': 'A conflicting proposed value.', 'provenance': _provenance()}
    with pytest.raises(ValueError, match='without competing properties'):
        baseline.validate_delivery(cell, current, allowed_source_refs=allowed, validated_equivalents={'accepted-product': prior})


def test_equivalent_verified_claim_retains_exact_observed_evidence(contract):
    cell = contract['cells']['L6.how']
    prior = _complete(cell)
    prior['stage'] = 'operational-assurance'
    artefact = prior['artefacts'][0]
    artefact.update(claim='operational-effectiveness', lifecycle='assurance')
    next(iter(artefact['properties'].values()))['provenance'] = _provenance('observed')
    checked = baseline.validate_delivery(cell, prior, allowed_source_refs={'source-example'}, observed_source_refs={'source-example'})
    current = _equivalent_envelope(cell)
    current['stage'] = prior['stage']
    current['artefacts'][0].update(claim=artefact['claim'], lifecycle=artefact['lifecycle'])
    reused = baseline.validate_delivery(cell, current, allowed_source_refs={'source-example', 'accepted-product'},
        observed_source_refs=set(), validated_equivalents={'accepted-product': checked})
    assert reused['artefacts'][0]['observed_source_refs'] == ['source-example']
    unchecked = copy.deepcopy(checked)
    unchecked['observed_evidence_references_checked'] = False
    with pytest.raises(ValueError, match='independently identified actual evidence'):
        baseline.validate_delivery(cell, current, allowed_source_refs={'source-example', 'accepted-product'},
            validated_equivalents={'accepted-product': unchecked})


def test_explicit_partial_minimum_requires_useful_delivery_without_waiving_default(contract):
    cell = contract['cells']['L1.what']
    envelope = _complete(cell, partial=True)
    key = envelope['artefacts'][0]['type']
    envelope['required_types'] = [key]
    default = _validate(cell, envelope)
    assert default['minimum_delivery'] == {key: 'complete'} and default['blocking']
    envelope['minimum_delivery'] = {key: 'partial'}
    partial = _validate(cell, envelope)
    assert partial['minimum_delivery'] == {key: 'partial'} and not partial['blocking']
    assert partial['artefacts'][0]['delivery'] == 'partial'
    complete = _complete(cell)
    complete.update(required_types=[key], minimum_delivery={key: 'partial'})
    assert not _validate(cell, complete)['blocking']
    absent = make_envelope(cell)
    absent.update(required_types=[key], minimum_delivery={key: 'partial'})
    assert _validate(cell, absent)['blocking']
    envelope['artefacts'][0]['properties'].clear()
    with pytest.raises(ValueError, match='minimum useful'):
        _validate(cell, envelope)
    absent['minimum_delivery']['not-a-required-type'] = 'partial'
    with pytest.raises(ValueError, match='Contractual minimum delivery'):
        _validate(cell, absent)


def test_scope_minimum_must_identify_an_enrolled_required_type(contract):
    import governed_routing as routing

    scope = {'format': 'jai.sabsa-engagement-scope/1', 'scope': 'Reading service in the pilot branch',
             'purpose': 'Conceptual assessment of the pilot', 'stage': 'conceptual',
             'required_types': {'L2.what': ['business-attributes-profile']}, 'subjects': {},
             'minimum_delivery': {'L2.what': {'business-attributes-profile': 'partial'}}}
    assert routing.delivery_scope(json.dumps(scope).encode(), contract) == scope
    scope['minimum_delivery']['L2.what']['business-attributes-profile'] = 'omitted'
    with pytest.raises(ValueError, match='Invalid explicit SABSA obligations'):
        routing.delivery_scope(json.dumps(scope).encode(), contract)
    scope['minimum_delivery']['L2.what'] = {'other-type': 'partial'}
    with pytest.raises(ValueError, match='Invalid explicit SABSA obligations'):
        routing.delivery_scope(json.dumps(scope).encode(), contract)
