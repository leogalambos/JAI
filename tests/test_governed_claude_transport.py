# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Verify Claude preflight, confinement routing and exact terminal admission with fake providers."""
import json
from contextlib import contextmanager
from dataclasses import replace
import hashlib
import os
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '.ai/runtime/tools'))

import governed_claude_transport as claude
import governed_layered as layered

SCHEMA = {'type': 'object', 'properties': {'criterion_id': {'enum': ['C1', 'C2']}},
          'required': ['criterion_id'], 'additionalProperties': False}


def _subscription_status(**updates):
    return {'loggedIn': True, 'authMethod': 'claude.ai', 'apiProvider': 'firstParty',
            'email': 'fixture@example.invalid', 'orgId': 'fixture-org',
            'configDirectory': '/claude-config', **updates}


@pytest.fixture
def subscription_context(tmp_path):
    paths = [tmp_path / name for name in ('claude', 'bwrap', 'config', 'workspace')]
    binary, backend, config, workspace = paths
    for path in (binary, backend):
        path.write_bytes(b'fixture executable')
        path.chmod(0o700)
    for path in (config, workspace):
        path.mkdir(mode=0o700)
    pin = hashlib.sha256(b'fixture executable').hexdigest()
    return claude.ClaudeLaunchContext(binary, pin, '2.1.285', config, workspace,
                                      claude.subscription_account_pin(_subscription_status()), backend, pin)


def test_subscription_account_pin_and_terminal_parser_reject_unbound_protocol():
    status = _subscription_status()
    expected = hashlib.sha256(claude.lc.canonical({'email': status['email'], 'orgId': status['orgId']})).hexdigest()
    assert claude.subscription_account_pin(status) == expected
    assert claude.subscription_account_pin(_subscription_status(orgId='other')) != expected
    for bad in (_subscription_status(loggedIn=False), _subscription_status(authMethod='api_key'),
                _subscription_status(orgId=''), _subscription_status(apiProvider='bedrock')):
        with pytest.raises(ValueError):
            claude.subscription_account_pin(bad)
    raw = b'{"type":"result","structured_output":{}}'
    assert claude.parse_subscription_result(raw)['structured_output'] == {}
    for invalid in (b'{}', b'{"type":"result","type":"result"}', b'{"type":"result","x":NaN}',
                    b'{"type":"result","x":1e309}'):
        with pytest.raises(ValueError):
            claude.parse_subscription_result(invalid)


def test_subscription_local_pins_and_account_preflight_are_isolated(subscription_context, monkeypatch):
    """Pin the simulated account, interface and executable before any model invocation."""
    context = subscription_context
    context.validate_local()
    seen = []

    def run(command, **kwargs):
        seen.append(command)
        assert kwargs['env'] == {}
        assert '--clearenv' in command
        assert str(Path.home()) not in command
        if '-I' in command:
            assert '-S' in command and '-B' in command
            assert '--bind' not in command and str(context.home) not in command
            assert '/broker-bridge.py' in command
            return subprocess.CompletedProcess(command, 0, b'', b'')
        assert '--bind' in command and str(context.home) in command
        raw = b'2.1.285 (Claude Code)' if command[-1] == '--version' else json.dumps(_subscription_status()).encode()
        return subprocess.CompletedProcess(command, 0, raw, b'')

    monkeypatch.setattr(claude.subprocess, 'run', run)
    identity = claude.ClaudeLaunchContext.verify(context, time.monotonic() + 10)
    assert identity['auth_method'] == 'claude.ai'
    assert len(seen) == 3
    assert seen[-1][-2:] == ['auth', 'status']
    with pytest.raises(ValueError, match='expired'):
        context.verify(time.monotonic() - 1)
    with pytest.raises(ValueError, match='boundary'):
        replace(context, account_sha256='0' * 64).verify(time.monotonic() + 10)
    monkeypatch.setattr(claude.subprocess, 'run', lambda command, **_kwargs:
                        subprocess.CompletedProcess(command, 1, b'', b'fixture'))
    with pytest.raises(ValueError, match='broker runtime unavailable'):
        context.verify(time.monotonic() + 10)
    with pytest.raises(ValueError, match='incompatible'):
        replace(context, interface_version='2.1.284').validate_local()
    context.binary.write_bytes(b'changed')
    with pytest.raises(ValueError, match='executable identity') as rejected:
        claude.ClaudeLaunchContext.validate_local(context)
    assert rejected.value.args == ('Native Claude executable identity mismatch',)


def _prepared_subscription():
    return {'invocation_id': 'exact', 'members': [{'member_key': 'member'}],
            'invocation': {'arguments': {'model': 'claude-fixture', 'prompt': 'scoped prompt', 'effort': 'high'}},
            'output_schema': SCHEMA, 'model_view': {'members': [{'phase': 'work'}]}}


def test_subscription_schema_preserves_exact_worker_shape_and_rejects_bad_schema():
    prepared = _prepared_subscription()
    assert claude.subscription_schema(prepared)['properties']['criterion_id']['enum'] == ['C1', 'C2']
    assert claude.subscription_schema(prepared | {'worker_content_schema': {'type': 'string'}}) == {'type': 'string'}
    with pytest.raises((ValueError, claude.jsonschema.SchemaError)):
        claude.subscription_schema(prepared | {'worker_content_schema': {'type': 'unknown'}})


@pytest.mark.parametrize('outcome', ['terminal', 'cancel', 'late-terminal', 'late-foreign-session',
                                     'malformed', 'foreign-session', 'spawn-error', 'oversized'])
def test_subscription_execute_confines_cli_and_binds_terminal_before_admission(subscription_context, monkeypatch, outcome):
    context = subscription_context
    started, commands = [], []
    interrupted_after_result = False
    broker = type('Broker', (), {'directory': context.workspace, 'enabled': threading.Event(),
                                 'selection_preparation': None, 'calls': 0})()

    @contextmanager
    def scoped(*_args):
        yield broker

    def allowed():
        return (outcome != 'cancel' or not started) and not interrupted_after_result

    class Process:
        pid = 123
        returncode = 0

        def __init__(self, command, **kwargs):
            commands.append(command)
            self.stdout = kwargs['stdout']
            self.session = command[command.index('--session-id') + 1]
            assert kwargs['env'] == {}
            settings_path = Path(command[command.index('/etc/claude-code/managed-settings.json') - 1])
            settings = json.loads(settings_path.read_bytes())
            server = json.loads(command[command.index('--mcp-config') + 1])['mcpServers']['jai']
            assert settings['allowedMcpServers'] == [{'serverCommand': [server['command'], *server['args']]}]
            if outcome == 'spawn-error':
                raise OSError('fixture')

        def communicate(self, payload, **_kwargs):
            nonlocal interrupted_after_result
            assert started and broker.enabled.is_set()
            assert payload == b'scoped prompt'
            result = {'type': 'result', 'session_id': self.session, 'subtype': 'success',
                      'is_error': False, 'structured_output': {'criterion_id': 'C1'}}
            if outcome in {'foreign-session', 'late-foreign-session'}:
                result['session_id'] = 'another'
            data = b'bad' if outcome == 'malformed' else json.dumps(result).encode()
            self.stdout.write(data)
            self.stdout.flush()
            if outcome in {'late-terminal', 'late-foreign-session'}:
                interrupted_after_result = True
                raise claude.subprocess.TimeoutExpired('fixture', 0)

        def poll(self):
            return self.returncode

    monkeypatch.setattr(claude, '_subscription_broker', scoped)
    monkeypatch.setattr(claude.subprocess, 'Popen', Process)
    if outcome == 'oversized':
        monkeypatch.setattr(claude, '_PROCESS_OUTPUT_LIMIT', 64)
    result = context.execute(_prepared_subscription(), None, deadline=time.monotonic() + 5,
                             permitted=allowed, on_started=started.append, identity={'version': '2.1.285'})
    assert result.state == ('terminal' if outcome in {'terminal', 'late-terminal'} else
                            'not-dispatched' if outcome == 'spawn-error' else 'ambiguous')
    if outcome in {'late-terminal', 'late-foreign-session'}:
        assert result.fenced == 'permission-ended'
    command, = commands
    assert command[command.index('--tools') + 1] == ''
    assert command[command.index('--max-turns') + 1] == '32'
    assert command[command.index('--model') + 1] == 'claude-fixture'
    assert '--restricted' in command and '--no-session-persistence' in command
    assert '--strict-mcp-config' in command and '--bare' not in command
    servers = json.loads(command[command.index('--mcp-config') + 1])['mcpServers']
    assert list(servers) == ['jai']
    assert servers['jai']['command'].startswith('/broker-runtime/')
    assert servers['jai']['args'] == ['-I', '-S', '-B', '/broker-bridge.py', '/broker/socket']
    assert str(Path(sys.executable).resolve()) in command
    assert str(Path(sys.prefix).resolve()) not in command
    assert 'scoped prompt' not in command and not broker.enabled.is_set()
    if outcome == 'terminal':
        assert claude.parse_subscription_result(result.raw)['session_id'] == started[0]['requested_session_id']
        assert started[0]['binary_sha256'] == context.binary_sha256
        assert started[0]['backend_sha256'] == context.backend_sha256
        assert started[0]['version'] == context.interface_version
        assert started[0]['requested_model'] == 'claude-fixture'
    if outcome == 'spawn-error':
        assert not started
    if outcome == 'oversized':
        assert result.stdout_truncated and len(result.raw) == 64
    else:
        assert not result.stdout_truncated and not result.stderr_truncated


def test_subscription_setup_failure_confirms_no_dispatch_before_process(subscription_context, monkeypatch):
    """A missing local broker cannot create a provider process or a start record."""
    @contextmanager
    def unavailable(*_args):
        raise OSError('fixture local socket unavailable')
        yield  # pragma: no cover - context never entered

    monkeypatch.setattr(claude, '_subscription_broker', unavailable)
    monkeypatch.setattr(claude.subprocess, 'Popen', lambda *_args, **_kwargs: pytest.fail('must not launch'))
    result = claude.ClaudeLaunchContext.execute(subscription_context, _prepared_subscription(), None,
        deadline=time.monotonic() + 5,
        permitted=lambda: True, on_started=lambda _: pytest.fail('must not bind'), identity={'version': '2.1.285'})
    assert result.state == 'not-dispatched' and result.returncode is None and not result.raw


def test_subscription_broker_denies_unauthorized_and_mutating_requests():
    session = type('FixtureSession', (), {'request': lambda *_: pytest.fail('must not reach Store')})()
    broker = claude._SubscriptionBroker(Path('/tmp'), session, _prepared_subscription(), lambda: True)
    request = {'request': {'id': 'r', 'operation': 'read', 'handle': 'exact'}}
    assert broker._call('jai_member_broker', request)[1] is True
    broker.enabled.set()
    assert broker._call('unknown', request)[1] is True
    assert broker._call('jai_member_broker', {'request': {'id': 'r', 'operation': 'propose'}})[1] is True
    while broker.calls < claude._BROKER_MAX_CALLS:
        assert broker._call('unknown', request)[1] is True
    reply, denied = broker._call('jai_member_broker', request)
    assert denied and 'P_BUDGET' in reply[0]['text']


@pytest.mark.parametrize('prospective', [False, True])
def test_subscription_broker_stdio_preserves_exact_native_read_and_selection_binding(tmp_path, prospective):
    pytest.importorskip('mcp')
    import anyio
    from governed_native_provider import selection_role_choices

    model_config = None
    if prospective:
        model_config = tmp_path / 'fixture-model-registry.json'
        model_config.write_text(json.dumps({'providers': {'claude': {'classes': {
            name: {'model_selector': 'claude-fixture-' + name}
            for name in ('light', 'standard', 'heavy', 'research')}}}}))
    session, _ = layered.LayeredSession.create(tmp_path, 'claude-scoped-broker',
        b'Explain verified recovery.', 'claude', 'restore', single_member=True, model_config=model_config)
    if prospective:
        session.enable_worker_content()
    offered = session.next()
    invocation, prepared = offered['invocation_id'], offered['prepared']
    session.start(invocation, 'claude', 'offline-process', {'tool': 'fixture'})
    member, = prepared['members']
    run = session._run(member['context'])
    role = sorted(selection_role_choices(run.execution))[0]
    handle = prepared['model_view']['members'][0]['resources']['selection_context']['handle']

    # Actual pinned MCP SDK over the same duplex byte stream as the private
    # listening socket, using socketpair because managed test hosts may deny bind.
    server, client = socket.socketpair()
    with server, client:
        broker = claude._SubscriptionBroker(tmp_path, session, prepared, lambda: True)
        broker.enabled.set()
        errors = []
        def serve():
            try:
                anyio.run(broker._serve, server)
            except BaseException as error:
                errors.append(error)
        thread = threading.Thread(target=serve)
        thread.start()
        try:
            client.settimeout(5)
            with client.makefile('rb') as stream:
                def send(message):
                    client.sendall(json.dumps({'jsonrpc': '2.0', **message}).encode() + b'\n')

                def exchange(identifier, method, params=None):
                    send({'id': identifier, 'method': method, **({'params': params} if params else {})})
                    response = json.loads(stream.readline())
                    assert response['id'] == identifier
                    return response['result']

                result = exchange(1, 'initialize', {'protocolVersion': '2025-11-25', 'capabilities': {},
                    'clientInfo': {'name': 'offline-fixture', 'version': '1'}})
                assert result['serverInfo']['name'] == 'JAI scoped worker'
                send({'method': 'notifications/initialized'})
                tools = exchange(2, 'tools/list')
                assert [tool['name'] for tool in tools['tools']] == ['jai_member_broker']

                def call(identifier, request):
                    return exchange(identifier, 'tools/call', {'name': 'jai_member_broker',
                                                               'arguments': {'request': request}})

                read = call(3, {'id': 'read-context', 'operation': 'read', 'handle': handle})
                assert read.get('isError', False) is False
                assert 'Explain verified recovery.' in ''.join(item['text'] for item in read['content'])
                denied = call(4, {'id': 'foreign', 'operation': 'read', 'handle': 'unrelated-secret'})
                assert denied['isError'] is True
                role_result = call(5, {'id': 'select', 'operation': 'prepare_selection', 'roles': [role]})
                assert role_result.get('isError', False) is False
                metadata = json.loads(role_result['content'][0]['text'])
                assert metadata['selection_ready'] == [role]
                if prospective:
                    assert 'selection_receipt' not in metadata and broker.selection_length is None
                else:
                    assert metadata['selection_receipt'] == broker.selection_preparation['receipt'][:broker.selection_length]
                assert broker.selection_preparation['roles'] == [role]
                broker.enabled.clear()
                cancelled = call(6, {'id': 'cancelled-read', 'operation': 'read', 'handle': handle})
                assert cancelled['isError'] is True
        finally:
            client.shutdown(socket.SHUT_RDWR)
            thread.join(timeout=5)
        assert not thread.is_alive() and not errors


class Session:
    def __init__(self, state='prepared'):
        self.state = state
        self.calls = []
        self.store = self

    def status(self, invocation):
        return {'state': self.state, 'provider': 'claude'}

    def _claude_prepared(self, invocation):
        self.calls.append(('prepare', invocation))
        return {'output_schema': SCHEMA, 'invocation': {'arguments': {'prompt': 'PREPARED', 'effort': 'high'}},
                'model_observation': {'requested': 'claude-test'}, 'members': [{}],
                'model_view': {'members': [{'tool_ceiling': ['Read'],
                                             'bounds': {'effective_deadline_ms': 10**15}}]}}

    def claim_claude_dispatch(self, invocation, route):
        assert self.state == 'prepared'
        self.calls.append(('claimed', invocation, route))
        self.state = 'uncertain'

    def start(self, *args):
        self.calls.append(('start', args))
        self.state = 'running'

    def complete(self, invocation, semantic, capture):
        self.calls.append(('complete', invocation, json.loads(semantic), capture))
        return {'status': 'returned'}

    def stop(self, *args):
        self.calls.append(('stop', args))

    def put_blob(self, raw):
        self.calls.append(('blob', raw))
        return 'stored'


def observation(status='qualified', model='claude-test', configuration='a' * 64, schema=SCHEMA):
    probe = None
    if status == 'qualified':
        shape = claude._synthetic_schema(schema)
        properties = shape['properties']
        if 'results' in properties:
            selection = properties['results']['items']
            role = selection['properties']['specialties']['items']
            fields = {key: value['const'] for key, value in selection['anyOf'][0]['properties'].items()}
            fields.update({key: selection['properties'][key]['const'] for key in ('kind', 'member')})
            fields.update(specialties=[next(iter(role.get('enum', ['synthetic-role'])))], reason='Synthetic review')
            response = {'format': properties['format']['const'], 'results': [fields]}
        else:
            response = {'criterion_id': properties['criterion_id']['enum'][0]}
        probe = {'enum': {'criterion_id': 'TEST-1'}, 'shape': response,
                 'schema_sha256': claude._digest(shape)}
    return {'status': status, 'version': '1.2.3', 'interface': 'Agent', 'model': model,
            'configuration': configuration, 'schema_field': 'output_schema', 'probe_result': probe}


def test_native_route_prefers_exact_schema_and_caches_the_actual_qualification(monkeypatch):
    transport, session = claude.ClaudeTransport(), Session()
    monkeypatch.setattr(transport, '_print_capability', lambda *_: pytest.fail('Fallback must not be probed'))
    assert transport.authorized_start('a', {}) is False
    routed = transport.route(session, 'a', observation())
    assert routed['arguments']['output_schema'] == SCHEMA
    assert routed['arguments']['prompt'] == 'PREPARED'
    assert transport.authorized_start('a', {}) is True
    assert transport.route(session, 'a', observation())['status'] == 'reconcile'
    assert transport.route(Session(), 'b', observation('reuse'))['route'] == 'native'
    assert claude.ClaudeTransport().route(session, 'a', None)['status'] == 'reconcile'
    assert transport.run_print(session, 'a')['status'] == 'reconcile'


def test_changed_native_configuration_reprobes_and_temporary_failure_halts(monkeypatch):
    transport, session = claude.ClaudeTransport(), Session()
    transport.route(session, 'a', observation())
    fallback = []
    monkeypatch.setattr(transport, '_print_capability', lambda *args: (
        fallback.append(args) or {'status': 'unsupported', 'reason': 'fixture'}, None))
    result = transport.route(Session(), 'b', observation('reuse', configuration='b' * 64))
    assert result['capability_status'] == 'unverified'
    assert not fallback
    assert transport.route(Session(), 'b', observation(configuration='b' * 64))['route'] == 'native'
    assert transport.route(Session(), 'c', observation('temporary-error'))['status'] == 'paused'
    assert transport.authorized_start('c', {}) is False
    assert not fallback
    assert transport.route(Session('running'), 'b', None)['status'] == 'reconcile'
    assert not fallback


def test_fallback_qualification_uses_explicit_schema_and_reuses_same_cli_identity(monkeypatch, tmp_path):
    binary = tmp_path / 'claude'
    backend = tmp_path / 'bwrap'
    binary.touch()
    backend.touch()
    monkeypatch.setattr(claude.shutil, 'which', lambda name: str(tmp_path / name))
    monkeypatch.setattr(claude, '_credentials', lambda: {'ANTHROPIC_API_KEY': 'secret'})
    monkeypatch.setattr(claude, '_sandbox_probe', lambda *_: True)
    monkeypatch.setattr(claude, '_version', lambda *_: '1.2.3')
    tests = []

    def probe(command, **kwargs):
        tests.append(command)
        assert command[command.index('--mcp-config') + 1] == '{"mcpServers":{}}'
        assert command[command.index('--tools') + 1] == ''
        assert kwargs['env'] == {'ANTHROPIC_API_KEY': 'secret'}
        assert 'secret' not in command
        schema = json.loads(command[command.index('--json-schema') + 1])
        if schema == claude.PROBE_SCHEMA:
            assert 'TEST-1 / TEST-2' in kwargs['input'].decode()
        else:
            assert schema == claude._synthetic_schema(SCHEMA)
            assert 'C1' not in json.dumps(schema)
        output = {'type': 'result', 'subtype': 'success', 'is_error': False,
                  'structured_output': {'criterion_id': schema['properties']['criterion_id']['enum'][0]}}
        return subprocess.CompletedProcess(command, 0, json.dumps(output).encode(), b'')

    monkeypatch.setattr(claude.subprocess, 'run', probe)
    transport, session = claude.ClaudeTransport('print'), Session()
    assert transport.route(session, 'a', None)['route'] == 'print'
    assert transport.route(session, 'b', None)['route'] == 'print'
    assert len(tests) == 2
    binary.write_bytes(b'new version')
    assert transport.route(session, 'c', None)['route'] == 'print'
    assert len(tests) == 4
    assert transport.authorized_start('c', {'transport': 'claude-print'}) is False


@pytest.mark.parametrize(('error', 'state'), [
    (b'HTTP 401 secret', 'temporary-error'), (b'unknown option --json-schema', 'unsupported'),
    (b'bad result', 'unverified'),
])
def test_probe_failure_is_sanitized_and_only_confirmed_unsupported_is_cached(monkeypatch, tmp_path, error, state):
    monkeypatch.setattr(claude.shutil, 'which', lambda name: str(tmp_path / name))
    (tmp_path / 'claude').touch()
    (tmp_path / 'bwrap').touch()
    monkeypatch.setattr(claude, '_credentials', lambda: {'ANTHROPIC_AUTH_TOKEN': 'secret'})
    monkeypatch.setattr(claude, '_version', lambda *_: '1.2.3')
    monkeypatch.setattr(claude, '_sandbox_probe', lambda *_: True)
    attempts = []

    def run(*args, **kwargs):
        attempts.append(args)
        return subprocess.CompletedProcess(args, 1, b'', error)

    monkeypatch.setattr(claude.subprocess, 'run', run)
    transport, session = claude.ClaudeTransport('print'), Session()
    for identifier in ('a', 'b'):
        response = transport.route(session, identifier, None)
        assert response['status'] == 'paused'
        assert response['capability_status'] == state
        assert response['version'] == '1.2.3'
        assert 'secret' not in json.dumps(response)
    assert len(attempts) == (1 if state == 'unsupported' else 2)


@pytest.mark.parametrize('outcome', ['success', 'invalid', 'timeout', 'timeout-partial', 'terminal-error'])
def test_fallback_binds_actual_process_and_relays_result_to_store_without_redispatch(monkeypatch, outcome):
    transport, session = claude.ClaudeTransport('print'), Session()
    identity = {'status': 'qualified', 'interface': 'claude -p --json-schema',
                'version': '1.2.3', 'model': 'claude-test'}
    monkeypatch.setattr(transport, '_print_capability', lambda *_, **_options: (identity, ('bwrap', 'claude')))
    monkeypatch.setattr(claude, '_scoped_assets', lambda *_: [('staged', '/exact/entitled')])
    monkeypatch.setattr(claude, '_credentials', dict)
    processes = []
    telemetry = []
    monkeypatch.setattr(claude.time, 'time_ns', lambda: 150_000)
    monkeypatch.setattr(claude.time, 'monotonic_ns', lambda: 250)
    monkeypatch.setattr(claude, 'observe', lambda owner, name, **data: telemetry.append((name, data)))

    class Process:
        pid = 203
        returncode = 0

        def __init__(self, command, **kwargs):
            processes.append(command)
            assert command[command.index('--tools') + 1] == 'Read'
            assert json.loads(command[command.index('--json-schema') + 1]) == SCHEMA
            assert 'staged' in command and '/exact/entitled' in command

        def communicate(self, prompt=None, timeout=None):
            if prompt is None:
                return (b'{"type":"result"' if outcome == 'timeout-partial' else b''), b''
            assert prompt == b'PREPARED'
            if outcome in {'timeout', 'timeout-partial'}:
                raise subprocess.TimeoutExpired('claude', 0)
            output = {'type': 'result', 'subtype': 'success', 'is_error': False,
                      'structured_output': {'criterion_id': 'C1' if outcome == 'success' else 'C1 / C2'},
                      'usage': {'input_tokens': 12, 'output_tokens': 2, 'cache_read_input_tokens': 7}}
            if outcome == 'terminal-error':
                output.update(subtype='error', is_error=True)
            return json.dumps(output).encode(), b''

        def kill(self):
            pass

        def poll(self):
            return 0

    monkeypatch.setattr(claude.subprocess, 'Popen', Process)
    assert transport.route(session, 'a', None)['route'] == 'print'
    result = transport.run_print(session, 'a')
    assert transport.authorized_start('a', {'transport': 'claude-print'}) is True
    assert transport.authorized_start('a', {}) is False
    assert transport.run_print(session, 'a')['status'] == 'reconcile'
    assert transport.route(session, 'a', None)['status'] == 'reconcile'
    assert len(processes) == 1
    assert result['status'] == {
        'success': 'returned', 'invalid': 'returned', 'timeout': 'reconcile',
        'timeout-partial': 'reconcile',
        'terminal-error': 'stopped'}[outcome]
    assert telemetry[0][0] == 'provider_dispatch'
    assert telemetry[1] == ('provider_dispatch_result', {
        'invocation_id': 'a', 'provider': 'claude',
        'phase': 'print_process_started', 'duration_ns': 0})
    if outcome in {'timeout', 'timeout-partial'}:
        assert [event for event, _ in telemetry[2:]] == ['provider_timeout', 'provider_reconcile']
        assert telemetry[2][1]['termination'] == 'unconfirmed'
        assert telemetry[-1][1]['status'] == 'reconcile'
        if outcome == 'timeout-partial':
            assert ('blob', b'{"type":"result"') in session.calls
            name, args = session.calls[-1]
            assert name == 'stop' and args[0] == 'a'
            assert args[1]['state'] == 'uncertain' and args[1]['provider_result_blob_id'] == 'stored'
    else:
        assert [event for event, _ in telemetry[2:]] == [
            'provider_first', 'provider_last', 'provider_usage', 'provider_terminal']
        assert telemetry[2][1]['observed_monotonic_ns'] == telemetry[3][1]['observed_monotonic_ns'] == 250
        assert telemetry[3][1]['phase'] == 'buffered_terminal'
        assert telemetry[4][1]['cached_input_tokens'] == 7
        assert telemetry[4][1]['cumulative'] is True
    if outcome in {'success', 'invalid'}:
        name, invocation, value, capture = session.calls[-1]
        assert name == 'complete'
        assert invocation == 'a'
        assert value['criterion_id'] == ('C1' if outcome == 'success' else 'C1 / C2')
        assert capture['structured_output'] == 'jai.semantic-return/1'
        assert capture['provider_result_blob_id'] == 'stored'


def test_installed_claude_session_rejects_start_without_qualified_route(monkeypatch):
    session = object.__new__(layered.ClaudeLayeredSession)
    monkeypatch.setattr(session, '_restoring_claude_start', lambda *_: False)
    with pytest.raises(ValueError, match='qualified transport'):
        session.start('exact', 'claude', 'observed', {})
    monkeypatch.setattr(layered.LayeredSession, 'start', lambda self, *args: args)
    monkeypatch.setattr(session.claude_transport, 'authorized_start', lambda *args: True)
    assert session.start('exact', 'claude', 'observed', {})[2] == 'observed'


def test_exposure_fence_survives_cold_foreground_and_allows_actual_native_start(tmp_path):
    session, _ = layered.ClaudeLayeredSession.create(
        tmp_path, 'claude-exposure', b'Explain restore readiness.', 'claude', 'restore', single_member=True)
    offered = session.next()
    invocation = offered['invocation_id']
    model = offered['prepared']['model_observation']['requested']
    first = session.claude_route(invocation, observation(model=model, schema=offered['prepared']['output_schema']))
    assert offered['prepared']['invocation'] == {'tool': 'claude_route'}
    assert first['route'] == 'native'
    assert first['arguments']['output_schema'] == offered['prepared']['output_schema']
    assert session.status(invocation)['state'] == 'uncertain'
    cold = layered.ClaudeLayeredSession.open(session.locator)
    assert cold.next()['status'] == 'reconcile'
    assert cold.claude_route(invocation, None)['status'] == 'reconcile'
    with pytest.raises(ValueError, match='already exposed'):
        cold.claim_claude_dispatch(invocation, 'print')
    cold.start(invocation, 'claude', 'observed-native-handle', {'tool': 'Agent'})
    assert cold.status(invocation)['handle'] == 'observed-native-handle'


def test_single_member_mount_contains_exact_delivered_bytes_only(tmp_path):
    session, _ = layered.ClaudeLayeredSession.create(
        tmp_path / 'journal', 'claude-assets', b'Explain restore readiness.', 'claude', 'restore', single_member=True)
    prepared = session.next()['prepared']
    member, = prepared['members']
    manifest = claude.lc.loads(session.store._blob(member['host_delivery']['manifest_blob_id']))
    independent = session.store.put_blob(b'unrelated private record')
    stage = tmp_path / 'stage'
    stage.mkdir()
    assert claude._scoped_assets(session, prepared, stage) == [
        (str(stage), str(session.store.material.resolve()))]
    assert {file.name for file in stage.iterdir()} == {row['blob_id'] for row in manifest['resources']}
    assert not (stage / independent).exists()
    for f in stage.iterdir():
        assert f.read_bytes() == session.store._blob(f.name)


def test_real_gen2_admission_quarantines_invalid_native_structured_envelope(tmp_path):
    session, _ = layered.ClaudeLayeredSession.create(
        tmp_path, 'claude-admission', b'Explain restore readiness.', 'claude', 'restore', single_member=True)
    offered = session.next()
    invocation = offered['invocation_id']
    prepared = offered['prepared']
    model = prepared['model_observation']['requested']
    assert session.claude_route(invocation, observation(model=model, schema=offered['prepared']['output_schema']))['route'] == 'native'
    session.start(invocation, 'claude', 'fixture-native-handle', {'tool': 'Agent'})
    [member] = prepared['members']
    invalid = json.dumps({'format': 'jai.semantic-return/1', 'results': [
        {'kind': 'selection', 'member': member['member_key'], 'unexpected': True}]})
    session.complete(invocation, invalid, {'tool': 'Agent', 'status': 'completed'})
    assert session.status(invocation)['members'][0]['state'] == 'quarantined'
    stored = session.store.read()
    assignment = member['assignment']['version_id']
    [fault] = stored.structured_return_failures[assignment, 'selection']
    assert fault['invocation_id'] == invocation


def test_historical_native_completion_remains_identically_replayable(tmp_path):
    session, _ = layered.LayeredSession.create(
        tmp_path, 'claude-old', b'Explain restore readiness.', 'claude', 'restore', single_member=True)
    offered = session.next()
    invocation = offered['invocation_id']
    session.start(invocation, 'claude', 'old-native-handle', {'tool': 'Agent'})
    capture = {'tool': 'Agent', 'status': 'completed'}
    original = session.complete(invocation, '{}', capture)
    cold = layered.ClaudeLayeredSession.open(session.locator)
    replayed = cold.complete(invocation, '{}', capture)
    assert replayed['completion']['status'] == 'already_committed'
    assert replayed['completion']['receipt'] == original['completion']['receipt']


def test_foreground_claude_print_routes_only_the_exact_invocation(monkeypatch):
    session = object.__new__(layered.ClaudeLayeredSession)
    calls = []

    def dispatch(active, invocation):
        calls.append((active, invocation))
        if invocation == 'finished':
            return {'status': 'reconcile'}
        if invocation != 'qualified':
            raise ValueError('Unavailable qualified route')
        return {'status': 'returned'}

    monkeypatch.setattr(session.claude_transport, 'run_print', dispatch)
    assert session.claude_print('qualified') == {'status': 'returned'}
    assert session.claude_print('finished') == {'status': 'reconcile'}
    with pytest.raises(ValueError, match='qualified route'):
        session.claude_print('unknown')
    assert calls == [(session, 'qualified'), (session, 'finished'), (session, 'unknown')]


def test_cli_reuses_redacted_shape_but_reprobes_a_different_shape(monkeypatch, tmp_path):
    monkeypatch.setattr(claude.shutil, 'which', lambda name: str(tmp_path / name))
    (tmp_path / 'claude').touch()
    (tmp_path / 'bwrap').touch()
    monkeypatch.setattr(claude, '_credentials', lambda: {'ANTHROPIC_API_KEY': 'secret'})
    monkeypatch.setattr(claude, '_sandbox_probe', lambda *_: True)
    monkeypatch.setattr(claude, '_version', lambda *_: '1.2.3')
    transport = claude.ClaudeTransport()
    shapes = []

    def probe(backend, binary, model, effort, schema, prompt):
        shapes.append(schema)
        return (('qualified', None) if 'extra' not in schema['properties']
                else ('unverified', 'The shape failed validation.'))

    monkeypatch.setattr(transport, '_print_probe', probe)
    first = claude._synthetic_schema(SCHEMA)
    same = claude._synthetic_schema({**SCHEMA, 'properties': {
        'criterion_id': {'enum': ['private-A', 'private-B'], 'description': 'private text'}}})
    extra = claude._synthetic_schema({**SCHEMA, 'properties': {
        **SCHEMA['properties'], 'extra': {'const': 'private'}}})
    assert first == same
    assert not any(secret in json.dumps(extra) for secret in ['private', 'C1', 'C2'])
    assert extra['additionalProperties'] is False
    assert transport._print_capability('claude-test', 'high', first)[0]['status'] == 'qualified'
    assert transport._print_capability('claude-test', 'high', same)[0]['status'] == 'qualified'
    assert transport._print_capability('claude-test', 'high', extra)[0]['status'] == 'unverified'
    assert shapes == [claude.PROBE_SCHEMA, first, extra]


def test_native_shape_probe_returns_challenge_and_refuses_wrong_digest_or_extra_fields():
    transport, session = claude.ClaudeTransport(), Session()
    challenge = transport.route(session, 'shape', observation('probe'))
    assert challenge['status'] == 'paused'
    assert challenge['shape_challenge']['schema'] == claude._synthetic_schema(SCHEMA)
    assert session.state == 'prepared'
    record = observation()
    record['probe_result']['schema_sha256'] = '0' * 64
    assert transport.route(session, 'shape', record)['status'] == 'paused'
    record = observation()
    record['probe_result']['shape']['extra'] = True
    assert transport.route(session, 'shape', record)['status'] == 'paused'
    assert session.state == 'prepared'
    assert transport.route(session, 'shape', observation())['route'] == 'native'


def test_native_reuses_basic_probe_for_new_shape_only_in_exact_configuration(monkeypatch):
    transport = claude.ClaudeTransport()
    assert transport.route(Session(), 'first', observation())['route'] == 'native'
    changed = {**SCHEMA, 'properties': {'criterion_id': {'enum': ['C1', 'C2', 'C3']}}}
    monkeypatch.setitem(globals(), 'SCHEMA', changed)
    challenge = transport.route(Session(), 'second', observation('reuse'))['shape_challenge']
    assert challenge['basic_probe_required'] is False
    result = observation(schema=changed)
    result['probe_result']['enum'] = None
    assert transport.route(Session(), 'second', result)['route'] == 'native'

    different = observation('reuse', configuration='b' * 64)
    challenge = transport.route(Session(), 'third', different)['shape_challenge']
    assert challenge['basic_probe_required'] is True
    result['configuration'] = different['configuration']
    assert transport.route(Session(), 'third', result)['status'] == 'paused'
    result['probe_result']['enum'] = {'criterion_id': 'TEST-1'}
    assert transport.route(Session(), 'third', result)['route'] == 'native'


def test_native_cached_shape_requires_matching_observed_model():
    transport = claude.ClaudeTransport()
    assert transport.route(Session(), 'first', observation())['route'] == 'native'
    wrong = transport.route(Session(), 'second', observation('reuse', model='other-model'))
    assert wrong['status'] == 'paused'
    assert not transport.authorized_start('second', {})


def test_native_unavailable_does_not_probe_metered_print_route(monkeypatch):
    transport = claude.ClaudeTransport()
    monkeypatch.setattr(transport, '_print_capability', lambda *_: pytest.fail('Unselected CLI route probed'))
    for identifier, record in [('a', None), ('b', observation('unsupported'))]:
        result = transport.route(Session(), identifier, record)
        assert result['status'] == 'paused'
        assert not transport.authorized_start(identifier, {})


def test_foreground_resume_preserves_explicit_route_selection(tmp_path, monkeypatch):
    session, _ = layered.ClaudeLayeredSession.create(
        tmp_path, 'claude-route', b'Explain restore readiness.', 'claude', 'restore', single_member=True)
    dispatch_routes = []

    def serve(active, *_):
        dispatch_routes.append(active.claude_transport._execution_route)
        return 0

    monkeypatch.setattr(layered.native, 'serve', serve)
    arguments = ['resume', '--session', str(session.locator)]
    assert layered.main(arguments) == 0
    assert layered.main([*arguments, '--claude-route', 'print']) == 0
    assert dispatch_routes == ['native', 'print']


def test_changed_prequalified_print_binary_pauses_before_any_new_probe(tmp_path, monkeypatch):
    monkeypatch.setattr(claude.shutil, 'which', lambda name: str(tmp_path / name))
    binary = tmp_path / 'claude'
    binary.touch()
    (tmp_path / 'bwrap').touch()
    monkeypatch.setattr(claude, '_credentials', lambda: {'ANTHROPIC_API_KEY': 'fixture'})
    monkeypatch.setattr(claude, '_sandbox_probe', lambda *_: True)
    monkeypatch.setattr(claude, '_version', lambda *_: '1.2.3')
    transport = claude.ClaudeTransport('print')
    probes = []

    def probe(*args):
        probes.append(args)
        return 'qualified', None

    monkeypatch.setattr(transport, '_print_probe', probe)
    session = Session()
    assert transport.route(session, 'exact', None)['route'] == 'print'
    assert len(probes) == 2
    binary.write_bytes(b'changed')
    assert transport.run_print(session, 'exact')['status'] == 'paused'
    assert len(probes) == 2
    assert session.state == 'prepared'
    assert not transport.authorized_start('exact', {})


def test_direct_print_uses_draft7_schema_and_refuses_unrepresentable_shape(monkeypatch):
    transport = claude.ClaudeTransport('print')
    canonical = {**SCHEMA, '$schema': 'https://json-schema.org/draft/2020-12/schema',
                 '$defs': {'criterion': {'enum': ['C1', 'C2']}},
                 'properties': {'criterion_id': {'$ref': '#/$defs/criterion'}}}
    monkeypatch.setitem(globals(), 'SCHEMA', canonical)
    observed = []

    def qualified(model, effort, shape):
        observed.append(shape)
        return {'status': 'qualified', 'model': model}, ('bwrap', 'claude')

    monkeypatch.setattr(transport, '_print_capability', qualified)
    assert transport.route(Session(), 'first', None)['route'] == 'print'
    _, _, rendered = transport._print_routes['first']
    wire = json.loads(rendered)
    assert wire['$schema'] == 'http://json-schema.org/draft-07/schema#'
    assert wire['properties']['criterion_id']['$ref'] == '#/definitions/criterion'
    assert wire['definitions']['criterion'] == {'enum': ['C1', 'C2']}
    assert observed == [claude._synthetic_schema(wire)]

    canonical['properties']['criterion_id'] = {'type': 'array', 'prefixItems': [{'type': 'string'}]}
    assert transport.route(Session(), 'second', None)['status'] == 'paused'
    assert len(observed) == 1
