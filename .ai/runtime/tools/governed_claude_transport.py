# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Qualify an isolated, schema-constrained Claude transport before model dispatch."""
from __future__ import annotations

from contextlib import ExitStack, contextmanager
from dataclasses import dataclass
import hashlib
import json
import math
import os
from pathlib import Path
import re
import shutil
import socket
import stat
import subprocess
import sys
import sysconfig
import tempfile
import threading
import time
import uuid

import jsonschema
import lifecycle as lc
from governed_structured_output import claude_draft7_schema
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

    def finite(number):
        value = float(number)
        if not math.isfinite(value):
            nonfinite(number)
        return value

    value = json.loads(raw, object_pairs_hook=unique, parse_constant=nonfinite, parse_float=finite)
    if not isinstance(value, dict) or value.get('type') != 'result':
        raise ValueError('Claude did not return a terminal result envelope')
    return value


def parse_subscription_result(raw):
    """Decode raw bytes of the documented Claude JSON terminal envelope without repairing it."""
    return _result(raw)


def subscription_account_pin(status):
    """Hash the observable email and organization from a native login status.

    Require the provider's actual account fields and first-party subscription
    route. Account identifiers are neither inferred from a filesystem path nor
    extracted from credential storage.
    """
    if (type(status) is not dict or status.get('loggedIn') is not True
            or status.get('authMethod') != 'claude.ai'
            or status.get('apiProvider') not in {None, 'firstParty'}
            or any(not isinstance(status.get(key), str) or not status[key].strip()
                   for key in ('email', 'orgId'))):
        raise ValueError('Native Claude account identity is unavailable')
    return hashlib.sha256(lc.canonical({key: status[key] for key in ('email', 'orgId')})).hexdigest()


def subscription_schema(prepared):
    """Return the exact constrained transport schema for the prepared native assignment."""
    from governed_structured_output import CLAUDE_SCOPED_CONTENT, project_codex_schema
    schema = prepared.get('worker_content_schema') or project_codex_schema(prepared['output_schema'])
    marker = prepared.get('model_view', {}).get('return', {}).get('worker_projection')
    validator = jsonschema.Draft7Validator if marker == CLAUDE_SCOPED_CONTENT else jsonschema.Draft202012Validator
    validator.check_schema(schema)
    return schema


_MIN_SUBSCRIPTION_VERSION = (2, 1, 285)
_SUBSCRIPTION_CONFIG = '/claude-config'
_SUBSCRIPTION_INTERFACE = 'claude -p --json-schema'
_PROVIDER_MAX_TURNS = 32
_BROKER_MAX_CALLS = 128
_PROCESS_OUTPUT_LIMIT = 16 * 1024 * 1024
_BRIDGE_PREFIX = Path('/broker-runtime')


def _private_path(path, *, directory):
    if (not isinstance(path, Path) or not path.is_absolute()
            or path.resolve(strict=True) != path):
        raise ValueError('Native Claude path must be absolute and exact')
    info = path.stat()
    if directory:
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError('Native Claude directory must be private to the service account')
    elif not stat.S_ISREG(info.st_mode) or info.st_mode & 0o022 or not os.access(path, os.X_OK):
        raise ValueError('Native Claude executable must be a protected regular executable')


def _executable_pin(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def _bridge_runtime():
    # CPython finds its standard library relative to the real executable. Keep
    # the trusted base layout inside a new synthetic prefix, even when the host
    # service runs from a virtual environment using a standalone Python build.
    base = Path(sys.base_prefix).resolve(strict=True)
    executable = Path(sys.executable).resolve(strict=True)
    stdlib_path = sysconfig.get_path('stdlib')
    library_path = sysconfig.get_config_var('LIBDIR')
    if sys.implementation.name != 'cpython' or not stdlib_path or not library_path:
        raise ValueError('Native Claude needs an independently mountable CPython base runtime')
    stdlib = Path(stdlib_path).resolve(strict=True)
    libdir = Path(library_path).resolve(strict=True)
    if (not all(path.is_relative_to(base) and path != base for path in (executable, stdlib, libdir))
            or not executable.is_file() or not (stdlib / 'encodings').is_dir()
            or not (stdlib / 'os.py').is_file()):
        raise ValueError('Native Claude needs an independently mountable CPython base runtime')
    target = _BRIDGE_PREFIX / executable.relative_to(base)
    stdlib_target = _BRIDGE_PREFIX / stdlib.relative_to(base)
    command = ['--ro-bind', str(executable), str(target),
               '--ro-bind', str(stdlib), str(stdlib_target)]
    # The relay needs only standard-library modules. Hide the base installation's
    # package directory, and never mount the virtual environment or host HOME.
    if (stdlib / 'site-packages').is_dir():
        command += ['--tmpfs', str(stdlib_target / 'site-packages')]
    libraries = {sysconfig.get_config_var(key) for key in ('LDLIBRARY', 'INSTSONAME')}
    for name in sorted(name for name in libraries if isinstance(name, str) and '.so' in name):
        if Path(name).name != name:
            raise ValueError('Native Claude Python shared library name must be local to its base runtime')
        library = libdir / name
        if library.exists():
            source = library.resolve(strict=True)
            if not source.is_relative_to(base) or not source.is_file():
                raise ValueError('Native Claude Python shared library is outside the trusted base runtime')
            command += ['--ro-bind', str(source), str(_BRIDGE_PREFIX / libdir.relative_to(base) / name)]
    bridge = Path(__file__).with_name('governed_claude_mcp_bridge.py').resolve(strict=True)
    command += ['--ro-bind', str(bridge), '/broker-bridge.py']
    return command, str(target)


def _subscription_policy(model=None, organization=None, broker_command=None):
    settings = {'managedSourcesBehavior': 'merge', 'forceLoginMethod': 'claudeai',
                'allowedProviders': ['anthropic'],
                'disableAllHooks': True, 'autoMemoryEnabled': False,
                'disableCommandPluginSources': True, 'switchModelsOnFlag': False,
                'fallbackModel': [], 'allowManagedMcpServersOnly': True,
                'allowedMcpServers': [{'serverCommand': broker_command}] if broker_command is not None else [],
                'permissions': {'defaultMode': 'dontAsk',
                    'allow': ['mcp__jai__jai_member_broker'],
                    'deny': ['Bash', 'Edit', 'Write', 'Read', 'Glob', 'Grep', 'WebFetch',
                             'WebSearch', 'Agent', 'Task', 'Skill']}}
    if model is not None:
        settings.update(availableModels=[model], availableModelsMatch='exact',
                        enforceAvailableModels=True)
    if organization is not None:
        settings['forceLoginOrgUUID'] = [organization]
    return settings


@dataclass(frozen=True)
class ClaudeProcessResult:
    """Actual local process observation, independent of Fabric admission.

    A terminal envelope may report failure. An ambiguous observation preserves
    partial output but confers no proof that the remote invocation terminated.
    A fence records a host interruption that precludes semantic admission even
    when a complete terminal envelope is observed during cleanup.
    """

    state: str
    raw: bytes
    returncode: int | None
    selection_preparation: dict | None = None
    stderr: bytes = b''
    tool_calls: int = 0
    stdout_truncated: bool = False
    stderr_truncated: bool = False
    fenced: str | None = None


@dataclass(frozen=True)
class ClaudeLaunchContext:
    """Trusted Linux launch settings for an existing dedicated native sign-in.

    ``home`` identifies only the operator-created CLAUDE_CONFIG_DIR. It is not
    the operator's ordinary home directory. The worker's fresh HOME and empty
    working directory never expose the governed repository or the Fabric store.
    """

    binary: Path
    binary_sha256: str
    interface_version: str
    home: Path
    workspace: Path
    account_sha256: str
    backend: Path
    backend_sha256: str

    def validate_local(self):
        """Verify local file identities and isolation topology without starting Claude."""
        for path, digest in ((self.binary, self.binary_sha256), (self.backend, self.backend_sha256)):
            _private_path(path, directory=False)
            if not isinstance(digest, str) or _executable_pin(path) != digest:
                raise ValueError('Native Claude executable identity mismatch')
        for path in (self.home, self.workspace):
            _private_path(path, directory=True)
        version = self.interface_version
        if (not isinstance(version, str) or not re.fullmatch(r'\d+\.\d+\.\d+', version)
                or tuple(map(int, version.split('.'))) < _MIN_SUBSCRIPTION_VERSION
                or not isinstance(self.account_sha256, str)
                or not re.fullmatch(r'[a-f0-9]{64}', self.account_sha256)
                or self.home == Path.home() or self.home.is_relative_to(self.workspace)
                or self.workspace.is_relative_to(self.home) or any(self.workspace.iterdir())):
            raise ValueError('Native Claude launch settings are incompatible')

    def _command(self, policy, *, broker=None, bridge_runtime=None):
        command = _sandbox(str(self.backend), str(self.binary))
        # The provider accesses its own existing native sign-in. No credential
        # material is inspected, copied, forwarded in env or embedded in argv.
        command[command.index('/tmp/claude')] = _SUBSCRIPTION_CONFIG
        command += ['--bind', str(self.home), _SUBSCRIPTION_CONFIG,
                    '--ro-bind', str(self.workspace), '/work',
                    '--ro-bind', str(policy), '/etc/claude-code/managed-settings.json',
                    '--setenv', 'DISABLE_AUTOUPDATER', '1',
                    '--setenv', 'CLAUDE_CODE_DISABLE_AUTO_MEMORY', '1',
                    '--setenv', 'CLAUDE_CODE_SKIP_PROMPT_HISTORY', '1']
        if broker is not None:
            mounts, _ = bridge_runtime
            command += mounts + ['--ro-bind', str(broker), '/broker']
        return command + ['--', '/claude']

    def verify(self, deadline):
        """Observe version and native account in the exact isolated execution route.

        No model turn is started. Any unavailable or incompatible account
        observation prevents dispatch. ``deadline`` is absolute monotonic time.
        """
        self.validate_local()
        mounts, python = _bridge_runtime()
        remaining = min(10, deadline - time.monotonic())
        if remaining <= 0:
            raise ValueError('Native Claude verification expired')
        probe = _sandbox(str(self.backend), str(self.binary)) + mounts
        probe += ['--', python, '-I', '-S', '-B', '-c',
                  "import runpy; runpy.run_path('/broker-bridge.py')"]
        try:
            result = subprocess.run(probe, env={}, capture_output=True, timeout=remaining, check=False)
        except (OSError, subprocess.TimeoutExpired):
            raise ValueError('Native Claude confined broker runtime unavailable') from None
        if result.returncode != 0:
            raise ValueError('Native Claude confined broker runtime unavailable')
        with tempfile.TemporaryDirectory(prefix='jai-claude-policy-') as folder:
            policy = Path(folder) / 'managed-settings.json'
            policy.write_bytes(lc.canonical(_subscription_policy()))
            command = self._command(policy)
            def read(args):
                remaining = min(10, deadline - time.monotonic())
                if remaining <= 0:
                    raise ValueError('Native Claude verification expired')
                try:
                    output = subprocess.run(command + args, env={}, capture_output=True,
                                            timeout=remaining, check=False)
                except (OSError, subprocess.TimeoutExpired):
                    raise ValueError('Native Claude verification unavailable') from None
                if output.returncode != 0:
                    raise ValueError('Native Claude verification unavailable')
                return output.stdout
            version = re.search(rb'\b[0-9]+\.[0-9]+\.[0-9]+\b', read(['--version']))
            if not version or version[0].decode('ascii') != self.interface_version:
                raise ValueError('Native Claude interface identity mismatch')
            from governed_codex_carrier import _decode
            status = _decode(read(['auth', 'status']))
            if (subscription_account_pin(status) != self.account_sha256
                    or status.get('configDirectory') != _SUBSCRIPTION_CONFIG):
                raise ValueError('Native Claude account boundary mismatch')
        return {'interface': _SUBSCRIPTION_INTERFACE, 'version': self.interface_version,
                'auth_method': 'claude.ai', 'account_sha256': self.account_sha256,
                'organization_id': status['orgId']}

    def execute(self, prepared, session, *, deadline, permitted, on_started, identity):
        """Run one bounded print invocation through the existing scoped broker.

        The caller has persisted the launch intent before dispatch. The process
        receives its prompt only after the trusted start callback binds the
        invocation. Cancellation never asserts that remote work did not occur.
        The original terminal or partial provider response is returned verbatim.

        Args:
            prepared: Exact session-bound worker presentation and output schema.
            session: Owning native session providing the restricted member broker.
            deadline: Monotonic absolute cutoff for the local process.
            permitted: Trusted callback checking the exact active job and lease.
            on_started: Trusted callback that durably binds the observed process.
            identity: Observed account and interface returned from verify.
        Returns:
            The observed process result, never an admission or approval.
        """
        arguments = prepared['invocation']['arguments']
        model = arguments['model']
        if not isinstance(model, str) or not model.startswith('claude-'):
            raise ValueError('An exact Claude model identifier is required')
        schema = subscription_schema(prepared)
        rendered = lc.canonical(schema).decode('utf-8')
        if len(rendered.encode()) > _JSON_ARG_LIMIT:
            raise ValueError('Native Claude schema exceeds the CLI argument bound')
        session_id = str(uuid.uuid4())
        capture = {**identity, 'transport': 'claude-print', 'requested_model': model,
                   'requested_session_id': session_id, 'binary_sha256': self.binary_sha256,
                   'backend_sha256': self.backend_sha256, 'schema_sha256': hashlib.sha256(rendered.encode()).hexdigest()}
        with ExitStack() as stack:
            try:
                folder = stack.enter_context(tempfile.TemporaryDirectory(prefix='jai-claude-policy-'))
                policy = Path(folder) / 'managed-settings.json'
                runtime = _bridge_runtime()
                bridge_arguments = ['-I', '-S', '-B', '/broker-bridge.py', '/broker/socket']
                policy.write_bytes(lc.canonical(_subscription_policy(model, identity.get('organization_id'),
                                                                     [runtime[1], *bridge_arguments])))
                broker = stack.enter_context(_subscription_broker(session, prepared, permitted))
                command = self._command(policy, broker=broker.directory, bridge_runtime=runtime)
                config = {'mcpServers': {'jai': {'type': 'stdio', 'command': runtime[1],
                    'args': bridge_arguments}}}
                command += ['-p', '--output-format', 'json', '--json-schema', rendered,
                            '--model', model, '--tools', '', '--permission-mode', 'dontAsk',
                            '--strict-mcp-config', '--mcp-config', json.dumps(config, separators=(',', ':')),
                            '--allowedTools', 'mcp__jai__jai_member_broker', '--restricted',
                            '--setting-sources', '', '--disable-slash-commands', '--no-session-persistence',
                            '--max-turns', str(_PROVIDER_MAX_TURNS), '--session-id', session_id,
                            '--append-system-prompt', _subscription_instructions(prepared)]
                if arguments.get('effort'):
                    command.extend(['--effort', arguments['effort']])
            except (OSError, ValueError, ImportError):
                # The subprocess call is outside this handler. Only setup errors
                # before invocation creation establish confirmed non-dispatch.
                return ClaudeProcessResult('not-dispatched', b'', None)
            if not permitted() or time.monotonic() >= deadline:
                return ClaudeProcessResult('not-dispatched', b'', None)
            return _run_subscription(command, arguments['prompt'].encode('utf-8'), capture,
                                     deadline, permitted, on_started, broker)


def _subscription_instructions(prepared):
    from governed_structured_output import HOST_SELECTION_PROJECTIONS
    message = ('Follow the exact JAI task. Only the scoped jai_member_broker tool may retrieve resources. '
               'Use request={id: a unique nonempty string, operation: read, handle: the exact resource handle}. '
               'The host supplies the member identity. Request only necessary resources by handle. ')
    if prepared['model_view']['members'][0]['phase'] == 'selection':
        message += ('Read the selection_context first. Search for eligible role slugs with '
                    'operation=search_roles, query=the specialty. Before returning, request '
                    'operation=prepare_selection and roles=the complete selected slug list. '
                    'Read the returned exact instruction contents. '
                    + ('The host binds the observed selection receipt. '
                       if prepared['model_view']['return'].get('worker_projection') in HOST_SELECTION_PROJECTIONS else
                       'Copy selection_receipt into the result. '))
    elif prepared.get('worker_content_schema'):
        message += ('Use work_essentials when present, then request exact selected professional instructions '
                    'and necessary additional evidence. Return the substantive work content only. '
                    'The host supplies the result envelope and identities. ')
    return message + ('The schema is binding. When it offers json_text, encode the exact arbitrary material '
                      'as JSON text. A finding names one assigned criterion. Never invent work or evidence.')


class _BrokerInput:
    def __init__(self, stream):
        self.stream = stream

    async def __aiter__(self):
        from anyio import to_thread
        from governed_codex_carrier import _decode
        while True:
            line = await to_thread.run_sync(self.stream.readline, _PROCESS_OUTPUT_LIMIT + 1)
            if not line:
                return
            if (len(line) > _PROCESS_OUTPUT_LIMIT or not line.endswith(b'\n')
                    or not isinstance(_decode(line), dict)):
                raise ValueError('Invalid native broker frame')
            yield line.decode('utf-8')


class _SubscriptionBroker:
    """One host-scoped broker bound to a private socket and exact member."""

    def __init__(self, directory, session, prepared, permitted):
        from governed_codex_carrier import _tool
        from governed_native_provider import selection_receipt_length
        from governed_structured_output import HOST_SELECTION_PROJECTIONS
        self.directory = Path(directory)
        self.session = session
        self.invocation = prepared['invocation_id']
        self.member = prepared['members'][0]['member_key']
        self.selection = prepared['model_view']['members'][0]['phase'] == 'selection'
        host_receipt = self.selection and prepared['model_view']['return'].get('worker_projection') in HOST_SELECTION_PROJECTIONS
        self.selection_length = None if host_receipt else selection_receipt_length(prepared['output_schema']) or 64
        self.tool = _tool(scoped=True, selection=self.selection, host_selection_receipt=host_receipt)
        self.validator = jsonschema.Draft202012Validator(self.tool['inputSchema'])
        self.permitted = permitted
        self.enabled = threading.Event()
        self.stopping = threading.Event()
        self.lock = threading.Lock()
        self.calls = 0
        self.selection_preparation = None
        self.connection = None

    def _call(self, name, arguments):
        with self.lock:
            if self.calls >= _BROKER_MAX_CALLS:
                return [{'type': 'text', 'text': 'P_BUDGET: Native broker call allowance exhausted.'}], True
            self.calls += 1
            return self._call_scoped(name, arguments)

    def _call_scoped(self, name, arguments):
        from governed_codex_carrier import TOOL, SCOPED_READS, SCOPED_SELECTION_READS, _response, _relay_items
        try:
            if (not self.enabled.is_set() or not self.permitted() or name != TOOL
                    or not self.validator.is_valid(arguments)):
                raise ValueError('Unlisted or inactive broker operation')
            request = arguments['request']
            allowed = SCOPED_SELECTION_READS if self.selection else SCOPED_READS
            if request['operation'] not in allowed:
                raise ValueError('Native Claude broker is read-only')
            response = _response(self.session, self.invocation, self.member,
                                 {'tool': TOOL, 'arguments': arguments})
            if 'selection_preparation' in response:
                self.selection_preparation = response['selection_preparation']
            items = _relay_items(response, request, selection_length=self.selection_length)
            return [{'type': 'text', 'text': item['text']} for item in items], False
        except (ValueError, KeyError, TypeError, lc.ERROR):
            return [{'type': 'text', 'text': 'P_SCOPE: Request denied by the exact read-only member grant.'}], True

    async def _serve(self, connection):
        from anyio import to_thread, wrap_file
        from mcp.server.lowlevel import Server
        from mcp.server.stdio import stdio_server
        from mcp_types import CallToolResult, ListToolsResult, Tool

        async def list_tools(_context, _params):
            descriptor = {key: self.tool[key] for key in ('name', 'description', 'inputSchema')}
            return ListToolsResult(tools=[Tool.model_validate(descriptor)])

        async def call_tool(_context, params):
            content, denied = await to_thread.run_sync(self._call, params.name, params.arguments)
            return CallToolResult(content=content, isError=denied)

        server = Server('JAI scoped worker', version='1', on_list_tools=list_tools, on_call_tool=call_tool,
                        get_tool_input_schema=lambda name: self.tool['inputSchema'] if name == self.tool['name'] else None)
        with connection.makefile('rb') as stdin, connection.makefile('w', encoding='utf-8') as stdout:
            async with stdio_server(stdin=_BrokerInput(stdin), stdout=wrap_file(stdout)) as (read, write):
                await server.run(read, write, server.create_initialization_options())

    def _accept(self, listener):
        import anyio
        try:
            while not self.stopping.is_set():
                try:
                    self.connection, _ = listener.accept()
                    break
                except TimeoutError:
                    continue
            if self.connection is None:
                return
            with self.connection:
                anyio.run(self._serve, self.connection)
        except Exception:
            # Failure to serve cannot authorize any additional tool or result.
            return


@contextmanager
def _subscription_broker(session, prepared, permitted):
    from importlib.metadata import version
    if version('mcp') != '2.3.0':
        raise ValueError('The pinned JAI MCP SDK is required for the native broker')
    # The socket is reachable only from the isolated CLI mount, or the service
    # account already entrusted with the exact native Store. No TCP listener or
    # ambient MCP server is exposed to the worker.
    with tempfile.TemporaryDirectory(prefix='jai-claude-broker-') as folder, socket.socket(socket.AF_UNIX) as listener:
        listener.bind(str(Path(folder) / 'socket'))
        listener.listen(1)
        listener.settimeout(0.1)
        broker = _SubscriptionBroker(folder, session, prepared, permitted)
        thread = threading.Thread(target=broker._accept, args=(listener,), daemon=True)
        thread.start()
        try:
            yield broker
        finally:
            broker.enabled.clear()
            broker.stopping.set()
            if broker.connection is not None:
                try:
                    broker.connection.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
            listener.close()
            thread.join(timeout=10)
            if thread.is_alive():
                raise ValueError('Native Claude broker did not terminate')


def _run_subscription(command, prompt, capture, deadline, permitted, on_started, broker):
    with tempfile.TemporaryFile() as stdout, tempfile.TemporaryFile() as stderr:
        try:
            process = subprocess.Popen(command, env={}, stdin=subprocess.PIPE, stdout=stdout, stderr=stderr)
        except OSError:
            return ClaudeProcessResult('not-dispatched', b'', None)
        fenced = None
        try:
            on_started({**capture, 'pid': process.pid})
            broker.enabled.set()
            payload = prompt
            while True:
                if not permitted():
                    fenced = 'permission-ended'
                elif any(os.fstat(stream.fileno()).st_size > _PROCESS_OUTPUT_LIMIT for stream in (stdout, stderr)):
                    fenced = 'output-limit'
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    fenced = 'deadline'
                if fenced is not None:
                    break
                try:
                    process.communicate(payload, timeout=min(0.25, remaining))
                    break
                except subprocess.TimeoutExpired:
                    payload = None  # communicate retains the original input buffer.
        finally:
            broker.enabled.clear()
            if process.poll() is None:
                process.kill()
                process.wait()
        stdout.seek(0)
        stderr.seek(0)
        raw, diagnostic = stdout.read(_PROCESS_OUTPUT_LIMIT + 1), stderr.read(_PROCESS_OUTPUT_LIMIT + 1)
        state = 'ambiguous'
        # A local interruption cannot itself prove termination, but the exact
        # fully received provider result can establish the terminal observation.
        if len(raw) <= _PROCESS_OUTPUT_LIMIT and len(diagnostic) <= _PROCESS_OUTPUT_LIMIT:
            try:
                result = _result(raw)
                if result.get('session_id') == capture['requested_session_id']:
                    state = 'terminal'
            except ValueError:
                pass
        return ClaudeProcessResult(state, raw[:_PROCESS_OUTPUT_LIMIT], process.returncode,
                                   broker.selection_preparation, diagnostic[:_PROCESS_OUTPUT_LIMIT], broker.calls,
                                   len(raw) > _PROCESS_OUTPUT_LIMIT, len(diagnostic) > _PROCESS_OUTPUT_LIMIT, fenced)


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

    def __init__(self, execution_route='native'):
        """Keep the explicit foreground route and its process-local capabilities.

        Args:
            execution_route: Native delegation or the explicitly selected confined
                CLI route, which uses inherited API credentials.
        Raises:
            ValueError: The selected route is not supported.
        """
        if execution_route not in {'native', 'print'}:
            raise ValueError('Unknown Claude execution route')
        self._execution_route = execution_route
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
        basic_key = ('native-basic', version, model, interface, field, cfg, effort, _digest(PROBE_SCHEMA))
        key = ('native', version, model, interface, field, cfg, effort, digest)
        identity = {'interface': interface, 'version': version, 'model': model}

        def challenge():
            if field not in _TOOL_FIELDS or observation['model'] != model:
                return {**identity, 'status': 'unverified',
                        'reason': 'The supplied model or per-turn schema field was not verified.'}
            return {**identity, 'status': 'unverified',
                    'reason': 'Run the required synthetic probes for this model, configuration and return shape.',
                    'shape_challenge': {'schema': shape, 'schema_sha256': digest, 'prompt': _SHAPE_PROMPT,
                                        'basic_probe_required': basic_key not in self._cache}}
        if observation['status'] == 'temporary-error':
            return {'status': 'temporary-error', 'interface': interface, 'version': version,
                    'model': model, 'reason': 'Native testing encountered a temporary provider failure.'}, None
        if observation['status'] in {'reuse', 'probe'}:
            if field not in _TOOL_FIELDS or observation['model'] != model:
                return challenge(), None
            return self._cache.get(key) or challenge(), None
        if observation['status'] == 'unsupported':
            return None, 'The observed native tool lacks verified per-turn schema support.'
        probe = observation['probe_result']
        basic_valid = isinstance(probe, dict) and (
            _probe_valid(probe.get('enum'))
            or ('enum' in probe and probe['enum'] is None and basic_key in self._cache))
        if (observation['status'] != 'qualified' or field not in _TOOL_FIELDS
                or observation['model'] != model or not isinstance(probe, dict)
                or probe.get('schema_sha256') != digest or not basic_valid
                or not jsonschema.Draft202012Validator(shape).is_valid(probe.get('shape'))):
            return challenge(), None
        if probe['enum'] is not None:
            self._cache[basic_key] = probe['enum'].copy()
        identity = {**identity, 'status': 'qualified', 'schema_field': field,
                    'shape_sha256': digest}
        if key not in self._cache:
            self._cache[key] = identity
        return self._cache[key], None

    def _print_capability(self, model, effort, shape, *, cached_only=False):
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
            if cached_only:
                return {**identity, 'status': 'unverified',
                        'reason': 'The exact CLI configuration has no warm qualification.'}, None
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
                    and jsonschema.Draft7Validator(schema).is_valid(result.get('structured_output'))):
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
        if self._execution_route == 'native':
            shape = _synthetic_schema(schema)
            native, failure = self._native(native_observation, effective_model, arguments.get('effort'), shape)
            if native is None:
                return {'status': 'paused', 'provider': 'claude', 'model': model, 'reason': failure,
                        'interface': 'native delegation'}
            if native['status'] != 'qualified':
                return {'provider': 'claude', **native, 'status': 'paused',
                        'capability_status': native['status']}
            session.claim_claude_dispatch(invocation, 'native')
            self._native_claims.add(invocation)
            self._print_routes.pop(invocation, None)
            return {**native, 'route': 'native', 'arguments': {**arguments, native['schema_field']: schema}}
        if model == 'inherit':
            return {'status': 'paused', 'provider': 'claude', 'model': model,
                    'interface': 'claude -p --json-schema', 'version': None,
                    'reason': 'An explicit selected model is required for the isolated Claude CLI.'}
        if (len(prepared['members']) != 1
                or 'Read' not in prepared['model_view']['members'][0]['tool_ceiling']):
            return {'status': 'paused', 'provider': 'claude', 'model': model,
                    'interface': 'claude -p --json-schema', 'version': None,
                    'reason': 'The confined CLI requires one member with an entitled Read tool.'}
        try:
            schema = claude_draft7_schema(schema)
            jsonschema.Draft7Validator.check_schema(schema)
        except (ValueError, jsonschema.SchemaError):
            return {'status': 'paused', 'provider': 'claude', 'model': model,
                    'interface': 'claude -p --json-schema', 'version': None,
                    'reason': 'The prepared schema cannot be represented in the confined CLI dialect.'}
        shape = _synthetic_schema(schema)
        rendered = json.dumps(schema, ensure_ascii=False, separators=(',', ':'))
        if len(rendered.encode()) > _JSON_ARG_LIMIT:
            return {'status': 'paused', 'provider': 'claude', 'model': model,
                    'interface': 'claude -p --json-schema', 'version': None,
                    'reason': 'The exact schema exceeds the CLI argument bound.'}
        qualified, executables = self._print_capability(model, arguments.get('effort'), shape)
        if executables is None:
            return {**qualified, 'provider': 'claude', 'status': 'paused',
                    'capability_status': qualified['status']}
        self._print_routes[invocation] = (qualified, executables, rendered)
        return {**qualified, 'route': 'print'}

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
        try:
            exact_schema = claude_draft7_schema(prepared['output_schema'])
        except ValueError:
            return {'status': 'paused', 'reason': 'The prepared CLI schema changed before dispatch.'}
        if exact_schema != json.loads(schema):
            return {'status': 'paused', 'reason': 'The prepared CLI schema changed before dispatch.'}
        current, executables = self._print_capability(identity['model'], args.get('effort'),
            _synthetic_schema(exact_schema), cached_only=True)
        # A warm cache entry belongs to one exact executable, settings and credential
        # identity. A different entry can describe the same reported model/version.
        if executables != (backend, binary) or current is not identity:
            return {**current, 'status': 'paused', 'reason': 'Claude configuration changed before dispatch.'}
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
            except subprocess.TimeoutExpired as error:
                observe(session, 'provider_timeout', invocation_id=invocation, provider='claude',
                        last_phase='awaiting_print_result', termination='unconfirmed')
                process.kill()
                partial, _ = process.communicate()
                observed_bytes = partial or error.output
                if observed_bytes:
                    # Preserve the observed bytes for reconciliation. The local
                    # process timeout cannot establish a provider terminal state.
                    session.stop(invocation, {**capture, 'state': 'uncertain',
                        'exit_code': process.returncode, 'output_observed': True,
                        'provider_result_blob_id': session.store.put_blob(observed_bytes)})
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
