# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Assess offline, scoped, reviewed fraud-platform security evidence.

This component checks evidence applicability, coverage and consistency. It does
not interpret raw bank records, qualify vendor features, collect data or admit
an external disclosure. Its local report and optional allowlisted projection
are inputs to the existing technical assessment review and authority gates.
"""

import argparse
from collections import Counter, defaultdict
import hashlib
import hmac
import json
import os
from pathlib import Path

from jsonschema import Draft202012Validator, ValidationError

from content_spec import canonical_hash
from technical_security_evidence import evaluate_referral_precondition, load_method_manifest


_METHOD = 'fraud-monitoring-platform'
_SCHEMA = Path(__file__).resolve().parents[1] / 'schema/contracts/fraud-monitoring-assessment-v1.schema.json'
_PROFILE = 'feedzai-assessment-profile.v1.json'
_STATES = ('conforming', 'deviation', 'pending', 'not-applicable')
_CONDITIONS = {'always', 'api-or-messaging', 'rule-management', 'model-use',
               'case-management', 'third-party-service', 'transaction-ingestion',
               'decision-critical-interface'}


def _decode(raw):
    def pairs(entries):
        value = dict(entries)
        if len(entries) != len(value):
            raise ValueError('Duplicate field in supplied JSON')
        return value

    def reject_constant(_value):
        raise ValueError('Invalid nonfinite value in supplied JSON')

    try:
        return json.loads(raw, object_pairs_hook=pairs, parse_constant=reject_constant)
    except (UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError('Invalid supplied JSON') from exc


def _validate(document, definition=None):
    schema = _decode(_SCHEMA.read_bytes())
    if definition:
        schema = {'$schema': schema['$schema'], '$defs': schema['$defs'],
                  '$ref': '#/$defs/' + definition}
    try:
        Draft202012Validator(schema).validate(document)
    except ValidationError as exc:
        # Validation errors can otherwise reproduce rejected customer values.
        raise ValueError('Invalid fraud assessment contract') from None


def _manifest_criteria(manifest):
    method = manifest.methods.get(_METHOD)
    if not method or method.get('selection') != 'explicit-specialist-workflow-intake':
        raise ValueError('Missing specialist method declaration')
    criteria = {key: manifest.criteria[key] for key in method['criteria']}
    for key, row in criteria.items():
        roles = row.get('required_evidence_roles', [])
        if (row.get('scope_kind') not in ('deployment', 'interface')
                or row.get('applicability', {}).get('condition') not in _CONDITIONS
                or not roles or len(roles) != len(set(roles))
                or not row.get('permitted_methods')
                or not set(row['permitted_methods']) <= {'examine', 'test-record'}
                or row.get('formats') != ['fraud-reviewed-evidence']
                or not all(isinstance(row.get(field), str) and row[field] for field in
                           ('receiving_role', 'evidence_request', 'expected_observation',
                            'evaluation_conditions', 'limitations', 'unavailable_evidence'))
                or not row.get('criterion_sources')):
            raise ValueError(f'Invalid specialist criterion declaration: {key}')
    return method, criteria


def _profile(path, method):
    if method.get('profile_refs') != [_PROFILE]:
        raise ValueError('Invalid product profile reference')
    raw = (path.parent / _PROFILE).read_bytes()
    profile = _decode(raw)
    if (profile.get('schema') != 'jai.technical-security-product-profile/v1'
            or profile.get('method') != _METHOD
            or profile.get('product') != 'feedzai'
            or profile.get('qualification') != 'evidence-guidance-only'
            or profile.get('qualified_product_scopes') != []
            or not isinstance(profile.get('revision'), str)
            or not profile.get('aliases')
            or not profile.get('intake_template')):
        raise ValueError('Invalid evidence-guidance product profile')
    return profile, hashlib.sha256(raw).hexdigest()


def _source_key(source):
    return source['ref'], source['revision']


def _source_conflicts(intake):
    sources = [assertion['source'] for assertion in intake['deployment']['assertions']]
    for group in ('interfaces', 'applicability', 'observations', 'source_applicability'):
        sources.extend(row['source'] for row in intake[group])
    sources.append(intake['interface_inventory_source'])
    digests = defaultdict(set)
    for source in sources:
        digests[_source_key(source)].add(source['sha256'])
    return {key for key, values in digests.items() if len(values) > 1}


def _deployment_facts(intake, profile, conflicts):
    aliases = {alias.casefold() for alias in profile['aliases']} | {profile['product']}
    values = defaultdict(set)
    for row in intake['deployment']['assertions']:
        if _source_key(row['source']) in conflicts:
            return {}, True
        for field in ('product', 'version', 'deployment_model', 'installed_modules'):
            value = row[field]
            if value is not None:
                if field == 'product':
                    value = profile['product'] if value.casefold() in aliases else value.casefold()
                if field == 'installed_modules':
                    value = tuple(sorted(value))
                values[field].add(value)
    return ({field: next(iter(items)) for field, items in values.items() if len(items) == 1},
            any(len(items) > 1 for items in values.values()))


def _product_disposition(facts, conflict, profile, digest):
    if conflict or not facts.get('product'):
        return {'status': 'pending-product-identity',
                'evidence_requests': ['Reconcile the exact deployed product inventory and source revisions.']}
    if facts['product'] != profile['product']:
        return {'status': 'not-selected', 'evidence_requests': []}
    result = {'profile_id': profile['profile_id'], 'profile_revision': profile['revision'],
              'profile_sha256': digest, 'qualification': profile['qualification']}
    if not facts.get('version'):
        return {**result, 'status': 'pending-version',
                'evidence_requests': [profile['intake_template'][0]['request']]}
    return {**result, 'status': 'evidence-guidance-only',
            'evidence_requests': ['Obtain official security and interface documentation for the exact installed version, enabled modules and deployment, plus corroborating customer control evidence.']}


def _subject_index(intake):
    deployment = intake['deployment']
    indexed = {deployment['id']: ('deployment', deployment)}
    for interface in intake['interfaces']:
        if interface['id'] in indexed:
            raise ValueError('Duplicate assessment subject identifier')
        indexed[interface['id']] = ('interface', interface)
    return indexed


def _evidence_index(rows, indexed, criteria, scope, *, applicability=False):
    result = defaultdict(list)
    for row in rows:
        criterion = criteria.get(row['criterion'])
        subject = indexed.get(row['subject'])
        if (criterion is None or subject is None
                or subject[0] != criterion['scope_kind']):
            raise ValueError('Unregistered criterion or subject scope')
        if applicability:
            if criterion['applicability']['condition'] == 'always':
                raise ValueError('Universal criterion cannot be excluded by applicability assertion')
        elif (row['evidence_role'] not in criterion['required_evidence_roles']
              or row['method'] not in criterion['permitted_methods']):
            raise ValueError('Unsupported evidence role or method')
        if (row['subject_revision'] == subject[1]['revision']
                and row['criterion_revision'] == criterion['revision']
                and row['policy_revision'] == scope['policy_revision']):
            result[(row['subject'], row['criterion'])].append(row)
    return result


def _applicability(criterion, subject, assertions, conflicts):
    condition = criterion['applicability']['condition']
    if condition == 'always':
        return True, []
    if any(_source_key(row['source']) in conflicts for row in assertions):
        return None, []
    values = {row['applicable'] for row in assertions}
    sources = [row['source'] for row in assertions]
    if condition == 'api-or-messaging' and subject['kind'] != 'unknown':
        values.add(subject['kind'] in ('api', 'messaging'))
        sources.append(subject['source'])
    return (next(iter(values)) if len(values) == 1 else None), sources


def _evidence_result(criterion, observations, conflicts):
    grouped = defaultdict(list)
    evidence = []
    conflict = False
    for row in observations:
        if _source_key(row['source']) in conflicts:
            conflict = True
            continue
        grouped[row['evidence_role']].append(row)
        item = {'source': row['source'], 'role': row['evidence_role'],
                'method': row['method'], 'status': row['status']}
        if item not in evidence:
            evidence.append(item)
    missing = []
    states = []
    for role in criterion['required_evidence_roles']:
        available = {row['status'] for row in grouped[role]}
        if len(available) != 1 or 'pending' in available:
            missing.append(role)
            conflict |= len(available) > 1
        else:
            states.extend(available)
    if conflict or missing:
        status = 'pending'
        reason = 'conflicting-evidence' if conflict else 'evidence-role-incomplete'
    else:
        status = 'deviation' if 'deviation' in states else 'conforming'
        reason = 'reviewed-evidence-deviation' if status == 'deviation' else 'reviewed-evidence-conforming'
    return status, reason, missing, evidence


def _criterion_sources(criterion, rows, scope, conflicts):
    dispositions = []
    for source in criterion['criterion_sources']:
        candidates = [row for row in rows if row['kind'] == source['kind']
                      and row['reference'] == source['reference']
                      and row['policy_revision'] == scope['policy_revision']
                      and _source_key(row['source']) not in conflicts]
        statuses = {row['status'] for row in candidates}
        disposition = next(iter(statuses)) if len(statuses) == 1 else 'pending'
        dispositions.append({**source, 'disposition': disposition,
                             'applicability_evidence': candidates})
    return dispositions


def _finding(scope, criterion, subject_id, subject_revision, subject_kind, result,
             applicable_sources, regulatory_sources):
    status, reason, missing, evidence = result
    identity = canonical_hash([scope['id'], scope['revision'], scope['policy_revision'],
                               criterion['id'], criterion['revision'], subject_kind,
                               subject_id, subject_revision])
    return {'finding_id': identity, 'criterion': criterion['id'],
            'criterion_revision': criterion['revision'], 'subject': subject_id,
            'subject_revision': subject_revision, 'subject_kind': subject_kind,
            'status': status, 'reason': reason, 'missing_evidence_roles': missing,
            'evidence': evidence, 'applicability_evidence': applicable_sources,
            'criterion_sources': regulatory_sources,
            'expected_observation': criterion['expected_observation'],
            'evaluation_conditions': criterion['evaluation_conditions'],
            'limitations': criterion['limitations'],
            'evidence_request': criterion['evidence_request'] if status == 'pending' else None,
            'receiving_role': criterion['receiving_role'],
            'receiving_duty': scope['receiving_duty']}


def assess(manifest_path, intake_bytes):
    """Produce a private evidence disposition from an explicitly supplied intake.

    Args:
        manifest_path: Trusted local method manifest; its companion product
            profile is loaded from the same directory.
        intake_bytes: Exact bytes of a reviewed, normalized version-1 JSON
            intake. The caller establishes the authorized scope and verifies
            custody of all referenced original evidence before invoking.
    Returns:
        A local report with host-generated finding IDs, source bindings,
        mandatory coverage gaps and profile status for independent review.
    Raises:
        OSError: A required local file cannot be read.
        ValueError: A contract, manifest or scope binding is malformed.
    """
    manifest_path = Path(manifest_path)
    manifest_raw = manifest_path.read_bytes()
    _decode(manifest_raw)
    manifest = load_method_manifest(manifest_raw)
    method, criteria = _manifest_criteria(manifest)
    profile, profile_digest = _profile(manifest_path, method)
    intake = _decode(intake_bytes)
    _validate(intake)
    scope = intake['scope']
    indexed = _subject_index(intake)
    conflicts = _source_conflicts(intake)
    facts, deployment_conflict = _deployment_facts(intake, profile, conflicts)
    profile_disposition = _product_disposition(facts, deployment_conflict, profile, profile_digest)
    evidence = _evidence_index(intake['observations'], indexed, criteria, scope)
    applicability = _evidence_index(intake['applicability'], indexed, criteria, scope,
                                    applicability=True)
    inventory_complete = (intake['interface_inventory_complete']
                          and _source_key(intake['interface_inventory_source']) not in conflicts)
    results = []
    for criterion in criteria.values():
        kind = criterion['scope_kind']
        subjects = [row for subject_kind, row in indexed.values() if subject_kind == kind]
        sources = _criterion_sources(criterion, intake['source_applicability'], scope, conflicts)
        if not subjects:
            result = ('pending', 'interface-inventory-unavailable', criterion['required_evidence_roles'], [])
            results.append(_finding(scope, criterion, scope['id'], scope['revision'],
                                    'interface-inventory-gap', result, [], sources))
        for subject in subjects:
            key = subject['id'], criterion['id']
            applicable, applicable_sources = _applicability(criterion, subject, applicability[key], conflicts)
            result = _evidence_result(criterion, evidence[key], conflicts)
            reason = None
            if deployment_conflict:
                reason = 'conflicting-deployment-evidence'
            elif kind == 'interface' and (_source_key(subject['source']) in conflicts
                                          or not subject['sender'] or not subject['receiver']
                                          or subject['kind'] == 'unknown'):
                reason = 'interface-scope-incomplete'
            elif criterion['id'] == 'fraud-deployment-trust-boundaries' and (
                    len(facts) != 4 or not inventory_complete or not intake['interfaces']):
                reason = 'deployment-baseline-incomplete'
            elif applicable is None:
                reason = 'applicability-unknown-or-conflicting'
            if reason:
                result = ('pending', reason, result[2], result[3])
            elif applicable is False:
                # Explicit contradictory observations cannot be used to pass an excluded scope.
                result = ('pending', 'applicability-conflicts-with-observations', [], result[3]) if evidence[key] else (
                    'not-applicable', 'evidenced-inapplicability', [], [])
            results.append(_finding(scope, criterion, subject['id'], subject['revision'],
                                    kind, result, applicable_sources, sources))
    counts = Counter(row['status'] for row in results)
    coverage = {status: counts[status] for status in _STATES}
    report = {'schema_version': 'jai.fraud-monitoring-assessment-report/1',
              'scope': scope, 'scope_ref': canonical_hash(scope), 'intake_sha256': hashlib.sha256(intake_bytes).hexdigest(),
              'manifest_revision': manifest.revision, 'manifest_sha256': manifest.digest,
              'method': _METHOD, 'method_revision': method['revision'],
              'product_profile': profile_disposition,
              'deployment_inventory': intake['deployment'],
              'interface_inventory': intake['interfaces'],
              'interface_inventory_complete': inventory_complete,
              'coverage': coverage, 'results': results,
              'disposition': 'hold-required-use' if coverage['pending'] else 'prepare-independent-review'}
    report['report_sha256'] = canonical_hash(report)
    return report


def _validate_projection_codes(row, criteria):
    criterion = criteria.get(row.get('criterion'))
    reasons = {'conflicting-evidence', 'evidence-role-incomplete',
               'reviewed-evidence-deviation', 'reviewed-evidence-conforming',
               'interface-inventory-unavailable', 'conflicting-deployment-evidence',
               'interface-scope-incomplete', 'deployment-baseline-incomplete',
               'applicability-unknown-or-conflicting', 'applicability-conflicts-with-observations',
               'evidenced-inapplicability'}
    if (criterion is None or row.get('criterion_revision') != criterion['revision']
            or row.get('receiving_role') != criterion['receiving_role']
            or row.get('reason') not in reasons):
        raise ValueError('Unregistered projection code')
    roles = set(criterion['required_evidence_roles'])
    if (not set(row['missing_evidence_roles']) <= roles
            or any(item['role'] not in roles for item in row['evidence'])):
        raise ValueError('Unregistered projection evidence role')


def project_findings(report, selected_ids, permissions, *, manifest_path, recipient, now, key):
    """Prepare selected findings within the verified, current referral scope.

    Args:
        report: The unmodified, private report produced by :func:`assess`.
        selected_ids: Explicit selection of report finding identifiers.
        permissions: Permission records already verified by the governing
            authority mechanism, bound to the exact report and scope.
        manifest_path: Trusted local method manifest used for the exact report.
        recipient: Exact authorized assessment receiving duty.
        now: Timezone-aware current datetime for referral checks.
        key: At least 32 secret bytes retained locally for stable pseudonyms.
            Reuse only within the intended engagement scope.
    Returns:
        A strict allowlisted JSON projection containing only selected,
        eligible findings. The workflow retains responsibility for disclosure.
    Raises:
        ValueError: Invalid report binding, selection, permission or key.
    """
    if not isinstance(key, bytes) or len(key) < 32:
        raise ValueError('Projection requires an engagement-local key of at least 32 bytes')
    expected = canonical_hash({name: value for name, value in report.items() if name != 'report_sha256'})
    if (report.get('schema_version') != 'jai.fraud-monitoring-assessment-report/1'
            or report.get('report_sha256') != expected
            or report.get('scope_ref') != canonical_hash(report['scope'])):
        raise ValueError('Report binding mismatch')
    manifest = load_method_manifest(Path(manifest_path))
    method, criteria = _manifest_criteria(manifest)
    if report.get('manifest_sha256') != manifest.digest or report.get('method_revision') != method['revision']:
        raise ValueError('Report method binding mismatch')
    selected_ids = list(selected_ids)
    if not selected_ids or len(set(selected_ids)) != len(selected_ids):
        raise ValueError('Invalid finding selection')
    indexed = {row['finding_id']: row for row in report['results']}
    if len(indexed) != len(report['results']) or not set(selected_ids) <= indexed.keys():
        raise ValueError('Invalid finding selection')
    permissions = list(permissions)
    scope = report['scope']

    def token(kind, value):
        binding = canonical_hash([scope['id'], scope['revision'], kind, value])
        return hmac.new(key, binding.encode('ascii'), hashlib.sha256).hexdigest()

    results = []
    for identity in selected_ids:
        candidates = [permission for permission in permissions if permission.get('finding') == identity]
        if len(candidates) != 1 or not candidates[0].get('id'):
            raise ValueError('Finding transfer held')
        referral = {'report_sha256': expected, 'finding': identity, 'recipient': recipient,
                    'scope': report['scope_ref'], 'purpose': 'security-assessment',
                    'permission': candidates[0]['id']}
        if evaluate_referral_precondition(referral, permissions, now=now) != 'eligible':
            raise ValueError('Finding transfer held')
        row = indexed[identity]
        _validate_projection_codes(row, criteria)
        results.append({'finding_id': token('finding', row['finding_id']),
                        'criterion': row['criterion'], 'criterion_revision': row['criterion_revision'],
                        'subject_ref': token('subject', [row['subject_kind'], row['subject'], row['subject_revision']]),
                        'status': row['status'], 'reason': row['reason'],
                        'missing_evidence_roles': row['missing_evidence_roles'],
                        'evidence': [{'ref': token('evidence', item['source']), 'role': item['role'],
                                      'status': item['status']} for item in row['evidence']],
                        'receiving_role': row['receiving_role']})
    counts = Counter(row['status'] for row in results)
    projection = {'schema_version': 'jai.fraud-monitoring-assessment-projection/1',
                  'scope_ref': token('scope', scope['id']),
                  'report_ref': token('report', report['report_sha256']),
                  'method_revision': report['method_revision'],
                  'coverage': {status: counts[status] for status in _STATES},
                  'results': results}
    _validate(projection, 'projection')
    return projection


def main(argv=None):
    """Run the offline assessment with an explicit private destination.

    Args:
        argv: Optional arguments with the manifest, intake and fresh local
            report filename in an approved, private directory.
    Returns:
        Zero after writing the owner-only report; never sends results.
    Raises:
        SystemExit: Input, schema, binding or output creation fails.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest', type=Path)
    parser.add_argument('intake', type=Path)
    parser.add_argument('--local-report', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        report = assess(args.manifest, args.intake.read_bytes())
        descriptor = os.open(args.local_report, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, 'w', encoding='utf-8') as output:
            json.dump(report, output, indent=2)
            output.write('\n')
    except (OSError, ValueError):
        parser.exit(2, 'Fraud assessment input or private output could not be validated.\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
