# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Bind baseline delivery validation to the existing governed product lifecycle."""

import json

import governed_routing as routing
import lifecycle as lc
import sabsa_baseline as baseline
import sabsa_authoring


def _snapshot(state, assignment, live):
    return state._assignment_routing(assignment, live)['snapshot']


def _coordinate(owner):
    return f"L{owner['layer']}.{owner['question']}"


def _source_identities(state, context_ref, scope, live, observed_inputs, *, framework=False):
    context = state.resolve(context_ref, 'context')
    identities, observed, equivalents, records = set(), set(), {}, {}
    for effect in context['effects']:
        if effect['operation'] != 'read':
            continue
        for reference in effect['targets']:
            version = reference['version_id']
            if state.versions[version]['kind'] not in {'delivery.source', 'delivery.product'}:
                continue
            record = state.resolve(reference)
            if record.get('source_role') == 'policy':
                continue
            if framework:
                if not state._governing_input(state._point(reference, scope), live):
                    continue
                records[version] = record
            available = {version, *record.get('material', [])}
            identities.update(available)
            if (record.get('product_kind') == 'observation'
                    or reference['logical_id'] in observed_inputs and record.get('source_role') == 'input'
                    and record.get('owner', {}).get('kind') == 'authority'):
                if state._governing_input(state._point(reference, scope), live):
                    observed.update(available)
            prior = state._baseline_deliveries.get(version)
            if prior is not None and state._governing_input(state._point(reference, scope), live):
                equivalents[version] = prior
    return identities, observed, equivalents, records


def _target(report, relation):
    return (report['coordinate'] == relation['target_cell']
            and any(item['id'] == relation['target_artefact'] for item in report['artefacts']))


def _upstream_risks(state, context_ref, scope, live):
    """Project only the current contextual risk register inherited by this exact assignment."""
    context = state.resolve(context_ref, 'context')
    earlier = {}
    for point in state._closure(context['assignment'], scope):
        version = point['ref']['version_id']
        prior = state._baseline_deliveries.get(version)
        if (prior is not None and prior['coordinate'] == 'L1.why' and point['use_scope'] == scope
                and state._governing_input(point, live)):
            earlier[version] = prior
    return earlier


def validate_answer(state, record, assignment, scope, live, context_ref):
    """Validate one answer at authoritative product admission.

    Args:
        state: Existing replayable governed state.
        record: Proposed exact answer product with immutable material identities.
        assignment: Entitled actual producer mandate.
        scope: Governed use scope of the product.
        live: Require current material rather than historical replay material.
        context_ref: Exact issued context whose read targets bound provenance.
    Returns:
        Deterministic assessment for a baseline-enrolled answer, or None for
        historical engagements. The core retains this with the registration.
    Raises:
        ProtocolError: Invalid envelope or unverifiable exact reference.
    """
    snapshot = _snapshot(state, assignment, live)
    if routing.SABSA_BASELINE_KEY not in snapshot['models']:
        return None
    coordinate = _coordinate(record['owner'])
    cell = json.loads(snapshot['authoring_contract']['cells'][coordinate])['cell']
    explicit_scope = snapshot['models'].get(routing.SABSA_SCOPE_KEY)
    methodology = snapshot['authoring_contract'].get('methodology')
    allowed, observed, equivalents, records = _source_identities(state, context_ref, scope, live,
        set() if explicit_scope is None else set(explicit_scope.get('observed_inputs', [])),
        framework=methodology is not None)
    request = state.sources[('default', 'request')]['version_id']
    # The current request is the shared scope identity. A worker may cite that
    # inherited mandate even when the scope arrived through an exact handoff.
    allowed.add(request)
    materials = [state._validation_bytes(identifier, live) for identifier in record['material']]
    try:
        result = baseline.validate_material(cell, materials, allowed_source_refs=allowed, expected_scope=scope,
            observed_source_refs=observed, assessed_at_ms=state.assessed_at_ms,
            validated_equivalents=equivalents)
    except ValueError as error:
        raise lc.ERROR('P_PROOF', str(error)) from error
    if request not in result['scope_source_refs']:
        raise lc.ERROR('P_PROOF', 'Baseline assessment must cite the exact current engagement request as its scope basis')
    enrolled_minimum = {} if explicit_scope is None else explicit_scope.get('minimum_delivery', {}).get(coordinate, {})
    if any(status == 'partial' and enrolled_minimum.get(key) != 'partial'
           for key, status in result['minimum_delivery'].items()):
        raise lc.ERROR('P_PROOF', 'A partial contractual minimum requires explicit enrolled scope authority')
    if explicit_scope is not None:
        if any(result[key] != explicit_scope[key] for key in ('scope', 'purpose', 'stage')):
            raise lc.ERROR('P_SCOPE', 'Baseline delivery differs from the enrolled explicit scope, purpose or lifecycle stage')
        if not set(explicit_scope['required_types'].get(coordinate, [])) <= set(result['required_types']):
            raise lc.ERROR('P_PROOF', 'Explicit project artefact obligations cannot be omitted from assessment')
        if any(result['minimum_delivery'].get(key) != enrolled_minimum.get(key, 'complete')
               for key in explicit_scope['required_types'].get(coordinate, [])):
            raise lc.ERROR('P_PROOF', 'Contractual minimum delivery differs from the enrolled explicit scope')
        subjects = {item['id']: set(item['concerns']) for item in result['subjects']}
        if any(not set(concerns) <= subjects.get(identity, set())
               for identity, concerns in explicit_scope['subjects'].get(coordinate, {}).items()):
            raise lc.ERROR('P_PROOF', 'Identifiable mandatory project subjects cannot be omitted from assessment')
    if 'envelope_schema' in cell['baseline'] and sabsa_authoring._JSON_BLOCK.search(cell['record_schema']):
        extensions = []
        for raw in materials:
            try:
                candidate = json.loads(raw)
            except (ValueError, UnicodeError):
                continue
            if (isinstance(candidate, dict) and candidate.get('format') != baseline.FORMAT
                    and candidate.get('cell_id') == cell['cell_id']):
                extensions.append(candidate)
        if len(extensions) > 1:
            raise lc.ERROR('P_PROOF', 'Competing engagement-specific record envelopes')
        if extensions:
            try:
                sabsa_authoring.validate_record(cell, extensions[0])
            except ValueError as error:
                raise lc.ERROR('P_PROOF', str(error)) from error
        else:
            result['blocking'].append('Required engagement-specific record envelope is absent')
    for relation in result['relations']:
        identifier = relation['target_product']
        if identifier is None:
            continue
        target = state._baseline_deliveries.get(identifier)
        if target is None or not _target(target, relation):
            raise lc.ERROR('P_PROOF', 'Baseline relationship target must name an exact supplied artefact')
    if methodology is not None:
        import governed_framework
        upstream = (_upstream_risks(state, context_ref, scope, live)
                    if cell['framework'].get('upstream_targets') else {})
        try:
            result['framework'] = governed_framework.validate_answer(
                methodology, cell, result, materials, allowed, observed, records, upstream=upstream)
        except ValueError as error:
            raise lc.ERROR('P_PROOF', str(error)) from error
        result['blocking'].extend(result['framework']['blocking'])
    return result


def assess_output(state, subject, scope, live=True):
    """Report scoped delivery facts from the exact selected output closure.

    Args:
        state: Existing replayable governed state.
        subject: Exact output product reference under consideration.
        scope: Governed use scope of that output.
        live: Check current selections and applicability where needed.
    Returns:
        Independent dimensions and blocking deficiencies, or None for a
        historical contract. This is a private report and confers no authority.
    Raises:
        ProtocolError: An exact required reference is unavailable.
    """
    record = state.resolve(subject, 'product')
    assignment = state.resolve(record['assignment'], 'assignment')
    snapshot = _snapshot(state, assignment, live)
    if routing.SABSA_BASELINE_KEY not in snapshot['models']:
        return None
    cells, blockers, limitations, candidates = {}, [], [], []
    for point in state._closure(subject, scope):
        reference = point['ref']
        report = state._baseline_deliveries.get(reference['version_id'])
        if report is None or point['use_scope'] != scope:
            continue
        owner = state.resolve(reference, 'product')['owner']
        if owner['work_item'] != record['owner']['work_item']:
            continue
        if reference != subject and not state._governing_input(point, live):
            continue
        candidates.append((reference, report))
    reused = {item['equivalent']['product_version'] for _, report in candidates
              for item in report['artefacts'] if 'equivalent' in item}
    for reference, report in candidates:
        if reference != subject and reference['version_id'] in reused:
            continue
        coordinate = report['coordinate']
        if coordinate in cells:
            blockers.append(f'{coordinate}: competing current delivery assessments')
            continue
        cells[coordinate] = {'product': reference, 'assessment': lc._detach_json(report)}
        blockers.extend(f'{coordinate}: {item}' for item in report['blocking'])
        limitations.extend(f'{coordinate}/{item}' for item in report['material_limitations'])

    if record['product_kind'] in {'bundle', 'handoff', 'final_result'}:
        required = {coordinate for coordinate in baseline.COORDINATES
                    if int(coordinate[1]) <= record['owner']['layer']}
    elif record['product_kind'] == 'answer':
        required = {_coordinate(record['owner'])}
    else:
        required = set()
    blockers.extend(f'{coordinate}: missing current delivery assessment' for coordinate in sorted(required - cells.keys()))
    methodology = snapshot['authoring_contract'].get('methodology')
    framework_blockers = []
    if methodology is not None:
        import governed_framework
        framework_blockers = governed_framework.reconcile(cells, methodology['lock']['digest'])
        if record['owner']['layer'] == 6 and record['product_kind'] in {'bundle', 'final_result'}:
            result = cells.get('L6.why', {}).get('assessment', {}).get('framework', {})
            if result.get('assessment', {}).get('status') != 'complete':
                framework_blockers.append('Final integration requires a current complete risk reassessment')
        blockers.extend(framework_blockers)

    unresolved = []
    trace = {}
    stages = {cell['assessment']['stage'] for cell in cells.values()}
    if len(stages) > 1 and record['product_kind'] in {'bundle', 'handoff', 'final_result'}:
        blockers.append('Delivery assessments disagree about the engagement lifecycle stage')
    if len({(cell['assessment']['scope'], cell['assessment']['purpose']) for cell in cells.values()}) > 1:
        blockers.append('Delivery assessments disagree about the agreed scope or intended use')
    for coordinate, cell in cells.items():
        for relation in cell['assessment']['relations']:
            if relation['status'] == 'unresolved':
                unresolved.append(f"{coordinate}/{relation['id']}")
                continue
            target = cells.get(relation['target_cell'])
            if target is None:
                # A proposed forward reference can remain open during an
                # earlier stage. A final integration must disposition it.
                if record['owner']['layer'] < 6 and relation['target_product'] is None:
                    unresolved.append(f"{coordinate}/{relation['id']}")
                    continue
            target_identity = None
            if target is not None:
                if (_target(target['assessment'], relation) and (relation['target_product'] is None
                        or target['product']['version_id'] == relation['target_product'])):
                    target_identity = relation['target_artefact']
                elif relation['target_product'] is not None:
                    matches = [item['id'] for item in target['assessment']['artefacts'] if 'equivalent' in item
                               and item['equivalent']['product_version'] == relation['target_product']
                               and item['equivalent']['artefact_id'] == relation['target_artefact']]
                    if len(matches) == 1:
                        target_identity = matches[0]
            if target_identity is None:
                blockers.append(f"{coordinate}/{relation['id']}: relationship target is absent or stale")
            elif relation['type'] in baseline.TRACE_TYPES:
                trace.setdefault((coordinate, relation['from_artefact']), set()).add(
                    (relation['target_cell'], target_identity))
    def ancestors(key):
        visited, pending = set(), list(trace.get(key, ()))
        while pending:
            parent = pending.pop()
            if parent not in visited:
                visited.add(parent)
                pending.extend(trace.get(parent, ()))
        return visited

    forward_gaps, backward_gaps = [], []
    if record['owner']['layer'] == 6 and record['product_kind'] in {'bundle', 'final_result'}:
        artefacts = [(coordinate, item) for coordinate, cell in cells.items() for item in cell['assessment']['artefacts']]
        traced = {(coordinate, item['id']): ancestors((coordinate, item['id'])) for coordinate, item in artefacts}
        for coordinate, item in artefacts:
            key = coordinate, item['id']
            gap_ids = {gap['id'] for gap in cells[coordinate]['assessment']['gaps'] if gap['kind'] == 'traceability'
                       and gap['trace']['direction'] in {'backward', 'bidirectional'}}
            if key in traced[key]:
                blockers.append(f"{coordinate}/{item['id']}: circular business justification")
            if not coordinate.startswith('L1.') and not any(parent[0].startswith('L1.') for parent in traced[key]):
                backward_gaps.append(f"{coordinate}/{item['id']}")
                if not set(item['gaps']) & gap_ids:
                    blockers.append(f"{coordinate}/{item['id']}: justification has no contextual trace or explicit traceability gap")
            report = cells[coordinate]['assessment']
            if item['type'] not in report['required_types']:
                continue
            captured = json.loads(snapshot['authoring_contract']['cells'][coordinate])['cell']['baseline']['specification']
            for downstream in captured['relationships']['downstream']:
                target_cell = cells.get(downstream)
                if target_cell is None:
                    continue
                target_report = target_cell['assessment']
                relevant = set(item['subjects']) & {subject for row in target_report.get('assessments', [])
                    if row['applicability'] == 'applicable' for subject in row['subjects']}
                if not relevant:
                    continue
                realized = {subject for target in target_report['artefacts']
                            if key in traced[(downstream, target['id'])] for subject in target['subjects']}
                disposed = {subject for gap in report['gaps'] if gap['kind'] == 'traceability'
                            and gap['trace']['direction'] in {'forward', 'bidirectional'}
                            and downstream in gap['trace']['target_cells'] and item['type'] in gap['affected_types']
                            for subject in gap['subjects']}
                for missing in sorted(relevant - realized):
                    forward_gaps.append({'requirement': f"{coordinate}/{item['id']}", 'subject': missing, 'target_cell': downstream})
                    if missing not in disposed:
                        blockers.append(f"{coordinate}/{item['id']}: no downstream realization or disposition for {missing} in {downstream}")
        for stage, claim in (('implementation-verification', 'implementation-verification'), ('operational-assurance', 'operational-effectiveness')):
            if stage in stages and not any(item['claim'] == claim and item['observed_source_refs'] for _, item in artefacts):
                blockers.append(f'{stage} requires actual observed evidence for the claimed purpose')
    return {'profile_digest': snapshot['models'][routing.SABSA_BASELINE_KEY],
            **({'framework_blockers': framework_blockers} if methodology is not None else {}),
            'assessed_cells': cells, 'required_cells': sorted(required),
            'structural_validity': 'valid' if required <= cells.keys() else 'incomplete',
            'unresolved_relationships': unresolved, 'blocking': blockers,
            'forward_traceability_gaps': forward_gaps, 'backward_traceability_gaps': backward_gaps,
            'material_limitations': limitations, 'fitness_for_purpose': 'requires-independent-review'}


def require_framework_integration(state, subject, scope, live):
    """Verify final methodology closure at the independent integration review.

    Args:
        state: Existing replayable governed state.
        subject: Exact final-layer bundle being assessed.
        scope: Governed use scope for the assessment.
        live: Check current selections for live admission.
    Returns:
        None on consistent framework traces or historical baseline-only work.
    Raises:
        ProtocolError: A mandatory risk reassessment or trace is unresolved.
    """
    record = state.resolve(subject, 'product')
    assignment = state.resolve(record['assignment'], 'assignment')
    if 'methodology' not in _snapshot(state, assignment, live).get('authoring_contract', {}):
        return
    report = assess_output(state, subject, scope, live)
    if report['framework_blockers']:
        raise lc.ERROR('P_PROOF', 'Framework integration: ' + '; '.join(report['framework_blockers']))


def require_acceptance(state, subject, scope, decision, live):
    """Apply baseline eligibility in addition to the signed L0 decision guard.

    Args:
        state: Existing governed state.
        subject: Exact proposed accepted or released product.
        scope: Use scope of the human decision.
        decision: Existing exact acceptance or release payload.
        live: Current validation or historical replay.
    Returns:
        The private baseline assessment, if enrolled.
    Raises:
        ProtocolError: Blocking deficiency or missing material acknowledgement.
    """
    report = assess_output(state, subject, scope, live)
    if report is None:
        return None
    if report['blocking']:
        raise lc.ERROR('P_PROOF', 'SABSA baseline delivery: ' + '; '.join(report['blocking']))
    if decision['action'] == 'accept':
        # Acknowledgement is part of the existing signed reason and binds to
        # the same exact closure, including all gap content and restrictions.
        missing = [key for key in report['material_limitations'] if key not in decision['reason'].split()]
        if missing:
            raise lc.ERROR('P_PROOF', 'Acceptance reason must explicitly acknowledge material limitations: ' + ', '.join(missing))
    return report


def adoption_plan(state, subject, scope='default'):
    """Prepare private provenance and reassessment input for a new enrollment.

    Args:
        state: Existing immutable historical governed projection.
        subject: Exact previous product reference.
        scope: Previous product's governed use scope.
    Returns:
        Original exact references and permission history, selected current
        baseline version, and potential obligations requiring reassessment.
    Raises:
        ProtocolError: Historical subject or its exact recorded basis is unavailable.
    """
    state.resolve(subject, 'product')
    current = state.evaluate(subject, scope)
    old_assessments = {report['coordinate']: {'product': point['ref'],
                       'profile_digest': report['profile_digest']}
                       for point in state._closure(subject, scope)
                       if (report := state._baseline_deliveries.get(point['ref']['version_id'])) is not None}
    target = baseline.compile_baseline()
    obligations = {coordinate: {'potential_types': sorted(baseline._artefact_types(cell['baseline']['specification'])),
                                'prior_assessment': old_assessments.get(coordinate), 'revalidation_required': True}
                   for coordinate, cell in target['cells'].items()}
    prior = [{key: lc._detach_json(event[key]) for key in ('kind', 'decision_id', 'closure_hash', 'decision_ref') if key in event}
             for event in state.events if event['kind'] in {'accept', 'release'} and event['subject'] == subject
             and event['scope'] == scope]
    return {'format': 'jai.sabsa-baseline-adoption/1', 'previous': {'subject': subject, 'use_scope': scope,
                'journal_head': state.head, 'closure_hash': current['closure_hash'],
                'qualified': current['qualified'], 'accepted': current['accepted'],
                'release_eligible': current['release_eligible'], 'permission_history': prior},
            'target_profile_version': target['version'],
            'target_profile_digest': next(iter(target['cells'].values()))['baseline']['profile_digest'],
            'obligations': obligations, 'new_engagement_required': True,
            'authority_transferred': False}
