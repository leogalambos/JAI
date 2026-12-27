# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Controlled App Server frames against the real singleton Store and broker."""
import base64
from contextlib import contextmanager
import json
from pathlib import Path
import sys
import time
from textwrap import dedent
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '.ai/runtime/tools'))
import governed_codex_carrier as carrier
from test_governed_native_batches import _choice, _layer_session, _role_result, lc, layered


@pytest.fixture
def worker_peer(tmp_path):
    """Supply an isolated worker acknowledgment and an empty MCP inventory."""
    peer = Mock(directory=tmp_path)
    started = {'thread': {'id': 'acknowledged-thread', 'environments': []},
               'approvalPolicy': 'never', 'sandbox': {'type': 'readOnly', 'networkAccess': False}}
    inventory = {'data': [], 'nextCursor': None}
    peer.call.side_effect = [started, inventory]
    return peer, started, inventory


def test_scoped_app_server_initialization_shares_one_cutoff(tmp_path, monkeypatch):
    peer = carrier.Stdio(sys.executable, tmp_path)
    process = Mock()
    process.stdin.fileno.return_value = 10
    monkeypatch.setattr(carrier.subprocess, 'Popen', lambda *args, **kwargs: process)
    monkeypatch.setattr(carrier.os, 'set_blocking', lambda *args: None)
    now = 100
    monkeypatch.setattr(carrier.time, 'monotonic', lambda: now)

    def initialize(method, params, deadline):
        nonlocal now
        assert method == 'initialize'
        assert deadline == 103
        now = 102
        return {'userAgent': 'fixture/1'}

    monkeypatch.setattr(peer, 'call', initialize)
    send = Mock()
    monkeypatch.setattr(peer, 'send', send)
    with peer.open(deadline=103):
        assert peer.interface_version == 'fixture/1'
        send.assert_called_once_with({'method': 'initialized'}, 103)


def test_worker_thread_opens_isolated_worker_with_explicit_model(worker_peer):
    """Return the acknowledged thread after checking its exact inventory."""
    peer, started, _ = worker_peer
    observe = Mock()
    result = carrier.worker_thread(peer, 12, 'selected-model', observe=observe)
    assert result == started
    start, inventory = [request.args for request in peer.call.call_args_list]
    method, params, deadline, callback = start
    assert (method, deadline, callback) == ('thread/start', 12, observe)
    assert params['cwd'] == str(peer.directory)
    assert (params['model'], params['approvalPolicy'], params['sandbox'], params['environments']) == (
        'selected-model', 'never', 'read-only', [])
    tool, = params['dynamicTools']
    assert tool['name'] == carrier.TOOL
    role_shape = tool['inputSchema']['properties']['request']['anyOf'][-1]
    assert role_shape['properties']['role'] == {'type': 'string', 'minLength': 1}
    assert 'software-engineer' not in json.dumps(params)
    assert inventory == ('mcpServerStatus/list', {'threadId': 'acknowledged-thread'}, 12, observe)


def test_worker_thread_rejects_empty_but_paginated_inventory(worker_peer):
    """An empty first page does not establish an empty MCP inventory."""
    peer, _, inventory = worker_peer
    inventory['nextCursor'] = 'another-page'
    with pytest.raises(carrier.InvocationError, match='ambient MCP'):
        carrier.worker_thread(peer, 12)
    assert 'model' not in peer.call.call_args_list[0].args[1]
    assert peer.call.call_count == 2


def test_worker_thread_rejects_unconfirmed_network_denial(worker_peer):
    """Stop after thread creation if the host omits network denial."""
    peer, started, _ = worker_peer
    del started['sandbox']['networkAccess']
    with pytest.raises(carrier.InvocationError, match='network-denied'):
        carrier.worker_thread(peer, 12)
    peer.call.assert_called_once()


def test_scoped_usage_accepts_cumulative_provider_counts_and_preserves_unknown():
    """Keep actual native counters separate from estimates or money."""
    assert carrier.scoped_usage(None) is None
    usage = {'total': {'inputTokens': 9, 'cachedInputTokens': 4, 'outputTokens': 5,
                       'reasoningOutputTokens': 2, 'totalTokens': 14}}
    assert carrier.scoped_usage(usage) == {
        'input_tokens': 9, 'cached_input_tokens': 4, 'output_tokens': 5,
        'reasoning_tokens': 2, 'total_tokens': 14}
    usage['total']['totalTokens'] = 1
    with pytest.raises(carrier.InvocationError, match='usage is invalid'):
        carrier.scoped_usage(usage)


@pytest.mark.parametrize(('terminal', 'text', 'status', 'category'), [
    ({'status': 'completed'}, '{"findings":[{"criterion_id":"SYNTHETIC-A","material":null}]}',
     'passed', None),
    ({'status': 'completed'}, '{"findings":[{"criterion_id":"SYNTHETIC-A / SYNTHETIC-B","material":null}]}',
     'unsupported', 'schemaNotEnforced'),
    ({'status': 'failed', 'error': {'codexErrorInfo': {'httpConnectionFailed': {'httpStatusCode': 401}}}},
     '', 'unavailable', 'httpConnectionFailed'),
    ({'status': 'failed', 'error': {'message': 'Invalid schema for response format'}},
     '', 'unsupported', 'schemaRejected'),
])
def test_structured_probe_uses_closed_nested_schema(worker_peer, terminal, text, status, category):
    peer, started, inventory = worker_peer
    thread = started['thread']['id']
    peer.call.side_effect = [started, inventory, {'turn': {'id': 'probe-turn'}}]
    peer.receive.return_value = {'method': 'turn/completed', 'params': {
        'threadId': thread, 'turn': {'id': 'probe-turn', **terminal, 'items': [
            {'type': 'agentMessage', 'phase': 'final_answer', 'id': 'final', 'text': text}]}}}
    result = carrier._structured_probe(peer, 12, 'test-model', 'low')
    assert (result['status'], result.get('category')) == (status, category)
    method, params, *_ = peer.call.call_args.args
    assert method == 'turn/start'
    assert params['effort'] == 'low'
    assert 'SYNTHETIC-A / SYNTHETIC-B' in params['input'][0]['text']
    assert params['outputSchema']['additionalProperties'] is False


def test_structured_qualification_cache_is_scoped_and_transient_failures_are_not_cached(monkeypatch):
    peer = Mock(structured_capabilities={}, interface_version='v1')
    probe = Mock(side_effect=[{'status': 'passed'}, {'status': 'unavailable', 'category': 'CarrierDeadline'},
                              {'status': 'unsupported', 'category': 'schemaRejected'}])
    monkeypatch.setattr(carrier, '_structured_probe', probe)
    base, changed = {'model': 'selected', 'reasoning_effort': 'low'}, {'model': 'selected'}
    carrier._require_structured(peer, base, None)
    carrier._require_structured(peer, base, None)
    assert probe.call_count == 1
    with pytest.raises(carrier.StructuredCapabilityError) as transient:
        carrier._require_structured(peer, changed, None)
    assert transient.value.diagnostic['status'] == 'unavailable'
    for _ in range(2):
        with pytest.raises(carrier.StructuredCapabilityError) as failure:
            carrier._require_structured(peer, changed, None)
        assert failure.value.diagnostic == {'status': 'unsupported', 'category': 'schemaRejected',
                                           'interface': 'turn/start.outputSchema', 'version': 'v1',
                                           'model': 'selected'}
    assert probe.call_count == 3
    other = Mock(structured_capabilities={}, interface_version='v2')
    probe.side_effect = None
    probe.return_value = {'status': 'passed'}
    carrier._require_structured(other, base, None)
    assert probe.call_count == 4


class AppServer:
    """Owned fake stdio peer with explicit response and interruption boundaries."""

    def __init__(self, directory, prepared, *, interrupt=None, malformed=False, status='completed'):
        self.directory = directory
        self.prepared = prepared
        self.interrupt = interrupt
        self.status = status
        self.thread = 'thread-exact'
        self.turn = 'turn-exact'
        self.methods = []
        self.sent = []
        self.frames = []
        self.prompt = prepared['invocation']['arguments']['message']
        self.member = prepared['members'][0]['member_key']
        self.raw = ('not semantic JSON: cafe\u0301' if malformed else json.dumps({
            'format': 'jai.semantic-return/1', 'results': [_choice(prepared['members'][0]['packet'])]
        }, ensure_ascii=False))
        self.final = {'id': 'item-exact', 'type': 'agentMessage', 'phase': 'final_answer', 'text': self.raw}
        self.history = []
        self.role_reads = ()
        self.prepare_roles = None if malformed else ['software-engineer']
        self.confirm_selection = lambda receipt: receipt

    def call(self, method, params, deadline, observe=None):
        self.methods.append(method)
        if method == 'thread/start':
            assert params['environments'] == []
            assert params['approvalPolicy'] == 'never'
            assert [item['name'] for item in params['dynamicTools']] == [carrier.TOOL]
            choices = params['dynamicTools'][0]['inputSchema']['properties']['request']['anyOf'][-1]
            self.role_schema = choices['properties']['role']
            return {'thread': {'id': self.thread, 'environments': []}, 'approvalPolicy': 'never',
                    'sandbox': {'type': 'readOnly', 'networkAccess': False}}
        if method == 'mcpServerStatus/list':
            assert params == {'threadId': self.thread}
            return {'data': [], 'nextCursor': None}
        if method == 'thread/read':
            return {'thread': {'id': self.thread, 'turns': self.history}}
        assert method == 'turn/start' and params['threadId'] == self.thread
        assert params['input'][0]['text'].encode('utf-8') == self.prompt.encode('utf-8')
        expected_schema = self.prepared.get('worker_content_schema')
        if expected_schema is None:
            expected_schema = carrier.structured.project_codex_schema(self.prepared['output_schema'])
        assert params['outputSchema'] == expected_schema
        text = {'type': 'text', 'text': self.prompt}
        turn = {'id': self.turn, 'status': self.status,
                'items': [{'type': 'userMessage', 'content': [text]}, self.final]}
        self.history = [turn]
        if self.interrupt == 'after_send':
            raise carrier.CarrierError('Controlled loss before acknowledgment')
        ids = {'threadId': self.thread, 'turnId': self.turn}
        request = {'id': 'bounded-read', 'operation': 'read', 'handle': 'catalogue'}
        for identifier, thread, member in [(11, self.thread, 'foreign'),
                                           (12, 'foreign-thread', self.member),
                                           (13, self.thread, self.member)]:
            self.frames.append({'id': identifier, 'method': 'item/tool/call',
                                'params': {**ids, 'threadId': thread, 'tool': carrier.TOOL,
                                           'arguments': {'request': request, **({'member_key': member} if member == 'foreign' else {})}}})
        for identifier, role in enumerate(self.role_reads, 20):
            self.frames.append({'id': identifier, 'method': 'item/tool/call', 'params': {
                **ids, 'tool': carrier.TOOL, 'arguments': {'request': {
                    'id': role, 'operation': 'read_role_instruction', 'role': role}}}})
        if self.prepare_roles is not None:
            self.frames.append({'id': 40, 'method': 'item/tool/call', 'params': {
                **ids, 'tool': carrier.TOOL, 'arguments': {'request': {
                    'id': 'prepare', 'operation': 'prepare_selection', 'roles': self.prepare_roles}}}})
        self.frames.extend([
            {'method': 'item/completed', 'params': {**ids, 'item': {
                'id': 'commentary', 'type': 'agentMessage', 'phase': 'commentary', 'text': 'ignored'}}},
            {'method': 'item/completed', 'params': {**ids, 'item': self.final}},
            {'method': 'turn/completed', 'params': {**ids, 'turn': turn}},
        ])
        return {'turn': {'id': self.turn}}

    def receive(self, deadline):
        if self.interrupt == 'after_ack':
            raise carrier.CarrierError('Controlled loss after acknowledgment')
        return self.frames.pop(0)

    def send(self, frame, deadline):
        self.sent.append(frame)
        if frame['id'] != 40 or not frame['result']['success']:
            return
        metadata = json.loads(frame['result']['contentItems'][0]['text'])
        if 'selection_receipt' in metadata:
            value = json.loads(self.raw)
            receipt = self.confirm_selection(metadata['selection_receipt'])
            if receipt is not None:
                selection = value['work'] if 'work' in value else value['results'][0]
                selection['selection_receipt'] = receipt
            self.raw = json.dumps(value, ensure_ascii=False)
            self.final['text'] = self.raw

    def deny(self, frame, deadline):
        if 'id' in frame:
            self.sent.append({'id': frame['id'], 'error': 'denied'})


@pytest.fixture
def ready(tmp_path):
    session = _layer_session(tmp_path, aggregate_limit_ms=None, single_member=True)
    offered = session.next()
    directory = tmp_path / 'receipts'
    directory.mkdir()
    return session, offered, directory


def test_carrier_pauses_unqualified_structured_dispatch_before_work(ready, monkeypatch):
    session, offered, directory = ready
    peer = Mock(spec=carrier.Stdio)
    diagnostic = {'interface': 'turn/start.outputSchema', 'version': 'test-app-server',
                  'model': 'test-model', 'status': 'unsupported', 'category': 'schemaNotEnforced'}
    qualify = Mock(side_effect=carrier.StructuredCapabilityError(diagnostic))
    monkeypatch.setattr(carrier, '_require_structured', qualify)
    published = []
    assert carrier.drive_parallel(session, peer, directory, 1, published.append) == 2
    qualify.assert_called_once()
    peer.call.assert_not_called()
    assert session.status(offered['invocation_id'])['state'] == 'prepared'
    assert published[-1]['diagnostic'] == diagnostic
    assert published[-1]['reason'] == 'structured-output-capability'
    assert list(directory.iterdir()) == []


def test_carrier_preserves_terminal_schema_rejection_diagnostic(ready, monkeypatch):
    session, offered, directory = ready
    peer = AppServer(directory, offered['prepared'], status='failed')
    original = peer.call

    def respond(method, *args, **kwargs):
        result = original(method, *args, **kwargs)
        if method == 'turn/start':
            peer.history[0]['error'] = {'message': 'Invalid output schema: private upstream detail'}
        return result

    monkeypatch.setattr(peer, 'call', respond)
    notices = []
    assert carrier.drive_parallel(session, peer, directory, 1, notices.append) == 2
    invocation = offered['invocation_id']
    assert session.status(invocation)['state'] == 'cancelled'
    assert peer.methods.count('turn/start') == 1
    assert notices[-1]['diagnostic'] == {
        'category': 'schemaRejected', 'turn_status': 'failed', 'version': 'unknown',
        'model': offered['prepared']['invocation']['arguments'].get('model') or 'inherit',
        'interface': 'turn/start.outputSchema', 'status': 'unsupported-exact-schema',
    }
    assert carrier.carry(session, invocation, peer, directory)['diagnostic']['version'] == 'unknown'
    assert peer.methods.count('turn/start') == 1
    assert 'private upstream detail' not in json.dumps(notices)


def test_operator_progress_is_bounded_and_keeps_stdout_clear(monkeypatch, capsys):
    monkeypatch.setattr(carrier.time, 'strftime', lambda *_: '09:34:12Z')
    carrier._announce('start', {'owner': {'layer': 2, 'question': 'what',
                                         'work_item': 'task\n\x1b[31m' + 'x' * 100},
                                'responsibility': 'author', 'phase': 'work'})
    carrier._activity_line('x' * 200)
    output = capsys.readouterr()
    assert output.out == ''
    preview, status = output.err.splitlines()
    prefix = '09:34:12Z start L2 what author/work '
    assert preview.startswith(prefix + 'task')
    assert len(preview.removeprefix(prefix)) == 100 and preview.endswith('...')
    assert '\x1b' not in preview
    assert len(status) == 160 and status.endswith('...')


def test_carrier_binds_tools_and_admits_exact_final_once(ready, capsys):
    session, offered, directory = ready
    invocation = offered['invocation_id']
    peer = AppServer(directory, offered['prepared'])
    result = carrier.carry(session, invocation, peer, directory, announce=carrier._announce)
    assert result['status'] == 'returned'
    output = capsys.readouterr()
    assert output.out == ''
    assert 'start L1' in output.err and 'setter/selection Resolve' in output.err
    replies = {item['id']: item for item in peer.sent}
    assert replies[11]['result']['success'] is False
    assert 'error' in replies[12]
    assert replies[13]['result']['success'] is True
    read_reply = replies[13]['result']['contentItems']
    assert len(read_reply) == 2
    assert read_reply[1]['text'].encode('utf-8') == (carrier.wire.PACKAGE.parents[2] / 'roles.json').read_bytes()
    actual = session.store.read().invocations[invocation]
    assert session.store._blob(actual['raw_return_blob_id']) == peer.raw.encode('utf-8')
    head = session.store.read().head
    replay = carrier.carry(session, invocation, peer, directory, announce=carrier._announce)
    assert replay['completion']['status'] == 'already_committed'
    assert capsys.readouterr().err == ''
    assert session.store.read().head == head
    assert peer.methods == ['thread/start', 'mcpServerStatus/list', 'turn/start']


class ScopedAppServer(AppServer):
    """Script the installed protocol's worker acknowledgments and token frames."""

    def __init__(self, directory, prepared, *, tokens=10, **options):
        super().__init__(directory, prepared, **options)
        self.tokens = tokens
        self.ack_overrides = {}
        self.offered_operations = set()

    def call(self, method, params, deadline, observe=None):
        if method == 'turn/interrupt':
            self.methods.append(method)
            assert params == {'threadId': self.thread, 'turnId': self.turn}
            return {}
        result = super().call(method, params, deadline, observe)
        if method == 'thread/start':
            assert params['allowProviderModelFallback'] is False
            assert params['serviceTier'] == 'default'
            result.update(model=params['model'], modelProvider='openai', serviceTier='default',
                          cwd=str(self.directory), runtimeWorkspaceRoots=[str(self.directory)],
                          instructionSources=[], reasoningEffort=params['config']['model_reasoning_effort'])
            result['thread'].update(turns=[], historyMode='legacy', ephemeral=False)
            result.update(self.ack_overrides)
            schema = params['dynamicTools'][0]['inputSchema']['properties']['request']['anyOf']
            self.offered_operations = {shape['properties']['operation']['const'] for shape in schema}
        if method == 'turn/start' and self.tokens is not None:
            assert params['environments'] == [] and params['serviceTierForTurn'] == 'default'
            self.frames.insert(0, {'method': 'thread/tokenUsage/updated', 'params': {
                'threadId': self.thread, 'turnId': self.turn, 'tokenUsage': {'total': {
                    'inputTokens': 5, 'outputTokens': 5, 'totalTokens': self.tokens}}}})
        return result


def _scope(*, max_tokens=50, permitted=lambda: True):
    cutoff = time.monotonic() + 10
    return SimpleNamespace(binding='b' * 64, cutoff=lambda: cutoff,
                           max_tokens=max_tokens, permitted=permitted)


def test_scoped_carrier_pins_model_usage_and_capture(ready):
    """Scoped success preserves exact native capture, and repeated reads have no model effect."""
    session, offered, directory = ready
    invocation, prepared = offered['invocation_id'], offered['prepared']
    peer, control = ScopedAppServer(directory, prepared), _scope()
    assert carrier.read_scoped_receipt(directory, invocation, control.binding) is None
    assert carrier.carry(session, invocation, peer, directory, control=control)['status'] == 'returned'
    receipt = carrier.read_scoped_receipt(directory, invocation, control.binding)
    assert receipt['observed_model'] == prepared['invocation']['arguments']['model']
    assert receipt['observed_effort'] == prepared['invocation']['arguments']['reasoning_effort']
    assert receipt['worker_policy'] == {
        'approval_policy': 'never', 'sandbox': 'readOnly', 'network_access': False,
        'environment_count': 0, 'workspace_root_count': 1, 'mcp_server_count': 0,
        'model_provider': 'openai', 'broker_operations_offered': sorted(peer.offered_operations),
    }
    assert receipt['app_server_usage']['total']['totalTokens'] == 10
    assert receipt['capture']['item_id'] == peer.final['id'] and receipt['stage'] == 'terminal'
    assert receipt['raw'] == peer.raw == session.store._blob(
        session.store.read().invocations[invocation]['raw_return_blob_id']).decode()
    replay = carrier.carry(session, invocation, peer, directory, control=control, recovery_only=True)
    assert replay['completion']['status'] == 'already_committed'
    with pytest.raises(carrier.InvocationError, match='different attempt'):
        carrier.read_scoped_receipt(directory, invocation, 'a' * 64)
    with pytest.raises(carrier.InvocationError, match='original carrier controls'):
        carrier.carry(session, invocation, peer, directory)
    path, = directory.glob('*.json')
    path.write_text(json.dumps({**receipt, 'raw': 'partially corrupted capture'}))
    with pytest.raises(carrier.InvocationError, match='corrupt'):
        carrier.read_scoped_receipt(directory, invocation, control.binding)
    assert peer.methods == ['thread/start', 'mcpServerStatus/list', 'turn/start']


@pytest.mark.parametrize(('tokens', 'ceiling', 'reason'), [
    (10, 10, 'token-limit'),
    (4, 50, 'invalid-usage'),
    (None, 50, 'usage-unavailable'),
])
def test_scoped_carrier_fences_capture_on_missing_or_exhausted_usage(ready, tokens, ceiling, reason):
    """Capture late output for diagnosis and never admit it after an invalid usage boundary."""
    session, offered, directory = ready
    invocation = offered['invocation_id']
    peer = ScopedAppServer(directory, offered['prepared'], tokens=tokens)
    control = _scope(max_tokens=ceiling)
    assert carrier.carry(session, invocation, peer, directory, control=control)['status'] == 'cancelled'
    receipt = carrier.read_scoped_receipt(directory, invocation, control.binding)
    assert receipt['stage'] == 'stopped' and receipt['fenced'] == reason
    assert receipt['raw'] == peer.raw and receipt['capture']['item_id'] == peer.final['id']
    assert 'raw_return_blob_id' not in session.store.read().invocations[invocation]
    assert ('turn/interrupt' in peer.methods) == (tokens is not None)
    if tokens is not None:
        assert all(not frame.get('result', {}).get('success', False) for frame in peer.sent)


def test_scoped_recovery_only_and_model_mismatch_cannot_start_a_turn(ready):
    session, offered, directory = ready
    invocation = offered['invocation_id']
    peer, control = ScopedAppServer(directory, offered['prepared']), _scope()
    with pytest.raises(carrier.InvocationError, match='no durable sent turn'):
        carrier.carry(session, invocation, peer, directory, control=control, recovery_only=True)
    assert not peer.methods
    peer.ack_overrides['model'] = 'substituted-model'
    with pytest.raises(carrier.InvocationError, match='exact fresh scoped worker'):
        carrier.carry(session, invocation, peer, directory, control=control)
    assert peer.methods == ['thread/start']


def test_native_scheduler_respects_scoped_intent_before_any_receipt(ready):
    """The ordinary native scheduler cannot take over an already reserved carrier invocation."""
    session, offered, directory = ready
    invocation = offered['invocation_id']
    peer = AppServer(directory, offered['prepared'])
    canonical = carrier._canonical_carrier_directory(session, create=True)
    intent = carrier._receipt_path(canonical, invocation).with_suffix('.w11-intent.json')
    intent.write_text('{}')
    with pytest.raises(carrier.InvocationError, match='Scoped launch intent'):
        carrier.carry(session, invocation, peer, directory)
    published = []
    assert carrier.drive_parallel(session, peer, directory, 1, published.append) == 2
    assert not peer.methods
    assert session.status(invocation)['state'] == 'prepared'


def test_scoped_broker_excludes_and_denies_an_unadvertised_mutation(ready, monkeypatch):
    session, offered, directory = ready
    invocation = offered['invocation_id']
    peer, control = ScopedAppServer(directory, offered['prepared']), _scope()
    request, original = session.request, peer.call
    reached = []

    def relay(invocation, member, request_body):
        reached.append(request_body['operation'])
        return request(invocation, member, request_body)

    def malicious_request(method, params, deadline, observe=None):
        result = original(method, params, deadline, observe)
        if method == 'turn/start':
            peer.frames.insert(1, {'id': 42, 'method': 'item/tool/call', 'params': {
                'threadId': peer.thread, 'turnId': peer.turn, 'tool': carrier.TOOL,
                'arguments': {'request': {'id': 'outside-grant', 'operation': 'propose'}}}})
        return result

    monkeypatch.setattr(peer, 'call', malicious_request)
    monkeypatch.setattr(session, 'request', relay)
    assert carrier.carry(session, invocation, peer, directory, control=control)['status'] == 'returned'
    assert peer.offered_operations == {'read', 'read_role_instruction', 'search_roles', 'prepare_selection'}
    deny, = [frame['result'] for frame in peer.sent if frame['id'] == 42]
    assert deny['success'] is False
    assert all(operation == 'read' for operation in reached) and reached
    receipt = carrier.read_scoped_receipt(directory, invocation, control.binding)
    assert receipt['broker_denials'] == {'broker-rejected': 1, 'foreign-binding': 1, 'non-read-operation': 1}
    assert 'outside-grant' not in json.dumps(receipt)


@pytest.mark.parametrize('early', [False, True])
def test_scoped_carrier_preserves_exact_model_reroute_and_fences_completion(ready, monkeypatch, early):
    session, offered, directory = ready
    invocation = offered['invocation_id']
    peer, control = ScopedAppServer(directory, offered['prepared']), _scope()
    original = peer.call

    def reroute(method, params, deadline, observe=None):
        result = original(method, params, deadline, observe)
        if method == 'turn/start':
            event = {'method': 'model/rerouted', 'params': {
                'threadId': peer.thread, 'turnId': peer.turn,
                'fromModel': 'original-model', 'toModel': 'substituted-model'}}
            if early:
                observe(event)
            else:
                peer.frames.insert(0, event)
        return result

    monkeypatch.setattr(peer, 'call', reroute)
    assert carrier.carry(session, invocation, peer, directory, control=control)['status'] == 'cancelled'
    receipt = carrier.read_scoped_receipt(directory, invocation, control.binding)
    assert receipt['fenced'] == 'model-rerouted' and receipt['model_reroute']['toModel'] == 'substituted-model'
    assert receipt['raw'] == peer.raw and receipt['scope_sequence'] >= 4
    assert peer.methods.count('turn/start') == peer.methods.count('turn/interrupt') == 1


def test_scoped_carrier_records_zero_effect_after_clock_crosses_cutoff(ready, monkeypatch):
    session, offered, directory = ready
    invocation = offered['invocation_id']
    peer, control = ScopedAppServer(directory, offered['prepared']), _scope()
    now = 100
    monkeypatch.setattr(carrier.time, 'monotonic', lambda: now)
    control.cutoff = lambda: 101
    now += 1
    result = carrier.carry(session, invocation, peer, directory, control=control)
    assert result['status'] == 'not-dispatched'
    receipt = carrier.read_scoped_receipt(directory, invocation, control.binding)
    assert receipt['stage'] == 'not-dispatched'
    assert receipt['capture'] == {'state': 'not-dispatched', 'reason': 'deadline'}
    assert session.status(invocation)['state'] == 'cancelled'
    assert carrier.carry(session, invocation, peer, directory, control=control, recovery_only=True) == result
    assert not peer.methods


@pytest.mark.parametrize('granted', [False, True])
def test_scoped_carrier_uses_final_host_admission_guard(ready, monkeypatch, granted):
    session, offered, directory = ready
    invocation = offered['invocation_id']
    peer, control = ScopedAppServer(directory, offered['prepared']), _scope()
    complete = session.complete
    active = False

    @contextmanager
    def admit():
        nonlocal active
        active = True
        try:
            yield granted
        finally:
            active = False

    def guarded_complete(*args):
        assert active and granted
        return complete(*args)

    control.admission = admit
    monkeypatch.setattr(session, 'complete', guarded_complete)
    outcome = carrier.carry(session, invocation, peer, directory, control=control)
    assert outcome['status'] == ('returned' if granted else 'cancelled')
    assert not active


def test_scoped_recovery_preserves_a_terminal_receipt_across_store_failure(ready, monkeypatch):
    """Recover the same App Server response after the receipt and Store commit separated."""
    session, offered, directory = ready
    invocation = offered['invocation_id']
    peer, control = ScopedAppServer(directory, offered['prepared']), _scope()
    complete = session.complete

    def store_unavailable(*args):
        raise OSError('Controlled interruption before the Store append')

    monkeypatch.setattr(session, 'complete', store_unavailable)
    with pytest.raises(OSError, match='Controlled interruption'):
        carrier.carry(session, invocation, peer, directory, control=control)
    pending = carrier.read_scoped_receipt(directory, invocation, control.binding)
    assert pending['stage'] == 'terminal'
    assert carrier.scoped_usage(pending['app_server_usage'])['total_tokens'] == 10
    assert session.status(invocation)['state'] == 'running'
    monkeypatch.setattr(session, 'complete', complete)
    result = carrier.carry(session, invocation, peer, directory, control=control, recovery_only=True)
    assert result['status'] == 'returned'
    assert peer.methods == ['thread/start', 'mcpServerStatus/list', 'turn/start']


def test_scoped_recovery_rechecks_cancelled_lease_before_admitting_terminal(ready, monkeypatch):
    """A stored actual final response cannot become applicable after the lease ends."""
    session, offered, directory = ready
    invocation = offered['invocation_id']
    peer = ScopedAppServer(directory, offered['prepared'])
    permitted = True
    control = _scope(permitted=lambda: permitted)
    complete = session.complete

    def store_unavailable(*args):
        raise OSError('Controlled interruption before the Store append')

    monkeypatch.setattr(session, 'complete', store_unavailable)
    with pytest.raises(OSError, match='Controlled interruption'):
        carrier.carry(session, invocation, peer, directory, control=control)
    permitted = False
    monkeypatch.setattr(session, 'complete', complete)
    result = carrier.carry(session, invocation, peer, directory, control=control, recovery_only=True)
    assert result['status'] == 'cancelled'
    capture = carrier.read_scoped_receipt(directory, invocation, control.binding)
    assert capture['fenced'] == 'permission-ended' and capture['raw'] == peer.raw
    assert 'raw_return_blob_id' not in session.store.read().invocations[invocation]
    assert peer.methods == ['thread/start', 'mcpServerStatus/list', 'turn/start']


@pytest.mark.parametrize('early', [False, True])
def test_provider_observations_capture_boundaries_and_cumulative_tokens(ready, monkeypatch, early):
    """Track attributable frames and the latest cumulative usage once per invocation."""
    from governed_telemetry import Telemetry

    session, offered, directory = ready
    invocation = offered['invocation_id']
    peer = AppServer(directory, offered['prepared'])
    original = peer.call
    path = directory / 'controlled-telemetry.jsonl'
    session.telemetry = Telemetry(path)
    ticks = iter(range(1_000, 2_000, 10))
    monkeypatch.setattr(carrier.time, 'monotonic_ns', lambda: next(ticks))
    monkeypatch.setattr(carrier.time, 'time_ns', lambda: 100_000)

    def call(method, params, deadline, observe=None):
        result = original(method, params, deadline, observe)
        if method == 'turn/start':
            if early:
                observe({'method': 'item/completed', 'params': {
                    'threadId': peer.thread, 'turnId': peer.turn, 'item': {
                        'id': 'early', 'type': 'agentMessage', 'phase': 'commentary', 'text': 'private'}}})
            for total in (8, 10):
                peer.frames.insert(-1, {'method': 'thread/tokenUsage/updated', 'params': {
                    'threadId': peer.thread, 'turnId': peer.turn,
                    'tokenUsage': {'total': {'inputTokens': 4, 'outputTokens': total - 4,
                                             'totalTokens': total}, 'last': {'totalTokens': 2}}}})
        return result

    monkeypatch.setattr(peer, 'call', call)
    assert carrier.carry(session, invocation, peer, directory)['status'] == 'returned'
    rows = [json.loads(line) for line in path.read_text().splitlines()]
    first, = [row for row in rows if row['event'] == 'provider_first']
    last, = [row for row in rows if row['event'] == 'provider_last']
    usage, = [row for row in rows if row['event'] == 'provider_usage']
    assert first['phase'] == ('progress' if early else 'turn_acknowledged')
    assert last['phase'] == 'terminal'
    assert first['observed_monotonic_ns'] < last['observed_monotonic_ns']
    assert first['observed_wall_ns'] == last['observed_wall_ns'] == 100_000
    assert usage['total_tokens'] == 10 and usage['output_tokens'] == 6
    assert usage['cumulative'] is True and usage['invocation_id'] == invocation
    assert any(row['event'] == 'broker_boundary' and row['duration_ns'] > 0 for row in rows)
    assert all('text' not in row and 'prompt' not in row for row in rows)


@pytest.mark.parametrize('read_role', ['business-analyst', 'business-case-analyst'])
def test_carrier_rejects_selection_without_exact_catalogue_read(ready, read_role):
    """A different or nonexistent role read cannot qualify an exact selection."""
    session, offered, directory = ready
    peer = AppServer(directory, offered['prepared'])
    peer.role_reads = (read_role,)
    peer.prepare_roles = None
    invocation = offered['invocation_id']
    carrier.carry(session, invocation, peer, directory)
    assignment = offered['members'][0]['assignment']
    fresh = layered.LayeredSession.open(session.locator).store.read()
    assert (assignment['version_id'], 'default') not in fresh.execution_plans
    context = fresh.invocations[invocation]['members'][0]['context']
    run_id = fresh.resolve(context, 'context')['run_id']
    assert fresh.run_states[run_id] == 'quarantined'


@pytest.mark.parametrize('roles, final_roles, receipt_change, diagnosis', [
    (['software-engineer'], ['software-engineer'], lambda receipt: receipt, None),
    (['software-engineer', 'business-analyst'], ['business-analyst', 'software-engineer'],
     lambda receipt: receipt, None),
    (['software-engineer'], ['software-engineer'], lambda receipt: None, 'selection-receipt-missing'),
    (['software-engineer'], ['software-engineer'], lambda receipt: '0' * len(receipt), 'selection-receipt-invalid'),
    (['software-engineer', 'business-analyst'], ['software-engineer'],
     lambda receipt: receipt, 'selection-receipt-mismatch'),
    (['software-engineer', '?'], ['software-engineer'], lambda receipt: receipt, 'selection-receipt-missing'),
    pytest.param(None, None, lambda receipt: receipt, None, id='seventeen-eligible-roles'),
])
def test_carrier_prepares_selection_in_one_broker_call(ready, roles, final_roles, receipt_change, diagnosis):
    """Bind the returned staffing to the exact fully prepared choice in this turn."""
    session, offered, directory = ready
    peer = AppServer(directory, offered['prepared'])
    if roles is None:
        run, _ = session._member(offered['invocation_id'], 'member:0', running=False)
        roles = final_roles = list(carrier._role_choices(run.execution)[:17])
        assert len(roles) == 17
    peer.role_reads = ()
    peer.prepare_roles = roles
    peer.confirm_selection = receipt_change
    body = json.loads(peer.raw)
    body['results'][0]['specialties'] = final_roles
    peer.raw = peer.final['text'] = json.dumps(body)
    carrier.carry(session, offered['invocation_id'], peer, directory)
    reply = next(frame['result'] for frame in peer.sent if frame['id'] == 40)
    assert reply['success'] is ('?' not in roles)
    assignment = offered['members'][0]['assignment']
    state = session.store.read()
    assert ((assignment['version_id'], 'default') in state.execution_plans) is (diagnosis is None)
    if diagnosis:
        rejected, = state.structured_return_failures[(assignment['version_id'], 'selection')]
        assert rejected['diagnostic']['rule'] == diagnosis
    if reply['success']:
        receipt, *instructions = reply['contentItems']
        metadata = json.loads(receipt['text'])
        assert metadata['selection_ready'] == roles
        assert len(metadata['selection_receipt']) == 16
        expected = carrier.provider.selection_receipt(offered['invocation_id'], offered['members'][0]['member_key'],
            offered['members'][0]['assignment'], 'prepare', roles)
        assert metadata['selection_receipt'] == expected[:16]
        assert len(instructions) == len(roles)
        assert all(item['text'] for item in instructions)


def test_carrier_reports_ineligible_role_and_prepares_fresh_staffing_on_repair(ready, monkeypatch):
    """An infrastructure agent ID is not a choice to preserve during repair."""
    session, offered, directory = ready
    peer = AppServer(directory, offered['prepared'])
    peer.role_reads = ()
    invalid = 'agent-evidence-rationale-reviewer'
    peer.prepare_roles = [invalid]
    body = json.loads(peer.raw)
    body['results'][0]['specialties'] = [invalid]
    peer.raw = peer.final['text'] = json.dumps(body)
    with monkeypatch.context() as scoped:
        prepare = Mock(wraps=session.prepare)
        scoped.setattr(session, 'prepare', prepare)
        with carrier._capture_diagnostics(directory, True):
            carrier.carry(session, offered['invocation_id'], peer, directory, _prepared=offered['prepared'])
        prepare.assert_not_called()
    trace, = directory.glob('debug-*.jsonl')
    rows = [json.loads(line) for line in trace.read_text().splitlines()]
    admission, = [row for row in rows if row['event'] == 'admission']
    assert admission['status'] == 'returned'
    member, = admission['members']
    assert member['state'] == 'quarantined'
    assert 'selection-role-ineligible' in member['error']
    rejection = next(frame['result'] for frame in peer.sent if frame['id'] == 40)
    assert json.loads(rejection['contentItems'][0]['text'])['error']['code'] == 'P_SELECTION_ROLE'
    assignment = offered['members'][0]['assignment']
    failed, = session.store.read().structured_return_failures[(assignment['version_id'], 'selection')]
    assert failed['diagnostic']['rule'] == 'selection-role-ineligible'
    assert failed['diagnostic']['path'] == '/results/0/specialties/0'

    retry = session.next()
    view = retry['prepared']['model_view']['members'][0]
    assert 'repair_input' not in view
    assert any('Select afresh from the exact eligible professional catalogue' in text
               for text in view['mandatory'])
    peer = AppServer(directory, retry['prepared'])
    peer.thread += '-repair'
    carrier.carry(session, retry['invocation_id'], peer, directory)
    assert (assignment['version_id'], 'default') in session.store.read().execution_plans


def test_carrier_admission_requires_observed_selection_projection(ready, monkeypatch):
    """A bound new carrier turn cannot complete as an unstructured selection."""
    session, offered, directory = ready
    original_complete = session.complete

    def omit_projection(invocation, raw, capture):
        capture = {key: value for key, value in capture.items()
                   if key not in {'structured_output', 'structured_projection'}}
        return original_complete(invocation, raw, capture)

    monkeypatch.setattr(session, 'complete', omit_projection)
    carrier.carry(session, offered['invocation_id'], AppServer(directory, offered['prepared']), directory)
    assignment = offered['members'][0]['assignment']
    state = layered.LayeredSession.open(session.locator).store.read()
    assert (assignment['version_id'], 'default') not in state.execution_plans
    rejected, = state.structured_return_failures[(assignment['version_id'], 'selection')]
    assert rejected['diagnostic']['rule'] == 'selection-transport-mismatch'


@pytest.mark.parametrize('point', ['after_send', 'after_ack'])
def test_carrier_recovers_observed_turn_without_redispatch(ready, point):
    session, offered, directory = ready
    peer = AppServer(directory, offered['prepared'], interrupt=point)
    invocation = offered['invocation_id']
    with pytest.raises(carrier.CarrierError, match='Controlled loss'):
        carrier.carry(session, invocation, peer, directory)
    resumed = layered.LayeredSession.open(session.locator)
    peer.history, history = [], peer.history
    with pytest.raises(carrier.CarrierError, match='uncertain'):
        carrier.carry(resumed, invocation, peer, directory)
    peer.history = history
    assert carrier.carry(resumed, invocation, peer, directory)['status'] == 'returned'
    assert peer.methods == ['thread/start', 'mcpServerStatus/list', 'turn/start', 'thread/read', 'thread/read']


@pytest.mark.parametrize('event_thread,response,stage', [
    ('worker', 'deadline', 'bound'),
    ('foreign', 'deadline', 'sending'),
    ('worker', 'matching', 'bound'),
    ('worker', 'conflict', 'bound'),
])
def test_carrier_persists_matching_start_notification(ready, monkeypatch, event_thread, response, stage):
    """Keep exact provider start evidence even if the correlated RPC reply is lost."""
    session, offered, directory = ready
    invocation = offered['invocation_id']
    peer = AppServer(directory, offered['prepared'])
    original_call = peer.call
    clock = 1000.0
    monkeypatch.setattr(carrier.time, 'monotonic', lambda: clock)

    def call(method, params, deadline, observe=None):
        nonlocal clock
        result = original_call(method, params, deadline, observe)
        if method != 'turn/start':
            return result
        thread = peer.thread if event_thread == 'worker' else 'foreign-thread'
        observe({'method': 'turn/started', 'params': {
            'threadId': thread, 'turn': {'id': peer.turn, 'status': 'inProgress'}}})
        if response == 'deadline':
            clock = deadline
            raise carrier.CarrierDeadline('Controlled acknowledgment deadline')
        if response == 'conflict':
            return {'turn': {'id': 'conflicting-turn'}}
        return result

    monkeypatch.setattr(peer, 'call', call)
    if response == 'deadline':
        with pytest.raises(carrier.CarrierDeadline, match='Controlled acknowledgment deadline'):
            carrier.carry(session, invocation, peer, directory)
    elif response == 'conflict':
        with pytest.raises(carrier.InvocationError, match='conflict'):
            carrier.carry(session, invocation, peer, directory)
    else:
        assert carrier.carry(session, invocation, peer, directory)['status'] == 'returned'
    receipt = json.loads(next(directory.glob('*.json')).read_bytes())
    assert receipt['stage'] == ('terminal' if response == 'matching' else stage)
    assert receipt.get('turn') == (peer.turn if stage == 'bound' else None)
    if response != 'matching':
        status = session.status(invocation)
        assert status['state'] == ('running' if stage == 'bound' else 'prepared')
        assert status.get('handle') == (f'{peer.thread}/{peer.turn}' if stage == 'bound' else None)
    if stage == 'bound' and response == 'deadline':
        resumed = layered.LayeredSession.open(session.locator)
        assert carrier.carry(resumed, invocation, peer, directory)['status'] == 'returned'
    assert peer.methods.count('turn/start') == 1


def test_carrier_replaces_unused_staged_thread_and_replays_cached_terminal(ready, monkeypatch):
    session, offered, directory = ready
    invocation = offered['invocation_id']
    peer = AppServer(directory, offered['prepared'])
    observe = carrier._observe_live
    with monkeypatch.context() as patch:
        def interrupted(*args, **kwargs):
            raise carrier.CarrierError('Before dispatch')
        patch.setattr(carrier, '_observe_live', interrupted)
        with pytest.raises(carrier.CarrierError, match='Before dispatch'):
            carrier.carry(session, invocation, peer, directory)
    assert peer.methods == ['thread/start', 'mcpServerStatus/list']
    assert carrier._observe_live is observe
    with monkeypatch.context() as patch:
        def interrupted(*args):
            raise carrier.CarrierError('After terminal capture')
        patch.setattr(session, 'complete', interrupted)
        with pytest.raises(carrier.CarrierError, match='After terminal capture'):
            carrier.carry(session, invocation, peer, directory)
    resumed = layered.LayeredSession.open(session.locator)
    assert carrier.carry(resumed, invocation, peer, directory)['status'] == 'returned'
    assert peer.methods == ['thread/start', 'mcpServerStatus/list', 'thread/start', 'mcpServerStatus/list', 'turn/start']


def test_carrier_retains_malformed_terminal_without_semantic_admission(ready):
    session, offered, directory = ready
    invocation = offered['invocation_id']
    peer = AppServer(directory, offered['prepared'], malformed=True)
    carrier.carry(session, invocation, peer, directory)
    physical = session.store.read().invocations[invocation]
    assert session.store._blob(physical['raw_return_blob_id']) == peer.raw.encode()
    assert not physical['members'][0].get('return_blob_id')
    assert session.status(invocation)['members'][0]['state'] != 'returned'


@pytest.mark.parametrize('status', ['completed', 'failed'])
def test_probe_provider_runs_one_isolated_turn(worker_peer, monkeypatch, capsys, status):
    """The CLI correlates the exact turn and reports only bounded provider facts."""
    from contextlib import nullcontext
    import sys

    peer, started, inventory = worker_peer
    thread = started['thread']['id']
    terminal = {'method': 'turn/completed', 'params': {'threadId': thread, 'turn': {
        'id': 'probe-turn', 'status': status, 'error': {
            'message': 'private provider text',
            'codexErrorInfo': {'httpConnectionFailed': {'httpStatusCode': 401}},
        },
    }}}
    peer.call.side_effect = [
        {'account': {'email': 'private account identity'} if status == 'completed' else None,
         'requiresOpenaiAuth': True},
        started, inventory, {'turn': {'id': 'probe-turn'}},
    ]
    peer.receive.side_effect = [
        {'method': 'turn/completed', 'params': {'threadId': thread, 'turn': {'id': 'another-turn'}}},
        terminal,
    ]
    monkeypatch.setattr(carrier, 'Stdio', lambda binary, _: Mock(binary=binary, open=lambda: nullcontext(peer)))
    assert carrier.main(['--codex', sys.executable, 'probe']) == (0 if status == 'completed' else 2)
    result = json.loads(capsys.readouterr().out)
    expected = {'account_present': status == 'completed', 'requires_openai_auth': True,
                'phase': 'turn', 'status': 'passed' if status == 'completed' else 'failed'}
    if status == 'failed':
        expected['diagnostic'] = {'category': 'httpConnectionFailed', 'http_status': 401}
    assert result == expected
    assert [call.args[0] for call in peer.call.call_args_list] == [
        'account/read', 'thread/start', 'mcpServerStatus/list', 'turn/start',
    ]
    assert peer.call.call_args_list[0].args[1] == {'refreshToken': False}
    assert peer.call.call_args.args[1]['input'][0]['text'] == 'Reply with OK. Do not use tools.'


def test_probe_provider_reports_local_start_failure(tmp_path):
    """Separate missing selection, path resolution and denied execution."""
    import errno

    assert carrier.probe_provider('') == {
        'phase': 'executable', 'status': 'local_error', 'error_type': 'ExecutableNotSelected',
    }
    assert carrier.probe_provider(tmp_path / 'missing') == {
        'phase': 'executable', 'status': 'local_error', 'error_type': 'FileNotFoundError',
        'errno': errno.ENOENT,
    }
    assert carrier.probe_provider(tmp_path) == {
        'phase': 'executable', 'status': 'local_error', 'error_type': 'NotARegularFile',
    }
    denied = tmp_path / 'nonexecutable'
    denied.write_text('fixture')
    denied.chmod(0o600)
    assert carrier.probe_provider(denied) == {
        'phase': 'spawn', 'status': 'local_error', 'error_type': 'PermissionError',
        'errno': errno.EACCES,
    }


def test_stdio_roundtrips_utf8_and_rejects_unsolicited_tools(tmp_path):
    """Exercise actual local wire bytes against a disposable stdio executable."""
    executable = tmp_path / 'fake-codex'
    executable.write_text(dedent("""\
        #!/usr/bin/env python3
        import json
        import sys
        assert sys.argv[1:3] == ['app-server', '--stdio']
        assert 'mcp_servers={}' in sys.argv and 'shell_tool' in sys.argv
        def read():
            return json.loads(sys.stdin.buffer.readline())
        def send(value):
            print(json.dumps(value, ensure_ascii=False), flush=True)
        init = read()
        assert init['method'] == 'initialize' and init['params']['capabilities']['experimentalApi']
        send({'id': init['id'], 'result': {}})
        assert read() == {'method': 'initialized'}
        request = read()
        assert request == {'method': 'fixture/observe', 'params': {'value': 'café'}}
        send({'id': 990, 'method': 'unregistered/tool'})
        denial = read()
        assert denial['id'] == 990 and denial['error']['code'] == -32601
        send({'method': 'fixture/ack', 'params': request['params']})
        request = read()
        assert request['method'] == 'turn/start'
        send({'id': 991, 'method': 'unknown/tool', 'params': {}})
        denied = read()
        assert denied['id'] == 991 and 'error' in denied
        send({'method': 'item/completed', 'params': []})
        send({'id': request['id'], 'result': {'exact': request['params']['text']}})
        read()
    """), encoding='utf-8')
    executable.chmod(0o700)
    phrase = 'Exact cafe\u0301 🛠\nSecond line Ω'
    schema = {'type': 'object', 'properties': {'exact': {'type': 'string'}}}
    peer = carrier.Stdio(executable, tmp_path)
    with carrier._capture_diagnostics(tmp_path, True), peer.open() as rpc:
        assert rpc is peer and peer.process.poll() is None
        deadline = time.monotonic() + 5
        peer.send({'method': 'fixture/observe', 'params': {'value': 'café'}}, deadline)
        request = peer.receive(deadline)
        assert request == {'id': 990, 'method': 'unregistered/tool'}
        peer.deny(request, deadline)
        assert peer.receive(deadline) == {'method': 'fixture/ack', 'params': {'value': 'café'}}
        response = peer.call('turn/start', {'text': phrase, 'outputSchema': schema}, deadline)
    assert peer.process.poll() is not None
    assert response == {'exact': phrase}
    trace, = tmp_path.glob('debug-*.jsonl')
    assert trace.stat().st_mode & 0o777 == 0o600
    rows = [json.loads(line) for line in trace.read_text().splitlines()]
    request, = [row for row in rows if row.get('frame', {}).get('method') == 'turn/start']
    assert request['frame']['params'] == {'text': phrase, 'outputSchema': schema}
    reply, = [row for row in rows if row['event'] == 'rpc_reply' and row['id'] == request['frame']['id']]
    assert reply['monotonic_ns'] >= request['monotonic_ns']
    assert rows[-1]['event'] == 'carrier_timing'


def test_stdio_applies_explicit_host_settings_without_forwarding_ambient_values(tmp_path, monkeypatch, capfd):
    """Run a local non-model process with the exact configured environment and logging boundary."""
    executable = tmp_path / 'fixture-codex'
    executable.write_text(f'#!{sys.executable}\n' + dedent("""\
        import json
        import os
        import sys

        assert sys.argv[1:3] == ['app-server', '--stdio']
        assert 'model_provider="openai"' in sys.argv and 'mcp_servers={}' in sys.argv
        assert os.environ.get('JAI_NATIVE_TEST_ROUTE') == 'native'
        assert 'JAI_NATIVE_TEST_AMBIENT' not in os.environ
        assert os.getcwd() == os.environ.get('JAI_NATIVE_TEST_WORKSPACE')
        print('raw diagnostic fixture', file=sys.stderr, flush=True)
        request = json.loads(sys.stdin.readline())
        assert request['method'] == 'initialize'
        print(json.dumps({'id': request['id'], 'result': {'userAgent': 'local-fixture'}}), flush=True)
        assert json.loads(sys.stdin.readline()) == {'method': 'initialized'}
        sys.stdin.readline()
    """), encoding='utf-8')
    executable.chmod(0o700)
    monkeypatch.setenv('JAI_NATIVE_TEST_AMBIENT', 'fixture')
    peer = carrier.Stdio(executable, tmp_path, env={'JAI_NATIVE_TEST_ROUTE': 'native', 'JAI_NATIVE_TEST_WORKSPACE': str(tmp_path)},
                         config=('model_provider="openai"',), quiet=True)
    with peer.open() as rpc:
        assert rpc.interface_version == 'local-fixture'
    assert capfd.readouterr().err == ''


def test_carrier_stops_an_exact_failed_turn_without_retry(ready):
    """Record a real terminal disposition, while declining semantic admission."""
    session, offered, directory = ready
    invocation = offered['invocation_id']
    peer = AppServer(directory, offered['prepared'], status='failed')
    assert carrier.carry(session, invocation, peer, directory)['status'] == 'cancelled'
    assert session.status(invocation)['state'] == 'cancelled'
    assert carrier.carry(session, invocation, peer, directory)['status'] == 'cancelled'
    assert peer.methods == ['thread/start', 'mcpServerStatus/list', 'turn/start']

@pytest.mark.parametrize('error, expected', [
    ({'message': 'private request body',
      'codexErrorInfo': {'responseStreamConnectionFailed': {'httpStatusCode': 403}}},
     {'category': 'responseStreamConnectionFailed', 'http_status': 403}),
    ({'codexErrorInfo': 'unauthorized'}, {'category': 'unauthorized'}),
    ({'codexErrorInfo': {'responseTooManyFailedAttempts': {'httpStatusCode': True}}},
     {'category': 'responseTooManyFailedAttempts'}),
    ({'codexErrorInfo': 'untrusted name', 'additionalDetails': 'private detail'},
     {'category': 'unclassified'}),
    (None, {'category': 'unreported'}),
])
def test_carrier_retains_bounded_provider_failure(ready, monkeypatch, error, expected):
    """Preserve an exact failed turn's typed diagnostic without provider free text."""
    session, offered, directory = ready
    invocation = offered['invocation_id']
    peer = AppServer(directory, offered['prepared'], status='failed')
    call = peer.call

    def call_with_error(method, *args, **kwargs):
        result = call(method, *args, **kwargs)
        if method == 'turn/start':
            peer.history[0]['error'] = error
        return result

    monkeypatch.setattr(peer, 'call', call_with_error)
    for _ in range(2):
        result = carrier.carry(session, invocation, peer, directory)
        assert result == {'status': 'cancelled', 'diagnostic': {
            'turn_status': 'failed', **expected}}
    capture = json.loads(next(directory.glob('*.json')).read_text())['capture']
    assert capture['provider_error'] == expected
    assert 'private' not in json.dumps(capture)
    assert peer.methods.count('turn/start') == 1


@pytest.mark.parametrize('diagnostic, required', [
    ({'category': 'httpConnectionFailed', 'http_status': 401}, True),
    ({'category': 'unauthorized'}, True),
    ({'category': 'httpConnectionFailed', 'http_status': 403}, False),
    ({'category': 'unreported'}, False),
])
def test_operator_handoff_is_specific_to_confirmed_auth_failure(tmp_path, diagnostic, required):
    import shlex

    binary = tmp_path / "codex's binary"
    locator = tmp_path / 'engagement with spaces.session.json'
    notice = {'status': 'cancelled', 'diagnostic': {'turn_status': 'failed', **diagnostic}}
    action = carrier._host_handoff(notice, binary, locator, 3)
    if not required:
        assert action is None
        return
    assert action['kind'] == 'authenticated-host-launch'
    assert shlex.split(action['command']) == action['argv']
    assert action['argv'][-6:] == [str(binary), '--parallel', '3', 'resume', '--session', str(locator)]


@pytest.mark.parametrize('parallel', [1, 3, None])
def test_cli_401_prompts_authenticated_host_without_redispatch(ready, monkeypatch, capsys, parallel):
    from contextlib import nullcontext
    import sys

    session, offered, directory = ready
    peer = AppServer(directory, offered['prepared'], status='failed')
    original = peer.call

    def respond(method, *args, **kwargs):
        result = original(method, *args, **kwargs)
        if method == 'turn/start':
            peer.history[0]['error'] = {
                'codexErrorInfo': {'httpConnectionFailed': {'httpStatusCode': 401}}}
        return result

    monkeypatch.setattr(peer, 'call', respond)
    monkeypatch.setattr(carrier.Stdio, 'open', lambda _: nullcontext(peer))
    next_work = layered.LayeredSession.next

    def one_ready_turn(current, *args, **kwargs):
        if kwargs.get('observed_running'):
            return {'status': 'waiting'}
        return next_work(current, *args, **kwargs)

    monkeypatch.setattr(layered.LayeredSession, 'next', one_ready_turn)
    args = ['--codex', sys.executable]
    if parallel is not None:
        args.extend(['--parallel', str(parallel), '--json'])
    args.extend(['resume', '--session', str(session.locator)])
    assert carrier.main(args) == 2
    output = capsys.readouterr()
    if parallel is None:
        assert output.out == ''
        assert 'App Server authentication failed' in output.err
        action = json.loads((session.locator.with_suffix('.app-server') / 'operator-action.json').read_text())
        assert action['kind'] == 'authenticated-host-launch'
        assert action['argv'][-5:] == ['--parallel', '3', 'resume', '--session', str(session.locator)]
        assert 'setter/selection Resolve' in output.err
        assert all(len(line) <= 160 for line in output.err.splitlines())
    else:
        notices = [json.loads(line) for line in output.out.splitlines()]
        action, = [notice['operator_action'] for notice in notices if 'operator_action' in notice]
        assert action['kind'] == 'authenticated-host-launch'
        assert action['argv'][-2:] == ['--session', str(session.locator)]
    failed = offered['invocation_id']
    assert session.status(failed)['state'] == 'cancelled'
    assert peer.methods.count('turn/start') == 1
    fresh = session.next()
    assert fresh['status'] == 'invoke' and fresh['invocation_id'] != failed


def test_observe_host_uses_current_driver_lock_without_replaying_journal(tmp_path, monkeypatch, capsys):
    import fcntl

    locator = tmp_path / 'ordinary.session.json'
    locator.write_text(json.dumps({'schema_version': layered.LOCATOR, 'single_member': True}))
    assert carrier.main(['observe-host', '--session', str(locator), '--wait-seconds', '0']) == 0
    assert json.loads(capsys.readouterr().out) == {'host': 'idle', 'observed_active': False}
    directory = locator.with_suffix('.app-server')
    assert not directory.exists()
    foreign = tmp_path / 'foreign'
    foreign.mkdir(mode=0o700)
    directory.symlink_to(foreign, target_is_directory=True)
    with pytest.raises(carrier.CarrierError, match='Private carrier receipt directory'):
        carrier.observe_host(locator, 0)
    directory.unlink()
    directory.mkdir(mode=0o700)
    with (directory / 'driver.lock').open('wb') as host:
        fcntl.flock(host, fcntl.LOCK_EX | fcntl.LOCK_NB)
        assert carrier.observe_host(locator, 0) == {'host': 'active', 'observed_active': True}
        instant = iter([100, 100])
        monkeypatch.setattr(carrier.time, 'monotonic', lambda: next(instant))

        def release(seconds):
            assert seconds == 1
            fcntl.flock(host, fcntl.LOCK_UN)

        monkeypatch.setattr(carrier.time, 'sleep', release)
        assert carrier.observe_host(locator, 5) == {'host': 'idle', 'observed_active': True}


def test_host_publishes_exact_l0_notice_before_stopping(ready, monkeypatch, capsys):
    from contextlib import nullcontext
    import sys

    session, offered, directory = ready
    peer = AppServer(directory, offered['prepared'])
    monkeypatch.setattr(carrier.Stdio, 'open', lambda _: nullcontext(peer))
    episodes = [{'episode': {'version_id': 'root'}, 'package': {'version_id': 'current'},
                 'scope': 'default'}]

    def next_work(_, *, observe_l0, **kwargs):
        observe_l0(episodes)
        observe_l0(episodes)
        live = carrier.observe_host(session.locator, 0)
        # Sample from this thread while the same carrier guard is owned.
        assert live['l0_notice']['episodes'] == episodes
        return {'status': 'paused', 'operator_notices': [{'unit_id': 'review-budget', 'state': 'paused'}]}

    monkeypatch.setattr(layered.LayeredSession, 'next', next_work)
    assert carrier.main(['--codex', sys.executable, 'resume', '--session', str(session.locator)]) == 0
    output = capsys.readouterr()
    assert output.out == ''
    assert output.err.count('L0 operator decision') == 1
    observed = carrier.observe_host(session.locator, 0)
    notice = observed['l0_notice']
    assert observed['host'] == 'idle' and notice['episodes'] == episodes
    assert notice['authority_granted'] is False
    after_notice = carrier.observe_host(session.locator, 0, after=notice['id'])
    assert after_notice['carrier_outcome'] == {
        'status': 'paused', 'operator_notices': [{'unit_id': 'review-budget', 'state': 'paused'}]}
    assert 'l0_notice' not in carrier.observe_host(session.locator, 0, after=notice['id'])
    directory = session.locator.with_suffix('.app-server')
    carrier._save(directory / carrier.L0_NOTICE, {'id': 'cleared', 'episodes': [], 'authority_granted': False})
    assert 'l0_notice' not in carrier.observe_host(session.locator, 0)
    assert not peer.methods


def test_carrier_start_tolerates_a_brief_idle_observer(tmp_path, monkeypatch):
    import fcntl

    lock = tmp_path / 'driver.lock'
    with lock.open('wb') as observing:
        fcntl.flock(observing, fcntl.LOCK_SH)

        def release(delay):
            assert delay == 0.02
            fcntl.flock(observing, fcntl.LOCK_UN)

        monkeypatch.setattr(carrier.time, 'sleep', release)
        with carrier._driver_lock(tmp_path):
            with pytest.raises(BlockingIOError):
                fcntl.flock(observing, fcntl.LOCK_SH | fcntl.LOCK_NB)


def test_stdio_write_is_bounded_when_peer_stops_reading(tmp_path):
    """An unread pipe cannot strand the launcher before dispatch acknowledgment."""
    executable = tmp_path / 'stalled-codex'
    executable.write_text(dedent("""\
        #!/usr/bin/env python3
        import json
        import sys
        from threading import Event
        request = json.loads(sys.stdin.buffer.readline())
        print(json.dumps({'id': request['id'], 'result': {}}), flush=True)
        Event().wait()
    """), encoding='utf-8')
    executable.chmod(0o700)
    with carrier.Stdio(executable, tmp_path).open() as rpc:
        with pytest.raises(carrier.CarrierError, match='write deadline elapsed after partial frame') as error:
            rpc.call('turn/start', {'text': 'a' * 1048576}, time.monotonic() + 0.3)
    assert not isinstance(error.value, carrier.CarrierDeadline)


@pytest.mark.parametrize('gap', ['environment', 'mcp'])
def test_worker_controls_fail_closed_before_dispatch(ready, gap):
    """Refuse task delivery when the actual host acknowledges weaker controls."""
    session, offered, directory = ready

    class WeakHost(AppServer):
        def call(self, method, params, deadline, observe=None):
            result = super().call(method, params, deadline, observe)
            if gap == 'environment' and method == 'thread/start':
                result['thread']['environments'] = [{'id': 'ambient'}]
            if gap == 'mcp' and method == 'mcpServerStatus/list':
                result['data'] = [{'name': 'ambient'}]
            return result

    peer = WeakHost(directory, offered['prepared'])
    before = session.store.read().head
    with pytest.raises(carrier.CarrierError):
        carrier.carry(session, offered['invocation_id'], peer, directory)
    assert 'turn/start' not in peer.methods
    assert session.store.read().head == before

def test_dynamic_broker_schema_advertises_exact_closed_read():
    """A worker sees the same closed read shape that semantic admission validates."""
    from jsonschema import Draft202012Validator
    schema = carrier._tool()['inputSchema']
    validator = Draft202012Validator(schema)
    valid = {'request': {'id': 'catalogue-1', 'operation': 'read', 'handle': 'catalogue'}}
    assert not validator.is_valid({**valid, 'member_key': 'foreign'})
    assert validator.is_valid(valid)
    role_read = {'id': 'role-1', 'operation': 'read_role_instruction', 'role': 'software-engineer'}
    assert validator.is_valid({'request': role_read})
    assert validator.is_valid({'request': {**role_read, 'role': 'unlisted'}})
    assert not validator.is_valid({'request': {**role_read, 'role': ''}})
    assert not validator.is_valid({'request': {**role_read, 'handle': 'instruction:software-engineer'}})
    assert not validator.is_valid({**valid, 'request': {'operation': 'read', 'handle': 'catalogue'}})
    assert not validator.is_valid({**valid, 'request': {**valid['request'], 'path': '/synthetic'}})
    assert not validator.is_valid({**valid, 'request': {'id': 'return', 'operation': 'return', 'value': {}}})
    search = {'id': 'search-1', 'operation': 'search_roles', 'query': 'business analyst'}
    assert validator.is_valid({'request': search})
    assert not validator.is_valid({'request': {**search, 'query': 'x' * 129}})

@pytest.mark.parametrize('raw', [b'cafe\xcc\x81\n', b'\xff'])
def test_read_relay_preserves_exact_text_or_binary_encoding(raw):
    """The App Server gets exact literal text without asking the model to decode base64."""
    reply = {'id': 'actual', 'ok': True, 'result': {'data': base64.b64encode(raw).decode('ascii')}}
    content = carrier._relay_items(reply, {'operation': 'read'})
    assert content == carrier._relay_items(reply, {'operation': 'read_role_instruction'})
    if raw == b'\xff':
        assert json.loads(content[0]['text']) == reply
    else:
        assert json.loads(content[0]['text']) == {
            'id': 'actual', 'ok': True, 'result': {'encoding': 'utf-8', 'content_item': 1}}
        assert content[1]['text'].encode('utf-8') == raw

def test_selection_context_groups_exact_grants_and_preserves_full_catalogue(ready):
    """The worker gets the local mandate and model availability in one scoped read."""
    session, offered, _ = ready
    invocation = offered['invocation_id']
    member = offered['members'][0]['member_key']
    resources = offered['prepared']['model_view']['members'][0]['resources']
    session.start(invocation, 'codex', 'controlled-selection-resource', {'observed': 'controlled fixture'})
    result = session.request(invocation, member, {'id': 'selection-context', 'operation': 'read',
                                                  'handle': resources['selection_context']['handle']})
    bundled = json.loads(base64.b64decode(result['result']['data'], validate=True))
    assert 'slugs_by_category' not in bundled
    run, _ = session._member(invocation, member)
    snapshot = run.execution['snapshot']
    roles = carrier._role_choices(run.execution)
    assert roles == tuple(sorted(row['slug'] for row in snapshot['catalogue']['roles']))
    assert len(roles) == 286
    assert 'role_choices' not in bundled
    assert bundled['inputs']['handle']
    assert roles
    request_schema = carrier._tool()['inputSchema']
    assert request_schema['properties']['request']['anyOf'][-1]['properties']['role'] == {
        'type': 'string', 'minLength': 1}
    assert carrier._tool()['inputSchema'] is request_schema
    def search(query):
        return carrier._response(session, invocation, member, {'tool': carrier.TOOL, 'arguments': {
            'request': {'id': 'find-role', 'operation': 'search_roles', 'query': query}}})['result']

    assert search('Business Analyst')['matches'][0]['slug'] == 'business-analyst'
    assert search('business-case-analyst') == {'matches': [], 'more_matches': False}
    alternatives = search('runbook operations')['matches']
    assert alternatives
    assert all(row['slug'] in roles and set(row) == {'slug', 'name', 'category'} for row in alternatives)
    assert 'operations' in alternatives[0]['name'].casefold()
    assert search('analyst')['more_matches']
    assert len(search('analyst')['matches']) == 12
    for slug in ('software-engineer', 'business-analyst', 'systems-analyst'):
        reply = carrier._response(session, invocation, member, {'tool': carrier.TOOL, 'arguments': {
            'request': {'id': 'instruction-' + slug, 'operation': 'read_role_instruction', 'role': slug}}})
        assert base64.b64decode(reply['result']['data'], validate=True) == snapshot['instructions'][slug]['text'].encode()
    with pytest.raises(carrier.CarrierError, match='outside the choices for this invocation phase'):
        carrier._response(session, invocation, member, {'tool': carrier.TOOL, 'arguments': {
            'request': {'id': 'unknown-role', 'operation': 'read_role_instruction', 'role': 'systems-engineer'}}})
    assert bundled['workforce']['availability']
    assert [item['label'] for item in bundled['material_text']] == ['Exact owner-authored local task']
    assert len(bundled['material_text'][0]['text'].encode()) <= 1024
    for i, item in enumerate(bundled['material_text']):
        original = session.request(invocation, member, {'id': f'material-{i}', 'operation': 'read', 'handle': item['handle']})
        assert base64.b64decode(original['result']['data'], validate=True) == item['text'].encode()


@pytest.mark.parametrize('request_bytes, included', [
    (b'Assess the requirements engineer for this small fictional exercise.', True),
    (b'x' * 1024, True),
    (b'x' * 1025, False),
])
def test_root_selection_context_includes_only_small_exact_material(tmp_path, request_bytes, included):
    """A singleton root setter sees the bounded already-entitled request body."""
    session, _ = layered.LayeredSession.create(
        tmp_path, 'root-staffing', request_bytes, 'codex', 'root-selection',
        limit_ms=60000, single_member=True,
    )
    offer = session.next()
    invocation = offer['invocation_id']
    member = offer['members'][0]['member_key']
    resources = offer['prepared']['model_view']['members'][0]['resources']
    session.start(invocation, 'codex', 'controlled-root-selection', {'observed': 'controlled fixture'})
    response = session.request(invocation, member, {
        'id': 'root-selection-context', 'operation': 'read',
        'handle': resources['selection_context']['handle'],
    })
    summary = json.loads(base64.b64decode(response['result']['data'], validate=True))
    assert bool(summary['material_text']) is included
    if included:
        item, = summary['material_text']
        assert item['text'].encode() == request_bytes
        raw = session.request(invocation, member, {
            'id': 'exact-root-material', 'operation': 'read', 'handle': item['handle'],
        })
        assert base64.b64decode(raw['result']['data'], validate=True) == request_bytes


def test_work_thread_broker_enforces_only_the_admitted_role(ready):
    """The broker enforces the admitted role without sending a catalogue enum."""
    session, offered, directory = ready
    selection = offered['invocation_id']
    assignment = offered['members'][0]['assignment']
    carrier.carry(session, selection, AppServer(directory, offered['prepared']), directory)
    state = session.store.read()
    admitted = state.execution_plans[(assignment['version_id'], 'default')]
    issued = session.issue_batch([{'assignment': assignment, 'phase': 'work', 'selection': admitted}])
    work = issued['invocation_id']
    prepared = session.prepare(work)
    peer = AppServer(directory, prepared, malformed=True)
    peer.role_reads = ('software-engineer', 'business-analyst')
    peer.thread = 'thread-controlled-work'
    carrier.carry(session, work, peer, directory)
    assert peer.role_schema == {'type': 'string', 'minLength': 1}
    responses = {frame['id']: frame['result'] for frame in peer.sent if frame['id'] in {20, 21}}
    assert responses[20]['success'] is True
    assert responses[21]['success'] is False


class ParallelServer:
    """Controlled App Server peer capable of multiple observed live threads."""

    def __init__(self, directory, session):
        self.directory = directory
        self.session = session
        self.thread_count = 0
        self.calls = {}
        self.sent = []
        self.methods = []
        self.frames = []
        self.quarantine_thread = None
        self.omit_final = None
        self.interleave = False
        self.interrupts = []
        self.interrupt_terminal = True
        self.finish_work = False

    def call(self, method, params, deadline, observe=None):
        self.methods.append(method)
        if method == 'thread/start':
            self.thread_count += 1
            if self.interleave and self.thread_count == 3:
                assert observe is not None
                observe(self.receive(deadline))
                observe(self.receive(deadline))
                observe(self.receive(deadline))
            return {'thread': {'id': f'thread-{self.thread_count}', 'environments': []},
                    'approvalPolicy': 'never', 'sandbox': {'type': 'readOnly', 'networkAccess': False}}
        if method == 'mcpServerStatus/list':
            return {'data': [], 'nextCursor': None}
        thread = params['threadId']
        if method == 'thread/read':
            return {'thread': {'id': thread, 'turns': [self.calls[thread]['history']]}}
        if method == 'turn/interrupt':
            call = self.calls[thread]
            turn = call['history']
            assert params['turnId'] == turn['id']
            self.interrupts.append(params)
            ids = {'threadId': thread, 'turnId': turn['id']}
            observe({'method': 'item/tool/call', 'id': 901, 'params': {**ids,
                     'tool': carrier.TOOL, 'arguments': {'request': {
                         'id': 'late', 'operation': 'read', 'handle': 'catalogue'}}}})
            call['emitted'] = True
            if self.interrupt_terminal:
                self.frames.append({'method': 'turn/completed', 'params': {
                    **ids, 'turn': {**turn, 'status': 'interrupted'}}})
            return {}
        assert method == 'turn/start'
        state = self.session.store.read()
        identifier, = [key for key, row in state.invocations.items() if row['state'] == 'prepared']
        prepared = self.session.prepare(identifier)
        prompt = params['input'][0]['text']
        assert prompt == prepared['invocation']['arguments']['message']
        member = prepared['members'][0]
        turn = f'turn-{self.thread_count}'
        selection = member['packet']['execution']['phase'] == 'selection'
        completed = selection or self.finish_work
        raw = json.dumps({'format': 'jai.semantic-return/1',
                          'results': [_role_result(self.session, member['packet'])]}) if completed else ''
        if thread == self.quarantine_thread:
            raw = 'invalid semantic result'
        final = {'id': f'item-{self.thread_count}', 'type': 'agentMessage', 'phase': 'final_answer', 'text': raw}
        history = {'id': turn, 'status': 'completed' if completed else 'failed',
                   'items': [{'type': 'userMessage', 'content': [{'type': 'text', 'text': prompt}]}, final]}
        self.calls[thread] = {'invocation': identifier, 'prepared': prepared, 'history': history, 'emitted': False}
        return {'turn': {'id': turn}}

    def receive(self, deadline):
        if not self.frames:
            candidates = [(thread, call) for thread, call in self.calls.items() if not call['emitted']]
            thread, call = next((item for item in reversed(candidates) if int(item[0].split('-')[1]) <= 6),
                                candidates[-1])
            call['emitted'] = True
            history = call['history']
            ids = {'threadId': thread, 'turnId': history['id']}
            if len(self.calls) == 6 and not self.sent:
                foreign = self.calls['thread-1']['prepared']['model_view']['members'][0]['resources']['selection_context']['handle']
                for request_id, broker_id, handle in [(91, '91', foreign), (92, '92', 'catalogue'),
                                                       (93, 'x' * 129, foreign)]:
                    self.frames.append({'id': request_id, 'method': 'item/tool/call',
                                        'params': {**ids, 'tool': carrier.TOOL, 'arguments': {
                                            'request': {'id': broker_id, 'operation': 'read', 'handle': handle}}}})
            if thread != self.omit_final:
                try:
                    result = json.loads(history['items'][-1]['text'])['results'][0]
                except ValueError:
                    result = {}
                if result.get('specialties'):
                    request_id = 'prepare-' + thread
                    self.frames.append({'method': 'item/tool/call', 'id': request_id, 'params': {
                        **ids, 'tool': carrier.TOOL, 'arguments': {'request': {
                            'id': request_id, 'operation': 'prepare_selection',
                            'roles': result['specialties']}}}})
                self.frames.append({'method': 'item/completed', 'params': {**ids, 'item': history['items'][-1]}})
            self.frames.append({'method': 'turn/completed', 'params': {**ids, 'turn': history}})
        return self.frames.pop(0)

    def send(self, frame, deadline):
        self.sent.append(frame)
        if isinstance(frame['id'], str) and frame['id'].startswith('prepare-'):
            reply = frame['result']
            assert reply['success']
            metadata = json.loads(reply['contentItems'][0]['text'])
            final = self.calls[frame['id'].removeprefix('prepare-')]['history']['items'][-1]
            value = json.loads(final['text'])
            value['results'][0]['selection_receipt'] = metadata['selection_receipt']
            final['text'] = json.dumps(value)

    def deny(self, frame, deadline):
        if 'id' in frame:
            self.sent.append({'id': frame['id'], 'error': 'denied'})


@pytest.mark.parametrize('limit_kind', ['time', 'tokens', 'no-usage'])
def test_carrier_pauses_new_dispatch_then_resumes_same_work(ready, monkeypatch, limit_kind):
    session, first, directory = ready
    peer = ParallelServer(directory, session)
    clock_start = time.monotonic()
    offset = 0.0
    original_receive = peer.receive
    counted = False

    def receive(deadline):
        nonlocal offset, counted
        if not counted:
            counted = True
            if limit_kind == 'time':
                offset = 1
            elif limit_kind == 'tokens':
                turn = peer.calls['thread-1']['history']
                return {'method': 'thread/tokenUsage/updated', 'params': {
                    'threadId': 'thread-1', 'turnId': turn['id'],
                    'tokenUsage': {'total': {'totalTokens': 7}}}}
        return original_receive(deadline)

    monkeypatch.setattr(carrier.time, 'monotonic', lambda: clock_start + offset)
    monkeypatch.setattr(peer, 'receive', receive)
    notices = []
    limits = {'slice_ms': 500} if limit_kind == 'time' else {'slice_tokens': 7}
    assert carrier.drive_parallel(session, peer, directory, 1, notices.append, **limits) == 0
    assert notices[-1]['status'] == 'slice-paused'
    expected = {'time': 'time-limit', 'tokens': 'token-limit', 'no-usage': 'token-usage-unavailable'}
    assert notices[-1]['reason'] == expected[limit_kind]
    assert peer.methods.count('turn/start') == 1
    assert session.status(first['invocation_id'])['state'] == 'returned'

    reopened = layered.LayeredSession.open(session.locator)
    replacement = ParallelServer(directory, reopened)
    replacement.thread_count = 1
    replacement.finish_work = True
    next_work = reopened.next
    monkeypatch.setattr(reopened, 'next', lambda **kwargs:
                        {'status': 'waiting'} if replacement.calls else next_work(**kwargs))
    assert carrier.drive_parallel(reopened, replacement, directory, 1, notices.append, slice_ms=1000) == 0
    new = replacement.calls['thread-2']['invocation']
    assert new != first['invocation_id']
    assert reopened.status(new)['members'][0]['state'] == 'returned'


def test_time_slice_expiring_during_worker_setup_does_not_start_turn(ready, monkeypatch):
    session, first, directory = ready
    peer = ParallelServer(directory, session)
    current = time.monotonic()
    original = peer.call

    def call(method, *args, **kwargs):
        nonlocal current
        response = original(method, *args, **kwargs)
        if method == 'mcpServerStatus/list':
            current += 1
        return response

    monkeypatch.setattr(peer, 'call', call)
    monkeypatch.setattr(carrier.time, 'monotonic', lambda: current)
    notices = []
    assert carrier.drive_parallel(session, peer, directory, 1, notices.append, slice_ms=500) == 0
    assert 'turn/start' not in peer.methods
    assert session.status(first['invocation_id'])['state'] == 'cancelled'
    assert notices[-1]['status'] == 'slice-paused'


@pytest.mark.parametrize('legacy_stopped', [False, True])
def test_local_worker_exit_cannot_replace_provider_terminal_evidence(ready, legacy_stopped):
    session, offered, directory = ready
    invocation = offered['invocation_id']
    peer = ParallelServer(directory, session)
    live = carrier.carry(session, invocation, peer, directory, route=lambda _: False)
    identifier = '1' * 32
    live.receipt['instance_id'] = identifier
    carrier._save(live.path, live.receipt)
    replacement = Mock()
    replacement.call.side_effect = carrier.InvocationError('Original thread unavailable')
    with pytest.raises(carrier.InvocationError, match='Original thread unavailable'):
        carrier.carry(session, invocation, replacement, directory)
    assert session.status(invocation)['state'] == 'running'

    carrier._save(directory / ('exit-' + identifier + '.json'),
                  {'instance_id': identifier, 'returncode': -9})
    if legacy_stopped:
        # Older code could persist this receipt before the native stop was committed.
        live.receipt.update(stage='stopped', capture={
            'transport': 'codex-app-server', 'thread_id': live.receipt['thread'],
            'turn_id': live.receipt['turn'], 'turn_status': 'transport-exited', 'state': 'terminated',
            'host_process_exit': {'instance_id': identifier, 'returncode': -9},
            'provider_error': {'category': 'carrierExited'}})
        carrier._save(live.path, live.receipt)
    with pytest.raises(carrier.InvocationError, match='provider outcome remains unconfirmed'):
        carrier.carry(session, invocation, replacement, directory)
    reopened = layered.LayeredSession.open(session.locator)
    notices = []
    assert carrier.drive_parallel(reopened, replacement, directory, 1, notices.append) == 2
    assert notices[-1]['status'] == 'reconcile'
    assert notices[-1]['invocations'] == [invocation]
    assert reopened.status(invocation)['state'] == 'running'
    assert reopened.next()['status'] == 'reconcile'
    assert all(call.args[0] == 'thread/read' for call in replacement.call.call_args_list)

    # A later exact terminal provider observation can close the original turn.
    peer.calls[live.receipt['thread']]['history']['status'] = 'interrupted'
    result = carrier.carry(reopened, invocation, peer, directory)
    assert result['status'] == 'cancelled'
    assert result['diagnostic']['turn_status'] == 'interrupted'
    assert peer.methods.count('turn/start') == 1
    assert session.status(invocation)['state'] == 'cancelled'
    assert session.next()['invocation_id'] != invocation


def test_carrier_start_passes_parent_criteria_separately_from_exact_task(tmp_path, monkeypatch):
    task = tmp_path / 'task.txt'
    criteria = tmp_path / 'criteria.txt'
    task.write_bytes(b'Prepare the change decision.')
    criteria.write_bytes(b'Identify the decision, its evidence, and the next owner.')

    class ObservedStart(Exception):
        pass

    def create(home, engagement, task_bytes, provider, work_item, **kwargs):
        assert task_bytes == task.read_bytes()
        assert kwargs['criteria'] == criteria.read_bytes()
        raise ObservedStart

    monkeypatch.setattr(layered.LayeredSession, 'create', create)
    with pytest.raises(ObservedStart):
        carrier.main(['--codex', sys.executable, 'start', '--home', str(tmp_path),
                      '--engagement', 'criteria', '--work-item', 'decision',
                      '--task', str(task), '--criteria', str(criteria)])


def test_cli_does_not_launch_after_slice_pause_without_a_new_allowance(ready, monkeypatch, capsys):
    session, _, _ = ready
    directory = carrier._carrier_directory(session.locator, create=True)
    paused = {'status': 'slice-paused', 'reason': 'time-limit', 'observed_tokens': 0}
    carrier._save(directory / carrier.CARRIER_OUTCOME, paused)
    launch = Mock(side_effect=AssertionError('should await another allowance'))
    monkeypatch.setattr(carrier.Stdio, 'open', launch)
    assert carrier.main(['--codex', sys.executable, '--json', 'resume',
                         '--session', str(session.locator)]) == 0
    assert json.loads(capsys.readouterr().out) == paused
    launch.assert_not_called()


def test_private_info_log_preserves_multiline_task_beyond_preview(tmp_path, capsys):
    path = tmp_path / 'info.log'
    task = 'Ověř tento požadavek.\n' + 'Details ' * 40 + '\nFinal criterion.'
    member = {'owner': {'layer': 1, 'question': 'how', 'work_item': 'task'},
              'responsibility': 'author', 'phase': 'work', 'activity_text': task}
    carrier._log_activity(path, 'start', member)
    carrier._log_activity(path, 'recover', member)
    assert path.read_text().count(task) == 2
    assert path.stat().st_mode & 0o777 == 0o600
    assert 'Final criterion.' not in capsys.readouterr().err


def test_parallel_driver_fills_six_slots_and_admits_out_of_order(ready, capsys):
    """Overlapping turns keep their own broker grants and independent result order."""
    session, first, directory = ready
    rpc = ParallelServer(directory, session)
    rpc.quarantine_thread = 'thread-5'
    completed = []

    class FinishedSelections(Exception):
        """The six originally ready selections reached the intended test boundary."""

    def publish(value):
        if value['status'] != 'returned':
            return
        invocation = value['invocation_id']
        member = session.prepare(invocation)['members'][0]
        if member['packet']['execution']['phase'] == 'selection':
            completed.append(invocation)
        if len(completed) == 6:
            raise FinishedSelections

    with pytest.raises(FinishedSelections):
        carrier.drive_parallel(session, rpc, directory, 6, publish, announce=carrier._announce)
    output = capsys.readouterr()
    assert output.out == ''
    assert len(output.err.splitlines()) >= 6
    assert all(' start L1 ' in line and len(line) <= 160 for line in output.err.splitlines())
    six_initial = [rpc.calls[f'thread-{index}']['invocation'] for index in range(1, 7)]
    assert six_initial[0] == first['invocation_id']
    assert completed == list(reversed(six_initial))
    failed = session.status(six_initial[4])['members'][0]
    assert failed['state'] == 'quarantined'
    assert all(session.status(invocation)['members'][0]['state'] == 'returned'
               for invocation in six_initial if invocation != six_initial[4])
    assert rpc.thread_count > 6
    responses = {frame['id']: frame['result'] for frame in rpc.sent}
    assert responses[91]['success'] is False and responses[92]['success'] is True
    rejection = json.loads(responses[91]['contentItems'][0]['text'])
    assert rejection['id'] == '91' and rejection['ok'] is False
    assert rejection['error']['code'] == 'P_SCOPE'
    assert rejection['error']['message'].startswith('Copy a handle verbatim')
    assert json.loads(responses[93]['contentItems'][0]['text']) == {**rejection, 'id': None}
    assert all(len(row['members']) == 1 for row in session.store.read().invocations.values())


def test_parallel_driver_cold_recovers_multiple_turns_before_new_dispatch(ready, monkeypatch, capsys):
    """After restart both original threads are observed individually without retransmission."""
    session, first, directory = ready
    rpc = ParallelServer(directory, session)
    live = carrier.carry(session, first['invocation_id'], rpc, directory, route=lambda _: False)
    second = session.next(observed_running={live.invocation: carrier._handle(live.receipt)}, max_parallel=2)
    carrier.carry(session, second['invocation_id'], rpc, directory, route=lambda _: False)
    assert rpc.methods.count('turn/start') == 2
    restarted = layered.LayeredSession.open(session.locator)
    rpc.session = restarted
    published = []
    monkeypatch.setattr(restarted, 'next', lambda **kwargs: {'status': 'waiting'})
    assert carrier.drive_parallel(restarted, rpc, directory, 2, published.append, announce=carrier._announce) == 0
    lines = capsys.readouterr().err.splitlines()
    assert len(lines) == 2 and all(' recover L1 ' in line for line in lines)
    assert rpc.methods.count('thread/read') == 2
    assert rpc.methods.count('turn/start') == 2
    assert [row['status'] for row in published] == ['returned', 'returned', 'waiting']

@pytest.mark.parametrize('confirmation', ['immediate', 'delayed', 'absent', 'scheduler-deadline'])
def test_parallel_driver_preserves_confirmation_boundary_on_expiry(ready, monkeypatch, confirmation):
    """Continue ready work only after a confirmed terminal observation of the expired turn."""
    session, first, directory = ready
    rpc = ParallelServer(directory, session)
    telemetry = []
    monkeypatch.setattr(carrier, 'observe', lambda owner, name, **data: telemetry.append((name, data)))
    confirmed = confirmation != 'absent'
    rpc.interrupt_terminal = confirmation in {'immediate', 'scheduler-deadline'}
    real_time = time.monotonic
    offset = 0.0
    delayed_timeout = False
    delayed_notice = False
    delayed_denial = False
    expired_final = None
    original_receive = rpc.receive

    def receive(deadline):
        nonlocal offset, delayed_timeout, delayed_notice, delayed_denial, expired_final
        if confirmation == 'absent' and rpc.interrupts and expired_final is None:
            turn = rpc.calls['thread-1']['history']
            expired_final = turn['items'].pop()
            return {'method': 'item/completed', 'params': {
                'threadId': 'thread-1', 'turnId': turn['id'], 'item': expired_final}}
        if confirmation == 'delayed' and rpc.interrupts and not delayed_timeout:
            delayed_timeout = True
            offset = max(offset, deadline - real_time())
            raise carrier.CarrierDeadline('Controlled interruption timeout')
        if delayed_timeout and not delayed_denial:
            delayed_denial = True
            return {'method': 'item/tool/call', 'id': 902, 'params': {
                'threadId': 'thread-1', 'turnId': 'turn-1', 'tool': carrier.TOOL,
                'arguments': {'request': {'id': 'late-again', 'operation': 'read', 'handle': 'catalogue'}}}}
        if delayed_timeout and not delayed_notice:
            delayed_notice = True
            turn = rpc.calls['thread-1']['history']
            return {'method': 'turn/completed', 'params': {
                'threadId': 'thread-1', 'turn': {**turn, 'status': 'interrupted'}}}
        if not rpc.frames and all(call['emitted'] for call in rpc.calls.values()):
            offset = max(offset, deadline - real_time())
            raise carrier.CarrierDeadline('Controlled observation deadline')
        return original_receive(deadline)

    monkeypatch.setattr(carrier.time, 'monotonic', lambda: real_time() + offset)
    monkeypatch.setattr(rpc, 'receive', receive)
    original = carrier._dispatch
    live_turns = []

    def dispatch(*args, **kwargs):
        live = original(*args, **kwargs)
        live_turns.append(live)
        if len(live_turns) == 2 and confirmation != 'scheduler-deadline':
            live_turns[0].deadline = time.monotonic() - 1
        return live

    monkeypatch.setattr(carrier, '_dispatch', dispatch)
    next_work = session.next

    found_deadline = False

    def three_ready_turns(**kwargs):
        nonlocal found_deadline
        if confirmation == 'scheduler-deadline' and len(rpc.calls) == 2 and not found_deadline:
            found_deadline = True
            return {'status': 'reconcile', 'reason': 'native-invocation-deadline-elapsed',
                    'invocation_id': first['invocation_id'], 'physical_state': 'running',
                    'handle': carrier._handle(live_turns[0].receipt)}
        if len(rpc.calls) == 3:
            return {'status': 'waiting'}
        return next_work(**kwargs)

    monkeypatch.setattr(session, 'next', three_ready_turns)
    results = []
    assert carrier.drive_parallel(session, rpc, directory, 2, results.append) == (0 if confirmed else 2)
    assert rpc.methods.count('turn/start') == (3 if confirmed else 2)
    assert session.status(first['invocation_id'])['state'] == ('cancelled' if confirmed else 'running')
    timeout, = [data for name, data in telemetry if name == 'provider_timeout'
                and data['invocation_id'] == first['invocation_id']]
    assert timeout['termination'] == 'unconfirmed'
    assert timeout['last_phase'] and timeout['observed_monotonic_ns'] >= 0
    states = [data['status'] for name, data in telemetry if name in {'provider_terminal', 'provider_reconcile'}
              and data['invocation_id'] == first['invocation_id']]
    assert states == {'delayed': ['reconcile', 'interrupted'], 'absent': ['reconcile']}.get(
        confirmation, ['interrupted'])
    assert rpc.interrupts == [{'threadId': 'thread-1', 'turnId': 'turn-1'}]
    assert session.status(rpc.calls['thread-2']['invocation'])['state'] == 'returned'
    late, = [item for item in rpc.sent if item['id'] == 901]
    denial = json.loads(late['result']['contentItems'][0]['text'])
    assert denial['id'] == 'late' and denial['error']['code'] == 'P_EXPIRED'
    if confirmation == 'delayed':
        late_again, = [item for item in rpc.sent if item['id'] == 902]
        assert json.loads(late_again['result']['contentItems'][0]['text']) == {**denial, 'id': 'late-again'}
    if not confirmed:
        assert results[-1]['status'] == 'reconcile'
        assert results[-1]['invocations'] == results[-1]['expired_invocations'] == [first['invocation_id']]
        assert live_turns[0].receipt['expired'] is True
        assert json.loads(live_turns[0].path.read_text())['expired_final_item'] == expired_final
        rpc.calls['thread-1']['history']['status'] = 'interrupted'
        resumed = layered.LayeredSession.open(session.locator)
        monkeypatch.setattr(resumed, 'next', lambda **kwargs: {'status': 'waiting'})
        resumed_notices = []
        assert carrier.drive_parallel(resumed, rpc, directory, 2, resumed_notices.append) == 0
        assert resumed.status(first['invocation_id'])['state'] == 'cancelled'
        assert resumed_notices[0]['diagnostic']['category'] == 'deadlineExpired'
        receipt = json.loads(live_turns[0].path.read_text())
        assert receipt['raw'] == expired_final['text'] and receipt['capture']['item_id'] == expired_final['id']
        assert rpc.methods.count('turn/start') == 2
        return
    third = session.status(rpc.calls['thread-3']['invocation'])
    assert third['state'] == 'returned'
    assert third['members'][0]['assignment'] != first['members'][0]['assignment']
    expired, = [item for item in results if item.get('diagnostic', {}).get('category') == 'deadlineExpired']
    assert expired['invocation_id'] == first['invocation_id']
    assert results[-1] == {'status': 'waiting'}


@pytest.mark.parametrize('final_observed', [False, True])
def test_expiry_capture_distinguishes_interruption_with_observed_output(ready, final_observed):
    session, first, directory = ready
    rpc = ParallelServer(directory, session)
    live = carrier.carry(session, first['invocation_id'], rpc, directory, route=lambda _: False)
    turn = rpc.calls[live.receipt['thread']]['history']
    terminal = {**turn, 'status': 'interrupted', 'items': turn['items'] if final_observed else turn['items'][:1]}
    result = carrier._stop_observed(session, live.invocation, live.receipt, live.path, terminal, expired=True)
    assert result['status'] == 'cancelled'
    receipt = json.loads(live.path.read_text())
    capture = receipt['capture']
    assert capture['provider_reason'] == 'deadline-expired'
    assert capture['output_observed'] is final_observed
    if final_observed:
        assert receipt['raw'] == turn['items'][-1]['text']
        assert capture['item_id'] == turn['items'][-1]['id']
    else:
        assert 'raw' not in receipt


@pytest.mark.parametrize('limit', [1, 2])
def test_parallel_scheduler_ignores_stream_flood_and_polls_quiet_peer(ready, monkeypatch, limit):
    """Streaming does not replan, and a quiet poll cannot expire an actual turn."""
    session, first, directory = ready
    rpc = ParallelServer(directory, session)
    initial = time.monotonic()
    now = initial
    plans = []
    streamed = 0
    poll_reached = False
    next_work, read_frame = session.next, rpc.receive

    def next_offer(**kwargs):
        plans.append((now, tuple(kwargs['observed_running'])))
        if not rpc.calls or (limit == 2 and len(rpc.calls) == 1 and poll_reached):
            return next_work(**kwargs)
        return {'status': 'waiting'}

    def receive(deadline):
        nonlocal streamed, poll_reached, now
        if streamed < 100:
            streamed += 1
            return {'method': 'item/agentMessage/delta',
                    'params': {'threadId': 'thread-1', 'turnId': 'turn-1', 'delta': 'progress'}}
        if not poll_reached:
            assert len(plans) == 2
            assert deadline == initial + carrier.SCHEDULER_POLL_SECONDS
            poll_reached = True
            now = deadline
            raise carrier.CarrierDeadline('Controlled scheduler poll')
        if limit == 2:
            assert rpc.thread_count == 2
        return read_frame(deadline)

    monkeypatch.setattr(carrier.time, 'monotonic', lambda: now)
    monkeypatch.setattr(session, 'next', next_offer)
    monkeypatch.setattr(rpc, 'receive', receive)
    published = []
    assert carrier.drive_parallel(session, rpc, directory, limit, published.append) == 0
    assert plans[2] == (initial + carrier.SCHEDULER_POLL_SECONDS, (first['invocation_id'],))
    assert plans[-1] == (now, ())
    assert len(plans) == (4 if limit == 1 else 6)
    assert rpc.interrupts == []
    assert [notice['status'] for notice in published] == ['returned'] * limit + ['waiting']


def test_parallel_driver_routes_sibling_completion_during_thread_start(ready):
    """A pending thread RPC must not discard a completion from another thread."""
    session, _, directory = ready
    rpc = ParallelServer(directory, session)
    rpc.interleave = True

    class ObservedSibling(Exception):
        """The second turn finished during the request to create the third thread."""

    def publish(value):
        assert value['invocation_id'] == rpc.calls['thread-2']['invocation']
        assert value['status'] == 'returned' and 'thread-3' not in rpc.calls
        raise ObservedSibling

    with pytest.raises(ObservedSibling):
        carrier.drive_parallel(session, rpc, directory, 3, publish)


def test_parallel_driver_drains_independent_turn_after_missing_final(ready):
    """An incomplete transport capture preserves reconciliation for only its own turn."""
    session, first, directory = ready
    rpc = ParallelServer(directory, session)
    rpc.omit_final = 'thread-2'
    results = []
    assert carrier.drive_parallel(session, rpc, directory, 2, results.append) == 2
    assert rpc.methods.count('turn/start') == 2
    assert session.status(first['invocation_id'])['state'] == 'returned'
    assert results[-1]['invocations'] == [rpc.calls['thread-2']['invocation']]
