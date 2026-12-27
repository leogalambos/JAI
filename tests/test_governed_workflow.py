# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""One-step host workflow preserves actual entity choice and captured returns."""
import json
from pathlib import Path
import subprocess
import sys
import time

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '.ai/runtime/tools'))

from test_governed_dispatch import _ElapsedHarness, _worker_config, _execution
from test_governed_native_batches import _layer_session
from governed_dispatch import DispatchError
import governed_layered as layered
import governed_workflow
import lifecycle as lc


class _GatewayHarness(_ElapsedHarness):
    def _routing_source(self):
        config, _, _ = _worker_config(self.dispatch_directory / 'gateway-worker', self,
            {'owner': self.owner(work_kind='integration')}, mode='information')
        self.route_executions['setter'] = _execution(config['workers'][0])
        return super()._routing_source()


@pytest.fixture
def gateway(tmp_path, monkeypatch):
    host = _GatewayHarness(tmp_path / 'engagement', monkeypatch, engagement='one-step-workflow')
    host.dispatch_directory, host.dispatch_case, host.dispatch_mode = tmp_path, 'workflow-gateway', None
    host.bootstrap(include_neighbor=True)
    config, _, _ = _worker_config(tmp_path / 'gateway-worker', host,
        {'owner': host.owner(work_kind='integration')}, mode='information')
    workflow = governed_workflow.Workflow(host.store, config)
    return host, workflow


def test_change_blocked_row_order_requires_an_instruction_and_current_conflict(tmp_path):
    """A serial order conflict needs one attributable, applicable intervention."""
    session = _layer_session(tmp_path, sabsa_row_mode='left-to-right',
                             operator_dependencies={'1': {'what': ['where']}})
    workflow = session.workflow
    state = session.store.read()
    procedure, = state.procedures.values()
    assert state.procedure_next(procedure) == {
        'waiting': 'question_order_conflict', 'questions': ['what'], 'procedure': procedure}
    assert workflow.advance(procedure) == state.procedure_next(procedure)
    waiting = session.next()
    assert waiting['status'] == 'waiting'
    assert waiting['procedure_waits'][0]['questions'] == ['what']
    with pytest.raises(DispatchError) as missing:
        workflow.change_blocked_row_order(procedure, session.store.put_blob(b' '))
    assert missing.value.code == 'P_PROOF'
    instruction = session.store.put_blob(b'Use dependency order for this blocked row.')
    assert workflow.change_blocked_row_order(procedure, instruction)['status'] == 'committed'
    with pytest.raises(DispatchError) as resolved:
        workflow.change_blocked_row_order(procedure, session.store.put_blob(b'Confirm dependency order.'))
    assert resolved.value.code == 'P_STATE'
    reopened = layered.LayeredSession.open(session.locator)
    offered = reopened.next()
    state = reopened.store.read()
    assert {state.resolve(member['assignment'])['owner']['question'] for member in offered['members']} == {'who', 'where'}
    with pytest.raises(lc.ERROR, match='Cyclic'):
        lc._row_policy('deterministic', {'1': {'what': ['how']}})


@pytest.mark.contract
def test_generic_authoring_contract_rows_preserve_only_explicit_hard_prerequisites():
    """A generic profile may declare a graph incompatible with SABSA defaults."""
    declared = {'1': {'what': ['how']}}
    policy = lc._row_policy(None, declared, include_sabsa_defaults=False)

    assert policy['mode'] == 'deterministic'
    assert policy['rows']['1']['what'] == ['how']
    assert all(not edges for question, edges in policy['rows']['1'].items() if question != 'what')
    assert lc._row_policy(None, None, include_sabsa_defaults=False) is None
    with pytest.raises(lc.ERROR, match='Cyclic'):
        lc._row_policy(None, {'1': {'what': ['how'], 'how': ['what']}}, include_sabsa_defaults=False)


def test_layer_gateway_one_step_runs_actual_selection_then_local_work(gateway):
    host, workflow = gateway
    entry = workflow.entry(host.scope, 'service-controls',
        [{'metric': 'elapsed_ms', 'unit': 'ms', 'ceiling': 60000}], int(time.time() * 1000) + 240000)
    reference = entry['assignment']
    state = host.store.read()
    assignment = state.resolve(reference, 'assignment')
    assert assignment['owner'] == host.owner(work_kind='integration')
    assert assignment['routing'] == {'policy': host.routing_policy}
    assert state.capability_policy(host.profile) == {'ref': host.routing_policy, 'use_scope': host.scope}
    preview = workflow.preview(reference)
    assert 'software-engineer' in preview['specialties']
    assert 'internal-it-auditor' in preview['specialties']
    selected = workflow.run(reference, 'selection')
    assert selected['completion']['status'] == 'committed', selected
    state = host.store.read()
    choice = next(ref for ref in selected['completion']['receipt']['created_versions']
                  if state.versions[ref['version_id']]['kind'] == 'delivery.decision')
    assert lc.version_id(state.versions[choice['version_id']]) == choice['version_id']
    result = workflow.run(reference, 'work', selection=choice)
    assert result['completion']['status'] == 'committed', result
    state = host.store.read()
    assert state.assignment_states[reference['version_id']] == 'open'
    terminal = state.transactions[-1]['return_artifact']
    assert terminal is not None
    returns = [json.loads(raw) for raw in terminal.values()]
    assert all(lc.blob(raw.encode('utf-8')) == identifier for identifier, raw in terminal.items())
    returned = next(item for item in returns if item['assignment'] == reference)
    assert state.resolve(returned['context'], 'context')['assignment'] == reference
    assert state.resolve(returned['context'], 'context')['execution'] == {'phase': 'work', 'selection': choice}
    assert any(intent['message_type'] == 'information_request' for intent in returned['intents'])
    assert not any(value['kind'] == 'delivery.product' for value in state.versions.values())


def test_issue_bounds_one_process_lease_without_launching_and_rejects_phase_confusion(gateway):
    host, workflow = gateway
    deadline = int(time.time() * 1000) + 120000
    entry = workflow.entry(host.scope, 'service-controls',
        [{'metric': 'elapsed_ms', 'unit': 'ms', 'ceiling': 60000}], deadline)
    issued = workflow.issue(entry['assignment'], 'selection')
    state = host.store.read()
    context = state.resolve(issued['context'], 'context')
    assert context['assignment'] == entry['assignment']
    assert context['execution'] == {'phase': 'selection'}
    assert context['expires_at_ms'] <= deadline
    assert state.run_states[context['run_id']] == 'issued'
    assert state.invocations[context['run_id']]['state'] == 'issued'
    details = state.run_details[context['run_id']]
    assert 0 < details['limits'][0]['ceiling'] <= 60000
    assert state.usage[(host.scope, 'elapsed_ms', 'ms')]['reserved'] == details['limits'][0]['ceiling']
    before = host.path.read_bytes()
    for phase, selection in [('work', None), ('selection', entry['assignment']), ('invalid', None)]:
        with pytest.raises(lc.ERROR) as failure:
            workflow.issue(entry['assignment'], phase, selection)
        assert failure.value.code == 'P_SCHEMA'
        assert host.path.read_bytes() == before


def test_process_executable_keeps_historical_journal_read_only(tmp_path):
    """The released process CLI rejects work on an enrolled generic journal."""
    process = Path(governed_workflow.__file__)
    layered.LayeredSession.create(tmp_path, 'historical', b'Generic task.', 'claude', 'generic')
    journal = tmp_path / 'historical.jsonl'
    before = journal.read_bytes()
    result = subprocess.run(
        [sys.executable, str(process), '--store', str(journal), '--engagement', 'historical',
         '--config', str(tmp_path / 'unused.json'), 'step'], capture_output=True, text=True, timeout=15,
    )
    assert result.returncode == 1
    assert 'retired' in json.loads(result.stdout)['message']
    assert journal.read_bytes() == before



def test_process_entry_cli_omits_aggregate_bounds_but_issues_a_finite_context(tmp_path, monkeypatch, capsys):
    import json
    from test_governed_local_budget import _UncappedHarness, _workflow
    host = _UncappedHarness(tmp_path / 'entry-cli', monkeypatch)
    host.bootstrap(include_neighbor=True)
    workflow = _workflow(host)
    config = tmp_path / 'entry-host-config.json'
    config.write_text(json.dumps(workflow.dispatcher.config))
    assert governed_workflow.main(['--store', str(host.path), '--engagement', host.engagement,
        '--config', str(config), 'entry', '--scope', host.scope, '--work-item', 'service-controls']) == 0
    entered = json.loads(capsys.readouterr().out)
    record = host.store.read().resolve(entered['assignment'], 'assignment')
    assert record['limits'] == [] and record['deadline_ms'] is None
    issued = workflow.issue(entered['assignment'], 'selection')
    context = host.store.read().resolve(issued['context'], 'context')
    assert type(context['expires_at_ms']) is int
    assert context['expires_at_ms'] > int(time.time() * 1000)
    assert host.store.read().local_budget_status(entered['assignment'])['deadline_ms'] is None
    current = host.store.read().local_budget_status(entered['assignment'])
    instruction = host.store.put_blob(b'Actual fixture operator: stop only this local unit.')
    workflow.stop_local_budget(current['unit_id'], current['revision'], 'unit',
                               'Stop this one unit without claiming remote termination.', instruction)
    state = host.store.read()
    assert state.local_budget_status(entered['assignment'])['state'] == 'terminated'
    assert state.run_states[context['run_id']] == 'issued'
    assert state._status(entered['assignment'], host.scope)['validity'] == 'valid'
    assert not any(event['kind'] in {'accept', 'release'} for event in state.events)
    before = host.path.read_bytes()
    with pytest.raises(ValueError) as denied:
        workflow.issue(entered['assignment'], 'selection')
    assert denied.value.code == 'P_STATE'
    assert host.path.read_bytes() == before
    unrelated, _ = host.assignment('unrelated-cli-work', 'setter', owner=host.owner(work_item='foreign-service'))
    assert workflow.issue(unrelated, 'selection')['context'] != issued['context']


def test_readiness_and_expiry_do_not_authorize_or_advance_an_inflight_job(gateway, monkeypatch):
    """Observe a real local lease without dispatch and reject work at the exact cutoff."""
    host, original = gateway
    clock = [int(time.time() * 1000)]
    monkeypatch.setattr(lc.time, 'time', lambda: clock[0] / 1000)
    store = lc.Store(host.path, host.engagement)
    workflow = governed_workflow.Workflow(store, original.dispatcher.config)
    entered = workflow.entry(host.scope, 'service-controls',
                             [{'metric': 'elapsed_ms', 'unit': 'ms', 'ceiling': 60000}],
                             clock[0] + 240000)
    assignment = entered['assignment']
    before = host.path.read_bytes()
    facts = workflow.ready(host.scope)
    assert len(facts) == 1 and facts[0]['assignment'] == assignment
    assert facts[0]['ready'] and facts[0]['phase'] == 'selection'
    assert workflow.ready('foreign-scope') == []
    assert workflow.preview(assignment)['assignment'] == assignment
    assert workflow.attempt_status(assignment)['outcome'] is None
    with pytest.raises(lc.ERROR) as malformed:
        workflow.drive(True, host.scope)
    assert malformed.value.code == 'P_BUDGET'
    assert host.path.read_bytes() == before

    issued = workflow.issue(assignment, 'selection')
    reference = issued['context']
    state = store.read()
    context = state.resolve(reference, 'context')
    assert context['ready_basis'] == facts[0]['basis']
    assert state.ready_basis(assignment) == context['ready_basis']
    routed = state.assignment_routing(state.resolve(assignment, 'assignment'))
    assert routed['policy_use'] == {'ref': host.routing_policy, 'use_scope': host.scope}
    execution = state.context_execution(context)
    assert execution['phase'] == 'selection' and execution['allowed_operations'] == ['read']
    execution['allowed_operations'].clear()
    assert state.context_execution(context)['allowed_operations'] == ['read']
    clock[0] = context['expires_at_ms'] - 1
    assert state.execution_eligible(reference, at_ms=clock[0])
    clock[0] += 1
    with pytest.raises(lc.ERROR) as expired:
        state.execution_eligible(reference, at_ms=clock[0])
    assert expired.value.code == 'P_STATE'
    with pytest.raises(lc.ERROR) as foreign:
        state.resolve(dict(assignment, engagement='foreign'), 'assignment')
    assert foreign.value.code == 'P_CONTEXT'

    pinned = host.path.read_bytes()
    waiting = workflow.step(host.scope)
    assert waiting['status'] == 'waiting' and not waiting['readiness'][0]['ready']
    assert workflow.drive(1, host.scope) == {**waiting, 'steps': []}
    assert host.path.read_bytes() == pinned
    assert store.read().head == state.head
    # A bare journal has no material reader and must fail closed on historical dependencies.
    with pytest.raises(lc.ERROR, match='historical validation material') as incomplete:
        lc.read(host.path, host.engagement)
    assert incomplete.value.code == 'P_INTEGRITY'
    assert lc.Store(host.path, host.engagement).read().head == state.head
    assert host.path.read_bytes() == pinned


def test_manifest_and_message_identity_bind_exact_scope_without_creating_authority(gateway, monkeypatch):
    """Compare the original admission to recomputed identity and reject cross-scope queries."""
    host, original = gateway
    clock = [int(time.time() * 1000)]
    monkeypatch.setattr(lc.time, 'time', lambda: clock[0] / 1000)
    store = lc.Store(host.path, host.engagement)
    workflow = governed_workflow.Workflow(store, original.dispatcher.config)
    entered = workflow.entry(host.scope, 'service-controls',
                             [{'metric': 'elapsed_ms', 'unit': 'ms', 'ceiling': 60000}],
                             clock[0] + 240000)
    reference = entered['assignment']
    state = store.read()
    record = state.resolve(reference, 'assignment')
    manifest = lc.record_manifest(host.engagement, host.scope, reference['logical_id'], 'assignment', record)
    assert lc.version_id(manifest) == reference['version_id']
    assert lc.version_id(lc.record_manifest(host.engagement, 'foreign', reference['logical_id'],
                                           'assignment', record)) != reference['version_id']
    with pytest.raises(lc.ERROR) as malformed:
        lc.record_manifest(host.engagement, host.scope, reference['logical_id'],
                           'assignment', dict(record, unknown=True))
    assert malformed.value.code == 'P_SCHEMA'

    message = host.message('record_proposal', {'record_type': 'assignment',
                                               'logical_id': reference['logical_id'], 'record': record})
    assert lc.message_id(message) == message['message_id']
    assert lc.message_id(dict(message, message_id='0' * 64)) == message['message_id']
    assert lc.message_id(dict(message, scope='foreign')) != message['message_id']
    before = host.path.read_bytes()
    query = {'protocol': lc.PROTOCOL, 'assessment_scope': host.scope,
             'subject': dict(reference, engagement='foreign')}
    with pytest.raises(lc.ERROR) as foreign:
        store.current_basis(query)
    assert foreign.value.code == 'P_SCOPE'
    assert host.path.read_bytes() == before


def test_review_closure_and_current_assessment_are_distinct_from_permission(tmp_path, monkeypatch):
    """Observe a real review and prove that its exact closure alone grants no permission."""
    from governed_fixtures import GovernedHarness
    from governed_scheduling_fixtures import workflow as fixture_workflow

    host = GovernedHarness(tmp_path, monkeypatch, engagement='unsigned-review-boundary')
    host.bootstrap()
    _, subject, review = host.qualified_answer(suffix='qualified-without-permission')
    store = lc.Store(host.path, host.engagement)
    workflow = governed_workflow.Workflow(store, fixture_workflow(host).dispatcher.config)
    state = store.read()
    record = state.resolve(review, 'assessment')
    assignment = state.resolve(record['assignment'], 'assignment')
    closure = state.assessment_closure(subject, record['assignment'])
    assert closure == record['assessed_closure']
    assert {'ref': subject, 'use_scope': host.scope} in closure
    assert {'ref': review, 'use_scope': host.scope} not in closure
    assert host.input_a['version_id'] in state.criteria_requirement_versions(assignment)
    assert state.assignment_feedback(assignment) == []
    with pytest.raises(lc.ERROR) as mismatch:
        state.assessment_closure(subject, review)
    assert mismatch.value.code == 'P_CONTEXT'

    pinned = host.path.read_bytes()
    current = state.evaluate(subject, host.scope)
    assert current['qualified'] and not current['accepted'] and not current['release_eligible']
    assert {'ref': review, 'use_scope': host.scope} in current['proofs']
    point = {'ref': subject, 'use_scope': host.scope}
    status = workflow.status(point)
    assert status['closure_hash'] == current['closure_hash']
    assert not status['complete_layer'] and not status['release_eligible']
    query = {'protocol': lc.PROTOCOL, 'subject': subject, 'assessment_scope': host.scope}
    basis = store.current_basis(query)
    assert basis['eligibility']['qualified'] and not basis['eligibility']['accepted']
    assert basis['closure'] == current['closure']
    assert not store.current_basis(dict(query, assessment_scope='unrelated'))['eligibility']['qualified']

    decision = {'action': 'accept', 'subject': subject, 'closure_hash': current['closure_hash']}
    assert state.assess_output_decision(decision, host.scope)['closure_hash'] == current['closure_hash']
    with pytest.raises(lc.ERROR) as stale:
        state.assess_output_decision(dict(decision, closure_hash='0' * 64), host.scope)
    assert stale.value.code == 'P_PROOF'
    with pytest.raises(lc.ERROR) as premature:
        state.assess_output_decision(dict(decision, action='release', acceptance=review), host.scope)
    assert premature.value.code == 'P_PROOF'
    with pytest.raises(lc.ERROR) as reserved:
        workflow.prepare_decision(decision, host.scope)
    assert reserved.value.code == 'P_SCOPE'
    with pytest.raises(lc.ERROR) as forged:
        workflow.submit_decision({'message_type': 'decision', 'payload': decision})
    assert forged.value.code == 'P_SCOPE'
    assert host.path.read_bytes() == pinned


def test_controller_cannot_promote_an_input_to_an_episode_or_handoff(gateway):
    """Check that structural ingress and policy previews cannot fabricate an assignment."""
    host, original = gateway
    store = lc.Store(host.path, host.engagement)
    workflow = governed_workflow.Workflow(store, original.dispatcher.config)
    state = store.read()
    before = host.path.read_bytes()
    source = {'ref': host.input_a, 'use_scope': host.scope}
    with pytest.raises(lc.ERROR):
        workflow.local_entry(source, 'receiver')
    with pytest.raises(lc.ERROR):
        workflow.handling_entry(host.input_a, 'collect')
    message = host.message('record_proposal', {'logical_id': 'foreign-input',
                          'record_type': 'source', 'record': state.resolve(host.input_a, 'source')})
    digest = state.policy_digest(message)
    assert digest == state.policy_digest(dict(message, request_id='unrelated-request'))
    with pytest.raises(lc.ERROR) as wrong_profile:
        state.policy_digest(dict(message, profile=host.input_a))
    assert wrong_profile.value.code == 'P_CONTEXT'
    with pytest.raises(lc.ERROR) as origin:
        state.derive(message, {'kind': 'controller', 'id': 'foreign'}, message['issued_at_ms'])
    assert origin.value.code == 'P_ORIGIN'
    assert host.path.read_bytes() == before


def test_content_policy_and_public_projection_are_read_only(tmp_path, monkeypatch):
    """Use a scoped semantic product to check policy identity and projection privacy."""
    from test_governed_sabsa_runtime import CANARY, ContentHarness
    from governed_scheduling_fixtures import workflow as fixture_workflow

    host = ContentHarness(tmp_path, monkeypatch, engagement='private-semantic-projection')
    host.bootstrap(include_neighbor=True)
    _, subject = host.deliver_content('private-projection', private=True)
    store = lc.Store(host.path, host.engagement)
    workflow = governed_workflow.Workflow(store, fixture_workflow(host).dispatcher.config)
    state = store.read()
    before = host.path.read_bytes()
    assert state.content_policy(host.profile) == {'ref': host.semantic_policy_ref, 'use_scope': host.scope}
    point = {'ref': subject, 'use_scope': host.scope}
    public = workflow.content_views(point, audience='public')
    assert public['report']['status'] == 'incomplete'
    assert not public['publication']['eligible']
    assert CANARY not in json.dumps(public)
    assert workflow.content_status(point, audience='public') == public['report']
    assert host.path.read_bytes() == before
