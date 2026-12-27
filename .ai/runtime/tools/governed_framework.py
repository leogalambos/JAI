# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Bind enrolled risk methodology to the existing SABSA delivery and review path."""

import hashlib
from pathlib import Path
import re

from jsonschema import Draft202012Validator

import framework_registry
import framework_risk
import lifecycle as lc
import sabsa_baseline


_REPORT_CELL = 'L6.why'
_CELL_FORMAT = 'jai.sabsa-risk-cell/1'
_TEXT = {'type': 'string', 'pattern': r'\S', 'maxLength': 4096}
_IDS = {'type': 'array', 'maxItems': 1024, 'uniqueItems': True, 'items': _TEXT}


def _object(**fields):
    return {'type': 'object', 'properties': fields, 'required': sorted(fields), 'additionalProperties': False}


def _cell_schema(coordinate, digest, mappings, upstream):
    contributions = {}
    for mapping in mappings:
        concept = mapping['concept']
        if concept in contributions:
            raise ValueError(f'Competing framework contributions for {coordinate}/{concept}')
        references = {kind: _IDS for kind in mapping['types']}
        fields = {'upstream_product': {'oneOf': [_TEXT, {'type': 'null'}]}} if concept in upstream else {}
        contributions[concept] = _object(
            status={'enum': ['supported', 'pending', 'not-applicable']},
            artefact={'oneOf': [_TEXT, {'type': 'null'}]}, refs=_object(**references),
            evidence=_IDS, rationale=_TEXT, **fields)
    return _object(format={'const': _CELL_FORMAT}, digest={'const': digest},
                   coordinate={'const': coordinate}, contributions=_object(**contributions))


def resolve_selection(raw):
    """Resolve explicit selection bytes before creating a session locator.

    Args:
        raw: Exact operator-supplied UTF-8 methodology JSON.
    Returns:
        Private enrollment data containing the lock and its validator schemas.
    Raises:
        ValueError: Invalid, incompatible or unsupported selection.
        OSError: A required installed definition is unavailable.
    """
    if len(raw) > 2 * 1024 * 1024:
        raise ValueError('Framework input exceeds 2 MiB')
    schemas = framework_risk.schemas()
    try:
        selection = lc.loads(raw.decode('utf-8'))
    except RecursionError as error:
        raise ValueError('Excessive framework input nesting') from error
    lock = framework_registry.resolve(selection, schemas=schemas)
    if not lock['modules'] or any(module['validator'] != 'jai.risk/1' for module in lock['modules']):
        raise ValueError('Native SABSA currently supports only the enrolled risk validator jai.risk/1')
    if not any(row['id'] == 'jai.sabsa' and row['capability'] == 'architecture'
               and row['applicability'] == 'applicable' for row in selection['bindings']):
        raise ValueError('Native risk delivery requires the applicable SABSA architecture binding')
    return {'lock': lock, 'schemas': schemas}


def _blockers(lock, cells):
    selection = lock['selection']
    statuses = {(item['id'], item['capability']): item['applicability']
                for item in selection['bindings']}
    affected = {key: list(selection.get('conflicts', [])) for key in cells}
    for module, mapping in framework_registry.mappings(lock, include_pending=True):
        source = module['source']
        capability = mapping.get('capability', module['capabilities'][0])
        pending = statuses[module['id'], capability] == 'pending'
        unavailable = (source['availability'] == 'unavailable'
                       or (source['basis'] in ('normative', 'policy') and source['availability'] != 'available'))
        for coordinate in mapping['cells']:
            if coordinate not in cells:
                raise ValueError('Framework mapping addresses an unknown SABSA coordinate')
            if pending:
                affected[coordinate].append(f"{module['id']}: {capability} applicability pending")
            if unavailable:
                affected[coordinate].append(f"{module['id']}: required source unavailable")
    affected[_REPORT_CELL] = lock['blockers']
    return {key: sorted(set(values)) for key, values in affected.items()}


def _matrix(cells, methodology):
    lock = methodology['lock']
    if set(cells) != set(sabsa_baseline.COORDINATES):
        raise ValueError('Framework projection requires the complete SABSA matrix')
    blockers = _blockers(lock, cells)
    obligations = {key: framework_risk.obligations(lock, key) for key in cells}
    direct = {key for key, value in obligations.items() if value or blockers[key]}
    direct.add(_REPORT_CELL)
    elements = lc.loads((Path(__file__).resolve().parents[1] / 'sabsa/schema/elements.json').read_bytes())
    names = {value['prefix']: key for key, value in elements['element_types'].items()}
    matrix = {}
    for coordinate, cell in cells.items():
        spec = cell['baseline']['specification']
        relations = spec['relationships']
        linked = sorted((set(relations['upstream']) | set(relations['downstream'])) & direct)
        projection = {'version': 'jai.sabsa-risk-matrix/1', 'digest': lock['digest'],
                      'scope': lock['selection']['scope'], 'coordinate': coordinate,
                      'related_cells': linked, 'purpose': spec['purpose']}
        if coordinate not in direct:
            projection.update(mode='dependent' if linked else 'no-additional-obligation',
                rationale=('Use applicable linked results as evidence for the existing cell purpose.'
                           if linked else 'No selected mapping contributes to this cell or its immediate relations.'))
        else:
            obligation = obligations[coordinate]
            mappings = obligation.get('mappings', [])
            targets = {}
            upstream = {}
            for mapping in mappings:
                kinds = {names[kind] for kind in mapping['types']}
                targets[mapping['concept']] = sorted(
                    item['id'] for item in spec['artefacts'] if kinds.intersection(item['record_types']))
                if not targets[mapping['concept']]:
                    if coordinate != _REPORT_CELL or kinds != {'risk'}:
                        raise ValueError(f"{coordinate}/{mapping['concept']}: missing baseline target")
                    upstream[mapping['concept']] = 'L1.why'
            projection.update(mode='direct', mappings=mappings, criteria=obligation.get('criteria', {}),
                              baseline_targets=targets, upstream_targets=upstream,
                              contracts=framework_registry.contracts(lock, coordinate=coordinate),
                              blockers=blockers[coordinate],
                              schema=_cell_schema(coordinate, lock['digest'], mappings, upstream))
            if coordinate == _REPORT_CELL:
                projection['report_schema'] = methodology['schemas']['report']
                projection['report_rule'] = (
                    'Include one jai.risk/1 material for the scoped reassessment. Cite current exact evidence '
                    'and reconcile the typed references from earlier answers. For upstream_targets cite '
                    'the exact L1.why answer version in upstream_product and its risk register artefact. '
                    'Use all scenario IDs from that register and the reassessment. Preserve unresolved gaps.')
            checks = sorted({check for mapping in mappings for check in mapping['checks']})
            statement = ' '.join(checks + ['Verify the selected method, exact evidence, typed links and gaps.'])
            projection['criterion'] = {
                'id': 'framework-' + hashlib.sha256(lc.canonical(projection)).hexdigest(),
                'statement': statement, 'evidence_slots': []}
        matrix[coordinate] = projection
    return matrix


def enroll(contract, methodology):
    """Attach the private lock and its 36 scoped projections to a new contract.

    Args:
        contract: Fresh mutable baseline contract before its immutable capture.
        methodology: Resolved selection and exact validator schemas.
    Returns:
        None. Mutates only the supplied fresh contract.
    Raises:
        ValueError: Invalid lock, schema identities or mappings.
    """
    if set(methodology) != {'lock', 'schemas'}:
        raise ValueError('Closed methodology enrollment required')
    framework_registry.verify_lock(methodology['lock'], schemas=methodology['schemas'])
    matrix = _matrix(contract['cells'], methodology)
    contract['methodology'] = methodology
    for coordinate, projection in matrix.items():
        contract['cells'][coordinate]['framework'] = projection


def validate_enrollment(contract, scope):
    """Verify a new incoming policy against the installed selection and projections.

    Args:
        contract: Parsed pinned SABSA contract from the routing policy.
        scope: Explicit delivery scope or None.
    Returns:
        None on exact agreement. Historical replay uses the immutable policy digest.
    Raises:
        ValueError: Selection, schema, scope or projection mismatch.
        OSError: Required enrollment material unavailable.
    """
    methodology = contract['methodology']
    if not isinstance(methodology, dict) or set(methodology) != {'lock', 'schemas'}:
        raise ValueError('Closed methodology enrollment required')
    selection = methodology['lock']['selection']
    if scope is not None and selection['scope'] != scope['scope']:
        raise ValueError('Framework and SABSA delivery scopes differ')
    if lc.canonical(resolve_selection(lc.canonical(selection))) != lc.canonical(methodology):
        raise ValueError('Framework enrollment differs from the installed selection')
    expected = _matrix(contract['cells'], methodology)
    if any(lc.canonical(cell.get('framework')) != lc.canonical(expected[key])
           for key, cell in contract['cells'].items()):
        raise ValueError('Framework cell projection differs from its enrolled methodology')


def require_criterion(cell, criteria):
    """Check that the actual setter criteria preserve the scoped framework check.

    Args:
        cell: Captured authoring cell.
        criteria: Actual locally authored criterion records.
    Returns:
        None if the required criterion is present or this cell has no direct obligation.
    Raises:
        ProtocolError: A mandatory criterion has been omitted or altered.
    """
    expected = cell.get('framework', {}).get('criterion')
    if expected is not None:
        matched = [item for item in criteria if item['id'] == expected['id']]
        if len(matched) != 1 or any(matched[0].get(key) != value for key, value in expected.items()):
            raise lc.ERROR('P_PROOF', 'Setter must preserve the exact scoped framework criterion')


def _upstream_risk(entry, upstream, digest):
    prior = upstream.get(entry['upstream_product'], {})
    checks = prior.get('framework', {})
    if (prior.get('coordinate') != 'L1.why' or checks.get('digest') != digest or checks.get('blocking')
            or not any(item['id'] == entry['artefact'] and item['type'] == 'risk-opportunity-register'
                       for item in prior.get('artefacts', []))):
        raise ValueError('Residual contribution requires the current upstream L1.why risk register')
    scenarios = {identity for item in checks.get('contributions', {}).values()
                 if item['status'] == 'supported' and item['artefact'] == entry['artefact']
                 for identity in item['refs'].get('RO', [])}
    if not scenarios or set(entry['refs']['RO']) != scenarios:
        raise ValueError('Residual scenario references must match the upstream risk register')


def _contributions(projection, material, baseline, allowed, records, upstream):
    error = next(Draft202012Validator(projection['schema']).iter_errors(material), None)
    if error is not None:
        raise ValueError(f'Invalid framework contribution at {error.json_path}: {error.validator}')
    artefacts = {item['id']: item for item in baseline['artefacts']}
    pending = []
    for concept, entry in material['contributions'].items():
        if not sabsa_baseline._meaningful(entry['rationale']):
            raise ValueError(f'{concept}: substantive rationale required')
        refs = entry['refs']
        targets = projection['baseline_targets'][concept]
        if any(not re.fullmatch(re.escape(kind) + r'-[0-9]{3,}', identity)
               for kind, values in refs.items() for identity in values):
            raise ValueError(f'{concept}: mistyped semantic identity')
        if not set(entry['evidence']) <= allowed:
            raise ValueError(f'{concept}: framework evidence is outside the supplied basis')
        if entry['status'] == 'pending':
            pending.append(f'{concept}: mandatory framework contribution pending')
        elif entry['status'] == 'not-applicable':
            if any(refs.values()) or entry['artefact'] is not None:
                raise ValueError(f'{concept}: excluded contribution cannot claim delivery')
            basis = {identity for identity in entry['evidence'] if _authority_input(records.get(identity, {}))}
            dispositions = {item['type'] for item in baseline['assessments']
                            if item['applicability'] in {'not-applicable', 'outside-scope'}
                            and basis.intersection(item['source_refs'])}
            if not targets or not set(targets) <= dispositions:
                pending.append(f'{concept}: applicability lacks a scoped baseline disposition')
        elif not all(refs.values()) or not entry['evidence']:
            raise ValueError(f'{concept}: supported contribution needs an artefact, typed links and evidence')
        elif concept in projection['upstream_targets']:
            _upstream_risk(entry, upstream, projection['digest'])
        elif entry['artefact'] not in artefacts or artefacts[entry['artefact']]['type'] not in targets:
            raise ValueError(f'{concept}: contribution cites an unrelated baseline artefact type')
    return pending


def _authority_input(source):
    return (source.get('source_role') == 'input' and source.get('owner', {}).get('kind') == 'authority'
            and source.get('owner') == source.get('origin'))


def _materials(raw):
    result = {}
    for data in raw:
        try:
            value = lc.loads(data)
        except (ValueError, UnicodeError):
            continue
        if not isinstance(value, dict):
            continue
        for field, identity in (('format', _CELL_FORMAT), ('schema', 'jai.risk/1')):
            if value.get(field) == identity:
                if identity in result:
                    raise ValueError('Competing framework materials in one answer')
                result[identity] = value
    return result


def validate_answer(methodology, cell, baseline, materials, allowed, observed, source_records, *, upstream=None):
    """Evaluate the direct contribution in an admitted baseline answer.

    Args:
        methodology: Captured lock and validator schemas.
        cell: Exact scoped authoring cell.
        baseline: Deterministic baseline delivery report for this answer.
        materials: Actual immutable product bytes.
        allowed: Entitled source identities.
        observed: Subset entitled as observed evidence.
        source_records: Version-keyed exact source and product records.
        upstream: Current entitled upstream answer assessments by product version.
    Returns:
        Structural facts and blocking deficiencies for the reviewed product.
    Raises:
        ValueError: Invalid shape, scope, evidence or methodology identity.
    """
    projection = cell['framework']
    result = {'digest': projection['digest'], 'mode': projection['mode'], 'blocking': []}
    if baseline['scope'] != projection['scope']:
        raise ValueError('Answer scope differs from the selected methodology')
    if projection['mode'] != 'direct':
        return result
    material = _materials(materials)
    result['blocking'].extend(projection['blockers'])
    if _CELL_FORMAT not in material:
        result['blocking'].append('Required framework contribution is absent')
    else:
        contribution = material[_CELL_FORMAT]
        result['blocking'].extend(_contributions(
            projection, contribution, baseline, allowed, source_records, upstream or {}))
        result['contributions'] = contribution['contributions']
    report = material.get('jai.risk/1')
    if projection['coordinate'] != _REPORT_CELL:
        if report is not None:
            raise ValueError('The shared reassessment belongs to L6.why')
        return result
    if report is None:
        result['blocking'].append('Required risk reassessment is absent')
        return result
    assessment = framework_risk.validate(methodology['lock'], report, schemas=methodology['schemas'])
    evidence, observations = framework_risk.evidence_refs(report)
    if not evidence <= source_records.keys() or not observations <= observed:
        raise ValueError('Risk reassessment requires current entitled evidence and observation versions')
    for item in report['evidence']:
        source = source_records[item['id']]
        if item['blob'] not in source.get('material', []):
            raise ValueError('Risk evidence blob differs from its exact source version')
        if item['kind'] == 'decision' and not _authority_input(source):
            raise ValueError('Risk decision evidence requires an attributable authority-owned input')
    result['assessment'] = assessment
    result['blocking'].extend(assessment['blockers'])
    result['identities'] = {key: sorted(values) for key, values in framework_risk.identities(report).items()}
    for concept in projection['upstream_targets']:
        entry = result.get('contributions', {}).get(concept)
        if entry and entry['status'] == 'supported' and set(entry['refs']['RO']) != set(result['identities']['RO']):
            raise ValueError(f'{concept}: upstream scenarios differ from the shared risk report')
    return result


def reconcile(cells, digest):
    """Compare the exact selected cell contributions with the final risk assessment.

    Args:
        cells: Current scoped baseline assessments by coordinate.
        digest: Enrolled methodology lock identity.
    Returns:
        Blocking deficiencies for the integrated output, empty on agreement.
    """
    blockers = []
    report = cells.get(_REPORT_CELL, {}).get('assessment', {}).get('framework', {})
    identities = report.get('identities', {})
    for coordinate, cell in cells.items():
        checks = cell['assessment'].get('framework', {})
        if checks.get('digest') != digest:
            blockers.append(f'{coordinate}: missing or stale framework assessment')
        if not identities:
            continue
        for concept, entry in checks.get('contributions', {}).items():
            if entry.get('upstream_product') and entry['upstream_product'] != (
                    cells.get('L1.why', {}).get('product', {}).get('version_id')):
                blockers.append(f'{coordinate}/{concept}: stale upstream risk register')
            for kind, values in entry['refs'].items():
                available = set(identities.get(kind, []))
                if set(values) != available:
                    blockers.append(f'{coordinate}/{concept}: missing or inconsistent {kind} trace')
    return blockers
