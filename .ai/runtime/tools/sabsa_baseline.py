# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Compile and assess the evidence-bounded JAI delivery profile.

The immutable compiled cell is the authority for structural assessment. These
checks do not establish fact credibility, applicability judgment or approval.
"""

import argparse
import copy
from decimal import Decimal, InvalidOperation
import hashlib
import json
from pathlib import Path
import re
import sys

from jsonschema import Draft202012Validator

import lifecycle as lc


CATALOGUE = Path(__file__).resolve().parents[1] / 'sabsa/baseline-delivery-profile.json'
FORMAT = 'jai.sabsa-baseline-delivery/1'
QUESTIONS = ('what', 'why', 'how', 'who', 'where', 'when')
COORDINATES = {f'L{layer}.{question}': f'L{layer}.{number}'
               for layer in range(1, 7) for number, question in enumerate(QUESTIONS, 1)}
STAGES = ('exploration', 'conceptual', 'detailed-design', 'implementation-readiness',
          'implementation-verification', 'operational-assurance')
APPLICABILITY = ('applicable', 'not-applicable', 'undetermined', 'outside-scope')
SUFFICIENCY = ('sufficient', 'partial', 'insufficient', 'undetermined')
DELIVERY = ('complete', 'partial', 'insufficient-information', 'undetermined-applicability', 'not-required')
PROVENANCE = ('authoritative', 'reported', 'derived', 'proposed', 'assumption', 'observed')
GAP_SEVERITY = ('informational', 'non-blocking', 'material', 'blocking')
RELATION_TYPES = ('justifies', 'refines', 'realizes', 'constrains', 'assigned_to', 'located_in',
                  'interacts_with', 'precedes', 'measures', 'observes', 'feedback_for')
TRACE_TYPES = {'justifies', 'refines', 'realizes'}
TYPED_VALUES = ('quantity', 'duration', 'thresholds', 'measurement', 'observation', 'time-budget',
                'duration-range', 'exception')
_CONTENT_METADATA = {'kind', 'id', 'type', 'status', 'unit', 'measurement_id'}
FACTUAL = {'authoritative', 'reported', 'derived', 'observed'}
PLACEHOLDER = re.compile(r'^(?:(?:tbd|tbc|todo|placeholder|pending confirmation)(?:\b.*)?|'
                         r'(?:unknown|unspecified|not (?:yet )?(?:known|available|established|applicable))(?: yet| at present| at this time)?|'
                         r'to be (?:determined|confirmed|defined|provided)(?:\b.*)?|n/?a|none|[-?.]+)$', re.I)
_TEXT = {'type': 'string', 'minLength': 1}
_ID = {'type': 'string', 'pattern': r'^[A-Za-z0-9][A-Za-z0-9_.:/-]{0,255}$'}


def _enum(values):
    return {'enum': list(values)}


def _array(items, *, unique=False):
    return {'type': 'array', 'items': items, 'uniqueItems': unique}


def _object(**fields):
    return {'type': 'object', 'properties': fields, 'required': list(fields), 'additionalProperties': False}


def _schema():
    refs = _array(_ID, unique=True)
    evidence = _object(status=_enum(PROVENANCE), source_refs=refs, rationale=_TEXT)
    property_value = _object(value={'type': ['string', 'integer', 'boolean', 'object', 'array']},
                             provenance=evidence)
    subject = _object(id=_ID, title=_TEXT, concerns=refs, provenance=evidence)
    assessment = _object(type=_ID, subjects=refs, applicability=_enum(APPLICABILITY),
                         sufficiency=_enum(SUFFICIENCY), delivery=_enum(DELIVERY),
                         justification=_TEXT, source_refs=refs, artefacts=refs, gaps=refs)
    artefact = _object(id=_ID, type=_ID, subjects=refs, revision=_ID, properties={
        'type': 'object', 'additionalProperties': property_value},
        conditional_dispositions={'type': 'object', 'additionalProperties': _object(
            result=_enum(('not-applicable', 'undetermined')), justification=_TEXT, source_refs=refs)},
        lifecycle=_enum(('current', 'target', 'transition', 'assurance')),
        claim=_enum(('design', 'current-description', 'implementation-verification', 'operational-effectiveness')),
        justification=_TEXT,
        source_refs=refs, gaps=refs)
    artefact['properties']['equivalent'] = _object(product_version=_ID, artefact_id=_ID, revision=_ID)
    gap = _object(id=_ID, severity=_enum(GAP_SEVERITY),
                  kind=_enum(('information', 'traceability', 'scope', 'implementation', 'review')),
                  affected_types=refs, subjects=refs,
                  missing_information=_TEXT, consequence=_TEXT, affected_use=_TEXT, remediation=_TEXT,
                  responsibility={'type': ['string', 'null']}, source_refs=refs)
    gap['properties']['trace'] = _object(direction=_enum(('forward', 'backward', 'bidirectional')),
                                         target_cells=_array(_enum(COORDINATES), unique=True))
    gap['allOf'] = [{'if': {'properties': {'kind': {'const': 'traceability'}}},
                     'then': {'required': ['trace']}, 'else': {'not': {'required': ['trace']}}}]
    relation = _object(id=_ID, from_artefact=_ID, target_cell=_enum(COORDINATES), target_artefact=_ID,
                       target_product={'anyOf': [_ID, {'type': 'null'}]}, type=_enum(RELATION_TYPES),
                       status=_enum(('verified', 'proposed', 'unresolved')), rationale=_TEXT,
                       source_refs=refs, gaps=refs)
    root = _object(format={'const': FORMAT}, cell_id=_enum(COORDINATES.values()), profile_version=_TEXT,
                   profile_digest={'type': 'string', 'pattern': '^[0-9a-f]{64}$'},
                   use_scope=_ID, scope=_TEXT, purpose=_TEXT, stage=_enum(STAGES), scope_source_refs=refs,
                   inventory_basis=_enum(('authoritative', 'partial', 'inferred', 'undetermined')),
                   required_types=refs, subjects=_array(subject), assessments=_array(assessment),
                   artefacts=_array(artefact), gaps=_array(gap), relations=_array(relation))
    root['properties']['minimum_delivery'] = {'type': 'object', 'propertyNames': _ID,
                                               'additionalProperties': _enum(('partial', 'complete'))}
    return {'$schema': 'https://json-schema.org/draft/2020-12/schema',
            '$id': 'urn:jai:sabsa:baseline-delivery:1', **root}


def _specification(cell):
    return cell['baseline']['specification']


def _artefact_types(specification):
    types = {item['id']: item for item in specification['artefacts']}
    activity = specification.get('management_activity')
    if activity:
        fields = {key: value for key, value in activity.items() if key != 'category'}
        types['management.activity'] = {'id': 'management.activity', 'title': activity['category'],
            'required_properties': fields, 'conditional_properties': {},
            'partial_required_properties': ['objective', 'managed_subject']}
    return types


def compile_baseline():
    """Project the maintained canonical profile into the existing authoring protocol.

    Returns:
        All 36 scoped cell contracts, with canonical digest and envelope schema.
    Raises:
        ValueError: The canonical catalogue does not describe exactly the cells.
        OSError: The maintained profile cannot be read.
    """
    profile = lc.loads(CATALOGUE.read_bytes())
    if set(profile['cells']) != set(COORDINATES):
        raise ValueError('The baseline must define exactly the 36 existing coordinates')
    digest = hashlib.sha256(lc.canonical(profile)).hexdigest()
    version = 'jai-sabsa-baseline/' + str(profile['profile_version'])
    schema = _schema()
    guidance = ('Supply exactly one JSON object with format ' + FORMAT + ' in the answer materials. '
                'Use the actual runtime use_scope, describe the agreed boundary, purpose and delivery stage, and cite exact supplied source IDs. '
                'Declare discovered/proposed subjects and their relevant artefact types in concerns, and explicit mandatory project artefact types in required_types. '
                'The default contractual minimum is complete delivery. Only an explicitly enrolled scoped requirement may permit a partial minimum; represent those exact requirements using minimum_delivery mapping artefact type IDs to partial or complete. '
                'A partial minimum still requires meaningful, structurally valid partial output and limitations; complete output remains required when sufficiently supported. '
                'Every produced artefact must identify its subject; an engagement-wide deliverable may identify the actual scoped engagement as its subject, with its source basis. '
                'Assess every catalogue type (including management.activity when present); one assessment may group subjects or an exclusion where justified. '
                'Provide complete or useful partial artefacts when feasible. Each property carries a value and provenance. '
                'Instead of copying a validated current equivalent supplied to this task, an artefact may cite equivalent.product_version, equivalent.artefact_id and equivalent.revision, retain the exact type, subject coverage, claim and lifecycle, and leave properties and conditional_dispositions empty. The referenced product must be an entitled independently validated current input. '
                'Complete artefacts include every required property and each conditional property or a justified not-applicable disposition. '
                'Omit unknown values and record a gap for unresolved fields or absent results. Cite supplied immutable source or product IDs, not invented references. '
                'Identify downstream justification with typed links to actual supplied artefacts or explicitly unresolved links with traceability gaps covering the same subject and type. '
                'Use gap kind information, traceability, scope, implementation or review. Traceability gaps additionally name trace.direction (forward, backward or bidirectional) and trace.target_cells. '
                'An absent relevant downstream realization for a known subject needs a forward trace gap naming the intended cell. '
                'Use proposed/assumption provenance for design choices and uncertainties; observed values require actual evidence. '
                'Identify the artefact claim and lifecycle. Verification/effectiveness claims need observed properties and an appropriate delivery stage. '
                'Structured content must contain meaningful descriptive values or recognized typed values, rather than only identities, flags or status labels. '
                'For numeric properties use structured values with kind quantity (value, unit), duration (value, unit), or thresholds (unit, direction, target, warning, breach). '
                'For structured measurement methods use kind measurement with unit, aggregation and method. Use measurement_id for related structured values. '
                'Use kind observation with unit and value and observed provenance for actual measurements. Use kind time-budget with unit, required_duration, timeout and total_budget for comparable duration constraints; use kind duration-range with minimum and maximum. '
                'A structured exception has kind exception, status (proposed, reported, authorized, expired or closed), and actual authorization_ref and expires_at_ms for authorized status. '
                'Only externally established actual exception authority can authorize an active exception. Qualitative assessments may remain substantive text. '
                'The structural result does not authorize an acceptance or release.')
    cells = {}
    for coordinate, specification in profile['cells'].items():
        cell_id = COORDINATES[coordinate]
        baseline = {'profile_version': str(profile['profile_version']), 'profile_digest': digest,
                    'coordinate': coordinate, 'specification': specification, 'guidance': guidance,
                    'profile_header': {key: value for key, value in profile.items() if key != 'cells'}}
        cell_schema = {'allOf': [{'$ref': schema['$id']}, {'properties': {
            'cell_id': {'const': cell_id}, 'profile_version': {'const': baseline['profile_version']},
            'profile_digest': {'const': digest}}}]}
        cells[coordinate] = {
            'cell_id': cell_id, 'version': version, 'summary': specification['purpose'][:512],
            'assignment': specification['purpose'] + '\n' + guidance,
            'inputs': 'Evaluate candidate prerequisites in the scoped baseline using the exact entitled subject and source basis.',
            'deliverables': 'Produce or reuse only applicable supported artefacts. Record assessments and gaps in the baseline envelope.',
            'review': 'Independently assess the actual source basis, relevance, coverage, dispositions, architectural links, feasibility, measurement and materiality of limitations against the scoped baseline and agreed purpose.',
            'method_discovery': 'The JAI-owned baseline operationalizes the adopted SABSA method distinctions. Obtain authorized additional methodology evidence for any additional contractual claim.',
            'engagement': guidance, 'common_schema': copy.deepcopy(schema),
            'record_schema': '```json\n' + json.dumps(cell_schema, ensure_ascii=False) + '\n```',
            'baseline': baseline,
        }
    return {'protocol': 'jai.authoring-contract/1', 'version': version, 'cells': cells}


def merge_baseline(contract):
    """Add the maintained baseline to an explicitly selected custom contract.

    Args:
        contract: Parsed existing 36-cell authoring contract.
    Returns:
        Fresh projection preserving custom normative sections and attaching the
        non-waivable baseline schema and guidance, including its exact digest.
    Raises:
        ValueError: Coordinates do not match the maintained matrix.
    """
    result = copy.deepcopy(contract)
    baseline = compile_baseline()
    if set(result['cells']) != set(baseline['cells']):
        raise ValueError('Custom contract must define the complete matrix')
    for coordinate, cell in result['cells'].items():
        reference = baseline['cells'][coordinate]
        cell['baseline'] = {**reference['baseline'], 'envelope_schema': reference['common_schema']}
        cell['engagement'] += '\n\n' + reference['baseline']['guidance']
    return result


def _fail(message):
    raise ValueError(message)


def _meaningful(value):
    if isinstance(value, str):
        return bool(value.strip()) and not PLACEHOLDER.fullmatch(value.strip())
    if isinstance(value, dict):
        return bool(value) and all(_meaningful(item) for item in value.values())
    if isinstance(value, list):
        return bool(value) and all(_meaningful(item) for item in value)
    return type(value) in (bool, int)


def _check_numeric(value, label):
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        _fail(f'{label} requires an exact number or decimal string')
    try:
        result = Decimal(value)
    except InvalidOperation:
        _fail(f'{label} requires an exact number or decimal string')
    if not result.is_finite():
        _fail(f'{label} requires a finite quantity')
    return result


def _check_exception(value, label, assessed_at_ms, authorized_exception_refs):
    status = value.get('status')
    if status not in ('proposed', 'reported', 'authorized', 'expired', 'closed'):
        _fail(f'{label} has an invalid exception status')
    if status in ('authorized', 'expired'):
        expiry = value.get('expires_at_ms')
        if type(expiry) is not int or expiry < 0 or assessed_at_ms is None:
            _fail(f'{label} requires an exact expiry and trusted assessment time')
        if status == 'authorized':
            authority = value.get('authorization_ref')
            if not isinstance(authority, str) or authority not in authorized_exception_refs:
                _fail(f'{label} lacks independently established exception authorization')
            if assessed_at_ms >= expiry:
                _fail(f'{label} is an expired exception')
        elif assessed_at_ms < expiry:
            _fail(f'{label} claims expiry before the established expiry time')


def _structured_value(value, label, assessed_at_ms, authorized_exception_refs):
    if not isinstance(value, dict) or value.get('kind') not in TYPED_VALUES:
        return
    kind = value['kind']
    if kind == 'exception':
        _check_exception(value, label, assessed_at_ms, authorized_exception_refs)
        return
    unit = value.get('unit')
    if not isinstance(unit, str) or not _meaningful(unit):
        _fail(f'{label} requires a defined unit or scale')
    if kind in {'quantity', 'duration', 'observation'}:
        number = _check_numeric(value.get('value'), label)
        if kind == 'duration' and (number < 0 or unit not in {'ms', 's', 'min', 'h', 'd', 'wk'}):
            _fail(f'{label} has an invalid duration or time unit')
    elif kind in {'duration-range', 'time-budget'}:
        fields = ('minimum', 'maximum') if kind == 'duration-range' else ('required_duration', 'timeout', 'total_budget')
        quantities = [_check_numeric(value.get(field), label) for field in fields]
        if unit not in {'ms', 's', 'min', 'h', 'd', 'wk'} or quantities[0] < 0 or quantities != sorted(quantities):
            _fail(f'{label} has an invalid duration ordering or unit')
    elif kind == 'thresholds':
        target, warning, breach = (_check_numeric(value.get(field), label) for field in ('target', 'warning', 'breach'))
        direction = value.get('direction')
        if direction == 'higher-is-better':
            valid = target >= warning > breach
        elif direction == 'lower-is-better':
            valid = target <= warning < breach
        else:
            valid = False
        if not valid:
            _fail(f'{label} has inconsistent threshold ordering or direction')
    elif kind == 'measurement':
        if value.get('aggregation') not in ('none', 'sum', 'count', 'mean', 'median', 'minimum', 'maximum', 'ratio', 'percentile', 'qualitative'):
            _fail(f'{label} has an invalid aggregation method')
        _require_text(value.get('method'), label + ' assessment method')


def _content_values(value, label, assessed_at_ms, authorized_exception_refs):
    """Find substantive values and check typed records at any nesting depth."""
    if isinstance(value, str):
        _require_text(value, label)
        return value.strip().casefold() not in {'true', 'false', 'value', 'data', 'generic'}, []
    if isinstance(value, dict):
        recognized = value.get('kind') in TYPED_VALUES
        if recognized:
            _structured_value(value, label, assessed_at_ms, authorized_exception_refs)
        substantive, typed = recognized, [value] if recognized else []
        for field, part in value.items():
            # A measurement's legitimate aggregation value "none" is a typed
            # enumeration, not a missing-content marker.
            if recognized and value['kind'] == 'measurement' and field == 'aggregation':
                continue
            content, nested = _content_values(part, label, assessed_at_ms, authorized_exception_refs)
            typed.extend(nested)
            substantive |= content and field not in _CONTENT_METADATA
        return substantive, typed
    if isinstance(value, list):
        substantive, typed = False, []
        for item in value:
            content, nested = _content_values(item, label, assessed_at_ms, authorized_exception_refs)
            substantive |= content
            typed.extend(nested)
        return substantive, typed
    if type(value) not in (int, bool):
        _fail(f'{label} requires substantive content')
    return False, []


def _check_measures(artefact, typed_properties):
    units = {}
    measurement_types = {'business-attributes-profile', 'assurance-measurements'}
    related_fields = {'measurement', 'method', 'target', 'baseline', 'thresholds', 'actual_observation'}
    for field, values in typed_properties.items():
        for value in values:
            if value['kind'] not in ('quantity', 'thresholds', 'measurement', 'observation'):
                continue
            key = value.get('measurement_id')
            if key is not None and (not isinstance(key, str) or not _meaningful(key)):
                _fail(f'Artefact {artefact["id"]} requires a meaningful measurement identity')
            if key is None and artefact['type'] in measurement_types and field in related_fields and len(values) == 1:
                key = 'single-measure'
            if key is not None:
                prior = units.setdefault(key, value['unit'])
                if prior != value['unit']:
                    _fail(f'Artefact {artefact["id"]} has inconsistent units for measurement {key}')


def _require_text(value, label):
    if not _meaningful(value):
        _fail(f'{label} requires substantive content')


def _known_sources(refs, allowed, label, *, required=False):
    if required and not refs:
        _fail(f'{label} requires exact source references')
    if allowed is not None and not set(refs) <= allowed:
        _fail(f'{label} references a source outside the supplied basis')


def _provenance(value, allowed, label, observed_sources=None):
    _known_sources(value['source_refs'], allowed, label, required=value['status'] in FACTUAL)
    _require_text(value['rationale'], label + ' rationale')
    if value['status'] == 'observed' and observed_sources is not None and not set(value['source_refs']) & observed_sources:
        _fail(f'{label} requires an exact observed evidence reference in the verified evidence basis')


def _index(items, label):
    indexed = {item['id']: item for item in items}
    if len(indexed) != len(items):
        _fail(f'Duplicate {label} identity')
    return indexed


def _referenced(values, available, label):
    if not set(values) <= set(available):
        _fail(f'{label} names an unavailable identity')


def _check_gaps(gaps, subjects, types, allowed, baseline):
    for key, gap in gaps.items():
        if not gap['affected_types']:
            _fail(f'Gap {key} must name an affected artefact type')
        _referenced(gap['affected_types'], types, f'Gap {key}')
        _referenced(gap['subjects'], subjects, f'Gap {key}')
        _known_sources(gap['source_refs'], allowed, f'Gap {key}')
        for field in ('missing_information', 'consequence', 'affected_use', 'remediation'):
            _require_text(gap[field], f'Gap {key} {field}')
        if gap['responsibility'] is not None:
            _require_text(gap['responsibility'], f'Gap {key} responsibility')
        if gap['kind'] == 'traceability':
            trace = gap['trace']
            if not trace['target_cells']:
                _fail(f'Traceability gap {key} must name the affected target cells')
            coordinate = baseline['coordinate']
            routes = baseline['specification']['relationships']
            directions = set()
            for target in trace['target_cells']:
                forward = int(target[1]) >= int(coordinate[1]) or target in routes['downstream']
                backward = int(target[1]) <= int(coordinate[1]) or target in routes['upstream']
                if forward:
                    directions.add('forward')
                if backward:
                    directions.add('backward')
                if (trace['direction'] == 'forward' and not forward or trace['direction'] == 'backward' and not backward):
                    _fail(f'Traceability gap {key} has an incompatible direction or target coordinate')
            if trace['direction'] == 'bidirectional' and directions != {'forward', 'backward'}:
                _fail(f'Traceability gap {key} must name targets in both claimed directions')


def _check_gap_links(gap_ids, gaps, artefact_type, subject_ids, used_gaps, label):
    covered = set()
    subjects = set(subject_ids)
    for key in gap_ids:
        gap = gaps[key]
        affected = set(gap['subjects'])
        if artefact_type not in gap['affected_types'] or (subjects and not subjects & affected) or (not subjects and affected):
            _fail(f'Gap {key} does not cover {label}')
        covered.update(affected)
        used_gaps.add(key)
    return subjects <= covered


def _check_assessments(rows, types, subjects, artefacts, gaps, minimum_delivery, scope_sources, allowed):
    coverage, delivered, produced, used_gaps, blocking = {}, {}, set(), set(), []
    satisfied_types = set()
    for row in rows:
        key = row['type']
        _referenced([key], types, 'Assessment')
        _referenced(row['subjects'], subjects, 'Assessment subjects')
        if any(key not in subjects[identity]['concerns'] for identity in row['subjects']):
            _fail(f'Assessment of {key} lacks an identified relevant subject concern')
        _referenced(row['artefacts'], artefacts, 'Assessment artefacts')
        _referenced(row['gaps'], gaps, 'Assessment gaps')
        _require_text(row['justification'], 'Assessment justification')
        _known_sources(row['source_refs'], allowed, 'Assessment', required=row['applicability'] in {'not-applicable', 'outside-scope'})
        if row['applicability'] == 'outside-scope' and (row['subjects'] or not set(row['source_refs']) & scope_sources):
            _fail(f'Outside-scope assessment of {key} must cite the scope basis without claiming identified in-scope subjects')
        if row['applicability'] == 'not-applicable' and row['subjects']:
            subject_sources = {ref for subject in row['subjects'] for ref in subjects[subject]['provenance']['source_refs']}
            if not set(row['source_refs']) & (scope_sources | subject_sources):
                _fail(f'Non-applicability of {key} requires the subject or scope basis')
        entry = coverage.setdefault(key, set())
        assessed = set(row['subjects']) or {None}
        if entry & assessed:
            _fail(f'Duplicate assessment of {key} for a subject')
        entry.update(assessed)
        state = (row['applicability'], row['delivery'])
        if state not in {('applicable', 'complete'), ('applicable', 'partial'),
                        ('applicable', 'insufficient-information'), ('undetermined', 'undetermined-applicability'),
                        ('not-applicable', 'not-required'), ('outside-scope', 'not-required')}:
            _fail(f'Inconsistent applicability and delivery for {key}')
        if row['delivery'] == 'complete' and row['sufficiency'] != 'sufficient':
            _fail(f'Complete delivery requires sufficient information or design basis for {key}')
        if row['delivery'] == 'partial' and row['sufficiency'] == 'sufficient':
            _fail(f'Sufficient applicable design basis requires complete delivery of {key}')
        if row['delivery'] == 'insufficient-information' and row['sufficiency'] not in {'partial', 'insufficient', 'undetermined'}:
            _fail(f'Applicable supported artefact {key} cannot be omitted')
        if row['artefacts'] and not row['subjects']:
            _fail(f'Produced artefact {key} must name its identifiable subject or scoped engagement')
        if bool(row['artefacts']) != (row['delivery'] in {'complete', 'partial'}):
            _fail(f'Assessment output identity conflicts with delivery of {key}')
        if row['delivery'] in {'partial', 'insufficient-information', 'undetermined-applicability'} and not row['gaps']:
            _fail(f'Assessment of {key} requires explicit limitations')
        meets_minimum = (row['delivery'] == 'complete'
                         or row['delivery'] == 'partial' and minimum_delivery.get(key) == 'partial')
        if meets_minimum:
            satisfied_types.add(key)
        elif key in minimum_delivery and row['applicability'] in {'applicable', 'undetermined'}:
            blocking.append('Mandatory project artefact is unresolved: ' + key)
        covered = set()
        for identity in row['artefacts']:
            artefact = artefacts[identity]
            if (artefact['type'] != key or not artefact['subjects']
                    or not set(artefact['subjects']) <= set(row['subjects']) or identity in produced):
                _fail(f'Artefact {identity} is outside or duplicates its assessed type or subjects')
            covered.update(artefact['subjects'])
            produced.add(identity)
            delivered[identity] = row['delivery']
        if row['artefacts'] and covered != set(row['subjects']):
            _fail(f'Produced artefacts do not cover the assessed subjects of {key}')
        gaps_cover_subjects = _check_gap_links(row['gaps'], gaps, key, row['subjects'], used_gaps, f'the assessed {key} subjects')
        if row['delivery'] in {'partial', 'insufficient-information', 'undetermined-applicability'} and not gaps_cover_subjects:
            _fail(f'Limitations do not cover all unresolved assessed subjects of {key}')
    if set(coverage) != set(types):
        _fail('Every potential catalogue artefact type requires an applicability assessment')
    if set(artefacts) != produced:
        _fail('Every produced artefact must have its own assessment')
    for identity, subject in subjects.items():
        for kind in subject['concerns']:
            if identity not in coverage[kind]:
                _fail(f'Identifiable subject {identity} lacks an assessment for {kind}')
    for key in set(minimum_delivery) - satisfied_types:
        message = 'Mandatory project artefact is unresolved: ' + key
        if message not in blocking:
            blocking.append(message)
    return delivered, used_gaps, blocking, coverage


def _resolve_equivalent(artefact, delivered, allowed, equivalents, envelope, baseline):
    locator = artefact['equivalent']
    product = locator['product_version']
    if allowed is None or product not in allowed or product not in equivalents:
        _fail('Equivalent artefact requires an entitled independently validated current product')
    prior = equivalents[product]
    if (not prior.get('structural_valid') or not prior.get('source_references_checked') or prior.get('blocking')
            or any(prior.get(key) != expected for key, expected in (
                ('coordinate', baseline['coordinate']), ('profile_digest', envelope['profile_digest']),
                ('profile_version', envelope['profile_version']), ('use_scope', envelope['use_scope']),
                ('scope', envelope['scope']), ('purpose', envelope['purpose'])))):
        _fail('Equivalent artefact differs from the current baseline or governed scope')
    candidates = [item for item in prior.get('artefacts', []) if item['id'] == locator['artefact_id']]
    if len(candidates) != 1:
        _fail('Equivalent artefact locator is unavailable in the validated product')
    source = candidates[0]
    if (source['revision'] != locator['revision'] or artefact['revision'] != locator['revision']
            or any(source[key] != artefact[key] for key in ('type', 'claim', 'lifecycle'))
            or set(source['subjects']) != set(artefact['subjects'])):
        _fail('Equivalent artefact identity, revision, type, claim or subject coverage does not match')
    if source['delivery'] not in {'complete', 'partial'} or delivered == 'complete' and source['delivery'] != 'complete':
        _fail('Equivalent artefact has insufficient delivery completeness')
    if artefact['properties'] or artefact['conditional_dispositions']:
        _fail('Equivalent artefact must reuse the exact validated content without competing properties')
    if artefact['claim'] in {'implementation-verification', 'operational-effectiveness'} and (
            not prior.get('observed_evidence_references_checked') or not source.get('observed_source_refs')):
        _fail('Equivalent verification claim requires independently identified actual evidence')
    inherited = list(copy.deepcopy(source.get('equivalent_gaps', [])))
    for gap in prior.get('gaps', []):
        if (artefact['type'] in gap['affected_types']
                and (not gap['subjects'] or set(gap['subjects']) & set(artefact['subjects']))):
            inherited.append({'product_version': product, 'gap': copy.deepcopy(gap)})
    return {'provenance_statuses': list(source.get('provenance_statuses', [])),
            'observed_source_refs': list(source.get('observed_source_refs', [])),
            'equivalent_gaps': inherited}


def _check_artefacts(artefacts, delivered, types, gaps, allowed, used_gaps, stage, assessed_at_ms, authorized_exception_refs,
                     observed_sources, equivalents, envelope, baseline):
    resolved = {}
    for identity, artefact in artefacts.items():
        spec = types[artefact['type']]
        props = artefact['properties']
        conditional = spec['conditional_properties']
        dispositions = artefact['conditional_dispositions']
        _require_text(artefact['justification'], f'Artefact {identity} justification')
        _known_sources(artefact['source_refs'], allowed, f'Artefact {identity}')
        _referenced(artefact['gaps'], gaps, f'Artefact {identity} gaps')
        _referenced(dispositions, conditional, f'Artefact {identity} conditional properties')
        if set(dispositions) & set(props):
            _fail(f'Artefact {identity} contains and excludes a conditional property')
        previous = None
        if 'equivalent' in artefact:
            previous = _resolve_equivalent(artefact, delivered[identity], allowed, equivalents, envelope, baseline)
        typed_properties = {}
        for field, value in props.items():
            label = f'Artefact {identity} property {field}'
            substantive, typed = _content_values(value['value'], label, assessed_at_ms, authorized_exception_refs)
            if not substantive:
                _fail(f'{label} requires substantive text or a typed structured value')
            typed_properties[field] = typed
            _provenance(value['provenance'], allowed, label, observed_sources)
            if (field == 'actual_observation' or any(item['kind'] == 'observation' for item in typed)) and value['provenance']['status'] != 'observed':
                _fail(f'Artefact {identity} actual observation must have observed provenance')
            if field in {'target', 'targets', 'thresholds'} and value['provenance']['status'] == 'observed':
                _fail(f'Artefact {identity} target or threshold cannot be represented as an actual observation')
        _check_measures(artefact, typed_properties)
        claim = artefact['claim']
        if claim in {'implementation-verification', 'operational-effectiveness'}:
            compatible = ({'implementation-verification', 'operational-assurance'} if claim == 'implementation-verification'
                          else {'operational-assurance'})
            if stage not in compatible or artefact['lifecycle'] not in {'current', 'assurance'}:
                _fail(f'Artefact {identity} verification claim conflicts with the delivery stage or lifecycle')
            if previous is None and not any(item['provenance']['status'] == 'observed' for item in props.values()):
                _fail(f'Artefact {identity} verification claim requires an observed property with evidence')
            if previous is None and 'actual_observation' in conditional and 'actual_observation' not in props:
                _fail(f'Artefact {identity} verification claim requires the actual observation')
        if claim == 'current-description' and artefact['lifecycle'] != 'current':
            _fail(f'Artefact {identity} current-state claim conflicts with the lifecycle')
        for field, disposition in dispositions.items():
            _require_text(disposition['justification'], f'Artefact {identity} disposition {field}')
            _known_sources(disposition['source_refs'], allowed, f'Artefact {identity} disposition {field}',
                           required=disposition['result'] == 'not-applicable')
        if previous is None and delivered[identity] == 'complete':
            missing = set(spec['required_properties']) - set(props)
            missing |= set(conditional) - set(props) - {key for key, item in dispositions.items() if item['result'] == 'not-applicable'}
            if missing:
                _fail(f'Complete artefact {identity} lacks required content: {", ".join(sorted(missing))}')
        elif previous is None:
            missing = set(spec['partial_required_properties']) - set(props)
            if missing or not artefact['gaps']:
                _fail(f'Partial artefact {identity} lacks minimum useful content or explicit gaps')
        gaps_cover_subjects = _check_gap_links(artefact['gaps'], gaps, artefact['type'], artefact['subjects'], used_gaps, f'artefact {identity}')
        if delivered[identity] == 'partial' and (not artefact['gaps'] or not gaps_cover_subjects):
            _fail(f'Limitations do not cover all partial artefact subjects of {identity}')
        if previous is None:
            previous = {'provenance_statuses': sorted({value['provenance']['status'] for value in props.values()}),
                        'observed_source_refs': sorted({ref for value in props.values()
                            if value['provenance']['status'] == 'observed'
                            for ref in value['provenance']['source_refs']
                            if observed_sources is None or ref in observed_sources}),
                        'equivalent_gaps': []}
        resolved[identity] = previous
    return resolved


def _trace_gap(gap_ids, gaps, artefact, *, direction=None, target=None):
    covered = set()
    for identity in gap_ids:
        gap = gaps[identity]
        if (gap['kind'] == 'traceability' and artefact['type'] in gap['affected_types']
                and (direction is None or gap['trace']['direction'] in {direction, 'bidirectional'})
                and (target is None or target in gap['trace']['target_cells'])):
            covered.update(gap['subjects'])
    return set(artefact['subjects']) <= covered


def _check_relations(relations, artefacts, gaps, baseline, allowed, used_gaps):
    coordinate = baseline['coordinate']
    relationship_spec = baseline['specification']['relationships']
    upstream = set(relationship_spec['upstream'])
    for identity, relation in relations.items():
        source = relation['from_artefact']
        target = relation['target_cell']
        _referenced([source], artefacts, f'Relation {identity}')
        _referenced(relation['gaps'], gaps, f'Relation {identity} gaps')
        used_gaps.update(relation['gaps'])
        _require_text(relation['rationale'], f'Relation {identity} rationale')
        _known_sources(relation['source_refs'], allowed, f'Relation {identity}', required=relation['status'] == 'verified')
        # Candidate routes are typical, not exhaustive. Trace directions may
        # cross columns and same-layer dependencies without imposing workflow order.
        if (relation['type'] in TRACE_TYPES and int(target[1]) > int(coordinate[1]) and target not in upstream
                or relation['type'] == 'assigned_to' and not target.endswith('.who')
                or relation['type'] == 'located_in' and not target.endswith('.where')):
            _fail(f'Relation {identity} has an incompatible direction or target coordinate')
        product = relation['target_product']
        if product is not None:
            _known_sources([product], allowed, f'Relation {identity} target')
        if target == coordinate and product is None and relation['status'] != 'unresolved':
            _referenced([relation['target_artefact']], artefacts, f'Relation {identity} target')
            if source == relation['target_artefact']:
                _fail(f'Relation {identity} cannot link an artefact to itself')
        if relation['status'] == 'verified' and target != coordinate and product is None:
            _fail(f'Verified cross-cell relation {identity} requires an exact supplied target product')
        source_artefact = artefacts[source]
        if relation['status'] == 'unresolved' and not _trace_gap(relation['gaps'], gaps, source_artefact,
                direction='backward' if relation['type'] in TRACE_TYPES else None, target=target):
            _fail(f'Unresolved relation {identity} requires an affected traceability gap')
    if upstream and int(coordinate[1]) > 1:
        traced = {relation['from_artefact'] for relation in relations.values() if relation['type'] in TRACE_TYPES}
        for identity, artefact in artefacts.items():
            if identity not in traced and not _trace_gap(artefact['gaps'], gaps, artefact, direction='backward'):
                _fail(f'Downstream artefact {identity} needs an identifiable justification or explicit traceability gap')


def validate_delivery(cell, envelope, *, allowed_source_refs=None, expected_scope=None,
                      assessed_at_ms=None, authorized_exception_refs=(), observed_source_refs=None, validated_equivalents=None):
    """Assess an actual envelope against its pinned scoped baseline.

    Args:
        cell: Exact compiled cell selected at enrollment, including baseline.
        envelope: Decoded delivery object.
        allowed_source_refs: Supplied exact source/product identities; None
            permits standalone structural assessment with unverified references.
        expected_scope: Exact governed use scope, when one exists.
        assessed_at_ms: Trusted effective Unix milliseconds; needed for active
            or expired exception claims.
        authorized_exception_refs: Exact independently verified authority acts
            for actual exceptions, never inferred from ordinary source links.
        observed_source_refs: Independently identified exact evidence records.
            If supplied, observed provenance must cite at least one such ID.
        validated_equivalents: Mapping of entitled, independently validated,
            current product version IDs to their exact delivery reports.
    Returns:
        Separate coverage, delivery, limitation and relationship facts. A
        structurally sound result may still be incomplete or unfit for use.
    Raises:
        ValueError: Invalid shape, identity, status, content or references.
    """
    baseline = cell['baseline']
    schema = _schema()
    if baseline.get('envelope_schema', cell['common_schema']) != schema:
        _fail('Captured envelope schema differs from the supported baseline schema contract')
    error = next(Draft202012Validator(schema).iter_errors(envelope), None)
    if error is not None:
        _fail(f'Delivery envelope violates the schema at {error.json_path}: {error.validator}')
    for key, expected in (('cell_id', COORDINATES[baseline['coordinate']]),
                          ('profile_version', baseline['profile_version']),
                          ('profile_digest', baseline['profile_digest'])):
        if envelope[key] != expected:
            _fail(f'Delivery envelope {key} differs from its pinned baseline')
    if expected_scope is not None and envelope['use_scope'] != expected_scope:
        _fail('Delivery envelope use scope differs from its governed assignment')
    allowed = None if allowed_source_refs is None else set(allowed_source_refs)
    observed_sources = None if observed_source_refs is None else set(observed_source_refs)
    authorized = set(authorized_exception_refs)
    if allowed is not None:
        authorized &= allowed
    if assessed_at_ms is not None and (type(assessed_at_ms) is not int or assessed_at_ms < 0):
        _fail('Assessment time must be trusted Unix milliseconds')
    for key in ('scope', 'purpose'):
        _require_text(envelope[key], key)
    _known_sources(envelope['scope_source_refs'], allowed, 'Scope basis', required=True)
    types = _artefact_types(_specification(cell))
    subjects = _index(envelope['subjects'], 'subject')
    artefacts = _index(envelope['artefacts'], 'artefact')
    gaps = _index(envelope['gaps'], 'gap')
    relations = _index(envelope['relations'], 'relation')
    _referenced(envelope['required_types'], types, 'Mandatory project artefact types')
    requested_minimum = envelope.get('minimum_delivery', {})
    _referenced(requested_minimum, envelope['required_types'], 'Contractual minimum delivery')
    minimum_delivery = {key: requested_minimum.get(key, 'complete') for key in envelope['required_types']}
    for identity, subject in subjects.items():
        _require_text(subject['title'], f'Subject {identity}')
        _referenced(subject['concerns'], types, f'Subject {identity} concerns')
        if not subject['concerns']:
            _fail(f'Subject {identity} must name at least one relevant concern')
        _provenance(subject['provenance'], allowed, f'Subject {identity}', observed_sources)
    _check_gaps(gaps, subjects, types, allowed, baseline)
    states, used_gaps, blocking, coverage = _check_assessments(envelope['assessments'], types, subjects, artefacts,
        gaps, minimum_delivery, set(envelope['scope_source_refs']), allowed)
    resolved = _check_artefacts(artefacts, states, types, gaps, allowed, used_gaps, envelope['stage'],
                     assessed_at_ms, authorized, observed_sources, validated_equivalents or {}, envelope, baseline)
    _check_relations(relations, artefacts, gaps, baseline, allowed, used_gaps)
    if set(gaps) != used_gaps:
        _fail('Gap records must be referenced by an affected assessment, artefact or relationship')
    blocking.extend(gap['id'] for gap in gaps.values() if gap['severity'] == 'blocking')
    report = {key: copy.deepcopy(envelope[key]) for key in ('use_scope', 'scope', 'stage', 'purpose', 'inventory_basis',
                                                           'subjects', 'required_types', 'assessments', 'relations', 'gaps', 'profile_digest', 'profile_version', 'scope_source_refs')}
    inherited_material = {f"equivalent/{entry['product_version']}/{entry['gap']['id']}"
                          for record in resolved.values() for entry in record['equivalent_gaps']
                          if entry['gap']['severity'] == 'material'}
    report.update(coordinate=baseline['coordinate'], structural_valid=True, minimum_delivery=minimum_delivery,
                  assessment_coverage={'assessed': sorted(coverage), 'catalogue': sorted(types)},
                  artefacts=[{'id': key, 'type': item['type'], 'subjects': item['subjects'], 'delivery': states[key], 'revision': item['revision'], 'lifecycle': item['lifecycle'],
                              'claim': item['claim'], 'gaps': item['gaps'],
                              **({'equivalent': copy.deepcopy(item['equivalent'])} if 'equivalent' in item else {}),
                              **resolved[key]}
                             for key, item in artefacts.items()],
                  delivery_counts={status: sum(row['delivery'] == status for row in envelope['assessments']) for status in DELIVERY},
                  blocking=blocking, material_limitations=sorted({gap['id'] for gap in gaps.values() if gap['severity'] == 'material'} | inherited_material),
                  source_references_checked=allowed is not None, observed_evidence_references_checked=observed_sources is not None)
    return report


def validate_material(cell, materials, *, allowed_source_refs=None, expected_scope=None,
                      assessed_at_ms=None, authorized_exception_refs=(), observed_source_refs=None, validated_equivalents=None):
    """Locate exactly one baseline envelope in immutable answer materials.

    Args:
        cell: Exact captured cell contract.
        materials: Iterable of bytes for the actual product's semantic material.
        allowed_source_refs: Exact entitled input identities, or None for an
            advisory structural check.
        expected_scope: Assignment use scope, if available.
        assessed_at_ms: Trusted effective Unix milliseconds, if available.
        authorized_exception_refs: Verified actual exception authority act IDs.
        observed_source_refs: Independently identified exact evidence IDs.
        validated_equivalents: Entitled current independently validated reports.
    Returns:
        The deterministic report from validate_delivery.
    Raises:
        ValueError: Missing, competing or invalid baseline envelope.
    """
    envelopes = []
    for raw in materials:
        try:
            value = lc.loads(raw)
        except (ValueError, UnicodeError):
            continue
        if isinstance(value, dict) and value.get('format') == FORMAT:
            envelopes.append(value)
    if len(envelopes) != 1:
        _fail('Answer requires exactly one baseline delivery envelope in its materials')
    return validate_delivery(cell, envelopes[0], allowed_source_refs=allowed_source_refs, expected_scope=expected_scope,
                             assessed_at_ms=assessed_at_ms, authorized_exception_refs=authorized_exception_refs,
                             observed_source_refs=observed_source_refs, validated_equivalents=validated_equivalents)


def require_admissible(report):
    """Reject explicit blocking deficiencies when considering scoped acceptance.

    Args:
        report: Deterministic report of the exact candidate.
    Raises:
        ValueError: A blocking deficiency or mandatory delivery gap remains.
    This check is one prerequisite to the existing independent review and L0
    authority requirements. A successful return grants no authority.
    """
    if report['blocking']:
        _fail('Blocking delivery deficiencies: ' + ', '.join(report['blocking']))


def main(argv=None):
    """Display a baseline contract or structurally assess a standalone record.

    Args:
        argv: Optional command-line argument list; defaults to process arguments.
    Returns:
        Zero for a displayed profile or structurally valid envelope, two for
        invalid input. The check neither verifies source authority nor grants
        permission to accept or release an artefact.
    Raises:
        SystemExit: Command syntax is invalid or help was requested.
    """
    parser = argparse.ArgumentParser(description='JAI baseline profile and standalone structural assessment')
    commands = parser.add_subparsers(dest='command', required=True)
    profile = commands.add_parser('profile', help='Display all cells or one scoped baseline contract')
    profile.add_argument('cell', nargs='?')
    check = commands.add_parser('check', help='Structurally assess an envelope without governed acceptance')
    check.add_argument('cell')
    check.add_argument('record', type=Path)
    args = parser.parse_args(argv)
    try:
        compiled = compile_baseline()
        if args.cell is not None:
            coordinate = next((key for key, numeric in COORDINATES.items() if numeric == args.cell), args.cell)
            if coordinate not in compiled['cells']:
                _fail('Unknown SABSA baseline coordinate')
            compiled = compiled['cells'][coordinate]
        if args.command == 'check':
            compiled = validate_material(compiled, [args.record.read_bytes()])
    except (OSError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 2
    print(json.dumps(compiled, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
