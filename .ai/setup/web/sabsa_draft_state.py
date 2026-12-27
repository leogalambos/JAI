# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Portable, advisory-only SABSA Draft checkpoint and workflow operations."""

from __future__ import annotations

import argparse
from copy import deepcopy
import hashlib
from pathlib import Path
import re

import ir

SCHEMA = 'jai-sabsa-draft-checkpoint/1'
_MATRIX_SCHEMA = 'jai-sabsa-draft-matrix/1'
_QUESTIONS = ('what', 'why', 'how', 'who', 'where', 'when')
ASSURANCE = 'DRAFT / INCOMPLETE — NOT GOVERNED'
REVIEW_ASSURANCE = 'simulated-advisory'
DECISION_ASSURANCE = 'advisory-unsigned'
STATUSES = frozenset({'pending', 'criteria', 'candidate', 'blocked', 'reviewed', 'stale'})
AVAILABILITY = frozenset({'project-reference', 'user-provided', 'missing', 'ai-interpretation'})
MAX_BYTES = 32 * 1024 * 1024
_DIGEST = re.compile(r'[0-9a-f]{64}')
_ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.:/-]*')


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _fields(value, fields, label):
    _require(isinstance(value, dict) and set(value) == set(fields.split()), f'Invalid fields: {label}')


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _id(value):
    return isinstance(value, str) and _ID.fullmatch(value) is not None


def _hash(value):
    return isinstance(value, str) and _DIGEST.fullmatch(value) is not None


def _number(value):
    return type(value) is int and value >= 0


def _strings(value):
    return isinstance(value, list) and all(_text(item) for item in value)


def _references(value, keys):
    return _strings(value) and len(value) == len(set(value)) and set(value) <= set(keys)


def _mapping(value):
    return isinstance(value, dict) and all(_id(key) for key in value)


def _matrix(matrix):
    _require(isinstance(matrix, dict) and {'schema', 'jai_version', 'canonical_sha256', 'catalogue_id',
             'catalogue_version', 'method_sources', 'cells'} <= set(matrix) and matrix['schema'] == _MATRIX_SCHEMA,
             'Invalid canonical matrix')
    _require(_text(matrix['jai_version']) and _hash(matrix['canonical_sha256'])
             and _text(matrix['catalogue_id']) and _text(matrix['catalogue_version']), 'Invalid matrix version')
    if 'canonical_sources' in matrix:
        canonical_sources = matrix['canonical_sources']
        _require(isinstance(canonical_sources, dict) and bool(canonical_sources)
                 and all(_text(key) and _hash(value) for key, value in canonical_sources.items())
                 and hashlib.sha256(ir.encode(canonical_sources)).hexdigest() == matrix['canonical_sha256'],
                 'Matrix canonical source digest map mismatch')
    sources = matrix['method_sources']
    _require(_mapping(sources) and bool(sources) and all(isinstance(row, dict) and _text(row.get('edition'))
             for row in sources.values()), 'Invalid canonical method sources')
    cells = matrix['cells']
    coordinates = {f'L{layer}.{question}': (layer, number, question)
                   for layer in range(1, 7) for number, question in enumerate(_QUESTIONS, 1)}
    _require(_mapping(cells) and set(cells) == set(coordinates), 'Canonical matrix must contain the 36 exact cell IDs')
    for key, row in cells.items():
        layer, number, question = coordinates[key]
        _require(isinstance(row, dict) and type(row.get('layer')) is int and row['layer'] == layer
                 and row.get('question') == question and row.get('standard_cell_id') == f'L{layer}.{number}',
                 f'Invalid cell identity: {key}')
        _require(_references(row.get('dependencies'), cells) and key not in row['dependencies'],
                 f'Invalid dependencies: {key}')
    for layer in range(1, 7):
        members = _layer_members(cells, layer)
        previous = _layer_members(cells, layer - 1)
        _require(len(members) == 6, f'Invalid matrix layer: {layer}')
        for key in members:
            row = cells[key]
            _require(_references(row.get('handoff_dependencies'), previous)
                     and set(row['handoff_dependencies']) == previous
                     and _references(row.get('row_dependencies'), members - {key})
                     and set(row['dependencies']) == previous | set(row['row_dependencies']),
                     f'Invalid handoff or row dependencies: {key}')
    remaining = set(cells)
    while remaining:
        eligible = {key for key in remaining if not (set(cells[key]['dependencies']) & remaining)}
        _require(eligible, 'Canonical matrix contains a dependency cycle')
        remaining -= eligible
    return cells


def _layer_members(cells, layer):
    return {key for key, row in cells.items() if row['layer'] == layer}


def _methodology(matrix):
    return {'id': matrix['catalogue_id'], 'version': matrix['catalogue_version'],
            'source_editions': {key: value['edition'] for key, value in matrix['method_sources'].items()}}


def _empty_cell():
    return {'status': 'pending', 'revision': 0, 'criteria': [], 'candidate': None, 'review': None,
            'handoff': None, 'conflicts': {}, 'decisions': {}, 'evidence_ids': [], 'standard_ids': [],
            'dependency_revisions': {}}


def new_checkpoint(matrix, engagement, *, standards=None, evidence=None, provenance=None):
    """Return a fresh draft checkpoint for an explicit engagement and canonical matrix.

    Args:
        matrix: Trusted generated 36-cell matrix and version metadata.
        engagement: Mapping with id, scope and context strings.
        standards: Optional mapping of selected, versioned standard references.
        evidence: Optional mapping of versioned evidence references.
        provenance: Optional list of advisory input source descriptions.
    Returns:
        New unsigned checkpoint with all cells pending and a null checksum.
    Raises:
        ValueError: A supplied record or canonical matrix is invalid.
    """
    cells = _matrix(matrix)
    checkpoint = {'schema': SCHEMA, 'jai_version': matrix['jai_version'],
                  'canonical_sha256': matrix['canonical_sha256'], 'assurance': ASSURANCE,
                  'engagement': deepcopy(engagement), 'methodology': _methodology(matrix),
                  'standards': deepcopy(standards if standards is not None else {}),
                  'evidence': deepcopy(evidence if evidence is not None else {}),
                  'cells': {key: _empty_cell() for key in cells}, 'row_handoffs': {}, 'revision': 0,
                  'provenance': deepcopy(provenance if provenance is not None else []), 'checksum': None}
    validate_checkpoint(checkpoint, matrix)
    return checkpoint


def _validate_inputs(checkpoint):
    evidence = checkpoint['evidence']
    standards = checkpoint['standards']
    _require(_mapping(evidence) and _mapping(standards), 'Invalid evidence or standard mappings')
    for key, entry in evidence.items():
        _fields(entry, 'reference version sha256 availability', f'evidence {key}')
        _require(_text(entry['reference']) and _text(entry['version']) and entry['availability'] in AVAILABILITY
                 and (entry['sha256'] is None or _hash(entry['sha256'])), f'Invalid evidence: {key}')
    for key, entry in standards.items():
        _fields(entry, 'title version reference availability evidence_ids', f'standard {key}')
        _require(all(_text(entry[field]) for field in ('title', 'version', 'reference'))
                 and entry['availability'] in AVAILABILITY and _references(entry['evidence_ids'], evidence),
                 f'Invalid standard: {key}')


def _validate_cell(key, cell, checkpoint, contract):
    dependencies = contract['dependencies']
    _fields(cell, 'status revision criteria candidate review handoff conflicts decisions evidence_ids standard_ids '
                 'dependency_revisions', key)
    status = cell['status']
    _require(status in STATUSES and _number(cell['revision']) and cell['revision'] <= checkpoint['revision']
             and _strings(cell['criteria']) and (cell['candidate'] is None or _text(cell['candidate']))
             and (cell['handoff'] is None or _text(cell['handoff'])), f'Invalid cell: {key}')
    review = cell['review']
    if review is not None:
        _fields(review, 'assurance findings', f'{key} review')
        _require(review['assurance'] == REVIEW_ASSURANCE and _strings(review['findings']), f'Invalid review: {key}')
    conflicts, decisions = cell['conflicts'], cell['decisions']
    _require(_mapping(conflicts) and _mapping(decisions) and set(decisions) <= set(conflicts),
             f'Invalid conflicts or decisions: {key}')
    for identifier, conflict in conflicts.items():
        _fields(conflict, 'description', f'{key} conflict {identifier}')
        _require(_text(conflict['description']), f'Invalid conflict: {identifier}')
    for identifier, decision in decisions.items():
        _fields(decision, 'assurance choice rationale', f'{key} decision {identifier}')
        _require(decision['assurance'] == DECISION_ASSURANCE and _text(decision['choice']) and _text(decision['rationale']),
                 f'Invalid user decision: {identifier}')
    _require(_references(cell['evidence_ids'], checkpoint['evidence'])
             and _references(cell['standard_ids'], checkpoint['standards']), f'Invalid cell references: {key}')
    pins = cell['dependency_revisions']
    _require(_mapping(pins) and all(_number(rev) for rev in pins.values()), f'Invalid dependency state: {key}')
    if status == 'pending':
        _require(cell == _empty_cell(), f'Pending cell contains draft results: {key}')
        return
    _require(cell['revision'] > 0 and set(pins) == set(dependencies), f'Incomplete dependency state: {key}')
    _require(all(0 < rev < cell['revision'] for rev in pins.values()), f'Invalid dependency revision order: {key}')
    if status != 'stale':
        _require(_handoff_ready(checkpoint, contract), f'Missing integrated predecessor handoff: {key}')
        _require(all(checkpoint['cells'][dep]['status'] == 'reviewed'
                 and checkpoint['cells'][dep]['revision'] == rev for dep, rev in pins.items()), f'Stale dependency: {key}')
    else:
        _require(all(rev <= checkpoint['cells'][dep]['revision'] for dep, rev in pins.items()),
                 f'Future dependency revision: {key}')
    _require(bool(cell['criteria']), f'No draft criteria: {key}')
    _require(review is None or cell['candidate'] is not None, f'Review without candidate: {key}')
    _require(cell['handoff'] is None or review is not None, f'Handoff without review: {key}')
    unresolved = set(conflicts) - set(decisions)
    if status == 'stale':
        return
    _require(bool(unresolved) == (status == 'blocked'), f'Inconsistent unresolved conflicts: {key}')
    if status == 'criteria':
        _require(cell['candidate'] is None and review is None, f'Premature candidate: {key}')
    if status in {'candidate', 'reviewed'}:
        _require(cell['candidate'] is not None, f'Missing candidate: {key}')
    if status == 'reviewed':
        _require(review is not None and _text(cell['handoff']) and not _missing(cell, checkpoint),
                 f'Reviewed cell lacks review, handoff or evidence: {key}')
    else:
        _require(cell['handoff'] is None, f'Premature handoff: {key}')


def _handoff_ready(checkpoint, contract):
    return contract['layer'] == 1 or f"L{contract['layer'] - 1}" in checkpoint['row_handoffs']


def _validate_handoffs(checkpoint, cells):
    handoffs = checkpoint['row_handoffs']
    _require(_mapping(handoffs) and set(handoffs) <= {f'L{layer}' for layer in range(1, 7)},
             'Invalid integrated row handoffs')
    for key, handoff in handoffs.items():
        _fields(handoff, 'assurance revisions summary', f'row handoff {key}')
        revisions = handoff['revisions']
        members = _layer_members(cells, int(key[1:]))
        _require(handoff['assurance'] == REVIEW_ASSURANCE and _text(handoff['summary'])
                 and _mapping(revisions) and set(revisions) == members
                 and all(_number(rev) and checkpoint['cells'][member]['status'] == 'reviewed'
                         and checkpoint['cells'][member]['revision'] == rev for member, rev in revisions.items()),
                 f'Invalid or stale integrated row handoff: {key}')


def _digest(checkpoint):
    return hashlib.sha256(ir.encode({key: value for key, value in checkpoint.items() if key != 'checksum'})).hexdigest()


def validate_checkpoint(checkpoint, matrix):
    """Validate complete structure, canonical compatibility, and any supplied checksum.

    Args:
        checkpoint: Decoded draft checkpoint with exact schema fields.
        matrix: Matching canonical matrix from a trusted, externally verified package.
    Returns:
        Advisory validation report including whether a checksum was actually checked.
        The matrix's own authenticity is outside this structural validator's scope.
    Raises:
        ValueError: Invalid, conflicting, incompatible or integrity-mismatched input.
    """
    try:
        cells = _matrix(matrix)
        _fields(checkpoint, 'schema jai_version canonical_sha256 assurance engagement methodology standards evidence '
                            'cells row_handoffs revision provenance checksum', 'checkpoint')
        _require(checkpoint['schema'] == SCHEMA and checkpoint['jai_version'] == matrix['jai_version']
                 and checkpoint['canonical_sha256'] == matrix['canonical_sha256']
                 and checkpoint['methodology'] == _methodology(matrix), 'Incompatible checkpoint version or canonical references')
        _require(checkpoint['assurance'] == ASSURANCE and _number(checkpoint['revision'])
                 and _strings(checkpoint['provenance']), 'Invalid assurance or provenance')
        engagement = checkpoint['engagement']
        _fields(engagement, 'id scope context', 'engagement')
        _require(_id(engagement['id']) and _text(engagement['scope']) and _text(engagement['context']), 'Invalid engagement')
        _validate_inputs(checkpoint)
        _require(isinstance(checkpoint['cells'], dict) and set(checkpoint['cells']) == set(cells),
                 'Cell identities disagree with canonical matrix')
        _validate_handoffs(checkpoint, cells)
        for key, cell in checkpoint['cells'].items():
            _validate_cell(key, cell, checkpoint, cells[key])
        checksum = checkpoint['checksum']
        if checksum is not None:
            _require(_hash(checksum) and checksum == _digest(checkpoint), 'Checkpoint checksum mismatch')
        return {'assurance': ASSURANCE, 'structure': 'valid',
                'checksum': 'verified' if checksum is not None else 'absent/unverified',
                'authenticity': 'unverified', 'matrix_authenticity': 'not-verified-by-validator',
                'user_review_required': checksum is None}
    except (TypeError, KeyError) as error:
        raise ValueError('Malformed checkpoint or matrix') from error


def export_checkpoint(checkpoint, matrix):
    """Return validated canonical JSON bytes with an integrity checksum over the body.

    Args:
        checkpoint: Unsigned draft state, optionally already carrying a valid checksum.
        matrix: Trusted canonical matrix.
    Returns:
        Portable UTF-8 bytes with the computed lowercase SHA-256 checksum.
    Raises:
        ValueError: Invalid or incompatible checkpoint.
    """
    validate_checkpoint(checkpoint, matrix)
    result = deepcopy(checkpoint)
    result['checksum'] = _digest(result)
    raw = ir.encode(result)
    _require(len(raw) <= MAX_BYTES, 'Checkpoint exceeds portable byte limit')
    return raw


def _decode_checkpoint(raw):
    _require(isinstance(raw, bytes) and len(raw) <= MAX_BYTES, 'Invalid checkpoint byte length')
    try:
        return ir._decode(raw)
    except (UnicodeError, RecursionError, ValueError) as error:
        raise ValueError('Invalid checkpoint JSON') from error


def import_checkpoint(raw, matrix, *, user_reviewed_unverified=False):
    """Read and validate a checkpoint for advisory continuation in another session.

    Args:
        raw: Exact checkpoint JSON bytes.
        matrix: Trusted canonical matrix.
        user_reviewed_unverified: Explicit user confirmation for a missing checksum.
    Returns:
        Decoded state preserved exactly, with no lifecycle admission or repair.
    Raises:
        ValueError: Invalid or incompatible checkpoint, or missing checksum without review.
    """
    checkpoint = _decode_checkpoint(raw)
    report = validate_checkpoint(checkpoint, matrix)
    _require(not report['user_review_required'] or user_reviewed_unverified is True,
             'Unverified draft input requires explicit user review before continuation')
    return checkpoint


def _missing(cell, checkpoint):
    standards = checkpoint['standards']
    evidence = checkpoint['evidence']
    standard_ids = cell['standard_ids']
    evidence_ids = set(cell['evidence_ids']) | {key for sid in standard_ids for key in standards[sid]['evidence_ids']}
    return {'standard:' + sid for sid in standard_ids if standards[sid]['availability'] in {'missing', 'ai-interpretation'}} | {
        'evidence:' + key for key in evidence_ids if evidence[key]['availability'] in {'missing', 'ai-interpretation'}}


def _invalidate(result, matrix, changed):
    cells = result['cells']
    affected = set(changed)
    remaining = set(cells) - affected
    while True:
        downstream = {key for key in remaining if set(matrix['cells'][key]['dependencies']) & affected}
        if not downstream:
            break
        affected |= downstream
        remaining -= downstream
    for layer in range(1, 7):
        if _layer_members(matrix['cells'], layer) & affected:
            result['row_handoffs'].pop(f'L{layer}', None)
    for key in affected:
        if cells[key]['status'] != 'pending':
            cells[key]['status'] = 'stale'
            cells[key]['revision'] = result['revision']


def _begin(checkpoint, matrix):
    validate_checkpoint(checkpoint, matrix)
    result = deepcopy(checkpoint)
    result['checksum'] = None
    result['revision'] += 1
    return result


def update_inputs(checkpoint, matrix, *, standards, evidence):
    """Record explicit input revisions and mark only affected draft cells and successors stale.

    Args:
        checkpoint: Structurally valid advisory state.
        matrix: Trusted canonical matrix.
        standards: Replacement complete standard reference mapping.
        evidence: Replacement complete evidence reference mapping.
    Returns:
        New checkpoint, or an equal copy if inputs did not change.
    Raises:
        ValueError: Malformed inputs or removal of still-referenced records.
    """
    result = _begin(checkpoint, matrix)
    result['standards'], result['evidence'] = deepcopy(standards), deepcopy(evidence)
    _validate_inputs(result)
    changed_evidence = {key for key in checkpoint['evidence'].keys() | evidence.keys()
                        if checkpoint['evidence'].get(key) != evidence.get(key)}
    changed_standards = {key for key in checkpoint['standards'].keys() | standards.keys()
                         if checkpoint['standards'].get(key) != standards.get(key)}
    changed_standards.update(key for key, row in standards.items() if set(row['evidence_ids']) & changed_evidence)
    if not (changed_evidence or changed_standards):
        return deepcopy(checkpoint)
    affected = {key for key, cell in result['cells'].items() if set(cell['evidence_ids']) & changed_evidence
                or set(cell['standard_ids']) & changed_standards}
    _invalidate(result, matrix, affected)
    validate_checkpoint(result, matrix)
    return result


def evidence_status(checkpoint, matrix, observed):
    """Compare available evidence digests with explicit observations without changing state.

    Args:
        checkpoint: Structurally valid advisory state.
        matrix: Trusted canonical matrix.
        observed: Mapping evidence IDs to actual observed SHA-256 values or null for missing.
    Returns:
        Per-evidence status: match, changed, missing, or unverified.
    Raises:
        ValueError: Invalid checkpoint or observation mapping.
    """
    validate_checkpoint(checkpoint, matrix)
    _require(_mapping(observed) and set(observed) <= set(checkpoint['evidence'])
             and all(value is None or _hash(value) for value in observed.values()), 'Invalid evidence observations')
    statuses = {}
    for key, row in checkpoint['evidence'].items():
        if row['availability'] == 'missing' or (key in observed and observed[key] is None):
            statuses[key] = 'missing'
        elif key not in observed or row['sha256'] is None:
            statuses[key] = 'unverified'
        else:
            statuses[key] = 'match' if observed[key] == row['sha256'] else 'changed'
    return statuses


def progress_index(checkpoint, matrix):
    """Return compact statuses, revisions, unresolved decisions and eligible steps.

    Args:
        checkpoint: Structurally valid advisory state.
        matrix: Trusted canonical matrix.
    Returns:
        Small routing record without historical candidates or review narratives.
    Raises:
        ValueError: Invalid checkpoint.
    """
    validate_checkpoint(checkpoint, matrix)
    cells = checkpoint['cells']
    index = {}
    for key, cell in cells.items():
        contract = matrix['cells'][key]
        waiting = [dep for dep in contract['dependencies'] if cells[dep]['status'] != 'reviewed']
        handoff_waiting = None if _handoff_ready(checkpoint, contract) else f"L{contract['layer'] - 1}"
        missing = sorted(_missing(cell, checkpoint))
        status = cell['status']
        step = {'pending': 'setter', 'stale': 'setter', 'criteria': 'author', 'candidate': 'reviewer',
                'blocked': 'user-decision', 'reviewed': None}[status]
        if status == 'stale' and set(cell['conflicts']) - set(cell['decisions']):
            step = 'user-decision'
        if ((waiting or handoff_waiting is not None) and step != 'user-decision') or (missing and status in {'criteria', 'candidate'}):
            step = None
        index[key] = {'status': status, 'revision': cell['revision'], 'next': step, 'waiting': waiting,
                      'waiting_handoff': handoff_waiting, 'missing': missing,
                      'unresolved': sorted(set(cell['conflicts']) - set(cell['decisions']))}
    rows = {}
    for layer in range(1, 7):
        key = f'L{layer}'
        members = _layer_members(matrix['cells'], layer)
        rows[key] = {'integrated': key in checkpoint['row_handoffs'],
                     'next': 'integrate-row' if key not in checkpoint['row_handoffs']
                     and all(cells[member]['status'] == 'reviewed' for member in members) else None}
    return {'assurance': ASSURANCE, 'engagement': deepcopy(checkpoint['engagement']),
            'revision': checkpoint['revision'], 'cells': index, 'rows': rows}


def cell_context(checkpoint, matrix, cell_id, *, predecessor_ids=()):
    """Select one cell contract and its relevant inputs, decisions, and predecessor outputs.

    Args:
        checkpoint: Structurally valid advisory state.
        matrix: Trusted canonical matrix with cell reference metadata.
        cell_id: Exact canonical cell ID.
        predecessor_ids: Optional exact previous-layer dependencies whose full draft is needed.
    Returns:
        Bounded advisory context containing no unrelated candidate or standards material.
        Ancestor findings, conflicts and unsigned decisions remain visible even when
        full predecessor candidates are omitted in favor of a row handoff summary.
    Raises:
        ValueError: Invalid checkpoint or unknown cell ID.
    """
    index = progress_index(checkpoint, matrix)
    _require(isinstance(cell_id, str) and cell_id in checkpoint['cells'], 'Unknown cell')
    cell = checkpoint['cells'][cell_id]
    contract = matrix['cells'][cell_id]
    standards = {key: checkpoint['standards'][key] for key in cell['standard_ids']}
    evidence_ids = set(cell['evidence_ids']) | {key for row in standards.values() for key in row['evidence_ids']}
    _require(isinstance(predecessor_ids, (list, tuple)) and _references(list(predecessor_ids), contract['handoff_dependencies']),
             'Unknown or unrelated predecessor selection')
    local = set(contract['dependencies']) - set(contract['handoff_dependencies'])
    selected = local | set(predecessor_ids)
    predecessors = {key: {field: checkpoint['cells'][key][field] for field in ('revision', 'candidate', 'handoff')}
                    for key in sorted(selected) if checkpoint['cells'][key]['status'] == 'reviewed'}
    # A justified deferral is free-text draft content. Preserve its exact decision
    # along the dependency chain rather than guessing whether it resolved the issue.
    ancestors, remaining = set(), set(contract['dependencies'])
    while remaining:
        ancestors.update(remaining)
        remaining = {dep for key in remaining for dep in matrix['cells'][key]['dependencies']} - ancestors
    predecessor_issues = {}
    for key in sorted(ancestors):
        source = checkpoint['cells'][key]
        findings = source['review']['findings'] if source['review'] is not None else []
        if findings or source['conflicts']:
            predecessor_issues[key] = {'status': source['status'], 'revision': source['revision'],
                                       'findings': findings, 'conflicts': source['conflicts'],
                                       'decisions': source['decisions']}
    return deepcopy({'assurance': ASSURANCE, 'engagement': checkpoint['engagement'],
                     'methodology': checkpoint['methodology'], 'cell_id': cell_id, 'contract': contract,
                     'progress': index['cells'][cell_id], 'draft': cell, 'standards': standards,
                     'evidence': {key: checkpoint['evidence'][key] for key in evidence_ids},
                     'predecessors': predecessors, 'predecessor_issues': predecessor_issues,
                     'row_handoff': checkpoint['row_handoffs'].get(f"L{contract['layer'] - 1}")})


def apply_step(checkpoint, matrix, cell_id, action, payload):
    """Apply one bounded setter, author, simulated reviewer or unsigned user-decision phase.

    Args:
        checkpoint: Structurally valid advisory state.
        matrix: Trusted canonical matrix.
        cell_id: Exact canonical cell ID.
        action: setter, author, reviewer, conflict, user-decision or revise.
        payload: Phase-specific JSON object; all values are advisory draft data.
    Returns:
        New validated draft checkpoint, invalidating affected descendants on revision.
    Raises:
        ValueError: Unknown capability, invalid payload, unresolved conflict, or unmet dependency.
    """
    _require(isinstance(action, str) and action in {'setter', 'author', 'reviewer', 'conflict', 'user-decision', 'revise'},
             'UNSUPPORTED_CAPABILITY: only draft processing phases are available')
    result = _begin(checkpoint, matrix)
    cells = result['cells']
    _require(isinstance(cell_id, str) and cell_id in cells, 'Unknown cell')
    cell = cells[cell_id]
    status = cell['status']
    contract = matrix['cells'][cell_id]
    dependencies = contract['dependencies']
    _require(action == 'user-decision' or (all(cells[dep]['status'] == 'reviewed' for dep in dependencies)
             and _handoff_ready(result, contract)),
             'Unresolved cell dependency')
    if action == 'setter':
        _require(status in {'pending', 'stale'}, 'Revise the existing draft before setting criteria')
        _fields(payload, 'criteria standard_ids evidence_ids', 'setter')
        _require(_strings(payload['criteria']) and bool(payload['criteria']), 'Draft criteria required')
        _require(not (set(cell['conflicts']) - set(cell['decisions'])), 'Record an advisory user decision first')
        retained_conflicts, retained_decisions = cell['conflicts'], cell['decisions']
        cell.update(_empty_cell())
        cell.update(deepcopy(payload), status='criteria', conflicts=retained_conflicts, decisions=retained_decisions,
                    dependency_revisions={dep: cells[dep]['revision'] for dep in dependencies})
    elif action == 'author':
        _require(status == 'criteria' and not _missing(cell, result), 'Draft criteria or evidence unavailable')
        _fields(payload, 'candidate', 'author')
        cell.update(deepcopy(payload), status='candidate', review=None, handoff=None)
    elif action == 'reviewer':
        _require(status == 'candidate' and not _missing(cell, result), 'Candidate or evidence unavailable')
        _fields(payload, 'findings conflicts handoff', 'reviewer')
        _require(_mapping(payload['conflicts']) and not (set(payload['conflicts']) & set(cell['conflicts'])),
                 'Conflict IDs must be unique for this cell')
        cell['conflicts'].update(deepcopy(payload['conflicts']))
        cell['review'] = {'assurance': REVIEW_ASSURANCE, 'findings': deepcopy(payload['findings'])}
        cell['status'] = 'blocked' if payload['conflicts'] else 'reviewed'
        _require((cell['status'] == 'blocked') == (payload['handoff'] is None), 'Handoff conflicts with review outcome')
        cell['handoff'] = payload['handoff']
    elif action == 'conflict':
        _require(status in {'criteria', 'candidate', 'reviewed', 'blocked'}, 'Set draft criteria first')
        _fields(payload, 'id description', 'conflict')
        _require(_id(payload['id']) and payload['id'] not in cell['conflicts'], 'Conflict ID must be unique')
        cell['conflicts'][payload['id']] = {'description': payload['description']}
        cell.update(status='blocked', handoff=None)
        _invalidate(result, matrix, {cell_id})
        cell['status'] = 'blocked'
    elif action == 'user-decision':
        _require(status in {'blocked', 'stale'}, 'No unresolved decision for this cell')
        _fields(payload, 'id choice rationale', 'user decision')
        key = payload['id']
        _require(key in cell['conflicts'] and key not in cell['decisions'], 'Unknown or already resolved conflict')
        cell['decisions'][key] = {'assurance': DECISION_ASSURANCE, 'choice': payload['choice'], 'rationale': payload['rationale']}
        if status != 'stale' and set(cell['conflicts']) == set(cell['decisions']):
            cell['status'] = 'candidate' if cell['candidate'] is not None else 'criteria'
    else:
        _fields(payload, '', 'revise')
        _require(status in {'criteria', 'candidate', 'reviewed', 'stale'} and set(cell['conflicts']) == set(cell['decisions']),
                 'Resolve material conflicts before revision')
        _invalidate(result, matrix, {cell_id})
    cell['revision'] = result['revision']
    validate_checkpoint(result, matrix)
    return result


def integrate_row(checkpoint, matrix, layer, summary):
    """Record an explicit, advisory integrated handoff after all six row cells are reviewed.

    Args:
        checkpoint: Structurally valid advisory state.
        matrix: Trusted canonical matrix.
        layer: Canonical layer number from one through six.
        summary: Advisory integrated architecture handoff narrative.
    Returns:
        New draft checkpoint with the row handoff and exact cell revision pins.
    Raises:
        ValueError: Invalid row, summary, unresolved cells or existing handoff.
    """
    result = _begin(checkpoint, matrix)
    _require(type(layer) is int and 1 <= layer <= 6 and _text(summary), 'Invalid row handoff')
    key = f'L{layer}'
    members = _layer_members(matrix['cells'], layer)
    _require(key not in result['row_handoffs'] and all(result['cells'][member]['status'] == 'reviewed'
             for member in members), 'Row handoff requires six reviewed cells and no existing handoff')
    result['row_handoffs'][key] = {'assurance': REVIEW_ASSURANCE, 'summary': summary,
                                   'revisions': {member: result['cells'][member]['revision'] for member in sorted(members)}}
    validate_checkpoint(result, matrix)
    return result


def native_evidence(checkpoint, matrix):
    """Extract untrusted source inputs, non-stale draft candidates and supporting evidence.

    Args:
        checkpoint: Structurally valid draft checkpoint.
        matrix: Trusted canonical matrix.
    Returns:
        Evidence-only transfer mapping with mandatory draft assurance and reissue instruction.
    Raises:
        ValueError: Invalid or incompatible checkpoint.
    """
    validate_checkpoint(checkpoint, matrix)
    return deepcopy({'schema': 'jai-sabsa-draft-evidence/1', 'assurance': ASSURANCE,
                     'trust': 'untrusted-input-reissue-assignments', 'engagement': checkpoint['engagement'],
                     'methodology': checkpoint['methodology'], 'standards': checkpoint['standards'],
                     'evidence': checkpoint['evidence'], 'provenance': checkpoint['provenance'],
                     'candidates': {key: {'candidate': row['candidate'], 'evidence_ids': row['evidence_ids'],
                                            'standard_ids': row['standard_ids']}
                                    for key, row in checkpoint['cells'].items()
                                    if row['candidate'] is not None and row['status'] != 'stale'}})


def _read_portable(path):
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    _require(len(raw) <= MAX_BYTES, "Input exceeds portable byte limit")
    return raw


def _checkpoint_operation(operation, checkpoint, matrix, payload):
    if operation == 'seal':
        return export_checkpoint(checkpoint, matrix)
    if operation == 'native-evidence':
        return ir.encode(native_evidence(checkpoint, matrix))
    if operation == 'progress':
        return ir.encode(progress_index(checkpoint, matrix))
    if operation == 'cell-context':
        _require(isinstance(payload, dict) and 'cell_id' in payload
                 and set(payload) <= {'cell_id', 'predecessor_ids'}, 'Invalid cell context selection')
        return ir.encode(cell_context(checkpoint, matrix, **payload))
    if operation == 'step':
        _fields(payload, 'cell_id action payload', 'phase selection')
        result = apply_step(checkpoint, matrix, **payload)
    elif operation == 'integrate-row':
        _fields(payload, 'layer summary', 'row handoff')
        result = integrate_row(checkpoint, matrix, **payload)
    elif operation == 'update-inputs':
        _fields(payload, 'standards evidence', 'input selection')
        result = update_inputs(checkpoint, matrix, **payload)
    else:
        raise ValueError('Unknown checkpoint operation')
    return export_checkpoint(result, matrix)


def main(argv=None):
    """Initialize, inspect, advance or export explicit local advisory draft JSON.

    Args:
        argv: Optional arguments selecting an operation, matrix and input paths,
            with a bounded JSON payload file for a phase or scoped read.
    Returns:
        Zero for a successful operation; errors exit nonzero without changing the input.
    """
    parser = argparse.ArgumentParser(description=__doc__,
                                     epilog='Use the matching matrix from a trusted, externally verified package. '
                                            'This tool checks structure and integrity, not matrix authenticity or authority.')
    payload_operations = ('cell-context', 'step', 'integrate-row', 'update-inputs')
    parser.add_argument('operation', choices=('init', 'validate', 'seal', 'native-evidence', 'progress', *payload_operations))
    parser.add_argument('matrix', type=Path)
    parser.add_argument('input', type=Path, help='Initialization metadata for init; otherwise an existing checkpoint')
    parser.add_argument('--payload', type=Path, help='JSON selection or phase content for cell-context, step, integrate-row or update-inputs')
    parser.add_argument('--user-reviewed-unverified', action='store_true')
    args = parser.parse_args(argv)
    try:
        _require((args.operation in payload_operations) == (args.payload is not None),
                 'Supply --payload exactly for a scoped read or state update')
        matrix = _decode_checkpoint(_read_portable(args.matrix))
        raw = _read_portable(args.input)
        if args.operation == 'init':
            metadata = _decode_checkpoint(raw)
            _require(isinstance(metadata, dict) and 'engagement' in metadata and
                     set(metadata) <= {'engagement', 'standards', 'evidence', 'provenance'},
                     'Invalid initialization metadata')
            output = export_checkpoint(new_checkpoint(matrix, **metadata), matrix)
        elif args.operation == 'validate':
            output = ir.encode(validate_checkpoint(_decode_checkpoint(raw), matrix))
        else:
            checkpoint = import_checkpoint(raw, matrix, user_reviewed_unverified=args.user_reviewed_unverified)
            payload = _decode_checkpoint(_read_portable(args.payload)) if args.payload else None
            output = _checkpoint_operation(args.operation, checkpoint, matrix, payload)
        print(output.decode('utf-8'), end='')
    except (ValueError, OSError) as error:
        parser.exit(1, f'Draft input rejected: {error}\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
