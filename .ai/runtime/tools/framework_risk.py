# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Validate risk projections against a pinned methodology without deciding business risk.

Reports reference the existing SABSA identities. Standalone assessments use the
same scenario model with an empty architectural projection. The host resolves
the immutable evidence versions and independently verifies observed provenance.
"""

from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import re

from jsonschema import Draft202012Validator, FormatChecker

import lifecycle as lc
from sabsa_baseline import PLACEHOLDER

_ROOT = Path(__file__).resolve().parents[1] / 'frameworks'
_VALIDATOR = 'jai.risk/1'
_CRITERIA_LIMIT = 16384
_REPORT_LIMIT = 1024 * 1024
# A protocol subset of elements.json. The captured projection must not depend
# on later changes to the installed SABSA catalogue.
_LINKS = {
    'BD': {},
    'BA': {'drivers': 'BD'},
    'RO': {'attributes': 'BA'},
    'CO': {'attributes': 'BA', 'risks': 'RO'},
    'PL': {'objectives': 'CO', 'services': 'SS'},
    'SS': {'objectives': 'CO', 'policies': 'PL'},
    'SM': {'services': 'SS'},
    'SC': {'mechanisms': 'SM'},
    'ME': {'attributes': 'BA', 'services': 'SS'},
    'EV': {'measures': 'ME'},
    'RM': {'objectives': 'CO', 'components': 'SC'},
    'EX': {'objectives': 'CO', 'policies': 'PL'},
}
_REQUIRED = {
    'BD': (), 'BA': ('drivers',), 'RO': ('attributes',),
    'CO': ('attributes', 'risks'), 'PL': ('objectives',),
    'SS': ('objectives',), 'SM': ('services',), 'SC': ('mechanisms',),
    'ME': ('attributes',), 'EV': ('measures',), 'RM': ('objectives',),
    'EX': ('objectives',),
}


def _digest(value):
    return sha256(lc.canonical(value)).hexdigest()


def schemas():
    """Load the local versioned schemas for risk enrollment.

    Returns:
        Fresh report and criteria schemas keyed by their respective names.
    Raises:
        ValueError: A package schema is missing, malformed or unreadable.
    """
    try:
        return {key: json.loads((_ROOT / name).read_bytes())
                for key, name in [('criteria', 'criteria.schema.json'), ('report', 'risk.schema.json')]}
    except (OSError, UnicodeError, json.JSONDecodeError) as exc:
        raise ValueError('Risk contract schemas are unavailable') from exc


def _check_shape(value, schema, limit):
    try:
        if len(lc.canonical(value)) > limit:
            raise ValueError('Risk input exceeds the protocol size limit')
    except RecursionError as exc:
        raise ValueError('Excessively nested risk input') from exc
    check = Draft202012Validator(schema, format_checker=FormatChecker())
    error = next(check.iter_errors(value), None)
    if error is not None:
        raise ValueError(f'{error.json_path}: {error.message}')


def _index(rows, label, key='id'):
    result = {}
    for row in rows:
        identity = row[key]
        if identity in result:
            raise ValueError(f'Duplicate {label}: {identity}')
        result[identity] = row
    return result


def _table(config):
    axes = {}
    for name in ('likelihood', 'impact', 'bands'):
        labels = _index(config[name], name)
        axes[name] = {label: rank for rank, label in enumerate(labels)}
        if any(PLACEHOLDER.fullmatch(item['meaning'].strip()) for item in labels.values()):
            raise ValueError(f'Undefined {name} category meaning')
    bands = axes['bands']
    if not set(config['tolerance'].values()) <= bands.keys():
        raise ValueError('Tolerance refers to a band outside the ordered scale')
    _index(config['thresholds'], 'nontradeable threshold')
    lookup = {}
    for rule in config['rules']:
        key = rule['likelihood'], rule['impact']
        if key in lookup:
            raise ValueError(f'Overlapping decision rules for {key}')
        if key[0] not in axes['likelihood'] or key[1] not in axes['impact'] or rule['band'] not in bands:
            raise ValueError(f'Decision rule refers to an unknown scale label: {key}')
        lookup[key] = rule['band']
    for likelihood in axes['likelihood']:
        for impact in axes['impact']:
            if (likelihood, impact) not in lookup:
                raise ValueError(f'Missing decision rule for {likelihood}, {impact}')
    for dimension, labels in enumerate((axes['likelihood'], axes['impact'])):
        for key, band in lookup.items():
            previous = labels[key[dimension]] - 1
            if previous >= 0:
                neighbour = list(key)
                neighbour[dimension] = list(labels)[previous]
                if bands[lookup[tuple(neighbour)]] > bands[band]:
                    raise ValueError(f'Decision table reverses the declared scale at {key}')
    return lookup, bands


def validate_criteria(config, *, schema=None):
    """Check a complete, monotone customer decision table.

    Args:
        config: Criteria version 1 with ascending likelihood, impact magnitude
            and result bands, explicit tolerance and bounded integer thresholds.
        schema: Optional trusted captured criteria schema. Defaults to the
            installed schema for new enrollment.
    Returns:
        None when every input pair has exactly one valid output.
    Raises:
        ValueError: Malformed configuration, duplicate label, missing rule,
            overlap, invalid limit or reversal of the declared order.
    """
    alternative = config.get('alternative')
    if isinstance(alternative, dict) and 'alternative' in alternative:
        raise ValueError('Only one complementary table is supported')
    _check_shape(config, schema if schema is not None else schemas()['criteria'], _CRITERIA_LIMIT)
    _table(config)
    if alternative:
        if alternative['id'] == config['id'] or alternative['horizon_days'] != config['horizon_days']:
            raise ValueError('Alternative needs a distinct criteria ID and the same horizon')
        _table(alternative)


def validate_bindings(bindings, *, schemas=None):
    """Validate the risk-specific capability and parameter contract.

    Args:
        bindings: Non-excluded bindings using the enrolled risk validator.
        schemas: Captured schema pair, or None when verifying only the
            structure of a captured selection before its schemas are supplied.
    Returns:
        None when the required providers and configuration are consistent.
    Raises:
        ValueError: A required capability is missing or parameters are invalid.
    """
    required = {'lifecycle', 'assessment', 'evaluation'}
    present = {row['capability'] for row in bindings}
    if not required <= present:
        raise ValueError(f'Risk profile needs compatible bindings for {sorted(required - present)}')
    for row in bindings:
        if row['capability'] == 'evaluation':
            if schemas is not None:
                validate_criteria(row['config'], schema=schemas['criteria'])
        elif row['config']:
            raise ValueError('Only evaluation accepts risk criteria')


def _bindings(lock):
    return {entry['capability']: entry for entry in lock['selection']['bindings']
            if entry['applicability'] != 'excluded'}


def obligations(lock, coordinate):
    """Return the relevant scoped risk instructions from an enrolled lock.

    Args:
        lock: Verified immutable registry selection.
        coordinate: Layered coordinate such as L1.why.
    Returns:
        An empty object for a cell without direct contributions, otherwise
        its lock digest, mappings and applicable evaluation configuration.
    Raises:
        ValueError: Invalid coordinate or missing selected criteria.
    """
    from framework_registry import mappings

    if not re.fullmatch(r'L[1-6]\.(what|why|how|who|where|when)', coordinate):
        raise ValueError('Expected an existing Layered coordinate')
    selected = [mapping for module, mapping in mappings(lock)
                if module['validator'] == _VALIDATOR and coordinate in mapping['cells']]
    if not selected:
        return {}
    if coordinate in ('L1.why', 'L6.why'):
        evaluation = _bindings(lock).get('evaluation')
        if evaluation is None:
            raise ValueError('Risk criteria are not selected')
        criteria = evaluation['config']
    else:
        criteria = {}
    return {'digest': lock['digest'], 'coordinate': coordinate,
            'mappings': selected, 'criteria': criteria}


def evidence_refs(report):
    """Identify exact version references needed by the host.

    Args:
        report: Structurally validated risk report with evidence declarations.
    Returns:
        All declared version IDs and the subset requiring observed provenance.
        The host must also check blobs, entitlement, freshness and actual source roles.
    Raises:
        ValueError: Duplicate declaration of an evidence version.
    """
    versions = _index(report['evidence'], 'evidence')
    return set(versions), {key for key, row in versions.items() if row['kind'] == 'operation'}


def identities(report):
    """Group canonical reference identities for scoped handoff checks.

    Args:
        report: Validated version 1 risk projection.
    Returns:
        Sets of exact IDs by SABSA prefix, including standalone RO identities.
    Raises:
        ValueError: Duplicate scenario identity.
    """
    result = {prefix: set() for prefix in _LINKS}
    for identity in report['architecture']:
        prefix = identity.split('-')[0]
        if prefix not in result:
            raise ValueError(f'Unsupported architecture type: {identity}')
        result[prefix].add(identity)
    result['RO'].update(_index(report['scenarios'], 'scenario'))
    return result


def _require(ref, records, label):
    if ref not in records:
        raise ValueError(f'Unknown {label}: {ref}')
    return records[ref]


def _projection(report, scenarios, blockers):
    links = report['architecture']
    profiles = _index(report['profiles'], 'attribute profile', 'attribute')
    if not links:
        if profiles or any(row['attributes'] for row in scenarios.values()):
            raise ValueError('Attribute references require an architecture projection')
        return
    groups = identities(report)
    if groups['RO'] != scenarios.keys() or not scenarios.keys() <= links.keys():
        raise ValueError('Architecture and scenario identities differ')
    if groups['BA'] != profiles.keys():
        raise ValueError('Architecture and attribute profiles differ')
    for identity, relations in links.items():
        prefix = identity.split('-')[0]
        if prefix not in _LINKS or not relations.keys() <= _LINKS[prefix].keys():
            raise ValueError(f'Unknown architecture relation for {identity}')
        if not set(_REQUIRED[prefix]) <= relations.keys():
            raise ValueError(f'Missing canonical relation for {identity}')
        for name, targets in relations.items():
            if not set(targets) <= groups[_LINKS[prefix][name]]:
                raise ValueError(f'Invalid target for {identity}.{name}')
    for key, scenario in scenarios.items():
        if set(links[key]['attributes']) != set(scenario['attributes']):
            raise ValueError(f'Scenario and architecture attributes differ: {key}')
    for key in groups['CO']:
        if any(not set(links[ro]['attributes']) & set(links[key]['attributes'])
               for ro in links[key]['risks']):
            raise ValueError(f'{key}: objective does not address the affected attribute')
    for key, profile in profiles.items():
        if ((profile['direction'] == 'maximum' and profile['target'] > profile['tolerance'])
                or (profile['direction'] == 'minimum' and profile['target'] < profile['tolerance'])):
            raise ValueError(f'{key}: target violates the stated tolerance')
    if scenarios and not profiles:
        blockers.append('Missing Business Attribute profiles')


def _check_evidence(report, records, blockers):
    context = report['context']
    for key, row in records.items():
        if row['valid_until'] < row['as_of']:
            raise ValueError(f'{key}: invalid evidence interval')
        if row['status'] != 'supported' or not row['as_of'] <= context['as_of'] <= row['valid_until']:
            blockers.append(f'{key}: unsupported or stale evidence')

    def check(ref, kind=None, as_of=None):
        row = _require(ref, records, 'evidence version')
        if kind is not None and row['kind'] != kind:
            raise ValueError(f'{ref}: expected {kind} evidence')
        if as_of is not None and not row['as_of'] <= as_of <= row['valid_until']:
            blockers.append(f'{ref}: invalid evidence date for {as_of}')

    check(context['source'], 'source')
    if context['appetite']:
        check(context['appetite']['evidence'], 'decision')
    for name, key, kind in [('consultation', 'record', 'source'),
                            ('security', 'isms_decision', 'decision'),
                            ('maintenance', 'communication', 'source')]:
        if name in context:
            check(context[name][key], kind)
    for profile in report['profiles']:
        check(profile['evidence'])
    for item in report['scenarios'] + report['controls'] + report['gaps']:
        for ref in item['evidence']:
            check(ref)
    for assessment in report['assessments']:
        for ref in assessment['evidence']:
            check(ref, as_of=assessment['as_of'])
        for dimension in assessment['dimensions']:
            if dimension['evidence'] is not None:
                check(dimension['evidence'], as_of=assessment['as_of'])
    for measure in report['measurements']:
        if measure['evidence'] is not None:
            check(measure['evidence'], 'operation', measure['as_of'])
    for proposal in report['proposals']:
        check(proposal['delegation'], 'decision')
    if report['absence']:
        for ref in report['absence']['evidence']:
            check(ref, 'decision')


def _check_controls(report, records, scenarios, blockers):
    controls = _index(report['controls'], 'control')
    measurements = _index(report['measurements'], 'measurement')
    profiles = _index(report['profiles'], 'attribute profile', 'attribute')
    links = report['architecture']
    linked_components, linked_mechanisms = set(), set()
    for key, control in controls.items():
        kinds = {records[ref]['kind'] for ref in control['evidence']}
        if control['state'] != 'proposed' and 'implementation' not in kinds:
            blockers.append(f'{key}: implementation evidence missing')
        if control['state'] == 'operating' and 'operation' not in kinds:
            blockers.append(f'{key}: operating evidence missing')
        service, component = control['service'], control['component']
        if links:
            if service is None or service not in links:
                raise ValueError(f'{key}: unknown control service')
            if component is None and control['state'] != 'proposed':
                raise ValueError(f'{key}: implemented control requires a component trace')
            if component is not None:
                mechanisms = _require(component, links, 'component')['mechanisms']
                matched = {mechanism for mechanism in mechanisms if service in links[mechanism]['services']}
                if not matched:
                    raise ValueError(f'{key}: component does not realize the service')
                linked_components.add(component)
                linked_mechanisms.update(matched)
        elif service or component:
            raise ValueError(f'{key}: control references an unavailable architecture')
    if {key for key in links if key.startswith('SC-')} != linked_components or (
            {key for key in links if key.startswith('SM-')} != linked_mechanisms):
        raise ValueError('Unlinked component or mechanism in the risk architecture')
    for key, measure in measurements.items():
        scenario = _require(measure['scenario'], scenarios, 'measured scenario')
        control = _require(measure['control'], controls, 'measured control')
        attribute, assurance = measure['attribute'], measure['assurance']
        if measure['as_of'] > report['context']['as_of']:
            raise ValueError(f'{key}: future measurement')
        if (measure['value'] is None) != (measure['evidence'] is None):
            raise ValueError(f'{key}: measurement requires both value and evidence')
        if measure['evidence'] and (control['state'] != 'operating'
                                    or measure['evidence'] not in control['evidence']):
            raise ValueError(f'{key}: observed value is not linked to operating evidence')
        if links:
            if attribute not in scenario['attributes'] or key not in links or not key.startswith('ME-'):
                raise ValueError(f'{key}: measurement does not address the affected attribute')
            if attribute not in links[key]['attributes'] or control['service'] not in links[key].get('services', []):
                raise ValueError(f'{key}: measurement trace is incomplete')
            profile = profiles[attribute]
            if (measure['unit'], measure['indicator'], measure['threshold']) != (
                    profile['unit'], profile['metric'], profile['tolerance']):
                raise ValueError(f'{key}: measure and attribute specification differ')
            if measure['value'] is not None and (not assurance or key not in
                    _require(assurance, links, 'assurance evidence')['measures']):
                raise ValueError(f'{key}: missing assurance trace')
        elif attribute or assurance:
            raise ValueError(f'{key}: architecture is unavailable')
        if measure['value'] is None:
            blockers.append(f'{key}: observation unavailable')
    return controls, measurements


def _check_treatment(row, scenario, assessments, controls, links):
    identity = row['id']
    assessment = _require(row['assessment'], assessments, 'treatment assessment')
    if ('alternative' in assessment or assessment['scenario'] != scenario['id']
            or assessment['basis'] not in ('inherent', 'current')):
        raise ValueError(f'{identity}: treatment requires the scenario baseline assessment')
    responses = {option['response'] for option in row['alternatives']}
    if len(responses) != len(row['alternatives']):
        raise ValueError(f'{identity}: duplicate treatment alternatives')
    if scenario['kind'] == 'threat':
        allowed, status_quo = {'avoid', 'reduce', 'share', 'retain'}, 'retain'
    else:
        allowed, status_quo = {'enhance', 'exploit', 'forgo', 'share'}, 'forgo'
    if not responses <= allowed or not {status_quo, row['response']} <= responses or len(responses) < 2:
        raise ValueError(f'{identity}: compare the selected response with a valid status quo')
    if not set(row['controls']) <= controls.keys():
        raise ValueError(f'{identity}: unknown treatment control')
    objective, roadmap = row['objective'], row['roadmap']
    if not links:
        if objective or roadmap:
            raise ValueError(f'{identity}: unavailable architecture')
        return
    if row['response'] != status_quo and not objective:
        raise ValueError(f'{identity}: missing risk-informed objective')
    if objective and scenario['id'] not in _require(objective, links, 'objective')['risks']:
        raise ValueError(f'{identity}: objective does not address the scenario')
    if roadmap:
        plan = _require(roadmap, links, 'roadmap')
        if objective not in plan['objectives']:
            raise ValueError(f'{identity}: roadmap and objective differ')
    for key in row['controls']:
        service = links[controls[key]['service']]
        if objective not in service['objectives']:
            raise ValueError(f'{identity}: service does not address the selected objective')
        if not any(objective in links[policy]['objectives'] for policy in service.get('policies', [])):
            raise ValueError(f'{identity}: missing treatment-to-policy trace')


def _check_basis(row, controls, measurements, treatments, blockers):
    identity = row['id']
    control_ids, measure_ids = set(row['controls']), set(row['measurements'])
    if not control_ids <= controls.keys() or not measure_ids <= measurements.keys():
        raise ValueError(f'{identity}: unknown control or measurement')
    basis = row['basis']
    if basis in ('inherent', 'current') and row['treatment'] is not None:
        raise ValueError(f'{identity}: baseline assessment cannot depend on a proposed treatment')
    if basis == 'inherent' and (control_ids or measure_ids):
        raise ValueError(f'{identity}: inherent exposure precedes control assumptions')
    if basis in ('projected', 'observed-residual'):
        treatment = _require(row['treatment'], treatments, 'assessed treatment')
        if treatment['scenario'] != row['scenario'] or not set(treatment['controls']) <= control_ids:
            raise ValueError(f'{identity}: assessed treatment does not match the scenario or controls')
    if basis in ('current', 'observed-residual'):
        for key in control_ids:
            control = controls[key]
            if control['state'] == 'proposed':
                raise ValueError(f'{identity}: proposed control cannot establish current exposure')
            if not set(control['evidence']) <= set(row['evidence']):
                blockers.append(f'{identity}: missing control evidence for {key}')
    if basis == 'projected' and measure_ids:
        raise ValueError(f'{identity}: a projected assessment cannot assert observations')
    measured = set()
    for key in measure_ids:
        measure = measurements[key]
        if (measure['scenario'] != row['scenario'] or measure['control'] not in control_ids
                or measure['as_of'] > row['as_of']):
            raise ValueError(f'{identity}: measurement is unrelated or later than the assessment')
        if measure['evidence'] not in row['evidence']:
            blockers.append(f'{identity}: assessment lacks observation evidence for {key}')
        measured.add(measure['control'])
    if basis == 'observed-residual' and (not measure_ids or control_ids != measured):
        blockers.append(f'{identity}: residual exposure lacks operating observations')


def _check_dimension(row, dimension, rule, measurements):
    """Bind the residual limit to an exact measurement already checked for scope and date."""
    ref = dimension.get('measurement')
    if row['basis'] != 'observed-residual':
        if ref is not None:
            raise ValueError(f'{row["id"]}: measurement link requires an observed residual')
        return
    if ref not in row['measurements']:
        raise ValueError(f'{row["id"]}: missing residual dimension measurement')
    measure = measurements[ref]
    if (measure['unit'], measure['value'], measure['evidence'], measure['threshold']) != (
            dimension['unit'], dimension['value'], dimension['evidence'], rule['limit']):
        raise ValueError(f'{row["id"]}: residual dimension differs from measurement {ref}')


def _evaluate(row, scenario, config, table, bands, records, measurements, blockers):
    identity = row['id']
    pair = row['likelihood'], row['impact']
    dimensions = _index(row['dimensions'], 'assessment dimension')
    if not dimensions.keys() <= {item['id'] for item in config['thresholds']}:
        raise ValueError(f'{identity}: unknown threshold dimension')
    breached = []
    pending = None in pair or row['confidence'] == 'unknown'
    for rule in config['thresholds']:
        dimension = dimensions.get(rule['id'])
        if dimension is None:
            pending = True
            continue
        if dimension['unit'] != rule['unit']:
            raise ValueError(f'{identity}: incompatible threshold unit for {rule["id"]}')
        _check_dimension(row, dimension, rule, measurements)
        value = dimension['value']
        if value is None or dimension['evidence'] not in row['evidence']:
            pending = True
            continue
        if ((rule['op'] == 'maximum' and value > rule['limit'])
                or (rule['op'] == 'minimum' and value < rule['limit'])):
            breached.append(rule['id'])
    if any(value is not None and value not in {entry['id'] for entry in config[axis]}
           for axis, value in zip(('likelihood', 'impact'), pair)):
        raise ValueError(f'{identity}: invalid likelihood or impact label')
    kinds = {records[ref]['kind'] for ref in row['evidence']}
    if not set(config['evidence_required']) <= kinds or scenario['status'] != 'supported':
        pending = True
    if any(records[ref]['status'] != 'supported' or not records[ref]['as_of'] <= row['as_of']
           <= records[ref]['valid_until'] for ref in row['evidence']):
        pending = True
    if pending:
        blockers.append(f'{identity}: rating inputs or supporting evidence are incomplete')
        band, decision = None, 'pending'
    else:
        band = table[pair]
        if scenario['kind'] == 'threat':
            within = bands[band] <= bands[config['tolerance']['threat_max']]
        else:
            within = bands[band] >= bands[config['tolerance']['opportunity_min']]
        decision = 'within' if within and not breached else 'outside'
    if (row['band'], row['decision']) != (band, decision):
        raise ValueError(f'{identity}: reported result differs from the selected decision table')
    return {'assessment': identity, 'scenario': scenario['id'], 'basis': row['basis'],
            'band': band, 'decision': decision, 'breaches': breached}


def _check_context(context, selection, bindings, config, blockers):
    if context['scope'] != selection['scope'] or context['horizon_days'] != config['horizon_days']:
        raise ValueError('Assessment scope or horizon differs from the selection')
    appetite = context['appetite']
    if appetite is None:
        blockers.append('Business appetite and tolerance decision unavailable')
    elif any(appetite[key] != value for key, value in config['tolerance'].items()):
        raise ValueError('Business appetite differs from the selected criteria')
    if bindings['lifecycle']['id'] == 'jai.iso31000' and 'consultation' not in context:
        blockers.append('ISO 31000-informed consultation and review record missing')
    if 'security-context' in bindings and 'security' not in context:
        blockers.append('Information security context or ISMS decision missing')
    if bindings['assessment']['id'] == 'jai.nist80030' and 'maintenance' not in context:
        blockers.append('NIST-informed preparation, communication and maintenance record missing')


def _check_scenario(row, context, bindings, blockers):
    identity = row['id']
    if any(row[key] != context[key] for key in ('scope', 'horizon_days')) or row['context'] != context['id']:
        raise ValueError(f'{identity}: inconsistent context, scope or horizon')
    if row['status'] != 'supported' or not row['evidence']:
        blockers.append(f'{identity}: scenario evidence incomplete')
    if any(PLACEHOLDER.fullmatch(row[field].strip()) for field in ('cause', 'event', 'consequence', 'owner')):
        blockers.append(f'{identity}: scenario facts or ownership unresolved')
    if 'architecture' in bindings and not row['attributes']:
        blockers.append(f'{identity}: missing affected Business Attribute')
    if 'security-context' in bindings and 'security' not in row:
        blockers.append(f'{identity}: missing information and dependency analysis')
    if (bindings['assessment']['id'] == 'jai.nist80030' and row['kind'] == 'threat'
            and 'nist' not in row):
        blockers.append(f'{identity}: missing NIST-informed threat and vulnerability details')


def _check_proposal(row, context, assessments, criteria, blockers):
    identity = row['id']
    assessment = _require(row['assessment'], assessments, 'residual assessment')
    if ('alternative' in assessment or assessment['basis'] != 'observed-residual' or row['criteria'] != criteria
            or row['scope'] != context['scope']):
        raise ValueError(f'{identity}: proposal requires the exact assessed residual scope and criteria')
    if not assessment['as_of'] <= row['effective'] < row['expiry']:
        raise ValueError(f'{identity}: invalid proposal duration')
    if context['as_of'] >= row['expiry'] or PLACEHOLDER.fullmatch(row['authority'].strip()):
        blockers.append(f'{identity}: expired or unresolved decision authority')


def _check_monitoring(report, treatments, controls, measurements, records, blockers):
    """Require each treatment to have an observed reassessment or a supported future rollout."""
    deferred = _index(report.get('deferred_monitoring', []), 'monitoring disposition', 'treatment')
    residuals = {row['treatment'] for row in report['assessments']
                 if row['basis'] == 'observed-residual' and 'alternative' not in row}
    measured = {row['scenario'] for row in measurements.values()}
    for key, disposition in deferred.items():
        treatment = _require(key, treatments, 'deferred treatment')
        source = _require(disposition['evidence'], records, 'monitoring evidence')
        if (key in residuals or treatment['scenario'] in measured
                or not treatment['controls']
                or any(controls[ref]['state'] != 'proposed' for ref in treatment['controls'])
                or treatment['due'] <= report['context']['as_of']
                or source['kind'] != 'source'
                or PLACEHOLDER.fullmatch(disposition['rationale'].strip())):
            raise ValueError(f'{key}: monitoring deferral requires a supported, future proposed rollout')
    for key in sorted(treatments.keys() - residuals - deferred.keys()):
        blockers.append(f'{key}: monitoring requires observations and residual reassessment')


def validate(lock, report, *, schemas=None):
    """Check a shared risk assessment and its trace to the selected method.

    Args:
        lock: Resolved methodology lock, already verified by the host.
        report: Version 1 risk projection governed by that lock. The context
            as-of date is the explicit reference point for evidence freshness.
        schemas: Optional pinned report and criteria schemas. Omit only for
            standalone assessment against the installed package.
    Returns:
        Deterministic evaluations and structural blockers. Complete means
        mechanically sufficient, with professional review still required.
    Raises:
        ValueError: Schema or lock mismatch, invalid references, contradictory
            claims, inconsistent dimensions or an incorrect computed decision.
    """
    if schemas is None:
        from framework_risk import schemas as local_schemas
        schemas = local_schemas()
    expected = lock['validators'].get(_VALIDATOR)
    if expected != {key: _digest(value) for key, value in schemas.items()} or expected is None:
        raise ValueError('Risk validator schema identity mismatch')
    _check_shape(report, schemas['report'], _REPORT_LIMIT)
    if report['digest'] != lock['digest']:
        raise ValueError('Risk report belongs to a different methodology')
    bindings = _bindings(lock)
    config = dict(bindings['evaluation']['config'])
    alternative = config.pop('alternative', None)
    table, bands = _table(config)
    criteria = _digest(config)
    method = bindings['assessment']['digest']
    if alternative:
        other_table, other_bands = _table(alternative)
        other_criteria = _digest(alternative)
        other_method = _digest({'provider': bindings['evaluation']['digest'], 'criteria': other_criteria})
    context = report['context']
    blockers = list(lock['blockers'])
    _check_context(context, lock['selection'], bindings, config, blockers)
    records = _index(report['evidence'], 'evidence')
    _check_evidence(report, records, blockers)
    scenarios = _index(report['scenarios'], 'scenario')
    if not scenarios:
        absence = report['absence']
        if not absence:
            blockers.append('No completed scenario assessment or justified absence')
        elif absence['scope'] != context['scope'] or PLACEHOLDER.fullmatch(absence['authority'].strip()):
            raise ValueError('Absence requires a scoped authority basis')
    elif report['absence']:
        raise ValueError('A claimed absence conflicts with identified scenarios')
    if report['aggregation']['status'] == 'pending':
        blockers.append('Aggregation unresolved. Retain individual scenarios.')
    for scenario in scenarios.values():
        _check_scenario(scenario, context, bindings, blockers)
    _projection(report, scenarios, blockers)
    controls, measurements = _check_controls(report, records, scenarios, blockers)
    assessments = _index(report['assessments'], 'assessment')
    treatments = _index(report['treatments'], 'treatment')
    proposals = _index(report['proposals'], 'decision proposal')
    gaps = _index(report['gaps'], 'gap')
    for key, gap in gaps.items():
        if gap['subject'] not in {context['id'], *scenarios, *controls, *assessments,
                                  *measurements, *treatments, *proposals, *report['architecture']}:
            raise ValueError(f'{key}: unknown gap subject')
        if gap['severity'] in ('material', 'blocking'):
            blockers.append(f'{key}: material information gap')
    for treatment in treatments.values():
        scenario = _require(treatment['scenario'], scenarios, 'treated scenario')
        _check_treatment(treatment, scenario, assessments, controls, report['architecture'])
    evaluations = []
    evaluated = set()
    primary = set()
    comparisons = set()
    for key, row in assessments.items():
        scenario = _require(row['scenario'], scenarios, 'assessed scenario')
        case = (row['scenario'], row['basis'], row['as_of'], row['treatment'])
        if 'alternative' in row:
            if not alternative or row['alternative'] != alternative['id'] or case in comparisons:
                raise ValueError(f'{key}: unknown or duplicate alternative assessment')
            comparisons.add(case)
            expected = (other_criteria, other_method)
        else:
            if alternative and case in primary:
                raise ValueError(f'{key}: ambiguous primary assessment')
            primary.add(case)
            evaluated.add(row['scenario'])
            expected = (criteria, method)
        if (row['context'] != context['id'] or row['as_of'] > context['as_of']
                or (row['criteria'], row['method']) != expected):
            raise ValueError(f'{key}: incorrect context, date, method or criteria')
        if not set(scenario['evidence']) <= set(row['evidence']):
            blockers.append(f'{key}: missing scenario evidence')
        _check_basis(row, controls, measurements, treatments, blockers)
        if 'alternative' in row:
            result = _evaluate(row, scenario, alternative, other_table, other_bands, records, measurements, blockers)
            result['alternative'] = alternative['id']
            evaluations.append(result)
        else:
            evaluations.append(_evaluate(row, scenario, config, table, bands, records, measurements, blockers))
    if comparisons - primary:
        raise ValueError('Alternative assessment requires a matching primary case')
    if alternative and not comparisons:
        blockers.append('Selected alternative assessment missing')
    for key in sorted(scenarios.keys() - evaluated):
        blockers.append(f'{key}: assessment missing')
    if 'treatment' in bindings or 'monitoring' in bindings:
        treated = {item['scenario'] for item in treatments.values()}
        for key in sorted(scenarios.keys() - treated):
            blockers.append(f'{key}: treatment or retention analysis missing')
    if 'monitoring' in bindings:
        _check_monitoring(report, treatments, controls, measurements, records, blockers)
    elif report.get('deferred_monitoring'):
        raise ValueError('Monitoring deferral requires a selected monitoring capability')
    for proposal in proposals.values():
        _check_proposal(proposal, context, assessments, criteria, blockers)
    return {'status': 'pending' if blockers else 'complete', 'blockers': sorted(set(blockers)),
            'digest': lock['digest'], 'evaluations': evaluations}


def legacy_scenario(element):
    """Read an existing compact SABSA risk without inferring an assessment.

    Args:
        element: Canonical legacy risk element with RO identity, kind, title
            and statement. Optional likelihood, impact and owner are preserved
            as reported text.
    Returns:
        A detached compatibility view. Missing ratings, criteria, evidence and
        assessment basis stay unknown, with no business decision implied.
    Raises:
        ValueError: Missing mandatory legacy fields or an invalid risk identity.
    """
    if (not isinstance(element, dict) or not re.fullmatch(r'RO-[0-9]{3,}', str(element.get('id')))
            or element.get('kind') not in ('threat', 'opportunity')
            or any(not isinstance(element.get(key), str) or not element[key].strip()
                   for key in ('title', 'statement'))):
        raise ValueError('Expected a compact SABSA risk or opportunity')
    fields = ('id', 'title', 'kind', 'statement', 'owner', 'likelihood', 'impact', 'attributes')
    return {'schema': 'jai.risk-legacy/1', 'status': 'pending',
            'reported': lc.normal({key: element.get(key) for key in fields}),
            'criteria': None, 'basis': None, 'evidence': None, 'decision': None}
