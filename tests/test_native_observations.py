# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Offline verification of native selection evidence and metadata boundaries."""
from itertools import count
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '.ai/runtime/tools'))
import governed_layered as layered
import governed_native_provider as provider
import governed_telemetry as telemetry


def test_receipt_requires_actual_member_read_and_matching_preparation(tmp_path):
    """The actual broker acknowledgement is necessary even for a matching confirmation."""
    session, _ = layered.LayeredSession.create(
        tmp_path, 'receipt-check', b'Identify restore dependencies.', 'codex', 'backup',
        single_member=True)
    offered = session.next()
    invocation = offered['invocation_id']
    member, = offered['prepared']['members']
    key = member['member_key']
    session.start(invocation, 'codex', 'controlled-read', {'observed': 'Synthetic terminal.'})
    request = {'id': 'prepare:0', 'operation': 'read', 'handle': 'instruction:software-engineer'}
    reply = session.request(invocation, key, request)
    assert reply['ok']
    state = session.store.read()
    context = state.resolve(member['context'], 'context')
    details = state.run_details[context['run_id']]
    roles = ['software-engineer']
    receipt = provider.selection_receipt(invocation, key, context['assignment'], 'prepare', roles)
    preparation = {'roles': roles, 'receipt': receipt, 'request_id': 'prepare'}
    result = {'member': key, 'kind': 'selection', 'specialties': roles, 'selection_receipt': receipt}
    value = {'results': [result]}
    assert provider.validate_selection_receipt(state, context, details, key, value, preparation, False) is None
    with pytest.raises(ValueError, match='selection-read-unverified'):
        provider.validate_selection_receipt(state, context, {**details, 'broker_requests': {}},
                                            key, value, preparation, False)
    with pytest.raises(ValueError, match='selection-receipt-invalid'):
        provider.validate_selection_receipt(state, context, {**details, 'invocation_id': 'different'},
                                            key, value, preparation, False)
    result['specialties'] = ['business-analyst']
    with pytest.raises(ValueError, match='selection-receipt-mismatch'):
        provider.validate_selection_receipt(state, context, details, key, value, preparation, False)
    assert session.store.read().head == state.head


def test_observation_records_only_admitted_metadata_and_preserves_failed_operation(tmp_path):
    """Record operator-visible scheduling and failure transitions without disclosing input bodies."""
    path = tmp_path / 'metadata.jsonl'
    path.touch(mode=0o600)
    clock = count(100, 1)
    sink = telemetry.Telemetry(path, monotonic_ns=lambda: next(clock), wall_ns=lambda: 7)
    owner = SimpleNamespace(telemetry=sink)
    telemetry.observe(owner, 'broker_detail', operation='read', raw='private body', bytes_delta=-1)
    telemetry.observe(owner, 'unsupported', operation='read')
    first = json.loads(path.read_text())
    assert first['operation'] == 'read' and 'raw' not in first and 'bytes_delta' not in first
    assert first['wall_ns'] == 7

    @telemetry.physical_boundary('result_admission')
    def deny(owner, invocation):
        raise ValueError('Synthetic malformed envelope')

    @telemetry.planning_boundary
    def waiting(owner, scope):
        return {'status': 'waiting', 'operator_notices': [{'reason': 'private body'}]}

    with pytest.raises(ValueError, match='malformed envelope'):
        deny(owner, 'physical-1')
    assert waiting(owner, 'default')['status'] == 'waiting'
    observations = [json.loads(row) for row in path.read_text().splitlines()]
    assert [row['event'] for row in observations] == [
        'broker_detail', 'result_admission', 'plan', 'wait_observation']
    assert observations[1]['status'] == 'error' and observations[1]['invocation_id'] == 'physical-1'
    assert observations[2]['reason'] == 'operator-or-owner-decision'
    assert 'invocation_id' not in observations[3]
    assert 'private body' not in path.read_text()


def test_telemetry_refuses_public_or_linked_file_without_affecting_later_calls(tmp_path):
    """Refuse an unsafe destination and preserve private state after a failed append."""
    foreign = tmp_path / 'public.jsonl'
    foreign.write_text('existing evidence')
    foreign.chmod(0o644)
    sink = telemetry.Telemetry(foreign)
    sink.record('broker', status='ok')
    assert sink.failure == 'PermissionError'
    assert sink.begin() is None
    assert foreign.read_text() == 'existing evidence'
    alias = tmp_path / 'alias.jsonl'
    alias.symlink_to(foreign)
    linked = telemetry.Telemetry(alias)
    linked.record('broker', status='ok')
    assert linked.failure == 'OSError'
    assert foreign.read_text() == 'existing evidence'


def test_timeline_separates_members_and_retains_only_current_read_history(tmp_path):
    """Deduplicate readiness by basis and waits by scope, and expire only the finished invocation."""
    path = tmp_path / 'progress.jsonl'
    clock = count(100, 5)
    sink = telemetry.Telemetry(path, monotonic_ns=lambda: next(clock), wall_ns=lambda: 7)
    started = sink.begin()
    assert sink.elapsed(started) == 5
    assert sink.elapsed(None) is None
    assert sink.elapsed(1000) == 0
    ready = {'assignment_id': 'task', 'phase': 'selection', 'basis_id': 'initial'}
    sink.ready(**ready)
    sink.ready(**ready)
    sink.ready(**{**ready, 'basis_id': 'changed'})
    sink.wait('first', 'waiting', 'capacity')
    sink.wait('first', 'waiting', 'capacity')
    sink.wait('second', 'waiting', 'capacity')
    sink.wait('first', 'waiting', 'operator')
    rows = [json.loads(row) for row in path.read_text().splitlines()]
    assert [row['basis_id'] for row in rows if row['event'] == 'work_ready'] == ['initial', 'changed']
    assert [(row['scope'], row['reason']) for row in rows if row['event'] == 'wait_observation'] == [
        ('first', 'capacity'), ('second', 'capacity'), ('first', 'operator')]
    assert not sink.repeated_read('one', 'a', 'input')
    assert sink.repeated_read('one', 'a', 'input')
    assert not sink.repeated_read('one', 'b', 'input')
    assert not sink.repeated_read('two', 'a', 'input')
    sink.finish_reads('one')
    assert not sink.repeated_read('one', 'a', 'input')
    assert not sink.repeated_read('one', 'b', 'input')
    assert sink.repeated_read('two', 'a', 'input')


def test_policy_replay_and_selection_use_the_exact_enrolled_catalogue(tmp_path, monkeypatch):
    """Rebuild the captured policy and reject loss of a role or an unapproved provider route."""
    import governed_routing as routing
    import lifecycle as lc
    from governed_fixtures import GovernedHarness
    from test_governed_routing import _assignment, _choice

    host = GovernedHarness(tmp_path, monkeypatch)
    envelope = host.bootstrap_message()
    source = envelope['payload']['l0_inputs'][-1]['record']
    snapshot = routing.load_policy(source, host.store._blob)
    descriptor = snapshot['descriptor']
    instructions = {slug: host.store._blob(identifier)
                    for slug, identifier in descriptor['instruction_blobs'].items()}
    rebuilt = routing.capture_policy(
        descriptor['policy_id'], host.store._blob(descriptor['catalogue_blob_id']),
        host.store._blob(descriptor['models_blob_id']), instructions,
        descriptor['bootstrap'], descriptor['capabilities'], host.store.put_blob)
    assert rebuilt == source['material']
    assert routing.load_policy({**source, 'material': rebuilt}, host.store._blob) == snapshot
    with pytest.raises(lc.ERROR):
        routing.load_policy({**source, 'material': rebuilt[:-1]}, host.store._blob)
    assignment = _assignment(host, host.routing_policy, responsibility='reviewer')
    global_policy = routing.validate_assignment(assignment, snapshot, descriptor['policy_id'])
    assert global_policy['capabilities'] == descriptor['capabilities']
    with pytest.raises(lc.ERROR, match='governing profile'):
        routing.validate_assignment(assignment, snapshot, 'foreign')
    choice = _choice(host.routing_policy, ['software-engineer'])
    selected = routing.select_execution(assignment, snapshot, choice)
    assert selected['specialties'] == ['software-engineer']
    assert 'materialize' not in selected['allowed_operations']
    with pytest.raises(lc.ERROR, match='explicitly enrolled API route'):
        routing.select_execution(assignment, snapshot, {**choice, 'provider': 'openai-api'})
    execution = {'phase': 'selection', 'snapshot': snapshot}
    handles = routing.instruction_handles(execution, host.store.put_blob)
    assert handles['catalogue'] == descriptor['catalogue_blob_id']
    assert handles['instruction:software-engineer'] == descriptor['instruction_blobs']['software-engineer']


def test_workflow_scope_rejects_another_mandate_and_preserves_eligible_specialty(tmp_path, monkeypatch):
    """A captured workflow specialization is bound to the exact product, handoff and work item."""
    import governed_routing as routing
    import lifecycle as lc
    from governed_fixtures import GovernedHarness
    from test_governed_routing import _assignment, _pilot_policy

    host = GovernedHarness(tmp_path, monkeypatch)
    envelope = host.bootstrap_message()
    source = envelope['payload']['l0_inputs'][-1]['record']
    snapshot = routing.load_policy(source, host.store._blob)
    assignment = _assignment(host, host.routing_policy)
    material, scope, mappings = _pilot_policy(host, snapshot, assignment['owner']['work_item'])
    scope['product_scope']['product'] = mappings[0]['product']
    reference = host.ref('workflow-scope', 'source', {
        'owner': source['owner'], 'source_role': 'input', 'origin': source['origin'],
        'material': [host.store.put_blob(lc.canonical(scope))], 'criteria': [], 'inherited': []})
    assignment['routing']['workflow_scope'] = reference
    versioned = routing.load_policy({**source, 'material': material}, host.store._blob)
    eligible = routing.workflow_eligibility(assignment, versioned, scope, reference)
    assert eligible['eligible'] == [mappings[0]['slug']]
    assert eligible['scope_ref'] == reference
    with pytest.raises(lc.ERROR, match='exact captured routing policy'):
        routing.workflow_eligibility(assignment, versioned, {**scope, 'work_item': 'different'}, reference)


def test_discovery_only_returns_references_from_the_selected_owner_scope():
    """Bind the normalized target and discovered reference bytes to a single question owner."""
    import governed_routing as routing
    import lifecycle as lc

    owner = {'work_item': 'backup', 'layer': 1, 'question': 'what'}
    reference = {'logical_id': routing.question_knowledge_scope_id(owner)}
    scope = {'owner': owner, 'knowledge_targets': [{'activity': ['recovery']}], 'discover_knowledge': True}
    snapshot = {'descriptor': {'reference_blobs': {'software-engineer': {'guide.md': 'a' * 64}}}}
    selected = routing.standalone_knowledge_scope(owner, scope, reference, snapshot)
    assert selected['knowledge_targets'] == [{'activity': ['recovery']}]
    assert selected['discover_knowledge'] is True and selected['scope_ref'] == reference
    with pytest.raises(lc.ERROR, match='exact assignment owner'):
        routing.standalone_knowledge_scope({**owner, 'question': 'why'}, scope, reference, snapshot)
    handle = 'role-reference:software-engineer:guide.md'
    entries = [{'handle': handle, 'scope': selected['knowledge_targets'][0], 'section': 'guide'}]
    execution = {'knowledge_discovery': entries, 'snapshot': snapshot}
    handles, payload = routing.discovered_knowledge_handles(execution)
    assert payload == lc.canonical({'references': entries})
    assert handles[handle] == 'a' * 64 and handles['role-knowledge:discover'] == lc.blob(payload)
    with pytest.raises(KeyError):
        routing.discovered_knowledge_handles({**execution, 'knowledge_discovery': [
            {**entries[0], 'handle': 'role-reference:software-engineer:unavailable.md'}]})
