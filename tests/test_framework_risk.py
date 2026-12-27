# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Exercise the selected risk method, including DCS resolution and exact provenance."""

from copy import deepcopy
from pathlib import Path
import sys

import pytest

_RUNTIME = Path(__file__).resolve().parents[1] / '.ai/runtime'
sys.path.insert(0, str(_RUNTIME / 'tools'))
import framework_registry as registry
import framework_risk as risk


def _example(name):
    return registry.load(_RUNTIME / 'frameworks/examples' / f'{name}.json')


@pytest.fixture(scope='module')
def _locks():
    """Resolve the actual installed descriptors and DCS for each synthetic selection."""
    from content_spec import ContentSpec

    content = ContentSpec()
    return {name: registry.resolve(_example(name), content=content)
            for name in ('native', 'composed', 'customer')}


@pytest.fixture
def _native(_locks):
    """Provide fresh assessment data for each negative case."""
    return deepcopy(_locks['native']), _example('native-report')


def _criteria(lock):
    return next(row['config'] for row in lock['selection']['bindings']
                if row['capability'] == 'evaluation')


def test_schemas_are_detached_and_missing_input_fails(monkeypatch, tmp_path):
    """An unavailable contract cannot silently select an alternative schema."""
    captured = risk.schemas()
    assert captured['report']['$id'] == 'urn:jai:risk:1'
    assert captured['criteria']['$id'] == 'urn:jai:criteria:1'
    captured['report'].clear()
    assert risk.schemas()['report']
    monkeypatch.setattr(risk, '_ROOT', tmp_path)
    with pytest.raises(ValueError, match='unavailable'):
        risk.schemas()


def test_binding_policy_requires_complete_method(_native):
    """Only the evaluation binding accepts the policy configuration."""
    lock, _ = _native
    bindings = lock['selection']['bindings']
    assert risk.validate_bindings(bindings, schemas=risk.schemas()) is None
    with pytest.raises(ValueError, match='evaluation'):
        risk.validate_bindings([row for row in bindings if row['capability'] != 'evaluation'])
    bindings[0]['config'] = {'extra': True}
    with pytest.raises(ValueError, match='evaluation'):
        risk.validate_bindings(bindings)


def test_scales_allow_one_category_and_reject_empty(_native):
    """A one-cell decision table is complete, an empty table is undefined."""
    config = _criteria(_native[0])
    for key in ('likelihood', 'impact', 'bands', 'rules'):
        config[key] = config[key][:1]
    config['tolerance'] = {'threat_max': 'low', 'opportunity_min': 'low'}
    assert risk.validate_criteria(config) is None
    config['rules'] = []
    with pytest.raises(ValueError, match='rules'):
        risk.validate_criteria(config)


@pytest.mark.parametrize('defect', ['overlap', 'missing', 'reverse', 'unknown', 'duplicate', 'extra', 'boolean'])
def test_invalid_criteria_fail_at_enrollment(_native, defect):
    """Reject ambiguous, malformed or nonmonotone total tables before assessment."""
    config = _criteria(_native[0])
    if defect == 'overlap':
        config['rules'].append(config['rules'][0])
    elif defect == 'missing':
        config['rules'].pop()
    elif defect == 'reverse':
        config['rules'][0]['band'] = 'high'
    elif defect == 'unknown':
        config['rules'][1]['likelihood'] = 'undefined'
    elif defect == 'duplicate':
        config['impact'].append(config['impact'][0])
    elif defect == 'extra':
        config['command'] = 'unexpected'
    else:
        config['thresholds'][0]['limit'] = True
    with pytest.raises(ValueError):
        risk.validate_criteria(config)


def test_scoped_contributions(_locks):
    """Only the selected method contributes its checks to the affected cells."""
    native = risk.obligations(_locks['native'], 'L1.why')
    composed = risk.obligations(_locks['composed'], 'L1.why')
    assert native['criteria'] == composed['criteria']
    assert 'nist80030.scenario' in {row['concept'] for row in composed['mappings']}
    assert 'nist80030.scenario' not in {row['concept'] for row in native['mappings']}
    assert risk.obligations(_locks['native'], 'L2.what')['criteria'] == {}
    assert risk.obligations(_locks['native'], 'L4.who') == {}
    with pytest.raises(ValueError, match='coordinate'):
        risk.obligations(_locks['native'], 'L7.why')


def test_evidence_versions_and_observations(_native):
    """The host must verify the exact operating evidence independently."""
    _, report = _native
    declared, observations = risk.evidence_refs(report)
    assert declared == {row['id'] for row in report['evidence']}
    assert observations == {report['measurements'][0]['evidence']}
    report['evidence'] = []
    assert risk.evidence_refs(report) == (set(), set())
    report['evidence'] = [_example('native-report')['evidence'][0]] * 2
    with pytest.raises(ValueError, match='Duplicate evidence'):
        risk.evidence_refs(report)


def test_identifiers_are_grouped_without_duplication(_native):
    """Retain the shared scenario identities in either projection."""
    _, report = _native
    assert risk.identities(report)['RO'] == {'RO-001', 'RO-002', 'RO-003'}
    assert risk.identities(report)['ME'] == {'ME-001', 'ME-002'}
    report['architecture'] = {}
    assert risk.identities(report)['BA'] == set()
    report['scenarios'].append(report['scenarios'][0])
    with pytest.raises(ValueError, match='Duplicate scenario'):
        risk.identities(report)


@pytest.mark.parametrize('name', ['native', 'customer', 'composed'])
def test_complete_synthetic_trace(_locks, name):
    """Recompute all ratings, including the independent nontradeable limit."""
    report = _example(name + '-report')
    result = risk.validate(_locks[name], report)
    assert result['status'] == 'complete'
    assert result['blockers'] == []
    assert result['evaluations'][1]['breaches'] == ['late-deliveries']
    assert result['evaluations'][1]['decision'] == 'outside'
    assert result['evaluations'][2]['decision'] == 'within'
    assert result['evaluations'][3]['basis'] == 'observed-residual'
    assert report['proposals'][0]['status'] == 'proposed'


def test_customer_table_changes_result_without_rewriting_history(_locks):
    """Identical evidence and scenario receive different decisions under distinct tables."""
    native, customer = _example('native-report'), _example('customer-report')
    assert native['scenarios'] == customer['scenarios']
    assert native['evidence'] == customer['evidence']
    original = risk.validate(_locks['native'], native)
    revised = risk.validate(_locks['customer'], customer)
    assert original['evaluations'][0]['band'] == 'medium'
    assert revised['evaluations'][0]['band'] == 'high'
    assert original['digest'] != revised['digest']
    with pytest.raises(ValueError, match='different methodology'):
        risk.validate(_locks['customer'], native)
    assert risk.validate(_locks['native'], native) == original


def test_parallel_tables_keep_one_scenario_and_one_primary_decision(_locks):
    """Compare local tables without substituting evidence or decision authority."""
    selection = deepcopy(_locks['native']['selection'])
    alternative = deepcopy(_criteria(_locks['customer']))
    _criteria({'selection': selection})['alternative'] = alternative
    lock = registry.resolve(selection)
    report = _example('native-report')
    historical = deepcopy(report)
    report['digest'] = lock['digest']
    assert risk.validate(lock, report)['status'] == 'pending'
    row = _example('customer-report')['assessments'][0]
    row.update(id='comparison-1', alternative=alternative['id'],
               method=registry.digest({'provider': row['method'], 'criteria': row['criteria']}))
    row['evidence'].append(report['context']['appetite']['evidence'])
    report['assessments'].append(row)
    result = risk.validate(lock, report)
    assert result['status'] == 'complete'
    primary, comparison = result['evaluations'][0], result['evaluations'][-1]
    assert primary['scenario'] == comparison['scenario'] == 'RO-001'
    assert (primary['decision'], comparison['decision']) == ('within', 'outside')
    assert comparison['alternative'] == alternative['id']
    assert risk.validate(_locks['native'], historical)['status'] == 'complete'
    with pytest.raises(ValueError, match='different methodology'):
        risk.validate(_locks['native'], report)
    duplicate = dict(row, id='another-comparison')
    report['assessments'].append(duplicate)
    with pytest.raises(ValueError, match='duplicate alternative'):
        risk.validate(lock, report)
    report['assessments'].pop()
    report['treatments'][0]['assessment'] = row['id']
    with pytest.raises(ValueError, match='baseline assessment'):
        risk.validate(lock, report)
    report['treatments'][0]['assessment'] = primary['assessment']
    for field in ('method', 'criteria'):
        original = row[field]
        row[field] = report['assessments'][0][field]
        with pytest.raises(ValueError, match='method or criteria'):
            risk.validate(lock, report)
        row[field] = original
    row['evidence'] = ['0' * 64]
    with pytest.raises(ValueError, match='evidence'):
        risk.validate(lock, report)


def test_composed_trace_checks_applicable_design_and_feedback(_locks):
    """The proposed opportunity can use a logical service before component design."""
    report = _example('composed-report')
    assert report['controls'][1]['component'] is None
    assert report['scenarios'][2]['kind'] == 'opportunity'
    assert risk.validate(_locks['composed'], report)['status'] == 'complete'
    changed = deepcopy(report)
    changed['controls'][0]['component'] = None
    with pytest.raises(ValueError, match='component trace'):
        risk.validate(_locks['composed'], changed)
    for orphan in ('SC-002', 'SM-002'):
        changed = deepcopy(report)
        changed['architecture'][orphan] = deepcopy(report['architecture'][orphan[:3] + '001'])
        with pytest.raises(ValueError, match='Unlinked'):
            risk.validate(_locks['composed'], changed)
    for identity, field in [('BA-001', 'drivers'), ('CO-001', 'risks'), ('SS-001', 'policies'),
                            ('SM-001', 'services'), ('SC-001', 'mechanisms'), ('EV-001', 'measures'),
                            ('RM-001', 'objectives')]:
        changed = deepcopy(report)
        del changed['architecture'][identity][field]
        with pytest.raises(ValueError):
            risk.validate(_locks['composed'], changed)
    report['architecture']['CO-001']['risks'] = ['RO-003']
    with pytest.raises(ValueError, match='objective'):
        risk.validate(_locks['composed'], report)


@pytest.mark.parametrize('defect', ['digest', 'criteria', 'method', 'label', 'dimension', 'unit', 'band',
                                    'horizon', 'authority', 'projection', 'proposal', 'evidence', 'role',
                                    'observation', 'scenario', 'treatment', 'aggregate'])
def test_inconsistent_reports_are_rejected(_native, defect):
    """A modified assertion must retain its selected method and exact cross-references."""
    lock, report = _native
    assessment = report['assessments'][0]
    if defect == 'digest':
        report['digest'] = '0' * 64
    elif defect in ('criteria', 'method'):
        assessment[defect] = '0' * 64
    elif defect == 'label':
        assessment['likelihood'] = 'unknown'
    elif defect == 'dimension':
        assessment['dimensions'][0]['id'] = 'unsupported'
    elif defect == 'unit':
        assessment['dimensions'][0]['unit'] = 'currency'
    elif defect == 'band':
        assessment['band'] = 'high'
    elif defect == 'horizon':
        report['scenarios'][0]['horizon_days'] = 1
    elif defect == 'authority':
        report['proposals'][0]['delegation'] = report['context']['source']
    elif defect == 'projection':
        report['architecture']['CO-001']['risks'] = ['RO-003']
    elif defect == 'proposal':
        report['proposals'][0]['assessment'] = next(row['id'] for row in report['assessments']
                                                     if row['basis'] == 'projected')
    elif defect == 'evidence':
        assessment['evidence'] = ['0' * 64]
    elif defect == 'role':
        report['proposals'][0]['status'] = 'accepted'
    elif defect == 'observation':
        report['measurements'][0]['control'] = 'routing'
    elif defect == 'scenario':
        report['scenarios'].append(report['scenarios'][0])
    elif defect == 'treatment':
        report['treatments'][0]['alternatives'].pop(0)
    else:
        report['aggregation']['total'] = 42
    with pytest.raises(ValueError):
        risk.validate(lock, report)


@pytest.mark.parametrize('defect', ['appetite', 'unknown', 'gap', 'controls', 'stale', 'contradicted', 'expiry'])
def test_material_uncertainty_remains_pending(_native, defect):
    """Neither missing observations nor missing risk authority can establish completeness."""
    lock, report = _native
    if defect == 'appetite':
        report['context']['appetite'] = None
    elif defect == 'unknown':
        report['assessments'][0].update(likelihood=None, band=None, decision='pending')
    elif defect == 'gap':
        report['gaps'][0]['severity'] = 'material'
    elif defect == 'controls':
        report['controls'][0]['evidence'].remove(report['evidence'][2]['id'])
    elif defect in ('stale', 'contradicted'):
        if defect == 'stale':
            report['evidence'][0]['valid_until'] = '2026-03-30'
        else:
            report['evidence'][0]['status'] = 'contradicted'
        for row in report['assessments']:
            row.update(band=None, decision='pending')
    else:
        report['proposals'][0].update(effective='2026-03-30', expiry='2026-03-31')
        report['assessments'][3]['as_of'] = '2026-03-30'
        report['measurements'][0]['as_of'] = '2026-03-30'
    result = risk.validate(lock, report)
    assert result['status'] == 'pending'
    assert result['blockers']


def test_justified_absence_differs_from_empty_assessment(_native):
    """Empty coverage needs explicit authority, a reason and decision evidence."""
    lock, report = _native
    for field in ('scenarios', 'assessments', 'treatments', 'controls', 'measurements',
                  'proposals', 'gaps', 'profiles', 'deferred_monitoring'):
        report[field] = []
    report['architecture'] = {}
    assert risk.validate(lock, report)['status'] == 'pending'
    report['absence'] = {'scope': report['context']['scope'], 'authority': 'Service owner',
                         'rationale': 'The pilot ended before any dispatch requests were received.',
                         'evidence': [report['context']['appetite']['evidence']]}
    assert risk.validate(lock, report)['status'] == 'complete'
    report['absence']['evidence'] = []
    with pytest.raises(ValueError):
        risk.validate(lock, report)


def test_captured_schemas_are_independent_of_installed_changes(_native, monkeypatch, tmp_path):
    """Only the captured validation contract may be used for a resumed assessment."""
    lock, report = _native
    captured = risk.schemas()
    monkeypatch.setattr(risk, '_ROOT', tmp_path)
    assert risk.validate(lock, report, schemas=captured)['status'] == 'complete'
    captured['report']['title'] = 'Changed title'
    with pytest.raises(ValueError, match='schema identity'):
        risk.validate(lock, report, schemas=captured)


def test_observed_value_cannot_diverge_from_residual_dimension(_native):
    """A changed observed count cannot retain a conflicting within-tolerance result."""
    lock, report = _native
    report['measurements'][0]['value'] = 999
    with pytest.raises(ValueError, match='measurement'):
        risk.validate(lock, report)


def test_observed_value_at_limit_and_beyond(_native):
    """The actual count controls the nontradeable limit independently of the band."""
    lock, report = _native
    row = report['assessments'][3]
    for count, decision in [(5, 'within'), (6, 'outside')]:
        report['measurements'][0]['value'] = count
        row['dimensions'][0]['value'] = count
        row['decision'] = decision
        result = risk.validate(lock, report)
        assert result['status'] == 'complete'
        assert result['evaluations'][3]['breaches'] == ([] if count == 5 else ['late-deliveries'])


@pytest.mark.parametrize('defect', ['missing', 'other', 'evidence', 'threshold'])
def test_observed_dimension_needs_exact_measurement(_native, defect):
    """A residual dimension cannot substitute another observation or an unrelated basis."""
    lock, report = _native
    dimension = report['assessments'][3]['dimensions'][0]
    if defect == 'missing':
        del dimension['measurement']
    elif defect == 'other':
        dimension['measurement'] = 'ME-002'
    elif defect == 'evidence':
        dimension['evidence'] = report['context']['source']
    else:
        report['measurements'][0]['threshold'] = 7
        report['profiles'][0]['tolerance'] = 7
        report['measurements'][1]['threshold'] = 7
    with pytest.raises(ValueError, match='measurement'):
        risk.validate(lock, report)


def test_selected_monitoring_cannot_disappear(_native):
    """Operating controls require observations and a residual assessment."""
    lock, report = _native
    report['measurements'].clear()
    report['proposals'].clear()
    report['assessments'] = [row for row in report['assessments'] if row['basis'] != 'observed-residual']
    for key in list(report['architecture']):
        if key.startswith(('ME-', 'EV-')):
            del report['architecture'][key]
    result = risk.validate(lock, report)
    assert result['status'] == 'pending'
    assert any('monitoring' in issue for issue in result['blockers'])


def test_monitoring_requires_coverage_for_each_treatment(_native):
    """Observation of one treated scenario cannot establish monitoring for another."""
    lock, report = _native
    report['assessments'].pop()
    result = risk.validate(lock, report)
    assert result['status'] == 'pending'
    assert any('treatment-2: monitoring' in issue for issue in result['blockers'])
    report['deferred_monitoring'][0]['treatment'] = 'treatment-2'
    with pytest.raises(ValueError, match='deferral'):
        risk.validate(lock, report)


def test_deferred_monitoring_needs_current_proposed_rollout(_native):
    """An outstanding proposal needs a supported future rollout and explicit disposition."""
    lock, report = _native
    disposition = report['deferred_monitoring'].pop()
    assert risk.validate(lock, report)['status'] == 'pending'
    report['deferred_monitoring'].append(disposition)
    report['treatments'][2]['due'] = report['context']['as_of']
    with pytest.raises(ValueError, match='deferral'):
        risk.validate(lock, report)
    report['treatments'][2]['due'] = '2026-04-15'
    disposition['evidence'] = '0' * 64
    with pytest.raises(ValueError, match='monitoring evidence'):
        risk.validate(lock, report)


def test_legacy_record_does_not_invent_ratings():
    """Preserve existing statements and distinguish historical unknown fields."""
    element = {'id': 'RO-001', 'title': 'Queue delay', 'statement': 'A queue may fail.',
               'kind': 'threat', 'likelihood': 'Rare'}
    projection = risk.legacy_scenario(element)
    assert projection['reported']['likelihood'] == 'Rare'
    assert projection['reported']['impact'] is None
    assert projection['status'] == 'pending'
    assert projection['criteria'] is projection['decision'] is None
    with pytest.raises(ValueError, match='compact'):
        risk.legacy_scenario({'id': 'RO-001'})
