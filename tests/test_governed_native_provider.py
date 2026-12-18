# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Real production bootstrap and existing projection/native packaging contracts."""
import base64
import copy
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from unittest.mock import Mock

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '.ai/runtime/tools'))
import governed_native as native
import governed_native_provider as provider
import lifecycle as lc


def test_selection_role_choices_respects_only_the_pinned_workflow_scope():
    execution = {'snapshot': {'descriptor': {'instruction_blobs': {'first': '1', 'second': '2'}}}}
    assert set(provider.selection_role_choices(execution)) == {'first', 'second'}
    execution['workflow_selection'] = {'eligible': ['second']}
    assert provider.selection_role_choices(execution) == ['second']
    execution['workflow_selection']['eligible'] = []
    assert not provider.selection_role_choices(execution)


def test_selection_receipt_binds_identity_and_exact_role_set():
    assert provider.selection_receipt('turn', 'member', {'version': '1'}, 'request', ['a', 'b']) == (
        provider.selection_receipt('turn', 'member', {'version': '1'}, 'request', ['b', 'a']))
    assert provider.selection_receipt('turn', 'member', {'version': '1'}, 'request', ['a']) != (
        provider.selection_receipt('other-turn', 'member', {'version': '1'}, 'request', ['a']))
    assert provider.selection_receipt('turn', 'member', {'version': '1'}, 'request', ['a']) != (
        provider.selection_receipt('turn', 'member', {'version': '2'}, 'request', ['a']))


def test_selection_receipt_required_applies_only_to_new_pinned_selection_contracts():
    assert not provider.selection_receipt_required({})
    fields = {'required': ['specialties']}
    schema = {'properties': {'results': {'items': fields}}}
    assert not provider.selection_receipt_required(schema)
    fields['required'].append('selection_receipt')
    assert provider.selection_receipt_required(schema)


@pytest.mark.parametrize('length', [64, 16])
@pytest.mark.parametrize('reads, rule', [
    ({'prepare:0': 'first', 'prepare:1': 'second'}, None),
    ({'prepare:0': 'first'}, 'selection-read-unverified'),
    ({'prepare:0': 'first', 'prepare:1': 'first'}, 'selection-read-unverified'),
])
def test_validate_selection_receipt_requires_all_exact_broker_acknowledgements(reads, rule, length):
    roles = ['first', 'second']
    context = {'assignment': {'version': 'v'}}
    receipt = provider.selection_receipt('invocation', 'member', context['assignment'], 'prepare', roles)
    details = {'invocation_id': 'invocation', 'broker_requests': {
        identifier: {'status': 'ack', 'operation': 'read',
                     'request_blob_id': role, 'result_blob_id': role}
        for identifier, role in reads.items()}}
    state = Mock()
    state._context_execution.return_value = {
        'snapshot': {'descriptor': {'instruction_blobs': dict.fromkeys(roles)}}}
    state._broker_request.side_effect = lambda role, live: ({'handle': 'instruction:' + role}, b'')
    state._validation_bytes.return_value = b'{"ok":true}'
    value = {'results': [{'member': 'member', 'kind': 'selection',
                          'specialties': roles, 'selection_receipt': receipt[:length]}]}
    preparation = {'request_id': 'prepare', 'roles': roles, 'receipt': receipt}
    if rule is None:
        provider.validate_selection_receipt(state, context, details, 'member', value, preparation, False, length=length)
    else:
        with pytest.raises(ValueError, match=rule):
            provider.validate_selection_receipt(state, context, details, 'member', value, preparation, False, length=length)


def test_exact_member_schema_reports_compound_and_missing_criterion(tmp_path):
    _, _, session, issued = _start(tmp_path)
    prepared = provider.prepare(session, issued['invocation_id'])
    schemas = provider.member_output_schemas(prepared['model_view'], session.store._blob)
    key, = schemas
    assert prepared['output_schema'] == schemas[key]
    with pytest.raises(OSError):
        provider.member_output_schemas(prepared['model_view'], lambda digest: (tmp_path / digest).read_bytes())


@pytest.mark.parametrize('criterion,rule', [('HOW-C02', None), ('HOW-C02 / HOW-C03', 'enum'),
                                             ('unknown', 'enum'), (None, 'required')])
def test_assessment_schema_uses_only_assigned_criterion_ids(criterion, rule):
    documents = {name: lc.loads((provider.wire.PACKAGE / name).read_bytes()) for name in (
        'semantic-return.schema.json', 'decision.schema.json', 'common.schema.json')}
    provider._assessment_schema(documents, {'criteria': 'assigned'}, {'manifest': [
        {'ref': 'assigned', 'record': {'criteria': [{'id': 'HOW-C02'}, {'id': 'HOW-C03'}]}}]})
    result = copy.deepcopy(documents['semantic-return.schema.json']['$defs']['reviewer'])
    schema = provider._project_schema({'type': 'object', 'properties': {
        'results': {'type': 'array', 'items': result}}}, documents)
    finding = {'logical_id': 'finding', 'observation': 'Observed ambiguity.',
               'materials': [{'text': 'Observed ambiguity.'}], 'evidence': [], 'limitations': []}
    if criterion is not None:
        finding['criterion_id'] = criterion
    envelope = {'results': [{'member': 'member:0', 'kind': 'reviewer', 'logical_id': 'review',
        'verdict': 'rework_required', 'findings': [finding], 'conditions': [], 'rationale': 'Because.'}]}
    if rule is None:
        provider.validate_member_output(envelope, 'member:0', schema)
        return
    with pytest.raises(ValueError, match=provider.STRUCTURED_ERROR) as caught:
        provider.validate_member_output(envelope, 'member:0', schema)
    diagnostic = json.loads(str(caught.value).removeprefix(provider.STRUCTURED_ERROR))
    assert diagnostic['path'] == '/results/0/findings/0/criterion_id'
    assert diagnostic['rule'] == rule
    if rule == 'enum':
        assert diagnostic['allowed'] == ['HOW-C02', 'HOW-C03']


def test_projected_json_material_rejects_invalid_bytes_at_the_field():
    documents = {name: lc.loads((provider.wire.PACKAGE / name).read_bytes()) for name in (
        'semantic-return.schema.json', 'decision.schema.json', 'common.schema.json')}
    definition = documents['semantic-return.schema.json']['$defs']['author']
    schema = provider._project_schema({
        'type': 'object', 'properties': {'results': {'type': 'array', 'items': definition}},
        'required': ['results'], 'additionalProperties': False}, documents)
    result = {'member': 'member:0', 'kind': 'author', 'logical_id': 'result',
              'materials': [{'json_text': '{"malformed":'}], 'evidence': [], 'limitations': []}
    with pytest.raises(ValueError, match=provider.STRUCTURED_ERROR) as caught:
        provider.validate_member_output({'results': [result]}, 'member:0', schema, codex_projection=True)
    parsed = json.loads(str(caught.value).removeprefix(provider.STRUCTURED_ERROR))
    assert parsed['path'] == '/results/0/materials/0/json_text'
    assert parsed['rule'] == 'json-text'
    result['materials'] = [{'json': {'shouldUseProviderRepresentation': True}}]
    with pytest.raises(ValueError, match=provider.STRUCTURED_ERROR):
        provider.validate_member_output({'results': [result]}, 'member:0', schema, codex_projection=True)


def test_anthropic_grammar_preserves_supported_shape_and_explains_local_limits():
    from governed_structured_output import anthropic_grammar

    source = {'type': 'object', 'additionalProperties': False, 'required': ['items'],
              'properties': {'items': {'type': 'array', 'minItems': 2, 'maxItems': 4,
                                       'items': {'type': 'string', 'pattern': r'\S', 'maxLength': 12}}}}
    projected = anthropic_grammar(source)
    items = projected['properties']['items']
    assert items['minItems'] == 1 and 'maxItems' not in items
    assert 'minItems=2' in items['description'] and 'maxItems=4' in items['description']
    assert items['items']['type'] == 'string' and 'pattern' not in items['items']
    assert source['properties']['items']['minItems'] == 2
    assert anthropic_grammar({'type': 'array', 'minItems': 0, 'items': {'type': 'null'}})['minItems'] == 0
    with pytest.raises(ValueError, match='schema object'):
        anthropic_grammar(False)


def test_claude_draft7_schema_converts_local_definitions_without_changing_content():
    from governed_structured_output import claude_draft7_schema
    from jsonschema import Draft7Validator

    source = {'$schema': 'https://json-schema.org/draft/2020-12/schema',
              'type': 'object', 'additionalProperties': False, 'required': ['item'],
              '$defs': {'item': {'type': 'string', 'pattern': r'\S'}},
              'properties': {'item': {'$ref': '#/$defs/item'}, '$defs': {'type': 'null'}}}
    result = claude_draft7_schema(source)
    Draft7Validator.check_schema(result)
    assert result['$schema'] == 'http://json-schema.org/draft-07/schema#'
    assert result['properties']['item']['$ref'] == '#/definitions/item'
    assert result['properties']['$defs'] == {'type': 'null'}
    assert result['definitions'] == source['$defs']
    assert Draft7Validator(result).is_valid({'item': 'actual'})
    assert not Draft7Validator(result).is_valid({'item': ''})
    assert claude_draft7_schema({'type': 'object'}) == {'type': 'object'}
    with pytest.raises(ValueError, match='prefixItems'):
        claude_draft7_schema({'type': 'array', 'prefixItems': [{'type': 'string'}]})
    with pytest.raises(ValueError, match='assertion siblings'):
        claude_draft7_schema({'$ref': '#/$defs/item', 'maxLength': 3})
    with pytest.raises(ValueError, match='local JSON Pointer'):
        claude_draft7_schema({'$ref': 'foreign.schema.json#/$defs/item'})
    with pytest.raises(ValueError, match='top-level definition'):
        claude_draft7_schema({'$ref': '#/$defs/item/$defs/nested'})
    with pytest.raises(ValueError, match=r'\$id'):
        claude_draft7_schema({'properties': {'item': {'$id': 'https://example.test/item', 'type': 'string'}}})


def test_prepared_setter_rejects_unassigned_requirement_alias(tmp_path):
    from governed_structured_output import project_codex_schema
    from jsonschema import Draft202012Validator

    store, created, session, issued = _start(tmp_path)
    invocation = issued['invocation_id']
    selection = session.prepare(invocation)['members'][0]
    availability = next(item for item in selection['packet']['execution']['availability']
                        if item['provider'] == 'codex' and item['workload_class'] == 'standard')
    session.start(invocation, 'codex', invocation, {'observed': 'Controlled selection.'})
    chosen = {'member': selection['member_key'], 'kind': 'selection',
              'specialties': ['requirements-engineer'], 'provider': 'codex', 'workload_class': 'standard',
              'model_selector': availability['model_selector'], 'reason': 'Scope the requested service.'}
    completed = session.complete(invocation, json.dumps({'format': 'jai.semantic-return/1', 'results': [chosen]}),
                                 {'observed': 'Controlled selection finished.'})
    assert completed['status'] == 'returned'
    assignment = selection['assignment']
    selected = store.read().execution_plans[(assignment['version_id'], 'default')]
    issued = session.issue_batch([{'assignment': assignment, 'phase': 'work', 'selection': selected}])
    prepared = session.prepare(issued['invocation_id'])
    member, = prepared['members']
    request = created['sources']['request']
    request_handle = next(item['handle'] for item in member['packet']['manifest'] if item['ref'] == request)
    result = {'member': member['member_key'], 'kind': 'setter', 'logical_id': 'scoped-criteria',
              'materials': [{'text': 'Scoped backup criteria.'}],
              'criteria': [{'id': 'boundary', 'requirement': {'alias': request_handle},
                            'statement': 'Describe the service boundary.', 'evidence_slots': []}],
              'inherited': [], 'procedure': {'kind': 'layer', 'reason': 'Scope the work.',
                  'specification': {'framing': 'Describe the backup service.',
                      'question_tasks': {question: 'Resolve ' + question for question in provider.QUESTIONS},
                      'integration_task': 'Combine the answers.', 'review_task': 'Review the exact result.',
                      'interface_criterion': 'boundary'}}}
    envelope = {'format': 'jai.semantic-return/1', 'results': [result]}
    schema = prepared['output_schema']
    for output_schema in (schema, project_codex_schema(schema)):
        validator = Draft202012Validator(output_schema)
        result['criteria'][0]['requirement'] = {'alias': request_handle}
        assert validator.is_valid(envelope)
        result['criteria'][0]['requirement'] = request
        assert validator.is_valid(envelope)
        result['criteria'][0]['requirement'] = {'alias': 'assignment'}
        assert not validator.is_valid(envelope)
    with pytest.raises(ValueError, match=provider.STRUCTURED_ERROR) as caught:
        provider.validate_member_output(envelope, member['member_key'], schema, codex_projection=True)
    diagnostic = json.loads(str(caught.value).removeprefix(provider.STRUCTURED_ERROR))
    assert diagnostic['path'] == '/results/0/criteria/0/requirement/alias'
    assert diagnostic['rule'] == 'enum'
    assert request_handle in diagnostic['allowed']
    assert 'assignment' not in diagnostic['allowed']


def _start(tmp_path, active='codex', model_config=None):
    store = lc.Store(tmp_path / 'native.jsonl', 'native-defaults')
    limits = [{'metric': 'elapsed_ms', 'unit': 'ms', 'ceiling': 60000}]
    deadline = int(time.time() * 1000) + 180000
    result = provider.bootstrap(store, b'Explain a bounded backup service.',
        b'Address restore readiness and identify uncertainty.', active, 'backup', limits,
        deadline, model_config)
    session = native.NativeSession(store, result['config'])
    entry = session.workflow.entry('default', 'backup', limits, deadline)
    issued = session.issue_batch([{'assignment': entry['assignment'], 'phase': 'selection'}])
    return store, result, session, issued


def test_real_bootstrap_preserves_exact_inputs_full_catalogue_and_rejects_overwrite(tmp_path):
    store, result, session, issued = _start(tmp_path)
    state = store.read()
    task = state.resolve(result['sources']['request'], 'source')
    assert store._blob(task['material'][0]) == b'Explain a bounded backup service.'
    snapshot = state.assignment_routing(state.resolve(issued['members'][0]['assignment'], 'assignment'), live=True)['snapshot']
    assert len(snapshot['instructions']) == json.loads((ROOT / '.ai/runtime/roles.json').read_bytes())['count']
    assert snapshot['models']['providers']['codex']['classes']['standard']['model_selector']
    assert len(state.transactions) == 3
    with pytest.raises(ValueError, match='empty engagement'):
        provider.bootstrap(store, b'new', b'new', 'codex', 'backup',
            [{'metric': 'elapsed_ms', 'unit': 'ms', 'ceiling': 1}], int(time.time() * 1000) + 10000)


def test_explicit_project_input_is_retained_and_delivered_by_issued_reference(tmp_path, monkeypatch):
    from governed_layered import LayeredSession, capture_project_inputs

    monkeypatch.chdir(tmp_path)
    case = tmp_path / 'case.csv'
    raw = b'subject,role\ncasey,purchase-approver\n'
    case.write_bytes(raw)
    selected = capture_project_inputs([case])
    case.write_bytes(b'changed later')
    (tmp_path / 'unrelated.txt').write_text('Not selected')
    session, created = LayeredSession.create(tmp_path / 'journal', 'selected-inputs',
        b'Explain the case.', 'codex', 'assessment', project_inputs=selected, single_member=True)
    issued = session.next()
    store = session.store
    source_ref = created['inputs']['project-input:case.csv']
    source = store.read().resolve(source_ref, 'source')
    assert store._blob(source['material'][0]) == raw
    assert not any('unrelated' in name for name in created['inputs'])
    prepared = issued['prepared']
    member, = prepared['members']
    entry = next(row for row in member['packet']['manifest'] if row['ref'] == source_ref)
    assert entry['record']['material'] == source['material']
    view, = prepared['model_view']['members']
    summary = lc.loads(store._blob(view['resources']['selection_context']['handle'].removeprefix('resource:')))
    assert [item['text'] for item in summary['material_text']] == ['Explain the case.']
    attachment = next(row for row in member['packet']['attachments']
                      if row['blob_id'] == source['material'][0])
    invocation = issued['invocation_id']
    session.start(invocation, 'codex', 'controlled-source-read', {'fixture': 'Observed start'})
    reply = session.request(invocation, member['member_key'],
        {'id': 'case', 'operation': 'read', 'handle': attachment['handle']})
    assert base64.b64decode(reply['result']['data']) == raw
    with pytest.raises(ValueError, match='Duplicate project input'):
        capture_project_inputs([case, 'case.csv'])
    with pytest.raises(ValueError, match='within the current workspace'):
        capture_project_inputs([tmp_path.parent / 'outside.csv'])


@pytest.mark.parametrize('active', ['codex', 'claude'])
def test_prepare_uses_existing_projection_and_exact_supported_call_intent(tmp_path, active):
    store, result, session, issued = _start(tmp_path, active)
    before = store.read().head
    descriptor = provider.prepare(session, issued['invocation_id'])
    member = descriptor['members'][0]
    assert member['packet']['assignment'] == issued['members'][0]['assignment']
    assert descriptor['generic_agent'] == 'role-router'
    delivery = lc.loads(store._blob(member['host_delivery']['manifest_blob_id']))
    from jsonschema import Draft202012Validator

    prompt = lc.loads(descriptor['invocation']['arguments']['message'] if active == 'codex'
                      else descriptor['invocation']['arguments']['prompt'])
    contract = prompt['members'][0]['resources']['member_semantic_contract']
    schema = lc.loads(store._blob(contract['handle'].removeprefix('resource:')))
    Draft202012Validator.check_schema(schema)
    assert provider.selection_receipt_length(schema) == (16 if active == 'codex' else None)
    validator = Draft202012Validator(schema)
    availability = next(item for item in member['packet']['execution']['availability']
                        if item['provider'] == active and item['workload_class'] == 'standard')
    selection = {'member': member['member_key'], 'kind': 'selection',
                 'specialties': ['requirements-engineer'], 'provider': active,
                 'workload_class': 'standard', 'model_selector': availability['model_selector'],
                 'reason': 'Scoped requirements.'}
    def envelope(*results):
        return {'format': 'jai.semantic-return/1', 'results': list(results)}
    if active == 'codex':
        assert not validator.is_valid(envelope(selection))
        selection['selection_receipt'] = '0' * 16  # Shape only; admission checks the actual broker receipt.
    assert validator.is_valid(envelope(selection))
    assert not validator.is_valid(envelope({**selection, 'member': 'member:unknown'}))
    specialties = schema['properties']['results']['items']['properties']['specialties']['items']
    if active == 'codex':
        from governed_structured_output import project_codex_schema
        projected = project_codex_schema(schema)
        projected_validator = Draft202012Validator(projected)
        choices = projected['$defs'][specialties['$ref'].removeprefix('#/$defs/')]
        enrolled = provider.selection_role_choices(store.read().context_execution(
            store.read().resolve(member['context'], 'context'), live=True))
        assert set(choices['enum']) == set(enrolled)
        assert projected_validator.is_valid(envelope(selection))
        invalid = envelope({**selection, 'specialties': ['enterprise-publication-editor']})
        assert not validator.is_valid(invalid)
        assert not projected_validator.is_valid(invalid)
    else:
        assert specialties['type'] == 'string' and 'enum' not in specialties
    catalogue = prompt['members'][0]['resources']['catalogue']
    assert 'category' in catalogue['description']
    assert not validator.is_valid(envelope(selection, selection))
    assert not validator.is_valid(envelope({**selection, 'model_selector': 'unissued-model'}))
    projections = [store._blob(item['blob_id']).decode() for item in delivery['resources']
                   if item['label'] == 'Canonical operator: role-router']
    assert len(projections) == 1
    assert 'Role Skill Router' in projections[0]
    assert descriptor['model_observation']['observed'] is None
    assert store.read().head != before
    pinned_head = store.read().head
    assert provider.prepare(session, issued['invocation_id'])['invocation'] == descriptor['invocation']
    assert store.read().head == pinned_head
    args = descriptor['invocation']['arguments']
    if active == 'codex':
        assert args['fork_turns'] == 'none'
        assert re.fullmatch(r'[A-Za-z0-9_]+', args['task_name'])
        assert set(args) <= {'task_name', 'message', 'fork_turns', 'model', 'reasoning_effort'}
        assert descriptor['invocation']['tool'] == 'collaboration.spawn_agent'
    else:
        assert descriptor['invocation']['tool'] == 'native-agent-intent'
        assert args['agent'] == 'role-router'
        assert 'model: haiku' in projections[0]
    invocation = issued['invocation_id']
    session.start(invocation, active, 'offline-unknown-role', {'fixture': 'Observed start.'})
    foreign = envelope({**selection, 'specialties': ['access-reviewer']})
    session.complete(invocation, json.dumps(foreign), {'fixture': 'Observed return.'})
    assert session.status(invocation)['members'][0]['state'] == 'quarantined'


def test_captured_model_override_is_not_reread_during_prepare(tmp_path):
    override = tmp_path / 'models.json'
    override.write_text(json.dumps({'providers': {'codex': {'classes': {
        'light': {'model_selector': 'explicit-model', 'reasoning_effort': 'high'}}}}}))
    store, result, session, issued = _start(tmp_path, model_config=override)
    override.write_text('{}')
    descriptor = provider.prepare(session, issued['invocation_id'])
    assert descriptor['invocation']['arguments']['model'] == 'explicit-model'
    assert descriptor['invocation']['arguments']['reasoning_effort'] == 'high'


def test_deterministic_transport_packaging_never_rewrites_producer_content(tmp_path):
    raw = 'A measured limitation: caf\u00e9.\n'.encode()
    frame = provider.request_frame('propose', {'data': raw})
    assert base64.b64decode(frame['data']) == raw
    assert frame == provider.request_frame('propose', {'data': raw})
    assert frame['id'] != provider.request_frame('propose', {'data': raw + b'!'})['id']
    with pytest.raises(Exception):
        provider.request_frame('propose', {'data': raw, 'unexpected': True})
    store, result, session, issued = _start(tmp_path)
    packet = session.prepare(issued['invocation_id'])['members'][0]['packet']
    records = []
    intents = [{'message_type': 'decision', 'recipient': {'kind': 'controller', 'id': 'native-controller'},
        'payload': {'action': 'select_execution', 'assignment': issued['members'][0]['assignment'],
            'specialties': ['software-engineer'], 'provider': 'codex', 'workload_class': 'standard',
            'model_selector': 'gpt-6.2-sol', 'reason': 'Actual producer selection test.', 'previous': None, 'authority_proof': None}}]
    value = provider.producer_return(packet, records, intents)
    assert value == {'assignment': issued['members'][0]['assignment'], 'context': issued['members'][0]['context'],
                     'records': [], 'intents': intents}
    value['records'].append({'not': 'producer data'})
    assert records == []
    with pytest.raises(Exception):
        provider.producer_return(packet, [], [{'message_type': 'invented'}])


def test_bootstrap_rejects_nonproductive_or_unbounded_input_before_journal(tmp_path):
    store = lc.Store(tmp_path / 'native.jsonl', 'invalid')
    with pytest.raises(ValueError):
        provider.bootstrap(store, b'', b'criteria', 'codex', 'backup', [], 0)
    assert not store.read().initialized


def test_default_full_catalogue_read_fits_while_explicit_small_ceiling_still_denies(tmp_path):
    store, result, session, issued = _start(tmp_path / 'default')
    member = session.prepare(issued['invocation_id'])['members'][0]
    session.start(issued['invocation_id'], 'codex', 'catalogue-default', {'agent_id': 'catalogue-default'})
    response = session.request(issued['invocation_id'], member['member_key'],
                               provider.request_frame('read', {'handle': 'catalogue'}))
    catalogue = json.loads(base64.b64decode(response['result']['data']))
    assert len(catalogue['roles']) == catalogue['count'] == 286
    assert result['config']['limits']['packet_bytes'] == 2097152
    store, result, session, issued = _start(tmp_path / 'small')
    config = copy.deepcopy(result['config'])
    config['limits']['packet_bytes'] = 1048576
    bounded = native.NativeSession(store, config)
    member = bounded.prepare(issued['invocation_id'])['members'][0]
    bounded.start(issued['invocation_id'], 'codex', 'catalogue-small', {'agent_id': 'catalogue-small'})
    with pytest.raises(Exception, match='acknowledgement exceeds'):
        bounded.request(issued['invocation_id'], member['member_key'],
                        provider.request_frame('read', {'handle': 'catalogue'}))


def test_default_foreground_startup_needs_actual_files_not_fixture_or_manual_packet(tmp_path):
    task, criteria = tmp_path / 'task.txt', tmp_path / 'criteria.txt'
    task.write_text('Describe a bounded backup service.')
    criteria.write_text('Identify restore readiness and uncertainty.')
    run = subprocess.run([sys.executable, str(ROOT / '.ai/runtime/tools/governed_native.py'),
        '--store', str(tmp_path / 'live.jsonl'), '--engagement', 'ordinary-start',
        '--task', str(task), '--criteria', str(criteria), '--provider', 'codex',
        '--work-item', 'backup', '--deadline-ms', str(int(time.time() * 1000) + 180000),
        '--limit-ms', '60000'], input='{"id":"close","operation":"close"}\n',
        text=True, capture_output=True, timeout=30, check=True)
    startup, closed = [json.loads(line) for line in run.stdout.splitlines()]
    assert startup['id'] == 'startup'
    assert startup['result']['prepared']['invocation']['tool'] == 'collaboration.spawn_agent'
    assert startup['result']['prepared']['members'][0]['packet']['execution']['phase'] == 'selection'
    assert closed['result'] == {'closed': True}


def test_response_contract_distinguishes_coordinating_setter_question_author_and_review(tmp_path):
    store, result, session, issued = _start(tmp_path)
    descriptor = session.prepare(issued['invocation_id'])
    state = store.read()
    assignment = copy.deepcopy(state.resolve(issued['members'][0]['assignment'], 'assignment'))
    profile = state.resolve(result['profile'], 'profile')
    packet = copy.deepcopy(descriptor['members'][0]['packet'])
    packet['execution']['phase'] = 'work'
    gateway = provider._response_contract(packet, assignment, profile)
    assert gateway['semantic_kind'] == 'setter'
    slots = [item for item in gateway['profile_obligations'] if item['role'] == 'input']
    assert {item['owner']['question'] for item in slots} == set(provider.QUESTIONS)
    assert all(item['minimum'] == item['maximum'] == 1 for item in slots)
    assert gateway['recipient'] == profile['owner']
    assignment['owner'] = {'layer': 1, 'work_kind': 'question', 'question': 'what', 'work_item': 'backup'}
    question = provider._response_contract(packet, assignment, profile)
    assert question['semantic_kind'] == 'setter'
    assert all(item['owner'] == assignment['owner'] for item in question['profile_obligations'])
    assignment['responsibility'] = 'author'
    author = provider._response_contract(packet, assignment, profile)
    assert author['semantic_kind'] == 'author'
    assignment['responsibility'] = 'reviewer'
    review = provider._response_contract(packet, assignment, profile)
    assert review['semantic_kind'] == 'reviewer'
    assert author['purpose'] != review['purpose']
    assert 'wire records' in review['mechanics']
    assert 'jai.semantic-return/1' in descriptor['invocation']['arguments']['message']


def test_selected_canonical_operator_tiers_preserve_advice_inspection_and_mixed_ceilings(tmp_path):
    store, result, session, issued = _start(tmp_path)
    snapshot = session._run(issued['members'][0]['context']).execution['snapshot']
    models = snapshot['models']
    assignment = copy.deepcopy(store.read().resolve(issued['members'][0]['assignment'], 'assignment'))

    def project(specialties, responsibility):
        assignment['responsibility'] = responsibility
        choice = {'action': 'select_execution', 'assignment': issued['members'][0]['assignment'],
            'specialties': specialties, 'provider': 'codex', 'workload_class': 'standard',
            'model_selector': models['providers']['codex']['classes']['standard']['model_selector'],
            'reason': 'Exercise exact retained catalogue operator mapping.', 'previous': None, 'authority_proof': None}
        execution = provider.routing.select_execution(assignment, snapshot, choice)
        execution.update(phase='work', snapshot=snapshot)
        return provider._operator_projections(execution, responsibility, 'codex', models, 'standard')

    advice, tools, operations = project(['chief-information-security-officer'], 'author')
    assert [(item['agent'], item['specialties']) for item in advice] == [
        ('role-advisor', ['chief-information-security-officer'])]
    assert 'Role Advisor' in advice[0]['projection']
    assert 'Write' not in tools and 'Edit' not in tools and 'Bash' not in tools
    assert operations == ['propose', 'read']
    execute_review, tools, operations = project(['software-engineer'], 'reviewer')
    assert execute_review[0]['agent'] == 'role-engineer'
    assert 'Write' not in execute_review[0]['provider_config']['allowed_tools']
    assert 'Edit' not in execute_review[0]['provider_config']['allowed_tools']
    assert execute_review[0]['provider_config']['workspace_write'] is False
    claude_review, _, _ = provider._operator_projections({
        **provider.routing.select_execution({**assignment, 'responsibility': 'reviewer'}, snapshot, {
            'action': 'select_execution', 'assignment': issued['members'][0]['assignment'],
            'specialties': ['software-engineer'], 'provider': 'claude', 'workload_class': 'standard',
            'model_selector': models['providers']['claude']['classes']['standard']['model_selector'],
            'reason': 'Retain execute professional without review mutation.', 'previous': None, 'authority_proof': None}),
        'phase': 'work', 'snapshot': snapshot}, 'reviewer', 'claude', models, 'standard')
    native_tools = provider.provider_projection.split_frontmatter(claude_review[0]['projection'])[0]['tools']
    assert 'Write' not in native_tools and 'Edit' not in native_tools
    inspected, tools, operations = project(['codebase-reviewer'], 'reviewer')
    assert inspected[0]['agent'] == 'codebase-reviewer'
    assert 'Bash' in tools and 'Write' not in tools and 'Edit' not in tools
    assert 'measure' in operations and 'materialize' not in operations
    mixed, tools, operations = project(['chief-information-security-officer', 'software-engineer'], 'author')
    assert {item['agent'] for item in mixed} == {'role-advisor', 'role-engineer'}
    assert {item['agent']: item['specialties'] for item in mixed} == {
        'role-advisor': ['chief-information-security-officer'], 'role-engineer': ['software-engineer']}
    engineer_config = next(item['provider_config'] for item in mixed if item['agent'] == 'role-engineer')
    assert engineer_config['local_execution']['shell_available'] is False
    assert 'Write' not in tools and 'Edit' not in tools and 'Bash' not in tools
    assert operations == ['propose', 'read']


def test_bind_worker_content_rejects_mismatched_projection_and_lost_metadata(tmp_path):
    from test_governed_native_batches import _finish_offered, layered
    from governed_native_provider import bind_worker_content
    from governed_structured_output import WORKER_CONTENT
    import hashlib

    session, _ = layered.LayeredSession.create(
        tmp_path, 'worker-content', b'Describe a synthetic backup service.', 'codex', 'backup',
        single_member=True, entry_question='what')
    for _ in range(3):
        _finish_offered(session, session.next())
    session.enable_worker_content()
    offered = session.next()
    prepared = offered['prepared']
    invocation = session.store.read().invocations[offered['invocation_id']]
    schemas = provider.member_output_schemas(prepared['model_view'], session.store._blob)
    wire_schema = prepared['worker_content_schema']
    member, = prepared['model_view']['members']
    procedure_id = member['resources']['procedure']['handle'].removeprefix('resource:')
    procedure = provider.lc.loads(session.store._blob(procedure_id))
    assert 'semantic_contract' not in procedure and 'worker content schema' in procedure['mechanics']
    assert all('semantic envelope' not in rule and 'return_format_blocked' not in rule
               for rule in member['mandatory'])
    capture = {'structured_projection': WORKER_CONTENT, 'structured_output': provider.STRUCTURED_OUTPUT,
               'output_schema_sha256': hashlib.sha256(provider.lc.canonical(wire_schema)).hexdigest()}
    value = {'work': {'materials': [{'text': 'Actual scoped result.'}], 'display_summary': 'Complete',
                      'evidence': None, 'limitations': None}}

    bound = bind_worker_content(value, invocation, capture, prepared['model_view'], schemas)
    result, = bound['results']
    assert result['member'] == 'member:0' and result['kind'] == 'author'
    assert result['evidence'] == result['limitations'] == []
    assert result['logical_id'] and 'logical_id' not in value['work']
    with pytest.raises(ValueError, match='projection-mismatch'):
        bind_worker_content(value, invocation, {}, prepared['model_view'], schemas)
    with pytest.raises(ValueError, match='worker-content-schema'):
        bind_worker_content({'work': {**value['work'], 'member': 'foreign'}}, invocation, capture,
                            prepared['model_view'], schemas)


@pytest.mark.parametrize('foreign_id', [False, True])
def test_scoped_codex_setter_binds_identity_through_journal_replay(tmp_path, foreign_id):
    import hashlib
    from test_governed_native_batches import _finish_offered, _role_result, layered
    from jsonschema import Draft202012Validator

    session, _ = layered.LayeredSession.create(tmp_path, 'setter-content',
        b'Describe a synthetic backup service.', 'codex', 'backup', single_member=True, entry_question='what')
    _finish_offered(session, session.next())
    session.enable_worker_content()
    offered = session.next()
    prepared = offered['prepared']
    invocation = offered['invocation_id']
    schema = prepared['worker_content_schema']
    packet = prepared['members'][0]['packet']
    work = _role_result(session, packet)
    assert work['kind'] == 'setter'
    work.pop('member')
    work.pop('logical_id')
    assert Draft202012Validator(schema).is_valid({'work': work})
    if foreign_id:
        work['logical_id'] = 'unissued'
    capture = {'thread_id': 'thread-fixture', 'turn_id': 'turn-fixture',
               'structured_projection': prepared['model_view']['return']['worker_projection'],
               'output_schema_sha256': hashlib.sha256(lc.canonical(schema)).hexdigest()}
    session.start(invocation, 'codex', 'thread-fixture/turn-fixture', capture)
    raw = json.dumps({'work': work})
    session.complete(invocation, raw, {**capture, 'structured_output': provider.STRUCTURED_OUTPUT})
    reopened = layered.LayeredSession.open(session.locator)
    state = reopened.store.read()
    assert state.invocations[invocation]['raw_return_blob_id'] == lc.blob(raw.encode())
    assert reopened.prepare(invocation)['worker_content_schema'] == schema
    expected = 'quarantined' if foreign_id else 'returned'
    assert reopened.status(invocation)['members'][0]['state'] == expected


def test_essential_work_preserves_exact_small_material_and_defers_large_or_binary():
    """Keep the original broker entitlement and bound when compacting work context."""
    from types import SimpleNamespace

    blobs = {'small': b'Exact professional facts.', 'binary': b'\xff\x00', 'large': b'x' * 60_000}
    store = Mock()
    store._blob.side_effect = blobs.__getitem__
    resources = {name: {'blob_id': name, 'byte_length': len(raw)} for name, raw in blobs.items()}
    descriptor = lambda name: {'handle': name, 'byte_length': len(blobs[name])}
    packet = {'manifest': [], 'assessment_basis': None}
    assignment = {'criteria': {'version_id': 'criterion'}, 'inherited': [],
                  'routing': {'policy': {'version_id': 'policy'}}}
    material = [{'resource': descriptor(name)} for name in blobs]
    arguments = (store, packet, assignment, resources, {'software-engineer': descriptor('small')},
                 descriptor('small'), material, descriptor('small'), {}, descriptor('small'), descriptor('small'))
    result = provider._essential_work(*arguments, SimpleNamespace(packet_limit=128_000))
    assert result['mandate']['text'].encode() == blobs['small']
    assert result['material'][0]['resource']['text'].encode() == blobs['small']
    assert result['material'][1]['resource'] == descriptor('binary')
    assert result['material'][2]['resource'] == descriptor('large')
    assert result['selected_instructions'] == [{'slug': 'software-engineer', **descriptor('small')}]
    assert all(call.args != ('large',) for call in store._blob.call_args_list)
    assert provider._essential_work(*arguments, SimpleNamespace(packet_limit=256)) is None
