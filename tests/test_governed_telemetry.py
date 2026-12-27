# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Private Layered timing, durable state and exact broker observation checks."""
import copy
from itertools import count
import json
from pathlib import Path
import sys

import pytest

from governed_fixtures import lc
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '.ai/runtime/tools'))
import governed_telemetry as telemetry
from test_governed_native_batches import _layer_session, _role_result


def _rows(path):
    return [json.loads(row) for row in path.read_text().splitlines()]


def test_controlled_clock_only_admits_metadata(tmp_path):
    """Release every member of one completed invocation while retaining the other."""
    path = tmp_path / 'timeline.jsonl'
    clock = count(100, 10)
    sink = telemetry.Telemetry(path, monotonic_ns=lambda: next(clock), wall_ns=lambda: 123)
    stamp = sink.begin()
    assert sink.elapsed(stamp) == 10
    sink.record('broker', started_ns=stamp, operation='read', bytes_delta=12,
                raw='confidential model output', reason='arbitrary prose is excluded')
    sink.record('unrecognized', operation='read')
    basis = {'assignment_id': 'same', 'phase': 'work', 'basis_id': 'first'}
    sink.ready(**basis)
    sink.ready(**basis)
    sink.ready(**{**basis, 'basis_id': 'changed'})
    sink.wait('default', 'waiting', 'parallel-capacity')
    sink.wait('default', 'waiting', 'parallel-capacity')
    sink.wait('default', 'invoke', None)
    assert not sink.repeated_read('i', 'a', 'opaque')
    assert sink.repeated_read('i', 'a', 'opaque')
    assert not sink.repeated_read('i', 'b', 'opaque')
    assert not sink.repeated_read('other', 'a', 'opaque')
    telemetry.Telemetry.finish_reads(sink, 'i')
    assert sink.repeated_read('i', 'a', 'opaque') is False
    assert sink.repeated_read('i', 'b', 'opaque') is False
    assert sink.repeated_read('other', 'a', 'opaque')
    events = _rows(path)
    assert [row['event'] for row in events] == [
        'broker', 'work_ready', 'work_ready', 'wait_observation', 'wait_observation']
    assert events[0]['duration_ns'] == 20 and events[0]['wall_ns'] == 123
    assert events[0]['bytes_delta'] == 12
    assert 'raw' not in events[0] and 'reason' not in events[0]
    assert path.stat().st_mode & 0o077 == 0


def test_optional_sink_failure_leaves_native_response_intact(tmp_path):
    path = tmp_path / 'not-a-regular-file'
    path.mkdir()

    sink = telemetry.Telemetry(path)

    class Session:
        @telemetry.physical_boundary('result_admission')
        def complete(self, invocation):
            return {'status': 'returned', 'invocation': invocation}

        @telemetry.planning_boundary
        def next(self, scope='default'):
            return {'status': 'waiting'}

    disabled = telemetry.Telemetry(None)
    assert disabled.begin() is None and disabled.elapsed(None) is None
    telemetry.observe(object(), 'broker', raw='ignored')
    session = Session()
    session.telemetry = sink
    assert session.complete('attempt')['status'] == 'returned'
    assert session.telemetry.failure is not None
    assert session.next()['status'] == 'waiting'
    assert list(path.iterdir()) == []


def test_native_turn_reports_without_reading_warm_journal_again(tmp_path, monkeypatch):
    session = _layer_session(tmp_path)
    path = tmp_path / 'controlled.telemetry.jsonl'
    clock = count(100, 10)
    sink = telemetry.Telemetry(path, monotonic_ns=lambda: next(clock), wall_ns=lambda: 123)
    session.telemetry = session.store.telemetry = sink

    read_span = lc.Store._read_span

    def allow_append_delimiter(fd, offset, length):
        assert length == 1, 'Telemetry must not reread a verified journal prefix'
        return read_span(fd, offset, length)

    monkeypatch.setattr(lc.Store, '_read_span', staticmethod(allow_append_delimiter))
    offered = session.next()
    invocation = offered['invocation_id']
    session.start(invocation, 'codex', invocation, {'observed': 'Controlled terminal transport.'})
    packets = [member['packet'] for member in offered['prepared']['members']]
    handle = next(item['handle'] for item in packets[0]['manifest']
                  if item['record'].get('source_role') == 'criteria')
    for identifier in ('read:one', 'read:two'):
        session.request(invocation, packets[0]['member_key'],
                        {'operation': 'read', 'id': identifier, 'handle': handle})
    results = [_role_result(session, packet) for packet in packets]
    completed = session.complete(invocation, json.dumps({'format': 'jai.semantic-return/1', 'results': results}),
                                 {'observed': 'Controlled terminal return.'})
    assert completed['status'] == 'returned'
    events = _rows(path)
    bound = [row for row in events if row.get('invocation_id') == invocation]
    kinds = {row['event'] for row in bound}
    assert {'invocation_issued', 'context_pin', 'context_prepare', 'invocation_started',
            'result_admission', 'fabric_validate', 'fabric_commit', 'fabric_complete'} <= kinds
    assert any(row['event'] == 'store_read' and row['clone_ns'] == 0
               and row['projection_ns'] > 0 and row['source'] == 'checkpoint' for row in bound)
    broker_reads = [row for row in bound if row['event'] == 'store_read'
                    and row.get('source') == 'locked_checkpoint']
    assert len(broker_reads) == 2
    assert all(row['clone_ns'] == 0 and row['lock_wait_ns'] > 0 and row['verify_ns'] > 0
               for row in broker_reads)
    assert not any(row['event'] == 'journal_verify' for row in events)
    assert all(row['status'] == 'returned' for row in bound if row['event'] == 'fabric_complete')
    requests = [row for row in bound if row['event'] == 'broker_detail']
    assert [row['repeated_read'] for row in requests] == [False, True]
    assert all(row['bytes_delta'] > 0 for row in requests)
    assert requests[1]['broker_bytes'] - requests[0]['broker_bytes'] == requests[1]['bytes_delta']


def test_enabled_timeline_uses_same_store_reads_as_disabled(tmp_path, monkeypatch):
    original = lc.Store.read
    counts = {}

    def counted(store):
        counts[store.path] = counts.get(store.path, 0) + 1
        return original(store)

    monkeypatch.setattr(lc.Store, 'read', counted)
    observations = []
    for enabled in (False, True):
        home = tmp_path / ('enabled' if enabled else 'disabled')
        session = _layer_session(home)
        sink = telemetry.Telemetry(home / 'measurement.jsonl' if enabled else None)
        session.telemetry = session.store.telemetry = sink
        counts[session.store.path] = 0
        offered = session.next()
        invocation = offered['invocation_id']
        session.start(invocation, 'codex', invocation, {'observed': 'Controlled native start.'})
        packets = [member['packet'] for member in offered['prepared']['members']]
        handle = next(item['handle'] for item in packets[0]['manifest']
                      if item['record'].get('source_role') == 'criteria')
        session.request(invocation, packets[0]['member_key'],
                        {'operation': 'read', 'id': 'same-read', 'handle': handle})
        raw = json.dumps({'format': 'jai.semantic-return/1',
                          'results': [_role_result(session, packet) for packet in packets]})
        result = session.complete(invocation, raw, {'observed': 'Controlled native completion.'})
        assert result['status'] == 'returned'
        observations.append(counts[session.store.path])
    assert observations[0] > 0 and observations[0] == observations[1]


def test_warm_native_read_commits_and_replays_without_state_copy(tmp_path, monkeypatch):
    session = _layer_session(tmp_path)
    offered = session.next()
    invocation = offered['invocation_id']
    session.start(invocation, 'codex', invocation, {'observed': 'Controlled native start.'})
    packet = offered['prepared']['members'][0]['packet']
    handle = next(item['handle'] for item in packet['manifest']
                  if item['record'].get('source_role') == 'criteria')
    request = {'id': 'warm-read', 'operation': 'read', 'handle': handle}
    original_size = session.store.path.stat().st_size

    def no_copy(*_args, **_kwargs):
        raise AssertionError('Warm broker read used a snapshot or deepcopy')

    with monkeypatch.context() as patch:
        patch.setattr(lc.State, '_reader', no_copy)
        patch.setattr(copy, 'deepcopy', no_copy)
        patch.setattr(lc.Store, 'read', no_copy)
        response = session.request(invocation, packet['member_key'], request)
        admitted_size = session.store.path.stat().st_size
        assert admitted_size > original_size
        assert response['ok']
        assert session.request(invocation, packet['member_key'], request) == response
        assert session.store.path.stat().st_size == admitted_size

    session.store._checkpoint = None
    state = session.store.read()
    detail = state.run_details[packet['run_id']]
    assert detail['broker_requests'][request['id']]['status'] == 'ack'


def test_failed_read_append_retains_no_staged_broker_frame(tmp_path, monkeypatch):
    session = _layer_session(tmp_path)
    offered = session.next()
    invocation = offered['invocation_id']
    session.start(invocation, 'codex', invocation, {'observed': 'Controlled native start.'})
    packet = offered['prepared']['members'][0]['packet']
    handle = next(item['handle'] for item in packet['manifest']
                  if item['record'].get('source_role') == 'criteria')
    request = {'id': 'retry-read', 'operation': 'read', 'handle': handle}
    original_size = session.store.path.stat().st_size

    def fail_append(*_args):
        raise OSError('Simulated pre-append failure')

    with monkeypatch.context() as patch:
        patch.setattr(lc.Store, '_append', fail_append)
        with pytest.raises(ValueError, match='P_INTEGRITY|Governed history'):
            session.request(invocation, packet['member_key'], request)
    assert session.store.path.stat().st_size == original_size
    assert session.request(invocation, packet['member_key'], request)['ok']
    assert session.store.path.stat().st_size > original_size
