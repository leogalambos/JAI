# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Offline native admission tests with an actual, disposable governed journal."""
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '.ai/runtime/tools'))
import governed_layered as layered
import governed_native as native
import lifecycle as lc


def test_foreign_start_cannot_claim_prepared_call_or_expose_work(tmp_path):
    """The wrong transport cannot claim work or alter the durable prepared descriptor."""
    session, created = layered.LayeredSession.create(
        tmp_path, 'native-guard', b'Identify recovery requirements.', 'codex', 'recovery',
        single_member=True)
    offered = session.next()
    assert offered['status'] == 'invoke'
    invocation = offered['invocation_id']
    prepared = session.prepare(invocation)
    assert prepared['invocation'] == offered['prepared']['invocation']
    consumer = native.NativeSession(session.store, session.workflow.dispatcher.config)
    before = consumer.status(invocation)
    assert before['state'] == 'prepared' and before['handle'] is None
    head = session.store.read().head
    with pytest.raises(ValueError, match='exact prepared provider'):
        consumer.start(invocation, 'claude', 'foreign-handle', {'observed': 'Synthetic input.'})
    assert consumer.status(invocation) == before
    assert session.store.read().head == head
    with pytest.raises(ValueError, match='singleton'):
        consumer.enable_worker_content()
    assert consumer.prepare(invocation)['invocation'] == prepared['invocation']
    assert session.checkpoint()['head'] == head
    assert session.checkpoint()['roots'] == [created['entry']['assignment']]


def test_singleton_and_gateway_rejections_leave_the_layered_journal_intact(tmp_path):
    """A submitted request supplies neither an adjacent interface nor an escalation mandate."""
    session, created = layered.LayeredSession.create(
        tmp_path, 'gateway-guard', b'Identify recovery requirements.', 'codex', 'recovery',
        single_member=True)
    reference = created['inputs']['request']
    point = {'ref': reference, 'use_scope': 'default'}
    head = session.store.read().head
    with pytest.raises(lc.ERROR, match='exactly one grant') as batch:
        layered.LayeredSession.issue_batch(session, [])
    assert batch.value.code == 'P_SCOPE'
    with pytest.raises(lc.ERROR, match='wrong type') as handoff:
        layered.LayeredSession.local_entry(session, point, 'receiver')
    assert handoff.value.code == 'P_CONTEXT'
    with pytest.raises(lc.ERROR, match='recorded escalation episode') as episode:
        layered.LayeredSession.handling_entry(session, reference, 'resolve')
    assert episode.value.code == 'P_CONTEXT'
    assert session.store.read().head == head


def test_claude_print_requires_a_fresh_qualified_route(tmp_path):
    """An unqualified print request leaves the prepared call available for qualification."""
    session, _ = layered.ClaudeLayeredSession.create(
        tmp_path, 'print-guard', b'Identify recovery requirements.', 'claude', 'recovery',
        single_member=True)
    invocation = session.next()['invocation_id']
    before = session.status(invocation)
    assert before['state'] == 'prepared'
    head = session.store.read().head
    transport = session.claude_transport
    result = session.claude_print(invocation)
    assert result['status'] == 'reconcile'
    assert 'fresh prequalified' in result['reason']
    assert session.claude_transport is transport
    assert session.status(invocation) == before
    assert session.store.read().head == head


def test_pending_work_blocks_revision_and_cannot_be_exported(tmp_path):
    """A pinned selection and pending invocation survive rejected change and export attempts."""
    examples = ROOT / '.ai/runtime/frameworks/examples'
    session, _ = layered.LayeredSession.create(
        tmp_path, 'revision-guard', b'Assess the pilot service.', 'codex', 'pilot',
        single_member=True, sabsa=True, sabsa_row_mode='left-to-right',
        framework_selection=(examples / 'native.json').read_bytes())
    offered = session.next()
    snapshot = session.methodology()
    assert snapshot['lock']['digest']
    with pytest.raises(lc.ERROR, match='Reconcile outstanding native work'):
        session.propose_methodology((examples / 'customer.json').read_bytes(),
                                    expected_head=snapshot['head'],
                                    previous=snapshot['source']['version_id'],
                                    reason='Synthetic tolerance revision', evidence=['request'])
    destination = tmp_path / 'result'
    with pytest.raises(ValueError, match='Expected one completed'):
        session.export_result(destination, 'pilot')
    assert not destination.exists()
    assert session.methodology() == snapshot
    assert session.next()['invocation_id'] == offered['invocation_id']


def test_keyless_purpose_mismatch_never_prepares_or_submits_a_decision(tmp_path, monkeypatch):
    """Reject an acceptance disguised as a change before enrollment or package creation."""
    session, _ = layered.LayeredSession.create(
        tmp_path, 'purpose-guard', b'Assess a service boundary.', 'codex', 'boundary')
    head = session.store.read().head
    monkeypatch.setattr(layered.operator, 'trusted_key', lambda purpose: pytest.fail('unexpected key lookup'))
    with pytest.raises(lc.ERROR, match='exact enrolled purpose'):
        layered.prepare_human_package(session.store, {'action': 'accept'}, 'delivery-change')
    with pytest.raises(lc.ERROR, match='exact enrolled purpose'):
        session.prepare_human({'action': 'release'}, 'delivery-accept')
    assert not (tmp_path / 'purpose-guard.human').exists()
    assert session.store.read().head == head
    assert session.human_handoff()['authority_granted'] is False


def test_integrator_admits_only_six_distinct_reviewed_inputs():
    """Only the integration task accepts a complete set of distinct reviewed versions."""
    import governed_native_provider as provider

    reviews = [{'version_id': f'answer-{number}'} for number in range(6)]
    assignment = {'responsibility': 'integrator', 'procedure_task': {'path': '/integration_task'},
                  'inputs': [{'slot_id': 'reviewed_answers', 'refs': reviews}]}
    assert provider.assigned_reviewed_answers(assignment) == reviews
    assert provider.assigned_reviewed_answers({**assignment, 'responsibility': 'reviewer'}) is None
    assert provider.assigned_reviewed_answers({**assignment, 'procedure_task': None}) is None
    for refs in (reviews[:-1], [*reviews[:-1], reviews[0]], [*reviews, {'version_id': 'extra'}]):
        incomplete = {**assignment, 'inputs': [{'slot_id': 'reviewed_answers', 'refs': refs}]}
        assert provider.assigned_reviewed_answers(incomplete) is None


def test_native_routes_cannot_cross_direct_api_enrollment():
    """A captured direct API route cannot be substituted by another provider or native carrier."""
    import governed_routing as routing

    assert routing.execution_route_allowed('openai-api', 'openai-api')
    assert not routing.execution_route_allowed('anthropic-api', 'openai-api')
    assert not routing.execution_route_allowed('codex', 'openai-api')
    assert not routing.execution_route_allowed('openai-api', 'codex')
    assert routing.execution_route_allowed('claude', 'codex')


def test_scope_and_reference_grants_are_specific_to_the_owner_and_phase():
    """Distinct question owners and acquisition phases must not share reference grants."""
    import governed_routing as routing

    first = {'work_item': 'backup', 'layer': 1, 'question': 'what'}
    second = {**first, 'question': 'why'}
    assert routing.procedure_scope_id(first) != routing.procedure_scope_id(second)
    assert routing.question_knowledge_scope_id(first) != routing.question_knowledge_scope_id(second)
    assert routing.question_knowledge_scope_id(first) != routing.procedure_scope_id(first)
    descriptor = {'reference_blobs': {'author': {'guide.md': 'a' * 64, 'other.md': 'b' * 64},
                                       'reviewer': {'private.md': 'c' * 64}}}
    execution = {'phase': 'work', 'allowed_operations': ['read'], 'specialties': ['author'],
                 'snapshot': {'descriptor': descriptor}, 'excluded_references': {'author': ['other.md']}}
    assert routing.deferred_reference_handles(execution) == {'role-reference:author:guide.md': 'a' * 64}
    assert routing.deferred_reference_handles({**execution, 'phase': 'selection'}) == {}
    assert routing.deferred_reference_handles({**execution, 'allowed_operations': ['propose']}) == {}
