# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Metadata-only Layered timeline alongside the authoritative journal."""
from __future__ import annotations

import json
import os
import re
import stat
import time
import uuid
from contextvars import ContextVar
from functools import wraps
from pathlib import Path

_EVENTS = frozenset({
    'work_ready', 'plan', 'wait_observation', 'procedure_step', 'context_prepare',
    'invocation_issued', 'invocation_started', 'invocation_stopped', 'broker',
    'broker_detail', 'fabric_complete', 'fabric_validate', 'fabric_commit', 'result_admission',
    'provider_dispatch', 'provider_first', 'provider_last', 'provider_usage', 'provider_timeout',
    'broker_boundary', 'provider_dispatch_result', 'store_read', 'journal_verify', 'provider_terminal', 'provider_reconcile', 'stop_admission', 'context_pin',
})
_STRINGS = frozenset({
    'invocation_id', 'run_id', 'assignment_id', 'basis_id', 'scope', 'question',
    'responsibility', 'phase', 'status', 'reason', 'procedure_id', 'step', 'provider',
    'termination', 'last_phase', 'member_key', 'source', 'category', 'token_scope',
    'operation', 'transaction_id',
})
_NUMBERS = frozenset({
    'layer', 'bytes_delta', 'observed_wall_ns', 'observed_monotonic_ns',
    'input_tokens', 'cached_input_tokens', 'output_tokens', 'reasoning_tokens', 'total_tokens',
    'attempt', 'count', 'duration_ns', 'deadline_ms', 'broker_bytes', 'inflight', 'capacity',
    'thread_tokens', 'broker_tool_calls', 'cache_creation_input_tokens', 'context_bytes', 'lock_wait_ns', 'verify_ns', 'clone_ns',
    'projection_ns',
})
_FLAGS = frozenset({'repeated_read', 'cumulative', 'restored', 'replayed', 'output_observed'})
_LISTS = frozenset({'triggers', 'resolved'})
_TAG = re.compile(r'[a-zA-Z0-9_.:/-]{1,180}\Z')
_OPERATION_CONTEXT = ContextVar('layered_telemetry_operation', default={})


def _fields(values):
    """Select only closed metadata fields, checking types and lexical bounds."""
    result = {}
    for key, value in values.items():
        if key in _STRINGS and (value is None or isinstance(value, str) and _TAG.fullmatch(value)):
            result[key] = value
        elif key in _NUMBERS and type(value) is int and 0 <= value <= 2**63 - 1:
            result[key] = value
        elif key in _FLAGS and type(value) is bool:
            result[key] = value
        elif key in _LISTS and isinstance(value, (list, tuple)) and len(value) <= 64:
            if all(isinstance(part, str) and _TAG.fullmatch(part) for part in value):
                result[key] = list(value)
    return result


class Telemetry:
    """Append optional metadata using host clocks; journal authority is independent."""

    def __init__(self, path, *, monotonic_ns=None, wall_ns=None):
        """Configure a private append-only sink, or disable it with a null path.

        Args:
            path: Trusted sibling file path, or None for disabled collection.
            monotonic_ns: Optional monotonic nanosecond clock for durations.
            wall_ns: Optional UTC epoch nanosecond clock for cross-process ordering.
        """
        self.path = Path(path) if path is not None else None
        self._monotonic_ns = time.monotonic_ns if monotonic_ns is None else monotonic_ns
        self._wall_ns = time.time_ns if wall_ns is None else wall_ns
        self.segment = uuid.uuid4().hex
        self.failure = None
        self._ready = set()
        self._wait = {}
        self._read = {}

    def begin(self):
        """Return a monotonic duration start in nanoseconds when collecting."""
        return self._monotonic_ns() if self.path is not None and self.failure is None else None

    def elapsed(self, started_ns):
        """Return elapsed monotonic nanoseconds, or None for a disabled start.

        Args:
            started_ns: Prior monotonic timestamp in the same segment, or None.
        """
        return max(0, self._monotonic_ns() - started_ns) if started_ns is not None else None

    def record(self, event, *, started_ns=None, **metadata):
        """Append one closed metadata observation without affecting work admission.

        Args:
            event: Supported observation name.
            started_ns: Optional start in this segment's monotonic nanoseconds.
            **metadata: Closed scalar or bounded identifier-list fields. Collection
                ignores unknown fields and never stores a broker or model body.
        """
        if self.path is None or self.failure is not None or event not in _EVENTS:
            return
        now = self._monotonic_ns()
        row = {'version': 1, 'event': event, 'wall_ns': self._wall_ns(),
               'monotonic_ns': now, 'segment': self.segment,
               **_fields({**_OPERATION_CONTEXT.get(), **metadata})}
        if started_ns is not None:
            row['duration_ns'] = max(0, now - started_ns)
        try:
            raw = (json.dumps(row, separators=(',', ':'), ensure_ascii=True) + '\n').encode('ascii')
            fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
            try:
                observed = os.fstat(fd)
                if not stat.S_ISREG(observed.st_mode) or observed.st_uid != os.getuid() or observed.st_mode & 0o077:
                    raise PermissionError('Telemetry requires an owner-private regular file')
                if os.write(fd, raw) != len(raw):
                    raise OSError('Incomplete telemetry append')
            finally:
                os.close(fd)
        except (OSError, ValueError) as error:
            self.failure = type(error).__name__

    def ready(self, **metadata):
        """Emit the first observed readiness for an exact phase and basis in this segment."""
        key = (metadata['assignment_id'], metadata['phase'], metadata['basis_id'])
        if key not in self._ready:
            self._ready.add(key)
            self.record('work_ready', **metadata)

    def wait(self, scope, status, reason):
        """Emit one visible scheduling transition per classification change.

        Args:
            scope: Existing governed use scope.
            status: Scheduler disposition.
            reason: Observed bounded scheduling reason or None.
        """
        value = (status, reason)
        if self._wait.get(scope) != value:
            self._wait[scope] = value
            self.record('wait_observation', scope=scope, status=status, reason=reason)

    def repeated_read(self, invocation_id, member_key, handle):
        """Return whether a physical member already attempted the same read.

        Args:
            invocation_id: Exact physical invocation.
            member_key: Issued member within that invocation.
            handle: Broker handle compared in memory and omitted from observations.
        """
        key = invocation_id, member_key
        values = self._read.setdefault(key, set())
        present = handle in values
        values.add(handle)
        return present

    def finish_reads(self, invocation_id):
        """Release member read counters for a physically terminal invocation.

        Args:
            invocation_id: Exact completed or confirmed stopped invocation.
        """
        for key in tuple(self._read):
            if key[0] == invocation_id:
                del self._read[key]


def observe(owner, event, **metadata):
    """Record via an enrolled owner sink and tolerate callers without telemetry.

    Args:
        owner: Trusted caller carrying the optional sink.
        event: Supported observation name.
        **metadata: Fields admitted by the sink's closed metadata rules.
    """
    sink = getattr(owner, 'telemetry', None)
    if sink is not None:
        sink.record(event, **metadata)


def physical_boundary(event):
    """Time a session operation whose first argument identifies its physical call.

    Args:
        event: Observation name emitted after the method exits.
    """
    def decorate(method):
        @wraps(method)
        def measured(owner, invocation, *args, **kwargs):
            sink = getattr(owner, 'telemetry', None)
            started = sink.begin() if sink is not None else None
            if started is None:
                return method(owner, invocation, *args, **kwargs)
            values = {'invocation_id': invocation, 'source': event}
            if event == 'broker':
                values['member_key'] = args[0] if args else kwargs.get('member_key')
            context = _OPERATION_CONTEXT.set(values)
            status = 'error'
            try:
                result = method(owner, invocation, *args, **kwargs)
                status = result.get('status', 'ok') if isinstance(result, dict) else 'ok'
                return result
            finally:
                try:
                    sink.record(event, status=status, started_ns=started)
                finally:
                    _OPERATION_CONTEXT.reset(context)
        return measured
    return decorate


def planning_boundary(method):
    """Measure the existing scheduler operation and its visible wait transitions.

    Args:
        method: Existing scheduling method with a use-scope entry parameter.
    """
    @wraps(method)
    def measured(owner, scope='default', *args, **kwargs):
        sink = getattr(owner, 'telemetry', None)
        started = sink.begin() if sink is not None else None
        if started is None:
            return method(owner, scope, *args, **kwargs)
        status, reason, invocation_id = 'error', None, None
        try:
            result = method(owner, scope, *args, **kwargs)
            status = result['status']
            reason = result.get('reason')
            invocation_id = result.get('invocation_id')
            if reason is None and status in {'waiting', 'paused'}:
                waits = result.get('procedure_waits', [])
                if result.get('structured_return_notices') or result.get('operator_notices'):
                    reason = 'operator-or-owner-decision'
                elif waits:
                    reason = waits[0].get('waiting') or waits[0].get('reason')
                else:
                    reason = 'unclassified'
            return result
        finally:
            sink.record('plan', scope=scope, status=status, reason=reason,
                        invocation_id=invocation_id, started_ns=started)
            sink.wait(scope, status, reason)
    return measured
