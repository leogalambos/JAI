# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
# https://www.egothor.org
"""Physical invocation contracts through the real Store and semantic codec."""
import base64
from concurrent.futures import ThreadPoolExecutor
import json
import io
import os
import re
from pathlib import Path
import sys
from threading import Barrier, Event
import time

import pytest

import jsonschema

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '.ai/runtime/tools'))
from governed_dispatch import DispatchError
import governed_native as native
import governed_invocations
import governed_native_provider as provider
import governed_layered as layered
import governed_semantic as semantic
import operator_actions as operator
import lifecycle as lc


def _session(tmp_path, carrier='codex'):
    store = lc.Store(tmp_path / 'batch.jsonl', 'native-batch')
    limits = [{'metric': 'elapsed_ms', 'unit': 'ms', 'ceiling': 60000}]
    deadline = int(time.time() * 1000) + 180000
    result = provider.bootstrap(store, b'Explain a bounded backup service.',
        b'Identify restore requirements and uncertainty.', carrier, 'backup', limits, deadline)
    session = native.NativeSession(store, result['config'])
    entry = session.workflow.entry('default', 'backup', limits, deadline)
    return session, entry['assignment']


def _choice(packet, carrier='codex'):
    model = next(item for item in packet['execution']['availability']
                 if item['provider'] == carrier and item['workload_class'] == 'standard')
    return {'member': packet['member_key'], 'kind': 'selection',
            'specialties': ['software-engineer'], 'provider': carrier,
            'workload_class': 'standard', 'model_selector': model['model_selector'],
            'reason': 'Controlled transport mechanics, not native professional evidence.'}


def test_native_singleton_uses_durable_physical_manifest_and_semantic_capture(tmp_path):
    session, assignment = _session(tmp_path)
    issued = session.issue_batch([{'assignment': assignment, 'phase': 'selection'}])
    invocation = issued['invocation_id']
    descriptor = session.prepare(invocation)
    packet = descriptor['members'][0]['packet']
    assert packet['member_key'] == issued['members'][0]['member_key']
    assert session.status(invocation)['state'] == 'prepared'
    assert descriptor['invocation']['tool'] == 'collaboration.spawn_agent'
    assert descriptor['invocation']['arguments']['fork_turns'] == 'none'
    assert len(descriptor['members']) == 1
    assert packet['transport_limits'] == session.workflow.dispatcher.config['limits']
    resumed = native.NativeSession(lc.Store(session.store.path, session.store.engagement), session.workflow.dispatcher.config)
    assert resumed.prepare(invocation)['invocation'] == descriptor['invocation']
    session.start(invocation, 'codex', 'controlled-platform-handle', {'observed': 'controlled start'})
    context = session.store.read().resolve(packet['context'], 'context')
    bound = session.store.read().run_details[context['run_id']]['native']
    assert bound['packet_bytes'] == packet['transport_limits']['packet_bytes']
    assert bound['total_bytes'] == packet['transport_limits']['total_bytes']
    raw = json.dumps({'format': 'jai.semantic-return/1', 'results': [_choice(packet)]})
    completed = session.complete(invocation, raw, {'observed': 'controlled terminal result'})
    assert completed['status'] == 'returned'
    state = session.store.read()
    assert state.invocations[invocation]['codec'] == semantic.CODEC
    assert state.invocations[invocation]['raw_return_blob_id'] == lc.blob(raw.encode())
    before = state.head
    repeated = session.complete(invocation, raw, {'observed': 'controlled terminal result'})
    assert repeated['completion']['receipt'] == completed['completion']['receipt']
    assert session.store.read().head == before
    with pytest.raises(ValueError):
        session.complete(invocation, raw + ' ', {'observed': 'different capture'})


def test_codex_projection_uses_valid_task_name_and_semantic_read_transport(tmp_path):
    session, assignment = _session(tmp_path)
    issued = session.issue_batch([{'assignment': assignment, 'phase': 'selection'}],
                                invocation_id='invocation:controlled-transport-case')
    descriptor = session.prepare(issued['invocation_id'])
    arguments = descriptor['invocation']['arguments']
    assert re.fullmatch(r'[A-Za-z0-9_]+', arguments['task_name'])
    assert session.prepare(issued['invocation_id'])['invocation']['arguments'] == arguments
    instruction = ' '.join(descriptor['model_view']['members'][0]['mandatory'])
    assert 'read-only execution wrapper' in instruction
    assert 'exact delivered paths' in instruction
    assert 'general shell' in instruction and 'mutation' in instruction
    assert 'network' in instruction and 'unrelated files' in instruction


def _projected_json(session, reference):
    return lc.loads(Path(reference['path']).read_bytes())


def test_native_projection_exposes_exact_entitled_material_and_instruction_files(tmp_path):
    session, assignment = _session(tmp_path)
    unrelated = session.store.put_blob(b'An unrelated immutable blob is not a delivered resource.')
    issued = session.issue_batch([{'assignment': assignment, 'phase': 'selection'}])
    descriptor = session.prepare(issued['invocation_id'])
    member, view = descriptor['members'][0], descriptor['model_view']['members'][0]
    inputs = _projected_json(session, view['resources']['inputs'])
    assert inputs['material']
    for item in inputs['material']:
        resource = item['resource']
        raw = Path(resource['path']).read_bytes()
        assert raw == session.store._blob(item['blob_id'])
        assert resource['handle'] == 'resource:' + item['blob_id']
        assert resource['byte_length'] == len(raw)
    catalogue = _projected_json(session, view['resources']['catalogue'])
    rows = [row for category in catalogue['categories']
            for page in _projected_json(session, category)['pages']
            for row in _projected_json(session, page)['roles']]
    assert len(rows) == catalogue['count'] == 286
    snapshot = session._run(member['context']).execution['snapshot']
    for row in rows:
        expected = snapshot['instructions'][row['slug']]['text'].encode('utf-8')
        assert Path(row['instruction']['path']).read_bytes() == expected
    delivery = lc.loads(session.store._blob(member['host_delivery']['manifest_blob_id']))
    assert unrelated not in {item['blob_id'] for item in delivery['resources']}


def test_native_selection_and_work_contracts_are_phase_scoped_and_semantically_incomplete(tmp_path):
    session, assignment = _session(tmp_path)
    issued = session.issue_batch([{'assignment': assignment, 'phase': 'selection'}])
    descriptor = session.prepare(issued['invocation_id'])
    view = descriptor['model_view']
    packet = descriptor['members'][0]['packet']
    local_keys = {'phase', 'state', 'iteration', 'reworks_used', 'max_reworks', 'remaining_ms', 'deadline_ms', 'stage'}
    assert set(view['members'][0]['bounds']['local_budget']) == local_keys
    operator_status = session.local_budget_status(packet['assignment'])
    assert {'unit_id', 'anchor', 'root_generation', 'pending'} <= set(operator_status)
    assert set(operator_status) > local_keys
    procedure = _projected_json(session, view['members'][0]['resources']['procedure'])
    assert not {'aliases', 'ordinary_owner_actions', 'exceptional_owner_action'} & set(procedure)
    schema = _projected_json(session, procedure['semantic_contract'])
    assert not any(name in json.dumps(schema) for name in ('owner_action', 'question_procedure', 'layer_procedure'))
    skeleton = view['return']['envelope']
    assert set(skeleton) == {'format', 'results'}
    assert skeleton['results'] == [{'member': packet['member_key'], 'kind': 'selection'}]
    validator = jsonschema.Draft202012Validator(schema)
    assert not validator.is_valid(skeleton)
    value = {'format': 'jai.semantic-return/1', 'results': [_choice(packet)]}
    assert not validator.is_valid(value)
    assert validator.is_valid({**value, 'results': [{**value['results'][0],
                                                     'selection_receipt': '0' * 16}]})
    assert 'invocation_id' not in view and 'invocation' not in view['requests']
    session.start(issued['invocation_id'], 'codex', 'controlled-phase-contract', {'observed': 'Controlled offline start.'})
    session.complete(issued['invocation_id'], json.dumps(value), {'observed': 'Controlled offline selection.'})
    choice = session.store.read().execution_plans[(assignment['version_id'], 'default')]
    work = session.issue_batch([{'assignment': assignment, 'phase': 'work', 'selection': choice}])
    prepared = session.prepare(work['invocation_id'])
    work_view = prepared['model_view']['members'][0]
    contract = _projected_json(session, work_view['resources']['procedure'])
    assert contract['exceptional_owner_action']
    assert 'exceptional_owner_action' in prepared['model_view']['return']['rule']
    owner = _projected_json(session, contract['exceptional_owner_action'])
    assert owner['result_contract']['properties']['member'] == {'const': work_view['member']}
    work_schema = _projected_json(session, contract['semantic_contract'])
    assert 'layer_procedure' in json.dumps(work_schema) and 'question_procedure' not in json.dumps(work_schema)
    workforce = _projected_json(session, work_view['resources']['workforce'])
    assert 'availability' not in workforce
    instruction = workforce['selected_instructions'][0]
    assert Path(instruction['path']).read_bytes() == session._run(work['members'][0]['context']).execution[
        'snapshot']['instructions'][instruction['slug']]['text'].encode('utf-8')


def test_native_business_inputs_preserve_optional_machine_records_and_exact_owner_task(tmp_path):
    session = _layer_session(tmp_path)
    offered = session.next()
    member = offered['prepared']['members'][0]
    view = offered['prepared']['model_view']
    bindings = view['members'][0]['resources']
    resources = view['resource_descriptors']
    inputs = _projected_json(session, resources[bindings['inputs']])
    machine = _projected_json(session, resources[bindings['optional_machine_index']])
    packet = member['packet']
    state = session.store.read()
    assignment = state.resolve(packet['assignment'], 'assignment')
    assert assignment['routing']['policy'] not in [item['ref'] for item in inputs['records']]
    assert packet['context'] in [item['ref'] for item in machine['records']]
    assert packet['assignment'] in [item['ref'] for item in machine['records']]
    assert sorted(lc.canonical(item['ref']) for item in [*inputs['records'], *machine['records']]) == sorted(
        lc.canonical(item['ref']) for item in packet['manifest'])
    task = assignment['procedure_task']
    declared = state.resolve(task['procedure'])['message']['payload']['specification']
    expected = declared['question_tasks'][assignment['owner']['question']]
    assert Path(inputs['mandate']['path']).read_bytes().decode() == expected


def test_native_unbound_cancel_and_member_resource_boundary(tmp_path):
    session, assignment = _session(tmp_path)
    issued = session.issue_batch([{'assignment': assignment, 'phase': 'selection'}])
    invocation = issued['invocation_id']
    with pytest.raises(ValueError):
        session.request(invocation, 'unissued-member', {'id': 'bad', 'operation': 'read', 'handle': 'catalogue'})
    session.stop(invocation, {'state': 'not-dispatched', 'observed': 'Controlled host cancellation before preparation.'})
    assert session.status(invocation)['state'] == 'cancelled'


def test_native_unknown_stop_retains_physical_uncertainty_until_actual_confirmation(tmp_path):
    session, assignment = _session(tmp_path)
    issued = session.issue_batch([{'assignment': assignment, 'phase': 'selection'}])
    invocation = issued['invocation_id']
    session.prepare(invocation)
    session.start(invocation, 'codex', 'controlled-stopping-handle', {'observed': 'controlled start'})
    session.stop(invocation, {'state': 'unknown', 'observed': 'Platform termination was not confirmed.'})
    physical = session.store.read().invocations[invocation]
    assert session.status(invocation)['state'] == 'uncertain'
    assert physical['reservation_released'] is False
    session.stop(invocation, {'state': 'terminated', 'observed': 'Controlled actual terminal observation.'})
    assert session.status(invocation)['state'] == 'cancelled'
    assert session.store.read().invocations[invocation]['reservation_released'] is True


@pytest.mark.parametrize('carrier', ['codex', 'claude'])
def test_two_confirmed_deadlines_pause_only_the_current_native_mandate(tmp_path, monkeypatch, carrier):
    """Retain the exact physical stops across cold recovery without a semantic verdict."""
    clock = [time.time()]
    monkeypatch.setattr(time, 'time', lambda: clock[0])
    session, assignment = _session(tmp_path, carrier)

    def issue(active, elapsed=1.1):
        issued = active.issue_batch([{'assignment': assignment, 'phase': 'selection'}], bound_ms=1000)
        invocation = issued['invocation_id']
        active.prepare(invocation)
        active.start(invocation, carrier, invocation, {'observed': 'Controlled provider start.'})
        clock[0] += elapsed
        return invocation

    expired_capture = {'state': 'terminated', 'provider_reason': 'deadline-expired',
                       'output_observed': False}
    early = issue(session, elapsed=0.1)
    session.stop(early, expired_capture)
    with_output = issue(session)
    session.stop(with_output, {**expired_capture, 'output_observed': True})
    first = issue(session)
    session.stop(first, {**expired_capture, 'state': 'unknown'})
    assert session.status(first)['state'] == 'uncertain'
    active = session.local_budget_status(assignment)
    assert active['pending'][0]['invocation_id'] == first
    session.stop(first, expired_capture)
    assert session.local_budget_status(assignment)['state'] == 'active'

    reopened = native.NativeSession(lc.Store(session.store.path, session.store.engagement),
                                    session.workflow.dispatcher.config)
    second = issue(reopened)
    reopened.stop(second, expired_capture)
    paused = reopened.local_budget_status(assignment)
    assert paused['state'] == 'paused'
    assert paused['remaining_ms'] > 0
    assert paused['reworks_used'] == 0
    assert paused['pending'] == []
    assert [item['invocation_id'] for item in paused['deadline_timeouts']] == [first, second]
    assert [item['phase'] for item in paused['deadline_timeouts']] == ['selection', 'selection']
    with pytest.raises((DispatchError, lc.ERROR)):
        reopened.issue_batch([{'assignment': assignment, 'phase': 'selection'}], bound_ms=1000)

    instruction = reopened.store.put_blob(b'Retry this bounded native mandate.')
    reopened.extend_local_budget(paused['unit_id'], paused['revision'], 5000, instruction)
    ready = reopened.local_budget_status(assignment)
    assert ready['remaining_ms'] == paused['remaining_ms'] + 5000
    assert not ready.get('deadline_timeouts')
    third = issue(reopened)
    reopened.stop(third, expired_capture)
    assert reopened.local_budget_status(assignment)['state'] == 'active'


@pytest.mark.parametrize(('capture', 'confirmed'), [
    ({'state': 'terminated', 'provider_reason': 'deadline-expired', 'output_observed': False}, True),
    ({'state': 'terminated', 'provider_reason': 'deadline-expired', 'output_observed': True}, False),
    ({'state': 'unknown', 'provider_reason': 'deadline-expired', 'output_observed': False}, False),
    ({'state': 'terminated', 'transport': 'codex-app-server', 'turn_status': 'interrupted',
      'provider_error': {'category': 'deadlineExpired'}}, False),
])
def test_is_deadline_stop_requires_terminal_no_output(capture, confirmed):
    assert governed_invocations.is_deadline_stop(capture) is confirmed


def _controlled_result(session, assignment, phase, produce, selection=None, *, carrier='codex'):
    issued = session.issue_batch([{'assignment': assignment, 'phase': phase, 'selection': selection}], bound_ms=5000)
    invocation = issued['invocation_id']
    packet = session.prepare(invocation)['members'][0]['packet']
    session.start(invocation, carrier, invocation, {'observed': 'Controlled offline platform fixture.'})
    value = {'format': 'jai.semantic-return/1', 'results': [produce(packet)]}
    result = session.complete(invocation, json.dumps(value), {'observed': 'Controlled offline terminal fixture.'})
    assert result['status'] == 'returned'
    return packet


def _layer_session(tmp_path, local_budget=None, aggregate_limit_ms=60000, *, single_member=False,
                   question_dependencies=None, sabsa_row_mode=None, operator_dependencies=None, carrier='codex',
                   knowledge_scopes=(), authoring_contract=None, result_spec=None):
    task = b'Define a bounded backup service.'
    if result_spec is not None:
        task = lc.canonical({'protocol': 'jai.layered-task/1', 'task': task.decode(),
                             'result': {'contract_id': result_spec['artifact_id'],
                                        'context': result_spec['context']}})
    session, created = layered.LayeredSession.create(tmp_path, 'layer-batch',
        task, carrier, 'backup',
        None if aggregate_limit_ms is None else int(time.time() * 1000) + 180000,
        aggregate_limit_ms, b'Identify the business boundary, restore requirements and uncertainty.',
        local_budget=local_budget, single_member=single_member, sabsa_row_mode=sabsa_row_mode,
        question_dependencies=operator_dependencies, knowledge_scopes=knowledge_scopes,
        authoring_contract=authoring_contract)
    if question_dependencies is None and single_member and sabsa_row_mode is None:
        question_dependencies = {question: [] for question in provider.QUESTIONS}
    root = created['entry']['assignment']
    _controlled_result(session, root, 'selection', lambda packet: _choice(packet, carrier), carrier=carrier)
    state = session.store.read()
    choice = state.execution_plans[(root['version_id'], 'default')]
    assigned = state.resolve(root, 'assignment')
    input_ref = next(ref for ref in assigned['inherited']
                     if state.resolve(ref, 'source')['source_role'] == 'input')
    def procedure(packet):
        return {'member': packet['member_key'], 'kind': 'setter', 'logical_id': 'layer-criteria',
            'materials': [{'text': 'Controlled actual layer framing.'}],
            'criteria': [{'id': 'boundary', 'requirement': input_ref,
                          'statement': 'Describe the backup service boundary.', 'evidence_slots': []}],
            'inherited': assigned['inherited'],
            'procedure': {'kind': 'layer', 'reason': 'Controlled actual owner procedure.',
                'specification': {'framing': 'Describe the bounded backup service.',
                    'question_tasks': {question: 'Resolve ' + question + ' for the backup service.'
                                       for question in provider.QUESTIONS},
                    **({'question_dependencies': question_dependencies} if question_dependencies is not None else {}),
                    'integration_task': 'Integrate the six actual answers.',
                    'review_task': 'Review their actual integration.', 'interface_criterion': 'boundary'}}}
    _controlled_result(session, root, 'work', procedure, choice, carrier=carrier)
    return session



def test_layer_procedure_issues_only_questions_with_selected_prerequisites(tmp_path, monkeypatch):
    """Bind both selected predecessor versions and leave independent cells ready."""
    dependencies = dict.fromkeys(provider.QUESTIONS, ())
    dependencies.update(how=['why', 'who'], where=['when'])
    dependencies = {question: list(required) for question, required in dependencies.items()}
    session = _layer_session(tmp_path, aggregate_limit_ms=None, question_dependencies=dependencies)

    for _ in range(40):
        offered = session.next()
        assert offered['status'] == 'invoke'
        state = session.store.read()
        assignments = [state.resolve(member['assignment']) for member in offered['members']]
        if all(assignment['responsibility'] == 'setter' for assignment in assignments):
            initial = {assignment['owner']['question'] for assignment in assignments}
            if 'how' in initial:
                how = next(assignment for assignment in assignments if assignment['owner']['question'] == 'how')
                bindings = {item['slot_id']: item['refs'] for item in how['inputs']}
                for question in ('why', 'who'):
                    ref, = bindings['prerequisite-' + question]
                    answer = state.resolve(ref, 'product')
                    assert answer['owner']['question'] == question and answer['product_kind'] == 'answer'
                    assert state._governing_input(state._point(ref, 'default'), True)
                prior, = [member['assignment'] for member, assignment in zip(offered['members'], assignments)
                          if assignment['owner']['question'] == 'how']
                old_why, = bindings['prerequisite-why']
                changed = state._stage()
                accepted = dict(state.resolve(old_why, 'product'), limitations=['Controlled replacement evidence.'])
                manifest = lc.record_manifest(session.store.engagement, 'default', old_why['logical_id'],
                                              'product', accepted)
                version = lc.version_id(manifest)
                changed._index_version(version, manifest)
                changed.provenance[version] = state.provenance[old_why['version_id']]
                replacement = changed._reference(version)
                changed.states[changed._key(changed._point(replacement, 'default'))] = {
                    'validity': 'valid', 'applicable': True}
                for key, ref in state.selections.items():
                    if ref == old_why:
                        changed.selections[key] = replacement
                procedure, = [ref for ref in changed.procedures.values()
                              if changed.resolve(ref)['message']['payload']['kind'] == 'layer']
                rebound = changed.procedure_next(procedure)
                assert rebound['step'].startswith('question:how:')
                assert rebound['superseded_assignments'] == [prior]
                assert replacement in rebound['triggers'] and old_why not in rebound['triggers']
                controller, _ = session.workflow.dispatcher._controller(changed, 'default')
                captured = []

                def capture(message):
                    captured.append(message)
                    return {'status': 'already_committed', 'receipt': None, 'error': None}

                with monkeypatch.context() as isolated:
                    isolated.setattr(session.workflow.dispatcher, '_submit', capture)
                    session.workflow._commit_procedure_step(changed, procedure, rebound)
                message, = captured
                effects = changed._control(message, controller, message['issued_at_ms'], True)
                cancelled = next(effect['subjects'] for effect in effects if effect['op'] == 'cancel')
                assert changed._point(prior, 'default') in cancelled
                assert all(changed.resolve(point['ref'])['owner'].get('question') != 'what'
                           for point in cancelled if changed.versions[point['ref']['version_id']]['kind'] == 'delivery.assignment')
                assert not changed._current_inputs(how, True)
                changed._apply(effects, message, {}, None)
                assert changed.assignment_states[prior['version_id']] == 'cancelled'
                issued_step = changed.procedure_steps[procedure['version_id']][rebound['step']]
                new_setter, = issued_step['resolved']
                new_assignment = changed.resolve(new_setter, 'assignment')
                assert new_setter != prior and changed._current_inputs(new_assignment, True)
                assert changed.procedure_next(procedure).get('step') != rebound['step']
                break
            if not state.selections:
                assert initial == {'what', 'why', 'who', 'when'}
        _finish_offered(session, offered)
    else:
        pytest.fail('Dependent question never became eligible')


def test_serial_reverse_display_edge_uses_the_same_prerequisite(tmp_path):
    """Serial capacity preserves the reverse displayed prerequisite."""
    graph = {question: [] for question in provider.QUESTIONS}
    graph.update(how=['why', 'who'], where=['when'])
    session = _layer_session(tmp_path, aggregate_limit_ms=None, single_member=True,
                             question_dependencies=graph)
    for _ in range(65):
        offered = session.next()
        assert offered['status'] == 'invoke', offered
        member, = offered['prepared']['members']
        state = session.store.read()
        body = state.resolve(member['assignment'], 'assignment')
        if body['owner']['question'] == 'where':
            predecessor, = next(item['refs'] for item in body['inputs'] if item['slot_id'] == 'prerequisite-when')
            assert state.resolve(predecessor, 'product')['owner']['question'] == 'when'
            assert state._governing_input(state._point(predecessor, 'default'), True)
            break
        _finish_offered(session, offered)
    else:
        pytest.fail('Serial scheduler did not advance Where after When')


def test_parallel_reverse_display_edge_waits_without_delaying_independent_work(tmp_path):
    """Where waits for When even with another question still in flight."""
    graph = {question: [] for question in provider.QUESTIONS}
    graph.update(how=['why', 'who'], where=['when'])
    session = _layer_session(tmp_path, aggregate_limit_ms=None, single_member=True,
                             question_dependencies=graph)
    active = {}
    initial = {}
    for _ in range(4):
        offered = session.next(observed_running=active, max_parallel=6)
        member, = offered['prepared']['members']
        body = session.store.read().resolve(member['assignment'], 'assignment')
        question = body['owner']['question']
        invocation = offered['invocation_id']
        session.start(invocation, 'codex', invocation, {'observed': 'Controlled initial wave'})
        active[invocation] = invocation
        initial[question] = offered
    assert set(initial) == {'what', 'why', 'who', 'when'}
    assert session.next(observed_running=active, max_parallel=6)['status'] == 'waiting'

    when = initial['when']
    member, = when['prepared']['members']
    invocation = when['invocation_id']
    session.complete(invocation, json.dumps({
        'format': 'jai.semantic-return/1', 'results': [_choice(member['packet'])]}),
        {'observed': 'Controlled When selection completed first'})
    active.pop(invocation)
    for _ in range(8):
        offered = session.next(observed_running=active, max_parallel=6)
        assert offered['status'] == 'invoke', offered
        member, = offered['prepared']['members']
        state = session.store.read()
        body = state.resolve(member['assignment'], 'assignment')
        if body['owner']['question'] == 'where':
            predecessor, = next(item['refs'] for item in body['inputs'] if item['slot_id'] == 'prerequisite-when')
            assert state.resolve(predecessor, 'product')['owner']['question'] == 'when'
            assert state._governing_input(state._point(predecessor, 'default'), True)
            assert all(session.status(item)['state'] == 'running' for item in active)
            break
        assert body['owner']['question'] == 'when'
        _finish_offered(session, offered)
    else:
        pytest.fail('Where did not become ready after When')


def test_replaced_question_input_rebinds_after_cold_journal_replay(tmp_path):
    """Replan Why through its actual setter while its first dependent turn is running."""
    dependencies = {question: [] for question in provider.QUESTIONS}
    dependencies['how'] = ['why']
    session = _layer_session(tmp_path, aggregate_limit_ms=None, single_member=True,
                             question_dependencies=dependencies)

    def find_how():
        for _ in range(65):
            offered = session.next()
            assert offered['status'] == 'invoke', offered
            member, = offered['prepared']['members']
            body = session.store.read().resolve(member['assignment'], 'assignment')
            if body['owner']['question'] == 'how' and body['responsibility'] == 'setter':
                return offered, member, body
            _finish_offered(session, offered)
        pytest.fail('How did not become ready')

    original, member, body = find_how()
    old_input, = next(binding['refs'] for binding in body['inputs']
                      if binding['slot_id'] == 'prerequisite-why')
    original_id = original['invocation_id']
    state = session.store.read()
    what_owner = {**body['owner'], 'question': 'what'}
    independent, = [state._reference(version) for version, record in state.versions.items()
                    if record['kind'] == 'delivery.assignment'
                    and record['content']['record']['owner'] == what_owner
                    and record['content']['record']['responsibility'] == 'setter']
    independent_answers = state._procedure_question_answers(what_owner, 'default', True)
    prefix = session.store.path.read_bytes()
    session.start(original_id, 'codex', 'controlled-old-dependent', {'observed': 'Controlled running dependent'})
    late_result = json.dumps({'format': 'jai.semantic-return/1', 'results': [_choice(member['packet'])]})
    state = session.store.read()
    old_author = state.resolve(state.resolve(old_input, 'product')['assignment'], 'assignment')
    setter = old_author['issued_under']
    choice = state.execution_plans[(setter['version_id'], 'default')]

    def revise(packet):
        result = _role_result(session, packet)
        result['logical_id'] += '-replacement'
        result['materials'] = [{'text': 'Controlled revised recovery rationale.'}]
        return result

    packet = _controlled_result(session, setter, 'work', revise, choice)
    assert session.store.read().run_states[packet['run_id']] == 'returned'
    session.complete(original_id, late_result, {'observed': 'Controlled late completion'})
    assert session.status(original_id)['members'][0]['state'] == 'quarantined'
    session = layered.LayeredSession.open(session.locator)
    _, new_member, new_body = find_how()
    new_input, = next(binding['refs'] for binding in new_body['inputs']
                      if binding['slot_id'] == 'prerequisite-why')
    assert new_input != old_input
    assert new_member['assignment'] != member['assignment']
    resumed = layered.LayeredSession.open(session.locator)
    reopened = resumed.store.read()
    assert resumed.store.path.read_bytes().startswith(prefix)
    assert resumed.status(original_id)['members'][0]['state'] == 'quarantined'
    assert [key for key, invocation in reopened.invocations.items()
            if any(item['assignment'] == member['assignment'] for item in invocation['members'])] == [original_id]
    assert reopened.assignment_states[member['assignment']['version_id']] == 'cancelled'
    assert reopened._status(independent, 'default') == {'validity': 'valid', 'applicable': True}
    assert reopened.assignment_states[independent['version_id']] != 'cancelled'
    if independent_answers:
        assert reopened._procedure_question_answers(what_owner, 'default', True) == independent_answers
    else:
        assert reopened._current_inputs(reopened.resolve(independent, 'assignment'), True)
    assert reopened._current_inputs(new_body, True)


def test_layer_question_dependency_cycle_is_rejected(tmp_path):
    """A cyclic blocking declaration cannot produce any ordinary work order."""
    dependencies = {question: [] for question in provider.QUESTIONS}
    dependencies.update(how=['why'], why=['how'])
    session = _layer_session(tmp_path, aggregate_limit_ms=None, question_dependencies=dependencies)
    state = session.store.read()
    assert not state.procedures
    assert not any(value['kind'] == 'delivery.assignment'
                   and value['content']['record']['owner']['work_kind'] == 'question'
                   for value in state.versions.values())
    assert 'quarantined' in state.run_states.values()


@pytest.mark.parametrize(('mode', 'proposal', 'expected'), [
    ('deterministic', None, {'what', 'who', 'where'}),
    ('left-to-right', None, {'what'}),
    ('llm-assisted', {'what': [], 'why': [], 'how': [], 'who': ['where'], 'where': [], 'when': []},
     {'what', 'where'}),
])
def test_enrolled_sabsa_modes_control_issuance(tmp_path, mode, proposal, expected):
    """Cold resume preserves mode and combines model proposals with mandatory SABSA edges."""
    session = _layer_session(tmp_path, aggregate_limit_ms=None, sabsa_row_mode=mode,
                             question_dependencies=proposal)
    session = layered.LayeredSession.open(session.locator)
    offered = session.next()
    assert offered['status'] == 'invoke'
    state = session.store.read()
    assert {state.resolve(member['assignment'])['owner']['question'] for member in offered['members']} == expected


def test_session_batches_compatible_jobs_and_admits_independent_members_once(tmp_path):
    session = _layer_session(tmp_path)
    offered = session.next()
    assert offered['status'] == 'invoke'
    invocation = offered['invocation_id']
    descriptor = offered['prepared']
    assert len(descriptor['members']) == 6
    progress = session.checkpoint()['progress']
    assert len(progress) == 7
    questions = [row for row in progress if row['dimension'] in provider.QUESTIONS]
    assert all(row['stage'] == 'setter:selection' and row['disposition'] == 'prepared'
               and row['result_ref'] is None for row in questions)
    assert session.checkpoint()['progress'] == progress
    assert session.next()['status'] == 'reconcile'
    assert len([item for item in session.store.read().invocations.values() if item['state'] == 'prepared']) == 1
    session.start(invocation, 'codex', 'controlled-six-setters', {'observed': 'Controlled single physical call.'})
    member = descriptor['members'][0]
    response = session.request(invocation, member['member_key'],
        {'id': 'catalogue-read', 'operation': 'read', 'handle': 'catalogue'})
    assert response['ok'] is True
    results = [_choice(item['packet']) for item in descriptor['members']]
    light = next(item for item in descriptor['members'][0]['packet']['execution']['availability']
                 if item['provider'] == 'codex' and item['workload_class'] == 'light')
    results[0].update(workload_class='light', model_selector=light['model_selector'])
    results.pop()
    raw = json.dumps({'format': 'jai.semantic-return/1', 'results': results})
    completed = session.complete(invocation, raw, {'observed': 'Actual controlled partial result.'})
    assert completed['status'] == 'returned'
    state = session.store.read()
    assert sum((item['assignment']['version_id'], 'default') in state.execution_plans
               for item in descriptor['members']) == 5
    assert state.run_states[state.resolve(descriptor['members'][-1]['context'], 'context')['run_id']] == 'quarantined'
    progress = session.checkpoint()['progress']
    [quarantined] = [row for row in progress if row['disposition'] == 'quarantined']
    assert quarantined['dimension'] in provider.QUESTIONS
    assert quarantined['wait_reason'] == 'no-admissible-return' and quarantined['result_ref'] is None
    physical = state.invocations[invocation]
    elapsed = physical['finished_at_ms'] - physical['started_at_ms']
    assert physical['usage']['elapsed_ms:ms'] == elapsed
    for item in descriptor['members']:
        details = state.run_details[state.resolve(item['context'], 'context')['run_id']]
        assert details['usage']['elapsed_ms:ms'] == elapsed
    before = state.head
    session.complete(invocation, raw, {'observed': 'Actual controlled partial result.'})
    assert session.store.read().head == before
    jobs = [{'assignment': item['assignment'], 'phase': 'work',
             'selection': state.execution_plans[(item['assignment']['version_id'], 'default')]}
            for item in descriptor['members'][:2]]
    with pytest.raises(ValueError):
        session.issue_batch(jobs, bound_ms=5000)
    assert session.store.read().head == before
    replayed = lc.Store(session.store.path, session.store.engagement).read()
    assert replayed.invocations[invocation]['usage'] == physical['usage']
    assert replayed.execution_plans == state.execution_plans


def test_single_member_carrier_pins_scheduling_across_resume(tmp_path):
    """Separate the six actual ready setters and reject direct multi-member issuance."""
    session = _layer_session(tmp_path, aggregate_limit_ms=None, single_member=True)
    first = session.next()
    assert len(first['members']) == 1
    assert sum(row['dimension'] in provider.QUESTIONS for row in session.checkpoint()['progress']) == 6
    resumed = layered.LayeredSession.open(session.locator)
    assert resumed.single_member
    assert resumed.next()['invocation_id'] == first['invocation_id']
    assert resumed.next()['status'] == 'reconcile'
    member = first['members'][0]
    job = {'assignment': member['assignment'], 'phase': 'selection'}
    before = resumed.store.read().head
    with pytest.raises(lc.ERROR) as denied:
        resumed.issue_batch([job, job])
    assert denied.value.code == 'P_SCOPE'
    assert resumed.store.read().head == before
    seen = set()
    offered = first
    for _ in range(12):
        assert offered['status'] == 'invoke'
        assert len(offered['members']) == 1
        packet = offered['prepared']['members'][0]['packet']
        if packet['execution']['phase'] == 'selection':
            seen.add(offered['members'][0]['assignment']['version_id'])
        _finish_offered(resumed, offered)
        if len(seen) == 6:
            break
        offered = resumed.next()
    assert len(seen) == 6
    assert all(len(call['members']) == 1 for call in resumed.store.read().invocations.values())


def test_parallel_scheduler_waits_for_legacy_dependency_classification(tmp_path):
    """Historical unclassified layer procedures replay without parallel issuance."""
    session = _layer_session(tmp_path, aggregate_limit_ms=None)
    locator = layered._save_locator(tmp_path, session.store.engagement,
                                   session.workflow.dispatcher.config, versioned=True, single_member=True)
    reopened = layered.LayeredSession.open(locator)
    head = reopened.store.read().head
    offered = reopened.next(max_parallel=6)
    assert offered['reason'] == 'unclassified-question-dependencies'
    assert len(offered['procedures']) == 1
    assert reopened.store.read().head == head
    assert reopened.next()['status'] == 'invoke'


def test_singleton_parallel_readiness_requires_each_actual_active_handle(tmp_path):
    """Issue exact independent grants up to the cap and retain uncertain work."""
    session = _layer_session(tmp_path, aggregate_limit_ms=None, single_member=True)
    first = session.next()
    first_id = first['invocation_id']
    session.start(first_id, 'codex', 'observed-first', {'observed': 'Controlled first start'})
    assert session.next(max_parallel=6)['invocation_id'] == first_id
    assert session.next(observed_running={first_id: 'wrong'}, max_parallel=6)['status'] == 'reconcile'
    active = {first_id: 'observed-first'}
    assert session.next(observed_running=active)['reason'] == 'parallel-capacity'
    assignments = {first['members'][0]['assignment']['version_id']}
    for index in range(1, 6):
        offered = session.next(observed_running=active, max_parallel=6)
        assert offered['status'] == 'invoke' and len(offered['members']) == 1
        invocation = offered['invocation_id']
        ref = offered['members'][0]['assignment']['version_id']
        assert ref not in assignments
        assignments.add(ref)
        assert session.next(observed_running=active, max_parallel=6)['invocation_id'] == invocation
        handle = f'observed-{index}'
        session.start(invocation, 'codex', handle, {'observed': 'Controlled sibling start'})
        active[invocation] = handle
    assert len(assignments) == 6
    assert session.next(observed_running=active, max_parallel=6)['reason'] == 'parallel-capacity'
    reopened = layered.LayeredSession.open(session.locator)
    assert reopened.next(max_parallel=6)['status'] == 'reconcile'
    packet = offered['prepared']['members'][0]['packet']
    raw = json.dumps({'format': 'jai.semantic-return/1', 'results': [_choice(packet)]})
    assert session.complete(invocation, raw, {'observed': 'Last dispatched completed first'})['status'] == 'returned'
    del active[invocation]
    assert session.status(first_id)['state'] == 'running'
    followup = session.next(observed_running=active, max_parallel=6)
    assert followup['status'] == 'invoke'
    assert followup['members'][0]['assignment']['version_id'] == ref
    assert followup['prepared']['model_view']['members'][0]['phase'] == 'work'


def test_concurrent_native_completions_commit_both_exact_returns(tmp_path, monkeypatch):
    """Overlapping returns wait for the writer and independently advance the journal."""
    session = _layer_session(tmp_path, aggregate_limit_ms=None, single_member=True)
    first = session.next()
    first_id = first['invocation_id']
    session.start(first_id, 'codex', 'parallel-first', {'observed': 'First dispatch'})
    second = session.next(observed_running={first_id: 'parallel-first'}, max_parallel=2)
    second_id = second['invocation_id']
    session.start(second_id, 'codex', 'parallel-second', {'observed': 'Second dispatch'})
    resumed = layered.LayeredSession.open(session.locator)
    before = session.store.read()
    begin = Barrier(3)
    release = Event()
    submit = lc.Store.submit_invocation_completion

    def synchronized_submit(store, build_message):
        begin.wait(timeout=10)
        assert release.wait(timeout=10)
        return submit(store, build_message)

    monkeypatch.setattr(lc.Store, 'submit_invocation_completion', synchronized_submit)
    first_raw, second_raw = (
        json.dumps({'format': 'jai.semantic-return/1',
                    'results': [_choice(offer['prepared']['members'][0]['packet'])]})
        for offer in (first, second))
    first_capture = {'observed': 'First return'}
    second_capture = {'observed': 'Second return'}
    with ThreadPoolExecutor(max_workers=2) as pool:
        first_return = pool.submit(session.complete, first_id, first_raw, first_capture)
        second_return = pool.submit(resumed.complete, second_id, second_raw, second_capture)
        begin.wait(timeout=10)
        with lc.store_lock(session.store.path):
            release.set()
            assert not first_return.done() and not second_return.done()
        for completion in (first_return.result(timeout=15), second_return.result(timeout=15)):
            assert completion['status'] == 'returned'
            assert completion['completion']['status'] == 'committed'

    state = lc.Store(session.store.path, session.store.engagement).read()
    assert len(state.transactions) == len(before.transactions) + 2
    for offered, raw in ((first, first_raw), (second, second_raw)):
        invocation = offered['invocation_id']
        assert state.invocations[invocation]['raw_return_blob_id'] == lc.blob(raw.encode())
        assert state.invocations[invocation]['state'] == 'returned'
        assignment = offered['members'][0]['assignment']
        assert (assignment['version_id'], 'default') in state.execution_plans
    duplicate = session.complete(first_id, first_raw, first_capture)
    assert duplicate['completion']['status'] == 'already_committed'
    # A publisher that already captured the same return before learning it
    # committed may have a different observation time.
    monkeypatch.setattr(lc.Store, 'submit_invocation_completion', submit)
    committed = next(message for message in state.messages.values()
                     if message['request_id'] == f'invocation_finished:{first_id}')
    payload = dict(committed['payload'])
    payload.pop('event')
    payload.pop('invocation_id')
    payload['observed_at_ms'] += 1
    retried = session.workflow.invocation_event(first_id, 'invocation_finished', **payload)
    assert retried == duplicate['completion']
    assert session.store.read().head == state.head


def test_single_member_carrier_rejects_unresolved_legacy_batch(tmp_path):
    """An App Server enrollment cannot attach to already prepared shared grants."""
    session = _layer_session(tmp_path)
    locator = layered._save_locator(tmp_path, session.store.engagement,
                                   session.workflow.dispatcher.config, versioned=True, single_member=True)
    attached = layered.LayeredSession.open(locator)
    assert len(session.next()['members']) == 6
    with pytest.raises(lc.ERROR, match='unresolved multi-member work'):
        attached.next()
    with pytest.raises(ValueError, match='unresolved multi-member work'):
        layered.LayeredSession.open(locator)


def test_batch_prompt_interns_resources_without_widening_member_reads(tmp_path):
    """Share descriptors in the actual prompt and exercise each member's unchanged broker."""
    session = _layer_session(tmp_path, aggregate_limit_ms=None)
    offered = session.next()
    descriptor = offered['prepared']
    invocation = offered['invocation_id']
    prompt = descriptor['invocation']['arguments']['message'].encode('utf-8')
    view = json.loads(prompt)
    resources = view['resource_descriptors']
    assert len(view['members']) == 6
    assert len({lc.canonical(item) for item in resources}) == len(resources)
    assert len({member['resources']['catalogue'] for member in view['members']}) == 1
    assert sum(item['handle'] == resources[view['members'][0]['resources']['catalogue']]['handle']
               for item in resources) == 1
    reopened = layered.LayeredSession.open(session.locator)
    assert reopened.prepare(invocation)['invocation'] == descriptor['invocation']
    reopened.start(invocation, 'codex', 'controlled-compact-batch', {'fixture': 'Observed start.'})
    entitled = {}
    for member, projected in zip(descriptor['members'], view['members'], strict=True):
        original = lc.loads(session.store._blob(member['host_delivery']['prompt_blob_id']))
        assert {name: resources[index] for name, index in projected['resources'].items()} == original['resources']
        assert set(view['mandatory'] + projected['mandatory']) == set(original['mandatory'])
        assert 'Read candidate professional instructions' in ' '.join(projected['mandatory'])
        for key in ('owner', 'phase', 'bounds', 'tool_ceiling', 'governed_operations'):
            assert projected[key] == original[key]
        member_key = member['member_key']
        schema = _projected_json(session, original['resources']['member_semantic_contract'])
        assert schema['properties']['results']['items']['properties']['member'] == {'const': member_key}
        entitled[member_key] = set()
        for name, resource in original['resources'].items():
            handle = resource['handle']
            response = reopened.request(invocation, member_key, {
                'id': 'same-resource-' + name, 'operation': 'read', 'handle': handle})
            assert base64.b64decode(response['result']['data']) == Path(resource['path']).read_bytes()
            entitled[member_key].add(handle)
    first, second = [member['member_key'] for member in descriptor['members'][:2]]
    foreign = next(iter(entitled[second] - entitled[first]))
    with pytest.raises(DispatchError, match='Read handle is outside the exact input manifest') as denied:
        reopened.request(invocation, first, {'id': 'foreign-resource', 'operation': 'read', 'handle': foreign})
    assert denied.value.code == 'P_SCOPE'


def test_native_forged_encoding_cannot_replace_actual_semantic_capture(tmp_path):
    session, assignment = _session(tmp_path)
    issued = session.issue_batch([{'assignment': assignment, 'phase': 'selection'}], bound_ms=5000)
    invocation = issued['invocation_id']
    packet = session.prepare(invocation)['members'][0]['packet']
    session.start(invocation, 'codex', 'controlled-forgery-fixture', {'observed': 'Controlled actual start.'})
    value = {'format': 'jai.semantic-return/1', 'results': [_choice(packet)]}
    raw = json.dumps(value).encode()
    encoded = semantic.compile_semantic(packet, value, session.store.put_blob)
    encoded['intents'][0]['payload']['reason'] = 'This text was never in the actual captured semantic result.'
    session.workflow.invocation_event(invocation, 'invocation_finished',
        observed_at_ms=int(time.time() * 1000),
        capture_blob_id=session.store.put_blob(operator.canonical({'observed': 'Controlled actual terminal capture.'})),
        raw_return_blob_id=session.store.put_blob(raw), codec=semantic.CODEC,
        encoded_returns=[{'member_key': packet['member_key'],
                         'return_blob_id': session.store.put_blob(lc.canonical(encoded)), 'error': None}])
    state = session.store.read()
    run_id = state.resolve(packet['context'], 'context')['run_id']
    assert state.run_states[run_id] == 'quarantined'
    assert (assignment['version_id'], 'default') not in state.execution_plans
    assert state.invocations[invocation]['raw_return_blob_id'] == lc.blob(raw)
    capture = state.run_details[run_id]['semantic_capture']
    assert capture['encoded_return_blob_id'] is None
    assert capture['error']
    replayed = lc.Store(session.store.path, session.store.engagement).read()
    assert replayed.run_states[run_id] == 'quarantined'
    assert replayed.execution_plans == state.execution_plans


def test_native_host_commands_keep_one_uniform_closed_invocation_contract(tmp_path):
    session, assignment = _session(tmp_path)
    invocation = 'controlled-host-invocation'
    commands = [
        {'id': 'issue', 'operation': 'issue_batch', 'jobs': [{'assignment': assignment, 'phase': 'selection'}],
         'bound_ms': 5000, 'invocation_id': invocation},
        {'id': 'prepare', 'operation': 'prepare', 'invocation': invocation},
        {'id': 'status', 'operation': 'status', 'invocation': invocation},
        {'id': 'invalid', 'operation': 'prepare', 'invocation': invocation, 'force': True},
        {'id': 'close', 'operation': 'close'}]
    source = io.BytesIO(b''.join(lc.canonical(item) + b'\n' for item in commands))
    destination = io.StringIO()
    assert native.serve(session, source, destination) == 0
    responses = [json.loads(line) for line in destination.getvalue().splitlines()]
    assert responses[0]['result']['invocation_id'] == invocation
    assert responses[1]['ok'] is True
    assert responses[2]['result']['state'] == 'prepared'
    assert responses[3]['ok'] is False
    assert responses[4]['result'] == {'closed': True}


def _role_result(session, packet, conditional_question=None, *, state=None):
    if packet['execution']['phase'] == 'selection':
        return _choice(packet)
    if state is None:
        state = session.store.read()
    assigned = state.resolve(packet['assignment'], 'assignment')
    role = assigned['responsibility']
    base = {'member': packet['member_key'], 'kind': role,
            'logical_id': 'controlled:' + packet['context']['logical_id']}
    if role == 'setter' and assigned['owner']['work_kind'] == 'integration':
        return {**base, 'materials': [{'text': 'Synthetic layer framing for offline runtime progression.'}],
            'criteria': [{'id': 'boundary', 'requirement': assigned['criteria'],
                'statement': 'Preserve the inherited backup-service boundary.', 'evidence_slots': []}],
            'inherited': assigned['inherited'],
            'procedure': {'kind': 'layer', 'reason': 'Synthetic owner procedure, not a live architecture claim.',
                'specification': {'framing': 'Refine the backup service at this content layer.',
                    'question_tasks': {question: 'Resolve ' + question + ' in this layer.'
                                       for question in provider.QUESTIONS},
                    'integration_task': 'Integrate all six synthetic local answers.',
                    'review_task': 'Review the exact synthetic integration.', 'interface_criterion': 'boundary'}}}
    if role == 'setter':
        question = assigned['owner']['question']
        inherited = list(assigned['inherited'])
        if assigned['criteria'] not in inherited:
            inherited.append(assigned['criteria'])
        return {**base, 'materials': [{'text': 'Controlled actual question requirement.'}],
            'criteria': [{'id': 'unit', 'requirement': assigned['criteria'],
                          'statement': 'Address ' + question + ' for the backup service.', 'evidence_slots': []}],
            'inherited': inherited, 'procedure': {'kind': 'question', 'reason': 'Controlled owner procedure.',
                'specification': {'question': 'What does ' + question + ' require for this service?',
                    'author_task': 'Produce the actual ' + question + ' answer.',
                    'reviewer_task': 'Independently review that answer against its unit criterion.'}}}
    if role in {'reviewer', 'integration_reviewer', 'receiver'}:
        conditional = role == 'reviewer' and assigned['owner']['question'] == conditional_question
        return {**base, 'verdict': ('supported_with_conditions' if conditional else
                    'accepted' if role == 'receiver' else 'supported'),
            'rationale': 'Controlled offline verdict, not a native professional assessment.',
            'findings': [], 'conditions': [assigned['criteria']] if conditional else []}
    if role == 'integrator':
        answers = [reference for binding in assigned['inputs'] if binding['slot_id'] == 'reviewed_answers'
                   for reference in binding['refs']]
        return {**base, 'materials': [{'text': 'Controlled integration of the six actual fixture answers.'}],
                'answers': answers, 'related': [], 'limitations': ['Synthetic transport fixture only.']}
    return {**base, 'materials': [{'json': {'observation': 'Controlled actual answer.', 'ratio': 0.5}}],
            'evidence': [], 'limitations': ['Synthetic transport fixture only.']}


def _finish_offered(session, offered, conditional_question=None, display_summary=None, *,
                    omitted_receiving_proof=False, bound_integrator=False, final_artifact=None):
    invocation = offered['invocation_id']
    packets = [member['packet'] for member in offered['prepared']['members']]
    session.start(invocation, 'codex', invocation, {'observed': 'Controlled offline native-tool fixture.'})
    started = session.store.read() if packets[0]['execution']['phase'] == 'work' else None
    results = [_role_result(session, packet, conditional_question, state=started) for packet in packets]
    if final_artifact is not None:
        result, = results
        assert result['kind'] == 'integrator'
        result['materials'] = [{'json': final_artifact}]
    if omitted_receiving_proof:
        for result in results:
            assert result['kind'] == 'receiver'
            result.update(verdict='information_required', findings=[{
                'logical_id': result['logical_id'] + ':missing-review',
                'criterion': 'boundary', 'observation': 'Selected integration review omitted from delivery.',
                'missing_evidence': 'integration_review',
                'materials': [{'text': 'The receiving packet lacks the selected proof.'}],
                'evidence': [], 'limitations': [],
            }])
    if display_summary is not None:
        for result in results:
            if result['kind'] in {'author', 'integrator'}:
                assert 'Include display_summary' in offered['prepared']['model_view']['return']['rule']
                result['display_summary'] = display_summary
    capture = {'observed': 'Controlled offline terminal native-tool fixture.'}
    if bound_integrator:
        result, = results
        assert result['kind'] == 'integrator'
        schema = offered['prepared']['output_schema']
        envelope = {'format': provider.STRUCTURED_OUTPUT,
                    'results': [{**result, 'display_summary': result.get('display_summary', 'Integrate six answers.')}]}
        from governed_structured_output import project_codex_schema
        from jsonschema import Draft202012Validator
        validator = Draft202012Validator(project_codex_schema(schema))
        assert not validator.is_valid(envelope)
        assert not validator.is_valid({**envelope, 'results': [{**envelope['results'][0], 'answers': []}]})
        result['answers'] = provider.ASSIGNED_REVIEWED_ANSWERS
        result.setdefault('display_summary', 'Integrate six answers.')
        assert validator.is_valid({'format': provider.STRUCTURED_OUTPUT, 'results': results})
        assignment = next(item['record'] for item in packets[0]['manifest']
                          if item['ref'] == packets[0]['assignment'])
        assigned = provider.assigned_reviewed_answers(assignment)
        for check in (Draft202012Validator(schema), validator):
            for refs in (assigned, [packets[0]['assignment']]):
                duplicate = {**result, 'related': [{'slot_id': 'answers', 'refs': refs}]}
                assert not check.is_valid({**envelope, 'results': [duplicate]})
            additional = {**result, 'related': [{'slot_id': 'supporting_answers', 'refs': assigned}]}
            assert check.is_valid({**envelope, 'results': [additional]})
        capture.update(structured_output=provider.STRUCTURED_OUTPUT, structured_projection='codex-strict/1')
    completed = session.complete(invocation, json.dumps({'format': 'jai.semantic-return/1', 'results': results}), capture)
    assert completed['status'] == 'returned'
    returned = session.store.read()
    assert all(returned.run_states[packet['run_id']] == 'returned' for packet in packets)
    return packets, returned


def _synthetic_contract():
    return {'protocol': 'jai.authoring-contract/1', 'version': 'office-1',
            'cells': {f'L{layer}.{question}': {
                'task': f'Produce the office-service specification for L{layer}.{question}.',
                'summary': f'Summarize accountability for L{layer}.{question}.',
                'inputs': ['Authoritative restore record'],
                'output': {'measurement': {'type': 'number', 'minimum': 0.5}},
                'review': 'Verify scope and ownership against the supplied record.'}
                for layer in range(1, 7) for question in provider.QUESTIONS}}


def test_scoped_authoring_contract_is_pinned_and_readable_by_each_question_role(tmp_path):
    contract = _synthetic_contract()
    raw = json.dumps(contract, indent=2).encode('utf-8')
    path = tmp_path / 'office-contract.json'
    path.write_bytes(raw)
    session = _layer_session(tmp_path, aggregate_limit_ms=None, authoring_contract=operator.regular(path))
    path.write_text('{}', encoding='utf-8')
    session = layered.LayeredSession.open(session.locator)
    bundle_id = lc.blob(raw)
    assert session.store._blob(bundle_id) == raw
    scoped_roles = set()
    for _ in range(12):
        offered = session.next()
        assert offered['status'] == 'invoke'
        invocation = offered['invocation_id']
        prepared = offered['prepared']
        packets = [member['packet'] for member in prepared['members']]
        views = prepared['model_view']['members']
        session.start(invocation, 'codex', invocation, {'fixture': 'Controlled local authoring flow.'})
        cell_refs = {}
        for packet, view in zip(packets, views, strict=True):
            assert all(attachment['blob_id'] != bundle_id for attachment in packet['attachments'])
            resource = view['resources']['procedure']
            if isinstance(resource, int):
                resource = prepared['model_view']['resource_descriptors'][resource]
            procedure_id = resource['handle'].removeprefix('resource:')
            procedure = lc.loads(session.store._blob(procedure_id))
            if view['phase'] != 'work' or view['owner']['work_kind'] != 'question':
                assert 'authoring_contract' not in procedure
                continue
            role = view['responsibility']
            assert any('Read the scoped authoring_contract' in rule for rule in view['mandatory'])
            coordinate = f"L{view['owner']['layer']}.{view['owner']['question']}"
            reference = procedure['authoring_contract']['handle']
            cell_refs[packet['member_key']] = reference
            reply = session.request(invocation, packet['member_key'],
                {'id': 'read-exact-cell', 'operation': 'read', 'handle': reference})
            cell = json.loads(base64.b64decode(reply['result']['data']))
            assert cell == {'protocol': contract['protocol'], 'version': contract['version'],
                            'coordinate': coordinate, 'cell': contract['cells'][coordinate]}
            scoped_roles.add(role)
        if cell_refs:
            assert len(cell_refs) == 6
            (member, _), (_, other) = list(cell_refs.items())[:2]
            for unavailable in (other, 'blob:' + bundle_id, 'resource:' + bundle_id):
                with pytest.raises((ValueError, lc.ERROR)):
                    session.request(invocation, member,
                        {'id': 'denied-' + unavailable, 'operation': 'read', 'handle': unavailable})
        state = session.store.read()
        completed = session.complete(invocation,
            json.dumps({'format': 'jai.semantic-return/1',
                        'results': [_role_result(session, packet, state=state) for packet in packets]}),
            {'fixture': 'Controlled terminal authoring flow.'})
        assert completed['status'] == 'returned'
        if scoped_roles == {'setter', 'author', 'reviewer'}:
            break
    assert scoped_roles == {'setter', 'author', 'reviewer'}


@pytest.mark.parametrize('mode', [None, 'deterministic'])
def test_layer_setter_reads_only_compact_current_row_summaries_in_assisted_mode(tmp_path, mode):
    contract = _synthetic_contract()
    session, _ = layered.LayeredSession.create(tmp_path, 'row-contract', b'Describe a backup service.',
        'codex', 'backup', sabsa_row_mode=mode, authoring_contract=json.dumps(contract).encode('utf-8'))
    _finish_offered(session, session.next())
    offered = session.next()
    [member] = offered['prepared']['model_view']['members']
    assert member['owner']['work_kind'] == 'integration'
    procedure = _projected_json(session, member['resources']['procedure'])
    assert 'authoring_contract' not in procedure
    if mode is None:
        assert procedure['row_ordering']['authoring_summaries'] == {
            question: contract['cells'][f'L1.{question}']['summary'] for question in provider.QUESTIONS}
    else:
        assert 'authoring_summaries' not in procedure['row_ordering']


@pytest.mark.parametrize('damage',
                         ['missing-cell', 'empty-cell', 'protocol', 'float-overflow', 'duplicate', 'summary'])
def test_malformed_authoring_contract_is_rejected_at_initial_enrollment(tmp_path, damage):
    contract = _synthetic_contract()
    if damage == 'missing-cell':
        del contract['cells']['L6.when']
    if damage == 'empty-cell':
        contract['cells']['L6.when'] = {}
    if damage == 'protocol':
        contract['protocol'] = 'unknown'
    if damage == 'summary':
        contract['cells']['L6.when']['summary'] = 'x' * 513
    raw = json.dumps(contract).encode('utf-8')
    if damage == 'float-overflow':
        raw = raw.replace(b'0.5', b'1e9999', 1)
    if damage == 'duplicate':
        raw = raw.replace(b'"version":', b'"version":"duplicate","version":', 1)
    with pytest.raises(ValueError, match='authoring contract|Authoring contract'):
        layered.LayeredSession.create(tmp_path, 'invalid-contract', b'Describe a backup service.',
                                      'codex', 'backup', authoring_contract=raw)
    assert not lc.Store(tmp_path / 'invalid-contract.jsonl', 'invalid-contract').read().initialized


def test_replay_preserves_legacy_quarantine_for_summary_field(tmp_path, monkeypatch):
    """Replay an encoder-2 batch whose old writer rejected the unknown field."""
    session = _layer_session(tmp_path, aggregate_limit_ms=None)
    for _ in range(12):
        offered = session.next()
        first = offered['prepared']['model_view']['members'][0]
        if (first['responsibility'], first['phase']) == ('author', 'work'):
            break
        _finish_offered(session, offered)
    else:
        pytest.fail('The controlled engagement did not reach author work.')
    invocation = offered['invocation_id']
    packets = [member['packet'] for member in offered['prepared']['members']]
    state = session.store.read()
    results = [_role_result(session, packet, state=state) for packet in packets]
    results[-1]['display_summary'] = 'Previously unknown field.'
    raw = json.dumps({'format': 'jai.semantic-return/1', 'results': results})
    session.start(invocation, 'codex', invocation, {'fixture': 'Controlled legacy start.'})
    with monkeypatch.context() as legacy:
        legacy.setattr(semantic, 'capture_codec', lambda envelope, *, receiving_evidence=True: semantic.CODEC)
        completed = session.complete(invocation, raw, {'fixture': 'Controlled legacy terminal capture.'})
    assert completed['status'] == 'returned'

    state = layered.LayeredSession.open(session.locator).store.read()
    assert state.head == completed['completion']['receipt']['after_head']
    assert [state.run_states[packet['run_id']] for packet in packets] == ['returned'] * 5 + ['quarantined']
    capture = state.run_details[packets[-1]['run_id']]['semantic_capture']
    assert capture['codec'] == semantic.CODEC
    assert capture['error'] == 'Complete closed role-specific semantic return required'


def test_invalid_review_member_leaves_sibling_answers_selected_and_integration_waiting(tmp_path):
    """Admit valid reviews independently and keep recovery on the exact owner mandate."""
    session = _layer_session(tmp_path, aggregate_limit_ms=None)
    for _ in range(16):
        offered = session.next()
        assert offered['status'] == 'invoke'
        packets = [member['packet'] for member in offered['prepared']['members']]
        state = session.store.read()
        if (packets[0]['execution']['phase'] == 'work'
                and state.resolve(packets[0]['assignment'], 'assignment')['responsibility'] == 'reviewer'):
            break
        _finish_offered(session, offered)
    else:
        pytest.fail('Did not reach the physical reviewer work batch.')
    assert len(packets) == 6
    invalid = packets[-1]
    assignment = state.resolve(invalid['assignment'], 'assignment')
    question = assignment['owner']['question']
    invocation = offered['invocation_id']
    session.start(invocation, 'codex', invocation, {'fixture': 'Controlled review batch start.'})
    results = [_role_result(session, packet, state=state) for packet in packets]
    del results[-1]['verdict']
    raw = json.dumps({'format': 'jai.semantic-return/1', 'results': results})
    assert session.complete(invocation, raw, {'fixture': 'Controlled review batch return.'})['status'] == 'returned'
    state = session.store.read()
    assert [state.run_states[packet['run_id']] for packet in packets] == ['returned'] * 5 + ['quarantined']

    retry = session.next()
    checkpoint = session.checkpoint()
    progress = {row['dimension']: row for row in checkpoint['progress']}
    assert progress[question]['result_ref'] is None
    assert progress[None]['result_ref'] is None
    siblings = {name: progress[name]['result_ref'] for name in set(provider.QUESTIONS) - {question}}
    assert all(progress[name]['disposition'] == 'selected' and reference
               for name, reference in siblings.items())
    state = session.store.read()
    assert not any(value['content']['record']['product_kind'] in {'bundle', 'handoff'}
                   for value in state.versions.values() if value['kind'] == 'delivery.product')
    assert not any(state.resolve(item['assignment'])['owner']['layer'] == 2
                   for item in checkpoint['readiness'])
    [member] = retry['prepared']['members']
    packet = member['packet']
    assert packet['assignment'] == invalid['assignment']
    assert packet['execution'] == invalid['execution']
    assert packet['assessment_basis'] == invalid['assessment_basis']
    assert packet['context'] != invalid['context']
    _finish_offered(session, retry)
    integration = session.next()
    [member] = integration['prepared']['members']
    state = session.store.read()
    assert state.resolve(member['assignment'], 'assignment')['responsibility'] == 'integrator'
    final_rows = {row['dimension']: row for row in session.checkpoint()['progress']}
    assert all(final_rows[name]['result_ref'] == reference for name, reference in siblings.items())
    assert final_rows[question]['disposition'] == 'selected'


def _derived_question_setter_work(tmp_path):
    session = _layer_session(tmp_path, aggregate_limit_ms=None, single_member=True,
                             sabsa_row_mode='left-to-right')
    _finish_offered(session, session.next())
    offer = session.next()
    assert offer['status'] == 'invoke'
    member, = offer['prepared']['members']
    assignment = session.store.read().resolve(member['assignment'], 'assignment')
    assert assignment['responsibility'] == 'setter'
    assert assignment['owner']['question'] == 'what'
    assert assignment['procedure_task']['path'] == '/question_tasks/what'
    assert member['packet']['execution']['phase'] == 'work'
    return session, offer, member


@pytest.mark.parametrize('kind', ['owner_blocked', 'return_format_blocked'])
def test_derived_setter_routes_typed_blockage_after_one_return(tmp_path, kind):
    from governed_structured_output import project_codex_schema

    session, offer, member = _derived_question_setter_work(tmp_path)
    reason = 'The assigned input does not establish a required recovery boundary.'
    assignment = member['assignment']
    result = {'member': member['member_key'], 'kind': kind, 'reason': reason}
    envelope = {'format': provider.STRUCTURED_OUTPUT, 'results': [result]}
    schema = project_codex_schema(offer['prepared']['output_schema'])
    jsonschema.validate(envelope, schema)
    invocation = offer['invocation_id']
    session.start(invocation, 'codex', invocation, {'observed': 'Controlled owner work.'})
    session.complete(invocation, json.dumps(envelope),
                     {'structured_output': provider.STRUCTURED_OUTPUT, 'structured_projection': 'codex-strict/1'})

    resumed = layered.LayeredSession.open(session.locator)
    next_step = resumed.next()
    if kind == 'return_format_blocked':
        assert next_step['status'] == 'invoke'
        assert next_step['members'][0]['assignment'] == assignment
        assert not next_step.get('structured_return_notices')
        view, = next_step['prepared']['model_view']['members']
        assert any('return-format-blocked' in rule for rule in view['mandatory'])
        retry = next_step['invocation_id']
        session.start(retry, 'codex', retry, {'observed': 'Controlled repair attempt.'})
        envelope['results'][0]['member'] = next_step['prepared']['members'][0]['member_key']
        session.complete(retry, json.dumps(envelope),
                         {'structured_output': provider.STRUCTURED_OUTPUT, 'structured_projection': 'codex-strict/1'})
        escalation = session.next()['structured_return_notices'][0]['episode']
        state = session.store.read()
        episode = state._episode(escalation)
        assert episode['structured_return']['local_only']
        assert any(point['ref'] == assignment for point in episode['members'])
        assert all(state.resolve(point['ref'], 'assignment')['owner']['question'] == 'what'
                   for point in episode['members']
                   if state.versions[point['ref']['version_id']]['kind'] == 'delivery.assignment')
        return
    notice, = next_step['structured_return_notices']
    assert notice['assignment'] == assignment and notice['phase'] == 'work'
    rejected, = notice['rejected']
    assert rejected['diagnostic']['rule'] == 'owner-blocked'
    assert rejected['diagnostic']['diagnostic'] == reason
    state = resumed.store.read()
    assert state._status(assignment)['validity'] == 'valid'
    assert state.structured_return_episodes[(assignment['version_id'], 'work')] == notice['episode']
    assert len([physical for physical in state.invocations.values() if physical['phase'] == 'work'
                and any(item['assignment'] == assignment for item in physical['members'])]) == 1


def test_historical_direct_question_termination_reports_exact_paused_reason(tmp_path):
    session, offer, member = _derived_question_setter_work(tmp_path)
    assignment = member['assignment']
    reason = 'Historical owner ended the mandate after a missing recovery boundary.'
    result = {'member': member['member_key'], 'kind': 'owner_action',
              'decision': {'action': 'terminate', 'subjects': [{'alias': 'assignment'}], 'reason': reason}}
    invocation = offer['invocation_id']
    session.start(invocation, 'codex', invocation, {'observed': 'Historical owner work.'})
    completed = session.complete(invocation, json.dumps({'format': provider.STRUCTURED_OUTPUT, 'results': [result]}),
                                 {'observed': 'Historical unprojected return.'})
    assert completed['status'] == 'returned'
    resumed = layered.LayeredSession.open(session.locator)
    state = resumed.store.read()
    decision, = [state._reference(identifier) for identifier, record in state.versions.items()
                 if record['kind'] == 'delivery.decision'
                 and record['content']['record']['message']['payload']['action'] == 'terminate']
    assert state._status(assignment)['validity'] == 'invalid'
    paused = resumed.next()
    assert paused['status'] == 'paused'
    waiting, = paused['procedure_waits']
    assert waiting['waiting'] == 'question_owner_required'
    assert waiting['terminated_questions'] == [
        {'question': 'what', 'assignment': assignment, 'decision': decision, 'reason': reason}]
    validator = jsonschema.Draft202012Validator(offer['prepared']['output_schema'])
    assert validator.is_valid({'format': provider.STRUCTURED_OUTPUT, 'results': [result]})


@pytest.mark.parametrize('corrected', [True, False])
def test_structured_reviewer_repairs_composite_criterion_or_pauses(tmp_path, corrected):
    from governed_structured_output import project_codex_schema

    session = _layer_session(tmp_path, aggregate_limit_ms=None)
    for _ in range(16):
        offered = session.next()
        assert offered['status'] == 'invoke'
        schema = next(iter(provider.member_output_schemas(
            offered['prepared']['model_view'], session.store._blob).values()))
        jsonschema.Draft202012Validator.check_schema(project_codex_schema(schema))
        packets = [member['packet'] for member in offered['prepared']['members']]
        state = session.store.read()
        if (packets[0]['execution']['phase'] == 'work'
                and state.resolve(packets[0]['assignment'], 'assignment')['responsibility'] == 'reviewer'):
            break
        _finish_offered(session, offered)
    else:
        pytest.fail('Did not reach the exact reviewer work mandate.')
    results = [_role_result(session, packet, state=state) for packet in packets]
    results[0]['verdict'] = 'rework_required'
    results[0]['findings'] = [{
        'logical_id': 'structured-finding', 'criterion_id': 'unit',
        'observation': 'The answer omits a measurable boundary.',
        'display_summary': 'A measurable boundary is missing.',
        'materials': [{'text': 'The boundary lacks a measurable threshold.'}],
        'evidence': [], 'limitations': []}]
    results[0]['findings'][0]['criterion_id'] = 'unit / another'

    def complete(step, payload_results, projection=False):
        invocation = step['invocation_id']
        payload = {'format': provider.STRUCTURED_OUTPUT, 'results': payload_results}
        session.start(invocation, 'codex', invocation, {'fixture': 'Observed independent start.'})
        raw = json.dumps(payload)
        capture = {'structured_output': provider.STRUCTURED_OUTPUT}
        if projection:
            capture['structured_projection'] = 'codex-strict/1'
            jsonschema.validate(payload, project_codex_schema(step['prepared']['output_schema']))
        session.complete(invocation, raw, capture)
        assert session.store.read().invocations[invocation]['raw_return_blob_id'] == lc.blob(raw.encode())

    complete(offered, results)
    state = session.store.read()
    assert [state.run_states[packet['run_id']] for packet in packets] == ['quarantined'] + ['returned'] * 5
    repair = session.next()
    assert repair['status'] == 'invoke'
    retry_packet, = [item['packet'] for item in repair['prepared']['members']]
    assert packets[0]['assignment'] == retry_packet['assignment']
    assert packets[0]['assessment_basis'] == retry_packet['assessment_basis']
    view, = repair['prepared']['model_view']['members']
    assert view['repair_input'] == results[0]
    assert any('/results/0/findings/0/criterion_id' in rule and '"allowed":["unit"]' in rule
               for rule in view['mandatory'])
    results[0]['member'] = retry_packet['member_key']
    if corrected:
        results[0]['findings'][0]['criterion_id'] = 'unit'
        jsonschema.validate({'format': provider.STRUCTURED_OUTPUT, 'results': results[:1]},
                            repair['prepared']['output_schema'])
        results[0]['findings'][0]['materials'] = [{'json_text': '{"measurable":false}'}]
    complete(repair, results[:1], projection=corrected)
    state = session.store.read()
    if not corrected:
        assert state.run_states[retry_packet['run_id']] == 'quarantined'
        paused = session.next()
        assert paused['status'] == 'paused'
        notice, = paused['structured_return_notices']
        assert [item['diagnostic']['allowed'] for item in notice['rejected']] == [['unit'], ['unit']]
        return
    assert state.run_states[retry_packet['run_id']] == 'returned'
    finding = next(record['content']['record'] for record in state.versions.values()
                   if record['logical_id'] == 'structured-finding')
    assignment = state.resolve(packets[0]['assignment'], 'assignment')
    assert finding['related'] == [
        {'slot_id': 'subject', 'refs': [packets[0]['assessment_basis']['subject']]},
        {'slot_id': 'criterion:unit', 'refs': [assignment['criteria']]}]
    assert session.store._blob(finding['material'][0]) == b'{"measurable":false}'
    reopened = layered.LayeredSession.open(session.locator)
    assert reopened.store.read().head == state.head
    assert any(event['kind'] == 'review' and event['payload']['verdict'] == 'rework_required'
               for event in state.events)


def test_procedure_proposal_cannot_commit_after_another_writer_advances(tmp_path):
    """Reject a stale scheduling snapshot at the current journal boundary."""
    session = _layer_session(tmp_path, aggregate_limit_ms=None)
    _finish_offered(session, session.next())
    _finish_offered(session, session.next())
    snapshot = session.store.read()
    procedures = [reference for reference in snapshot.procedures.values()
                  if snapshot.resolve(reference)['message']['payload']['kind'] == 'question']
    first, other = procedures[:2]
    expected = snapshot.procedure_next(first)
    assert expected['step'] == 'author'
    writer = layered.LayeredSession.open(session.locator)
    current = writer.workflow.advance(other)['completion']['receipt']['after_head']

    with pytest.raises(DispatchError) as stale:
        session.workflow._commit_procedure_step(snapshot, first, expected)
    assert stale.value.code == 'P_HEAD'
    assert session.store.read().head == current
    assert session.workflow.advance(first)['completion']['status'] == 'committed'


def _result_artifact(spec):
    fixtures = {'object': {'detail': 'Actual controlled observation.'},
                'array': [{'detail': 'Actual controlled observation.'}],
                'string': 'Actual controlled observation.'}
    fields = {field: fixtures[unit['datatype']] for unit in spec['blueprint']['semantic_units']
              if unit['category'] in {'required_information', 'conditional_information'}
              and unit.get('applicability') is True for field in unit['semantic_fields']}
    return {'contract_id': spec['artifact_id'], 'compiled_spec_hash': spec['compiled_spec_hash'],
            'context': spec['context'], 'artifact_id': 'controlled-report', 'semantic_units': fields}


def test_required_l6_artifact_is_pinned_before_dispatch(tmp_path):
    import content_spec
    spec = content_spec.ContentSpec(provider.ROOT).resolve('research-scientist:3')
    task = 'Produce the specified research JSON.'
    intent = lc.canonical({'protocol': 'jai.layered-task/1', 'task': task,
                           'result': {'contract_id': spec['artifact_id'], 'context': spec['context']}})
    session, created = layered.LayeredSession.create(
        tmp_path, 'required-artifact', intent, 'codex', 'source-artifact', single_member=True)
    offered = session.next()
    packet, = (item['packet'] for item in offered['prepared']['members'])
    session.start(offered['invocation_id'], 'codex', offered['invocation_id'], {'observed': 'Controlled fixture.'})
    state = session.store.read()
    assignment = state.resolve(created['entry']['assignment'], 'assignment')
    request, = [ref for ref in assignment['inherited'] if ref['logical_id'] == 'request']
    raw, = state.resolve(request, 'source')['material']
    assert session.store._blob(raw) == task.encode()
    requirement, = [ref for ref in assignment['inherited'] if ref['logical_id'] == 'native-result-contract']
    identity, compiled = state.resolve(requirement, 'source')['material']
    assert lc.loads(session.store._blob(compiled)) == spec
    actual = _result_artifact(spec)
    assert all(actual[key] == value for key, value in lc.loads(session.store._blob(identity)).items())
    context = packet['context']
    actual['producer'] = {'context_manifest': {'context': context, 'manifest_hash': packet['manifest_hash']},
                          'attestation': {'context': context, 'logical_id': 'controlled-result'}}
    material = session.store.put_blob(lc.canonical(actual))
    state._require_result_material({'material': [material]}, assignment, True, 'controlled-result', context)
    narrative = session.store.put_blob(b'A report will be produced later.')
    wrong = session.store.put_blob(lc.canonical({**actual, 'compiled_spec_hash': '0' * 64}))
    stub = session.store.put_blob(lc.canonical({**actual, 'semantic_units': {'scope': 'Placeholder scope.'}}))
    unattributed = session.store.put_blob(lc.canonical(_result_artifact(spec)))
    for rejected in ([narrative], [wrong], [stub], [unattributed], [material, material]):
        with pytest.raises(lc.ERROR, match='actual semantic JSON artifact'):
            state._require_result_material({'material': rejected}, assignment, True, 'controlled-result', context)
    forged = {**spec, 'compiled_spec_hash': '0' * 64}
    with pytest.raises(ValueError, match='installed registered contract'):
        layered.LayeredSession.create(
            tmp_path, 'invalid-result-contract', b'Fixture.', 'codex', 'fixture', result_spec=forged)
    ambiguous = lc.canonical({'protocol': 'jai.layered-task/1', 'task': task, 'result': {}})
    with pytest.raises(ValueError, match='requires a registered contract and context'):
        layered.LayeredSession.create(tmp_path, 'invalid-parent-intent', ambiguous, 'codex', 'fixture')


def test_bounded_question_resumes_and_exports_without_creating_layer_work(tmp_path):
    session, _ = layered.LayeredSession.create(
        tmp_path, 'bounded-question', b'Prepare and independently assess one source artifact.',
        'codex', 'source-artifact', single_member=True, entry_question='what')
    session = layered.LayeredSession.open(session.locator)
    phases = []
    expected_producer = None
    model = {'contract_id': 'synthetic-fixture', 'semantic_units': {'scope': 'Controlled material'}}
    for _ in range(6):
        offered = session.next()
        assert offered['status'] == 'invoke'
        member, = offered['prepared']['model_view']['members']
        assert member['owner']['question'] == 'what'
        phases.append(member['responsibility'])
        if member['phase'] == 'work' and member['responsibility'] in {'author', 'reviewer'}:
            work = _projected_json(session, member['resources']['procedure'])
            packet = offered['prepared']['members'][0]['packet']
            assert work['context_manifest'] == {'context': packet['context'],
                                                'manifest_hash': packet['manifest_hash']}
        if member['phase'] == 'work' and member['responsibility'] == 'author':
            invocation = offered['invocation_id']
            packet, = (item['packet'] for item in offered['prepared']['members'])
            session.start(invocation, 'codex', invocation, {'observed': 'Controlled source fixture.'})
            authored = _role_result(session, packet)
            authored['materials'] = [{'json': model}]
            expected_producer = {'logical_id': authored['logical_id'], 'context_manifest': work['context_manifest']}
            returned = session.complete(invocation, json.dumps({
                'format': 'jai.semantic-return/1', 'results': [authored]}),
                {'observed': 'Controlled exact return.'})
            assert returned['status'] == 'returned'
            continue
        if member['phase'] == 'work' and member['responsibility'] == 'reviewer':
            import content_spec
            assert list(work['reviewed_semantic_hashes'].values()) == [content_spec.canonical_hash(model)]
            assert work['subject_producer'] == expected_producer
        _finish_offered(session, offered)
    assert phases == ['setter', 'setter', 'author', 'author', 'reviewer', 'reviewer']
    stopped = session.next()
    assert stopped['status'] == 'waiting'
    result, = stopped['completed_results']
    assert result['layer'] == 1
    package = session.export_result(tmp_path / 'question-result', 'source-artifact', layer=1)
    assert package['subject'] == result['subject'] and package['qualified']
    assert package['material']
    import governed_domain
    adapter = governed_domain.GovernedDomain(session.store, [package['subject']])
    assert adapter.publication_status(model, operation='draft')['eligible']
    assert not adapter.publication_status(model, operation='release')['eligible']


def test_session_completes_six_layers_of_local_triads_and_adjacent_receiving_without_bookkeeping_models(tmp_path, monkeypatch):
    """Synthetic role returns exercise all six runtime layers, not model quality."""
    # Catalogue completeness has its own tests. This flow uses one complete real
    # specialty and unchanged instruction bytes through the actual enrollment.
    import content_spec
    library = content_spec.ContentSpec(provider.ROOT)
    spec = library.resolve('research-scientist:3')
    catalogue = lc.loads((provider.ROOT / 'roles.json').read_bytes())
    role = next(row for row in catalogue['roles'] if row['slug'] == 'software-engineer')
    original_skills = (provider.ROOT.parent / 'skills' if (provider.ROOT.parent / 'skills').is_dir()
                       else provider.ROOT / 'skills')
    instruction = (original_skills / role['skill'] / 'references' / (role['slug'] + '.md')).read_bytes()
    fixture_root = tmp_path / 'flow-catalogue'
    fixture_root.mkdir()
    (fixture_root / 'roles.json').write_bytes(lc.canonical({**catalogue, 'count': 1, 'roles': [role]}))
    target = fixture_root / 'skills' / role['skill'] / 'references' / (role['slug'] + '.md')
    target.parent.mkdir(parents=True)
    target.write_bytes(instruction)
    (fixture_root / 'content').symlink_to(library.base, target_is_directory=True)
    monkeypatch.setattr(provider, 'ROOT', fixture_root)
    session = _layer_session(tmp_path, aggregate_limit_ms=None, result_spec=spec)
    dispatcher = type(session.workflow.dispatcher)
    deliver = dispatcher._receiving_integration_review
    failed_offers = set()

    def omit_original(dispatch, state, point):
        if point['ref']['version_id'] not in failed_offers:
            return None
        return deliver(dispatch, state, point)

    monkeypatch.setattr(dispatcher, '_receiving_integration_review', omit_original)
    seen = []
    summary = 'The office service boundary covers individual files.'
    for ordinal in range(106):
        offered = session.next()
        if offered['status'] == 'waiting':
            break
        assert offered['status'] == 'invoke', (ordinal, offered)
        owner = offered['prepared']['model_view']['members'][0]['owner']
        prepared = offered['prepared']['members'][0]['packet']
        receiver_work = (offered['prepared']['model_view']['members'][0]['responsibility'] == 'receiver'
                         and prepared['execution']['phase'] == 'work')
        omitted = receiver_work and 'integration_review' not in prepared['assessment_basis']
        bound_integrator = (offered['prepared']['model_view']['members'][0]['responsibility'] == 'integrator'
                            and prepared['execution']['phase'] == 'work' and owner['layer'] == 1)
        final_artifact = (_result_artifact(spec) if owner['layer'] == 6
                          and prepared['execution']['phase'] == 'work'
                          and offered['prepared']['model_view']['members'][0]['responsibility'] == 'integrator' else None)
        packets, state = _finish_offered(session, offered, display_summary=summary if owner['layer'] == 1 else None,
                                         omitted_receiving_proof=omitted, bound_integrator=bound_integrator,
                                         final_artifact=final_artifact)
        if bound_integrator:
            bundle, = [event['payload']['candidate'] for event in state.events if event['kind'] == 'submission'
                       and state.resolve(event['payload']['candidate'], 'product')['assignment'] == prepared['assignment']]
            assignment = state.resolve(prepared['assignment'], 'assignment')
            expected = provider.assigned_reviewed_answers(assignment)
            assert len(expected) == 6
            record = state.resolve(bundle, 'product')
            links, = [relation['refs'] for relation in record['related'] if relation['slot_id'] == 'answers']
            assert links == expected
            view = offered['prepared']['model_view']['members'][0]
            given = _projected_json(session, view['resources']['inputs'])['reviewed_answers']
            assert {item['ref']['version_id'] for item in given} == {ref['version_id'] for ref in expected}
            cold = layered.LayeredSession.open(session.locator)
            assert cold.store.read().resolve(bundle, 'product')['related'] == record['related']
        if omitted:
            failed_offers.add(prepared['assessment_basis']['subject']['version_id'])
            if len(failed_offers) == 1:
                original = next(event['payload']['assessment'] for event in reversed(state.events)
                                if event['kind'] == 'handoff_acceptance')
                procedure = next(ref for ref in state.procedures.values()
                                 if state.procedure_steps.get(ref['version_id'], {}).get('receiver_entry', {})
                                 .get('resolved') == [prepared['assignment']])
                recovery = state.procedure_next(procedure)
                assert recovery['step'] == 'receiver_evidence_repair'
                _, handoff, _, proof = recovery['triggers']
                assert recovery['triggers'][2] == original
                assert state.procedure_next(procedure, live=False)['waiting'] == 'owner_required'
                expired = state._stage()
                lc._edit_entry(expired._use_changes, expired._key(proof), {})['use_until_ms'] = 1
                assert expired.procedure_next(procedure)['waiting'] == 'receiving_evidence_unavailable'
                assert expired._status(handoff)['validity'] == state._status(handoff)['validity']
                # Check general and mixed information requests against the same omitted packet.
                # The fork changes diagnostic records only and never writes the real history.
                assessment = state.resolve(original, 'assessment')
                marked, = assessment['findings']
                finding = state.resolve(marked, 'product')
                unmarked = {key: value for key, value in finding.items() if key != 'missing_evidence'}
                branch = state._stage()
                manifest = lc.record_manifest(state.engagement, 'default', 'unmarked-information', 'product', unmarked)
                identifier = lc.version_id(manifest)
                branch._index_version(identifier, manifest)
                branch.provenance[identifier] = state.provenance[marked['version_id']]
                unrelated = branch._reference(identifier)
                existing = state.versions[original['version_id']]
                for findings in ([unrelated], [marked, unrelated]):
                    branch._index_version(original['version_id'], {**existing, 'content': {
                        **existing['content'], 'record': {**assessment, 'findings': findings}}})
                    assert branch.procedure_next(procedure)['waiting'] == 'owner_required'
        assignment = state.resolve(packets[0]['assignment'], 'assignment')
        if assignment['responsibility'] == 'integration_reviewer':
            view = offered['prepared']['model_view']['members'][0]
            delivery = _projected_json(session, view['resources']['inputs'])
        if assignment['responsibility'] == 'integration_reviewer' and prepared['execution']['phase'] == 'selection':
            assert 'reviewed_answers' not in delivery
            assert not any('inputs.reviewed_answers' in instruction for instruction in view['mandatory'])
        if assignment['responsibility'] == 'integration_reviewer' and prepared['execution']['phase'] == 'work':
            assert any('the receiver would have to infer' in line for line in view['mandatory']) == (owner['layer'] == 6)
            basis, = [binding['refs'] for binding in assignment['inputs'] if binding['slot_id'] == 'reviewed_answers']
            subject = prepared['assessment_basis']['subject']
            bundle = state.resolve(subject, 'product')
            integrator = state.resolve(bundle['assignment'], 'assignment')
            assert len(basis) == 6 and basis == next(
                binding['refs'] for binding in integrator['inputs'] if binding['slot_id'] == 'reviewed_answers')
            assert set(ref['version_id'] for ref in basis) <= {
                item['ref']['version_id'] for item in prepared['manifest']}
            entitled = delivery['reviewed_answers']
            assert {item['question'] for item in entitled} == set(provider.QUESTIONS)
            assert {item['ref']['version_id'] for item in entitled} == {ref['version_id'] for ref in basis}
            for item in entitled:
                assert [resource['handle'] for resource in item['material']] == [
                    'resource:' + identifier for identifier in state.resolve(item['ref'], 'product')['material']]
        if assignment['responsibility'] == 'receiver' and packets[0]['execution']['phase'] == 'work':
            sending_layer = assignment['owner']['layer'] - 1
            sender = next(row for row in session.checkpoint()['progress']
                          if row['dimension'] is None and row['layer'] == sending_layer)
            assert sender['stage'] == 'handoff' and sender['disposition'] == 'pending'
            assert sender['wait_reason'] == 'receiving-acceptance-required'
        seen.extend((packet['execution']['phase'],
                     state.resolve(packet['assignment'], 'assignment')['responsibility'])
                    for packet in packets)
    else:
        pytest.fail('Six-layer progression exceeded 106 physical steps: ' + repr(session.checkpoint()))
    state = session.store.read()
    assert seen.count(('work', 'author')) == 36
    assert seen.count(('work', 'reviewer')) == 36
    assert seen.count(('work', 'integrator')) == 6
    assert seen.count(('work', 'integration_reviewer')) == 6
    assert seen.count(('work', 'receiver')) == 10
    assert len(failed_offers) == 5
    # Initial L1 coordinator was configured by _layer_session; no semantic
    # owner turns are needed for mechanical assignment/proof/basis operations.
    assert seen.count(('work', 'setter')) == 36 + 5
    products = [(state._reference(identifier), value['content']['record'])
                for identifier, value in state.versions.items() if value['kind'] == 'delivery.product']
    answers = [(ref, body) for ref, body in products if body['product_kind'] == 'answer']
    assert len(answers) == 36
    assert {(body['owner']['layer'], body['owner']['question']) for _, body in answers} == {
        (layer, question) for layer in range(1, 7) for question in provider.QUESTIONS}
    bundles = {body['owner']['layer']: ref for ref, body in products if body['product_kind'] == 'bundle'}
    assert set(bundles) == set(range(1, 7))
    work_item = state.resolve(bundles[6], 'product')['owner']['work_item']
    assert offered['completed_results'] == [
        {'work_item': work_item, 'layer': 6, 'subject': {'ref': bundles[6], 'use_scope': 'default'}}]
    destination = tmp_path / 'final-result'
    with pytest.raises(ValueError, match='Expected one completed L6'):
        session.export_result(destination, 'unknown-work-item')
    assert not destination.exists()
    with pytest.raises(ValueError, match='Result layer'):
        session.export_result(destination, work_item, layer=0)
    earlier = session.export_result(tmp_path / 'first-layer-result', work_item, layer=1)
    assert earlier['layer'] == 1
    assert earlier['subject'] == {'ref': bundles[1], 'use_scope': 'default'}
    exported = session.export_result(destination, work_item)
    assert exported['subject'] == {'ref': bundles[6], 'use_scope': 'default'}
    assert exported['qualified'] and not exported['release_eligible']
    artifact, = [lc.loads(session.store._blob(row['blob_id'])) for row in exported['material']]
    from governed_domain import GovernedDomain
    assert GovernedDomain(session.store, [exported['subject']]).verify(artifact['producer']['attestation'])
    assert lc.loads((destination / 'result.json').read_bytes()) == exported
    for row in exported['material']:
        assert (destination / row['path']).read_bytes() == session.store._blob(row['blob_id'])
    assert session.export_result(destination, work_item) == exported
    conflict = destination / exported['material'][0]['path']
    conflict.write_bytes(b'Conflicting file.')
    with pytest.raises(ValueError, match='conflicts with an existing file'):
        session.export_result(destination, work_item)
    assert conflict.read_bytes() == b'Conflicting file.'
    evaluate = lc.State.evaluate

    def unqualified_result(state, subject, *args, **kwargs):
        basis = evaluate(state, subject, *args, **kwargs)
        if subject == bundles[6]:
            return {**basis, 'qualified': False, 'accepted': False, 'release_eligible': False,
                    'reasons': [{'code': 'P_PROOF', 'message': 'Current proof is unavailable.'}]}
        return basis

    with monkeypatch.context() as qualification:
        qualification.setattr(lc.State, 'evaluate', unqualified_result)
        diagnostic = session.export_result(tmp_path / 'completed-but-unqualified', work_item)
    assert not diagnostic['qualified'] and not diagnostic['release_eligible']
    assert diagnostic['qualification_reasons'][0]['code'] == 'P_PROOF'
    assert all((body.get('display_summary') == summary) == (body['owner']['layer'] == 1)
               for _, body in answers)
    assert state.resolve(bundles[1], 'product')['display_summary'] == summary
    assert 'display_summary' not in state.resolve(bundles[2], 'product')
    for physical in state.invocations.values():
        if physical['phase'] == 'work' and physical['responsibility'] in {'author', 'integrator'}:
            assert physical['codec'] == (semantic.SUMMARY_CODEC if physical['layer'] == 1 else semantic.CODEC)
    progress = session.checkpoint()['progress']
    assert len(progress) == 42
    assert all(row['display_summary'] == summary for row in progress
               if row['layer'] == 1 and row['dimension'] is not None)
    integration = {row['layer']: row for row in progress if row['dimension'] is None}
    assert all(integration[layer]['disposition'] == 'accepted' for layer in range(1, 6))
    assert integration[6]['disposition'] == 'reviewed'
    proofs_by_subject = {}
    for proof in state.proofs.values():
        proofs_by_subject.setdefault(proof['subject']['version_id'], []).append(proof)
    for reference in [ref for ref, _ in answers] + list(bundles.values()):
        assert state._governing_input(state._point(reference), live=False)
        proofs = proofs_by_subject.get(reference['version_id'], [])
        assert len(proofs) == 1
        assert proofs[0]['subject'] == reference
        assessment = state.resolve(proofs[0]['proof'], 'assessment')
        assert assessment['verdict'] == 'supported'
        assert state._status(proofs[0]['proof'], proofs[0]['proof_use_scope']) == {
            'validity': 'valid', 'applicable': True}
        author_context = state.provenance[reference['version_id']]['context']
        reviewer_context = state.provenance[proofs[0]['proof']['version_id']]['context']
        author_run = state.resolve(author_context, 'context')['run_id']
        reviewer_run = state.resolve(reviewer_context, 'context')['run_id']
        assert state.run_details[author_run]['invocation_id'] != state.run_details[reviewer_run]['invocation_id']
    receiving = [proof for proof in state.proofs.values()
                 if state.resolve(proof['proof'], 'assessment')['assessment_kind'] == 'receiving']
    assert len(receiving) == 5
    for proof in receiving:
        handoff = state.resolve(proof['subject'], 'product')
        layer = handoff['owner']['layer']
        assert layer in range(1, 6)
        assert next(binding['refs'] for binding in handoff['related'] if binding['slot_id'] == 'bundle') == [bundles[layer]]
        assessment = state.resolve(proof['proof'], 'assessment')
        assert assessment['verdict'] == 'accepted'
        receiver = state.resolve(assessment['assignment'], 'assignment')
        assert receiver['owner']['layer'] == layer + 1
        receiver_unit = state.local_budget_status(assessment['assignment'])
        assert receiver_unit['state'] == 'idle' and receiver_unit['stage'] == 'receiver_complete'
        assert receiver_unit['remaining_ms'] > 0 and receiver_unit['deadline_ms'] is None
        future = state.local_budget_status(assessment['assignment'],
            receiver_unit['started_at_ms'] + receiver_unit['policy']['iteration_ms'] + 1)
        assert not future['due'] and future['remaining_ms'] == receiver_unit['remaining_ms']
        assert any(proof['subject'] in binding['refs'] for binding in receiver['inputs'])
        assert state._governing_input(state._point(proof['subject']), live=False)
    assert all(value['state'] == 'returned' for value in state.invocations.values())
    receiving_repairs = [steps['receiver_evidence_repair']
                         for steps in state.procedure_steps.values() if 'receiver_evidence_repair' in steps]
    assert len(receiving_repairs) == 5
    for step in receiving_repairs:
        _, handoff, original, review = step['triggers']
        prior = state.resolve(original, 'assessment')
        assert prior['verdict'] == 'information_required' and prior['subject'] == handoff
        assert len(prior['findings']) == 1
        assert state._status(prior['findings'][0])['validity'] != 'invalid'
        assert state._governing_input(state._point(review), live=False)
    final = state.evaluate(bundles[6])
    assert final['qualified'] and not final['accepted'] and not final['release_eligible']
    head = state.head
    replayed = lc.Store(session.store.path, session.store.engagement).read()
    assert replayed.head == head
    assert replayed.evaluate(bundles[6]) == final
    from governed_telemetry_report import report
    timeline = session.store.path.with_suffix('.telemetry.jsonl')
    rows = [json.loads(line) for line in timeline.read_text().splitlines()]
    projection = report(replayed, rows, observation='controlled-native-fixture')
    assert all(cell['current_result_ids'] for cell in projection['matrix'])
    assert projection['summary']['accepted_handoffs'] == 5
    assert projection['summary']['causes']['technical_handoff_repair'] == 5
    assert all(len(edge['offers'][0]['retained_answer_ids']) == 6 for edge in projection['handoffs'])
    assert projection['summary']['repeated_physical_turns'] == 5
    assert projection['summary']['critical_path']['runs']
    assert any(turn['durations_ns']['context_prepare'] is not None for turn in projection['turns'])
    destination = os.environ.get('JAI_TEST_LAYERED_TELEMETRY_REPORT')
    if destination:
        path = Path(destination)
        path.write_text(json.dumps(projection, indent=2) + '\n', encoding='utf-8')
        path.with_suffix('.events.jsonl').write_text(timeline.read_text(), encoding='utf-8')


def test_session_conditional_review_routes_actual_owner_without_positive_transfer(tmp_path):
    session = _layer_session(tmp_path)
    conditional = 'what'
    reviewed = False
    for _ in range(16):
        offered = session.next()
        assert offered['status'] == 'invoke', offered
        packets, state = _finish_offered(session, offered, conditional)
        if any(packet['execution']['phase'] == 'work'
               and state.resolve(packet['assignment'], 'assignment')['responsibility'] == 'reviewer'
               for packet in packets):
            reviewed = True
            break
    assert reviewed
    owner_work = session.next()
    assert owner_work['status'] == 'invoke', owner_work
    members = owner_work['prepared']['members']
    assert len(members) == 1
    packet = members[0]['packet']
    assigned = session.store.read().resolve(packet['assignment'], 'assignment')
    assert assigned['responsibility'] == 'setter'
    assert assigned['owner']['question'] == conditional
    assert packet['execution']['phase'] == 'work'
    procedure = session.store.read().procedures[(packet['assignment']['version_id'], 'default')]
    assert session.store.read().procedure_next(procedure)['waiting'] == 'owner_required'
    progress = {row['dimension']: row for row in session.checkpoint()['progress']}
    assert progress[conditional]['review_state'] == 'returned'
    assert progress[conditional]['result_ref'] is None
    assert progress[conditional]['disposition'] == 'prepared'
    for question in set(provider.QUESTIONS) - {conditional}:
        selected = progress[question]
        assert selected['disposition'] == 'selected'
        assert selected['candidate_state'] == selected['review_state'] == 'returned'
        assert session.store.read().resolve(selected['result_ref'], 'product')['owner']['question'] == question
        assert 'display_summary' not in selected
    session.stop(owner_work['invocation_id'], {'state': 'not-dispatched', 'observed': 'Actual owner discretion is required.'})


def test_work_evidence_projection_distinguishes_observations_from_source_citations():
    """The exact model-facing schema and purpose preserve the evidence/provenance split."""
    schema = lc.loads((provider.wire.PACKAGE / 'semantic-return.schema.json').read_bytes())
    documents = {'semantic-return.schema.json': schema,
                 'common.schema.json': lc.loads((provider.wire.PACKAGE / 'common.schema.json').read_bytes())}
    owner = {'layer': 1, 'work_item': 'backup', 'work_kind': 'question', 'question': 'what'}
    for role in ('author', 'measurement', 'reviewer', 'integration_reviewer', 'receiver'):
        assignment = {'responsibility': role, 'owner': owner}
        contract = provider._response_contract({'execution': {'phase': 'work'}}, assignment,
                                               {'owner': {'kind': 'controller', 'id': 'parent'}, 'obligations': []})
        assert 'observation products qualified before use' in contract['purpose']
        assert 'not request, criteria, assignment or source citations' in contract['purpose']
        assert 'Use []' in contract['purpose']
    for kind in ('author', 'measurement'):
        projected = provider._project_schema(schema['$defs'][kind], documents)
        description = projected['properties']['evidence']['description']
        assert 'observation products' in description and 'qualified before use' in description
        assert 'request, criteria, assignment or other source records' in description
        assert 'uses []' in description and 'provenance is already bound by the host' in description
    integrated = provider._project_schema(schema['$defs']['integrator'], documents)
    assert 'evidence' not in integrated['properties']
    contract = provider._response_contract({'execution': {'phase': 'work'}},
        {'responsibility': 'integrator', 'owner': owner},
        {'owner': {'kind': 'controller', 'id': 'parent'}, 'obligations': []})
    assert 'do not add an evidence field' in contract['purpose']
    assert 'Keep source citations in actual material' in contract['purpose']
    finding = provider._project_schema(schema['$defs']['reviewer'], documents)
    assert 'observation products' in json.dumps(finding)


@pytest.mark.parametrize('sabsa, supported, semantic_profile, reject_reviewer', [
    (False, True, False, False), (True, True, False, False),
    (True, False, False, False), (True, True, True, False),
    (True, True, True, True),
], ids=['layered', 'sabsa-row', 'unsupported-version', 'sabsa-content', 'quarantined-reviewer'])
def test_local_procedure_applies_entitled_specialist_only_to_its_exact_author(
        tmp_path, monkeypatch, sabsa, supported, semantic_profile, reject_reviewer):
    from test_governed_domain import DomainHarness
    from test_governed_routing import _enroll_fixture_scope
    from test_governed_sabsa_runtime import ContentHarness
    import governed_sabsa

    class ScopedContentHarness(DomainHarness, ContentHarness):
        pass

    fixed_now = time.time()
    monkeypatch.setattr(lc.time, 'time', lambda: fixed_now)
    host = (ScopedContentHarness if semantic_profile else DomainHarness)(tmp_path, monkeypatch)
    prepare = host.bootstrap_message
    target = host.owner('why' if semantic_profile else 'what', work_item='service-controls')
    fact = {}

    def enroll(**kwargs):
        request = prepare(**kwargs)
        reference, slug = _enroll_fixture_scope(host, request, 'service-controls', 1, owner=target,
            row_policy=lc._row_policy('left-to-right', {}) if sabsa else None,
            product_version=None if supported else 'unsupported-fixture-version')
        fact.update(ref=reference, slug=slug)
        return request

    monkeypatch.setattr(host, 'bootstrap_message', enroll)
    host.bootstrap(include_neighbor=True)
    session = layered.LayeredSession(host.store, {'protocol': 'jai.host-dispatch/1',
        'workers': [], 'destinations': [], 'tools': [],
        'limits': {'packet_bytes': 2097152, 'total_bytes': 8388608}},
        tmp_path / 'fixture-locator.json', single_member=True)
    session.workflow.entry('default', 'service-controls',
        [{'metric': 'elapsed_ms', 'unit': 'ms', 'ceiling': 60000}], int(fixed_now * 1000) + 180000)

    saw_author = False
    product = None
    reviewed = False
    for _ in range(24 if semantic_profile else 14):
        try:
            offered = session.next()
        except (lc.ERROR, DispatchError) as error:
            assert not supported and 'PRODUCT_SCOPE_MISMATCH' in str(error)
            state = host.store.read()
            author_refs = {
                state._reference(identifier)['version_id'] for identifier, entry in state.versions.items()
                if entry['kind'] == 'delivery.assignment'
                and entry['content']['record']['owner'] == target
                and entry['content']['record']['responsibility'] == 'author'
            }
            assert author_refs
            assert not any(identifier in author_refs for identifier, _ in state.execution_plans)
            assert not any(state.resolve(details['context'], 'context')['assignment']['version_id'] in author_refs
                           for details in state.run_details.values())
            return
        if semantic_profile and reviewed:
            state = lc.Store(host.store.path, host.store.engagement).read()
            report = governed_sabsa.assess(state, product)
            if report['substantive_complete']:
                assert report['basis']['qualified']
                assert not report['basis']['accepted']
                return
        assert offered['status'] == 'invoke', offered
        member, = offered['prepared']['members']
        packet = member['packet']
        state = host.store.read()
        assignment = state.resolve(member['assignment'], 'assignment')
        if assignment['owner'] == target and assignment['responsibility'] == 'reviewer':
            assert saw_author
            assert 'workflow_scope' not in assignment['routing']
            assert 'workflow_selection' not in packet['execution']
            if not semantic_profile:
                break
            assert product in next(slot['refs'] for slot in assignment['inputs']
                                   if slot['slot_id'] == 'assessed-subject')
        response = _role_result(session, packet, state=state)
        selecting_reviewer = (assignment['responsibility'] == 'reviewer'
                              and packet['execution']['phase'] == 'selection')
        if semantic_profile and selecting_reviewer and not reject_reviewer:
            lighter = next(item for item in packet['execution']['availability']
                           if item['provider'] == 'codex' and item['workload_class'] == 'light')
            response.update(workload_class='light', model_selector=lighter['model_selector'])
        if assignment['owner'] == target and assignment['responsibility'] == 'author':
            assert assignment['routing']['workflow_scope'] == fact['ref']
            if packet['execution']['phase'] == 'selection':
                assert supported and packet['execution']['workflow_selection']['eligible'] == [fact['slug']]
                view = offered['prepared']['model_view']['members'][0]
                schema = _projected_json(session, view['resources']['member_semantic_contract'])
                choices = schema['properties']['results']['items']['properties']['specialties']
                assert choices['items'] == {'enum': [fact['slug']]}
                assert choices['maxItems'] == 1
                unscoped = {key: value for key, value in assignment.items() if key != 'procedure_task'}
                unscoped['routing'] = {'policy': assignment['routing']['policy']}
                with pytest.raises(lc.ERROR, match='requires its exact scoped author procedure'):
                    state.assignment_routing(unscoped)
                with pytest.raises(lc.ERROR, match='must be derived by the host'):
                    state._assignment_mandate({}, {}, state.resolve(assignment['issued_under'], 'assignment'),
                                              assignment, False, member['assignment']['logical_id'])
                response['specialties'] = [fact['slug']]
                saw_author = True
            else:
                cold = lc.Store(host.store.path, host.store.engagement).read()
                execution = cold.context_execution(cold.resolve(member['context'], 'context'))
                assert execution['specialties'] == [fact['slug']]
                if semantic_profile:
                    response['materials'] = [{'json': host.semantic(private=False)}]
        else:
            assert 'workflow_scope' not in assignment['routing']
        if not sabsa and response.get('procedure', {}).get('kind') == 'layer':
            response['procedure']['specification']['question_dependencies'] = {
                question: [] if question == 'what' else ['what'] for question in provider.QUESTIONS}
        invocation = offered['invocation_id']
        session.start(invocation, 'codex', invocation, {'fixture': 'Offline native execution'})
        returned = session.complete(invocation, json.dumps(
            {'format': 'jai.semantic-return/1', 'results': [response]}), {'fixture': 'Offline return'})
        assert returned['status'] == 'returned', returned
        if reject_reviewer and selecting_reviewer:
            import professional_review

            run_id = packet['run_id']
            warm = host.store.read()
            reviewer_id = member['assignment']['version_id']
            assert warm.run_states[run_id] == 'quarantined'
            assert not any(identifier == reviewer_id for identifier, _ in warm.execution_plans)

            def unavailable_rules():
                pytest.fail('Cold quarantine recovery consulted the current installed review rules.')

            with monkeypatch.context() as offline:
                offline.setattr(professional_review, '_canonical_rules', unavailable_rules)
                cold = lc.Store(host.store.path, host.store.engagement).read()
            assert cold.run_states[run_id] == 'quarantined'
            assert not any(identifier == reviewer_id for identifier, _ in cold.execution_plans)
            assert cold.head == warm.head

            transactions = lc._parse_transactions(host.store.path.read_bytes())
            for index, transaction in enumerate(transactions):
                effects = transaction['operations'][0]['data']['effects']
                quarantine = next((effect for effect in effects if effect['op'] == 'quarantine'
                                   and effect['run_id'] == run_id), None)
                if quarantine is not None:
                    break
            else:
                pytest.fail('The native selection did not record its quarantine.')
            quarantine['reason'] += ' Altered diagnostic.'
            transaction['hash'] = lc._transaction_hash(transaction)
            with pytest.raises(lc.ERROR, match='Persisted effects differ from the exact derived transition'):
                lc.replay(transactions[:index + 1], blob_reader=host.store._blob)
            return
        if semantic_profile and assignment['owner'] == target and packet['execution']['phase'] == 'work':
            state = host.store.read()
            if assignment['responsibility'] == 'author':
                product, = (event['payload']['candidate'] for event in state.events
                            if event['kind'] == 'submission'
                            and state.resolve(event['payload']['candidate'], 'product')['assignment']
                            == member['assignment'])
                assert not governed_sabsa.assess(state, product)['substantive_complete']
                record = state.resolve(product, 'product')
                with pytest.raises(lc.ERROR, match='requires typed semantic material'):
                    governed_sabsa.validate_product(state, {**record, 'material': [host.material('Plain text')]})
            elif assignment['responsibility'] == 'reviewer':
                reviewed = True
    else:
        detail = governed_sabsa.assess(host.store.read(), product) if reviewed else 'review not returned'
        pytest.fail(f'Scoped question did not complete: {detail}')


@pytest.mark.parametrize('carrier', ['claude', 'codex'])
@pytest.mark.parametrize('legacy', [True, False], ids=['legacy', 'standalone'])
def test_named_specialist_reference_is_deferred_and_scoped(tmp_path, monkeypatch, carrier, legacy):
    """Replay a role reference with legacy or attributable standalone routing."""
    from tools.compose_role_library import compose

    compilation = compose(Path(__file__).resolve().parents[1])
    for name, raw in compilation.files.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
    runtime = tmp_path / '.ai/runtime'
    manifest_path = runtime / 'role-composition.json'
    manifest = lc.loads(manifest_path.read_bytes())
    if legacy:
        for role in manifest['roles'].values():
            role.pop('context_sections', None)
        manifest_path.write_bytes(lc.canonical(manifest))
    monkeypatch.setattr(provider, 'ROOT', runtime)
    now = [time.time()]
    monkeypatch.setattr(lc.time, 'time', lambda: now[0])
    owner = {'layer': 1, 'work_kind': 'question', 'question': 'how', 'work_item': 'backup'}
    knowledge_scopes = () if legacy else (lc.canonical({
        'owner': owner, 'knowledge_targets': [
            {'product': ['ibm-qradar-siem'], 'activity': ['siem-source-onboarding']},
        ],
    }),)
    session = _layer_session(tmp_path / 'engagement', carrier=carrier, knowledge_scopes=knowledge_scopes)
    store = session.store
    slug = 'qradar-siem-specialist'
    name = 'knowledge/products/ibm/qradar-siem/log-source-integration/qradar-source-evidence.md'
    handle = f'role-reference:{slug}:{name}'
    projection = next(path for path in compilation.files if path.endswith(name))
    captured = compilation.files[projection]

    selecting = session.next()
    invocation = selecting['invocation_id']
    members = selecting['prepared']['members']
    target = members[0]['assignment']
    session.start(invocation, carrier, invocation, {'fixture': 'Offline selection'})
    with pytest.raises(DispatchError, match='outside the exact input manifest'):
        session.request(invocation, members[0]['member_key'],
                        {'id': 'unselected', 'operation': 'read', 'handle': handle})
    results = [_choice(member['packet'], carrier) for member in members]
    results[0]['specialties'] = [slug]
    session.complete(invocation, json.dumps({'format': 'jai.semantic-return/1', 'results': results}),
                     {'fixture': 'Controlled offline selection'})
    offered = session.next()
    invocation = offered['invocation_id']
    prepared = offered['prepared']
    member = next(item for item in prepared['members'] if item['assignment'] == target)
    sibling = next(item for item in prepared['members'] if item['assignment'] != target)
    if not legacy:
        state = store.read()
        assignment = state.resolve(member['assignment'], 'assignment')
        assert assignment['owner'] == owner
        assert state.assignment_routing(assignment)['knowledge_scope']['knowledge_targets'] == [
            {'product': ['ibm-qradar-siem'], 'activity': ['siem-source-onboarding']},
        ]
        assert 'workflow_scope' not in assignment['routing']
        assert not any(item['ref']['logical_id'].startswith('question-knowledge-scope:')
                       for item in member['packet']['manifest'])
        assert 'supported-fix-level' not in member['packet']['execution']['instructions'][0]['text']
    expected_references = {handle: lc.blob(captured)}
    if legacy:
        # A legacy, unclassified enrollment retains every optional reference
        # declared for the selected role. The current QRadar role also inherits
        # the Zero Trust method; those references must remain available.
        expected_references = {
            'role-reference:' + slug + ':' + section['projection_path'].split('/references/', 1)[1]:
                lc.blob(compilation.files[section['projection_path']])
            for module in manifest['roles'][slug]['modules'] for section in module['sections']
            if section['delivery'] == 'optional'
        }
        assert handle in expected_references
    assert member['packet']['execution']['deferred_references'] == expected_references
    view = lc.loads(store._blob(member['host_delivery']['prompt_blob_id']))
    workforce = lc.loads(store._blob(view['resources']['workforce']['handle'].removeprefix('resource:')))
    assert workforce['deferred_references'] == [
        {'handle': key, 'path': key.split(':', 2)[2]} for key in sorted(expected_references)]
    assert captured not in lc.canonical(prepared)
    assert 'catalogue' not in view['resources']
    delivery = lc.loads(store._blob(member['host_delivery']['manifest_blob_id']))
    assert [entry['label'] for entry in delivery['resources']
            if entry['label'].startswith('Exact professional instruction:')] == [
                'Exact professional instruction: qradar-siem-specialist']
    session.start(invocation, carrier, invocation, {'fixture': 'Offline work'})
    (tmp_path / projection).write_bytes(b'Changed installation bytes.')
    cold = layered.LayeredSession.open(session.locator)
    request = {'id': 'reference-read', 'operation': 'read', 'handle': handle}
    response = cold.request(invocation, member['member_key'], request)
    assert base64.b64decode(response['result']['data']) == captured
    with pytest.raises(DispatchError, match='outside the exact input manifest') as foreign:
        cold.request(invocation, sibling['member_key'], dict(request, id='different-member'))
    assert foreign.value.code == 'P_SCOPE'
    other_handle = ('role-reference:splunk-enterprise-security-specialist:knowledge/products/splunk/'
                    'enterprise-security/log-source-integration/enterprise-security-evidence.md')
    with pytest.raises(DispatchError, match='outside the exact input manifest'):
        cold.request(invocation, member['member_key'], dict(request, id='wrong-role', handle=other_handle))
    context = cold.store.read().resolve(member['context'], 'context')
    now[0] = (context['expires_at_ms'] + 1) / 1000
    with pytest.raises((lc.ERROR, DispatchError), match='expired|current|allowance') as denied:
        cold.request(invocation, member['member_key'], dict(request, id='expired-reference'))
    assert denied.value.code == 'P_STATE'


@pytest.mark.parametrize('carrier', ['claude', 'codex'])
@pytest.mark.parametrize(('handoff', 'path', 'work_item', 'product', 'specialist'), [
    ('service-retirement-and-decommission:5', 'authorised-retirement', 'retirement', 'keycloak',
     'keycloak-workforce-identity-specialist'),
    ('vulnerability-to-remediation:6', 'planned/application-dependency', 'dependency-fix', 'java-se',
     'java-software-engineering-specialist'),
    ('production-change:1', 'normal/application', 'application-change', 'java-se',
     'java-software-engineering-specialist'),
    ('source-to-contract-to-service:5', 'competitive', 'erp-sourcing', 'sap-cloud-erp',
     'sap-cloud-erp-application-architect'),
], ids=['keycloak', 'java', 'java-conjunction', 'sap-conjunction'])
def test_profiled_workflow_native_entry_preserves_carrier_and_exact_work(
        tmp_path, monkeypatch, carrier, handoff, path, work_item, product, specialist):
    """Use ordinary entry, exact policy and scope inputs, then exercise the existing chooser."""
    import shutil

    import content_workflow
    from tools.compose_role_library import compose
    from tools.generate_content_workflows import stage_specialist_profiles
    from workflow_specialist_profiles import (PROFILE_PROTOCOL, effective_obligations,
        profile_for, role_revision)

    root = Path(__file__).resolve().parents[1]
    composition = compose(root)
    roles = {row['slug']: row for row in composition.registry['roles']}
    catalog = content_workflow.load_bindings(root)
    row = next(item for item in catalog['bindings'] if item['handoff_id'] == handoff)
    binding = row['variant_bindings'][path]
    contracts = {item['id']: item for item in lc.loads(
        (root / '.ai/runtime/artifacts/contracts/role-deliverables.v3.json').read_bytes())['contracts']}
    required = [contracts[identity] for identity in binding['contract_ids']]
    contract = required[0] if len(required) == 1 else required
    profile = {'id': work_item, 'version': '1',
               'definition': profile_for(row, binding, roles[binding['producer_role']], contract)}
    _, units = effective_obligations(row, binding)
    deployment = {'edition': 'fixture', 'version': 'fixture-1', 'deployment': 'offline'}
    mapping = {'profile': profile['id'], 'version': profile['version'], 'profile_digest': lc._hash(profile),
               'slug': specialist, 'role_revision': role_revision(roles[specialist], lc.blob(composition.instructions[specialist])),
               'author': 'fixture-author', 'product': product, 'deployments': [deployment],
               'covered_units': list(units.values())}
    review = {'reviewer': 'fixture-independent-reviewer', 'decision': 'approved', 'mapping_digest': lc._hash(mapping)}
    source = {'protocol': PROFILE_PROTOCOL, 'profiles': [profile], 'receipts': [review],
              'mappings': [{**mapping, 'review_receipt': lc._hash(review)}],
              'endpoints': [{'handoff': row['handoff_id'], 'path': path, 'endpoint': 'producer',
                             'profile': profile['id'], 'version': profile['version'], 'mode': 'required-specialist'}]}
    source_path = tmp_path / 'profile-source.json'
    source_path.write_bytes(lc.canonical(source))
    policy = stage_specialist_profiles(root, source_path)
    policy_path = tmp_path / 'policy.json'
    policy_path.write_bytes(lc.canonical(policy))
    package = tmp_path / 'package'
    runtime = package / '.ai/runtime'
    shutil.copytree(root / '.ai/runtime', runtime, ignore=shutil.ignore_patterns('__pycache__'))
    for name, raw in composition.files.items():
        target = package / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
    assert content_workflow.load_bindings(package, specialist_policy=policy_path) == policy['catalogue']
    monkeypatch.setattr(provider, 'ROOT', runtime)
    now = time.time()
    monkeypatch.setattr(lc.time, 'time', lambda: now)
    owner = {'layer': 1, 'work_kind': 'question', 'question': 'what', 'work_item': work_item}
    activity = {'retirement': 'identity-runtime-change', 'dependency-fix': 'java-implementation',
                'application-change': 'java-api-documentation', 'erp-sourcing': 'erp-capability-fit'}[work_item]
    scope = {'workflow_catalogue': policy['catalogue']['catalog_hash'], 'work_item': work_item,
             'handoff': row['handoff_id'], 'path': path, 'endpoint': 'producer',
             'mode': 'compatible-specialization', 'product_scope': {'product': product, **deployment},
             'knowledge_scope': {'activity': [activity]}, 'procedure_owner': owner}
    if work_item == 'dependency-fix':
        scope['knowledge_scope'] = {'product': [product]}
        scope['discover_knowledge'] = True

    def follow(scoped):
        profile_options = {'workflow_policy': lc.canonical(policy),
                           'workflow_scopes': (lc.canonical(scope),)} if scoped else {}
        session, _ = layered.LayeredSession.create(tmp_path / ('profile' if scoped else 'exact'),
            'run', b'Prepare the assigned evidence.', carrier, work_item, single_member=True,
            sabsa_row_mode='left-to-right', **profile_options)
        measurements = []
        author_assignment = None
        for _ in range(24):
            offered = session.next()
            invocation = offered['invocation_id']
            descriptor = offered['prepared']
            member, = descriptor['members']
            packet = member['packet']
            state = session.store.read()
            assignment = state.resolve(member['assignment'], 'assignment')
            phase = packet['execution']['phase']
            measurements.append(len(lc.canonical(descriptor['invocation'])))
            if assignment['owner'] == owner and assignment['responsibility'] == 'author' and phase == 'work':
                assert member['assignment'] == author_assignment
                assert packet['execution']['specialties'] == [specialist if scoped else binding['producer_role']]
                prompt_bytes = session.store._blob(member['host_delivery']['prompt_blob_id'])
                view = lc.loads(prompt_bytes)
                workforce_bytes = session.store._blob(
                    view['resources']['workforce']['handle'].removeprefix('resource:'))
                if scoped:
                    session.start(invocation, carrier, invocation, {'fixture': 'Offline profiled work'})
                    reopened = layered.LayeredSession.open(session.locator)
                    if work_item == 'dependency-fix':
                        assert not packet['execution'].get('deferred_references')
                        lookup = packet['execution']['knowledge_lookup']
                        result = reopened.request(invocation, member['member_key'],
                            {'id': 'lookup-knowledge', 'operation': 'read', 'handle': lookup})
                        raw_lookup = base64.b64decode(result['result']['data'])
                        entries = lc.loads(raw_lookup)['references']
                        assert len(raw_lookup) <= 2048 and len(entries) <= 8
                        references = {entry['handle']: None for entry in entries}
                        assert any(name.endswith('/jdk-compatibility.md') for name in references)
                        assert not any('keycloak' in name for name in references)
                    else:
                        references = packet['execution']['deferred_references']
                    if product == 'keycloak':
                        assert len(references) == 1
                    if activity == 'java-api-documentation':
                        assert {handle.rsplit('/', 1)[1] for handle in references} == {'api-documentation.md'}
                        assert 'logging-evidence.md' not in packet['execution']['instructions'][0]['text']
                        assert 'performance-evidence.md' not in packet['execution']['instructions'][0]['text']
                        denied = ('role-reference:java-software-engineering-specialist:knowledge/'
                                  'products/oracle/java-se/professional-engineering/performance-evidence.md')
                        with pytest.raises(DispatchError, match='outside the exact input manifest'):
                            reopened.request(invocation, member['member_key'], {
                                'id': 'excluded-sibling-knowledge', 'operation': 'read', 'handle': denied,
                            })
                    handle = next(iter(references))
                    data = reopened.request(invocation, member['member_key'],
                        {'id': 'approved-reference', 'operation': 'read', 'handle': handle})
                    raw = base64.b64decode(data['result']['data'])
                    if work_item == 'dependency-fix':
                        name = handle.split(':', 2)[2]
                        assert raw == next(value for path, value in composition.files.items() if path.endswith(name))
                    else:
                        assert lc.blob(raw) == references[handle]
                    cold = lc.Store(session.store.path, session.store.engagement).read()
                    execution = cold.context_execution(cold.resolve(member['context'], 'context'), live=False)
                    assert execution['specialties'] == [specialist]
                    assert execution['workflow_selection']['binding']['profile']['profile_digest'] == lc._hash(profile)
                    if len(required) > 1:
                        import governed_domain

                        pins = execution['workflow_selection']['binding']['contract']['contracts']
                        assert [pin['id'] for pin in pins] == binding['contract_ids']
                        assert [pin['digest'] for pin in pins] == [lc._hash(item) for item in required]
                        response = _role_result(session, packet, state=cold)
                        native = cold.run_details[cold.resolve(member['context'], 'context')['run_id']]['native']
                        manifest = {'context': member['context'], 'manifest_hash': native['manifest_hash']}
                        workforce = lc.loads(workforce_bytes)
                        assert workforce['required_workflow_outputs']['context_manifest'] == manifest
                        assert workforce['required_workflow_outputs']['contract_set']['contracts'] == pins
                        output_tokens = [{'context': member['context'], 'logical_id': response['logical_id'],
                                          'contract_id': pin['id']} for pin in pins]
                        response['materials'] = [{'json': {'contract_id': token['contract_id'],
                            'producer': {'attestation': token, 'context_manifest': manifest}}}
                            for token in output_tokens]
                        completed = session.complete(invocation, json.dumps({'format': 'jai.semantic-return/1',
                            'results': [response]}), {'fixture': 'Both scoped outputs in one native return'})
                        assert completed['status'] == 'returned'
                        versions = completed['completion']['receipt']['created_versions']
                        artifact = next(ref for ref in versions if ref['logical_id'] == response['logical_id'])
                        adapter = governed_domain.GovernedDomain(lc.Store(session.store.path, session.store.engagement),
                            [{'ref': artifact, 'use_scope': assignment['use_scope']}])
                        with adapter.action():
                            captured = adapter._materials(adapter.producers[0])
                        assert [token for _, token, _, _ in captured] == output_tokens
                    assert len(execution['snapshot']['catalogue']['roles']) == composition.registry['count']
                    operations = execution['allowed_operations']
                else:
                    operations = state.context_execution(state.resolve(member['context'], 'context'))['allowed_operations']
                delivery_manifest = session.store._blob(member['host_delivery']['manifest_blob_id'])
                resource_bytes = sum(item['byte_length'] for item in lc.loads(delivery_manifest)['resources'])
                return measurements, operations, (len(prompt_bytes), len(delivery_manifest), resource_bytes)
            if phase == 'selection':
                response = _choice(packet, carrier)
                if assignment['owner'] == owner and assignment['responsibility'] == 'author':
                    author_assignment = member['assignment']
                if packet['execution'].get('workflow_selection'):
                    assert assignment['owner'] == owner
                    assert assignment['responsibility'] == 'author'
                    response['specialties'] = packet['execution']['workflow_selection']['eligible']
                    assert response['specialties'] == [specialist]
                elif assignment['owner'] == owner and assignment['responsibility'] == 'author':
                    response['specialties'] = [binding['producer_role']]
            else:
                response = _role_result(session, packet, state=state)
            session.start(invocation, carrier, invocation, {'fixture': 'Offline progression'})
            completed = session.complete(invocation, json.dumps({'format': 'jai.semantic-return/1',
                'results': [response]}), {'fixture': 'Offline return'})
            assert completed['status'] == 'returned'
        pytest.fail('The normal author work was not issued.')

    baseline, baseline_operations, baseline_context = follow(False)
    candidate, candidate_operations, candidate_context = follow(True)
    assert candidate_operations == baseline_operations
    if product != 'sap-cloud-erp':
        assert candidate_operations == ['materialize', 'measure', 'propose', 'read']
    assert len(baseline) == len(candidate)
    print(f'{carrier}: {len(candidate)} prepared intents; baseline bytes {baseline}; profile bytes {candidate}')
    print(f'{carrier}: author prompt, delivery manifest and resource bytes {baseline_context} baseline, '
          f'{candidate_context} specialized')


@pytest.mark.parametrize('carrier', ['claude', 'codex'])
def test_legacy_installed_zero_trust_guidance_is_prepared_and_replayed_offline(tmp_path, monkeypatch, carrier):
    """Keep the legacy reference snapshot readable after the classification migration."""
    from test_installer import ROOT, installer

    root = tmp_path / 'install'
    house, claude, codex = (root / name for name in ('house', 'claude', 'codex'))
    registry = json.loads((ROOT / '.ai/runtime/models/model-registry.json').read_text())
    # Reconstruct the historical installed layout before stripping classification metadata.
    with monkeypatch.context() as legacy_install:
        legacy_install.setattr(installer, '_project_role_library', installer._project_infrastructure_guidance)
        outputs, _ = installer.desired_outputs(ROOT, [carrier], house, claude, codex, registry)
    assert str(house / 'role-composition.json') not in outputs
    for name, raw in outputs.items():
        path = Path(name)
        if path.is_relative_to(house):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
    guidance_path = house / 'knowledge/infrastructure-role-guidance.json'
    guidance = json.loads(guidance_path.read_bytes())
    for overlay in guidance['roles'].values():
        overlay.pop('context_sections', None)
    guidance_path.write_text(json.dumps(guidance), encoding='utf-8')
    now = time.time()
    monkeypatch.setattr(lc.time, 'time', lambda: now)
    slug = 'network-architect'

    def prepare(path, selected=slug):
        session = _layer_session(path, single_member=True, carrier=carrier)
        selection = session.next()
        invocation = selection['invocation_id']
        members = selection['prepared']['members']
        choices = [_choice(member['packet'], carrier) for member in members]
        choices[0]['specialties'] = [selected]
        session.start(invocation, carrier, invocation, {'fixture': 'Offline selection'})
        session.complete(invocation, json.dumps({'format': 'jai.semantic-return/1', 'results': choices}),
                         {'fixture': 'Offline selection result'})
        work = session.next()
        member = work['prepared']['members'][0]
        delivery = member['host_delivery']
        manifest = lc.loads(session.store._blob(delivery['manifest_blob_id']))
        byte_count = sum(len(session.store._blob(item['blob_id'])) for item in manifest['resources'])
        snapshot = session.store.read()
        return session, work, manifest, byte_count, len(snapshot.invocations)

    _, baseline_work, _, baseline_bytes, baseline_count = prepare(tmp_path / 'baseline')
    monkeypatch.setattr(provider, 'ROOT', house)
    session, work, manifest, installed_bytes, installed_count = prepare(tmp_path / 'installed')
    resources = [session.store._blob(item['blob_id']) for item in manifest['resources']]
    trigger = b'The assignment asks for enterprise Zero Trust design, migration or independent assessment'
    guidance = b'Version the baseline of actual assets, human and non-human identities'
    assert any(trigger in raw for raw in resources)
    assert all(guidance not in raw for raw in resources)
    assert installed_count == baseline_count
    assert 'catalogue' not in work['prepared']['model_view']['members'][0]['resources']
    instruction_labels = [item['label'] for item in manifest['resources']
                          if item['label'].startswith('Exact professional instruction:')]
    assert instruction_labels == ['Exact professional instruction: network-architect']
    assert installed_bytes > baseline_bytes
    assert installed_bytes < session.workflow.dispatcher.config['limits']['total_bytes']
    before = session.store.read().head
    reopened = layered.LayeredSession.open(session.locator)
    assert reopened.prepare(work['invocation_id'])['invocation'] == work['prepared']['invocation']
    assert reopened.store.read().head == before
    member = work['prepared']['members'][0]
    handle = next(name for name in member['packet']['execution']['deferred_references']
                  if name.endswith('/resource-access.md'))
    invocation = work['invocation_id']
    reopened.start(invocation, carrier, invocation, {'fixture': 'Offline scoped work'})
    requested = reopened.request(invocation, member['member_key'],
                                 {'id': 'applicable-reference', 'operation': 'read', 'handle': handle})
    assert guidance in base64.b64decode(requested['result']['data'])
    unrelated_session, unrelated, _, _, unrelated_count = prepare(tmp_path / 'unrelated', 'software-engineer')
    unrelated_member = unrelated['prepared']['members'][0]
    assert unrelated_member['packet']['execution']['specialties'] == ['software-engineer']
    assert not unrelated_member['packet']['execution'].get('deferred_references')
    assert unrelated_count == installed_count
    unrelated_invocation = unrelated['invocation_id']
    unrelated_session.start(unrelated_invocation, carrier, unrelated_invocation,
                            {'fixture': 'Offline unrelated work'})
    with pytest.raises(DispatchError, match='outside the exact input manifest'):
        unrelated_session.request(unrelated_invocation, unrelated_member['member_key'],
                                  {'id': 'unrelated-reference', 'operation': 'read', 'handle': handle})
    prompt_key = 'message' if carrier == 'codex' else 'prompt'
    baseline_prompt = baseline_work['prepared']['invocation']['arguments'][prompt_key].encode()
    installed_prompt = work['prepared']['invocation']['arguments'][prompt_key].encode()
    assert guidance not in installed_prompt
    assert trigger not in installed_prompt
    print(f'{carrier}: prepared resource bytes {baseline_bytes} -> {installed_bytes}, '
          f'initial prompt bytes {len(baseline_prompt)} -> {len(installed_prompt)}, '
          f'invocations {baseline_count} -> {installed_count}')


@pytest.mark.parametrize('carrier', ['claude', 'codex'])
def test_classified_installed_role_limits_carrier_and_broker(tmp_path, monkeypatch, carrier):
    """Replay a classified role and deny a guessed excluded knowledge handle."""
    from test_installer import ROOT, installer

    house, claude, codex = (tmp_path / name for name in ('house', 'claude', 'codex'))
    registry = json.loads((ROOT / '.ai/runtime/models/model-registry.json').read_text())
    outputs, _ = installer.desired_outputs(ROOT, [carrier], house, claude, codex, registry)
    for name, raw in outputs.items():
        path = Path(name)
        if path.is_relative_to(house):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(raw)
    guidance_path = house / 'knowledge/infrastructure-role-guidance.json'
    guidance = json.loads(guidance_path.read_bytes())
    slug = 'network-architect'
    relative = f'skills/it-roles-architecture/references/{slug}.md'
    overlay = guidance['roles'][relative]
    installed = (house / relative).read_bytes()
    reference = next(name for name in overlay['references'] if name.endswith('/resource-access.md'))
    expected_instruction = installed
    for section in reversed(overlay['context_sections']):
        expected_instruction = expected_instruction[:section['start']] + expected_instruction[section['end']:]
    monkeypatch.setattr(provider, 'ROOT', house)
    now = time.time()
    monkeypatch.setattr(lc.time, 'time', lambda: now)

    session = _layer_session(tmp_path / 'work', single_member=True, carrier=carrier)
    selection = session.next()
    invocation = selection['invocation_id']
    choices = [_choice(member['packet'], carrier) for member in selection['prepared']['members']]
    choices[0]['specialties'] = [slug]
    session.start(invocation, carrier, invocation, {'fixture': 'Offline selection'})
    session.complete(invocation, json.dumps({'format': 'jai.semantic-return/1', 'results': choices}),
                     {'fixture': 'Offline selection result'})
    work = session.next()
    member = work['prepared']['members'][0]
    delivery = member['host_delivery']
    manifest = lc.loads(session.store._blob(delivery['manifest_blob_id']))
    instruction, = [item for item in manifest['resources']
                    if item['label'] == f'Exact professional instruction: {slug}']
    assert session.store._blob(instruction['blob_id']) == expected_instruction
    prompt = session.store._blob(delivery['prompt_blob_id'])
    assert reference.encode() not in prompt
    assert 'deferred_references' not in member['packet']['execution']
    reopened = layered.LayeredSession.open(session.locator)
    invocation = work['invocation_id']
    assert reopened.prepare(invocation)['invocation'] == work['prepared']['invocation']
    reopened.start(invocation, carrier, invocation, {'fixture': 'Offline scoped work'})
    with pytest.raises(DispatchError, match='outside the exact input manifest'):
        reopened.request(invocation, member['member_key'], {
            'id': 'guessed-reference', 'operation': 'read', 'handle': f'role-reference:{slug}:{reference}',
        })


@pytest.mark.parametrize('reuse', ['candidate', 'finding', 'foreign'])
def test_reconfigured_question_delivers_compact_exact_repair_context(tmp_path, reuse):
    """Expose scoped historical evidence and allow only the predecessor in a repair result."""
    session = _layer_session(tmp_path, aggregate_limit_ms=None)
    conditional = 'what'
    for _ in range(16):
        offered = session.next()
        packets = [member['packet'] for member in offered['prepared']['members']]
        state = session.store.read()
        if (packets[0]['execution']['phase'] == 'work'
                and state.resolve(packets[0]['assignment'], 'assignment')['responsibility'] == 'reviewer'):
            break
        _finish_offered(session, offered)
    else:
        pytest.fail('Did not reach the first question reviews.')

    review_view = offered['prepared']['model_view']
    assert all(any('every applicable assigned criterion' in rule
                   and 'all located gaps' in rule for rule in reviewer['mandatory'])
               for reviewer in review_view['members'])

    results = [_role_result(session, packet, conditional, state=state) for packet in packets]
    finding_text = 'Supply the exact restore boundary.'
    affected, = [result for result in results if result.get('verdict') == 'supported_with_conditions']
    affected['findings'] = [{
        'logical_id': 'controlled-conditional-finding', 'criterion': 'unit',
        'observation': 'The answer lacks the restore boundary.',
        'display_summary': 'Restore boundary missing.',
        'materials': [{'text': finding_text}], 'evidence': [], 'limitations': [],
    }]
    invocation = offered['invocation_id']
    session.start(invocation, 'codex', invocation, {'observed': 'Controlled offline review fixture.'})
    result = session.complete(invocation, json.dumps({'format': 'jai.semantic-return/1', 'results': results}),
                              {'observed': 'Controlled offline terminal review fixture.'})
    assert result['status'] == 'returned'
    state = session.store.read()
    prior, = [event['payload']['assessment'] for event in state.events if event['kind'] == 'review'
              and state.resolve(event['payload']['assessment'], 'assessment')['conditions']]
    assessment = state.resolve(prior, 'assessment')

    _finish_offered(session, session.next())
    _finish_offered(session, session.next())
    repair = session.next()
    member, = repair['prepared']['members']
    view, = repair['prepared']['model_view']['members']
    state = session.store.read()
    revised = state.resolve(member['assignment'], 'assignment')
    assert revised['responsibility'] == 'author'
    assert revised['owner']['question'] == conditional
    assert revised['criteria'] != assessment['criteria']
    from governed_telemetry_report import report
    assert report(state, [])['summary']['causes']['substantive_rework'] == 1
    basis = member['packet']['repair_basis']
    assert basis['historical']
    assert [item['ref'] for item in basis['candidates']] == [assessment['subject']]
    assert [item['ref'] for item in basis['reviews']] == [prior]
    assert [item['ref'] for item in basis['findings']] == assessment['findings']
    assert not state._status(assessment['subject'])['applicable']
    assert all(item['ref'] != assessment['subject'] for item in member['packet']['manifest'])

    def read_resource(descriptor):
        return session.store._blob(descriptor['handle'].removeprefix('resource:'))

    inputs = json.loads(read_resource(view['resources']['inputs']))
    assert inputs['criteria']['ref'] == revised['criteria']
    assert inputs['criteria']['material']
    assert 'records' not in inputs
    assert json.loads(read_resource(inputs['discovery']))['records']
    assert inputs['historical_reviews'][0]['ref'] == prior
    assert 'each prior finding' in inputs['rule']
    assert 'affected criteria' in inputs['rule']
    finding, = inputs['historical_findings']
    assert finding['related'][1]['slot_id'] == 'criterion:unit'
    assert all('data' not in material for material in finding['material'])
    assert finding_text.encode() in [read_resource(material['resource']) for material in finding['material']]
    assert any('Start with the scoped repair context' in rule for rule in view['mandatory'])
    restored = layered.LayeredSession.open(session.locator)
    assert restored.prepare(repair['invocation_id'])['model_view'] == repair['prepared']['model_view']
    invocation = repair['invocation_id']
    restored.start(invocation, 'codex', invocation, {'observed': 'Controlled offline repair fixture.'})
    resource = next(material['resource'] for material in finding['material']
                    if read_resource(material['resource']) == finding_text.encode())
    reply = restored.request(invocation, member['member_key'],
        {'id': 'read-located-finding', 'operation': 'read', 'handle': resource['handle']})
    assert base64.b64decode(reply['result']['data']) == finding_text.encode()
    with pytest.raises(DispatchError, match='outside the exact input manifest'):
        restored.request(invocation, member['member_key'],
            {'id': 'guess-unbound-material', 'operation': 'read',
             'handle': 'resource:' + restored.store.put_blob(b'Unrelated full-history material.')})
    predecessor, = inputs['historical_candidates']
    historical, = predecessor['material']
    response = restored.request(invocation, member['member_key'],
        {'id': 'read-predecessor', 'operation': 'read', 'handle': historical['resource']['handle']})
    assert base64.b64decode(response['result']['data']) == read_resource(historical['resource'])
    identifiers = {'candidate': historical['blob_id'],
                   'finding': finding['material'][0]['blob_id'],
                   'foreign': restored.store.put_blob(b'Unrelated full-history material.')}
    result = _role_result(restored, member['packet'], state=restored.store.read())
    result['display_summary'] = 'Preserve the predecessor and supply the restore boundary.'
    result['materials'] = [{'blob': identifiers[reuse]}, {'text': 'Replacement restore boundary.'}]
    capture = {'structured_output': provider.STRUCTURED_OUTPUT, 'structured_projection': 'codex-strict/1'}
    body = json.dumps({'format': provider.STRUCTURED_OUTPUT, 'results': [result]})
    assert restored.complete(invocation, body, capture)['status'] == 'returned'
    cold = layered.LayeredSession.open(restored.locator)
    observed, = cold.status(invocation)['members']
    assert observed['state'] == ('returned' if reuse == 'candidate' else 'quarantined')
    if reuse == 'candidate':
        state = cold.store.read()
        product, = [event['payload']['candidate'] for event in state.events if event['kind'] == 'submission'
                    and state.resolve(event['payload']['candidate'], 'product')['assignment'] == member['assignment']]
        assert state.resolve(product, 'product')['material'] == [
            historical['blob_id'], lc.blob(b'Replacement restore boundary.')]
    else:
        state = cold.store.read()
        failure, = state.structured_return_failures[(member['assignment']['version_id'], 'work')]
        assert 'outside this exact member input' in failure['diagnostic']['diagnostic']
