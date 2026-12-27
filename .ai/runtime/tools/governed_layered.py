#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
# https://www.egothor.org
"""Native layered front door over the existing Store, scheduler and effect broker.

Session files locate an exact host enrollment. They contain no workflow state,
permissions, acceptance or cached journal head. Semantic work belongs to the
actual local producer; this module prepares transport and structural metadata.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import uuid

import governed_delivery as wire
from governed_dispatch import Dispatcher
import governed_native as native
import governed_telemetry as telemetry
import governed_native_provider as provider
import governed_routing as routing
import lifecycle as lc
import operator_actions as operator

LOCATOR = 'jai.layered-session/1'
UNRESOLVED_INVOCATION_STATES = frozenset({'issued', 'prepared', 'running', 'uncertain'})
OPERATIONS = {
    'next': ('scope', 'speculation'), 'checkpoint': ('scope',),
    'entry': ('scope', 'work_item', 'limits', 'deadline_ms'),
    'local_entry': ('handoff', 'phase', 'acceptance'),
    'handling_entry': ('episode', 'task', 'layer'),
    'output_status': ('subject',), 'human_handoff': ('episode', 'scope'),
    'prepare_human': ('payload', 'purpose', 'scope'),
    'stencil': ('context', 'record_type', 'logical_id', 'fields', 'uses'),
}


def _digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _completed_results(state, scope, layer=6):
    """Find current integration results for the selected scope and layer."""
    for (_, use_scope), reference in state.procedures.items():
        if use_scope != scope or state._status(reference, scope) != {'validity': 'valid', 'applicable': True}:
            continue
        integration = state.procedure_steps.get(reference['version_id'], {}).get('integrate')
        if not integration:
            continue
        subject, = integration['resolved']
        record = state.resolve(subject, 'product')
        if record['owner']['layer'] == layer and state._governing_input(state._point(subject, scope), live=True):
            yield subject, record
    if layer == 1 and (question := state._entry_question(scope)) is not None:
        for (use_scope, _), subject in state.selections.items():
            if use_scope != scope or state.versions[subject['version_id']]['kind'] != 'delivery.product':
                continue
            record = state.resolve(subject, 'product')
            if (record['product_kind'] == 'answer' and record['owner']['layer'] == 1
                    and record['owner']['question'] == question
                    and state._governing_input(state._point(subject, scope), live=True)):
                yield subject, record


def _progress(state, scope, budgets, readiness):
    """Project operator progress from current Store facts without reassessment."""
    units = {}
    for unit in budgets:
        if unit['applicable']:
            owner = unit['owner']
            units.setdefault((owner['work_item'], owner['layer'], owner['question']), []).append(unit)
    selected = {}
    for (use, _), reference in state.selections.items():
        if use != scope or state.versions[reference['version_id']]['kind'] != 'delivery.product':
            continue
        product = state.resolve(reference, 'product')
        owner = product['owner']
        if product['product_kind'] == 'answer' and state._governing_input(state._point(reference, scope), live=True):
            selected.setdefault((owner['work_item'], owner['layer'], owner['question']), {})[
                reference['version_id']] = reference
    integration = {}
    for (_, use), reference in state.procedures.items():
        if use != scope or state._status(reference, scope) != {'validity': 'valid', 'applicable': True}:
            continue
        plan = state.resolve(reference)['message']['payload']
        if plan['kind'] == 'layer':
            owner = state.resolve(plan['assignment'], 'assignment')['owner']
            steps = state.procedure_steps.get(reference['version_id'], {})
            integration[(owner['work_item'], owner['layer'], None)] = steps
    open_episodes = [episode for episode in state.episodes.values()
                     if state.escalations.get(episode['root']['version_id']) == 'open']
    blocked_layers = {episode['layer'] for episode in open_episodes if episode['scope'] == scope}
    blocked_rows = set()
    if open_episodes:
        for item in readiness:
            reference = item['assignment']
            if state.assignment_states.get(reference['version_id']) not in {'open', 'paused'}:
                continue
            assignment = state.resolve(reference, 'assignment')
            if state._blocking_episodes(reference, assignment):
                owner = assignment['owner']
                blocked_rows.add((owner['work_item'], owner['layer'], owner['question']))
    now = int(time.time() * 1000)
    rows = []
    reached = units.keys() | selected.keys() | integration.keys() | blocked_rows
    for work_item, layer in sorted({key[:2] for key in reached}):
        for question in (*provider.QUESTIONS, None):
            key = work_item, layer, question
            result = list(selected.get(key, {}).values())
            steps = integration.get(key, {})
            bundle = None
            if 'integrate' in steps:
                reference, = steps['integrate']['resolved']
                if state._governing_input(state._point(reference, scope), live=True):
                    bundle = reference
            if 'handoff' in steps:
                handoff, = steps['handoff']['resolved']
                if state._status(handoff, scope)['validity'] in {'invalid', 'revoked'}:
                    steps = {name: step for name, step in steps.items() if name not in {'handoff', 'next_layer'}}
                elif 'next_layer' in steps and not state._governing_input(state._point(handoff, scope), live=True):
                    steps = {name: step for name, step in steps.items() if name != 'next_layer'}
            row = _progress_row(units.get(key, []), len(result) == 1, steps if bundle else {},
                                layer in blocked_layers or key in blocked_rows, state.invocations, now)
            row.update(work_item=work_item, layer=layer, dimension=question)
            if len(result) == 1:
                row['result_ref'] = result[0]
                summary = state.resolve(result[0], 'product').get('display_summary')
                if summary:
                    row['display_summary'] = summary
            elif bundle:
                row['result_ref'] = bundle
            rows.append(row)
    return rows


def _progress_row(units, selected, steps, conflict, invocations, now):
    """Describe the latest operational stage and independently tracked work states."""
    progress = [run for unit in units for run in unit['progress']]
    runs = {(run['responsibility'], run['phase']): run for run in progress}
    candidate = runs.get(('author', 'work'), runs.get(('integrator', 'work'), {}))
    review = runs.get(('reviewer', 'work'), runs.get(('integration_reviewer', 'work'), {}))
    pending = next((item for unit in units for item in unit['pending']), None)
    stage = units[-1]['stage'] if units else 'planning'
    row = {'stage': stage, 'disposition': 'pending', 'wait_reason': None,
           'next_action': 'advance-owner-procedure', 'result_ref': None,
           'candidate_state': candidate.get('state'), 'review_state': review.get('state')}
    if pending:
        run = next(run for run in progress if run['run_id'] == pending['run_id'])
        invocation = invocations.get(pending['invocation_id'])
        expired = invocation is not None and invocation['deadline_ms'] <= now
        row.update(stage=run['responsibility'] + ':' + run['phase'],
                   disposition=pending['physical_state'] or run['state'],
                   wait_reason='native-grant-expired' if expired else 'native-observation-pending',
                   next_action='inspect-invocation', invocation_id=pending['invocation_id'])
    elif selected:
        row.update(stage='answer-selection', disposition='selected', next_action='continue-layer')
    elif conflict:
        row.update(stage='escalation', disposition='paused', wait_reason='open-escalation',
                   next_action='inspect-escalation')
    elif any(unit['due'] or unit['state'] in {'paused', 'terminated'} for unit in units):
        row.update(disposition='paused', wait_reason='local-budget-unavailable',
                   next_action='inspect-local-budget')
    elif 'next_layer' in steps:
        row.update(stage='handoff', disposition='accepted', next_action='continue-receiving-layer')
    elif 'handoff' in steps:
        row.update(stage='handoff', disposition='pending', wait_reason='receiving-acceptance-required')
    elif 'integrate' in steps:
        row.update(stage='integration', disposition='reviewed')
    elif any(run['state'] == 'quarantined' for run in runs.values()):
        row.update(disposition='quarantined', wait_reason='no-admissible-return',
                   next_action='inspect-owner-readiness')
    elif any(unit['reworks_used'] for unit in units):
        row.update(stage='rework')
    elif review.get('state') == 'returned':
        row.update(stage='review', wait_reason='owner-disposition-required')
    elif candidate.get('state') == 'returned':
        row.update(stage='candidate', wait_reason='independent-review-required')
    return row


def _inflight(state, scope):
    """Return unresolved member bindings without projecting checkpoint progress."""
    return [{'run_id': run_id, 'context': details['context'], 'state': state.run_states[run_id],
             'native': copy.deepcopy(details.get('native')),
             'pending_effects': [identifier for identifier, request in details.get('broker_requests', {}).items()
                                 if request['status'] == 'pending']}
            for run_id, details in state.run_details.items()
            if details['context']['scope'] == scope and state.run_states[run_id] in {'issued', 'running'}]


def _write_once(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open('xb') as stream:
            stream.write(raw)
    except FileExistsError:
        if operator.regular(path) != raw:
            raise ValueError('Existing session enrollment differs; use an explicit new enrollment') from None


def _save_locator(home, engagement, config, *, versioned=False, single_member=False):
    raw = lc.canonical(config)
    digest = _digest(raw)
    suffix = '.' + digest if versioned else ''
    host = home / (engagement + suffix + '.host.json')
    locator = home / (engagement + suffix + '.session.json')
    _write_once(host, raw)
    value = {'schema_version': LOCATOR, 'engagement': engagement,
             'journal': str(home / (engagement + '.jsonl')),
             'host_config': str(host), 'host_config_digest': digest}
    if single_member:
        value['single_member'] = True
    _write_once(locator, lc.canonical(value))
    return locator


def _requires_l0(state, episode):
    return episode['layer'] == 1 or any(
        event['kind'] == 'relay' and event['payload'].get('episode') == episode['root']
        and event['payload'].get('to_layer') == 0 for event in state.events)


def _l0_notices(state, scope):
    """Project exact open L0 episode references from the current scheduler snapshot."""
    return [{'episode': item['root'], 'package': item['current'], 'scope': scope}
            for item in state.episodes.values()
            if item['scope'] == scope and state.escalations.get(item['root']['version_id']) == 'open'
            and _requires_l0(state, item)]


def capture_project_inputs(paths):
    """Capture explicitly selected project files by workspace-relative name and exact bytes."""
    root = Path.cwd()
    inputs = {}
    for value in paths:
        path = Path(value).absolute()
        try:
            relative = path.relative_to(root)
        except ValueError:
            raise ValueError('Project input must be within the current workspace') from None
        name = relative.as_posix()
        if name in inputs:
            raise ValueError('Duplicate project input: ' + name)
        inputs[name] = operator.regular(path)
    return inputs


class LayeredSession(native.NativeSession):
    """Drive native phases without replacing the governed workflow or its state."""

    def __init__(self, store, config, locator, *, single_member=False, telemetry_sink=None):
        """Keep one warm Store and a nonauthoritative enrollment locator.

        Args:
            store: Existing sole engagement Store.
            config: Explicit current host enrollment, validated by Dispatcher.
            locator: Machine-generated locator path for a later cold resume.
            single_member: Require one exact Store grant per physical invocation.
            telemetry_sink: Optional injected host timeline; defaults to the journal sibling.
        Raises:
            ValueError, OSError: Enrollment or journal is unavailable or invalid.
        """
        sink = telemetry_sink if telemetry_sink is not None else telemetry.Telemetry(store.path.with_suffix('.telemetry.jsonl'))
        super().__init__(store, config, telemetry_sink=sink)
        self.locator = Path(locator).resolve()
        self.single_member = single_member

    @classmethod
    def create(cls, home, engagement, task, provider_name, work_item, deadline_ms=None,
               limit_ms=None, criteria=None, config=None, model_config=None, local_budget=None, execution_profile=None, execution_context_policy=None,
               *, single_member=False, sabsa_row_mode=None, question_dependencies=None, sabsa_row_modes=None,
               workflow_policy=None, workflow_scopes=(), knowledge_scopes=(), project_inputs=None, authoring_contract=None,
               entry_question=None, result_spec=None, sabsa=False, sabsa_scope=None, framework_selection=None):
        """Capture an actual request and create the initial L1 structural gateway.

        Args:
            home: Workspace journal/enrollment directory, normally .fabric.
            engagement: Bounded nontraversing journal identity.
            task: Exact nonempty UTF-8 operator intent bytes.
            provider_name: Explicit native or direct API execution route; creates no model process.
            work_item: Explicit stable outcome identity.
            entry_question: Optional L1 question to run as one setter, author and review.
            result_spec: Optional compiled registered content specification for the L6 artifact.
            sabsa: Enroll the dedicated SABSA profile and validate its cell contract.
            deadline_ms: Explicit optional global stop in milliseconds, otherwise None.
            limit_ms: Explicit optional aggregate elapsed cap, otherwise None.
            criteria: Actual explicit criteria bytes; None reuses task verbatim.
            config: Optional existing host enrollment; None creates read/propose defaults.
            model_config: Existing model-registry override path, if supplied.
            execution_profile: Explicit operational profile for this new run only.
            execution_context_policy: Validated context from the session selection;
                captured at new entry and preserved by cold resume.
            single_member: Require singleton physical issuance for the selected carrier.
            sabsa_row_mode: Optional operator-selected ordering mode for SABSA rows.
            question_dependencies: Explicit additional hard prerequisites keyed by layer and question.
            sabsa_row_modes: Optional ordering mode overrides keyed by layer.
            workflow_policy: Exact reviewed workflow policy bytes for initial enrollment only.
            authoring_contract: Optional exact 36-cell authoring contract bytes for initial enrollment.
            sabsa_scope: Optional exact explicit SABSA scope and obligation specification.
            framework_selection: Optional explicit UTF-8 methodology selection bytes for new SABSA enrollment.
            workflow_scopes: Explicitly supplied exact workflow question-scope bytes for initial enrollment.
            knowledge_scopes: Explicitly supplied standalone question-scope bytes for initial enrollment.
            project_inputs: Optional explicit mapping from relative file names to source bytes.
            local_budget: Optional iteration_ms/max_reworks configuration, defaulting
                to ten minutes per local iteration and three actual reworks.
        Returns:
            Warm session and exact initial recording receipt/references.
        Raises:
            ValueError, ProtocolError, OSError: Invalid inputs, existing engagement,
                enrollment collision or ordinary core admission rejection.
        """
        if (not isinstance(engagement, str) or not engagement or len(engagement) > 128
                or engagement in {'.', '..'} or any(char in engagement for char in '/\\')):
            raise ValueError('Bounded nontraversing engagement identity required')
        framework_lock = None
        if framework_selection is not None:
            if not sabsa or not isinstance(framework_selection, bytes):
                raise ValueError('Framework selection requires dedicated SABSA enrollment and exact JSON bytes')
            import governed_framework
            framework_lock = governed_framework.resolve_selection(framework_selection)
        if sabsa:
            if entry_question is not None:
                raise ValueError('SABSA requires the full matrix')
            if authoring_contract is not None:
                routing.validate_sabsa_contract(authoring_contract)
            sabsa_row_mode = 'deterministic' if sabsa_row_mode is None else sabsa_row_mode
            if (sabsa_row_mode not in routing.SABSA_ROW_MODES or sabsa_row_modes is not None
                    and (not isinstance(sabsa_row_modes, dict)
                         or any(mode not in routing.SABSA_ROW_MODES for mode in sabsa_row_modes.values()))):
                raise ValueError('SABSA supports deterministic and left-to-right row ordering')
        if provider_name in {'openai-api', 'anthropic-api'}:
            single_member = True
        row_policy = lc._row_policy(
            sabsa_row_mode, question_dependencies, sabsa_row_modes,
            include_sabsa_defaults=(authoring_contract is None or sabsa_row_mode is not None or sabsa_row_modes is not None))
        home = Path(home).resolve()
        store = lc.Store(home / (engagement + '.jsonl'), engagement)
        if store.read().initialized:
            raise ValueError('Existing engagement requires resume; startup never replaces history')
        limits = [] if limit_ms is None else [{'metric': 'elapsed_ms', 'unit': 'ms', 'ceiling': limit_ms}]
        supplied = copy.deepcopy(config) if config is not None else {
            'protocol': 'jai.host-dispatch/1', 'workers': [], 'destinations': [], 'tools': [],
            'limits': {'packet_bytes': 2097152, 'total_bytes': 8388608}}
        # Persist only enrollment before journal ingress, so interruption cannot
        # leave a committed engagement requiring a handwritten resume config.
        import governed_dispatch
        governed_dispatch.Dispatcher(store, supplied)
        locator = _save_locator(home, engagement, supplied, versioned=config is not None, single_member=single_member)
        initialized = provider.bootstrap(store, task, task if criteria is None else criteria,
            provider_name, work_item, limits, deadline_ms, model_config,
            destinations=supplied['destinations'], tools=supplied['tools'],
            packet_bytes=supplied['limits']['packet_bytes'], total_bytes=supplied['limits']['total_bytes'],
            local_budget=local_budget, project=home.parent, execution_profile=execution_profile,
            execution_context_policy=execution_context_policy, sabsa_row_policy=row_policy,
            workflow_policy=workflow_policy, workflow_scopes=workflow_scopes, knowledge_scopes=knowledge_scopes,
            project_inputs=project_inputs,
            authoring_contract=authoring_contract, entry_question=entry_question, result_spec=result_spec,
            sabsa=sabsa, sabsa_scope=sabsa_scope, framework_lock=framework_lock)
        session = cls(store, supplied, locator, single_member=single_member)
        entry = session.workflow.entry('default', work_item, limits, deadline_ms)
        return session, {'locator': str(locator), 'inputs': initialized['sources'],
            'entry': entry, 'criteria_basis': 'same-verbatim-request' if criteria is None else 'explicit-criteria'}

    @classmethod
    def open(cls, locator, config=None):
        """Cold-load the accepted journal once using the exact pinned enrollment.

        Args:
            locator: Machine-generated session locator; never workflow authority.
            config: Explicit replacement enrollment, otherwise the pinned file.
        Returns:
            A warm session retaining the reconstructed Store across later turns.
        Raises:
            ValueError, ProtocolError, OSError: Changed/missing pinned enrollment,
                malformed locator, unavailable journal or invalid replacement.
        """
        path = Path(locator).resolve()
        value = lc.loads(operator.regular(path))
        expected = {'schema_version', 'engagement', 'journal', 'host_config', 'host_config_digest'}
        if 'single_member' in value and value['single_member'] is True:
            expected.add('single_member')
        if set(value) != expected or value['schema_version'] != LOCATOR:
            raise ValueError('Current layered session locator required')
        raw = None
        if config is None:
            raw = lc.canonical(lc.loads(operator.regular(value['host_config'])))
            if _digest(raw) != value['host_config_digest']:
                raise ValueError('Pinned host enrollment changed; supply an explicit new config')
        store = lc.Store(value['journal'], value['engagement'])
        if Path(value['journal']).resolve() != path.parent / (value['engagement'] + '.jsonl'):
            raise ValueError('Locator must name the same engagement journal used by the fabric CLI')
        enrollment = lc.loads(raw) if config is None else copy.deepcopy(config)
        session = cls(store, enrollment, path, single_member=value.get('single_member', False))
        state = session.store.read()
        if session.single_member and any(len(call['members']) != 1 and call['state'] in UNRESOLVED_INVOCATION_STATES
                                         for call in state.invocations.values()):
            raise ValueError('Single-member carrier cannot resume unresolved multi-member work')
        if config is not None:
            session.locator = _save_locator(path.parent, value['engagement'], enrollment, versioned=True,
                                             single_member=session.single_member)
        session._initial_entry()
        return session

    def _roots(self):
        state = self.store.read()
        return [state._reference(key) for key, value in state.versions.items()
                if value['kind'] == 'delivery.assignment'
                and value['content']['record']['issued_under'] is None
                and value['content']['record'].get('handling') is None
                and value['content']['record']['owner']['layer'] == 1]

    def _initial_entry(self):
        state = self.store.read()
        if not state.initialized:
            raise ValueError('Startup did not commit inputs; start again with the actual task')
        roots = self._roots()
        policy = state.sources.get(('default', 'role-routing'))
        if roots and policy is not None:
            current = state.resolve(policy, 'source')
            descriptor = lc.loads(self.store._blob(current['material'][0]))
            if 'methodology_revision' in descriptor:
                roots = [ref for ref in roots if state.resolve(ref, 'assignment')['routing']['policy'] == policy]
        if not roots:
            message = state.transactions[0]['operations'][0]['data']['message']
            if message['message_type'] != 'bootstrap':
                raise lc.ERROR('P_CONTEXT', 'Current-format bootstrap is required for initial entry continuation')
            profile = message['payload']['profile']['record']
            self.workflow.entry(message['scope'], message['correlation_id'],
                profile['scheduling']['control_limits'], profile['scheduling']['initial_deadline_ms'])

    def methodology(self, proposal=None, expected_head=None):
        """Inspect the active methodology or recover a pending owner package.

        Args:
            proposal: Optional latest proposal version ID.
            expected_head: Required exact head when preparing a replacement package.
        Returns:
            Private current source identities and methodology or unsigned owner package.
        Raises:
            ProtocolError, OSError: Stale proposal or unavailable material.
        """
        state = self.store.read()
        source = state.sources['default', 'role-routing']
        if proposal is not None:
            if state.head != expected_head or state.provenance[proposal]['sequence'] != len(state.transactions):
                raise lc.ERROR('P_HEAD', 'Only the latest exact proposal can be recovered')
            pending = state._reference(proposal)
            record = state.resolve(pending, 'source')
            descriptor = lc.loads(self.store._blob(record['material'][0]))
            impact = descriptor.get('methodology_revision')
            if not impact or impact['previous'] != source or pending['logical_id'] != 'role-routing':
                raise lc.ERROR('P_CONFLICT', 'Proposal does not replace the current methodology')
            return self._methodology_package(pending, impact)
        record = state.resolve(source, 'source')
        descriptor = lc.loads(self.store._blob(record['material'][0]))
        contract = lc.loads(self.store._blob(descriptor['authoring_contract_blob_id']))
        return {'head': state.head, 'source': source, 'lock': contract.get('methodology', {}).get('lock'),
                'revision': descriptor.get('methodology_revision'),
                'inputs': [ref for (scope, _), ref in state.sources.items()
                           if scope == 'default' and state.resolve(ref, 'source')['source_role'] == 'input']}

    def _methodology_package(self, proposal, impact):
        decision = {'action': 'continue', 'reason': impact['reason'], 'verification_path': proposal,
                    'replacements': [{'previous': impact['previous'], 'replacement': proposal}]}
        return {'proposal': proposal, 'impact': impact,
                'owner_decision': self.prepare_human(decision, 'delivery-change')}

    def propose_methodology(self, selection, *, expected_head, previous, reason, evidence):
        """Propose an exact routing revision and prepare its existing owner decision.

        Args:
            selection: Explicit registry selection bytes.
            expected_head: Current journal head inspected by the operator.
            previous: Current routing source version ID.
            reason: Rationale for changing the methodology.
            evidence: Logical IDs of current supporting input sources.
        Returns:
            Recorded proposal, impact and unsigned delivery-change package.
        Raises:
            ValueError, ProtocolError, OSError: Stale or invalid proposal, missing
                evidence or material, or an unresolved native invocation.
        """
        state = self.store.read()
        source = state.sources['default', 'role-routing']
        if state.head != expected_head or source['version_id'] != previous:
            raise lc.ERROR('P_HEAD', 'Revision requires the exact current head and policy')
        if any(call['state'] in UNRESOLVED_INVOCATION_STATES for call in state.invocations.values()):
            raise lc.ERROR('P_STATE', 'Reconcile outstanding native work before revising methodology')
        references = [state.sources['default', name] for name in evidence]
        replacement, impact = routing.propose_methodology(self.store, state, selection, reason, references)
        _, context = Dispatcher._controller(state, 'default')
        profile = state.resolve(context, 'context')['profile']
        proposal, receipt = self.workflow._record('default', profile, {
            'record_type': 'source', 'logical_id': 'role-routing', 'record': replacement}, state=state)
        return {'receipt': receipt, **self._methodology_package(proposal, impact)}

    @telemetry.planning_boundary
    def next(self, scope='default', speculation=None, *, observed_running=None, max_parallel=1, ready_queue=None, observe_l0=None):
        """Reconcile exposed calls before advancing an owner procedure or issuing work.

        Args:
            scope: Existing approved engagement use scope.
            speculation: Exact existing grant, or None for pessimistic escalation pause.
            observed_running: Trusted parent mapping of invocation IDs to their actual active handles.
                An absent, mismatched or expired binding still requires reconciliation.
            max_parallel: Maximum concurrently observed singleton invocations for this parent.
            ready_queue: Optional parent-owned FIFO of still-ready assignment version IDs.
            observe_l0: Optional observer of open episodes requiring human authority.
        Returns:
            One issued/prepared invocation, honest reconciliation for an already
            exposed or running call, or waiting facts. Logical author/reviewer phases
            never share a physical context and ordinary progress never replays history.
        Raises:
            ProtocolError, ValueError: Current owner procedure, grant or issuance fails.
        """
        observed = {} if observed_running is None else observed_running
        if (type(max_parallel) is not int or not 1 <= max_parallel <= 6
                or not isinstance(observed, dict)
                or any(not isinstance(key, str) or not isinstance(value, str) or not value
                       for key, value in observed.items())
                or ready_queue is not None and not isinstance(ready_queue, list)
                or not self.single_member and (observed or max_parallel != 1 or ready_queue is not None)):
            raise ValueError('Parallel readiness requires a bounded singleton carrier observation')
        state, due = self.workflow._pause_due(self.store.read(), scope)
        notices = due['notices']
        if observe_l0 is not None:
            observe_l0(_l0_notices(state, scope))
        pending_issue = None
        active = 0
        now = int(time.time() * 1000)
        for invocation, physical in state.invocations.items():
            if physical['scope'] != scope:
                continue
            physical_state = physical['state']
            if self.single_member and physical_state in UNRESOLVED_INVOCATION_STATES and len(physical['members']) != 1:
                raise lc.ERROR('P_SCOPE', 'Single-member carrier cannot advance unresolved multi-member work')
            if physical_state in {'prepared', 'uncertain', 'running'}:
                running = physical_state == 'running'
                expired = running and physical['deadline_ms'] <= now
                if running and not expired and observed.get(invocation) == physical.get('handle') and invocation in observed:
                    active += 1
                    continue
                return {'status': 'reconcile',
                        'reason': ('native-invocation-deadline-elapsed' if expired
                                   else 'native-invocation-running' if running
                                   else 'native-invocation-outcome-unconfirmed'),
                        'next_action': ('observe-bound-invocation' if running and not expired
                                        else 'inspect-native-platform-record'),
                        'invocation_id': invocation, 'physical_state': physical_state,
                        'handle': physical.get('handle'), 'deadline_ms': physical['deadline_ms'],
                        'members': copy.deepcopy(physical['members']),
                        'task_name': provider._task_name(invocation), 'operator_notices': notices,
                        'authority_granted': False}
            if physical_state == 'issued' and pending_issue is None:
                pending_issue = invocation, physical
        if active >= max_parallel:
            return {'status': 'waiting', 'reason': 'parallel-capacity',
                    'inflight': _inflight(state, scope), 'operator_notices': notices}
        if max_parallel > 1:
            unclassified = [reference for (assignment_id, use), reference in state.procedures.items()
                            if use == scope
                            and state._status(reference, use) == {'validity': 'valid', 'applicable': True}
                            and state._status(state._reference(assignment_id), use) == {'validity': 'valid', 'applicable': True}
                            and state.resolve(reference)['message']['payload']['kind'] == 'layer'
                            and 'question_dependencies' not in state.resolve(reference)['message']['payload']['specification']
                            and state._assignment_routing(state.resolve(state._reference(assignment_id), 'assignment'),
                                                          live=True)['snapshot']['models'].get('sabsa_row_policy') is None
                            and 'integrate' not in state.procedure_steps.get(reference['version_id'], {})]
            if unclassified:
                return {'status': 'waiting', 'reason': 'unclassified-question-dependencies',
                        'procedures': unclassified, 'inflight': _inflight(state, scope),
                        'operator_notices': notices}
        if pending_issue is not None:
            invocation, physical = pending_issue
            members = copy.deepcopy(physical['members'])
            if physical['deadline_ms'] <= int(time.time() * 1000):
                return {'status': 'reconcile', 'reason': 'issued-grant-expired-before-dispatch',
                        'next_action': 'confirm-not-dispatched', 'invocation_id': invocation,
                        'members': members, 'operator_notices': notices, 'authority_granted': False}
            return {'status': 'invoke', 'invocation_id': invocation, 'members': members,
                    'prepared': self.prepare(invocation), 'operator_notices': notices}
        while True:
            pending = None
            procedure_waits = []
            for (assignment_id, use), reference in sorted(state.procedures.items()):
                if (use != scope or state._status(reference, use) != {'validity': 'valid', 'applicable': True}
                        or state._status(state._reference(assignment_id), use) != {'validity': 'valid', 'applicable': True}):
                    continue
                step = state.procedure_next(reference)
                if 'step' in step:
                    pending = reference, step
                    break
                if (step.get('waiting') in {'question_order_conflict', 'question_prerequisites', 'question_owner_required',
                                            'receiving_evidence_unavailable'}
                        or step.get('reason') == 'integrated_question_basis_changed'):
                    procedure_waits.append(step)
            if pending is None:
                break
            before = state.head
            self.workflow._commit_procedure_step(state, *pending)
            state = self.store.read()
            if state.head == before:
                raise lc.ERROR('P_CONTEXT', 'Ordinary procedure progress did not establish its declared step')
            if observe_l0 is not None:
                observe_l0(_l0_notices(state, scope))
        before = state.head
        state, structured_notices = self._route_structured_returns(state, scope)
        if observe_l0 is not None and state.head != before:
            observe_l0(_l0_notices(state, scope))
        facts = state.readiness(scope, speculation)
        blocked = {(notice['assignment']['version_id'], notice['phase']) for notice in structured_notices}
        ready = [item for item in facts if item['ready']
                 and (item['assignment']['version_id'], item['phase']) not in blocked]
        if self.telemetry is not None and self.telemetry.begin() is not None:
            for item in ready:
                ref = item['assignment']
                assignment = state.resolve(ref, 'assignment')
                self.telemetry.ready(assignment_id=ref['version_id'], phase=item['phase'],
                    basis_id=lc._hash(item['basis']), layer=assignment['owner']['layer'],
                    question=assignment['owner']['question'], responsibility=assignment['responsibility'],
                    scope=scope)
        if ready_queue is not None:
            by_id = {item['assignment']['version_id']: item for item in ready}
            retained = {identifier: None for identifier in ready_queue if identifier in by_id}
            retained.update(dict.fromkeys(by_id))
            ready_queue[:] = retained
            ready = [by_id[identifier] for identifier in ready_queue]
        selected = ready[0] if ready else None
        if selected is None:
            inflight = _inflight(state, scope)
            results = []
            if not inflight:
                layer = 1 if state.sources.get((scope, 'native-entry-question')) else 6
                results = [{'work_item': record['owner']['work_item'], 'layer': layer,
                            'subject': {'ref': ref, 'use_scope': scope}}
                           for ref, record in _completed_results(state, scope, layer)]
            owner_required = not inflight and any(step['waiting'] == 'question_owner_required' for step in procedure_waits)
            return {'status': 'paused' if notices or structured_notices or owner_required else 'waiting', 'readiness': facts,
                    'inflight': inflight, 'operator_notices': notices,
                    **({'completed_results': results} if results else {}),
                    **({'structured_return_notices': structured_notices} if structured_notices else {}),
                    **({'procedure_waits': procedure_waits} if procedure_waits else {})}
        members = [selected]
        if not self.single_member:
            traits = state.invocation_traits(selected['assignment'], selected['phase'], selected['selection'])
            members = [item for item in ready if (item is selected or state.invocation_traits(
                item['assignment'], item['phase'], item['selection']) == traits)]
        jobs = [{'assignment': item['assignment'], 'phase': item['phase'],
                 'selection': item['selection'], 'speculation': speculation} for item in members]
        issued = self.issue_batch(jobs)
        return {'status': 'invoke', **issued, 'prepared': self.prepare(issued['invocation_id']),
                'operator_notices': notices,
                **({'structured_return_notices': structured_notices} if structured_notices else {})}

    def _route_structured_returns(self, state, scope):
        """Route exhausted current phases without reissuing rejected work."""
        notices = []
        for identifier, phase in sorted(state.structured_return_failures):
            reference = state._reference(identifier)
            episode = state.structured_return_episodes.get((identifier, phase))
            opened = episode is not None and state.escalations[episode['version_id']] == 'open'
            rejected = state._structured_failures(reference, phase)
            if not opened and not state._structured_escalation_due(rejected):
                continue
            assignment = state.resolve(reference, 'assignment')
            if (assignment['use_scope'] != scope
                    or state._status(reference, scope) != {'validity': 'valid', 'applicable': True}
                    or state.consumed_basis.get(identifier) == state.ready_basis(reference)):
                continue
            if opened:
                # The admitted package is the immutable evidence of an already open episode.
                material, = state.resolve(episode, 'product')['material']
                notice = lc.loads(self.store._blob(material))
            else:
                notice = state._structured_escalation_facts(reference, phase)
            layer = assignment['owner']['layer']
            if episode is None or state.escalations[episode['version_id']] == 'resolved':
                busy = any(item['scope'] == scope and item['layer'] == layer
                           and state.escalations[item['root']['version_id']] == 'open'
                           for item in state.episodes.values())
                if not busy and state.assignment_states[identifier] == 'open':
                    self.workflow._commit_structured_return_escalation(state, reference, phase)
                    state = self.store.read()
                    episode = state.structured_return_episodes[(identifier, phase)]
                else:
                    episode = None
            notice['episode'] = episode
            notice['next_action'] = 'inspect-escalation' if episode else 'await-available-escalation-route'
            notices.append(copy.deepcopy(notice))

        for notice in notices:
            if notice['episode'] is None:
                continue
            episode = state._episode(notice['episode'])
            if state.escalations[episode['root']['version_id']] != 'open':
                continue
            resolution = episode.get('operational_resolution')
            if resolution is not None:
                notice['owner_resolution'] = resolution
                notice['next_action'] = 'reconcile-owner-resolution'
                continue
            if _requires_l0(state, episode):
                continue
            expires = episode['control_until_ms']
            if expires is not None and expires <= int(time.time() * 1000):
                notice['next_action'] = 'operator-review-expired-escalation-control-window'
                continue
            relay = episode.get('operational_relay')
            proposal = state.handling_entry(episode['root'], 'resolve', relay['to_layer'] if relay else None)
            record = proposal['record']
            manifest = lc.record_manifest(state.engagement, scope, proposal['logical_id'], 'assignment', record)
            if lc.version_id(manifest) not in state.versions:
                self.workflow._record(scope, record['profile'], {'record_type': 'assignment', **proposal})
                state = self.store.read()
        return state, notices

    def issue_batch(self, jobs, bound_ms=None, invocation_id=None):
        """Apply the enrolled carrier constraint before issuing native grants.

        Args:
            jobs: Ready logical jobs with exact assignments, phases and selections.
            bound_ms: Optional finite physical invocation bound.
            invocation_id: Optional exact identity for issuance replay.
        Returns:
            Issued physical invocation and its exact member grants.
        Raises:
            ProtocolError: The carrier or the ordinary workflow denies the batch.
        """
        if self.single_member and (not isinstance(jobs, list) or len(jobs) != 1):
            raise lc.ERROR('P_SCOPE', 'Single-member carrier requires exactly one grant per invocation')
        return super().issue_batch(jobs, bound_ms, invocation_id)

    def prepare(self, invocation):
        """Expose the common durable physical preparation for layered processing.

        Args:
            invocation: Exact previously issued physical identity, singleton or batch.
        Returns:
            The unchanged common native descriptor, with precise member input rights
            and small semantic prompts referencing immutable materials/procedures.
        Raises:
            ProtocolError, ValueError, OSError: Existing preparation requirements fail.
        """
        return super().prepare(invocation)

    def claim_claude_dispatch(self, invocation, route, *, scope_binding=None):
        """Fence actual exposure before returning native args or launching Claude.

        Args:
            invocation: Exact prepared physical call authorized by the foreground or service.
            route: Qualified native or print transport.
            scope_binding: Exact trusted service handle, when a durable scoped intent owns the call.
        Raises:
            ProtocolError: The exact call is already exposed or no longer eligible.
        """
        import governed_codex_carrier as carrier
        if route not in {'native', 'print'}:
            raise ValueError('Unknown Claude dispatch route')
        directory = carrier._canonical_carrier_directory(self, create=True)
        path = carrier._receipt_path(directory, invocation)
        capture = {'state': 'uncertain', 'transport': 'claude-' + route,
                   'phase': 'authorized-dispatch-exposure'}

        def claim():
            blob = self.store.put_blob(lc.canonical(capture))
            state = self.store.read()
            physical = state.invocations[invocation]
            now = int(time.time() * 1000)
            if physical['state'] != 'prepared' or physical['provider'] != 'claude':
                raise lc.ERROR('P_CONTEXT', 'Claude dispatch already exposed or no longer prepared')
            if physical['deadline_ms'] <= now:
                raise lc.ERROR('P_EXPIRED', 'Claude dispatch expired before exposure')
            message = self.workflow._invocation_event_message(state, invocation, 'invocation_cancelled', {
                'observed_at_ms': now, 'capture_blob_id': blob,
                'reason': 'Qualified Claude route exposed. Reconcile if the start observation is missing.'})
            result = self.workflow.dispatcher._submit(message)
            if result['status'] != 'committed':
                raise lc.ERROR('P_CONTEXT', 'Claude dispatch exposure was not committed by this caller')

        if scope_binding is None:
            # The native foreground participates in the same effect fence as a
            # managed service; it cannot race or replace a managed launch.
            with carrier._driver_lock(directory):
                carrier._reject_scoped_intent(self, path)
                claim()
        else:
            # The scoped carrier already holds the driver lock and has recorded
            # its original intent and pre-process receipt. Only that handle may
            # claim the invocation for managed Claude execution.
            intent = carrier._decode(operator.regular(path.with_suffix('.w11-intent.json')))
            receipt = carrier._decode(operator.regular(path))
            if (route != 'print' or intent.get('handle') != scope_binding
                    or receipt.get('scope_binding') != scope_binding or receipt.get('invocation') != invocation
                    or receipt.get('scope_digest') != carrier._scope_digest(receipt) or receipt.get('stage') != 'sending'):
                raise lc.ERROR('P_CONTEXT', 'Scoped Claude launch is not bound to the exact durable intent')
            capture['scope_binding'] = scope_binding
            claim()

    def checkpoint(self, scope='default'):
        """Describe actual resume state without granting or persisting permissions.

        Args:
            scope: Existing engagement use scope.
        Returns:
            Current journal head, exact governing input locators, ready phases,
            inflight bindings, unresolved effect ACKs, bounded progress, episode
            refs and root refs.
        Raises:
            ProtocolError: Required state or scope is unavailable.
        """
        state = self.store.read()
        budgets = [state.local_budget_status(identifier) for identifier, unit in state.local_budget['units'].items()
                   if unit['scope'] == scope]
        readiness = self.workflow.ready(scope)
        return {'locator': str(self.locator), 'engagement': state.engagement,
            'journal': str(self.store.path), 'head': state.head,
            'inputs': [{'ref': ref, 'use_scope': use} for (use, _), ref in state.sources.items() if use == scope],
            'roots': self._roots(), 'readiness': readiness, 'inflight': _inflight(state, scope),
            'local_budgets': budgets, 'progress': _progress(state, scope, budgets, readiness),
            'invocations': [self.status(identifier) for identifier, value in state.invocations.items()
                            if value['scope'] == scope and value['state'] in {'issued', 'prepared', 'running', 'uncertain'}],
            'episodes': [{'root': value['root'], 'current': value['current']}
                         for value in state.episodes.values() if value['scope'] == scope]}

    def entry(self, scope, work_item, limits, deadline_ms):
        """Enter an actual current L0 input basis through the existing structural gate.

        Args:
            scope: Existing approved use scope.
            work_item: Actual outcome identity, not a profession or changed requirement.
            limits: Explicit finite bounds within current profile capabilities.
            deadline_ms: Explicit future deadline allowed by the current mandate.
        Returns:
            Exact root assignment and receipt; old conclusions are not transferred.
        Raises:
            ProtocolError: Current input basis, profile, budget or reinstatement guards fail.
        """
        return self.workflow.entry(scope, work_item, limits, deadline_ms)

    def local_entry(self, handoff, phase, acceptance=None):
        """Forward an actual adjacent handoff into the existing local gateway API.

        Args:
            handoff: Exact published handoff UsePoint.
            phase: Existing receiver or setter responsibility.
            acceptance: Actual receiving assessment where required.
        Returns:
            Canonical structural assignment and receipt, with no local profession chosen.
        Raises:
            ProtocolError: Existing adjacency, acceptance or applicability guards fail.
        """
        return self.workflow.local_entry(handoff, phase, acceptance)

    def handling_entry(self, episode, task, layer=None):
        """Forward an actual episode to its bounded existing handling responsibility.

        Args:
            episode: Exact recorded escalation package reference.
            task: Existing collect, relay, resolve or reconcile function.
            layer: Exact entitled layer, or the core's local default.
        Returns:
            Canonical handling mandate and recording receipt.
        Raises:
            ProtocolError: Existing episode, adjacency, collection or budget guard fails.
        """
        return self.workflow.handling_entry(episode, task, layer)

    def output_status(self, subject):
        """Inspect one exact output using the existing justification predicate.

        Args:
            subject: Exact output UsePoint, not a mutable filename.
        Returns:
            Existing qualification, permissions and complete-layer facts.
        Raises:
            ProtocolError: Exact output or relevant dependencies are unavailable.
        """
        return self.workflow.status(subject)

    def export_result(self, destination, work_item, scope='default', *, layer=6):
        """Export an exact current layer result and its verified material bytes.

        Args:
            destination: Private directory for artifacts and their result manifest.
            work_item: Exact work item whose completed bundle is requested.
            scope: Existing use scope for this result.
            layer: Integration layer to export, or L1 for a bounded question.
        Returns:
            Manifest binding the exported files to the verified journal and bundle.
        Raises:
            ValueError, OSError: The result is absent, its stored material cannot
                be read, or files already at the destination conflict.
        """
        state = self.store.read()
        if type(layer) is not int or not 1 <= layer <= 6:
            raise ValueError('Result layer must be in L1 through L6')
        candidates = [(subject, record) for subject, record in _completed_results(state, scope, layer)
                      if record['owner']['work_item'] == work_item]
        if len(candidates) != 1:
            raise ValueError(f'Expected one completed L{layer} result for the exact work item and scope')
        subject, record = candidates[0]
        basis = state.evaluate(subject, scope)

        files = {}
        material = []
        for index, identifier in enumerate(record['material'], 1):
            raw = self.store._blob(identifier)
            suffix = 'bin'
            try:
                raw.decode('utf-8')
            except UnicodeDecodeError:
                pass
            else:
                suffix = 'txt'
                try:
                    json.loads(raw)
                except ValueError:
                    pass
                else:
                    suffix = 'json'
            name = f'material-{index:02d}.{suffix}'
            files[name] = raw
            material.append({'path': name, 'blob_id': identifier, 'sha256': _digest(raw),
                             'bytes': len(raw)})
        manifest = {'format': 'jai.layered-result/1', 'subject': {'ref': subject, 'use_scope': scope},
                    'journal_head': state.head, 'work_item': work_item, 'layer': layer,
                    'qualified': basis['qualified'], 'accepted': basis['accepted'],
                    'release_eligible': basis['release_eligible'], 'qualification_reasons': basis['reasons'],
                    'material': material,
                    'limitations': record.get('limitations', [])}
        if state._baseline_deliveries:
            import governed_sabsa_baseline
            manifest['baseline_delivery'] = governed_sabsa_baseline.assess_output(state, subject, scope)
        files['result.json'] = lc.canonical(manifest) + b'\n'
        destination = Path(destination)
        destination.mkdir(mode=0o700, parents=True, exist_ok=True)
        if destination.is_symlink():
            raise ValueError('Result destination must be a private directory, not a symlink')
        for name, raw in files.items():
            path = destination / name
            if path.is_symlink() or (path.exists() and operator.regular(path) != raw):
                raise ValueError('Result export conflicts with an existing file: ' + name)
        for name, raw in files.items():
            path = destination / name
            try:
                fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
                with os.fdopen(fd, 'wb') as stream:
                    stream.write(raw)
            except FileExistsError:
                if path.is_symlink() or operator.regular(path) != raw:
                    raise
        return manifest

    def human_handoff(self, episode=None, scope='default'):
        """Show actual conflicts and decision requests even without an enrolled key.

        Args:
            episode: Exact escalation reference, or None to list open scope episodes.
            scope: Existing engagement use scope.
        Returns:
            Read-only dossier with exact records, affected uses, recorded options,
            material availability and the actual L0 capability-readiness gap.
        Raises:
            ProtocolError: An explicitly requested episode belongs to another scope.
        """
        state = self.store.read()
        episodes = [state._episode(episode)] if episode is not None else [
            item for item in state.episodes.values() if item['scope'] == scope
            and state.escalations.get(item['root']['version_id']) == 'open']
        result = []
        for item in episodes:
            if item['scope'] != scope:
                raise lc.ERROR('P_SCOPE', 'Escalation dossier must preserve its exact use scope')
            record = state.resolve(item['current'], 'product')
            message = next((value for value in state.messages.values()
                if value['message_type'] == 'escalation' and value['payload']['package'] == item['current']), None)
            conflicts = next((entry['refs'] for entry in record['related'] if entry['slot_id'] == 'conflicts'), [])
            materials = []
            for reference in [item['current'], *conflicts]:
                body = state.resolve(reference)
                for identifier in body.get('material', []):
                    try:
                        raw = self.store._blob(identifier)
                        materials.append({'ref': reference, 'blob_id': identifier,
                            'status': 'available', 'text': raw.decode('utf-8', errors='replace')})
                    except (OSError, ValueError):
                        materials.append({'ref': reference, 'blob_id': identifier, 'status': 'unavailable'})
            human = _requires_l0(state, item)
            result.append({'episode': item['root'], 'package': item['current'],
                'state': state.escalations.get(item['root']['version_id']),
                'conflicts': conflicts, 'affected_uses': item['members'],
                'requested_decisions': (message['payload']['requested_decisions'] if message else
                                        item.get('structured_return', {}).get('requested_decisions', [])),
                **({'owner_resolution': item['operational_resolution']}
                   if 'operational_resolution' in item else {}),
                'material': materials, 'requires_l0': human})
        readiness = {'required_purpose': 'delivery-change', 'available': False,
                     'reason': 'No open escalation requiring L0'}
        if any(item['requires_l0'] for item in result):
            try:
                key = operator.trusted_key('delivery-change')
                wire._require_scope(key, state.engagement, scope)
                readiness.update(available=True, signer=key['signer'], reason=None)
            except (OSError, ValueError):
                readiness['reason'] = 'No current delivery-change key enrolled for this engagement and scope'
        return {'checkpoint': self.checkpoint(scope), 'episodes': result,
                'signing_readiness': readiness, 'authority_granted': False}

    def prepare_human(self, payload, purpose='delivery-change', scope='default'):
        """Prepare exact unsigned lifecycle, acceptance or release handoff files.

        Args:
            payload: Proposed native decision and its exact effects and basis.
            purpose: Purpose-specific delivery-change, delivery-accept or delivery-release.
            scope: Exact existing use scope.
        Returns:
            Native handoff package or an explicit public enrollment readiness gap.
        Raises:
            ProtocolError, ValueError, OSError: Invalid, ineligible or conflicting
                decision or unavailable output files.
        """
        return prepare_human_package(self.store, payload, purpose, scope)

    def stencil(self, context, record_type, logical_id, fields, uses=()):
        """Fill exact packet-derived metadata around explicit producer semantic fields.

        Args:
            context: Exact issued work context, not a selection context.
            record_type: Existing source, assignment, product or assessment family.
            logical_id: Producer's explicit logical identity for its new record.
            fields: Actual semantic fields; conflicts with structural metadata reject.
            uses: Explicit scoped references for new/ambiguous dependencies, if needed.
        Returns:
            A closed proposal, without registration, qualification or inferred verdict.
        Raises:
            ProtocolError, ValueError: Missing semantics, conflicting structural fields,
                ambiguous dependency scope or unsupported proposal family.
        """
        import governed_records
        return governed_records.build_proposal(self._run(context).packet, record_type, logical_id, fields, uses)



class ClaudeLayeredSession(LayeredSession):
    """Require a qualified transport for the installed Claude foreground host."""

    @property
    def claude_transport(self):
        """Return the process-local qualification and claim state."""
        if not hasattr(self, '_claude_transport'):
            from governed_claude_transport import ClaudeTransport
            self._claude_transport = ClaudeTransport()
        return self._claude_transport

    def _claude_prepared(self, invocation):
        return super().prepare(invocation)

    def prepare(self, invocation):
        """Return the exact prepared observation with provider arguments withheld.

        Args:
            invocation: The exact issued physical call.
        Returns:
            Pinned setup and model metadata for capability qualification. Claude
            work arguments are released by an eligible claude_route operation.
        """
        prepared = self._claude_prepared(invocation)
        if prepared['provider'] == 'claude':
            prepared['invocation'] = {'tool': 'claude_route'}
        return prepared

    def claude_route(self, invocation, native_observation):
        """Qualify the exact prepared invocation before exposing work arguments.

        Args:
            invocation: Exact current physical invocation.
            native_observation: Actual trusted native probe observation or null.
        Returns:
            An enforceable provider route or a sanitized pause/reconciliation.
        """
        return self.claude_transport.route(self, invocation, native_observation)

    def claude_print(self, invocation):
        """Start and collect one previously qualified confined CLI invocation.

        Args:
            invocation: Exact prepared physical invocation qualified for print.
        Returns:
            Store admission or reconciliation evidence.
        """
        return self.claude_transport.run_print(self, invocation)

    def _restoring_claude_start(self, invocation):
        _, physical = self._invocation(invocation)
        if physical['state'] != 'uncertain' or 'started_at_ms' in physical:
            return False
        capture = lc.loads(self.store._blob(physical['capture_blob_id']))
        return (capture.get('phase') == 'authorized-dispatch-exposure'
                and capture.get('transport') in {'claude-native', 'claude-print'}
                and capture.get('scope_binding') is None)

    def start(self, invocation, provider, handle, capture):
        """Bind a Claude start only after capability qualification.

        Args:
            invocation: Exact prepared physical invocation.
            provider: Name of the actual provider.
            handle: Actual provider handle observed by the trusted parent.
            capture: Actual start observation from the trusted parent.
        Returns:
            Store start receipt.
        Raises:
            ProtocolError: A new Claude dispatch lacks a qualified foreground claim.
        """
        if provider == 'claude':
            if (not self.claude_transport.authorized_start(invocation, capture)
                    and not self._restoring_claude_start(invocation)):
                raise lc.ERROR('P_CONTEXT', 'Claude invocation requires a qualified transport before dispatch')
            capture = {**capture, 'structured_output': 'jai.semantic-return/1'}
        return super().start(invocation, provider, handle, capture)

    def complete(self, invocation, raw, capture):
        """Apply shared exact-schema admission to every Claude terminal return.

        Args:
            invocation: Exact bound physical invocation.
            raw: Actual semantic output bytes or text.
            capture: Actual terminal provider observation.
        Returns:
            Store completion and receipt through the existing native protocol.
        """
        state, physical = self._invocation(invocation)
        if physical['provider'] == 'claude':
            member = physical['members'][0]
            run_id = state.resolve(member['context'], 'context')['run_id']
            binding = state.run_details[run_id].get('native')
            if binding is not None:
                start = lc.loads(self.store._blob(binding['capture_blob_id']))
                observation = start['provider_observation']
                if isinstance(observation, dict) and observation.get('structured_output') == 'jai.semantic-return/1':
                    capture = {**capture, 'structured_output': 'jai.semantic-return/1'}
        return super().complete(invocation, raw, capture)

def prepare_human_package(store, payload, purpose, scope='default'):
    """Prepare a purpose-bound native decision over the current Fabric state.

    Args:
        store: Trusted host enrollment's exact engagement Store.
        payload: Native decision including exact target, basis and rationale.
        purpose: Purpose-specific delivery-change, delivery-accept or delivery-release.
        scope: Exact existing use scope.
    Returns:
        Unsigned message, intent and operator request with host handoff paths.
        Unavailable enrollment returns a readiness gap without package files.
    Raises:
        ProtocolError, ValueError, OSError: Invalid purpose, ineligible output
            basis, conflicting proof or unavailable package files.
    """
    if payload.get('action') not in operator.GOVERNED_ACTIONS.get(purpose, ()):
        raise lc.ERROR('P_SCOPE', 'Human decision must match its exact enrolled purpose')
    if payload.get('authority_proof') not in {None, lc.ZERO}:
        raise ValueError('Preparation cannot rewrite an existing human proof')
    state = store.read()
    try:
        key = operator.trusted_key(purpose)
        wire._require_scope(key, state.engagement, scope)
    except (OSError, ValueError):
        return {'status': 'unavailable', 'required_purpose': purpose,
                'reason': 'No current public-key enrollment for the exact engagement and scope',
                'proposed_payload': copy.deepcopy(payload), 'message': None,
                'request': None, 'authority_granted': False}
    controller, context = Dispatcher._controller(state, scope)
    profile_ref = state.resolve(context, 'context')['profile']
    profile = state.resolve(profile_ref, 'profile')
    wire._require_policy(key, profile)
    now = int(time.time() * 1000)
    body = copy.deepcopy(payload)
    body['authority_proof'] = lc.ZERO
    message = {'protocol': wire.PROTOCOL, 'message_type': 'decision', 'message_id': lc.ZERO,
        'request_id': str(uuid.uuid4()), 'correlation_id': 'human:' + body['action'],
        'engagement': state.engagement, 'scope': scope,
        'sender': {'kind': 'authority', 'id': key['signer']}, 'recipient': controller,
        'context': context, 'profile': profile_ref, 'expected_head': state.head,
        'issued_at_ms': now, 'expires_at_ms': now + min(3600000, profile['max_request_duration_ms']),
        'causes': [], 'attachments': [], 'payload': body}
    message['message_id'] = wire.message_id(message)
    wire.validate(message)
    if purpose != 'delivery-change':
        state.assess_output_decision(body, scope)
    intent = wire.action_descriptor(message, state.policy_digest(message))
    parameters = {'intent': intent, 'intent_digest': lc._hash(intent)}
    directory = store.path.parent / (state.engagement + '.human') / message['request_id']
    _write_once(directory / 'unsigned-message.json', lc.canonical(message))
    _write_once(directory / 'intent.json', lc.canonical(intent))
    request = operator.request(purpose, 'Review the exact proposed layered decision',
        directory / 'intent.json', str(store.path), parameters,
        ttl=max(1, min(3600, (message['expires_at_ms'] - now) // 1000)),
        deadline=message['expires_at_ms'] / 1000)
    _write_once(directory / 'request.json', operator.canonical(request))
    return {'status': 'prepared', 'package': str(directory), 'message': message,
        'intent': intent, 'request': request, 'authority_granted': False,
        'external_actions': {'signer_tool': str(Path(operator.__file__).resolve()),
            'request': str(directory / 'request.json'), 'workspace': str(store.path.parent.parent),
            'private_key': str(operator.default_private_key()),
            'sign_command': ['python3', str(Path(operator.__file__).resolve()), 'sign',
                str(directory / 'request.json'), '--workspace', str(store.path.parent.parent)],
            'bind_command': ['python3', str(Path(__file__).resolve()), 'bind-human',
                '--package', str(directory), '--receipt', '<actual-public-receipt-path>'],
            'submit_command': ['python3', str(Path(__file__).resolve().parents[1] / 'fabric/fabric.py'),
                'submit', state.engagement, '--message', str(directory / 'message.json'),
                '--authority-proof', str(directory / 'proof.json')],
            'submit_environment': {'FABRIC_HOME': str(store.path.parent)}}}


def _publish_bound(directory, files):
    with lc.store_lock(directory / '.binding', wait=True):
        pending = []
        for name, raw in files.items():
            path = directory / name
            try:
                existing = operator.regular(path)
            except FileNotFoundError:
                pending.append((path, raw))
            else:
                if existing != raw:
                    raise ValueError('Existing bound authority output differs')
        for path, raw in pending:
            fd, temporary = tempfile.mkstemp(prefix='.binding-', dir=directory)
            try:
                with os.fdopen(fd, 'wb') as stream:
                    stream.write(raw)
                    stream.flush()
                    os.fsync(stream.fileno())
                os.replace(temporary, path)
            finally:
                Path(temporary).unlink(missing_ok=True)
        if pending:
            fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)


def bind_human(package, receipt, *, authorize=None):
    """Bind an actual external public receipt without submitting an authority act.

    Args:
        package: Exact unsigned package produced by prepare_human.
        receipt: Actual public receipt path returned by the external host signer.
        authorize: Optional trusted transport gate called with the exact request
            and verified public receipt before bound files are published. A refusal
            or exception from the gate prevents publication.
    Returns:
        Final message and proof paths; journal_submitted is always False.
    Raises:
        ValueError, ProtocolError, OSError: Stale intent, invalid signature, changed
            proposal or conflicting existing bound output. An interrupted
            publication can retry the same exact receipt without submitting it.
    """
    directory = Path(package).resolve()
    request = json.loads(operator.regular(directory / 'request.json'))
    intent = operator.validate_human_intent_request(request)
    observed = json.loads(operator.regular(receipt))
    message = lc.loads(operator.regular(directory / 'unsigned-message.json'))
    if wire.action_descriptor(message, intent['policy_digest']) != intent:
        raise ValueError('Unsigned proposal differs from the exact externally approved intent')
    wrapper = {'request': request, 'receipt': observed}
    raw = wire.verify_proof(wrapper, request['kind'], int(time.time() * 1000))['raw']
    if authorize is not None and authorize(request, observed) is not True:
        raise ValueError('Public receipt relay was not authorized')
    message['payload']['authority_proof'] = lc.blob(raw)
    message['message_id'] = wire.message_id(message)
    wire.validate(message)
    _publish_bound(directory, {'proof.json': raw, 'message.json': lc.canonical(message)})
    return {'message': str(directory / 'message.json'), 'proof': str(directory / 'proof.json'),
            'journal_submitted': False}


def main(argv=None, *, sabsa=False, executable=False):
    """Open the ordinary foreground layered host, or bind an external public receipt.

    Args:
        argv: Explicit CLI arguments, otherwise process arguments.
        sabsa: Enable the dedicated SABSA launch or resume boundary.
        executable: Reject retired public general Layered starts and resumes.
    Returns:
        Zero after a bounded host close or successful receipt binding.
    Raises:
        ValueError, ProtocolError, OSError: Invalid ingress, enrollment, receipt or state.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(
        dest='command', required=True,
        metavar=('{bind-human,export-result,baseline-adoption,budget-status,change-blocked-row-order,extend-budget,stop-budget}'
                 if executable else None))
    start = commands.add_parser('start')
    start.add_argument('--home', default='.fabric')
    start.add_argument('--engagement', required=True)
    start.add_argument('--task', required=True)
    start.add_argument('--criteria')
    start.add_argument('--input', action='append', default=[], help='Explicit project file to capture as evidence')
    if sabsa:
        start.set_defaults(provider='claude')
    else:
        start.add_argument('--provider', choices=('codex', 'claude', 'openai-api', 'anthropic-api'), required=True)
    start.add_argument('--work-item', required=True)
    start.add_argument('--deadline-ms', type=int)
    start.add_argument('--limit-ms', type=int)
    start.add_argument('--iteration-ms', type=int, default=600000)
    if sabsa:
        start.set_defaults(max_reworks=3)
    else:
        start.add_argument('--max-reworks', type=int, default=3)
    start.add_argument('--config')
    start.add_argument('--model-config')
    start.add_argument('--workflow-policy', help='Explicit reviewed workflow policy for the new enrollment')
    start.add_argument('--workflow-scope', action='append', default=[], help='Host-enrolled workflow question scope')
    start.add_argument('--knowledge-scope', action='append', default=[], help='Host-enrolled standalone question scope')
    start.add_argument('--execution-profile')
    start.add_argument('--sabsa-row-mode', choices=routing.SABSA_ROW_MODES if sabsa else lc.ROW_MODES)
    start.add_argument('--sabsa-row-modes', help='JSON object of per-layer ordering modes')
    start.add_argument('--question-dependencies', help='JSON file with additional hard prerequisites by layer')
    start.add_argument('--authoring-contract', help='Optional engagement-specific versioned cell contract extension')
    start.add_argument('--delivery-scope', help='Optional explicit SABSA scope and required artefacts JSON')
    if sabsa:
        start.add_argument('--framework-selection', help='Explicit methodology selection JSON for new SABSA enrollment')
    start.add_argument('--execution-context-policy', choices=sorted(provider.execution_profiles.CONTEXT_POLICIES))
    resume = commands.add_parser('resume')
    resume.add_argument('--session', required=True)
    resume.add_argument('--config')
    for action in (start, resume):
        action.add_argument('--claude-route', choices=('native', 'print'), default='native',
                            help='Explicit Claude delegation or confined CLI with API credentials')
    row_order = commands.add_parser('change-blocked-row-order')
    row_order.add_argument('--session', required=True)
    row_order.add_argument('--procedure', required=True, help='JSON file containing the reported procedure reference')
    row_order.add_argument('--operator-instruction', required=True)
    binding = commands.add_parser('bind-human')
    binding.add_argument('--package', required=True)
    binding.add_argument('--receipt', required=True)
    export = commands.add_parser('export-result')
    export.add_argument('--session', required=True)
    export.add_argument('--work-item', required=True)
    export.add_argument('--out', required=True, type=Path)
    export.add_argument('--scope', default='default')
    export.add_argument('--layer', type=int, choices=range(1, 7), default=6)
    adoption = commands.add_parser('baseline-adoption', help='Read-only plan for adopting the baseline in a new engagement')
    adoption.add_argument('--session', required=True)
    adoption.add_argument('--subject', required=True, help='JSON file with the exact previous product reference')
    adoption.add_argument('--scope', default='default')
    for name in ('budget-status', 'extend-budget', 'stop-budget'):
        operation = commands.add_parser(name)
        operation.add_argument('--session', required=True)
        operation.add_argument('--unit-id', required=True)
        if name != 'budget-status':
            operation.add_argument('--expected-revision', type=int, required=True)
            operation.add_argument('--operator-instruction', required=True)
        if name == 'extend-budget':
            operation.add_argument('--additional-ms', type=int, required=True)
        if name == 'stop-budget':
            operation.add_argument('--target', choices=('unit', 'task'), required=True)
            operation.add_argument('--reason', required=True)
    args = parser.parse_args(argv)
    if executable and args.command in {'start', 'resume'}:
        parser.error(routing.RETIRED_LAYERED)
    if args.command == 'export-result':
        session = LayeredSession.open(args.session)
        result = session.export_result(args.out, args.work_item, args.scope, layer=args.layer)
        print(json.dumps(result, ensure_ascii=False))
        return 0
    if args.command == 'baseline-adoption':
        import governed_sabsa_baseline
        session = LayeredSession.open(args.session)
        result = governed_sabsa_baseline.adoption_plan(session.store.read(), lc.loads(operator.regular(args.subject)), args.scope)
        print(json.dumps(result, ensure_ascii=False))
        return 0
    if args.command == 'change-blocked-row-order':
        session = LayeredSession.open(args.session)
        if executable or sabsa:
            routing.require_sabsa_session(session.store)
        procedure = lc.loads(operator.regular(args.procedure))
        instruction = session.store.put_blob(operator.regular(args.operator_instruction))
        result = session.workflow.change_blocked_row_order(procedure, instruction)
        print(json.dumps(result, ensure_ascii=False))
        return 0
    if args.command == 'bind-human':
        print(json.dumps(bind_human(args.package, args.receipt), ensure_ascii=False))
        return 0
    if args.command in {'budget-status', 'extend-budget', 'stop-budget'}:
        session = LayeredSession.open(args.session)
        if args.command == 'budget-status':
            result = session.local_budget_status(args.unit_id)
        else:
            if executable or sabsa:
                routing.require_sabsa_session(session.store)
            instruction = session.store.put_blob(operator.regular(args.operator_instruction))
            if args.command == 'extend-budget':
                result = session.extend_local_budget(args.unit_id, args.expected_revision, args.additional_ms, instruction)
            else:
                result = session.stop_local_budget(args.unit_id, args.expected_revision, args.target, args.reason, instruction)
        print(json.dumps({'operation': args.command, 'result': result}, ensure_ascii=False))
        return 0
    config = lc.loads(operator.regular(args.config)) if args.config else None
    if args.command == 'start':
        session_type = ClaudeLayeredSession if args.provider == 'claude' else LayeredSession
        session, created = session_type.create(args.home, args.engagement,
            operator.regular(args.task), args.provider, args.work_item, args.deadline_ms,
            args.limit_ms, operator.regular(args.criteria) if args.criteria else None,
            config, args.model_config, local_budget={'iteration_ms': args.iteration_ms, 'max_reworks': args.max_reworks},
            execution_profile=args.execution_profile, execution_context_policy=args.execution_context_policy,
            sabsa_row_mode=args.sabsa_row_mode,
            sabsa_row_modes=lc.loads(operator.regular(args.sabsa_row_modes)) if args.sabsa_row_modes else None,
            question_dependencies=lc.loads(operator.regular(args.question_dependencies)) if args.question_dependencies else None,
            workflow_policy=operator.regular(args.workflow_policy) if args.workflow_policy else None,
            workflow_scopes=tuple(operator.regular(path) for path in args.workflow_scope),
            knowledge_scopes=tuple(operator.regular(path) for path in args.knowledge_scope),
            project_inputs=capture_project_inputs(args.input),
            authoring_contract=operator.regular(args.authoring_contract) if args.authoring_contract else None,
            sabsa_scope=operator.regular(args.delivery_scope) if args.delivery_scope else None,
            framework_selection=operator.regular(args.framework_selection) if sabsa and args.framework_selection else None,
            single_member=args.provider in {'claude', 'openai-api', 'anthropic-api'}, sabsa=sabsa)
        result = {'created': created, 'next': session.next(), 'checkpoint': session.checkpoint()}
    else:
        session = ClaudeLayeredSession.open(args.session, config)
        if sabsa:
            routing.require_sabsa_session(session.store, 'claude')
        result = {'checkpoint': session.checkpoint()}
    print(json.dumps({'id': 'startup', 'ok': True, 'result': result}, ensure_ascii=False), flush=True)
    operations = OPERATIONS
    if isinstance(session, ClaudeLayeredSession):
        from governed_claude_transport import ClaudeTransport
        session._claude_transport = ClaudeTransport(args.claude_route)
        operations = {**operations, 'claude_route': ('invocation', 'native_observation'),
                      'claude_print': ('invocation',)}
    return native.serve(session, sys.stdin.buffer, sys.stdout, operations)


if __name__ == '__main__':
    try:
        raise SystemExit(main(executable=True))
    except (ValueError, OSError) as error:
        print(json.dumps({'error': {'code': getattr(error, 'code', 'P_CONTEXT'),
                                    'message': str(error)}}), file=sys.stderr)
        raise SystemExit(2)
