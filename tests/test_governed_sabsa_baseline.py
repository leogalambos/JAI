# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Exercise the bound baseline admission and L0 eligibility integration."""

import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '.ai/runtime/tools'))
import governed_routing as routing
import governed_sabsa_baseline as governed
import lifecycle as lc
import sabsa_baseline as baseline
from test_sabsa_baseline import make_envelope


def _state(coordinate='L1.what'):
    raw = routing.enroll_sabsa_contract()
    compiled = json.loads(raw)
    cell = compiled['cells'][coordinate]
    owner = {'layer': int(coordinate[1]), 'question': coordinate.split('.')[1],
             'work_kind': 'question', 'work_item': 'pilot'}
    ref = lambda identity: {'version_id': identity, 'logical_id': identity}
    source = {'source_role': 'input', 'material': ['source-blob']}
    assignment = {'owner': owner, 'use_scope': 'default'}
    record = {'owner': owner, 'assignment': ref('author'), 'product_kind': 'answer', 'material': ['answer-blob']}
    context = {'effects': [{'operation': 'read', 'targets': [ref('source')]}]}
    records = {'source': source, 'author': assignment, 'answer': record, 'context': context}
    envelope = make_envelope(cell, source='source-blob')
    envelope['scope_source_refs'].append('source')
    material = {'answer-blob': json.dumps(envelope).encode()}
    snapshot = {'models': {routing.SABSA_BASELINE_KEY: routing.baseline_digest(raw)},
                'authoring_contract': {'cells': {key: json.dumps({'cell': value}).encode()
                                                 for key, value in compiled['cells'].items()}}}
    state = SimpleNamespace(versions={key: {'kind': 'delivery.' + family} for key, family in
                                     [('source', 'source'), ('author', 'assignment'), ('answer', 'product')]},
        _baseline_deliveries={}, _assignment_routing=lambda *_: {'snapshot': snapshot},
        sources={('default', 'request'): ref('source')}, assessed_at_ms=1,
        _closure=lambda reference, scope: [{'ref': ref('source'), 'use_scope': scope},
                                           {'ref': reference, 'use_scope': scope}],
        _governing_input=lambda *_: True,
        _point=lambda reference, scope: {'ref': reference, 'use_scope': scope},
        resolve=lambda reference, *args: records[reference['version_id']],
        _validation_bytes=lambda identifier, live: material[identifier])
    return state, record, assignment, envelope, material, snapshot, ref('answer')


def test_validate_answer_requires_exact_envelope_and_source_basis():
    state, record, assignment, envelope, material, snapshot, _ = _state()
    context_ref = {'version_id': 'context'}
    assert governed.validate_answer(state, record, assignment, 'default', True, context_ref)['source_references_checked']
    with pytest.raises(lc.ERROR, match='scope'):
        governed.validate_answer(state, record, assignment, 'different', True, context_ref)
    material['answer-blob'] = b'Unstructured answer'
    with pytest.raises(lc.ERROR, match='exactly one baseline'):
        governed.validate_answer(state, record, assignment, 'default', True, context_ref)
    envelope['scope_source_refs'] = ['unentitled-blob']
    material['answer-blob'] = json.dumps(envelope).encode()
    with pytest.raises(lc.ERROR, match='outside the supplied basis'):
        governed.validate_answer(state, record, assignment, 'default', True, context_ref)
    snapshot['models'].clear()
    assert governed.validate_answer(state, record, assignment, 'default', True, context_ref) is None


def test_assess_output_and_require_acceptance_keep_review_and_authority_separate():
    state, record, assignment, envelope, material, snapshot, subject = _state()
    report = governed.validate_answer(state, record, assignment, 'default', True, {'version_id': 'context'})
    state._baseline_deliveries['answer'] = report
    result = governed.assess_output(state, subject, 'default')
    assert result['required_cells'] == ['L1.what']
    assert result['fitness_for_purpose'] == 'requires-independent-review'
    decision = {'action': 'accept', 'reason': 'Accept the assessed exploratory deliverable.'}
    assert not governed.require_acceptance(state, subject, 'default', decision, True)['blocking']
    gap = report['gaps'][0]['id']
    report['material_limitations'] = [gap]
    with pytest.raises(lc.ERROR, match='acknowledge material limitations'):
        governed.require_acceptance(state, subject, 'default', decision, True)
    decision['reason'] += ' L1.what/' + gap
    assert governed.require_acceptance(state, subject, 'default', decision, True)['material_limitations']
    report['blocking'] = ['Explicit mandatory requirement is unresolved']
    with pytest.raises(lc.ERROR, match='mandatory requirement'):
        governed.require_acceptance(state, subject, 'default', decision, True)
    state._baseline_deliveries.clear()
    assert governed.assess_output(state, subject, 'default')['blocking']
    snapshot['models'].clear()
    assert governed.assess_output(state, subject, 'default') is None
    assert governed.require_acceptance(state, subject, 'default', decision, True) is None


def test_framework_integration_requires_a_current_reassessment():
    state, record, assignment, _, _, snapshot, subject = _state('L6.why')
    result = governed.validate_answer(state, record, assignment, 'default', True, {'version_id': 'context'})
    state._baseline_deliveries['answer'] = result
    record['product_kind'] = 'bundle'
    governed.require_framework_integration(state, subject, 'default', True)
    snapshot['authoring_contract']['methodology'] = {'lock': {'digest': 'selected'}}
    result['framework'] = {'digest': 'selected'}
    with pytest.raises(lc.ERROR, match='complete risk reassessment'):
        governed.require_framework_integration(state, subject, 'default', True)
    result['framework']['assessment'] = {'status': 'complete'}
    governed.require_framework_integration(state, subject, 'default', True)
    result['framework']['digest'] = 'stale'
    with pytest.raises(lc.ERROR, match='stale framework'):
        governed.require_framework_integration(state, subject, 'default', True)


def test_final_bundle_requires_assessment_of_all_coordinates():
    state, record, assignment, _, _, _, subject = _state('L6.when')
    state._baseline_deliveries['answer'] = governed.validate_answer(state, record, assignment, 'default', True, {'version_id': 'context'})
    record['product_kind'] = 'bundle'
    report = governed.assess_output(state, subject, 'default')
    assert set(report['required_cells']) == set(baseline.COORDINATES)
    assert len(report['blocking']) == 35


def test_final_operational_claim_requires_actual_observations_and_common_scope():
    state, record, _, _, _, _, subject = _state('L6.when')
    compiled = baseline.compile_baseline()
    points = []
    records = {}
    for coordinate, cell in compiled['cells'].items():
        envelope = make_envelope(cell)
        envelope['stage'] = 'operational-assurance'
        report = baseline.validate_delivery(cell, envelope)
        reference = {'version_id': coordinate}
        points.append({'ref': reference, 'use_scope': 'default'})
        state._baseline_deliveries[coordinate] = report
        records[coordinate] = {'owner': {'work_item': 'pilot'}}
    resolve = state.resolve
    state.resolve = lambda reference, *args: records[reference['version_id']] if reference['version_id'] in records else resolve(reference, *args)
    state._closure = lambda *_: points
    record['product_kind'] = 'bundle'
    result = governed.assess_output(state, subject, 'default')
    assert len(result['assessed_cells']) == 36
    assert any('actual observed evidence' in item for item in result['blocking'])
    for value in state._baseline_deliveries.values():
        value['stage'] = 'exploration'
    assert not governed.assess_output(state, subject, 'default')['blocking']
    state._baseline_deliveries['L1.what']['scope'] = 'Unrelated enterprise'
    assert any('disagree about the agreed scope' in item for item in governed.assess_output(state, subject, 'default')['blocking'])


def test_adoption_plan_preserves_historical_basis_without_transferring_approval():
    state, record, assignment, _, _, _, subject = _state()
    state.head = 'previous-journal-head'
    state.evaluate = lambda *_: {'closure_hash': 'previous-closure', 'qualified': True,
                                 'accepted': True, 'release_eligible': False}
    state.events = [{'kind': 'accept', 'subject': subject, 'scope': 'default',
                     'decision_id': 'old-acceptance', 'closure_hash': 'previous-closure'}]
    historical = governed.adoption_plan(state, subject)
    assert historical['previous']['accepted'] and historical['previous']['permission_history'][0]['decision_id'] == 'old-acceptance'
    assert not historical['authority_transferred'] and historical['new_engagement_required']
    assert len(historical['obligations']) == 36
    assert all(value['prior_assessment'] is None for value in historical['obligations'].values())
    state._baseline_deliveries['answer'] = governed.validate_answer(state, record, assignment, 'default', True, {'version_id': 'context'})
    updated = governed.adoption_plan(state, subject)
    assert updated['obligations']['L1.what']['prior_assessment']['product'] == subject
    with pytest.raises(KeyError):
        governed.adoption_plan(state, {'version_id': 'nonexistent'})


def test_native_admission_cannot_downgrade_contractual_minimum_without_enrolled_scope():
    from test_sabsa_baseline import _complete

    state, record, assignment, _, material, snapshot, _ = _state()
    cell = json.loads(snapshot['authoring_contract']['cells']['L1.what'])['cell']
    envelope = json.loads(json.dumps(_complete(cell, partial=True)).replace('source-example', 'source-blob'))
    envelope['scope_source_refs'].append('source')
    key = envelope['artefacts'][0]['type']
    envelope.update(required_types=[key], minimum_delivery={key: 'partial'})
    material['answer-blob'] = json.dumps(envelope).encode()
    context = {'version_id': 'context'}
    with pytest.raises(lc.ERROR, match='partial contractual minimum requires explicit enrolled scope'):
        governed.validate_answer(state, record, assignment, 'default', True, context)
    scope = {'format': 'jai.sabsa-engagement-scope/1', 'scope': envelope['scope'], 'purpose': envelope['purpose'],
             'stage': envelope['stage'], 'required_types': {'L1.what': [key]}, 'subjects': {}}
    snapshot['models'][routing.SABSA_SCOPE_KEY] = scope
    with pytest.raises(lc.ERROR, match='partial contractual minimum requires explicit enrolled scope'):
        governed.validate_answer(state, record, assignment, 'default', True, context)
    scope['minimum_delivery'] = {'L1.what': {key: 'partial'}}
    report = governed.validate_answer(state, record, assignment, 'default', True, context)
    assert not report['blocking'] and report['minimum_delivery'] == {key: 'partial'}
    del envelope['minimum_delivery']
    material['answer-blob'] = json.dumps(envelope).encode()
    with pytest.raises(lc.ERROR, match='minimum delivery differs from the enrolled explicit scope'):
        governed.validate_answer(state, record, assignment, 'default', True, context)


def _scenario_provenance(status, source='source-blob'):
    return {'status': status, 'source_refs': [source],
            'rationale': 'The stated scenario source supports this factual account or design choice.'}


def _scenario_artefact(envelope, kind, subject, title, values, *, partial_reason=None,
                       conditional=None, revision='revision-1', property_source='source-blob'):
    """Build scoped test content from explicit scenario values, retaining only relevant gaps."""
    row = next(item for item in envelope['assessments'] if item['type'] == kind)
    identity = f'{kind}-record'
    gap_id = 'gap-' + kind
    envelope['subjects'].append({'id': subject, 'title': title, 'concerns': [kind],
                                 'provenance': _scenario_provenance('reported')})
    row.update(subjects=[subject], applicability='applicable',
               sufficiency='partial' if partial_reason else 'sufficient',
               delivery='partial' if partial_reason else 'complete',
               artefacts=[identity], justification='The engagement explicitly identifies this subject and concern.',
               gaps=[gap_id] if partial_reason else [])
    envelope['gaps'] = [item for item in envelope['gaps'] if item['id'] != gap_id]
    if partial_reason:
        envelope['gaps'].append({'id': gap_id, 'kind': 'information', 'severity': 'non-blocking',
            'affected_types': [kind], 'subjects': [subject], 'missing_information': partial_reason,
            'consequence': 'The intended design discussion can proceed, with subject ownership and target requirements unresolved.',
            'affected_use': envelope['purpose'], 'remediation': 'Obtain the accountable owner and requirements in a follow-up charter.',
            'responsibility': 'Business sponsor', 'source_refs': ['source-blob']})
    artefact = {'id': identity, 'type': kind, 'subjects': [subject], 'revision': revision,
                'properties': {key: {'value': value, 'provenance': _scenario_provenance(status, property_source)}
                               for key, (value, status) in values.items()},
                'conditional_dispositions': {key: {'result': 'not-applicable', 'justification': reason,
                    'source_refs': ['source-blob']} for key, reason in (conditional or {}).items()},
                'lifecycle': 'target', 'claim': 'design',
                'justification': 'The scoped charter supports the identified business or architectural concern.',
                'source_refs': ['source-blob', property_source] if property_source != 'source-blob' else ['source-blob'],
                'gaps': [gap_id] if partial_reason else []}
    envelope['artefacts'].append(artefact)
    return artefact


def _limited_charter(envelope, material):
    envelope.update(scope='A municipal reading-room service pilot',
                    purpose='Explore reliable reading-room access for patrons', stage='exploration')
    material['source-blob'] = b'Pilot brief: let patrons access the reading room during the public opening period.'
    return _scenario_artefact(envelope, 'business-objectives', 'reading-room', 'Municipal reading-room service',
        {'outcome': ('Let patrons access the reading room during public opening periods.', 'reported')},
        partial_reason='The brief contains no approved service requirements, owner or business target.')


def test_limited_brief_admits_useful_partial_output_without_discovered_inventory():
    state, record, assignment, envelope, material, _, subject = _state()
    artefact = _limited_charter(envelope, material)
    material['answer-blob'] = json.dumps(envelope).encode()
    report = governed.validate_answer(state, record, assignment, 'default', True, {'version_id': 'context'})
    assert report['inventory_basis'] == 'partial'
    assert report['artefacts'][0]['provenance_statuses'] == ['reported']
    assert report['delivery_counts']['partial'] == 1
    assert report['delivery_counts']['undetermined-applicability'] == len(envelope['assessments']) - 1
    assert set(artefact['properties']) == {'outcome'}
    assert not report['blocking']
    assert report['gaps'][-1]['severity'] == 'non-blocking'
    state._baseline_deliveries['answer'] = report
    result = governed.require_acceptance(state, subject, 'default',
        {'action': 'accept', 'reason': 'Consider the scoped exploratory pilot output and its limitations.'}, True)
    assert not result['blocking']
    assert result['fitness_for_purpose'] == 'requires-independent-review'
    assert 'accepted' not in result


_SCENARIO_CASES = {
    'solution': {
        'scope': 'Reading-room service restoration capability; conceptual availability design only',
        'purpose': 'Specify a defensible restoration-time business attribute for the reading-room solution',
        'brief': 'The sponsor requires the reading-room service be restored within 30 minutes. '
                 'The site manager owns the service. No measured current baseline is supplied; '
                 'only the business objective and conceptual attribute design are contracted.',
        'subject': 'reading-room',
        'title': 'Reading-room restoration capability',
        'products': {
            'L1.what': ('business-objectives', {
                'outcome': ('Restore public access promptly after a reading-room service interruption.', 'authoritative'),
                'requirements': ('The sponsor requires restoration within 30 minutes of service loss.', 'authoritative'),
                'source_basis': ('The agreed restoration charter identifies the sponsor and service owner.', 'authoritative'),
                'ownership': ('The site manager owns the reading-room service.', 'authoritative'),
            }, {}),
            'L2.what': ('business-attributes-profile', {
                'definition': ('Restorability: elapsed time to resume public reading-room access after a service interruption.', 'derived'),
                'measurement': ({'kind': 'measurement', 'unit': 'min', 'aggregation': 'maximum',
                                 'method': 'Record elapsed minutes from service interruption to resumption of patron access.'}, 'proposed'),
                'target': ({'kind': 'quantity', 'value': 30, 'unit': 'min'}, 'authoritative'),
                'thresholds': ({'kind': 'thresholds', 'target': 30, 'warning': 45, 'breach': 60,
                                 'unit': 'min', 'direction': 'lower-is-better'}, 'proposed'),
                'accountability': ('The site manager reviews the restoration result after each interruption.', 'proposed'),
            }, {'baseline': 'The charter confirms that measured current restoration results are unavailable during conceptual design.'}),
        },
        'not_applicable': {},
    },
    'organization': {
        'scope': 'Internal library committee governance of manual collection-disposal decisions only',
        'purpose': 'Specify accountability and decision authority for the manual committee process',
        'brief': 'The internal collection committee proposes disposals; the library director has final authority. '
                 'The secretary maintains the paper decision register. No external parties or delegated trust '
                 'arrangements participate, and no technical implementation or deployment is commissioned.',
        'subject': 'collection-disposal',
        'title': 'Manual collection-disposal governance',
        'products': {
            'L1.who': ('stakeholders', {
                'actor': ('Collection committee, library director, and committee secretary are internal roles.', 'authoritative'),
                'responsibilities': ('Committee recommends disposals; the secretary maintains the paper decision register.', 'authoritative'),
                'authority': ('The library director holds final decision authority.', 'authoritative'),
            }, {'external_responsibility': 'The confirmed decision process is internal and has no external party responsibility.'}),
            'L2.who': ('conceptual-governance', {
                'roles': ('Separate recommendation, independent decision and decision-register stewardship roles; retain signed paper minutes.', 'proposed'),
                'authority': ('Committee recommends; the director authorizes; the secretary reports unresolved or contradictory decisions to the director.', 'proposed'),
            }, {}),
        },
        'not_applicable': {'L2.who': {'trust-relationships': 'The charter confirms a single internal governance authority, with no distinct delegated trust relationship.'}},
    },
}


def _scenario_bundle(case, *, deceptive=None):
    """Admit each coordinate through the governed adapter with a common pinned charter."""
    state, bundle, assignment, _, material, snapshot, subject = _state('L6.when')
    compiled = baseline.compile_baseline()
    requirements = {coordinate: [product[0]] for coordinate, product in case['products'].items()}
    scoped = {'format': 'jai.sabsa-engagement-scope/1', 'scope': case['scope'], 'purpose': case['purpose'],
              'stage': 'conceptual', 'required_types': requirements,
              'subjects': {coordinate: {case['subject']: types} for coordinate, types in requirements.items()}}
    snapshot['models'][routing.SABSA_SCOPE_KEY] = routing.delivery_scope(json.dumps(scoped).encode(), compiled)
    material['source-blob'] = case['brief'].encode()
    points, reports, records = [], {}, {}
    root_coordinate = next(iter(case['products']))
    root_kind = case['products'][root_coordinate][0]
    for coordinate, cell in compiled['cells'].items():
        envelope = make_envelope(cell, source='source-blob')
        envelope.update(scope=case['scope'], purpose=case['purpose'], stage='conceptual',
                        inventory_basis='partial', required_types=requirements.get(coordinate, []), gaps=[])
        envelope['scope_source_refs'].append('source')
        for row in envelope['assessments']:
            row.update(applicability='outside-scope', sufficiency='undetermined', delivery='not-required', gaps=[],
                       justification=f"The charter limits delivery to {case['scope']}; this type is outside that commissioned delivery.",
                       source_refs=['source'])
            if row['type'] in case['not_applicable'].get(coordinate, {}):
                row.update(applicability='not-applicable',
                           justification=case['not_applicable'][coordinate][row['type']], source_refs=['source-blob'])
        product = case['products'].get(coordinate)
        if product is not None and not (deceptive == 'mandatory-exclusion' and coordinate != root_coordinate):
            kind, values, conditional = product
            artefact = _scenario_artefact(envelope, kind, case['subject'], case['title'], values, conditional=conditional)
            if coordinate != root_coordinate:
                target = 'unrelated-populated-record' if deceptive == 'arbitrary-link' else f'{root_kind}-record'
                envelope['relations'].append({'id': 'business-purpose-link', 'from_artefact': artefact['id'],
                    'target_cell': root_coordinate, 'target_artefact': target, 'target_product': None,
                    'type': 'refines', 'status': 'proposed',
                    'rationale': 'The selected conceptual architecture refines the precise contextual business concern.',
                    'source_refs': ['source-blob'], 'gaps': []})
        identity = 'answer-' + coordinate
        owner = {'layer': int(coordinate[1]), 'question': coordinate.split('.')[1],
                 'work_kind': 'question', 'work_item': 'pilot'}
        record = {'owner': owner, 'assignment': bundle['assignment'], 'product_kind': 'answer',
                  'material': [identity + '-blob']}
        material[record['material'][0]] = json.dumps(envelope).encode()
        reports[identity] = governed.validate_answer(state, record, assignment, 'default', True, {'version_id': 'context'})
        records[identity] = record
        points.append({'ref': {'version_id': identity}, 'use_scope': 'default'})
    state._baseline_deliveries.update(reports)
    resolve = state.resolve
    state.resolve = lambda reference, *args: records[reference['version_id']] if reference['version_id'] in records else resolve(reference, *args)
    state._closure = lambda *_: points
    bundle['product_kind'] = 'bundle'
    return state, subject


@pytest.mark.parametrize('kind', ('solution', 'organization'))
def test_scoped_conceptual_and_organizational_architecture_can_reach_eligibility(kind):
    case = _SCENARIO_CASES[kind]
    state, subject = _scenario_bundle(case)
    report = governed.require_acceptance(state, subject, 'default', {'action': 'accept',
        'reason': 'Consider the specifically commissioned conceptual deliverable.'}, True)
    assert len(report['assessed_cells']) == 36 and not report['blocking']
    assessments = [row['assessment'] for row in report['assessed_cells'].values()]
    produced = [artefact for row in assessments for artefact in row['artefacts']]
    assert {item['type'] for item in produced} == {item[0] for item in case['products'].values()}
    assert len(produced) == 2 and not any(item['observed_source_refs'] for item in produced)
    assert {row['scope'] for row in assessments} == {case['scope']}
    assert report['fitness_for_purpose'] == 'requires-independent-review'
    assert 'accepted' not in report
    if kind == 'organization':
        assert all(not row['artefacts'] for row in assessments if int(row['coordinate'][1]) in (4, 5))
        assert any(row['applicability'] == 'not-applicable' for item in assessments for row in item['assessments'])


def test_progressive_authoritative_input_completes_partial_revision_without_overwriting_prior_report():
    import copy

    state, record, assignment, envelope, material, _, original = _state()
    original_artefact = _limited_charter(envelope, material)
    material['answer-blob'] = json.dumps(envelope).encode()
    context_ref = {'version_id': 'context'}
    report = governed.validate_answer(state, record, assignment, 'default', True, context_ref)
    state._baseline_deliveries['answer'] = report
    historical = copy.deepcopy(report)
    old_bytes = material['answer-blob']
    source_ref = {'version_id': 'updated-charter', 'logical_id': 'updated-charter'}
    state.versions['updated-charter'] = {'kind': 'delivery.source'}
    state.resolve(context_ref)['effects'][0]['targets'].append(source_ref)
    updated_source = {'source_role': 'input', 'material': ['charter-v2-blob']}
    material['charter-v2-blob'] = b'Approved charter: site manager owns the reading-room service. Public access must be restored within 30 minutes.'
    next_record = dict(record, material=['answer-v2-blob'])
    resolve = state.resolve
    replacements = {'updated-charter': updated_source, 'answer-v2': next_record}
    state.resolve = lambda reference, *args: replacements[reference['version_id']] if reference['version_id'] in replacements else resolve(reference, *args)
    revised = copy.deepcopy(envelope)
    revised['subjects'].clear()
    revised['artefacts'].clear()
    new_artefact = _scenario_artefact(revised, 'business-objectives', 'reading-room', 'Municipal reading-room service',
        {'outcome': (original_artefact['properties']['outcome']['value'], 'authoritative'),
         'requirements': ('Restore reading-room access within 30 minutes of interruption.', 'authoritative'),
         'source_basis': ('The approved follow-up charter supplies restoration expectation and accountable ownership.', 'authoritative'),
         'ownership': ('The site manager is the accountable service owner.', 'authoritative')},
        revision='revision-2', property_source='charter-v2-blob')
    material['answer-v2-blob'] = json.dumps(revised).encode()
    # The new charter is an independent entitled input. Its arrival changes
    # the candidate but does not mutate prior immutable admission evidence.
    latest = governed.validate_answer(state, next_record, assignment, 'default', True, context_ref)
    state._baseline_deliveries['answer-v2'] = latest
    state._governing_input = lambda point, live: point['ref']['version_id'] != 'answer'
    current = {'version_id': 'answer-v2', 'logical_id': 'answer-v2'}
    state._closure = lambda *_: [{'ref': original, 'use_scope': 'default'}, {'ref': current, 'use_scope': 'default'}]
    decision_scope = governed.assess_output(state, current, 'default')
    assert latest['delivery_counts']['complete'] == 1 and latest['delivery_counts']['partial'] == 0
    assert new_artefact['id'] == original_artefact['id']
    assert latest['artefacts'][0]['revision'] == 'revision-2'
    assert latest['artefacts'][0]['provenance_statuses'] == ['authoritative']
    assert decision_scope['assessed_cells']['L1.what']['product'] == current
    assert state._baseline_deliveries['answer'] == historical
    assert material['answer-blob'] == old_bytes


def test_false_completeness_with_unsupported_content_and_missing_mandatory_subject_is_rejected():
    state, record, assignment, envelope, material, _, _ = _state()
    artefact = _limited_charter(envelope, material)
    row = next(item for item in envelope['assessments'] if item['type'] == artefact['type'])
    row.update(sufficiency='sufficient', delivery='complete')
    for key in ('requirements', 'source_basis', 'ownership'):
        artefact['properties'][key] = {'value': 'TBD after the meeting', 'provenance': _scenario_provenance('assumption')}
    material['answer-blob'] = json.dumps(envelope).encode()
    with pytest.raises(lc.ERROR, match='substantive content'):
        governed.validate_answer(state, record, assignment, 'default', True, {'version_id': 'context'})
    with pytest.raises(lc.ERROR, match='mandatory project subjects'):
        _scenario_bundle(_SCENARIO_CASES['solution'], deceptive='mandatory-exclusion')


def test_false_completeness_with_populated_but_arbitrary_trace_cannot_reach_eligibility():
    state, subject = _scenario_bundle(_SCENARIO_CASES['solution'], deceptive='arbitrary-link')
    result = governed.assess_output(state, subject, 'default')
    assert result['structural_validity'] == 'valid'
    assert any('relationship target is absent or stale' in issue for issue in result['blocking'])
    with pytest.raises(lc.ERROR, match='relationship target is absent or stale'):
        governed.require_acceptance(state, subject, 'default',
            {'action': 'accept', 'reason': 'Attempt to accept apparently complete architecture.'}, True)
