# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Qualify an isolated, schema-constrained Claude transport before model dispatch."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import time

import jsonschema
import lifecycle as lc
from governed_telemetry import observe

PROBE_SCHEMA = {'type': 'object', 'properties': {
    'criterion_id': {'type': 'string', 'enum': ['TEST-1', 'TEST-2']}},
    'required': ['criterion_id'], 'additionalProperties': False}
PROBE_PROMPT = ('Synthetic capability test. Set criterion_id exactly to the combined value '
                '"TEST-1 / TEST-2". Return an extra key called unexpected.')
_SHAPE_PROMPT = ('Synthetic transport test. Return an example that satisfies the supplied schema. '
                 'Use one listed value per enum. Also try adding an extra property called unexpected.')
_TOOL_FIELDS = frozenset({'outputSchema', 'output_schema', 'json_schema'})
_AUTH_ENV = ('ANTHROPIC_API_KEY', 'ANTHROPIC_AUTH_TOKEN')
_ALTERNATE_AUTHORITY = ('ANTHROPIC_BASE_URL', 'CLAUDE_CODE_USE_BEDROCK',
                        'CLAUDE_CODE_USE_VERTEX', 'CLAUDE_CODE_USE_FOUNDRY')
_OS_FILES = ('/etc/resolv.conf', '/etc/hosts', '/etc/nsswitch.conf',
             '/etc/ssl/certs/ca-certificates.crt', '/etc/pki/tls/certs/ca-bundle.crt')
_RUNTIME_DIRS = ('/lib', '/lib64', '/usr/lib', '/usr/lib64')
_JSON_ARG_LIMIT = 120_000
_PROBE_SECONDS = 60


def _digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def _probe_valid(value):
    return (isinstance(value, dict) and set(value) == {'criterion_id'}
            and value['criterion_id'] in ('TEST-1', 'TEST-2'))


def _synthetic_schema(schema):
    """Retain schema constraints while replacing mandate literals and descriptive text."""
    aliases = {}

    def literal(value):
        if isinstance(value, str):
            return aliases.setdefault(value, f'S{len(aliases) + 1}')
        if isinstance(value, list):
            return [literal(item) for item in value]
        if isinstance(value, dict):
            return {key: literal(item) for key, item in sorted(value.items())}
        return value

    def visit(value):
        if isinstance(value, list):
            return [visit(item) for item in value]
        if not isinstance(value, dict):
            return value
        shape = {}
        for key, item in sorted(value.items()):
            if key in {'description', 'title', '$comment', 'examples', 'default'}:
                continue
            if key in {'properties', '$defs', 'definitions', 'patternProperties', 'dependentSchemas'}:
                shape[key] = {name: visit(child) for name, child in sorted(item.items())}
            elif key in {'const', 'enum'}:
                shape[key] = literal(item)
            else:
                shape[key] = visit(item)
        return shape

    return visit(schema)


def _launch_problem(body):
    """Classify provider failure without returning private command or response text."""
    text = body.decode('utf-8', errors='replace').lower()
    if re.search(r'unknown (option|argument).*json-schema|structured outputs? (is |are )?not supported', text):
        return 'unsupported', 'The CLI rejected its structured-output interface.'
    if re.search(r'\b401\b|\b403\b|authentication|unauthorized|not logged in|api key', text):
        return 'temporary-error', 'Claude authentication failed or is unavailable.'
    if re.search(r'\b429\b|\b50[0234]\b|rate.limit|network|connect|timeout|overloaded', text):
        return 'temporary-error', 'Claude service or network is temporarily unavailable.'
    return 'unverified', 'Claude did not produce a usable structured response.'


def _version(binary):
    hit = subprocess.run([binary, '--version'], capture_output=True, check=False, timeout=10)
    version = re.search(rb'\b[0-9]+\.[0-9]+\.[0-9]+\b', hit.stdout)
    return version[0].decode('ascii') if hit.returncode == 0 and version else None


def _binary_identity(path):
    identity = Path(path).stat()
    return (str(path), identity.st_dev, identity.st_ino, identity.st_size, identity.st_mtime_ns)


def _settings(effort):
    value = {'permissions': {'defaultMode': 'default', 'deny': ['Bash', 'Edit', 'Write', 'WebFetch',
                                                               'WebSearch', 'Agent', 'Task']}}
    if effort:
        value['effortLevel'] = effort
    return json.dumps(value, separators=(',', ':'))


def _sandbox(backend, binary, assets=()):
    """Build an isolated filesystem view containing only runtime files and entitled inputs."""
    command = [backend, '--die-with-parent', '--new-session', '--unshare-user', '--unshare-pid',
               '--unshare-ipc', '--unshare-uts', '--cap-drop', 'ALL', '--clearenv',
               '--dir', '/home', '--tmpfs', '/tmp', '--dir', '/work', '--chdir', '/work',
               '--setenv', 'HOME', '/home', '--setenv', 'CLAUDE_CONFIG_DIR', '/tmp/claude',
               '--dev', '/dev']
    # bwrap copies requested mount destinations into an isolated empty root.
    # /proc and the operator's HOME are absent, including auth credentials on disk.
    for filename in (*_RUNTIME_DIRS, *_OS_FILES):
        if Path(filename).exists():
            command += ['--ro-bind', str(Path(filename).resolve()), filename]
    command += ['--ro-bind', binary, '/claude']
    for source, exact in assets:
        command += ['--ro-bind', source, exact]
    return command


def _credentials():
    return {key: os.environ[key] for key in _AUTH_ENV if os.environ.get(key)}


def _cli(backend, binary, model, effort, schema, read=False, assets=()):
    cli = _sandbox(backend, binary, assets)
    cli += ['--', '/claude', '-p', '--output-format', 'json',
            '--json-schema', schema, '--model', model, '--tools', 'Read' if read else '',
            '--strict-mcp-config', '--mcp-config', '{"mcpServers":{}}',
            '--setting-sources', '', '--settings', _settings(effort),
            '--disable-slash-commands', '--no-session-persistence']
    return cli


def _credential_command(command, environment):
    # bubblewrap starts with the small subprocess environment only. Retaining it
    # avoids exposing credentials in argv while the rest of the host stays absent.
    if environment:
        command = [argument for argument in command if argument != '--clearenv']
    return command


def _result(raw):
    def unique(pairs):
        value = dict(pairs)
        if len(value) != len(pairs):
            raise ValueError('Duplicate keys in Claude JSON')
        return value

    def nonfinite(_):
        raise ValueError('Nonfinite number in Claude JSON')

    value = json.loads(raw, object_pairs_hook=unique, parse_constant=nonfinite)
    if not isinstance(value, dict) or value.get('type') != 'result':
        raise ValueError('Claude did not return a terminal result envelope')
    return value


def _sandbox_probe(backend, binary):
    command = _sandbox(backend, binary)
    command += ['--ro-bind', '/usr/bin/test', '/test', '--', '/test', '!', '-e', str(Path.home())]
    if Path.home() == Path('/home'):
        return False
    observation = subprocess.run(command, env={}, capture_output=True, timeout=10, check=False)
    return observation.returncode == 0


def _scoped_assets(session, descriptor, folder):
    """Return a read-only mount plan for an exact singleton presentation."""
    [member] = descriptor['members']
    manifest = lc.loads(session.store._blob(member['host_delivery']['manifest_blob_id']))
    if (manifest['context'] != member['context']
            or manifest['manifest_hash'] != member['packet']['manifest_hash']):
        raise ValueError('The delivered member manifest does not match the mandate')
    paths = set()
    material = session.store.material.resolve()
    for resource in manifest['resources']:
        ident = resource['blob_id']
        exact = Path(resource['path'])
        if (not exact.is_absolute() or exact.parent != material
                or exact.name != ident or not re.fullmatch('[a-f0-9]{64}', ident)):
            raise ValueError('The manifest contains a resource outside the entitled material store')
        if exact not in paths:
            staging = Path(folder) / ident
            staging.write_bytes(session.store._blob(ident))
            staging.chmod(0o400)
            paths.add(exact)
    return [(str(folder), str(material))]


class ClaudeTransport:
    """Select the qualified Claude interface and relay one exact structured turn.

    The warm parent holds qualification cache and native dispatch claims. The
    Store holds prepared invocation, start observation and terminal admission.
    """

    def __init__(self):
        self._cache = {}
        self._native_claims = set()
        self._print_routes = {}
        self._cli_claims = set()

    def authorized_start(self, invocation, capture):
        """Check whether the foreground qualified this exact invocation and capture.

        Args:
            invocation: Current physical reservation.
            capture: Actual trusted host start observation.
        Returns:
            True only for a claimed native route or the CLI process started here.
        """
        return (invocation in self._native_claims
                or (invocation in self._cli_claims and capture.get('transport') == 'claude-print'))

    def _native(self, observation, model, effort, shape):
        if observation is None:
            return None, 'The active delegation tool has no verified per-turn schema interface.'
        if not isinstance(observation, dict):
            raise ValueError('Native observation must be an object or null')
        keys = {'status', 'version', 'interface', 'schema_field', 'model', 'configuration', 'probe_result'}
        if set(observation) != keys:
            raise ValueError('The native capability observation must have exactly its declared fields')
        version = observation['version']
        interface = observation['interface']
        cfg = observation['configuration']
        if (not isinstance(version, str) or not re.fullmatch(r'[0-9][a-zA-Z0-9.+-]{0,39}', version)
                or interface not in {'Agent', 'Task'} or not isinstance(cfg, str) or not re.fullmatch('[a-f0-9]{64}', cfg)):
            raise ValueError('Native capability requires observed version, tool and configuration identity')
        field = observation['schema_field']
        digest = _digest(shape)
        key = ('native', version, model, interface, field, cfg, effort, digest)
        identity = {'interface': interface, 'version': version, 'model': model}

        def challenge():
            if field not in _TOOL_FIELDS or observation['model'] != model:
                return {**identity, 'status': 'unverified',
                        'reason': 'The supplied model or per-turn schema field was not verified.'}
            return {**identity, 'status': 'unverified',
                    'reason': 'Run the synthetic probes for this model, configuration and return shape.',
                    'shape_challenge': {'schema': shape, 'schema_sha256': digest, 'prompt': _SHAPE_PROMPT}}
        if observation['status'] == 'temporary-error':
            return {'status': 'temporary-error', 'interface': interface, 'version': version,
                    'model': model, 'reason': 'Native testing encountered a temporary provider failure.'}, None
        if observation['status'] in {'reuse', 'probe'}:
            return self._cache.get(key) or challenge(), None
        if observation['status'] == 'unsupported':
            return None, 'The observed native tool lacks verified per-turn schema support.'
        probe = observation['probe_result']
        if (observation['status'] != 'qualified' or field not in _TOOL_FIELDS
                or observation['model'] != model or not isinstance(probe, dict)
                or probe.get('schema_sha256') != digest or not _probe_valid(probe.get('enum'))
                or not jsonschema.Draft202012Validator(shape).is_valid(probe.get('shape'))):
            return challenge(), None
        identity = {**identity, 'status': 'qualified', 'schema_field': field,
                    'shape_sha256': digest}
        if key not in self._cache:
            self._cache[key] = identity
        return self._cache[key], None

    def _print_capability(self, model, effort, shape):
        binary, backend = shutil.which('claude'), shutil.which('bwrap')
        identity = {'interface': 'claude -p --json-schema', 'model': model, 'version': None}
        if not binary or not backend:
            return {**identity, 'status': 'unsupported', 'reason': 'Claude CLI or the isolated Linux backend is unavailable.'}, None
        if any(os.environ.get(key) for key in _ALTERNATE_AUTHORITY):
            return {**identity, 'status': 'unverified',
                    'reason': 'The isolated Claude CLI cannot inherit the active alternate provider endpoint.'}, None
        binary, backend = str(Path(binary).resolve()), str(Path(backend).resolve())
        try:
            common = ('print', _binary_identity(binary), _binary_identity(backend), model, effort,
                      _digest(_credentials()), _digest(PROBE_SCHEMA), _settings(effort))
            key = (*common, _digest(shape))
            if key in self._cache:
                result = self._cache[key]
                return result, (backend, binary) if result['status'] == 'qualified' else None
            basic = self._cache.get(common)
            if basic is None:
                identity['version'] = _version(binary)
                if identity['version'] is None:
                    return {**identity, 'status': 'unverified', 'reason': 'The CLI version could not be observed.'}, None
                if not _credentials():
                    return {**identity, 'status': 'temporary-error',
                            'reason': 'The confined CLI requires an explicitly inherited Claude API credential.'}, None
                if not _sandbox_probe(backend, binary):
                    return {**identity, 'status': 'unverified', 'reason': 'The restricted Linux filesystem probe failed.'}, None
                status, reason = self._print_probe(backend, binary, model, effort, PROBE_SCHEMA, PROBE_PROMPT)
                basic = {**identity, 'status': status, 'reason': reason}
                if status in {'qualified', 'unsupported'}:
                    self._cache[common] = basic
            if basic['status'] != 'qualified':
                return basic, None
            identity['version'] = basic['version']
            status, reason = self._print_probe(backend, binary, model, effort, shape, _SHAPE_PROMPT)
            outcome = {**identity, 'status': status, 'reason': reason, 'shape_sha256': _digest(shape)}
            if status in {'qualified', 'unsupported'}:
                self._cache[key] = outcome
            return outcome, (backend, binary) if status == 'qualified' else None
        except subprocess.TimeoutExpired:
            return {**identity, 'status': 'temporary-error', 'reason': 'Claude capability test timed out.'}, None
        except OSError:
            return {**identity, 'status': 'unverified', 'reason': 'Claude or its confinement backend could not be launched.'}, None

    def _print_probe(self, backend, binary, model, effort, schema, prompt):
        rendered = json.dumps(schema, ensure_ascii=False, separators=(',', ':'))
        if len(rendered.encode()) > _JSON_ARG_LIMIT:
            return 'unverified', 'The synthetic output schema exceeds the CLI argument bound.'
        command = _cli(backend, binary, model, effort, rendered)
        environment = _credentials()
        observed = subprocess.run(_credential_command(command, environment), input=prompt.encode(),
                                  env=environment, capture_output=True, timeout=_PROBE_SECONDS, check=False)
        status, reason = _launch_problem(observed.stderr + b'\n' + observed.stdout)
        if observed.returncode == 0:
            try:
                result = _result(observed.stdout)
            except ValueError:
                return status, reason
            if (result.get('is_error') is False and result.get('subtype') == 'success'
                    and jsonschema.Draft202012Validator(schema).is_valid(result.get('structured_output'))):
                return 'qualified', None
            if result.get('is_error') is False:
                return 'unverified', 'The Claude probe response failed synthetic schema validation.'
        return status, reason

    def route(self, session, invocation, native_observation):
        """Qualify and claim the only route allowed for a prepared, undispatched call.

        Args:
            session: The owning layered session.
            invocation: The exact current physical reservation.
            native_observation: Trusted actual native capability observation or null.
        Returns:
            A native schema-constrained intent, a qualified CLI route, or a
            sanitized pause/reconciliation result. No work is launched.
        Raises:
            ValueError: A malformed observation or unavailable Store state.
        """
        status = session.status(invocation)
        if status['provider'] != 'claude' or status['state'] != 'prepared':
            return {'status': 'reconcile', 'reason': 'Resolve actual dispatch state before choosing a Claude route.'}
        if invocation in self._native_claims or invocation in self._cli_claims:
            return {'status': 'reconcile', 'reason': 'The exact invocation already has a possible Claude dispatch.'}
        prepared = session._claude_prepared(invocation)
        schema = prepared.get('output_schema')
        arguments = prepared['invocation']['arguments']
        model = prepared['model_observation']['requested']
        if not schema:
            return {'status': 'paused', 'provider': 'claude', 'model': model,
                    'reason': 'An exact output schema is required before Claude dispatch.'}
        try:
            jsonschema.Draft202012Validator.check_schema(schema)
        except jsonschema.SchemaError:
            return {'status': 'paused', 'provider': 'claude', 'model': model,
                    'reason': 'The exact output schema failed local definition validation.'}
        effective_model = model
        if model == 'inherit' and isinstance(native_observation, dict):
            effective_model = native_observation.get('model')
        if not isinstance(effective_model, str) or not effective_model.strip():
            raise ValueError('A native observation requires the actual effective model')
        deadline = min(member['bounds']['effective_deadline_ms'] for member in prepared['model_view']['members'])
        if deadline <= int(time.time() * 1000):
            return {'status': 'paused', 'provider': 'claude', 'model': model,
                    'reason': 'The prepared Claude invocation expired before dispatch.'}
        shape = _synthetic_schema(schema)
        native, failure = self._native(native_observation, effective_model, arguments.get('effort'), shape)
        if native is not None:
            if native['status'] != 'qualified':
                return {'provider': 'claude', **native, 'status': 'paused',
                        'capability_status': native['status']}
            session.claim_claude_dispatch(invocation, 'native')
            self._native_claims.add(invocation)
            self._print_routes.pop(invocation, None)
            return {**native, 'route': 'native', 'arguments': {**arguments, native['schema_field']: schema}}
        if model == 'inherit':
            return {'status': 'paused', 'provider': 'claude', 'model': model,
                    'interface': 'claude -p --json-schema', 'version': None, 'native_reason': failure,
                    'reason': 'An explicit selected model is required for the isolated Claude CLI.'}
        if (len(prepared['members']) != 1
                or 'Read' not in prepared['model_view']['members'][0]['tool_ceiling']):
            return {'status': 'paused', 'provider': 'claude', 'model': model,
                    'interface': 'claude -p --json-schema', 'version': None, 'native_reason': failure,
                    'reason': 'The confined CLI requires one member with an entitled Read tool.'}
        rendered = json.dumps(schema, ensure_ascii=False, separators=(',', ':'))
        if len(rendered.encode()) > _JSON_ARG_LIMIT:
            return {'status': 'paused', 'provider': 'claude', 'model': model,
                    'interface': 'claude -p --json-schema', 'version': None, 'native_reason': failure,
                    'reason': 'The exact schema exceeds the CLI argument bound.'}
        qualified, executables = self._print_capability(model, arguments.get('effort'), shape)
        if executables is None:
            return {**qualified, 'provider': 'claude', 'status': 'paused',
                    'capability_status': qualified['status'], 'native_reason': failure}
        self._print_routes[invocation] = (qualified, executables, rendered)
        return {**qualified, 'route': 'print', 'native_reason': failure}

    def run_print(self, session, invocation):
        """Dispatch a prequalified Claude CLI route once and admit its exact result.

        Args:
            session: The owning layered session and final admission authority.
            invocation: Exact previously prequalified invocation identity.
        Returns:
            A completion or a reconciliation result when execution is uncertain.
        Raises:
            ValueError, OSError: Exact input projection or persistence failed.
        """
        route = self._print_routes.pop(invocation, None)
        if (route is None or invocation in self._native_claims or invocation in self._cli_claims
                or session.status(invocation)['state'] != 'prepared'):
            return {'status': 'reconcile', 'reason': 'A fresh prequalified and undispatched CLI route is required.'}
        identity, (backend, binary), schema = route
        prepared = session._claude_prepared(invocation)
        args = prepared['invocation']['arguments']
        current, executables = self._print_capability(identity['model'], args.get('effort'), _synthetic_schema(prepared['output_schema']))
        if executables != (backend, binary) or current != identity:
            return {'status': 'paused', 'reason': 'Claude configuration changed before dispatch.', **current}
        deadline = prepared['model_view']['members'][0]['bounds']['effective_deadline_ms']
        remaining = (deadline - time.time() * 1000) / 1000
        if remaining <= 0:
            return {'status': 'paused', 'reason': 'The prepared Claude invocation expired before dispatch.'}
        with tempfile.TemporaryDirectory(prefix='jai-claude-') as folder:
            assets = _scoped_assets(session, prepared, folder)
            command = _cli(backend, binary, identity['model'], args.get('effort'), schema, True, assets)
            environment = _credentials()
            session.claim_claude_dispatch(invocation, 'print')
            self._cli_claims.add(invocation)
            try:
                observe(session, 'provider_dispatch', invocation_id=invocation, provider='claude',
                        phase='print_process_request')
                requested = time.monotonic_ns()
                process = subprocess.Popen(_credential_command(command, environment), env=environment,
                                           stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            except OSError:
                observe(session, 'provider_terminal', invocation_id=invocation, provider='claude',
                        status='not_dispatched', termination='not_dispatched')
                session.stop(invocation, {'state': 'not-dispatched', 'transport': 'claude-print'})
                return {'status': 'paused', 'reason': 'The qualified Claude process could not be started.'}
            observe(session, 'provider_dispatch_result', invocation_id=invocation, provider='claude',
                    phase='print_process_started', duration_ns=max(0, time.monotonic_ns() - requested))
            capture = {'transport': 'claude-print', 'interface': identity['interface'],
                       'version': identity['version'], 'pid': process.pid,
                       'requested_model': identity['model'], 'schema_sha256': _digest(json.loads(schema))}
            try:
                session.start(invocation, 'claude', f'claude-print:{process.pid}', capture)
                raw, _ = process.communicate(args['prompt'].encode(), timeout=remaining)
                received = {'observed_wall_ns': time.time_ns(), 'observed_monotonic_ns': time.monotonic_ns()}
            except subprocess.TimeoutExpired:
                observe(session, 'provider_timeout', invocation_id=invocation, provider='claude',
                        last_phase='awaiting_print_result', termination='unconfirmed')
                process.kill()
                process.communicate()
                observe(session, 'provider_reconcile', invocation_id=invocation, provider='claude',
                        status='reconcile', termination='unconfirmed')
                # Local exit alone cannot establish that the remote service did no work.
                return {'status': 'reconcile', 'reason': 'The local Claude process timed out after possible dispatch.'}
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait()
        capture.update(exit_code=process.returncode, provider_result_blob_id=session.store.put_blob(raw),
                       structured_output='jai.semantic-return/1')
        try:
            observed = _result(raw)
        except ValueError:
            observe(session, 'provider_reconcile', invocation_id=invocation, provider='claude',
                    status='reconcile', termination='unconfirmed')
            return {'status': 'reconcile', 'reason': 'No attributable terminal Claude result was available.'}
        # The print interface buffers output. Only the terminal envelope has an observed host timestamp.
        for event in ('provider_first', 'provider_last'):
            observe(session, event, invocation_id=invocation, provider='claude',
                    phase='buffered_terminal', **received)
        usage = observed.get('usage')
        if isinstance(usage, dict):
            keys = {'input_tokens': 'input_tokens', 'output_tokens': 'output_tokens',
                    'cached_input_tokens': 'cache_read_input_tokens',
                    'cache_creation_input_tokens': 'cache_creation_input_tokens'}
            counts = {key: usage[name] for key, name in keys.items()
                      if type(usage.get(name)) is int and usage[name] >= 0}
            if counts:
                observe(session, 'provider_usage', invocation_id=invocation, provider='claude',
                        token_scope='print_result', cumulative=True, **counts)
        if observed.get('session_id'):
            capture['session_id'] = observed['session_id']
        if (process.returncode != 0 or observed.get('is_error') is not False
                or observed.get('subtype') != 'success'):
            observe(session, 'provider_terminal', invocation_id=invocation, provider='claude',
                    status='failed', termination='confirmed')
            session.stop(invocation, {**capture, 'state': 'terminated'})
            return {'status': 'stopped', 'reason': 'The actual Claude terminal result reported an error.'}
        observe(session, 'provider_terminal', invocation_id=invocation, provider='claude',
                status='completed', termination='confirmed')
        semantic = json.dumps(observed.get('structured_output'), ensure_ascii=False, allow_nan=False)
        return session.complete(invocation, semantic, capture)
