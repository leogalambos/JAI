# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Read-only Layered telemetry report against real Store history."""
import json
import subprocess
import sys
import time
from pathlib import Path

import pytest

from test_governed_native_batches import _finish_offered, _layer_session, _session
import governed_telemetry_report as reporting


def _rows(invocation):
    common = {'version': 1, 'segment': 'controlled', 'scope': 'default'}

    def observed(event, at, **fields):
        return {**common, 'event': event, 'wall_ns': at, 'monotonic_ns': at, **fields}

    return [
        observed('wait_observation', 1, reason='parallel-capacity'),
        observed('invocation_issued', 11, invocation_id=invocation),
        observed('provider_dispatch', 12, invocation_id=invocation),
        observed('provider_first', 15, invocation_id=invocation),
        observed('broker', 16, invocation_id=invocation, bytes_delta=30, duration_ns=3),
        observed('broker', 17, invocation_id=invocation, bytes_delta=20, duration_ns=5, repeated_read=True),
        observed('provider_usage', 18, invocation_id=invocation, total_tokens=9, output_tokens=2),
        observed('provider_usage', 19, invocation_id=invocation, total_tokens=12, output_tokens=4),
        observed('provider_last', 20, invocation_id=invocation),
        observed('wait_observation', 22, reason='operator-paused'),
    ]


def test_report_distinguishes_deltas_counters_and_unknown_waits(tmp_path):
    """Show all coordinates and preserve unit and missing-value semantics."""
    session = _layer_session(tmp_path, aggregate_limit_ms=None)
    offered = session.next()
    _, state = _finish_offered(session, offered)
    invocation = offered['invocation_id']
    result = reporting.report(state, _rows(invocation), observation='controlled-fixture')
    assert result['observation'] == 'controlled-fixture'
    assert len(result['matrix']) == 36
    assert [(edge['from_layer'], edge['to_layer']) for edge in result['handoffs']] == [
        (layer, layer + 1) for layer in range(1, 6)]
    matching = [turn for turn in result['turns'] if turn['invocation_id'] == invocation]
    assert matching
    for turn in matching:
        assert turn['first_provider_event_ns'] == 15
        assert turn['last_provider_event_ns'] == 20
        assert turn['tokens_cumulative'] == {'output_tokens': 4, 'total_tokens': 12}
        assert turn['broker'] == {'calls': 2, 'bytes': 50, 'latency_ns': 8, 'repeated_reads': 1}
        assert turn['provider_internal_breakdown'] is None
    assert result['summary']['observed_wait_ns'] == {'capacity': 10, 'dependency': None, 'human': None}
    assert result['summary']['accepted_handoffs'] == 0
    assert 'Controlled actual layer framing' not in json.dumps(result)
    more = [
        {'version': 1, 'segment': 'other', 'event': 'wait_observation', 'reason': 'parallel-capacity',
         'wall_ns': 102, 'monotonic_ns': 2},
        {'version': 1, 'segment': 'other', 'event': 'invocation_issued', 'wall_ns': 110, 'monotonic_ns': 10},
    ]
    joined = reporting.report(state, [_rows(invocation)[0], more[0], *_rows(invocation)[1:], more[1]])
    assert joined['summary']['observed_wait_ns']['capacity'] == 18


def test_report_without_sidecar_and_cli_read_only(tmp_path):
    """Admitted history can be reported without inventing unavailable telemetry."""
    session = _layer_session(tmp_path, aggregate_limit_ms=None)
    original = session.store.path.read_bytes()
    script = Path(reporting.__file__)
    raw = subprocess.check_output([sys.executable, str(script), 'layer-batch',
                                   '--home', str(tmp_path)], text=True)
    data = json.loads(raw)
    assert data['turns']
    assert all(turn['first_provider_event_ns'] is None for turn in data['turns'])
    assert data['summary']['observed_wait_ns'] == {'capacity': None, 'dependency': None, 'human': None}
    assert session.store.path.read_bytes() == original
    timeline = tmp_path / 'interrupted.jsonl'
    timeline.write_text('{"version":1,"event":"provider_first"}\n{"ver')
    command = [sys.executable, str(script), 'layer-batch', '--home', str(tmp_path),
               '--telemetry', str(timeline)]
    recovered = json.loads(subprocess.check_output(command, text=True))
    assert 'incomplete final telemetry row' in recovered['limits'][-1]
    timeline.write_text('{"invalid\n{"ver')
    rejected = subprocess.run(command, capture_output=True, text=True)
    assert rejected.returncode != 0 and 'JSONDecodeError' in rejected.stderr
    with pytest.raises(ValueError, match='declared engagement scope'):
        reporting.report(session.store.read(), [], scope='unknown')
    with pytest.raises(ValueError, match='telemetry version'):
        reporting.report(session.store.read(), [{'version': 9}])


def test_report_classifies_same_mandate_timeout_retry(tmp_path, monkeypatch):
    """Classify two confirmed expiries and their exact retry relation."""
    clock = [time.time()]
    monkeypatch.setattr(time, 'time', lambda: clock[0])
    session, assignment = _session(tmp_path)
    invocations = []
    for _ in range(2):
        offer = session.issue_batch([{'assignment': assignment, 'phase': 'selection'}], bound_ms=1000)
        invocation = offer['invocation_id']
        session.prepare(invocation)
        session.start(invocation, 'codex', invocation, {'observed': 'Controlled start'})
        clock[0] += 1.1
        session.stop(invocation, {'state': 'terminated', 'provider_reason': 'deadline-expired',
                                  'output_observed': False})
        invocations.append(invocation)
    result = reporting.report(session.store.read(), [
        {'version': 1, 'event': 'provider_timeout', 'invocation_id': invocations[0],
         'last_phase': 'broker', 'termination': 'unconfirmed'},
        {'version': 1, 'event': 'provider_terminal', 'invocation_id': invocations[0],
         'termination': 'confirmed'},
    ])
    first, retry = result['turns']
    assert [first['invocation_id'], retry['invocation_id']] == invocations
    assert retry['retry_of'] == first['run_id']
    assert retry['retry_reason'] == 'timeout'
    assert first['timeout_phase'] == 'broker'
    assert first['termination_status'] == 'confirmed'
    assert result['summary']['causes']['timeout'] == 2
    assert result['summary']['physical_turns_without_accepted_result'] == 2
    assert result['summary']['repeated_physical_turns'] == 1
    assert result['summary']['operator_budget_wait'] == {
        'closed_wall_union_ns': None, 'open_budget_waits': 1}
    paused = session.local_budget_status(assignment)
    instruction = session.store.put_blob(b'Explicit controlled test extension.')
    clock[0] += 2
    session.extend_local_budget(paused['unit_id'], paused['revision'], 5000, instruction)
    resumed = reporting.report(session.store.read(), [])
    assert resumed['summary']['operator_budget_wait'] == {
        'closed_wall_union_ns': 2_000_000_000, 'open_budget_waits': 0}


def test_report_binds_broker_observations_to_exact_batch_member(tmp_path):
    """Only the member that called the broker receives its counts and timings."""
    session = _layer_session(tmp_path, aggregate_limit_ms=None)
    offered = session.next()
    packets, state = _finish_offered(session, offered)
    assert len(packets) > 1
    measured = packets[0]
    base = {'version': 1, 'invocation_id': offered['invocation_id'],
            'member_key': measured['member_key']}
    rows = [{**base, 'event': 'broker', 'duration_ns': 10},
            {**base, 'event': 'broker_detail', 'bytes_delta': 27, 'broker_bytes': 96},
            {**base, 'event': 'store_read', 'duration_ns': 5}]
    result = reporting.report(state, rows)
    family = [turn for turn in result['turns'] if turn['invocation_id'] == offered['invocation_id']]
    first = next(turn for turn in family if turn['run_id'] == measured['run_id'])
    assert first['broker'] == {'calls': 1, 'latency_ns': 10, 'bytes': 27, 'repeated_reads': 0}
    assert first['store_reads']['count'] == 1
    others = [turn for turn in family if turn is not first]
    assert all(turn['broker']['calls'] is None and turn['store_reads']['count'] is None for turn in others)


def test_controlling_path_preserves_latest_arrival_at_parallel_join():
    """A shorter late prerequisite can control elapsed progression."""
    turns = [
        {'run_id': 'long', 'invocation_id': 'one', 'predecessors': [],
         'started_ns': 0, 'finished_ns': 80, 'active_observed_ns': 80, 'issued_ns': 0},
        {'run_id': 'late', 'invocation_id': 'two', 'predecessors': [],
         'started_ns': 95, 'finished_ns': 100, 'active_observed_ns': 5, 'issued_ns': 95},
        {'run_id': 'join', 'invocation_id': 'three', 'predecessors': ['long', 'late'],
         'started_ns': 102, 'finished_ns': 110, 'active_observed_ns': 8, 'issued_ns': 102},
    ]
    assert reporting._critical_path(turns, 'join')['runs'] == ['long', 'join']
    controlling = reporting._controlling_path(turns, 'join')
    assert controlling['runs'] == ['late', 'join']
    assert controlling['unclassified_between_turns_ns'] == 2
