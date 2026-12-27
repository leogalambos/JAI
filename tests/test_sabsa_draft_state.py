# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Offline portable SABSA Draft workflow and checkpoint contract tests."""

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import pytest
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / '.ai/setup/web'
sys.path.insert(0, str(WEB))
import ir
import sabsa_draft_state as draft


@pytest.fixture
def matrix():
    # Use synthetic IDs and dependencies to isolate generic state mechanics.
    questions = ('what', 'why', 'how', 'who', 'where', 'when')
    cells = {}
    for layer in range(1, 7):
        previous = [f'L{layer - 1}.{question}' for question in questions] if layer > 1 else []
        for number, question in enumerate(questions, 1):
            cells[f'L{layer}.{question}'] = {'layer': layer, 'question': question, 'standard_cell_id': f'L{layer}.{number}',
                'handoff_dependencies': previous, 'row_dependencies': [],
                'dependencies': list(previous), 'reference': f'{layer}-{question}.md'}
    cells['L1.how']['dependencies'] = ['L1.why']
    cells['L1.how']['row_dependencies'] = ['L1.why']
    source_map = {'synthetic-source': 'a' * 64}
    return {'schema': 'jai-sabsa-draft-matrix/1', 'jai_version': (ROOT / 'VERSION').read_text().strip(),
            'canonical_sha256': hashlib.sha256(ir.encode(source_map)).hexdigest(), 'canonical_sources': source_map,
            'catalogue_id': 'synthetic', 'catalogue_version': '1', 'method_sources': {'S1': {'edition': 'synthetic/1'}},
            'cells': cells}


@pytest.fixture
def checkpoint(matrix):
    return draft.new_checkpoint(matrix, {'id': 'engagement-1', 'scope': 'Payment service', 'context': 'Retail banking'},
                                standards={'std': {'title': 'Synthetic standard', 'version': '2', 'reference': 'std-v2',
                                                   'availability': 'user-provided', 'evidence_ids': ['doc']}},
                                evidence={'doc': {'reference': 'source.txt', 'version': '1', 'sha256': 'd' * 64,
                                                  'availability': 'user-provided'}}, provenance=['Operator input v1'])


def setter(state, matrix, key, *, standard_ids=(), evidence_ids=()):
    return draft.apply_step(state, matrix, key, 'setter', {'criteria': ['Trace the business rationale'],
                                                            'standard_ids': list(standard_ids), 'evidence_ids': list(evidence_ids)})


def author(state, matrix, key):
    return draft.apply_step(state, matrix, key, 'author', {'candidate': f'Synthetic output for {key}'})


def reviewer(state, matrix, key, *, conflict=False):
    return draft.apply_step(state, matrix, key, 'reviewer', {'findings': ['Check traceability'],
                                                              'conflicts': {'conflict-1': {'description': 'Conflicting requirements'}} if conflict else {},
                                                              'handoff': None if conflict else f'Handoff for {key}'})


def process(state, matrix, key, *, standard_ids=(), evidence_ids=()):
    return reviewer(author(setter(state, matrix, key, standard_ids=standard_ids, evidence_ids=evidence_ids), matrix, key), matrix, key)


def test_all_cells_initialized(checkpoint, matrix):
    assert len(checkpoint['cells']) == 36
    assert set(checkpoint['cells']) == set(matrix['cells'])
    assert all(row['status'] == 'pending' for row in checkpoint['cells'].values())
    assert checkpoint['assurance'] == draft.ASSURANCE
    assert checkpoint['methodology']['source_editions'] == {'S1': 'synthetic/1'}
    schema = json.loads((WEB / 'sabsa-draft-checkpoint.schema.json').read_bytes())
    Draft202012Validator(schema).validate(checkpoint)


def test_dependency_and_parallel_eligibility(checkpoint, matrix):
    index = draft.progress_index(checkpoint, matrix)
    assert index['cells']['L1.why']['next'] == 'setter'
    assert index['cells']['L1.who']['next'] == 'setter'
    assert index['cells']['L1.how']['waiting'] == ['L1.why']
    with pytest.raises(ValueError, match='dependency'):
        setter(checkpoint, matrix, 'L1.how')
    checkpoint = process(checkpoint, matrix, 'L1.why')
    assert draft.progress_index(checkpoint, matrix)['cells']['L1.how']['next'] == 'setter'


def test_multi_cell_conflict_and_restart(checkpoint, matrix):
    first = process(checkpoint, matrix, 'L1.why', standard_ids=['std'])
    state = reviewer(author(setter(first, matrix, 'L1.how'), matrix, 'L1.how'), matrix, 'L1.how', conflict=True)
    assert state['cells']['L1.how']['status'] == 'blocked'
    assert draft.progress_index(state, matrix)['cells']['L1.how']['next'] == 'user-decision'
    with pytest.raises(ValueError, match='Candidate'):
        reviewer(state, matrix, 'L1.how')
    with pytest.raises(ValueError, match='dependency'):
        setter(state, matrix, 'L2.what')
    saved = draft.export_checkpoint(state, matrix)
    restarted = draft.import_checkpoint(saved, deepcopy(matrix))
    assert draft.export_checkpoint(restarted, matrix) == saved
    assert restarted['cells']['L1.why'] == first['cells']['L1.why']
    restarted = draft.apply_step(restarted, matrix, 'L1.how', 'user-decision',
                                 {'id': 'conflict-1', 'choice': 'Retain business constraints', 'rationale': 'Scope priority'})
    assert restarted['cells']['L1.how']['decisions']['conflict-1']['assurance'] == draft.DECISION_ASSURANCE
    restarted = reviewer(restarted, matrix, 'L1.how')
    for key in ('L1.what', 'L1.who', 'L1.where', 'L1.when'):
        restarted = process(restarted, matrix, key)
    assert draft.progress_index(restarted, matrix)['rows']['L1']['next'] == 'integrate-row'
    assert draft.progress_index(restarted, matrix)['cells']['L2.what']['waiting_handoff'] == 'L1'
    with pytest.raises(ValueError, match='dependency'):
        setter(restarted, matrix, 'L2.what')
    restarted = draft.integrate_row(restarted, matrix, 1, 'Integrated first-layer architecture draft')
    restarted = process(restarted, matrix, 'L2.what')
    assert restarted['cells']['L2.what']['status'] == 'reviewed'
    assert restarted['cells']['L1.why'] == first['cells']['L1.why']
    schema = json.loads((WEB / 'sabsa-draft-checkpoint.schema.json').read_bytes())
    Draft202012Validator(schema).validate(restarted)


def test_unverified_checkpoint_requires_user_review(checkpoint, matrix):
    raw = ir.encode(checkpoint)
    report = draft.validate_checkpoint(checkpoint, matrix)
    assert report['checksum'] == 'absent/unverified'
    assert report['user_review_required'] is True
    with pytest.raises(ValueError, match='explicit user review'):
        draft.import_checkpoint(raw, matrix)
    assert draft.import_checkpoint(raw, matrix, user_reviewed_unverified=True) == checkpoint
    accepted = draft.import_checkpoint(draft.export_checkpoint(checkpoint, matrix), matrix)
    assert draft.validate_checkpoint(accepted, matrix) == {'assurance': draft.ASSURANCE, 'structure': 'valid',
        'checksum': 'verified', 'authenticity': 'unverified', 'matrix_authenticity': 'not-verified-by-validator',
        'user_review_required': False}


@pytest.mark.parametrize('change', [
    lambda cp: cp.update(schema='unknown'),
    lambda cp: cp.update(jai_version='other'),
    lambda cp: cp.update(canonical_sha256='e' * 64),
    lambda cp: cp.update(assurance='ACCEPTED'),
    lambda cp: cp.update(authority=True),
    lambda cp: cp['cells'].pop('L1.what'),
    lambda cp: cp['cells']['L1.what'].update(status='accepted'),
    lambda cp: cp['cells']['L1.what'].update(status='reviewed'),
    lambda cp: cp['standards']['std'].update(version=''),
])
def test_invalid_checkpoint_rejected_even_when_user_reviews(checkpoint, matrix, change):
    change(checkpoint)
    with pytest.raises(ValueError):
        draft.import_checkpoint(ir.encode(checkpoint), matrix, user_reviewed_unverified=True)


def test_checkpoint_checksum_tampering_and_duplicate_keys(checkpoint, matrix):
    raw = draft.export_checkpoint(checkpoint, matrix)
    with pytest.raises(ValueError, match='checksum mismatch'):
        draft.import_checkpoint(raw.replace(b'Retail banking', b'Retail payments'), matrix, user_reviewed_unverified=True)
    with pytest.raises(ValueError, match='Invalid checkpoint JSON'):
        draft.import_checkpoint(raw.replace(b'"checksum":', b'"checksum":null,"checksum":'), matrix)


def test_checksum_does_not_validate_impossible_dependency_revision_order(checkpoint, matrix):
    state = process(process(checkpoint, matrix, 'L1.why'), matrix, 'L1.how')
    state['cells']['L1.how']['revision'] = state['cells']['L1.why']['revision']
    state['checksum'] = hashlib.sha256(ir.encode({key: value for key, value in state.items() if key != 'checksum'})).hexdigest()
    with pytest.raises(ValueError, match='Invalid dependency revision order'):
        draft.import_checkpoint(ir.encode(state), matrix)


def test_missing_or_changed_evidence_and_dependency_invalidation(checkpoint, matrix):
    state = process(checkpoint, matrix, 'L1.why', standard_ids=['std'])
    state = process(state, matrix, 'L1.how')
    state = process(state, matrix, 'L1.who')
    assert draft.evidence_status(state, matrix, {}) == {'doc': 'unverified'}
    assert draft.evidence_status(state, matrix, {'doc': 'd' * 64}) == {'doc': 'match'}
    assert draft.evidence_status(state, matrix, {'doc': 'f' * 64}) == {'doc': 'changed'}
    assert draft.evidence_status(state, matrix, {'doc': None}) == {'doc': 'missing'}
    evidence = deepcopy(state['evidence'])
    evidence['doc'].update(availability='missing')
    updated = draft.update_inputs(state, matrix, standards=state['standards'], evidence=evidence)
    assert updated['cells']['L1.why']['status'] == updated['cells']['L1.how']['status'] == 'stale'
    assert updated['cells']['L1.who'] == state['cells']['L1.who']
    assert updated['cells']['L1.why']['candidate'] == state['cells']['L1.why']['candidate']
    state = setter(updated, matrix, 'L1.why', standard_ids=['std'])
    assert draft.progress_index(state, matrix)['cells']['L1.why']['missing'] == ['evidence:doc']
    with pytest.raises(ValueError, match='evidence unavailable'):
        author(state, matrix, 'L1.why')


def test_revision_invalidates_only_dependent_drafts(checkpoint, matrix):
    state = process(process(process(checkpoint, matrix, 'L1.why'), matrix, 'L1.how'), matrix, 'L1.who')
    result = draft.apply_step(state, matrix, 'L1.why', 'revise', {})
    assert result['cells']['L1.how']['status'] == 'stale'
    assert result['cells']['L1.who'] == state['cells']['L1.who']
    result = process(result, matrix, 'L1.why')
    assert draft.progress_index(result, matrix)['cells']['L1.how']['next'] == 'setter'


def test_selective_context_includes_only_necessary_material(checkpoint, matrix):
    state = process(checkpoint, matrix, 'L1.why')
    state = process(state, matrix, 'L1.who')
    state = setter(state, matrix, 'L1.how', standard_ids=['std'])
    context = draft.cell_context(state, matrix, 'L1.how')
    assert set(context['predecessors']) == {'L1.why'}
    assert set(context['standards']) == {'std'} and set(context['evidence']) == {'doc'}
    assert 'L1.who' not in ir.encode(context).decode()
    assert 'Synthetic output' not in ir.encode(draft.progress_index(state, matrix)).decode()
    with pytest.raises(ValueError, match='Unknown cell'):
        draft.cell_context(state, matrix, 'not-a-cell')


def test_dependency_issues_survive_scoped_context_and_row_handoffs(checkpoint, matrix):
    state = reviewer(author(setter(checkpoint, matrix, 'L1.why'), matrix, 'L1.why'), matrix, 'L1.why', conflict=True)
    assert draft.cell_context(state, matrix, 'L1.how')['predecessor_issues']['L1.why']['decisions'] == {}
    decision = {'id': 'conflict-1', 'choice': 'Defer the tolerance decision',
                'rationale': 'Synthetic service owner must provide evidence before operational use'}
    state = draft.apply_step(state, matrix, 'L1.why', 'user-decision', decision)
    state = reviewer(state, matrix, 'L1.why')
    state = process(state, matrix, 'L1.who')
    context = draft.cell_context(state, matrix, 'L1.how')
    assert set(context['predecessor_issues']) == {'L1.why'}
    issue = context['predecessor_issues']['L1.why']
    assert issue['findings'] == ['Check traceability']
    assert issue['conflicts'] == state['cells']['L1.why']['conflicts']
    assert issue['decisions'] == state['cells']['L1.why']['decisions']
    for layer in (1, 2):
        for key in ('why', 'how', 'what', 'who', 'where', 'when'):
            cell_id = f'L{layer}.{key}'
            if state['cells'][cell_id]['status'] == 'pending':
                state = process(state, matrix, cell_id)
        state = draft.integrate_row(state, matrix, layer, f'Synthetic row {layer} summary')
        state = draft.import_checkpoint(draft.export_checkpoint(state, matrix), matrix)
        context = draft.cell_context(state, matrix, f'L{layer + 1}.why')
        assert context['predecessors'] == {}
        assert context['predecessor_issues']['L1.why'] == issue
        assert 'Synthetic output' not in ir.encode(context).decode()


@pytest.mark.parametrize('action', ['accept', 'release', 'sign', 'admit_capture', 'admit_independent_review'])
def test_formal_operations_rejected(checkpoint, matrix, action):
    with pytest.raises(ValueError, match='UNSUPPORTED_CAPABILITY'):
        draft.apply_step(checkpoint, matrix, 'L1.what', action, {})


def test_native_projection_is_evidence_only(checkpoint, matrix):
    state = process(checkpoint, matrix, 'L1.why', standard_ids=['std'])
    result = draft.native_evidence(state, matrix)
    assert result['assurance'] == draft.ASSURANCE
    assert result['trust'] == 'untrusted-input-reissue-assignments'
    assert set(result['candidates']) == {'L1.why'}
    assert set(result['candidates']['L1.why']) == {'candidate', 'evidence_ids', 'standard_ids'}
    assert 'review' not in result and 'cells' not in result and 'checksum' not in result


def test_cli_validates_separate_session_and_seals_after_confirmation(tmp_path, checkpoint, matrix):
    matrix_file, state_file = tmp_path / 'matrix.json', tmp_path / 'draft-state.json'
    matrix_file.write_bytes(ir.encode(matrix))
    state_file.write_bytes(ir.encode(checkpoint))
    command = [sys.executable, str(WEB / 'sabsa_draft_state.py')]
    result = subprocess.run(command + ['validate', str(matrix_file), str(state_file)], capture_output=True, check=True)
    assert json.loads(result.stdout)['user_review_required']
    result = subprocess.run(command + ['seal', str(matrix_file), str(state_file)], capture_output=True)
    assert result.returncode != 0
    result = subprocess.run(command + ['seal', str(matrix_file), str(state_file), '--user-reviewed-unverified'],
                            capture_output=True, check=True)
    saved = result.stdout
    state = json.loads(saved)
    digest = state.pop('checksum')
    assert digest == hashlib.sha256(ir.encode(state)).hexdigest()
    assert state_file.read_bytes() == ir.encode(checkpoint)
    state_file.write_bytes(saved)
    result = subprocess.run(command + ['validate', str(matrix_file), str(state_file)], capture_output=True, check=True)
    assert json.loads(result.stdout)['checksum'] == 'verified'


def test_cli_initialization_progress_and_scoped_phase_updates(tmp_path, matrix):
    matrix_file = tmp_path / 'matrix.json'
    matrix_file.write_bytes(ir.encode(matrix))
    initialization = tmp_path / 'initial.json'
    engagement = {'id': 'engagement-1', 'scope': 'Payment service', 'context': 'Retail banking'}
    initialization.write_bytes(ir.encode({'engagement': engagement}))
    command = [sys.executable, str(WEB / 'sabsa_draft_state.py')]
    initial = subprocess.run(command + ['init', str(matrix_file), str(initialization)],
                             capture_output=True, check=True).stdout
    assert initial == draft.export_checkpoint(draft.new_checkpoint(matrix, engagement), matrix)
    state_file = tmp_path / 'state.json'
    state_file.write_bytes(initial)
    payload_file = tmp_path / 'payload.json'

    def run(operation, payload=None, *, valid=True):
        args = [operation, str(matrix_file), str(state_file)]
        if payload is not None:
            payload_file.write_bytes(ir.encode(payload))
            args += ['--payload', str(payload_file)]
        result = subprocess.run(command + args, capture_output=True, check=valid)
        if valid:
            return json.loads(result.stdout)
        assert result.returncode != 0 and not result.stdout

    progress = run('progress')
    assert progress['cells']['L1.why']['next'] == 'setter'
    assert progress['cells']['L1.how']['next'] is None
    body = {'criteria': ['Trace the business rationale'], 'standard_ids': [], 'evidence_ids': []}
    run('step', {'cell_id': 'L1.how', 'action': 'setter', 'payload': body}, valid=False)
    assert state_file.read_bytes() == initial
    result = run('step', {'cell_id': 'L1.why', 'action': 'setter', 'payload': body})
    state_file.write_bytes(ir.encode(result))
    assert result['cells']['L1.why']['revision'] == 1
    assert result['cells']['L1.what']['revision'] == 0
    context = run('cell-context', {'cell_id': 'L1.why'})
    assert context['cell_id'] == 'L1.why' and context['draft']['criteria'] == body['criteria']
    assert 'cells' not in context and 'checksum' not in context
    assert run('progress')['cells']['L1.why']['next'] == 'author'
    run('step', {'cell_id': 'L1.why', 'action': 'author', 'payload': {'candidate': ''}}, valid=False)
    assert json.loads(state_file.read_bytes()) == result
    state_file.write_bytes(ir.encode(result | {'checksum': None}))
    run('progress', valid=False)


def test_cli_integrates_only_reviewed_row_and_reuses_unchanged_inputs(tmp_path, checkpoint, matrix):
    matrix_file, state_file, payload_file = (tmp_path / name for name in ('matrix.json', 'state.json', 'payload.json'))
    matrix_file.write_bytes(ir.encode(matrix))
    state_file.write_bytes(draft.export_checkpoint(checkpoint, matrix))
    command = [sys.executable, str(WEB / 'sabsa_draft_state.py')]

    def run(operation, payload, *, valid=True):
        payload_file.write_bytes(ir.encode(payload))
        return subprocess.run(command + [operation, str(matrix_file), str(state_file), '--payload', str(payload_file)],
                              capture_output=True, check=valid)

    row_payload = {'layer': 1, 'summary': 'Integrated first-layer architecture draft'}
    assert run('integrate-row', row_payload, valid=False).returncode != 0
    updated = process(checkpoint, matrix, 'L1.why', standard_ids=['std'])
    for key in ('L1.what', 'L1.how', 'L1.who', 'L1.where', 'L1.when'):
        updated = process(updated, matrix, key)
    state_file.write_bytes(draft.export_checkpoint(updated, matrix))
    integrated = run('integrate-row', row_payload).stdout
    state_file.write_bytes(integrated)
    state = json.loads(integrated)
    assert state['row_handoffs']['L1']['revisions']['L1.why'] == state['cells']['L1.why']['revision']
    inputs = {'standards': state['standards'], 'evidence': state['evidence']}
    assert run('update-inputs', inputs).stdout == integrated
    inputs['evidence']['doc']['version'] = '2'
    changed = json.loads(run('update-inputs', inputs).stdout)
    assert changed['cells']['L1.why']['status'] == 'stale'
    assert changed['cells']['L1.what'] == state['cells']['L1.what']
    assert changed['row_handoffs'] == {}
    assert state_file.read_bytes() == integrated


@pytest.mark.parametrize("oversized_input", ["matrix", "checkpoint"])
def test_cli_bounds_file_reads_even_if_input_size_changes(tmp_path, checkpoint, matrix, monkeypatch, capsys,
                                                   oversized_input):
    files = {"matrix": tmp_path / "matrix.json", "checkpoint": tmp_path / "draft-state.json"}
    files["matrix"].write_bytes(ir.encode(matrix))
    files["checkpoint"].write_bytes(ir.encode(checkpoint))
    original_open = Path.open
    target = files[oversized_input]

    def grow_before_open(path, *args, **kwargs):
        if path == target:
            with original_open(path, "r+b") as stream:
                stream.truncate(draft.MAX_BYTES + 1)
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", grow_before_open)
    with pytest.raises(SystemExit) as error:
        draft.main(["validate", str(files["matrix"]), str(files["checkpoint"])])
    assert error.value.code == 1
    assert "Input exceeds portable byte limit" in capsys.readouterr().err


def test_stale_conflict_still_routes_to_user_decision(checkpoint, matrix):
    state = process(checkpoint, matrix, 'L1.why')
    state = reviewer(author(setter(state, matrix, 'L1.how'), matrix, 'L1.how'), matrix, 'L1.how', conflict=True)
    state = draft.apply_step(state, matrix, 'L1.why', 'revise', {})
    assert state['cells']['L1.how']['status'] == 'stale'
    assert draft.progress_index(state, matrix)['cells']['L1.how']['next'] == 'user-decision'
    state = draft.apply_step(state, matrix, 'L1.how', 'user-decision',
                             {'id': 'conflict-1', 'choice': 'Retain business constraints', 'rationale': 'Scope priority'})
    assert draft.progress_index(state, matrix)['cells']['L1.how']['next'] is None
    state = process(state, matrix, 'L1.why')
    assert draft.progress_index(state, matrix)['cells']['L1.how']['next'] == 'setter'
    state = setter(state, matrix, 'L1.how')
    assert state['cells']['L1.how']['decisions']['conflict-1']['assurance'] == draft.DECISION_ASSURANCE


def test_changed_evidence_revision_explicitly_invalidates_dependencies(checkpoint, matrix):
    state = process(checkpoint, matrix, 'L1.why', standard_ids=['std'])
    state = process(state, matrix, 'L1.how')
    evidence = deepcopy(state['evidence'])
    evidence['doc'].update(version='2', sha256='e' * 64)
    state = draft.update_inputs(state, matrix, standards=state['standards'], evidence=evidence)
    assert state['cells']['L1.why']['status'] == 'stale'
    assert state['cells']['L1.how']['status'] == 'stale'
    transfer = draft.native_evidence(state, matrix)
    assert transfer['candidates'] == {}
    assert transfer['evidence'] == evidence
    assert transfer['standards'] == checkpoint['standards']
    assert draft.progress_index(state, matrix)['cells']['L1.how']['next'] is None
    state = process(state, matrix, 'L1.why', standard_ids=['std'])
    transfer = draft.native_evidence(state, matrix)
    assert transfer['candidates']['L1.why']['standard_ids'] == ['std']
    assert transfer['trust'] == 'untrusted-input-reissue-assignments'
    assert draft.progress_index(state, matrix)['cells']['L1.how']['next'] == 'setter'


def test_integrated_handoff_invalidates_with_member_revision(checkpoint, matrix):
    with pytest.raises(ValueError, match='six reviewed cells'):
        draft.integrate_row(checkpoint, matrix, 1, 'Premature handoff')
    state = checkpoint
    for key in ('L1.why', 'L1.how', 'L1.what', 'L1.who', 'L1.where', 'L1.when'):
        state = process(state, matrix, key)
    state = draft.integrate_row(state, matrix, 1, 'Integrated row summary')
    state = process(state, matrix, 'L2.what')
    context = draft.cell_context(state, matrix, 'L2.what')
    assert context['row_handoff']['summary'] == 'Integrated row summary'
    assert context['predecessors'] == {}
    selected = draft.cell_context(state, matrix, 'L2.what', predecessor_ids=['L1.where'])
    assert set(selected['predecessors']) == {'L1.where'}
    with pytest.raises(ValueError, match='unrelated predecessor'):
        draft.cell_context(state, matrix, 'L2.what', predecessor_ids=['L3.what'])
    with pytest.raises(ValueError, match='no existing handoff'):
        draft.integrate_row(state, matrix, 1, 'Duplicate handoff')
    state = draft.apply_step(state, matrix, 'L1.where', 'revise', {})
    assert 'L1' not in state['row_handoffs']
    assert state['cells']['L2.what']['status'] == 'stale'
    assert draft.progress_index(state, matrix)['cells']['L2.what']['waiting_handoff'] == 'L1'


def test_complete_canonical_six_layer_draft_progression():
    # Exercise the actual projected native graph, including all integrated adjacent handoffs.
    sys.path.insert(0, str(ROOT / '.ai/runtime/tools'))
    import sabsa_draft_package

    matrix, catalogue = sabsa_draft_package._matrix(ROOT, (ROOT / 'VERSION').read_text().strip())
    state = draft.new_checkpoint(matrix, {'id': 'six-layers', 'scope': 'Synthetic service', 'context': 'Offline case'})
    completed = set()
    for layer in range(1, 7):
        while True:
            index = draft.progress_index(state, matrix)
            eligible = [key for key, record in index['cells'].items()
                        if matrix['cells'][key]['layer'] == layer and record['next'] == 'setter']
            if not eligible:
                break
            for key in eligible:
                state = process(state, matrix, key)
                completed.add(matrix['cells'][key]['group'])
        state = draft.integrate_row(state, matrix, layer, f'Advisory integrated layer {layer}')
    assert completed == {key for key, row in catalogue['groups'].items() if row['question'] is not None}
    assert len(state['row_handoffs']) == 6
    assert all(row['status'] == 'reviewed' for row in state['cells'].values())
    assert state['assurance'] == draft.ASSURANCE
    assert draft.import_checkpoint(draft.export_checkpoint(state, matrix), matrix)['row_handoffs'] == state['row_handoffs']
    for action in ('accept', 'release'):
        with pytest.raises(ValueError, match='UNSUPPORTED_CAPABILITY'):
            draft.apply_step(state, matrix, 'L6.when', action, {})


@pytest.mark.parametrize('change', [
    lambda matrix: matrix['cells'].update({'L1.other': matrix['cells'].pop('L1.what')}),
    lambda matrix: matrix['cells']['L2.what'].update(standard_cell_id='L2.2'),
    lambda matrix: matrix['cells']['L2.what'].update(question='why'),
    lambda matrix: matrix['canonical_sources'].update({'synthetic-source': 'b' * 64}),
    lambda matrix: matrix['cells']['L1.what'].update(dependencies=['L2.what']),
])
def test_invalid_matrix_identity_or_source_digest_rejected(checkpoint, matrix, change):
    change(matrix)
    with pytest.raises(ValueError, match='matrix|Matrix|identity|dependencies'):
        draft.validate_checkpoint(checkpoint, matrix)
