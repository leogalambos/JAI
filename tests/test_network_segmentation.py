# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Exercise offline symbolic network analysis, projection and supplied adapters."""

from copy import deepcopy
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '.ai/runtime/tools'))
import network_segmentation as segmentation

SOURCE = {'ref': 'synthetic-evidence', 'revision': '1', 'sha256': 'a' * 64,
          'locator': 'record'}
SERVICE = {'protocol': 6, 'port_start': 443, 'port_end': 443}
AS_OF = '2026-12-18T18:00:00Z'


def _record(identity, **fields):
    return {'id': identity, 'source': SOURCE, **fields}


def _rule(identity, order, source, destination, **fields):
    return _record(identity, vendor='normalized', policy='policy', original_id=identity,
                   original_policy_id='policy', enforcement_point='fw', scope='scope',
                   hierarchy=['policy'], order=order, priority=[order],
                   source_selectors=[source], destination_selectors=[destination],
                   source_zones=[], destination_zones=[], services=[SERVICE],
                   action='allow', enabled=True, logging='enabled', nat_refs=[],
                   approval_ref='approval', exception_ref=None, expires_at=None,
                   hit_observation=None, unsupported_features=[], **{}) | fields


def _requirement(identity, src_zone, dst_zone, src_stage, dst_stage, decision='allow',
                 exception_ref=None):
    return _record(identity, source_zone=src_zone, destination_zone=dst_zone,
                   source_stage=src_stage, destination_stage=dst_stage, decision=decision,
                   services=[SERVICE], approval_ref='matrix-approval', exception_ref=exception_ref)


def _baseline():
    networks = [_record('client', cidr='192.0.2.0/28'),
                _record('service', cidr='198.51.100.0/28'),
                _record('development', cidr='203.0.113.0/28'),
                _record('unassigned', cidr='203.0.113.16/28')]
    return {'schema': 'jai.network-segmentation-evidence/v1', 'assessment_id': 'synthetic',
            'scope_ref': 'assessment-scope', 'as_of': AS_OF, 'matrix_revision': '1',
            'matrix_coverage': 'complete', 'cross_stage_policy': 'explicit-exception-required',
            'networks': networks,
            'address_objects': [_record('client-half', cidrs=['192.0.2.0/29'])],
            'zones': [_record(identity) for identity in ('users', 'servers', 'developer')],
            'stages': [_record('PROD'), _record('DEV')],
            'approved_assignments': [_record(f'approved-{network}', network=network, zone=zone,
                                            stage=stage, approval_ref='approved-zoning')
                                     for network, zone, stage in (
                                         ('client', 'users', 'PROD'), ('service', 'servers', 'PROD'),
                                         ('development', 'developer', 'DEV'))],
            'candidate_assignments': [_record('proposed', network='unassigned', zone='users',
                                              stage='PROD', status='proposed')],
            'enforcement_points': [_record('fw', vendor='normalized', platform='fixture',
                                           control_observations=[])],
            'policies': [_record('policy', vendor='normalized', original_id='policy',
                                 enforcement_point='fw', scope='scope', hierarchy=['policy'],
                                 semantics='ordered-first-match-ip-service/v1', coverage='complete',
                                 default_action='deny', nat_status='not-applicable',
                                 limitations=[], semantic_review_ref='reviewed-order')],
            'rules': [], 'communication_requirements': [
                _requirement('allowed', 'users', 'servers', 'PROD', 'PROD'),
                _requirement('prohibited', 'servers', 'users', 'PROD', 'PROD', 'deny')],
            'observed_traffic': [], 'paths': []}


def _find(report, check, subject=None):
    return [(row['status'], row['reason']) for row in report['findings']
            if row['check'] == check and (subject is None or row['subject'] == subject)]


def test_supported_communication_shadowing_and_governance():
    evidence = _baseline()
    evidence['rules'] = [
        _rule('approved', 1, 'client-half', 'service'),
        _rule('duplicate', 2, 'client-half', 'service'),
        _rule('fully-shadowed', 3, 'client-half', 'service', action='deny'),
        _rule('partially-shadowed', 4, 'client', 'service'),
        _rule('prohibited', 5, 'service', 'client', approval_ref=None,
              hit_observation={'count': 0, 'start': None, 'end': None,
                               'reset_status': 'unknown', 'rule_unchanged': 'unknown',
                               'logging_coverage': 'unknown', 'source': SOURCE}),
        _rule('unmapped', 6, 'unassigned', 'service'),
        _rule('cross-stage', 7, 'client', 'development'),
        _rule('disabled', 8, 'development', 'service', enabled=False),
        _rule('expired', 9, 'development', 'client', expires_at='2026-12-17T00:00:00Z'),
    ]
    report = segmentation.analyze(evidence)
    assert ('conforming', 'approved-matrix-coverage') in _find(report, 'matrix-conformance', 'approved')
    assert ('deviation', 'explicit-matrix-prohibition') in _find(report, 'matrix-conformance', 'prohibited')
    assert ('indeterminate', 'unresolved-zone-or-stage') in _find(report, 'matrix-conformance', 'unmapped')
    assert report['unmapped_networks'] == ['unassigned']
    assert ('deviation', 'cross-stage-communication-without-established-exception') in _find(
        report, 'stage-separation', 'cross-stage')
    assert ('observation', 'rule-disabled') in _find(report, 'disabled-rule', 'disabled')
    assert ('observation', 'same-match-and-action') in _find(report, 'duplicate-rule', 'duplicate')
    assert ('observation', 'fully-shadowed') in _find(report, 'shadowing', 'fully-shadowed')
    assert ('observation', 'partially-shadowed') in _find(report, 'shadowing', 'partially-shadowed')
    assert ('observation', 'ordered-opposite-actions') in _find(report, 'conflicting-overlap', 'fully-shadowed')
    assert ('indeterminate', 'zero-hits-without-reliable-period') in _find(report, 'hit-observation', 'prohibited')
    assert ('indeterminate', 'missing-rule-approval') in _find(report, 'rule-approval', 'prohibited')
    assert ('indeterminate', 'missing-or-conflicting-control-evidence') in _find(report, 'management-access', 'fw')
    assert ('deviation', 'expiry-elapsed') in _find(report, 'expired-rule', 'expired')
    assert ('conforming', 'default-deny-evidenced') in _find(report, 'default-deny', 'policy')
    assert all(row['reachable'] == 'indeterminate' for row in report['communications'])
    segmentation._validate_schema(report, 'network-segmentation-findings-v1.schema.json')


def test_approved_cross_stage_exception_and_incomplete_matrix():
    evidence = _baseline()
    evidence['rules'] = [_rule('exception', 1, 'client', 'development')]
    evidence['communication_requirements'].append(
        _requirement('exception', 'users', 'developer', 'PROD', 'DEV', exception_ref='exception-approval'))
    result = segmentation.analyze(evidence)
    assert _find(result, 'stage-separation', 'exception') == [
        ('conforming', 'explicitly-approved-stage-exception')]
    evidence['communication_requirements'].pop()
    evidence['matrix_coverage'] = 'partial'
    assert _find(segmentation.analyze(evidence), 'stage-separation', 'exception')[0][0] == 'indeterminate'


def test_unknown_vendor_features_hold_effect_and_preserve_potential_overlap():
    evidence = _baseline()
    evidence['rules'] = [_rule('allow', 1, 'client', 'service'),
                         _rule('deny', 2, 'client', 'service', action='deny'),
                         _rule('dynamic', 3, 'client', 'service', unsupported_features=['app-id'])]
    report = segmentation.analyze(evidence)
    assert report['coverage']['exact_policy_rules'] == 0
    assert ('indeterminate', 'overlap-effect-unresolved') in _find(report, 'conflicting-overlap', 'deny')
    assert ('indeterminate', 'unsupported-or-incomplete-effective-policy') in _find(report, 'matrix-conformance', 'dynamic')
    assert not any(row['configured'] == 'configured' for row in report['communications'])


def test_conflicting_network_and_matrix_records_remain_unresolved():
    evidence = _baseline()
    evidence['approved_assignments'].append(_record('conflict', network='client', zone='servers',
                                                  stage='PROD', approval_ref='conflict'))
    evidence['rules'] = [_rule('candidate', 1, 'client', 'service')]
    report = segmentation.analyze(evidence)
    assert ('indeterminate', 'conflicting-approved-assignments') in _find(report, 'zone-assignment', 'client')
    assert 'client' in report['unmapped_networks']
    evidence['approved_assignments'].pop()
    evidence['communication_requirements'].append(
        _requirement('conflicting', 'users', 'servers', 'PROD', 'PROD', 'deny'))
    assert ('indeterminate', 'conflicting-matrix-requirements') in _find(
        segmentation.analyze(evidence), 'matrix-conformance', 'candidate')


def test_default_allow_requires_actual_unmatched_traffic():
    evidence = _baseline()
    evidence['policies'][0]['default_action'] = 'allow'
    report = segmentation.analyze(evidence)
    assert _find(report, 'default-deny', 'policy') == [('deviation', 'allow-default-unmatched-traffic')]
    evidence['rules'] = [_rule('terminal', 1, '*', '*', action='deny',
                               services=[{'protocol': 'any', 'port_start': 0, 'port_end': 65535}])]
    assert _find(segmentation.analyze(evidence), 'default-deny', 'policy') == [
        ('conforming', 'explicit-universal-deny')]


def test_missing_nat_and_observation_granularity():
    evidence = _baseline()
    evidence['rules'] = [_rule('half', 1, 'client-half', 'service')]
    evidence['observed_traffic'] = [_record('traffic', source_network='client', destination_network='service',
                                           service=SERVICE, start='2026-12-17T00:00:00Z',
                                           end='2026-12-18T00:00:00Z', enforcement_point='fw',
                                           action='allow', count=2)]
    report = segmentation.analyze(evidence)
    assert next(row for row in report['communications'] if row['rule'] == 'half')['observed'] == 'indeterminate'
    assert any(row['rule'] is None and row['traffic_refs'] == ['traffic'] for row in report['communications'])
    evidence['rules'][0]['source_selectors'] = ['client']
    report = segmentation.analyze(evidence)
    assert next(row for row in report['communications'] if row['rule'] == 'half')['observed'] == 'observed'
    evidence['policies'][0]['nat_status'] = 'unknown'
    report = segmentation.analyze(evidence)
    assert report['coverage']['exact_policy_rules'] == 0
    assert all(row['reachable'] == 'indeterminate' for row in report['communications'])


def test_projection_is_bound_to_current_exact_permissions_and_minimized():
    evidence = _baseline()
    evidence['rules'] = [_rule('private-rule-192.0.2.1', 1, 'client', 'service', approval_ref=None)]
    report = segmentation.analyze(evidence)
    finding = next(row for row in report['findings'] if row['check'] == 'rule-approval')
    now = datetime(2026, 12, 18, 18, tzinfo=timezone.utc)
    permission = {'id': 'permit', 'finding': finding['id'], 'scope': report['scope_ref'],
                  'report_sha256': segmentation._digest(report), 'recipient': 'review-duty',
                  'purpose': 'security-assessment', 'status': 'active', 'expires_at': '2026-12-18T19:00:00Z'}
    projected = segmentation.project_findings(report, [finding['id']], [permission],
                                              recipient='review-duty', now=now, key=b'x' * 32)
    assert '192.0.2' not in json.dumps(projected)
    assert 'assessment-scope' not in json.dumps(projected)
    assert projected == segmentation.project_findings(report, [finding['id']], [permission],
                                                       recipient='review-duty', now=now, key=b'x' * 32)
    for changed in ({**permission, 'expires_at': now.isoformat()},
                    {**permission, 'scope': 'other'}, {**permission, 'report_sha256': 'other'}):
        with pytest.raises(ValueError, match='held'):
            segmentation.project_findings(report, [finding['id']], [changed],
                                           recipient='review-duty', now=now, key=b'x' * 32)
    finding['reason'] = 'Injected private address 192.0.2.1'
    permission['report_sha256'] = segmentation._digest(report)
    with pytest.raises(ValueError, match='Invalid network assessment contract'):
        segmentation.project_findings(report, [finding['id']], [permission],
                                       recipient='review-duty', now=now, key=b'x' * 32)


def test_ipv6_symbolic_analysis_and_service_specific_candidate_matching():
    evidence = _baseline()
    evidence['address_objects'].append(_record('v6', cidrs=['2001:db8::/32']))
    evidence['rules'] = [_rule('v6-wide', 1, 'v6', 'v6', action='deny'),
                         _rule('v6-allow', 2, 'v6', 'v6')]
    report = segmentation.analyze(evidence)
    assert ('observation', 'fully-shadowed') in _find(report, 'shadowing', 'v6-allow')
    assert report['coverage']['candidate_comparisons'] == 1
    evidence['rules'] = [_rule(f'rule-{port}', port, 'client', 'service',
                               services=[{'protocol': 6, 'port_start': port, 'port_end': port}])
                         for port in range(1, 200)]
    report = segmentation.analyze(evidence)
    assert report['coverage']['candidate_comparisons'] == 0


def test_cli_creates_private_report_and_refuses_overwrite(tmp_path):
    source = tmp_path / 'evidence.json'
    source.write_text(json.dumps(_baseline()))
    output = tmp_path / 'report.json'
    assert segmentation.main([str(source), str(output)]) == 0
    assert output.stat().st_mode & 0o777 == 0o600
    report = json.loads(output.read_bytes())
    assert report['input_sha256'] == hashlib.sha256(source.read_bytes()).hexdigest()
    with pytest.raises(SystemExit) as result:
        segmentation.main([str(source), str(output)])
    assert result.value.code == 2


def _adapter_fixture(name):
    return json.loads((ROOT / 'tests/fixtures/network-segmentation' / name).read_bytes())


@pytest.mark.parametrize('name,vendor,expected_actions', [
    ('check-point-ranges.json', 'check-point', ['allow', 'deny']),
    ('azure-arm-policy.json', 'azure-firewall', ['allow', 'deny']),
    ('pan-os-reviewed-policy.json', 'palo-alto-ngfw', ['allow', 'deny', 'deny']),
])
def test_adapter_native_or_reviewed_order_and_assembly(name, vendor, expected_actions):
    from network_policy_adapters import assemble_evidence, normalize_export

    envelope = _adapter_fixture(name)
    normalized = normalize_export(envelope)
    assert normalized['coverage']['complete']
    assert [row['action'] for row in normalized['rules']] == expected_actions
    assert [row['order'] for row in normalized['rules']] == list(range(1, len(expected_actions) + 1))
    assert all(row['vendor'] == vendor for row in normalized['rules'])
    assert all(row['source']['sha256'] == segmentation._digest(envelope) for row in normalized['rules'])
    assert all(row['original_id'] and row['original_policy_id'] for row in normalized['rules'])
    baseline = _baseline()
    baseline['enforcement_points'].append(_record(envelope['enforcement_point'], vendor=vendor,
                                                  platform='fixture', control_observations=[]))
    merged = assemble_evidence(baseline, [normalized])
    report = segmentation.analyze(merged)
    assert report['coverage']['exact_policy_rules'] == len(expected_actions)
    assert _find(report, 'matrix-conformance', normalized['rules'][0]['id']) == [
        ('conforming', 'approved-matrix-coverage')]
    assert ('observation', 'fully-shadowed') in _find(
        report, 'shadowing', normalized['rules'][1]['id'])
    assert all(row['reachable'] == 'indeterminate' for row in report['communications'])
    segmentation._validate_schema(report, 'network-segmentation-findings-v1.schema.json')
    with pytest.raises(ValueError):
        assemble_evidence(baseline, [normalized, normalized])
    with pytest.raises(ValueError):
        assemble_evidence(baseline, [{**normalized, 'scope_ref': 'other-scope'}])


def test_native_adapter_unsupported_features_and_partial_hierarchy():
    from network_policy_adapters import normalize_export

    cp = _adapter_fixture('check-point-ranges.json')
    cp['payload']['pages'].pop()
    assert not normalize_export(cp)['coverage']['complete']
    cp = _adapter_fixture('check-point-ranges.json')
    cp['payload']['pages'][0]['rulebase'][0]['rulebase'][0]['source-ranges']['others'] = ['dynamic']
    result = normalize_export(cp)
    assert not result['coverage']['complete']
    assert 'unresolved-address-object' in result['rules'][1]['unsupported_features']
    cp['payload']['implied_rules_resolved'] = False
    assert 'check-point-implied-rules-resolved-unverified' in normalize_export(cp)['coverage']['limitations']

    azure = _adapter_fixture('azure-arm-policy.json')
    azure['payload']['ip_groups'] = []
    result = normalize_export(azure)
    assert not result['coverage']['complete']
    assert 'unresolved-ip-group' in result['rules'][0]['unsupported_features']
    azure = _adapter_fixture('azure-arm-policy.json')
    azure['default_action'] = 'allow'
    with pytest.raises(ValueError):
        normalize_export(azure)
    azure = _adapter_fixture('azure-arm-policy.json')
    row = azure['payload']['policy_chain'][0]['rule_collection_groups'][0]['properties']['ruleCollections'][0]['rules'][0]
    row['ipProtocols'] = ['Any']
    row['destinationPorts'] = ['0-65535']
    assert {service['protocol'] for service in normalize_export(azure)['rules'][0]['services']} == {6, 17}
    row['destinationFqdns'] = ['synthetic.example']
    assert not normalize_export(azure)['coverage']['complete']

    pan = _adapter_fixture('pan-os-reviewed-policy.json')
    pan['payload']['blocks'][1]['rules'][0]['applications'] = ['fixture-app']
    result = normalize_export(pan)
    assert not result['coverage']['complete']
    assert 'app-id-or-user-id-selector' in result['rules'][0]['unsupported_features']
    pan = _adapter_fixture('pan-os-reviewed-policy.json')
    pan['payload']['blocks'][1]['rules'][0]['from_zones'] = ['unresolved-zone']
    result = normalize_export(pan)
    assert result['rules'][0]['source_zones'] == ['unresolved-zone']
    assert not result['coverage']['complete']


def test_mixed_matrix_service_boundaries_and_retained_unconfigured_requirement():
    evidence = _baseline()
    evidence['communication_requirements'][0]['services'] = [
        {'protocol': 6, 'port_start': 80, 'port_end': 82}]
    evidence['communication_requirements'].append(
        _requirement('denied', 'users', 'servers', 'PROD', 'PROD', 'deny') |
        {'services': [{'protocol': 6, 'port_start': 83, 'port_end': 85}]})
    evidence['rules'] = [_rule('mixed', 1, 'client', 'service',
                               services=[{'protocol': 6, 'port_start': 81, 'port_end': 87}])]
    report = segmentation.analyze(evidence)
    fragments = {row['approved']: (row['flow']['port_start'], row['flow']['port_end'])
                 for row in report['communications'] if row['rule'] == 'mixed'}
    assert fragments == {'approved': (81, 82), 'prohibited': (83, 85), 'indeterminate': (86, 87)}
    assert any(row['rule'] is None and row['requirement_refs'] == ['allowed'] and
               row['configured'] == 'indeterminate' for row in report['communications'])


def test_observed_denied_traffic_independent_of_configured_or_reachable():
    evidence = _baseline()
    evidence['observed_traffic'] = [_record('attempt', source_network='service', destination_network='client',
                                           service=SERVICE, start='2026-12-17T00:00:00Z',
                                           end='2026-12-18T00:00:00Z', enforcement_point='fw',
                                           action='deny', count=2)]
    row = next(row for row in segmentation.analyze(evidence)['communications'] if row['traffic_refs'])
    assert (row['approved'], row['configured'], row['observed'], row['observed_action'], row['reachable']) == (
        'prohibited', 'indeterminate', 'observed', 'deny', 'indeterminate')


def test_conflicting_source_digest_and_duplicate_json_keys_are_rejected(tmp_path):
    evidence = _baseline()
    evidence['networks'][0]['source'] = {**SOURCE, 'sha256': 'b' * 64}
    with pytest.raises(ValueError, match='Conflicting evidence digest'):
        segmentation.analyze(evidence)
    source, output = tmp_path / 'duplicate.json', tmp_path / 'result.json'
    source.write_text('{"schema":"one","schema":"two"}')
    with pytest.raises(SystemExit):
        segmentation.main([str(source), str(output)])
    with pytest.raises(ValueError):
        segmentation._strict_json(b'{"x":NaN}')
    assert not output.exists()


def test_enforcement_path_coverage_gap_and_unrestricted_services():
    evidence = _baseline()
    evidence['enforcement_points'].append(_record('cloud', vendor='azure-firewall', platform='fixture',
                                                  control_observations=[]))
    evidence['paths'] = [_record('unresolved-path', source_network='client', destination_network='service',
                                 enforcement_points=['fw', 'cloud'], route_refs=[], nat_refs=[],
                                 endpoint_refs=[], cloud_control_refs=[], coverage='partial')]
    evidence['rules'] = [_rule('broad', 1, 'client', 'service',
                               services=[{'protocol': 'any', 'port_start': 0, 'port_end': 65535}])]
    report = segmentation.analyze(evidence)
    assert ('indeterminate', 'missing-enforcement-policy') in _find(report, 'policy-coverage', 'cloud')
    assert ('indeterminate', 'path-enforcement-coverage-unresolved') in _find(
        report, 'policy-coverage', 'unresolved-path')
    assert ('indeterminate', 'path-topology-or-control-evidence-incomplete') in _find(
        report, 'reachability', 'unresolved-path')
    assert ('observation', 'unrestricted-service-selector') in _find(report, 'broad-allow', 'broad')


def test_exact_method_manifest_binding_and_mapping_revision(tmp_path):
    path = ROOT / '.ai/skills/it-role-workflows/references/technical-security-evidence-methods.v1.json'
    report = segmentation.analyze(_baseline(), manifest_path=path)
    assert report['method']['manifest_sha256'] == hashlib.sha256(path.read_bytes()).hexdigest()
    assert report['method']['id'] == 'network-segmentation'
    assert report['method']['criteria']['zone-assignment'] == {
        'id': 'network-segmentation-zone-assignment', 'revision': '1'}
    manifest = json.loads(path.read_bytes())
    criterion = next(row for row in manifest['criteria'] if row['id'] == 'network-segmentation-zone-assignment')
    criterion['check_ids'].append('matrix-conformance')
    mismatch = tmp_path / 'manifest.json'
    mismatch.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match='Ambiguous network criterion mapping'):
        segmentation.analyze(_baseline(), manifest_path=mismatch)


def test_historical_observation_compares_with_current_matrix_without_invented_violation():
    evidence = _baseline()
    evidence['observed_traffic'] = [_record('historic-permit', source_network='service',
                                           destination_network='client', service=SERVICE,
                                           start='2026-12-17T00:00:00Z', end='2026-12-18T00:00:00Z',
                                           enforcement_point='fw', action='allow', count=2)]
    report = segmentation.analyze(evidence)
    assert _find(report, 'matrix-conformance', 'historic-permit') == [
        ('observation', 'observed-permitted-traffic-differs-from-current-matrix')]


def test_competing_policy_models_hold_exact_configuration_on_same_point_and_scope():
    evidence = _baseline()
    evidence['policies'].append({**deepcopy(evidence['policies'][0]), 'id': 'competing',
                                 'original_id': 'competing'})
    evidence['rules'] = [_rule('allow-flow', 1, 'client', 'service'),
                         _rule('deny-flow', 1, 'client', 'service', policy='competing',
                               original_policy_id='competing', action='deny')]
    result = segmentation.analyze(evidence)
    assert result['coverage']['exact_policy_rules'] == 0
    for identity in ('policy', 'competing'):
        assert _find(result, 'policy-coverage', identity) == [('indeterminate', 'competing-effective-policy-models')]
        assert _find(result, 'default-deny', identity) == [('indeterminate', 'default-behavior-unresolved')]
    assert all(row['configured'] == 'indeterminate' for row in result['communications'])
    segmentation._validate_schema(result, 'network-segmentation-findings-v1.schema.json')
    evidence['policies'][1]['scope'] = evidence['rules'][1]['scope'] = 'separate-scope'
    assert segmentation.analyze(evidence)['coverage']['exact_policy_rules'] == 2


def test_universal_deny_must_cover_actual_residual_after_preceding_rules():
    evidence = _baseline()
    evidence['policies'][0]['default_action'] = 'allow'
    universal_service = [{'protocol': 'any', 'port_start': 0, 'port_end': 65535}]
    evidence['rules'] = [
        _rule('allow-universe', 1, '*', '*', services=universal_service),
        _rule('deny-universe', 2, '*', '*', action='deny', services=universal_service),
    ]
    report = segmentation.analyze(evidence)
    assert _find(report, 'default-deny', 'policy') == [
        ('indeterminate', 'explicit-universal-deny-fully-shadowed')]
    assert ('observation', 'fully-shadowed') in _find(report, 'shadowing', 'deny-universe')
    segmentation._validate_schema(report, 'network-segmentation-findings-v1.schema.json')
    evidence['rules'][0]['source_selectors'] = ['client']
    assert _find(segmentation.analyze(evidence), 'default-deny', 'policy') == [
        ('conforming', 'explicit-universal-deny')]
