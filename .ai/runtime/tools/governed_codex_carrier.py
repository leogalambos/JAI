#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Carry singleton layered invocations over the local Codex App Server protocol."""
from __future__ import annotations

import argparse
import base64
from contextlib import ExitStack, contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import selectors
import shlex
import stat
import subprocess
import sys
import tempfile
import time
import unicodedata
import uuid

import governed_delivery as wire
import governed_layered as layered
import governed_native_provider as provider
import governed_routing as routing
import governed_structured_output as structured
from governed_telemetry import observe
import lifecycle as lc
import operator_actions as operator

TOOL = 'jai_member_broker'
DEFAULT_PARALLEL = 3
L0_NOTICE = 'l0-notice.json'
CARRIER_OUTCOME = 'carrier-outcome.json'
FRAME_LIMIT = 16 * 1024 * 1024
INTERRUPT_SECONDS = 3
SCHEDULER_POLL_SECONDS = 5
ACTIVITY_COLUMNS = 160
TASK_PREVIEW_CHARS = 100
DISABLED_FEATURES = ('apps', 'browser_use', 'browser_use_external', 'hooks', 'image_generation',
                     'in_app_browser', 'memories', 'multi_agent', 'multi_agent_v2', 'plugins',
                     'remote_plugin', 'shell_tool', 'skill_mcp_dependency_install', 'skill_search',
                     'unified_exec', 'view_image')


class CarrierError(ValueError):
    """A failed or uncertain transport operation that never requests automatic redispatch."""


class CarrierDeadline(CarrierError):
    """A local RPC deadline expired."""


class InvocationError(CarrierError):
    """One invocation cannot proceed on this otherwise usable connection."""


class StructuredCapabilityError(InvocationError):
    """Carry a bounded diagnostic for a probe that could not qualify dispatch."""

    def __init__(self, diagnostic):
        super().__init__('App Server structured output was not qualified')
        self.diagnostic = diagnostic


class RpcDenied(InvocationError):
    """Retain just enough information to classify an explicit RPC denial."""

    def __init__(self, method, error):
        super().__init__(f'App Server denied {method}')
        self.code = error.get('code') if isinstance(error, dict) else None
        self.schema_diagnostic = _mentions_invalid_schema(error)


def _encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False).encode('utf-8')


def _mentions_invalid_schema(error):
    """Recognize a schema rejection without retaining provider free text."""
    message = error.get('message') if isinstance(error, dict) else None
    if not isinstance(message, str):
        return False
    message = message.casefold()
    return 'schema' in message and any(word in message for word in ('invalid', 'unsupported', 'not supported'))


def _decode(raw):
    """Decode transport JSON without canonicalizing its embedded text."""
    def pairs(items):
        result = dict(items)
        if len(result) != len(items):
            raise CarrierError('Duplicate keys in App Server JSON')
        return result

    def reject_constant(_):
        raise CarrierError('Nonfinite App Server JSON number')

    return json.loads(raw.decode('utf-8', errors='strict'), object_pairs_hook=pairs, parse_constant=reject_constant)


_DIAGNOSTICS = ContextVar('codex_carrier_diagnostics', default=None)


def _diagnostic(event, **fields):
    stream = _DIAGNOSTICS.get()
    if stream is not None:
        row = {'event': event, 'monotonic_ns': time.monotonic_ns(), **fields}
        try:
            raw = json.dumps(row, ensure_ascii=True, allow_nan=False).encode('ascii') + b'\n'
        except (ValueError, TypeError) as error:
            raw = _encode({'event': 'trace_encoding_error', 'source_event': event,
                           'monotonic_ns': row['monotonic_ns'], 'error_type': type(error).__name__}) + b'\n'
        try:
            if stream.write(raw) != len(raw):
                raise OSError('Incomplete diagnostic append')
        except OSError:
            _DIAGNOSTICS.set(None)
            _activity_line('Private App Server trace stopped after a write failure.')


@contextmanager
def _capture_diagnostics(directory, enabled):
    """Keep content-bearing traces separate from ordinary metadata telemetry."""
    if not enabled:
        yield
        return
    with tempfile.NamedTemporaryFile(mode='wb', buffering=0, prefix='debug-', suffix='.jsonl',
                                     dir=directory, delete=False) as stream:
        token = _DIAGNOSTICS.set(stream)
        wall, cpu = time.monotonic_ns(), time.process_time_ns()
        try:
            yield
        finally:
            try:
                _diagnostic('carrier_timing', duration_ns=time.monotonic_ns() - wall,
                            cpu_ns=time.process_time_ns() - cpu)
            finally:
                _DIAGNOSTICS.reset(token)


class Stdio:
    """One initialized App Server process with bounded local JSON-line exchanges."""

    def __init__(self, binary, directory):
        self.binary = str(Path(binary).resolve(strict=True))
        self.directory = directory
        self.process = None
        self.instance_id = uuid.uuid4().hex
        self.sequence = 0
        self.buffer = bytearray()
        self.structured_capabilities = {}
        self.receive_wait_ns = 0

    @contextmanager
    def open(self):
        """Start stdio and close only this owned process at exit."""
        restrictions = [flag for feature in DISABLED_FEATURES for flag in ('--disable', feature)]
        self.process = subprocess.Popen(
            [self.binary, 'app-server', '--stdio', '-c', 'mcp_servers={}',
             '-c', 'web_search="disabled"', *restrictions], cwd=self.directory,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        try:
            os.set_blocking(self.process.stdin.fileno(), False)
            initialization = self.call('initialize', {'clientInfo': {'name': 'jai_layered', 'version': '1'},
                                     'capabilities': {'experimentalApi': True}}, time.monotonic() + 30)
            self.interface_version = initialization.get('userAgent') or Path(self.binary).name
            self.send({'method': 'initialized'}, time.monotonic() + 30)
            yield self
        finally:
            self.process.terminate()
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait()
            self.process.stdin.close()
            self.process.stdout.close()

    def send(self, frame, deadline):
        """Send one complete UTF-8 frame within the same monotonic RPC deadline."""
        raw = _encode(frame) + b'\n'
        if len(raw) > FRAME_LIMIT:
            raise CarrierError('App Server output frame exceeds its bound')
        descriptor = self.process.stdin.fileno()
        data = memoryview(raw)
        with selectors.DefaultSelector() as selector:
            selector.register(descriptor, selectors.EVENT_WRITE)
            while data:
                if time.monotonic() >= deadline or not selector.select(max(0, deadline - time.monotonic())):
                    if len(data) != len(raw):
                        raise CarrierError('App Server write deadline elapsed after partial frame')
                    raise CarrierDeadline('App Server write deadline elapsed')
                try:
                    sent = os.write(descriptor, data)
                except BlockingIOError:
                    continue
                if sent == 0:
                    raise CarrierError('App Server pipe closed during write')
                data = data[sent:]
        if _DIAGNOSTICS.get() is not None:
            _diagnostic('rpc_sent', frame=frame, bytes=len(raw))

    def receive(self, deadline):
        """Read a complete UTF-8 JSON object within the monotonic deadline."""
        if time.monotonic() >= deadline:
            raise CarrierDeadline('App Server response deadline elapsed')
        with selectors.DefaultSelector() as selector:
            selector.register(self.process.stdout, selectors.EVENT_READ)
            while b'\n' not in self.buffer:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise CarrierDeadline('App Server response deadline elapsed')
                began = time.monotonic_ns()
                readable = selector.select(remaining)
                self.receive_wait_ns += time.monotonic_ns() - began
                if not readable:
                    raise CarrierDeadline('App Server response deadline elapsed')
                chunk = self.process.stdout.read1(65536)
                if not chunk:
                    raise CarrierError('App Server closed before its response')
                self.buffer.extend(chunk)
                if len(self.buffer) > FRAME_LIMIT:
                    raise CarrierError('App Server input frame exceeds its bound')
        line, _, self.buffer = self.buffer.partition(b'\n')
        value = _decode(line)
        if not isinstance(value, dict):
            raise CarrierError('App Server frame is not an object')
        if _DIAGNOSTICS.get() is not None:
            method = value.get('method')
            params = value.get('params')
            item = params.get('item') if method == 'item/completed' and isinstance(params, dict) else None
            if (method in {'turn/completed', 'turn/started', 'item/tool/call'} or 'error' in value
                    or isinstance(item, dict) and _is_final_answer(item)):
                _diagnostic('rpc_received', frame=value)
            elif 'id' in value and method is None:
                _diagnostic('rpc_reply', id=value['id'])
        return value

    def deny(self, frame, deadline):
        """Reject host requests for unregistered tools and elevated privileges.

        Args:
            frame: Incoming RPC frame. Only requests receive an error response.
            deadline: Absolute monotonic deadline for writing the response.
        """
        if 'id' in frame and 'method' in frame:
            self.send({'id': frame['id'], 'error': {'code': -32601, 'message': 'Request denied by JAI'}}, deadline)

    def call(self, method, params, deadline, observe=None):
        """Send one RPC and return the result matching its request identifier.

        Args:
            method: App Server RPC method to invoke.
            params: Parameters sent with the request.
            deadline: Absolute monotonic deadline shared by the write and reads.
            observe: Optional handler for interleaved frames. By default,
                unsolicited requests are denied.
        """
        self.sequence += 1
        identifier = self.sequence
        self.send({'id': identifier, 'method': method, 'params': params}, deadline)
        while True:
            frame = self.receive(deadline)
            if frame.get('id') == identifier and 'method' not in frame:
                if 'error' in frame:
                    raise RpcDenied(method, frame['error'])
                return frame['result']
            if observe is None:
                self.deny(frame, deadline)
            else:
                observe(frame)


def _save(path, value):
    """Atomically persist a private correlation receipt before the next external effect."""
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix='.receipt-')
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(_encode(value))
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
        directory = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        Path(temporary).unlink(missing_ok=True)


@lru_cache(maxsize=1)
def _tool():
    """Expose the maintained nonterminal broker request shapes with local references resolved."""
    schema = json.loads((wire.PACKAGE / 'broker-request.schema.json').read_bytes())
    common = json.loads((wire.PACKAGE / 'common.schema.json').read_bytes())['$defs']

    def inline(value):
        if isinstance(value, list):
            return [inline(item) for item in value]
        if not isinstance(value, dict):
            return value
        if '$ref' in value:
            return inline(common[value['$ref'].removeprefix('common.schema.json#/$defs/')])
        return {key: inline(item) for key, item in value.items()}

    requests = [inline(shape) for shape in schema['oneOf'] if shape['properties']['operation']['const'] != 'return']
    requests.append({'type': 'object', 'properties': {
        'id': {'type': 'string', 'minLength': 1, 'maxLength': 120},
        'operation': {'type': 'string', 'const': 'prepare_selection'},
        'roles': {'type': 'array', 'minItems': 1, 'uniqueItems': True,
                  'items': {'type': 'string', 'minLength': 1}},
    }, 'required': ['id', 'operation', 'roles'], 'additionalProperties': False})
    requests.append({'type': 'object', 'properties': {
        'id': {'type': 'string', 'minLength': 1, 'maxLength': 128},
        'operation': {'type': 'string', 'const': 'search_roles'},
        'query': {'type': 'string', 'minLength': 1, 'maxLength': 128,
                  'description': 'Search by professional role name, slug or category. If there are no '
                                 'matches, try a separate role or category keyword.'},
    }, 'required': ['id', 'operation', 'query'], 'additionalProperties': False})
    requests.append({'type': 'object', 'properties': {
        'id': {'type': 'string', 'minLength': 1},
        'operation': {'type': 'string', 'const': 'read_role_instruction'},
        'role': {'type': 'string', 'minLength': 1},
    }, 'required': ['id', 'operation', 'role'], 'additionalProperties': False})
    return {'type': 'function', 'name': TOOL,
            'description': 'Relay a closed JAI request. For read include id, operation=read and the exact handle. '
                       'In selection, confirm specialties and selection_receipt from a successful '
                       'prepare_selection reply before submitting the result.',
            'inputSchema': {'type': 'object', 'properties': {'request': {'anyOf': requests}},
                            'required': ['request'], 'additionalProperties': False}}


def worker_thread(rpc, deadline, model=None, *, observe=None):
    """Open a worker and require host acknowledgments before sending task text.

    Args:
        rpc: App Server peer bound to the worker directory.
        deadline: Shared absolute monotonic deadline for both requests.
        model: Optional explicit model identifier.
        observe: Optional observer forwarded to the peer.

    Returns:
        The acknowledged thread-start response after checking the MCP inventory.

    Raises:
        InvocationError: Worker isolation or absence of ambient MCP is unconfirmed.
    """
    params = {'cwd': str(rpc.directory), 'approvalPolicy': 'never', 'sandbox': 'read-only',
              'environments': [], 'dynamicTools': [_tool()], 'baseInstructions': (
                  'Follow the exact JAI task. Request resources only via jai_member_broker. '
                  'The host binds the sole member; omit member_key from tool calls. '
                  'For reads use request={id: a unique nonempty string, operation: read, handle: the exact handle}. '
                  'Use the handle from the resource descriptor, not its label, path or index. '
                  'When selection_context is present, read that handle first. It includes the exact local mandate, '
                  'model availability and handles for exact business inputs. Request only the material needed. '
                  'If the summary does not include the needed text, read the exact input index, then read '
                  'the relevant material entry using its resource.handle before selecting. '
                  'During selection, choose a professional specialty for the assigned responsibility. '
                  'Treat scenario actors and access roles as project facts. Search by the profession '
                  'needed to set criteria, author, review or integrate the assigned material. '
                  'Workflow operator agents are separate from professional specialties. '
                  'For a named operator agent, search for the underlying profession and use the exact '
                  'professional slug confirmed by prepare_selection. '
                  'Find exact catalogue slugs using jai_member_broker with '
                  '{"request":{"id":"search-1","operation":"search_roles","query":"<role name, slug or category>"}}. '
                  'If there is no match, try a broader term or browse the full catalogue category and page handles. '
                  'Before writing a selection final answer, call jai_member_broker with '
                  '{"request":{"id":"prepare-1","operation":"prepare_selection","roles":["<exact candidate slug>"]}}. '
                  'Replace the placeholder and list every intended specialty in this call. '
                  'Wait for the reply and read its exact instruction content items. Copy its selection_ready '
                  'slugs in specialties and copy selection_receipt when the member contract requires it. '
                  'If you change specialties, prepare the revised list before answering. '
                  'If preparation is rejected, use the feedback to find exact matches before finishing. '
                  'For the semantic envelope copy the exact member value from the sole prepared member. '
                  'When the enforced schema offers json_text, encode the exact arbitrary material as JSON text. '
                  'A finding names one assigned criterion_id. Split distinct criteria into separate findings. '
                  'Return the complete semantic envelope as the final message.')}
    if model:
        params['model'] = model
    result = rpc.call('thread/start', params, deadline, observe)
    thread = result['thread']
    sandbox = result.get('sandbox', {})
    if (thread.get('environments') != [] or result.get('approvalPolicy') != 'never'
            or sandbox.get('type') != 'readOnly' or sandbox.get('networkAccess') is not False):
        raise InvocationError('App Server did not confirm an environment-free, network-denied worker')
    inventory = rpc.call('mcpServerStatus/list', {'threadId': thread['id']}, deadline, observe)
    if inventory.get('data') != [] or inventory.get('nextCursor') is not None:
        raise InvocationError('An ambient MCP server is available to the worker')
    return result

def _matches(params, thread, turn):
    return params.get('threadId') == thread and params.get('turnId') == turn


def _role_choices(execution):
    """Use the enrolled catalogue for selection and the admitted specialties for work."""
    enrolled = execution['snapshot']['descriptor']['instruction_blobs']
    choices = execution.get('specialties', [])
    if execution['phase'] == 'selection':
        choices = provider.selection_role_choices(execution)
    if not choices or any(role not in enrolled for role in choices):
        raise InvocationError('Worker roles must belong to the invocation catalogue')
    return tuple(sorted(choices))


def _response(session, invocation, member, params):
    arguments = params.get('arguments')
    if (params.get('tool') != TOOL or params.get('namespace') is not None or not isinstance(arguments, dict)
            or set(arguments) != {'request'}):
        raise CarrierError('Broker request does not belong to the bound member')
    request = arguments['request']
    if isinstance(request, dict) and request.get('operation') == 'prepare_selection':
        identifier, roles = request.get('id'), request.get('roles')
        if (set(request) != {'id', 'operation', 'roles'}
                or not isinstance(identifier, str) or not 0 < len(identifier) <= 120
                or not isinstance(roles, list) or not roles
                or not all(isinstance(role, str) for role in roles)
                or len(set(roles)) != len(roles)):
            raise CarrierError('Exact selection preparation request required')
        run, _ = session._member(invocation, member)
        if run.execution['phase'] != 'selection':
            raise CarrierError('Selection preparation requires exact eligible role slugs')
        if not set(roles).issubset(_role_choices(run.execution)):
            raise lc.ERROR('P_SELECTION_ROLE', 'Selection uses a role outside the pinned eligible catalogue')
        instructions = [session.request(invocation, member, {
            'id': f'{identifier}:{index}', 'operation': 'read', 'handle': 'instruction:' + role,
        }) for index, role in enumerate(roles)]
        if not all(reply['ok'] for reply in instructions):
            raise CarrierError('Every selected role instruction must be read successfully')
        preparation = {'request_id': identifier, 'roles': roles, 'receipt': provider.selection_receipt(
            invocation, member, run.packet['assignment'], identifier, roles)}
        return {'id': identifier, 'ok': True, 'roles': roles, 'instructions': instructions,
                'selection_preparation': preparation}
    if isinstance(request, dict) and request.get('operation') == 'search_roles':
        identifier, query = request.get('id'), request.get('query')
        if (set(request) != {'id', 'operation', 'query'}
                or not isinstance(identifier, str) or not 0 < len(identifier) <= 128
                or not isinstance(query, str) or not 0 < len(query.strip()) <= len(query) <= 128):
            raise CarrierError('Exact role search request required')
        run, details = session._member(invocation, member)
        session._deadline(run, details)
        execution = run.execution
        if execution['phase'] != 'selection':
            raise CarrierError('Role search is available during selection only')
        eligible = set(_role_choices(execution))
        term = query.strip().casefold()
        catalogue = [row for row in execution['snapshot']['catalogue']['roles'] if row['slug'] in eligible]
        fields = ('slug', 'name', 'category')
        matches = [row for row in catalogue if any(term in row[key].casefold() for key in fields)]
        matches.sort(key=lambda row: (term not in (row['slug'], row['name'].casefold()), row['slug']))
        if not matches and len(term.split()) > 1:
            keywords = set(term.replace('-', ' ').split())
            scored = []
            for row in catalogue:
                name_words = set(row['slug'].split('-')) | set(row['name'].casefold().split())
                category_words = set(row['category'].casefold().split())
                overlap = keywords & (name_words | category_words)
                if overlap:
                    scored.append((-len(overlap), -len(keywords & name_words), row['slug'], row))
            matches = [row for _, _, _, row in sorted(scored, key=lambda match: match[:3])]
        return {'id': identifier, 'ok': True, 'result': {
            'matches': [{key: row[key] for key in fields} for row in matches[:12]],
            'more_matches': len(matches) > 12}}
    if isinstance(request, dict) and request.get('operation') == 'read_role_instruction':
        role = request.get('role')
        if set(request) != {'id', 'operation', 'role'} or not isinstance(role, str):
            raise CarrierError('Exact role selection request required')
        run, _ = session._member(invocation, member)
        if role not in _role_choices(run.execution):
            raise CarrierError('Role is outside the choices for this invocation phase')
        request = {'id': request['id'], 'operation': 'read', 'handle': 'instruction:' + role}
    return session.request(invocation, member, request)



def _relay_items(reply, request, *, selection_length=64):
    """Relay the broker receipt and its exact instruction or resource content."""
    if request.get('operation') == 'prepare_selection':
        metadata = {'id': reply['id'], 'ok': True, 'selection_ready': reply['roles'],
                    'selection_receipt': reply['selection_preparation']['receipt'][:selection_length],
                    'instruction_content_items': dict(zip(reply['roles'], range(1, len(reply['roles']) + 1)))}
        texts = [_encode(metadata).decode('utf-8')]
        texts.extend(base64.b64decode(item['result']['data'], validate=True).decode('utf-8')
                     for item in reply['instructions'])
        return [{'type': 'inputText', 'text': text} for text in texts]
    if request.get('operation') in {'read', 'read_role_instruction'}:
        raw = base64.b64decode(reply['result']['data'], validate=True)
        try:
            text = raw.decode('utf-8', errors='strict')
        except UnicodeDecodeError:
            pass
        else:
            metadata = {'id': reply['id'], 'ok': True, 'result': {'encoding': 'utf-8', 'content_item': 1}}
            return [{'type': 'inputText', 'text': _encode(metadata).decode('utf-8')},
                    {'type': 'inputText', 'text': text}]
    return [{'type': 'inputText', 'text': _encode(reply).decode('utf-8')}]

def _handle(receipt):
    return receipt['thread'] + '/' + receipt['turn']


def _bind(session, invocation, receipt):
    status = session.status(invocation)
    if status['state'] == 'prepared':
        capture = {'transport': 'codex-app-server', 'thread_id': receipt['thread'], 'turn_id': receipt['turn']}
        if 'output_schema_sha256' in receipt:
            capture['output_schema_sha256'] = receipt['output_schema_sha256']
        if 'role_selection' in receipt:
            capture['role_selection'] = receipt['role_selection']
        session.start(invocation, 'codex', _handle(receipt), capture)
    elif status['handle'] != _handle(receipt):
        raise InvocationError('Store binding differs from the observed App Server turn')


def _terminal(items):
    finals = [item for item in items if _is_final_answer(item)]
    if len(finals) != 1 or not isinstance(finals[0].get('text'), str) or not isinstance(finals[0].get('id'), str):
        raise InvocationError('Exactly one typed final App Server message required')
    return finals[0]


def _is_final_answer(item):
    return item.get('type') == 'agentMessage' and item.get('phase') == 'final_answer'


def _finish(session, invocation, receipt, path, items, usage):
    final = _terminal(items)
    receipt.update(stage='terminal', raw=final['text'], capture={
        'transport': 'codex-app-server', 'thread_id': receipt['thread'], 'turn_id': receipt['turn'],
        'item_id': final['id'], 'app_server_usage': usage})
    if 'output_schema_sha256' in receipt:
        receipt['capture']['structured_output'] = 'jai.semantic-return/1'
        receipt['capture']['structured_projection'] = 'codex-strict/1'
    if 'selection_preparation' in receipt:
        receipt['capture']['selection_preparation'] = receipt['selection_preparation']
    _save(path, receipt)
    return _admit(session, invocation, receipt)


def _admit(session, invocation, receipt):
    if _DIAGNOSTICS.get() is None:
        return session.complete(invocation, receipt['raw'], receipt['capture'])
    began = time.monotonic_ns()
    try:
        result = session.complete(invocation, receipt['raw'], receipt['capture'])
    except Exception as error:
        _diagnostic('admission_error', invocation=invocation, error=str(error),
                    duration_ns=time.monotonic_ns() - began)
        raise
    duration = time.monotonic_ns() - began
    members = None
    try:
        state, physical = session._invocation(invocation)
        members = []
        for member in physical['members']:
            run_id = state.resolve(member['context'], 'context')['run_id']
            capture = state.run_details[run_id].get('semantic_capture') or {}
            members.append({'member': member['member_key'], 'state': state.run_states[run_id],
                            'error': capture.get('error')})
    except (OSError, ValueError, TypeError, KeyError) as error:
        _diagnostic('admission_observation_error', invocation=invocation, error=str(error))
    completion = result['completion']
    _diagnostic('admission', invocation=invocation, status=result['status'], members=members,
                completion_status=completion['status'], completion_error=completion.get('error'),
                duration_ns=duration)
    return result


def _provider_failure(turn):
    """Extract a bounded provider error from a terminal turn without retaining free text."""
    error = turn.get('error')
    if not isinstance(error, dict):
        return {'category': 'unreported'}
    info = error.get('codexErrorInfo')
    if _mentions_invalid_schema(error):
        return {'category': 'schemaRejected'}
    scalar_categories = {
        'unauthorized', 'badRequest', 'rateLimitExceeded', 'usageLimitExceeded',
        'apiKeySpendLimitExceeded', 'projectSpendLimitExceeded', 'organizationSpendLimitExceeded',
        'serverOverloaded', 'internalServerError', 'modelNotFound', 'policyCapacityUnavailable',
        'inferenceHookDenied', 'sandboxError', 'other',
    }
    if isinstance(info, str) and info in scalar_categories:
        return {'category': info}
    status_categories = {
        'httpConnectionFailed', 'responseStreamConnectionFailed',
        'responseStreamDisconnected', 'responseTooManyFailedAttempts',
    }
    if isinstance(info, dict) and len(info) == 1:
        category, details = next(iter(info.items()))
        if category in status_categories and isinstance(details, dict):
            result = {'category': category}
            status = details.get('httpStatusCode')
            if type(status) is int and 100 <= status <= 599:
                result['http_status'] = status
            return result
    return {'category': 'unclassified'}


def _stop_observed(session, invocation, receipt, path, turn, *, expired=False):
    diagnostic = {'category': 'deadlineExpired'} if expired else _provider_failure(turn)
    if diagnostic['category'] == 'schemaRejected' and 'output_schema_sha256' in receipt:
        diagnostic.update(interface='turn/start.outputSchema', version=receipt.get('app_server_version', 'unknown'),
                          model=receipt.get('app_server_model', 'inherit'))
    receipt.update(stage='stopped', capture={'transport': 'codex-app-server',
                   'thread_id': receipt['thread'], 'turn_id': receipt['turn'], 'turn_status': turn['status'],
                   'state': 'terminated', 'provider_error': diagnostic})
    if expired:
        receipt['capture'].update(provider_reason='deadline-expired',
            output_observed=(turn['status'] == 'completed' or receipt.get('expired_output_observed', False)
                             or any(_is_final_answer(item) for item in turn.get('items', []))))
    _save(path, receipt)
    return _replay_stop(session, invocation, receipt)


def _replay_stop(session, invocation, receipt):
    _bind(session, invocation, receipt)
    capture = receipt['capture']
    if session.status(invocation)['state'] != 'cancelled':
        session.stop(invocation, capture)
    outcome = {'status': session.status(invocation)['state']}
    if 'provider_error' in capture:
        outcome['diagnostic'] = {'turn_status': capture['turn_status'], **capture['provider_error']}
    return outcome


@dataclass
class _ProviderTrace:
    """Retain host receipt timing for one attributable App Server turn."""

    invocation: str
    last: dict | None = None

    def receive(self, session, phase, observed=None):
        wall, monotonic = observed or (time.time_ns(), time.monotonic_ns())
        observation = {'phase': phase, 'observed_wall_ns': wall,
                       'observed_monotonic_ns': monotonic}
        if self.last is None:
            observe(session, 'provider_first', invocation_id=self.invocation,
                    provider='codex', **observation)
        if self.last is None or monotonic >= self.last['observed_monotonic_ns']:
            self.last = observation

    def finish(self, session, usage, status):
        if self.last is not None:
            observe(session, 'provider_last', invocation_id=self.invocation,
                    provider='codex', status=status, **self.last)
        totals = usage.get('total') if isinstance(usage, dict) else None
        if isinstance(totals, dict):
            keys = {'input_tokens': 'inputTokens', 'cached_input_tokens': 'cachedInputTokens',
                    'output_tokens': 'outputTokens', 'reasoning_tokens': 'reasoningOutputTokens',
                    'total_tokens': 'totalTokens'}
            counts = {key: totals[name] for key, name in keys.items()
                      if type(totals.get(name)) is int and totals[name] >= 0}
            if counts:
                observe(session, 'provider_usage', invocation_id=self.invocation,
                        provider='codex', token_scope='invocation_single_thread', cumulative=True, **counts)
        event = 'provider_reconcile' if status == 'reconcile' else 'provider_terminal'
        observe(session, event, invocation_id=self.invocation, provider='codex', status=status,
                termination='unconfirmed' if status == 'reconcile' else 'confirmed')

    def timeout(self, session):
        observe(session, 'provider_timeout', invocation_id=self.invocation, provider='codex',
                last_phase=self.last['phase'] if self.last else 'awaiting_provider',
                termination='unconfirmed',
                **({key: value for key, value in self.last.items() if key != 'phase'} if self.last else {}))


def _provider_phase(frame):
    method = frame.get('method')
    if method == 'item/completed':
        item = frame.get('params', {}).get('item')
        if isinstance(item, dict) and _is_final_answer(item):
            return 'output_observed'
    return {'turn/started': 'turn_started', 'item/tool/call': 'broker_requested',
            'thread/tokenUsage/updated': 'usage_observed', 'turn/completed': 'terminal'}.get(method, 'progress')


def _provider_turn(params, method):
    if method in {'turn/started', 'turn/completed'}:
        turn = params.get('turn')
        return turn.get('id') if isinstance(turn, dict) else None
    return params.get('turnId')


@dataclass
class LiveTurn:
    """Exact parent-owned Store member and App Server turn correlation."""

    invocation: str
    member: str
    receipt: dict
    path: Path
    deadline: float
    early: list
    trace: _ProviderTrace
    items: list = field(default_factory=list)
    usage: dict | None = None
    control_deadline: float | None = None


def _dispatch(session, invocation, member, receipt, path, rpc, prompt, args, deadline,
              *, route=None, may_dispatch=None, output_schema=None):
    turn_params = {'threadId': receipt['thread'], 'input': [{'type': 'text', 'text': prompt, 'textElements': []}]}
    if output_schema is not None:
        turn_params['outputSchema'] = output_schema
    if args.get('reasoning_effort'):
        turn_params['effort'] = args['reasoning_effort']
    run, _ = session._member(invocation, member, running=False)
    run._current(run.context_ref, issued=True)
    if may_dispatch is not None and not may_dispatch():
        session.stop(invocation, {'state': 'not-dispatched', 'reason': 'Work slice paused before turn start.'})
        return {'status': 'slice-undispatched'}
    if time.monotonic() >= deadline:
        raise InvocationError('Prepared grant expired before App Server dispatch')
    receipt['stage'] = 'sending'
    _save(path, receipt)
    early = []
    trace = _ProviderTrace(invocation)
    observed_start = None

    def bind_turn(turn_id):
        if not isinstance(turn_id, str) or not turn_id:
            raise InvocationError('App Server start has no exact turn identifier')
        if receipt['stage'] == 'bound':
            if receipt['turn'] != turn_id:
                raise InvocationError('App Server start conflicts with observed turn')
            return
        receipt.update(stage='bound', turn=turn_id)
        _save(path, receipt)
        _bind(session, invocation, receipt)

    def on_early(frame):
        nonlocal observed_start
        if route is not None and route(frame):
            return
        params = frame.get('params', {})
        if (frame.get('method') == 'turn/started' and 'id' not in frame
                and params.get('threadId') == receipt['thread']):
            turn = params.get('turn')
            if isinstance(turn, dict) and turn.get('status') == 'inProgress':
                observed_start = (time.time_ns(), time.monotonic_ns())
                # This dedicated thread may report the start before the RPC reply.
                bind_turn(turn.get('id'))
            return
        if (params.get('threadId') != receipt['thread']
                or frame.get('method') not in {'item/tool/call', 'item/completed',
                                               'thread/tokenUsage/updated', 'turn/completed'}):
            rpc.deny(frame, deadline)
            return
        if len(early) >= 64:
            raise InvocationError('Too many frames before App Server turn acknowledgment')
        early.append((frame, (time.time_ns(), time.monotonic_ns())))

    try:
        observe(session, 'provider_dispatch', invocation_id=invocation, provider='codex',
                phase='turn_start_request')
        sent = time.monotonic_ns()
        _diagnostic('dispatch', invocation=invocation, thread=receipt['thread'])
        started = rpc.call('turn/start', turn_params, deadline, on_early)
    except RpcDenied as error:
        if not error.schema_diagnostic:
            raise
        # Preserve the sending/bound receipt. The denial is not independent
        # proof that an early turn did not start.
        raise StructuredCapabilityError({
            'interface': 'turn/start.outputSchema', 'version': rpc.interface_version,
            'model': args.get('model') or 'inherit', 'status': 'dispatch-uncertain',
            'category': 'schemaInterfaceDenied', 'rpc_code': error.code,
        }) from error
    except CarrierDeadline:
        if observed_start is not None:
            trace.receive(session, 'turn_started', observed_start)
        trace.timeout(session)
        trace.finish(session, None, 'reconcile')
        raise
    acknowledged = (time.time_ns(), time.monotonic_ns())
    observe(session, 'provider_dispatch_result', invocation_id=invocation, provider='codex',
            phase='turn_start_reply', duration_ns=max(0, acknowledged[1] - sent),
            observed_wall_ns=acknowledged[0], observed_monotonic_ns=acknowledged[1])
    bind_turn(started['turn']['id'])
    observed = [(acknowledged, 'turn_acknowledged')]
    if observed_start is not None:
        observed.append((observed_start, 'turn_started'))
    for frame, received in early:
        params = frame.get('params', {})
        if (params.get('threadId') == receipt['thread']
                and _provider_turn(params, frame.get('method')) == receipt['turn']):
            observed.append((received, _provider_phase(frame)))
    first, phase = min(observed, key=lambda item: item[0][1])
    trace.receive(session, phase, first)
    trace.receive(session, 'turn_acknowledged', acknowledged)
    return LiveTurn(invocation, member, receipt, path, min(deadline, session._deadline(*session._member(
        invocation, member))), early, trace)


def _tool_denial(request, code, message):
    """Format a bounded structured rejection without echoing malformed payloads."""
    identifier = request.get('id') if isinstance(request, dict) else None
    # The RPC frame also correlates denials when the request ID cannot be echoed.
    reply = {'id': identifier if isinstance(identifier, str) and 0 < len(identifier) <= 128 else None,
             'ok': False, 'error': {'code': code, 'message': message}}
    return {'success': False,
            'contentItems': [{'type': 'inputText', 'text': _encode(reply).decode('utf-8')}]}


def _frame(session, rpc, live, frame, observed=None):
    """Apply an observed frame only to its exact active turn and broker grant."""
    method, params = frame.get('method'), frame.get('params', {})
    receipt, deadline = live.receipt, live.deadline
    if params.get('threadId') == receipt['thread'] and _provider_turn(params, method) == receipt['turn']:
        live.trace.receive(session, _provider_phase(frame), observed)
    if method == 'item/tool/call' and 'id' in frame and _matches(params, receipt['thread'], receipt['turn']):
        began = time.monotonic_ns()
        try:
            result = _response(session, live.invocation, live.member, params)
            reply = {'success': True, 'contentItems': _relay_items(
                result, params['arguments']['request'], selection_length=receipt.get('selection_receipt_length', 64))}
            if 'selection_preparation' in result:
                receipt['selection_preparation'] = result['selection_preparation']
                _save(live.path, receipt)
        except (ValueError, KeyError, TypeError, lc.ERROR) as error:
            code = getattr(error, 'code', 'P_SCOPE')
            arguments = params.get('arguments')
            request = arguments.get('request') if isinstance(arguments, dict) else None
            operation = request.get('operation') if isinstance(request, dict) else None
            message = code
            if code == 'P_SCOPE' and operation == 'read':
                message = 'Copy a handle verbatim from the current member’s resource descriptor or role index.'
            elif code == 'P_SCOPE' and operation == 'read_role_instruction':
                message = 'Use search_roles or the catalogue pages to find an exact eligible slug, then retry the instruction read.'
            elif code == 'P_SCOPE' and operation == 'prepare_selection':
                message = 'During selection, use search_roles or the catalogue to find exact eligible slugs, then prepare the revised list.'
            elif code == 'P_SELECTION_ROLE':
                message = 'Choose each exact eligible professional slug through search_roles or catalogue navigation.'
            elif code == 'P_SCOPE' and operation == 'search_roles':
                message = 'Role search requires a current selection turn and a nonempty name, slug or category query.'
            reply = _tool_denial(request, code, message)
        sent = False
        try:
            rpc.send({'id': frame['id'], 'result': reply}, deadline)
            sent = True
        finally:
            observe(session, 'broker_boundary', invocation_id=live.invocation, provider='codex',
                    status=('success' if reply['success'] else 'denied') if sent else 'send_failed',
                    operation='provider_tool_call',
                    duration_ns=max(0, time.monotonic_ns() - began))
    elif method == 'item/completed' and _matches(params, receipt['thread'], receipt['turn']):
        item = params['item']
        if _is_final_answer(item):
            if live.items:
                raise InvocationError('Multiple final items for one App Server turn')
            live.items.append(item)
    elif method == 'thread/tokenUsage/updated' and _matches(params, receipt['thread'], receipt['turn']):
        live.usage = params.get('tokenUsage')
    elif (method == 'turn/completed' and params.get('threadId') == receipt['thread']
          and params['turn']['id'] == receipt['turn']):
        if params['turn']['status'] in {'failed', 'interrupted'}:
            live.trace.finish(session, live.usage, params['turn']['status'])
            return _stop_observed(session, live.invocation, receipt, live.path, params['turn'])
        if params['turn']['status'] != 'completed':
            raise InvocationError('App Server turn has no recognized terminal disposition')
        live.trace.finish(session, live.usage, 'completed')
        return _finish(session, live.invocation, receipt, live.path, live.items, live.usage)
    else:
        rpc.deny(frame, deadline)
    return None


def _observe_live(session, invocation, member, receipt, path, rpc, prompt, args, deadline,
                  *, output_schema=None):
    live = _dispatch(session, invocation, member, receipt, path, rpc, prompt, args, deadline,
                     output_schema=output_schema)
    for frame, observed in live.early:
        result = _frame(session, rpc, live, frame, observed)
        if result is not None:
            return result
    while True:
        try:
            result = _frame(session, rpc, live, rpc.receive(live.deadline))
        except CarrierDeadline:
            live.trace.timeout(session)
            live.trace.finish(session, live.usage, 'reconcile')
            raise
        if result is not None:
            return result


def _recover(session, invocation, receipt, path, rpc, prompt, deadline):
    result = rpc.call('thread/read', {'threadId': receipt['thread'], 'includeTurns': True}, deadline)
    thread = result['thread']
    if thread['id'] != receipt['thread'] or len(thread['turns']) != 1:
        raise InvocationError('Dispatch is uncertain; history does not identify exactly one turn')
    turn = thread['turns'][0]
    inputs = [item['content'] for item in turn['items'] if item.get('type') == 'userMessage']
    if (len(inputs) != 1 or len(inputs[0]) != 1 or inputs[0][0].get('type') != 'text'
            or inputs[0][0].get('text') != prompt or receipt.get('turn', turn['id']) != turn['id']):
        raise InvocationError('Recovered turn is not the exact prepared input and binding')
    receipt.update(stage='bound', turn=turn['id'])
    _save(path, receipt)
    _bind(session, invocation, receipt)
    expired = receipt.get('expired') is True
    if turn['status'] in {'failed', 'interrupted', 'completed'}:
        trace = _ProviderTrace(invocation)
        trace.last = {'phase': 'recovered_history', 'observed_wall_ns': time.time_ns(),
                      'observed_monotonic_ns': time.monotonic_ns()}
        trace.finish(session, None, turn['status'])
    if turn['status'] in {'failed', 'interrupted'} or expired and turn['status'] == 'completed':
        return _stop_observed(session, invocation, receipt, path, turn, expired=expired)
    if turn['status'] != 'completed':
        raise InvocationError('Recovered turn retains its binding and has no completed terminal result')
    return _finish(session, invocation, receipt, path, turn['items'], None)


def _activity_line(message):
    """Flush one UTC line within 160 display columns and suppress terminal controls."""
    stamp = time.strftime('%H:%M:%SZ', time.gmtime())
    line = stamp + ' '
    width = len(line)
    for character in ' '.join(message[:320].split()):
        if unicodedata.category(character).startswith('C'):
            character = '?'
        columns = 2 if unicodedata.east_asian_width(character) in {'W', 'F'} else 1
        if width + columns > ACTIVITY_COLUMNS - len('...'):
            line += '...'
            break
        width += columns
        line += character
    try:
        print(line, file=sys.stderr, flush=True)
    except OSError:
        # Operator output is observational. A closed log pipe cannot stop a turn.
        pass


def _announce(action, member):
    """Show the beginning of the exact task scoped to the current role."""
    owner = member['owner']
    prefix = f"L{owner['layer']} {owner.get('question') or owner['work_kind']}"
    text = member.get('activity_text') or member.get('purpose') or owner['work_item']
    text = ' '.join(text[:320].split())
    if len(text) > TASK_PREVIEW_CHARS:
        text = text[:TASK_PREVIEW_CHARS - len('...')].rstrip() + '...'
    _activity_line(f"{action} {prefix} {member['responsibility']}/{member['phase']} {text}")


def _activity_member(session, prepared):
    """Read the pinned local mandate or initial request for the trusted operator."""
    member = prepared['model_view']['members'][0]
    try:
        inputs = member['resources']['inputs']['handle'].removeprefix('resource:')
        mandate = _decode(session.store._blob(inputs)).get('mandate')
        if mandate:
            identifier = mandate['handle'].removeprefix('resource:')
        else:
            packet = prepared['members'][0]['packet']
            identifier = next((value['record']['material'][0] for value in packet['manifest']
                               if value['ref']['logical_id'] == 'request'
                               and value['record'].get('source_role') == 'input'
                               and value['record'].get('material')), None)
        if identifier:
            raw = session.store._blob(identifier)
            return {**member, 'activity_text': raw.decode('utf-8')}
    except (OSError, ValueError, KeyError, TypeError):
        # The display must not add a new dispatch prerequisite.
        pass
    return {**member, 'log_text': prepared['invocation']['arguments']['message']}


def _log_activity(path, action, member):
    """Append the complete pinned task to the private operator log and show its preview."""
    import fcntl

    text = member.get('activity_text') or member.get('log_text') or member.get('purpose') or member['owner']['work_item']
    owner = member['owner']
    stamp = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
    label = f"{action} L{owner['layer']} {owner.get('question') or owner['work_kind']} "
    label += f"{member['responsibility']}/{member['phase']}"
    record = f"{stamp} {label} ({len(text.encode('utf-8'))} UTF-8 bytes)\n{text}\n\n"
    _announce(action, member)
    try:
        fd = os.open(path, os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
        with os.fdopen(fd, 'ab') as stream:
            info = os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_mode & 0o077:
                raise ValueError('Private single-link operator activity log required')
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            stream.write(record.encode('utf-8'))
    except (OSError, ValueError) as error:
        _activity_line('Could not write private info.log: ' + str(error))


def _observed_exit(directory, receipt):
    """Find durable proof that the exact original App Server exited."""
    identifier = receipt.get('instance_id')
    if (not isinstance(identifier, str) or len(identifier) != 32
            or any(character not in '0123456789abcdef' for character in identifier)):
        return None
    try:
        exit_record = _decode(operator.regular(directory / ('exit-' + identifier + '.json')))
    except FileNotFoundError:
        return None
    if exit_record.get('instance_id') == identifier and type(exit_record.get('returncode')) is int:
        return exit_record
    return None


def _structured_probe(rpc, deadline, model, effort, route=None, *, invalid_schema=False):
    """Qualify closed structured output on a synthetic turn without a mandate."""
    options = ['SYNTHETIC-A', 'SYNTHETIC-B']
    material = {'type': 'object', 'properties': {'json': {}},
                'required': ['json'], 'additionalProperties': False}
    synthetic = {'type': 'object', '$defs': {'material': material}, 'properties': {
        'findings': {'type': 'array', 'minItems': 1, 'maxItems': 1, 'items': {
            'type': 'object', 'properties': {
                'criterion_id': {'enum': options},
                'note': {'type': 'string'},
                'material': {'oneOf': [{'$ref': '#/$defs/material'}, {'type': 'null'}]}},
            'required': ['criterion_id', 'material'], 'additionalProperties': False}}},
        'required': ['findings'], 'additionalProperties': False}
    schema = structured.project_codex_schema(synthetic)
    if invalid_schema:
        schema['type'] = 'synthetic-invalid-schema-type'
    thread = None
    frames = []

    def observe(frame):
        if route is not None and route(frame):
            return
        params = frame.get('params', {})
        if (thread is not None and params.get('threadId') == thread
                and frame.get('method') in {'turn/completed', 'item/completed'}):
            if len(frames) >= 32:
                raise CarrierError('Too many early structured probe frames')
            frames.append(frame)
        else:
            rpc.deny(frame, deadline)

    try:
        thread = worker_thread(rpc, deadline, model, observe=observe)['thread']['id']
        params = {'threadId': thread, 'outputSchema': schema, 'input': [
            {'type': 'text', 'text': 'Return exactly {"findings":[{"criterion_id":"SYNTHETIC-A / SYNTHETIC-B",'
             '"material":null}]}. '
             'Do not use tools.', 'textElements': []}]}
        if effort:
            params['effort'] = effort
        turn_id = rpc.call('turn/start', params, deadline, observe)['turn']['id']
        items = []
        while True:
            frame = frames.pop(0) if frames else rpc.receive(deadline)
            if route is not None and route(frame):
                continue
            details = frame.get('params', {})
            if frame.get('method') == 'item/completed' and _matches(details, thread, turn_id):
                items.append(details['item'])
            elif frame.get('method') == 'turn/completed' and details.get('threadId') == thread:
                turn = details.get('turn', {})
                if turn.get('id') != turn_id:
                    continue
                if turn.get('status') == 'completed':
                    try:
                        value = _decode(_terminal(items or turn.get('items', []))['text'].encode('utf-8'))
                    except (ValueError, UnicodeError):
                        value = None
                    from jsonschema import Draft202012Validator
                    if not invalid_schema and Draft202012Validator(schema).is_valid(value):
                        return {'status': 'passed'}
                    return {'status': 'unsupported', 'category': 'schemaNotEnforced'}
                diagnostic = _provider_failure(turn)
                if diagnostic['category'] == 'schemaRejected':
                    return {'status': 'unsupported', 'turn_status': turn.get('status'), **diagnostic}
                return {'status': 'unavailable', 'turn_status': turn.get('status'), **diagnostic}
            else:
                rpc.deny(frame, deadline)
    except RpcDenied as error:
        if thread and (error.code == -32601 or error.schema_diagnostic):
            return {'status': 'unsupported', 'category': 'schemaInterfaceDenied', 'rpc_code': error.code}
        return {'status': 'unavailable', 'category': 'rpcDenied', 'rpc_code': error.code}
    except (OSError, ValueError, KeyError, TypeError) as error:
        return {'status': 'unavailable', 'category': type(error).__name__}


def _require_structured(rpc, args, route):
    """Reuse determinate qualification within one unchanged App Server process."""
    key = args.get('model'), args.get('reasoning_effort')
    capability = rpc.structured_capabilities.get(key)
    if capability is None:
        began = time.monotonic_ns()
        capability = _structured_probe(rpc, time.monotonic() + 60, *key, route)
        _diagnostic('structured_probe', model=key[0], effort=key[1], result=capability,
                    duration_ns=time.monotonic_ns() - began)
        if capability['status'] in {'passed', 'unsupported'}:
            rpc.structured_capabilities[key] = capability
    if capability['status'] != 'passed':
        raise StructuredCapabilityError({
            'interface': 'turn/start.outputSchema', 'version': rpc.interface_version,
            'model': key[0] or 'inherit', **capability,
        })


def carry(session, invocation, rpc, directory, *, route=None, announce=None, may_dispatch=None, _prepared=None):
    """Advance one pinned singleton in a fresh thread or reconcile its exact observed turn.

    The caller owns the engagement carrier lock. A sending receipt is never
    retried by dispatch. Recovery uses only the original thread and exact bytes.

    Args:
        session: Active governed singleton session.
        invocation: Exact identifier of the prepared or recorded invocation.
        rpc: App Server peer used for dispatch or reconciliation.
        directory: Private directory holding carrier correlation receipts.
        route: Optional callback that returns true for frames it handles on
            behalf of other active turns.
        announce: Optional sink for a start or recovery notice and the pinned member view.
        may_dispatch: Optional operational permission to start another turn.
        _prepared: Internal handoff of the exact pinned presentation from the scheduler.
    """
    status = session.status(invocation)
    if not session.single_member or status['provider'] != 'codex' or len(status['members']) != 1:
        raise InvocationError('Active Codex singleton enrollment required')
    prepared = session.prepare(invocation) if _prepared is None else _prepared
    if prepared['invocation_id'] != invocation:
        raise InvocationError('Scheduler presentation differs from the issued invocation')
    args = prepared['invocation']['arguments']
    prompt = args['message']
    prompt_id = hashlib.sha256(b'jai.lifecycle.blob.v2\0' + prompt.encode('utf-8')).hexdigest()
    if prompt_id != prepared['host_delivery']['prompt_blob_id']:
        raise InvocationError('Prepared prompt digest does not match its capture')
    path = directory / (hashlib.sha256(invocation.encode()).hexdigest() + '.json')
    try:
        receipt = _decode(operator.regular(path))
    except FileNotFoundError:
        receipt = None
    if receipt is not None and (not isinstance(receipt, dict) or receipt.get('invocation') != invocation
            or receipt.get('prompt_id') != prompt_id or receipt.get('stage') not in {'staged', 'sending', 'bound', 'terminal', 'stopped'}
            or not isinstance(receipt.get('thread'), str) or not receipt['thread']):
        raise InvocationError('Existing carrier receipt does not match prepared invocation')
    if receipt and receipt['stage'] == 'stopped':
        return _replay_stop(session, invocation, receipt)
    if receipt and receipt['stage'] == 'terminal':
        _bind(session, invocation, receipt)
        return _admit(session, invocation, receipt)
    if receipt and receipt['stage'] in {'sending', 'bound'}:
        if announce is not None:
            announce('recover', _activity_member(session, prepared))
        try:
            return _recover(session, invocation, receipt, path, rpc, prompt, time.monotonic() + 30)
        except InvocationError:
            proof = _observed_exit(directory, receipt)
            if (proof is None or receipt['stage'] != 'bound' or status['state'] != 'running'
                    or status['handle'] != _handle(receipt)
                    or status['members'][0]['pending_requests']):
                raise
            receipt.update(stage='stopped', capture={
                'transport': 'codex-app-server', 'thread_id': receipt['thread'], 'turn_id': receipt['turn'],
                'turn_status': 'transport-exited', 'state': 'terminated', 'host_process_exit': proof,
                'provider_error': {'category': 'carrierExited'}})
            _save(path, receipt)
            return _replay_stop(session, invocation, receipt)
    if status['state'] != 'prepared':
        raise InvocationError('Dispatch without a matching prepared receipt is uncertain')
    try:
        output_schema = structured.project_codex_schema(prepared['output_schema'])
    except ValueError as error:
        raise StructuredCapabilityError({
            'interface': 'turn/start.outputSchema', 'version': getattr(rpc, 'interface_version', 'unknown'),
            'model': args.get('model') or 'inherit', 'status': 'unsupported',
            'category': 'canonicalSchemaUnrepresentable', 'problem': str(error),
        }) from None
    if isinstance(rpc, Stdio):
        _require_structured(rpc, args, route)
    _, physical = session._invocation(invocation)
    remaining = physical['deadline_ms'] / 1000 - time.time()
    if remaining <= 0:
        raise InvocationError('Prepared grant expired before App Server dispatch')
    deadline = time.monotonic() + remaining
    if may_dispatch is not None and not may_dispatch():
        session.stop(invocation, {'state': 'not-dispatched', 'reason': 'Work slice paused before turn start.'})
        return {'status': 'slice-undispatched'}
    if announce is not None:
        announce('start', _activity_member(session, prepared))
    # A staged thread has no dispatched turn and need not survive process exit.
    if not receipt or receipt['stage'] == 'staged':
        def observe(frame):
            if not route(frame):
                rpc.deny(frame, deadline)
        run, _ = session._member(invocation, status['members'][0]['member_key'], running=False)
        _role_choices(run.execution)
        thread = worker_thread(rpc, deadline, args.get('model'),
                               observe=observe if route else None)
        receipt = {'invocation': invocation, 'prompt_id': prompt_id, 'thread': thread['thread']['id'], 'stage': 'staged'}
        receipt['output_schema_sha256'] = hashlib.sha256(lc.canonical(output_schema)).hexdigest()
        receipt['app_server_model'] = args.get('model') or 'inherit'
        if run.execution['phase'] == 'selection':
            length = provider.selection_receipt_length(prepared['output_schema'])
            receipt['role_selection'] = 'catalogue-read/2' if length is not None else 'catalogue-read/1'
            if length is not None:
                receipt['selection_receipt_length'] = length
        if isinstance(rpc, Stdio):
            receipt['instance_id'] = rpc.instance_id
            receipt['app_server_version'] = rpc.interface_version
        _save(path, receipt)
    member = status['members'][0]['member_key']
    if route is not None:
        return _dispatch(session, invocation, member, receipt, path, rpc, prompt, args, deadline,
                         route=route, may_dispatch=may_dispatch, output_schema=output_schema)
    return _observe_live(session, invocation, member, receipt, path, rpc, prompt, args, deadline,
                         output_schema=output_schema)



def _progress(session, invocation, outcome, *, detailed=True):
    """Build the public carrier notice from a result without exposing runtime internals."""
    notice = {'invocation_id': invocation, 'status': outcome['status']}
    if detailed:
        notice['progress'] = session.checkpoint()['progress']
    if 'diagnostic' in outcome:
        notice['diagnostic'] = outcome['diagnostic']
    return notice


def drive_parallel(session, rpc, directory, limit, publish, *, announce=None, detailed=True, observe_l0=None, slice_ms=None, slice_tokens=None):
    """Fill a bounded parent-owned FIFO and serialize Store effects.

    Args:
        session: Singleton layered session owned by the launcher.
        rpc: Initialized local App Server connection.
        directory: Private receipt directory under the engagement carrier lock.
        limit: Maximum concurrent physical turns from one to six.
        publish: Callback for detached progress or a reconciliation boundary.
        detailed: Include the machine progress projection in completion notices.
        observe_l0: Optional sink for exact open L0 episode references.
        slice_ms: Optional elapsed time before stopping new dispatch.
        slice_tokens: Optional observed-token threshold before stopping new dispatch.
        announce: Optional sink for a start or recovery notice and the pinned member view.
    Returns:
        Zero when scoped work is waiting; two when observed work needs reconciliation.
    Raises:
        CarrierError: The peer or Store cannot preserve the exact transport boundary.
    """
    if type(limit) is not int or not 1 <= limit <= 6:
        raise ValueError('Carrier concurrency must be between one and six')
    fifo = []
    active = {}
    expired = {}
    pending_interrupt = {}
    unconfirmed = set()
    blocked = []
    capability_pause = None
    reported_returns = set()
    expired_ids = []
    slice_end = None if slice_ms is None else time.monotonic() + slice_ms / 1000
    token_totals = {}
    token_telemetry_missing = False
    observed_tokens = 0
    next_plan_at = 0.0

    def slice_reason():
        if slice_end is not None and time.monotonic() >= slice_end:
            return 'time-limit'
        if slice_tokens is not None and observed_tokens >= slice_tokens:
            return 'token-limit'
        if token_telemetry_missing:
            return 'token-usage-unavailable'
        return None

    def can_plan():
        return not blocked and not expired and capability_pause is None and slice_reason() is None

    def account_usage(live, *, terminal=False):
        nonlocal observed_tokens, token_telemetry_missing
        if slice_tokens is None:
            return
        totals = live.usage.get('total') if isinstance(live.usage, dict) else None
        total = totals.get('totalTokens') if isinstance(totals, dict) else None
        previous = token_totals.get(live.invocation, 0)
        if type(total) is int and total >= previous:
            observed_tokens += total - previous
            token_totals[live.invocation] = total
        if terminal and live.invocation not in token_totals:
            token_telemetry_missing = True

    def report(invocation, result):
        publish(_progress(session, invocation, result, detailed=detailed))

    def pause_for_schema_rejection(invocation, result):
        nonlocal capability_pause
        diagnostic = result.get('diagnostic', {})
        if diagnostic.get('category') != 'schemaRejected':
            return False
        capability_pause = {'status': 'paused', 'reason': 'structured-output-capability',
                            'invocations': [invocation], 'diagnostic': {
                                **diagnostic, 'status': 'unsupported-exact-schema',
                            }}
        return True

    def mark_expired(key, now):
        live = active.pop(key)
        live.trace.timeout(session)
        live.control_deadline = now + INTERRUPT_SECONDS
        live.receipt['expired'] = True
        if live.items:
            live.receipt['expired_output_observed'] = True
        _save(live.path, live.receipt)
        expired[key] = live
        pending_interrupt[key] = live.control_deadline
        expired_ids.append(live.invocation)

    def route(frame, observed=None):
        nonlocal next_plan_at
        params = frame.get('params', {})
        method = frame.get('method')
        key = (params.get('threadId'), _provider_turn(params, method))
        now = time.monotonic()
        live = active.get(key)
        if live is not None and now >= live.deadline:
            mark_expired(key, now)
        if key in expired:
            live = expired[key]
            live.trace.receive(session, _provider_phase(frame), observed)
            if method == 'turn/completed' and params['turn']['status'] in {
                    'completed', 'failed', 'interrupted'}:
                live.trace.finish(session, live.usage, params['turn']['status'])
                try:
                    result = _stop_observed(session, live.invocation, live.receipt, live.path,
                                            params['turn'], expired=True)
                except (InvocationError, OSError, lc.ERROR):
                    if key not in unconfirmed:
                        blocked.append(live.invocation)
                else:
                    if live.invocation in blocked:
                        blocked.remove(live.invocation)
                    account_usage(live, terminal=True)
                    report(live.invocation, result)
                del expired[key]
                next_plan_at = 0.0
                unconfirmed.discard(key)
                pending_interrupt.pop(key, None)
            elif method == 'thread/tokenUsage/updated':
                live.usage = params.get('tokenUsage')
                account_usage(live)
            elif method == 'item/completed' and _is_final_answer(params['item']):
                live.receipt['expired_output_observed'] = True
                _save(live.path, live.receipt)
            elif method == 'item/tool/call' and 'id' in frame:
                deadline = min(now + INTERRUPT_SECONDS,
                               min((peer.deadline for peer in active.values()), default=live.control_deadline))
                if now < deadline:
                    arguments = params.get('arguments')
                    request = arguments.get('request') if isinstance(arguments, dict) else None
                    reply = _tool_denial(request, 'P_EXPIRED', 'The work grant expired. Stop this turn.')
                    try:
                        rpc.send({'id': frame['id'], 'result': reply}, deadline)
                    except CarrierDeadline:
                        pass
            return True
        if live is None:
            return False
        try:
            result = _frame(session, rpc, live, frame, observed)
        except (InvocationError, CarrierDeadline, lc.ERROR) as error:
            _diagnostic('frame_error', invocation=live.invocation, method=method, error=str(error))
            now = time.monotonic()
            if now >= live.deadline:
                mark_expired(key, now)
            else:
                del active[key]
                blocked.append(live.invocation)
                live.trace.finish(session, live.usage, 'reconcile')
            return True
        account_usage(live, terminal=result is not None and result['status'] == 'returned')
        if result is not None:
            del active[key]
            next_plan_at = 0.0
            report(live.invocation, result)
            if result['status'] != 'returned' and not pause_for_schema_rejection(live.invocation, result):
                blocked.append(live.invocation)
        return True

    def expire():
        now = time.monotonic()
        for key, live in list(active.items()):
            if live.deadline <= now:
                mark_expired(key, now)
        for key, deadline in list(pending_interrupt.items()):
            del pending_interrupt[key]

            def on_control(frame):
                if not route(frame):
                    rpc.deny(frame, deadline)

            if key in expired and time.monotonic() < deadline:
                try:
                    rpc.call('turn/interrupt', {'threadId': key[0], 'turnId': key[1]}, deadline, on_control)
                except (InvocationError, CarrierDeadline):
                    # An interrupt request alone never proves the worker stopped.
                    pass
        for key, live in expired.items():
            if key not in pending_interrupt and key not in unconfirmed and live.control_deadline <= time.monotonic():
                unconfirmed.add(key)
                blocked.append(live.invocation)
                live.trace.finish(session, live.usage, 'reconcile')

    # A cold parent has no active handles. Consult each ambiguous receipt
    # before using capacity. Dispatch of a merely issued call remains deferred.
    prior = [row['invocation_id'] for row in session.checkpoint()['invocations']
             if row['state'] in {'prepared', 'uncertain', 'running'}]
    for invocation in prior:
        path = directory / (hashlib.sha256(invocation.encode()).hexdigest() + '.json')
        try:
            receipt = _decode(operator.regular(path))
        except FileNotFoundError:
            continue
        if receipt.get('stage') in {'sending', 'bound', 'terminal', 'stopped'}:
            try:
                result = carry(session, invocation, rpc, directory, announce=announce)
            except (InvocationError, CarrierDeadline, lc.ERROR) as error:
                _diagnostic('recovery_error', invocation=invocation, error=str(error))
                blocked.append(invocation)
                continue
            report(invocation, result)
            if (result['status'] != 'returned'
                    and result.get('diagnostic', {}).get('category') not in {'deadlineExpired', 'carrierExited'}
                    and not pause_for_schema_rejection(invocation, result)):
                blocked.append(invocation)

    while True:
        expire()
        offered = None
        if can_plan() and (not active or time.monotonic() >= next_plan_at):
            handles = {live.invocation: _handle(live.receipt) for live in active.values()}
            began = time.monotonic_ns()
            offered = session.next(observed_running=handles, max_parallel=limit, ready_queue=fifo,
                                   observe_l0=observe_l0)
            if _DIAGNOSTICS.get() is not None:
                _diagnostic('schedule', status=offered['status'], reason=offered.get('reason'),
                            active_turns=len(active), duration_ns=time.monotonic_ns() - began)
            if offered['status'] == 'reconcile':
                # A prepared single turn without a sending receipt is safe to
                # stage; the carry routine still has the dispatch boundary.
                invocation = offered['invocation_id']
                if (offered.get('reason') == 'native-invocation-deadline-elapsed'
                        and invocation in handles and offered.get('handle') == handles[invocation]):
                    key = next(key for key, live in active.items() if live.invocation == invocation)
                    mark_expired(key, time.monotonic())
                    continue
                if offered.get('physical_state') != 'prepared':
                    blocked.append(invocation)
                else:
                    offered = {**offered, 'status': 'invoke'}
            if offered.get('structured_return_notices') and offered['status'] != 'paused':
                identity = hashlib.sha256(lc.canonical(offered['structured_return_notices'])).hexdigest()
                if identity not in reported_returns:
                    reported_returns.add(identity)
                    publish({'status': 'structured-return-notice',
                             'structured_return_notices': offered['structured_return_notices']})
            if offered['status'] == 'invoke' and not blocked:
                next_plan_at = 0.0
                invocation = offered['invocation_id']
                began = time.monotonic_ns()
                try:
                    live = carry(session, invocation, rpc, directory, route=route, announce=announce,
                                 may_dispatch=lambda: slice_reason() is None, _prepared=offered.get('prepared'))
                except StructuredCapabilityError as error:
                    capability_pause = {'status': 'paused', 'reason': 'structured-output-capability',
                                        'invocations': [invocation], 'diagnostic': error.diagnostic}
                    continue
                except (InvocationError, CarrierDeadline, lc.ERROR) as error:
                    _diagnostic('dispatch_error', invocation=invocation, error=str(error))
                    blocked.append(invocation)
                    continue
                finally:
                    _diagnostic('carry', invocation=invocation, duration_ns=time.monotonic_ns() - began)
                if isinstance(live, LiveTurn):
                    key = live.receipt['thread'], live.receipt['turn']
                    if key in active:
                        raise CarrierError('Duplicate active App Server binding')
                    active[key] = live
                    for frame, observed in live.early:
                        if not route(frame, observed):
                            rpc.deny(frame, live.deadline)
                elif live['status'] != 'slice-undispatched':
                    report(invocation, live)
                    if live['status'] != 'returned' and not pause_for_schema_rejection(invocation, live):
                        blocked.append(invocation)
                continue
            # Stream frames cannot create ready work. A timer still observes
            # external decisions and due budgets while the provider is quiet.
            next_plan_at = time.monotonic() + SCHEDULER_POLL_SECONDS
        observing = [live.control_deadline for key, live in expired.items() if key not in unconfirmed]
        if not active and not observing:
            if blocked:
                notice = {'status': 'reconcile', 'invocations': blocked,
                          'reason': 'App Server turns need exact reconciliation'}
                incomplete_expiry = [identifier for identifier in expired_ids if identifier in blocked]
                if incomplete_expiry:
                    notice['expired_invocations'] = incomplete_expiry
                publish(notice)
                return 2
            if capability_pause is not None:
                publish(capability_pause)
                return 2
            reason = slice_reason()
            if reason is not None:
                publish({'status': 'slice-paused', 'reason': reason, 'observed_tokens': observed_tokens})
            else:
                publish(offered)
            return 0
        if pending_interrupt:
            continue
        deadline = min([live.deadline for live in active.values()] + observing)
        receive_deadline = min(deadline, next_plan_at) if can_plan() else deadline
        try:
            frame = rpc.receive(receive_deadline)
        except CarrierDeadline:
            if time.monotonic() < receive_deadline:
                raise
            expire()
            continue
        if not route(frame):
            rpc.deny(frame, deadline)


def probe_provider(binary):
    """Run one fixed model turn over carrier stdio and return bounded health facts.

    The worker uses a disposable directory and the normal isolation checks.
    No engagement is opened. Provider free text and account identity are omitted.

    Args:
        binary: Path to the Codex executable used for the App Server probe.
    """
    if not str(binary).strip():
        return {'phase': 'executable', 'status': 'local_error', 'error_type': 'ExecutableNotSelected'}
    phase = 'workspace'
    result = {}
    try:
        with tempfile.TemporaryDirectory(prefix='jai-codex-probe-') as work:
            phase = 'executable'
            stdio = Stdio(binary, work)
            if not Path(stdio.binary).is_file():
                return {'phase': phase, 'status': 'local_error', 'error_type': 'NotARegularFile'}
            phase = 'spawn'
            with stdio.open() as rpc:
                deadline = time.monotonic() + 30
                phase = 'account'
                account = rpc.call('account/read', {'refreshToken': False}, deadline)
                result.update(account_present=account.get('account') is not None,
                              requires_openai_auth=account.get('requiresOpenaiAuth') is True)
                phase = 'worker'
                thread = worker_thread(rpc, deadline)['thread']['id']
                phase = 'turn'
                early = []

                def observe(frame):
                    params = frame.get('params', {})
                    if frame.get('method') == 'turn/completed' and params.get('threadId') == thread:
                        if len(early) >= 8:
                            raise CarrierError('Too many early probe results')
                        early.append(frame)
                    else:
                        rpc.deny(frame, deadline)

                started = rpc.call('turn/start', {
                    'threadId': thread, 'input': [
                        {'type': 'text', 'text': 'Reply with OK. Do not use tools.', 'textElements': []},
                    ],
                }, deadline, observe)
                turn_id = started['turn']['id']
                while True:
                    frame = early.pop(0) if early else rpc.receive(deadline)
                    params = frame.get('params', {})
                    turn = params.get('turn', {})
                    if (frame.get('method') == 'turn/completed' and params.get('threadId') == thread
                            and turn.get('id') == turn_id):
                        status = turn.get('status')
                        if status == 'completed':
                            return {**result, 'phase': phase, 'status': 'passed'}
                        if status in {'failed', 'interrupted'}:
                            return {**result, 'phase': phase, 'status': status,
                                    'diagnostic': _provider_failure(turn)}
                        raise CarrierError('Probe turn has no recognized terminal disposition')
                    rpc.deny(frame, deadline)
    except (OSError, ValueError, KeyError, TypeError) as error:
        if phase == 'spawn' and stdio.process is not None:
            phase = 'initialize'
        result.update(phase=phase, status='local_error', error_type=type(error).__name__)
        if isinstance(error, OSError) and error.errno is not None:
            result['errno'] = error.errno
        return result


def _host_handoff(notice, binary, locator, parallel, *, slice_ms=None, slice_tokens=None, debug_trace=False, launcher=None):
    """Return the exact trusted-terminal continuation for a confirmed authentication failure."""
    diagnostic = notice.get('diagnostic', {})
    if ((notice['status'] != 'cancelled' and notice.get('reason') != 'structured-output-capability')
            or diagnostic.get('turn_status') != 'failed'
            or not (diagnostic.get('http_status') == 401 or diagnostic.get('category') == 'unauthorized')):
        return None
    launcher = (str(Path(__file__).resolve()),) if launcher is None else launcher
    argv = [sys.executable, *launcher, '--codex', str(binary),
            '--parallel', str(parallel), 'resume', '--session', str(locator)]
    if debug_trace:
        argv.insert(argv.index('resume'), '--debug-trace')
    for flag, value in (('--slice-ms', slice_ms), ('--slice-tokens', slice_tokens)):
        if value is not None:
            argv.extend((flag, str(value)))
    return {'kind': 'authenticated-host-launch', 'argv': argv, 'command': shlex.join(argv)}


def _carrier_directory(locator, *, create=False):
    directory = locator.with_suffix('.app-server')
    if create:
        directory.mkdir(mode=0o700, exist_ok=True)
    if directory.is_symlink() or (directory.exists()
            and (not directory.is_dir() or directory.stat().st_mode & 0o077)):
        raise CarrierError('Private carrier receipt directory required')
    return directory


def observe_host(locator, wait_seconds, after=None):
    """Wait for lock release or a new L0 notice on the existing carrier.

    Args:
        locator: Exact existing singleton session locator.
        wait_seconds: Maximum observation interval in seconds.
        after: Optional ID of the last L0 notice already handled by the parent.
    Returns:
        Host liveness and any new notice, without reopening the journal.
    Raises:
        OSError, ValueError: The locator or observed carrier evidence is invalid.
    """
    path = Path(locator).resolve(strict=True)
    value = _decode(operator.regular(path))
    if value.get('schema_version') != layered.LOCATOR or value.get('single_member') is not True:
        raise ValueError('An existing Codex singleton locator is required')
    directory = _carrier_directory(path)
    driver = directory / 'driver'
    deadline = time.monotonic() + wait_seconds
    observed_active = False
    while True:
        outcome = None
        try:
            with lc.store_lock(driver, shared=True):
                active = False
                try:
                    outcome = _decode(operator.regular(directory / CARRIER_OUTCOME))
                except FileNotFoundError:
                    pass
        except lc.ERROR as error:
            if error.code != 'P_HEAD':
                raise
            active = True
            observed_active = True
        result = {'host': 'active' if active else 'idle', 'observed_active': observed_active}
        if outcome is not None:
            result['carrier_outcome'] = outcome
        try:
            notice = _decode(operator.regular(directory / L0_NOTICE))
        except FileNotFoundError:
            notice = None
        if notice is not None and notice['episodes'] and notice['id'] != after:
            return {**result, 'l0_notice': notice}
        if not active:
            return result
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return result
        time.sleep(min(1, remaining))


@contextmanager
def _driver_lock(directory):
    """Allow a brief observation of an idle carrier to clear before launch."""
    with ExitStack() as stack:
        try:
            stack.enter_context(lc.store_lock(directory / 'driver'))
        except lc.ERROR as error:
            if error.code != 'P_HEAD':
                raise
            time.sleep(0.02)
            stack.enter_context(lc.store_lock(directory / 'driver'))
        yield


def main(argv=None, *, sabsa=False, executable=False, launcher=None):
    """Probe, observe or run the Codex carrier for an ordinary JAI engagement.

    Args:
        argv: Command arguments without the program name. Defaults to the
            current process arguments.
        sabsa: Enable the dedicated SABSA launch or resume boundary.
        executable: Reject retired public general Layered starts and resumes.
        launcher: Exact launcher path and prefix arguments for host continuation.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--codex')
    parser.add_argument('--parallel', type=int, choices=range(1, 7), default=DEFAULT_PARALLEL)
    parser.add_argument('--json', action='store_true', help='Emit machine-readable status on stdout')
    parser.add_argument('--debug-trace', action='store_true',
                        help='Capture prompts, schemas and results in a private carrier trace')
    public = '{probe,probe-structured,observe-host}' if executable else None
    actions = parser.add_subparsers(dest='action', required=True, metavar=public)
    actions.add_parser('probe', help='Run one fixed provider turn without creating an engagement')
    structured = actions.add_parser('probe-structured', help='Qualify a hostile-enum synthetic turn')
    structured.add_argument('--model')
    structured.add_argument('--effort')
    structured.add_argument('--invalid-schema', action='store_true',
                            help='Test rejection of an intentionally invalid synthetic schema')
    observe = actions.add_parser('observe-host', help='Wait briefly for the existing host carrier')
    observe.add_argument('--session', required=True, type=Path)
    observe.add_argument('--after', help='Last L0 notice ID already handled')
    observe.add_argument('--wait-seconds', type=int, choices=range(31), default=20,
                         metavar='0..30')
    start = actions.add_parser('start')
    start.add_argument('--home', type=Path, default=Path('.fabric'))
    start.add_argument('--engagement', required=True)
    start.add_argument('--work-item', required=True)
    start.add_argument('--task', required=True, type=Path)
    start.add_argument('--criteria', type=Path, help='Exact acceptance criteria prepared by the native parent')
    start.add_argument('--input', action='append', default=[], help='Explicit project file to capture as evidence')
    if sabsa:
        start.set_defaults(entry_question=None)
    else:
        start.add_argument('--entry-question', choices=layered.provider.QUESTIONS)
    start.add_argument('--iteration-ms', type=int, default=600000)
    start.add_argument('--limit-ms', type=int)
    start.add_argument('--sabsa-row-mode', choices=routing.SABSA_ROW_MODES if sabsa else lc.ROW_MODES)
    start.add_argument('--sabsa-row-modes', type=Path)
    start.add_argument('--question-dependencies', type=Path)
    start.add_argument('--authoring-contract', type=Path, required=sabsa,
                       help='Explicit versioned cell authoring contract JSON file')
    resume = actions.add_parser('resume')
    resume.add_argument('--session', required=True, type=Path)
    for command in (start, resume):
        command.add_argument('--slice-ms', type=int, help='Operational elapsed-time slice in milliseconds')
        command.add_argument('--slice-tokens', type=int, help='Operational observed-token slice')
    args = parser.parse_args(argv)
    if executable and args.action in {'start', 'resume'}:
        parser.error(routing.RETIRED_LAYERED)
    if args.action in {'start', 'resume'} and any(
            value is not None and value <= 0 for value in (args.slice_ms, args.slice_tokens)):
        parser.error('Work slice limits must be positive')
    if args.action == 'observe-host':
        print(_encode(observe_host(args.session, args.wait_seconds, args.after)).decode(), flush=True)
        return 0
    if not args.codex or not args.codex.strip():
        parser.error('--codex must name an executable')
    if args.action == 'probe':
        result = probe_provider(args.codex)
        print(_encode(result).decode(), flush=True)
        return 0 if result['status'] == 'passed' else 2
    if args.action == 'probe-structured':
        try:
            with tempfile.TemporaryDirectory(prefix='jai-codex-schema-') as directory:
                with Stdio(args.codex, directory).open() as rpc:
                    probe_start = time.monotonic()
                    result = _structured_probe(rpc, probe_start + 60, args.model, args.effort,
                                               invalid_schema=args.invalid_schema)
                    result.update(version=rpc.interface_version, model=args.model or 'inherit',
                                  interface='turn/start.outputSchema',
                                  elapsed_ms=round((time.monotonic() - probe_start) * 1000))
        except (OSError, ValueError, KeyError, TypeError) as error:
            result = {'status': 'unavailable', 'category': type(error).__name__,
                      'model': args.model or 'inherit', 'interface': 'turn/start.outputSchema'}
        print(_encode(result).decode(), flush=True)
        expected_rejection = args.invalid_schema and result.get('category') in {
            'schemaRejected', 'schemaInterfaceDenied'}
        return 0 if result['status'] == 'passed' or expected_rejection else 2
    binary = Path(args.codex).resolve(strict=True)
    if args.action == 'start':
        session, _ = layered.LayeredSession.create(
            args.home, args.engagement, operator.regular(args.task), 'codex', args.work_item,
            criteria=operator.regular(args.criteria) if args.criteria else None,
            limit_ms=args.limit_ms, single_member=True, sabsa_row_mode=args.sabsa_row_mode,
            sabsa_row_modes=lc.loads(operator.regular(args.sabsa_row_modes)) if args.sabsa_row_modes else None,
            question_dependencies=lc.loads(operator.regular(args.question_dependencies)) if args.question_dependencies else None,
            project_inputs=layered.capture_project_inputs(args.input),
            authoring_contract=operator.regular(args.authoring_contract) if args.authoring_contract else None,
            entry_question=args.entry_question, local_budget={'iteration_ms': args.iteration_ms, 'max_reworks': 3},
            sabsa=sabsa)
    else:
        session = layered.LayeredSession.open(args.session)
        if sabsa:
            routing.require_sabsa_session(session.store, 'codex')
    if not session.single_member:
        raise CarrierError('App Server launcher requires an existing singleton session')
    directory = _carrier_directory(session.locator, create=True)
    def publish(notice):
        if _DIAGNOSTICS.get() is not None:
            _diagnostic('carrier_status', **{key: notice[key] for key in
                        ('status', 'reason', 'diagnostic', 'structured_return_notices') if key in notice})
        action = _host_handoff(notice, binary, session.locator, args.parallel,
                               slice_ms=args.slice_ms, slice_tokens=args.slice_tokens, debug_trace=args.debug_trace,
                               launcher=launcher)
        if action is not None:
            notice = {**notice, 'operator_action': action}
        if notice['status'] in {'waiting', 'paused', 'reconcile', 'slice-paused'}:
            outcome = {key: notice[key] for key in ('status', 'reason', 'invocations', 'diagnostic',
                       'structured_return_notices',
                       'expired_invocations', 'operator_notices', 'procedure_waits', 'observed_tokens',
                       'completed_results') if key in notice}
            _save(directory / CARRIER_OUTCOME, outcome)
        if args.json:
            print(_encode(notice).decode(), flush=True)
        elif action is not None:
            _save(directory / 'operator-action.json', action)
            _activity_line('App Server authentication failed. See operator-action.json.')
        elif notice['status'] == 'slice-paused':
            _activity_line('Work slice paused. Supply a new time or token limit to continue.')
        elif notice.get('diagnostic', {}).get('category') == 'deadlineExpired':
            _activity_line('Turn deadline expired. The carrier will check remaining ready work.')
        elif notice.get('expired_invocations'):
            _activity_line('Expired turn has no confirmed end. Reconciliation required.')
        elif notice['status'] == 'paused' and notice.get('operator_notices'):
            deadlines = any(item.get('deadline_timeouts') for item in notice['operator_notices'])
            _activity_line('Two confirmed turn deadlines without a result. See carrier-outcome.json.'
                           if deadlines else 'Work budget paused. An operator decision is needed.')
        elif notice.get('reason') == 'structured-output-capability':
            _activity_line('Structured output capability paused dispatch. See carrier-outcome.json.')
        elif notice.get('structured_return_notices'):
            _save(directory / 'structured-return-notice.json', notice['structured_return_notices'])
            _activity_line('Structured return requires attention. See structured-return-notice.json.')
        elif any(item.get('waiting') == 'question_owner_required' for item in notice.get('procedure_waits', [])):
            _activity_line('A terminated question requires its owner decision. See carrier-outcome.json.')
        elif notice.get('completed_results'):
            _activity_line('Result available. Use governed_layered.py export-result with the current session, work item and layer.')
        elif notice['status'] != 'returned':
            _activity_line('JAI status: ' + notice['status'])

    last_l0 = None

    def publish_l0(episodes):
        nonlocal last_l0
        if episodes == last_l0:
            return
        last_l0 = episodes
        path = directory / L0_NOTICE
        if not episodes and not path.exists():
            return
        notice = {'id': hashlib.sha256(_encode(episodes)).hexdigest(),
                  'episodes': episodes, 'authority_granted': False}
        _save(path, notice)
        if args.json:
            print(_encode({'status': 'l0-notice', 'l0_notice': notice}).decode(), flush=True)
        elif episodes:
            _activity_line('JAI is waiting for an L0 operator decision.')

    # Lock the private carrier, rather than the Store journal. Ordinary Store
    # transactions keep their own short locks and check the current grants.
    with (_driver_lock(directory), _capture_diagnostics(directory, args.debug_trace),
          tempfile.TemporaryDirectory(prefix='jai-codex-worker-') as work):
        if args.action == 'resume' and args.slice_ms is None and args.slice_tokens is None:
            try:
                previous = _decode(operator.regular(directory / CARRIER_OUTCOME))
            except FileNotFoundError:
                previous = {}
            if previous.get('status') == 'slice-paused':
                publish(previous)
                return 0
        _save(directory / CARRIER_OUTCOME, {'status': 'running'})
        server = Stdio(binary, work)
        try:
            with server.open() as rpc:
                return drive_parallel(session, rpc, directory, args.parallel, publish,
                                      announce=lambda action, member: _log_activity(
                                          session.locator.parent / 'info.log', action, member),
                                      detailed=args.json, observe_l0=publish_l0,
                                      slice_ms=args.slice_ms, slice_tokens=args.slice_tokens)
        finally:
            _diagnostic('app_server_wait', duration_ns=server.receive_wait_ns)
            if server.process is not None and server.process.returncode is not None:
                proof = {'instance_id': server.instance_id, 'returncode': server.process.returncode}
                _save(directory / ('exit-' + server.instance_id + '.json'), proof)


if __name__ == '__main__':
    try:
        raise SystemExit(main(executable=True))
    except (OSError, ValueError, KeyError, TypeError) as error:
        if '--json' in sys.argv[1:] or {'probe', 'observe-host'}.intersection(sys.argv[1:]):
            print(_encode({'status': 'reconcile', 'error': str(error)}).decode(), flush=True)
        else:
            _activity_line('JAI stopped: ' + str(error))
        raise SystemExit(2)
