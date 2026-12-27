# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Verify specialist fraud criteria with synthetic, reviewed evidence records."""

from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys
import stat

import pytest
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '.ai/runtime/tools'))
from content_spec import canonical_hash
from fraud_monitoring_assessment import assess, main, project_findings
from technical_security_evidence import load_method_manifest

MANIFEST = ROOT / '.ai/skills/it-role-workflows/references/technical-security-evidence-methods.v1.json'
SCHEMA = ROOT / '.ai/runtime/schema/contracts/fraud-monitoring-assessment-v1.schema.json'
METHOD = 'fraud-monitoring-platform'


def _source(ref, revision='1'):
    return {'ref': ref, 'revision': revision,
            'sha256': hashlib.sha256((ref + revision).encode()).hexdigest()}


@pytest.fixture
def intake():
    value = {'schema_version': 'jai.fraud-monitoring-assessment/1',
            'scope': {'id': 'synthetic-bank-private-scope', 'revision': 's1',
                      'authorization_ref': 'synthetic-authority', 'policy_revision': 'p1',
                      'receiving_duty': 'synthetic accountable owner'},
            'deployment': {'id': 'synthetic-platform', 'revision': 'd1', 'assertions': [
                {'source': _source('synthetic-inventory'), 'product': 'Feedzai',
                 'version': 'SYNTHETIC-only', 'deployment_model': 'synthetic-private-cloud',
                 'installed_modules': ['synthetic-rules']}]},
            'interfaces': [{'id': 'synthetic-transaction-interface', 'revision': 'i1', 'kind': 'api',
                            'sender': 'synthetic-source', 'receiver': 'synthetic-consumer',
                            'source': _source('synthetic-interface-inventory')}],
            'interface_inventory_complete': True,
            'interface_inventory_source': _source('synthetic-interface-inventory'),
            'applicability': [], 'observations': [], 'source_applicability': []}
    _applicable(value, 'transaction-integrity', True)
    _applicable(value, 'fail-mode', True)
    return value


def _criterion(key):
    return load_method_manifest(MANIFEST).criteria[key if key.startswith('fraud-') else f'fraud-{key}']


def _scope(intake, criterion):
    return intake['deployment'] if criterion['scope_kind'] == 'deployment' else intake['interfaces'][0]


def _observe(intake, name, statuses=None, omitted=()):
    criterion = _criterion(name)
    subject = _scope(intake, criterion)
    for role in criterion['required_evidence_roles']:
        if role in omitted:
            continue
        status = (statuses or {}).get(role, 'conforming')
        evidence_source = _source(f'synthetic-local-{name}-{role}-{status}')
        intake['observations'].append({'criterion': criterion['id'], 'criterion_revision': criterion['revision'],
                                      'subject': subject['id'], 'subject_revision': subject['revision'],
                                      'policy_revision': intake['scope']['policy_revision'],
                                      'format': 'fraud-reviewed-evidence', 'format_revision': '1',
                                      'evidence_role': role, 'method': 'examine', 'status': status,
                                      'source': evidence_source})


def _applicable(intake, name, value, subject=None):
    criterion = _criterion(name)
    subject = subject or _scope(intake, criterion)
    intake['applicability'].append({'criterion': criterion['id'], 'criterion_revision': criterion['revision'],
                                    'subject': subject['id'], 'subject_revision': subject['revision'],
                                    'policy_revision': intake['scope']['policy_revision'], 'applicable': value,
                                    'source': _source(f'synthetic-applicability-{name}-{value}')})


def _assess(intake):
    return assess(MANIFEST, json.dumps(intake).encode())


def _result(report, name):
    return next(row for row in report['results'] if row['criterion'] == (name if name.startswith('fraud-') else f'fraud-{name}'))


def test_manifest_contains_all_reusable_criterion_groups_and_no_invented_feedzai_scope():
    manifest = load_method_manifest(MANIFEST)
    criteria = manifest.methods[METHOD]['criteria']
    assert len(criteria) == 20
    assert 'fraud-model-governance' in criteria and 'fraud-fail-mode' in criteria
    for name in criteria:
        row = manifest.criteria[name]
        assert row['applicability'] and row['required_evidence_roles'] and row['permitted_methods']
        assert row['expected_observation'] and row['evaluation_conditions'] and row['limitations']
        assert row['unavailable_evidence'] and {source['kind'] for source in row['criterion_sources']} >= {
            'client-policy', 'regulatory', 'industry-practice'}
    assert all(product[0] != 'feedzai' for product in manifest.products)
    profile = json.loads((MANIFEST.parent / 'feedzai-assessment-profile.v1.json').read_bytes())
    assert profile['qualification'] == 'evidence-guidance-only' and profile['qualified_product_scopes'] == []
    assert len(profile['intake_template']) == 10
    Draft202012Validator.check_schema(json.loads(SCHEMA.read_bytes()))


def test_authenticated_transaction_interface_with_attributed_review(intake):
    _observe(intake, 'service-identity-authentication')
    result = _result(_assess(intake), 'service-identity-authentication')
    assert result['status'] == 'conforming'
    assert {row['role'] for row in result['evidence']} == {'identity-binding', 'authentication-evidence'}
    assert all(row['source']['sha256'] for row in result['evidence'])


def test_missing_interface_authentication_evidence_is_pending(intake):
    _observe(intake, 'service-identity-authentication', omitted=('authentication-evidence',))
    result = _result(_assess(intake), 'service-identity-authentication')
    assert result['status'] == 'pending'
    assert result['missing_evidence_roles'] == ['authentication-evidence']
    assert result['evidence_request']


def test_unexplained_transaction_mismatch_is_reviewed_deviation(intake):
    # The assessor reconciled the aligned source and consumer record sets,
    # identified unmatched transactions and recorded the discrepancy locally.
    _observe(intake, 'transaction-integrity', {'reconciliation': 'deviation'})
    result = _result(_assess(intake), 'transaction-integrity')
    assert result['status'] == 'deviation'
    assert result['reason'] == 'reviewed-evidence-deviation'
    assert any(row['role'] == 'reconciliation' and row['status'] == 'deviation' for row in result['evidence'])


def test_transaction_and_fail_mode_applicability_is_scoped_per_interface(intake):
    administrative = {'id': 'synthetic-admin', 'revision': 'i2', 'kind': 'api',
                      'sender': 'synthetic-admin-client', 'receiver': 'synthetic-platform',
                      'source': _source('synthetic-admin-inventory')}
    intake['interfaces'].append(administrative)
    _observe(intake, 'transaction-integrity')
    report = _assess(intake)
    transaction = [row for row in report['results'] if row['criterion'] == 'fraud-transaction-integrity']
    assert {row['subject']: row['status'] for row in transaction} == {
        intake['interfaces'][0]['id']: 'conforming', administrative['id']: 'pending'}
    for name in ('transaction-integrity', 'fail-mode'):
        _applicable(intake, name, False, subject=administrative)
    report = _assess(intake)
    excluded = [row for row in report['results'] if row['subject'] == administrative['id']
                and row['criterion'] in ('fraud-transaction-integrity', 'fraud-fail-mode')]
    assert len(excluded) == 2 and all(row['status'] == 'not-applicable' for row in excluded)


def test_unproved_privileged_rule_approval_stays_pending(intake):
    _applicable(intake, 'fraud-rule-change-governance', True)
    _observe(intake, 'fraud-rule-change-governance', omitted=('approval-review',))
    result = _result(_assess(intake), 'fraud-rule-change-governance')
    assert result['status'] == 'pending'
    assert result['missing_evidence_roles'] == ['approval-review']


def test_attributable_reviewed_dual_control_supports_scoped_conclusion(intake):
    _applicable(intake, 'fraud-rule-change-governance', True)
    # Exact change, approved policy, independent approval and audit actors
    # were reviewed by the assessor against the same deployed revision.
    _observe(intake, 'fraud-rule-change-governance')
    result = _result(_assess(intake), 'fraud-rule-change-governance')
    assert result['status'] == 'conforming' and len(result['evidence']) == 4
    assert result['applicability_evidence']


def test_unknown_model_applicability_and_explicit_exclusion(intake):
    assert _result(_assess(intake), 'model-governance')['reason'] == 'applicability-unknown-or-conflicting'
    _applicable(intake, 'model-governance', False)
    assert _result(_assess(intake), 'model-governance')['status'] == 'not-applicable'
    _applicable(intake, 'model-governance', True)
    assert _result(_assess(intake), 'model-governance')['status'] == 'pending'


@pytest.mark.parametrize('name,missing', [
    ('audit-evidence-integrity', 'audit-observation'),
    ('fail-mode', 'failure-observation'),
    ('operational-resilience', 'resilience-test'),
    ('backup-recovery', 'restore-test'),
])
def test_unevidenced_operating_control_is_pending(intake, name, missing):
    _observe(intake, name, omitted=(missing,))
    result = _result(_assess(intake), name)
    assert result['status'] == 'pending' and result['missing_evidence_roles'] == [missing]


def test_unknown_product_version_keeps_deployment_and_product_profile_pending(intake):
    intake['deployment']['assertions'][0]['version'] = None
    _observe(intake, 'deployment-trust-boundaries')
    report = _assess(intake)
    assert report['product_profile']['status'] == 'pending-version'
    assert report['product_profile']['evidence_requests']
    assert _result(report, 'deployment-trust-boundaries')['reason'] == 'deployment-baseline-incomplete'


def test_contradictory_deployment_sources_hold_dependent_findings(intake):
    _observe(intake, 'service-identity-authentication')
    original = intake['deployment']['assertions'][0]
    intake['deployment']['assertions'].append({**original, 'source': _source('synthetic-other-inventory'),
                                               'deployment_model': 'synthetic-other-deployment'})
    report = _assess(intake)
    assert report['product_profile']['status'] == 'pending-product-identity'
    assert _result(report, 'service-identity-authentication')['reason'] == 'conflicting-deployment-evidence'
    assert report['coverage']['conforming'] == 0


def test_other_products_use_generic_criteria_without_feedzai_profile(intake):
    intake['deployment']['assertions'][0]['product'] = 'Synthetic other platform'
    _observe(intake, 'service-identity-authentication')
    report = _assess(intake)
    assert report['product_profile']['status'] == 'not-selected'
    assert _result(report, 'service-identity-authentication')['status'] == 'conforming'


def test_stale_policy_criterion_and_subject_bindings_do_not_resolve_evidence(intake):
    _observe(intake, 'service-identity-authentication')
    intake['observations'][0]['subject_revision'] = 'prior-i'
    intake['observations'][1]['policy_revision'] = 'prior-p'
    assert _result(_assess(intake), 'service-identity-authentication')['status'] == 'pending'


def test_conflicting_role_and_source_evidence_remains_pending(intake):
    _observe(intake, 'service-identity-authentication')
    prior = intake['observations'][0]
    intake['observations'].append({**prior, 'source': _source('synthetic-another-reviewed-record'),
                                   'status': 'deviation'})
    assert _result(_assess(intake), 'service-identity-authentication')['reason'] == 'conflicting-evidence'
    intake['observations'][-1]['source'] = {**prior['source'], 'sha256': 'a' * 64}
    assert _result(_assess(intake), 'service-identity-authentication')['reason'] == 'conflicting-evidence'


def test_missing_interface_inventory_cannot_omit_interface_criteria(intake):
    intake['interfaces'] = []
    intake['applicability'] = []
    intake['interface_inventory_complete'] = False
    report = _assess(intake)
    assert _result(report, 'transaction-integrity')['reason'] == 'interface-inventory-unavailable'
    assert _result(report, 'deployment-trust-boundaries')['status'] == 'pending'
    assert report['coverage']['pending'] == 20


def test_complete_scoped_evidence_can_only_prepare_independent_review(intake):
    manifest = load_method_manifest(MANIFEST)
    for criterion_id in manifest.methods[METHOD]['criteria']:
        name = criterion_id.removeprefix('fraud-')
        criterion = manifest.criteria[criterion_id]
        if criterion['applicability']['condition'] not in ('always', 'api-or-messaging', 'transaction-ingestion', 'decision-critical-interface'):
            _applicable(intake, name, False)
        else:
            _observe(intake, name)
    report = _assess(intake)
    assert report['coverage'] == {'conforming': 16, 'deviation': 0, 'pending': 0, 'not-applicable': 4}
    assert report['disposition'] == 'prepare-independent-review'
    assert report['product_profile']['qualification'] == 'evidence-guidance-only'
    assert all(src['disposition'] == 'pending' for row in report['results'] for src in row['criterion_sources'])


def _projection_permissions(report, selected):
    return [{'id': f'grant-{index}', 'report_sha256': report['report_sha256'],
             'scope': report['scope_ref'], 'finding': finding, 'recipient': 'approved-reviewer',
             'purpose': 'security-assessment', 'status': 'active',
             'expires_at': '2026-12-18T12:01:00+00:00'} for index, finding in enumerate(selected)]


def _project(report, selected, permissions, key=b'a' * 32, **kwargs):
    options = {'manifest_path': MANIFEST, 'recipient': 'approved-reviewer', 'now': datetime(2026, 12, 18, 12, tzinfo=timezone.utc),
               'key': key, **kwargs}
    return project_findings(report, selected, permissions, **options)


def test_projection_omits_raw_local_references_and_keeps_stable_pseudonyms(intake):
    _observe(intake, 'service-identity-authentication')
    report = _assess(intake)
    selected = [_result(report, 'service-identity-authentication')['finding_id']]
    permissions = _projection_permissions(report, selected)
    first = project_findings(report, selected, permissions, manifest_path=MANIFEST, recipient='approved-reviewer',
                             now=datetime(2026, 12, 18, 12, tzinfo=timezone.utc), key=b'a' * 32)
    assert len(first['results']) == 1
    assert first == _project(report, selected, permissions)
    assert first != _project(report, selected, permissions, key=b'b' * 32)
    encoded = json.dumps(first)
    for private in ('synthetic-', 'SYNTHETIC-only', report['report_sha256'], report['intake_sha256'],
                    intake['observations'][0]['source']['sha256']):
        assert private not in encoded
    assert _result(first, 'service-identity-authentication')['status'] == 'conforming'
    assert len(first['results']) == 1 and sum(first['coverage'].values()) == 1
    with pytest.raises(ValueError, match='key'):
        _project(report, selected, permissions, key=b'short')
    modified = deepcopy(report)
    modified['coverage']['pending'] = 999
    with pytest.raises(ValueError, match='binding'):
        _project(modified, selected, permissions)


def test_projection_holds_missing_expired_mismatched_and_ambiguous_permissions(intake):
    report = _assess(intake)
    selected = [_result(report, 'service-identity-authentication')['finding_id']]
    permissions = _projection_permissions(report, selected)
    with pytest.raises(ValueError, match='held'):
        _project(report, selected, [])
    with pytest.raises(ValueError, match='held'):
        _project(report, selected, permissions, now=datetime(2026, 12, 18, 12, 1, tzinfo=timezone.utc))
    with pytest.raises(ValueError, match='held'):
        _project(report, selected, permissions, recipient='other-reviewer')
    with pytest.raises(ValueError, match='held'):
        _project(report, selected, [{**permissions[0], 'scope': 'other-scope'}])
    with pytest.raises(ValueError, match='held'):
        _project(report, selected, [permissions[0], permissions[0]])
    with pytest.raises(ValueError, match='selection'):
        _project(report, [], permissions)
    with pytest.raises(ValueError, match='selection'):
        _project(report, selected * 2, permissions)


def test_injected_fields_in_a_changed_report_cannot_leak_or_reuse_permission(intake):
    report = _assess(intake)
    selected = [_result(report, 'service-identity-authentication')['finding_id']]
    permissions = _projection_permissions(report, selected)
    _result(report, 'service-identity-authentication')['injected_raw_record'] = 'SYNTHETIC sensitive raw value'
    report['report_sha256'] = canonical_hash({name: value for name, value in report.items()
                                               if name != 'report_sha256'})
    with pytest.raises(ValueError, match='held'):
        _project(report, selected, permissions)
    changed_permissions = _projection_permissions(report, selected)
    projection = _project(report, selected, changed_permissions)
    assert 'raw value' not in json.dumps(projection)


@pytest.mark.parametrize('field', ['criterion', 'criterion_revision', 'reason', 'receiving_role',
                                   'missing_evidence_roles', 'evidence_role', 'method_revision'])
def test_unauthorized_projection_codes_are_rejected_even_with_matching_permission(intake, field):
    _observe(intake, 'service-identity-authentication')
    report = _assess(intake)
    row = _result(report, 'service-identity-authentication')
    selected = [row['finding_id']]
    raw = 'SYNTHETIC private record'
    if field == 'method_revision':
        report[field] = raw
    elif field == 'missing_evidence_roles':
        row[field] = [raw]
    elif field == 'evidence_role':
        row['evidence'][0]['role'] = raw
    else:
        row[field] = raw
    report['report_sha256'] = canonical_hash({name: value for name, value in report.items()
                                               if name != 'report_sha256'})
    with pytest.raises(ValueError, match='projection|method binding'):
        _project(report, selected, _projection_permissions(report, selected))


def test_strict_contract_rejects_raw_fields_wrong_role_and_duplicate_keys(intake):
    intake['raw_transaction'] = 'synthetic secret'
    with pytest.raises(ValueError, match='contract') as caught:
        _assess(intake)
    assert 'synthetic secret' not in str(caught.value)
    del intake['raw_transaction']
    _observe(intake, 'service-identity-authentication')
    intake['observations'][0]['evidence_role'] = 'unregistered-role'
    with pytest.raises(ValueError, match='evidence role'):
        _assess(intake)
    with pytest.raises(ValueError, match='Duplicate'):
        assess(MANIFEST, b'{"scope": {}, "scope": {}}')


def test_cli_writes_owner_only_local_report_without_overwrite(intake, tmp_path):
    source = tmp_path / 'intake.json'
    source.write_text(json.dumps(intake))
    report = tmp_path / 'private.json'
    args = [str(MANIFEST), str(source), '--local-report', str(report)]
    assert main(args) == 0
    assert json.loads(report.read_bytes())['schema_version'] == 'jai.fraud-monitoring-assessment-report/1'
    assert stat.S_IMODE(report.stat().st_mode) == 0o600
    with pytest.raises(SystemExit) as caught:
        main(args)
    assert caught.value.code == 2
