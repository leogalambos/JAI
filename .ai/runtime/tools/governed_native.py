#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Parent-only native lifecycle over one warm Gen2 Store; never launch a model.

A provider's existing orchestrator supplies actual native handles and received
bodies. This foreground JSON-lines carrier retains the Store between those tool
calls. It is not an agent factory, network service or second authority store.
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
import time
from pathlib import Path

import execution_stats

import governed_dispatch as dispatch
import governed_delivery as wire
import governed_invocations
import governed_telemetry as telemetry
import governed_workflow
import governed_routing as routing
import lifecycle as lc
import operator_actions as operator


class NativeSession:
    """Bind physical native observations to individually governed logical members."""

    def __init__(self, store, config, project=None, *, telemetry_sink=None):
        """Retain the sole warm Store and existing shared broker enrollment.

        Args:
            store: Current engagement Store; no second authoritative cache is made.
            config: Explicit existing dispatcher enrollment and finite transport limits.
            project: Optional analytics root; default derives only from a .fabric parent.
            telemetry_sink: Optional trusted metadata timeline shared with the Store.
        Raises:
            ValueError, OSError: Enrollment or local resources are unavailable.
        """
        self.store = store
        self.telemetry = telemetry_sink
        if telemetry_sink is not None:
            store.telemetry = telemetry_sink
        self.workflow = governed_workflow.Workflow(store, config)
        self._runs = {}
        self.project = Path(project).resolve() if project is not None else (
            store.path.parent.parent.resolve() if store.path.parent.name == '.fabric' else None)
        self.execution_profile = None
        models = None
        state = store.read()
        for reference in state.sources.values():
            source = state.resolve(reference, 'source')
            if source.get('source_role') != 'policy' or not source.get('material'):
                continue
            descriptor = lc.loads(store._blob(source['material'][0]))
            if descriptor.get('protocol') == 'jai.role-routing/1':
                models = lc.loads(store._blob(descriptor['models_blob_id']))
                self.execution_profile = copy.deepcopy(models.get('execution_profile'))
                break
        preference = self.execution_profile or {}
        self._efficiency = execution_stats.Accumulator(store.engagement,
            profile=preference.get('execution_profile', 'legacy'),
            provider=preference.get('provider', 'unspecified'),
            config_version=execution_stats.configuration_version(self.execution_profile, models),
            task_class=preference.get('analytics', {}).get('task_class', 'unspecified'),
            review_scope=preference.get('analytics', {}).get('review_scope', 'unspecified'),
            preferences=self.execution_profile)
        self._efficiency.update(state)
        self._efficiency_cache = None
        self._outcome_cursor = 0
        self._outcome_root = None
        self._outcome_finals = {}
        self._outcome_submissions = set()

    def efficiency(self):
        """Return and optionally persist factual compact execution measurements.

        Returns:
            Safe aggregate summary and a single Markdown table row. Completion
            of an invocation does not imply professional or human acceptance.
        Raises:
            OSError, ValueError: Derived project history cannot be safely written.
        """
        state = self.store.read()
        if self._efficiency_cache is not None and self._efficiency_cache[0] == state.head:
            return copy.deepcopy(self._efficiency_cache[1])
        self._efficiency.update(state)
        outcome = self._execution_outcome(state)
        summary = self._efficiency.summary(outcome)
        value = {'summary': summary, 'table': execution_stats.compact_table(summary)}
        if self.project is not None:
            try:
                execution_stats.record(self.project, summary)
            except (OSError, ValueError) as error:
                value['history_status'] = 'not recorded'
                value['history_error'] = type(error).__name__
        self._efficiency_cache = (state.head, value)
        return copy.deepcopy(value)

    def _execution_outcome(self, state):
        """Index new durable root/final/submission facts; assess only exact finals."""
        for transaction in state.transactions[self._outcome_cursor:]:
            data = transaction['operations'][0]['data']
            message = data['message']
            if message['message_type'] == 'submission':
                self._outcome_submissions.add(message['payload']['candidate']['version_id'])
            for effect in data['effects']:
                if effect['op'] == 'event':
                    semantic = effect.get('semantic_message', message)
                    if semantic['message_type'] == 'submission':
                        self._outcome_submissions.add(semantic['payload']['candidate']['version_id'])
                if effect['op'] != 'register':
                    continue
                manifest = effect['manifest']
                record = manifest['content']['record']
                identifier = lc.version_id(manifest)
                if (manifest['kind'] == 'delivery.assignment' and record['issued_under'] is None
                        and record.get('handling') is None and record['owner']['layer'] == 1
                        and record['owner']['work_kind'] == 'integration'
                        and (self._outcome_root is None or record['assigned_actor'].startswith('layer-entry:'))):
                    self._outcome_root = identifier
                elif manifest['kind'] == 'delivery.product' and record['product_kind'] == 'final_result':
                    self._outcome_finals[identifier] = (record['outcome']['attempt']['version_id'],
                        state._reference(identifier), message['scope'])
        self._outcome_cursor = len(state.transactions)
        candidates = [(reference, scope) for identifier, (attempt, reference, scope) in self._outcome_finals.items()
                      if attempt == self._outcome_root and identifier in self._outcome_submissions]
        statuses = [state.evaluate(reference, scope, live=True) for reference, scope in candidates]
        current = [value for value in statuses if value['qualified']]
        if len(current) != 1:
            return 'in progress'
        return 'accepted' if current[0]['accepted'] else 'completed'


    def _peer(self):
        base = self.workflow.dispatcher
        peer = object.__new__(dispatch.Dispatcher)
        for name in ('store', 'config', 'packet_limit', 'total_limit', 'sensitive'):
            setattr(peer, name, getattr(base, name))
        peer._running_context = peer._journal_seen = None
        return peer

    def _invocation(self, invocation):
        state = self.store.read()
        if not isinstance(invocation, str) or invocation not in state.invocations:
            raise dispatch.DispatchError('P_ORIGIN', 'An exact issued physical invocation is required')
        return state, state.invocations[invocation]

    def _run(self, context_ref, state=None):
        key = context_ref['version_id']
        if key in self._runs:
            return self._runs[key]
        state = self.store.read() if state is None else state
        context = state.resolve(context_ref, 'context')
        details = state.run_details[context['run_id']]
        invocation = state.invocations[details['invocation_id']]
        peer = self._peer()
        if invocation.get('manifest_blob_id'):
            manifest = lc.loads(self.store._blob(invocation['manifest_blob_id']))
            member = next(item for item in manifest['members'] if item['context'] == context_ref)
            packet = lc.loads(self.store._blob(member['packet_blob_id']))
            peer.packet_limit = packet['transport_limits']['packet_bytes']
            peer.total_limit = packet['transport_limits']['total_bytes']
            peer.execution = state.context_execution(context, live=False, editable=False)
            peer.handles = {item['handle']: lc.canonical(item['record']) for item in packet['manifest']}
            peer.delivered_handles = {item['handle']: item['blob_id'] for item in packet['attachments']}
            peer.intrinsic_handles = routing.instruction_handles(peer.execution, self.store.put_blob)
            peer.intrinsic_handles.update(routing.deferred_reference_handles(peer.execution))
            discovery, _ = routing.discovered_knowledge_handles(peer.execution)
            peer.intrinsic_handles.update(discovery)
            peer.allowed_blobs = {item['blob_id'] for item in packet['attachments']}
            peer.allowed_blobs.update(material['blob_id'] for returned in packet.get('owned_returns', [])
                                      for item in returned['records'] for material in item['material'])
            handling = packet.get('handling')
            if handling:
                peer.allowed_blobs.update(material['blob_id'] for item in
                    [handling['package'], *handling['conflicts'], *handling['inputs']]
                    for material in item['material'] if material['status'] == 'available')
            peer.allowed_blobs.update(details.get('broker_allowed_blobs', []))
            peer.transferred = details.get('broker_bytes', len(lc.canonical(packet)) + 1)
            peer.request_ids, peer.audit = set(), []
        else:
            _, context, _, packet, _, _ = peer._prepare_common(context_ref)
            packet['member_key'] = details['member_key']
            packet['invocation_id'] = details['invocation_id']
            packet['transport_limits'] = {'packet_bytes': peer.packet_limit, 'total_bytes': peer.total_limit}
            import hashlib
            packet['manifest_hash'] = hashlib.sha256(lc.canonical(
                {name: value for name, value in packet.items() if name != 'manifest_hash'})).hexdigest()
            peer.transferred = len(lc.canonical(packet)) + 1
        if peer.execution['model']['execution'].get('provider') not in {'codex', 'claude', 'openai-api', 'anthropic-api'}:
            raise dispatch.DispatchError('P_BACKEND', 'The physical invocation requires a native provider')
        peer.packet, peer.context_ref = packet, context_ref
        peer._running_context, peer._journal_seen = context_ref, peer._journal_hint()
        self._runs[key] = peer
        self._refresh(peer, state)
        return peer

    def _refresh(self, run, state=None):
        state = self.store.read() if state is None else state
        details = state.run_details[run.packet['run_id']]
        facts = state._native_packet_facts.get(run.packet['run_id'], {})
        run.handles.update({name: state.validation_assets[identifier]
                           for name, identifier in facts.get('presentation_handles', {}).items()})
        invocation = state.invocations[details['invocation_id']]
        if invocation.get('handle'):
            run._native_handle = invocation['handle']
        return details

    def _budget(self, state, context, assignment, details):
        invocation = state.invocations[details['invocation_id']]
        now = int(time.time() * 1000)
        elapsed = max(0, now - invocation['started_at_ms']) if 'started_at_ms' in invocation else 0
        local = state.local_budget_status(details['local_unit_id'], now)
        remaining = min(invocation['bound_ms'] - elapsed, invocation['deadline_ms'] - now,
                        context['expires_at_ms'] - now, local['remaining_ms'])
        if assignment['deadline_ms'] is not None:
            remaining = min(remaining, assignment['deadline_ms'] - now)
        return {'as_of_ms': now, 'current_elapsed_ms': elapsed, 'remaining_ms': remaining,
                'effective_deadline_ms': now + remaining, 'context_limits': [dict(limit) for limit in details['limits']],
                'local_budget': local}

    def local_budget_status(self, assignment):
        """Read the existing local iteration and pending physical observations.

        Args:
            assignment: Exact admitted assignment reference or explicit local unit ID.
        Returns:
            Current shared-core local budget status without starting or extending it.
        Raises:
            ProtocolError: The assignment or its local binding is unavailable.
        """
        return self.store.read().local_budget_status(assignment)

    def pause_due(self, scope='default'):
        """Record expired active local windows and expose operator notices.

        Args:
            scope: Existing engagement scope whose due windows are assessed.
        Returns:
            Shared Workflow paused/notices result; no semantic verdict is inferred.
        Raises:
            ProtocolError: Scope, current state or concurrent revision checks fail.
        """
        return self.workflow.pause_due(scope)

    def extend_local_budget(self, unit_id, expected_revision, additional_ms, operator_instruction_ref):
        """Apply an explicit operational extension through the existing controller.

        Args:
            unit_id: Exact paused local unit, never an expired execution grant.
            expected_revision: Observed revision for atomic concurrent-change checks.
            additional_ms: Positive additional local time in milliseconds.
            operator_instruction_ref: CAS digest of the actual operator instruction.
        Returns:
            Ordinary Store response; iteration/rework counts and old grants remain.
        Raises:
            ProtocolError: Missing instruction, wrong revision or nonpaused unit.
        """
        return self.workflow.extend_local_budget(unit_id, expected_revision, additional_ms, operator_instruction_ref)

    def stop_local_budget(self, unit_id, expected_revision, target, reason, operator_instruction_ref):
        """Stop future local/task processing without claiming a remote termination.

        Args:
            unit_id: Exact local unit whose operational stop is requested.
            expected_revision: Current revision for atomic concurrent-change checks.
            target: Existing unit or task operational scope.
            reason: Actual operator reason, not an invented business conclusion.
            operator_instruction_ref: CAS digest of the actual operator instruction.
        Returns:
            Ordinary Store response; physical uncertainty remains independently open.
        Raises:
            ProtocolError: Instruction, scope, revision or current unit is invalid.
        """
        return self.workflow.stop_local_budget(unit_id, expected_revision, target, reason, operator_instruction_ref)

    def _member(self, invocation, member_key, running=True):
        state, physical = self._invocation(invocation)
        if running and physical['state'] != 'running':
            raise dispatch.DispatchError('P_CONTEXT', 'Member requests require the bound running physical invocation')
        matches = [item for item in physical['members'] if item['member_key'] == member_key]
        if len(matches) != 1:
            raise dispatch.DispatchError('P_ORIGIN', 'Member was not issued in this physical invocation')
        run = self._run(matches[0]['context'])
        details = self._refresh(run)
        return run, details

    def _deadline(self, run, details):
        state, context, assignment = run._current(run.context_ref)
        remaining = self._budget(state, context, assignment, details)['remaining_ms']
        if remaining <= 0:
            raise dispatch.DispatchError('P_EXPIRED', 'Physical invocation exhausted its finite allowance')
        return time.monotonic() + remaining / 1000

    def issue_batch(self, jobs, bound_ms=None, invocation_id=None):
        """Atomically issue compatible logical members and one physical reservation.

        Args:
            jobs: Nonempty actual ready assignment/phase/selection/speculation objects.
            bound_ms: Optional positive physical elapsed-time bound within every
                member and root allowance. None uses the existing bounded policy.
            invocation_id: Optional preallocated exact identity for issuance replay.
        Returns:
            Preallocated invocation identity, exact member grants and Store receipt.
        Raises:
            ProtocolError, ValueError: Incompatible controls, disclosure, dependencies,
                authority or finite resource bounds. No provider is invoked.
        """
        return self.workflow.issue_batch(jobs, bound_ms, invocation_id)

    def status(self, invocation):
        """Read one physical invocation and its independently governed member states.

        Args:
            invocation: Exact previously issued physical identity.
        Returns:
            Durable state, native handle, member contexts and pending broker effects.
        Raises:
            ProtocolError: The invocation is unavailable in this engagement.
        """
        state, physical = self._invocation(invocation)
        members = []
        for member in physical['members']:
            context = state.resolve(member['context'], 'context')
            details = state.run_details[context['run_id']]
            members.append({**copy.deepcopy(member), 'state': state.run_states[context['run_id']],
                'pending_requests': [key for key, request in details.get('broker_requests', {}).items()
                                     if request['status'] == 'pending']})
        return {'invocation_id': invocation, 'state': physical['state'],
                'provider': physical['provider'], 'handle': physical.get('handle'), 'members': members}

    def enable_worker_content(self):
        """Opt this trusted singleton host into content-only preparation.

        Already prepared invocations retain their immutable projections. Only
        a scoped native carrier may dispatch newly prepared content contracts.

        Raises:
            ValueError: The session is not enrolled for singleton work.
        """
        if not getattr(self, 'single_member', False):
            raise ValueError('Worker content requires a singleton session')
        self._worker_content_enabled = True

    @telemetry.physical_boundary('context_prepare')
    def prepare(self, invocation):
        """Durably pin the complete immutable presentation before exposing a call intent.

        Args:
            invocation: Existing physical identity, including a singleton invocation.
        Returns:
            Exact native call intent and member resources; repeated reads restore the
            pinned presentation and never rerender an uncertain historical dispatch.
        Raises:
            ProtocolError, ValueError, OSError: Current preparation or pinned material fails.
        """
        import governed_native_provider
        return governed_native_provider.prepare(self, invocation)

    @telemetry.physical_boundary('invocation_started')
    def start(self, invocation, provider, handle, capture):
        """Bind one actual platform handle to the already prepared physical call.

        Args:
            invocation: Exact prepared physical identity.
            provider: Actual active native provider matching every issued member.
            handle: Actual platform handle observed by the trusted parent.
            capture: Actual provider-tool observation; no worker identity is trusted.
        Returns:
            Existing atomic physical start receipt. No provider is launched here.
        Raises:
            ProtocolError, ValueError: Presentation, origin, current rights or state fails.
        """
        _, physical = self._invocation(invocation)
        if physical['state'] not in {'prepared', 'uncertain'} or provider != physical['provider']:
            raise dispatch.DispatchError('P_ORIGIN', 'Start requires the exact prepared provider invocation')
        manifest = lc.loads(self.store._blob(physical['manifest_blob_id']))
        observed = {'provider_observation': capture, 'host_delivery': {
            'manifest_blob_id': manifest['delivery_manifest_blob_id'], 'prompt_blob_id': manifest['prompt_blob_id']}}
        result = self.workflow.invocation_event(invocation, 'invocation_started', provider=provider,
            handle=handle, capture_blob_id=self.store.put_blob(operator.canonical(observed)),
            observed_at_ms=int(time.time() * 1000))
        for member in physical['members']:
            self._refresh(self._run(member['context']))
        return result

    def _read_request(self, invocation, member_key, request):
        raw = lc.canonical(request)
        request_blob = lc.blob(raw)
        run = response = rejection = None
        allowed = ()
        before = transferred = 0
        replayed = repeated = False
        sink = self.telemetry
        started = sink.begin() if sink is not None else None
        status = 'error'

        def prepare(state):
            nonlocal run, response, rejection, allowed, before, transferred, replayed, repeated
            try:
                physical = state.invocations.get(invocation) if isinstance(invocation, str) else None
                if physical is None:
                    raise dispatch.DispatchError('P_ORIGIN', 'An exact issued physical invocation is required')
                if physical['state'] != 'running':
                    raise dispatch.DispatchError('P_CONTEXT', 'Member requests require the bound running physical invocation')
                matches = [item for item in physical['members'] if item['member_key'] == member_key]
                if len(matches) != 1:
                    raise dispatch.DispatchError('P_ORIGIN', 'Member was not issued in this physical invocation')
                run = self._run(matches[0]['context'], state)
                details = self._refresh(run, state)
                if len(raw) > run.packet_limit:
                    raise dispatch.DispatchError('P_BUDGET', 'Member broker frame exceeds its bound')
                before = transferred = max(run.transferred, details.get('broker_bytes', 0))
                if sink is not None:
                    repeated = sink.repeated_read(invocation, member_key, request['handle'])
                _, context, assignment = run._current_on(state, run.context_ref)
                if self._budget(state, context, assignment, details)['remaining_ms'] <= 0:
                    raise dispatch.DispatchError('P_EXPIRED', 'Physical invocation exhausted its finite allowance')
                previous = details.get('broker_requests', {}).get(request['id'])
                if previous is not None:
                    replayed = True
                    if previous['request_blob_id'] != request_blob:
                        raise dispatch.DispatchError('P_IDEMPOTENCY', 'Broker identifier reused for different content')
                    if previous['status'] != 'ack':
                        raise dispatch.DispatchError('P_UNCERTAIN', 'Physical effect has no recorded outcome; reconcile before retry')
                    response = lc.loads(state.validation_assets[previous['result_blob_id']])
                    allowed = tuple(details.get('broker_allowed_blobs', ()))
                    return None
                if request['id'] in run.request_ids:
                    raise dispatch.DispatchError('P_IDEMPOTENCY', 'Unique terminal request identifier required')
                transferred += len(raw) + 1
                if transferred > run.total_limit:
                    raise dispatch.DispatchError('P_BUDGET', 'Member aggregate transport bound exceeded')
                run._grant(context, assignment, request)
                try:
                    result = run._perform_request(request, run.context_ref, run.packet, assignment)
                    response = {'id': request['id'], 'ok': True, 'result': result}
                except (dispatch.DispatchError, lc.ERROR) as error:
                    response = {'id': request['id'], 'ok': False,
                                'error': {'code': error.code, 'message': str(error)}}
                raw_response = lc.canonical(response)
                transferred += len(raw_response) + 1
                self.store.put_blob(raw)
                result_blob = self.store.put_blob(raw_response)
                observation = {'request_blob_id': request_blob, 'packet_bytes': run.packet_limit,
                               'total_bytes': run.total_limit, 'transferred_bytes': transferred,
                               'result_blob_id': result_blob}
                return run._control_message(state, run.context_ref, 'broker_observed', observation=observation)
            except dispatch.DispatchError as error:
                rejection = error
                return None

        try:
            stored = self.store._record_native_read(invocation, prepare)
            if rejection is not None:
                raise rejection
            if stored['status'] not in {'committed', 'already_committed'}:
                error = stored['error']
                raise dispatch.DispatchError(error['code'], 'Host operation was rejected: ' + error['message'])
            run.transferred = max(run.transferred, transferred)
            run._last_response_charged = True
            if replayed:
                run.allowed_blobs.update(allowed)
            else:
                run.request_ids.add(request['id'])
                run.audit.append({'request': request, 'result': response['result']} if response['ok']
                                 else {'request': request, 'error': response['error']})
            if not response['ok']:
                raise dispatch.DispatchError(response['error']['code'], response['error']['message'])
            if not replayed and (transferred > run.total_limit or len(lc.canonical(response)) > run.packet_limit):
                raise dispatch.DispatchError('P_BUDGET', 'Broker response exceeded its aggregate bound')
            status = 'ok'
            return response
        finally:
            if run is not None:
                telemetry.observe(self, 'broker_detail', invocation_id=invocation,
                    run_id=run.packet['run_id'], member_key=member_key, operation='read',
                    bytes_delta=max(0, run.transferred - before) if not replayed else 0,
                    broker_bytes=run.transferred, repeated_read=repeated, replayed=replayed,
                    status=status, started_ns=started)

    @telemetry.physical_boundary('broker')
    def request(self, invocation, member_key, request):
        """Relay one member's actual nonterminal request through its original broker.

        Args:
            invocation: Actual bound physical identity.
            member_key: Preissued logical member key, never another member's rights.
            request: Existing closed read/propose/tool/effect frame; terminal results
                use complete. Information/change/escalation requests retain this path.
        Returns:
            Actual broker response with existing durable request replay and effect ACKs.
        Raises:
            ProtocolError, ValueError: Member, current rights, framing or bounds fail.
        """
        wire.validate(request, 'broker-request.schema.json')
        if request['operation'] == 'read':
            return self._read_request(invocation, member_key, request)
        run, details = self._member(invocation, member_key)
        if request['operation'] == 'return':
            raise dispatch.DispatchError('P_SCHEMA', 'Native terminal results require semantic capture completion')
        raw = lc.canonical(request)
        if len(raw) > run.packet_limit:
            raise dispatch.DispatchError('P_BUDGET', 'Member broker frame exceeds its bound')
        before = run.transferred
        replayed = request['id'] in details.get('broker_requests', {})
        sink = self.telemetry
        repeated = False
        if sink is not None and request['operation'] == 'read':
            repeated = sink.repeated_read(invocation, member_key, request['handle'])
        status = 'error'
        started = sink.begin() if sink is not None else None
        try:
            if not replayed:
                run.transferred += len(raw) + 1
                if run.transferred > run.total_limit:
                    raise dispatch.DispatchError('P_BUDGET', 'Member aggregate transport bound exceeded')
            result = run._request(request, run.context_ref, run.packet, self._deadline(run, details))
            status = 'ok'
            return {'id': request['id'], 'ok': True, 'result': result}
        finally:
            telemetry.observe(self, 'broker_detail', invocation_id=invocation,
                run_id=run.packet['run_id'], member_key=member_key, operation=request['operation'],
                bytes_delta=max(0, run.transferred - before) if not replayed else 0,
                broker_bytes=run.transferred, repeated_read=repeated, replayed=replayed,
                status=status, started_ns=started)


    @telemetry.physical_boundary('result_admission')
    def complete(self, invocation, raw, capture):
        """Retain one actual semantic capture and atomically assess members independently.

        Args:
            invocation: Exact bound physical identity.
            raw: Actual UTF-8 semantic return envelope text or bytes, not encoded wire.
            capture: Actual terminal provider-tool observation and exposed usage facts.
        Returns:
            Physical completion and original receipt on identical replay. Invalid/stale
            members receive no semantic effects; no admitted member is repeated.
        Raises:
            ProtocolError, ValueError, OSError: Changed replay, origin or storage fails.
        """
        import governed_semantic
        import governed_native_provider as provider
        import content_spec
        state, physical = self._invocation(invocation)
        raw = raw.encode('utf-8') if isinstance(raw, str) else bytes(raw)
        raw_id = self.store.put_blob(raw)
        capture_id = self.store.put_blob(operator.canonical(capture))
        if physical['state'] in {'returned', 'cancelled'} and physical.get('raw_return_blob_id'):
            if physical['raw_return_blob_id'] != raw_id or physical['capture_blob_id'] != capture_id:
                raise dispatch.DispatchError('P_IDEMPOTENCY', 'Completed invocation cannot receive a different capture')
            previous = next(value for key, value in state.requests.items()
                            if key[2] == 'invocation_finished:' + invocation)
            return {'status': physical['state'], 'completion': {'status': 'already_committed',
                    'receipt': copy.deepcopy(previous['receipt']), 'error': None}}
        if (physical['state'] not in {'running', 'uncertain'}
                and not (physical['state'] == 'cancelled' and 'started_at_ms' in physical)):
            raise dispatch.DispatchError('P_CONTEXT', 'Completion requires the actual bound running call')
        value, unattributable = None, None
        schemas, view = {}, {}
        structured_capture = capture.get('structured_output') == provider.STRUCTURED_OUTPUT
        if structured_capture or physical['provider'] in {'codex', 'claude', 'openai-api', 'anthropic-api'}:
            manifest = lc.loads(self.store._blob(physical['manifest_blob_id']))
            view = lc.loads(self.store._blob(manifest['prompt_blob_id']))
            if structured_capture:
                schemas = provider.member_output_schemas(view, self.store._blob)
        worker_projection = view.get('return', {}).get('worker_projection')
        try:
            def reject_constant(value):
                raise ValueError('Nonfinite semantic JSON is not permitted')
            value = json.loads(raw, object_pairs_hook=content_spec._pairs, parse_constant=reject_constant)
            value = provider.bind_worker_content(value, physical, capture, view, schemas)
            if not wire.validator('semantic-return.schema.json', 'attribution').is_valid(value):
                raise ValueError('An attributable semantic member envelope is required')
            keys = [item['member'] for item in value['results']]
            known = {item['member_key'] for item in physical['members']}
            if len(keys) != len(set(keys)) or not set(keys) <= known:
                raise ValueError('Semantic envelope has duplicate or unissued members')
        except (ValueError, TypeError, UnicodeError) as error:
            unattributable = str(error)
        codec = governed_semantic.capture_codec(value if not unattributable else None)
        strict_projection = (bool(schemas) and capture.get('structured_projection') ==
                            {'codex': 'codex-strict/1', 'claude': 'claude-strict/1'}.get(physical['provider']))
        encoded = []
        for member in physical['members']:
            entry = {'member_key': member['member_key'], 'return_blob_id': None, 'error': None}
            try:
                semantic_value = value
                if unattributable and worker_projection:
                    raise ValueError(unattributable)
                if schemas:
                    semantic_value = provider.validate_member_output(
                        None if unattributable else value, member['member_key'],
                        schemas[member['member_key']], codex_projection=strict_projection)
                if unattributable:
                    raise ValueError(unattributable)
                run = self._run(member['context'])
                if len(raw) > run.total_limit:
                    raise dispatch.DispatchError('P_BUDGET', 'Semantic capture exceeds the member transport bound')
                result = governed_semantic.compile_semantic(run.packet, semantic_value, self.store.put_blob,
                                                             codec=codec, structured=bool(schemas))
                entry['return_blob_id'] = self.store.put_blob(lc.canonical(result))
            except (ValueError, KeyError, TypeError) as error:
                entry['error'] = {'code': getattr(error, 'code', 'P_SCHEMA'), 'message': str(error)}
            encoded.append(entry)
        result = self.workflow.invocation_event(invocation, 'invocation_finished',
            observed_at_ms=int(time.time() * 1000), capture_blob_id=capture_id,
            raw_return_blob_id=raw_id, encoded_returns=encoded, codec=codec)
        current = self.store.read()
        if self.telemetry is not None:
            if result['status'] == 'committed':
                for member in physical['members']:
                    context = current.resolve(member['context'], 'context')
                    self.telemetry.record('fabric_complete', invocation_id=invocation,
                        run_id=context['run_id'], assignment_id=member['assignment']['version_id'],
                        member_key=member['member_key'], phase=context['execution']['phase'],
                        status=current.run_states[context['run_id']],
                        transaction_id=result['receipt']['transaction_id'])
            self.telemetry.finish_reads(invocation)
        return {'status': current.invocations[invocation]['state'], 'completion': result}

    @telemetry.physical_boundary('stop_admission')
    def stop(self, invocation, capture):
        """Record one actual physical stop/cancel observation without inventing termination.

        Args:
            invocation: Exact issued, prepared or running physical identity.
            capture: Actual platform observation, or actual host not-dispatched fact.
                A confirmed deadline with no output can identify itself with
                provider_reason "deadline-expired" and output_observed false.
                A late API terminal observation can close an expired exact
                pre-request claim without creating a retrospective start.
        Returns:
            Atomic cancellation receipt; existing unresolved effects remain uncertain.
        Raises:
            ProtocolError, ValueError: State, origin or current cancellation guards fail.
        """
        _, physical = self._invocation(invocation)
        late_terminal = isinstance(capture, dict) and capture.get('state') == 'terminated-before-bind'
        reason = 'Actual host or platform cancellation observation retained'
        if late_terminal:
            reason = governed_invocations.LATE_API_TERMINAL_REASON
        elif governed_invocations.is_deadline_stop(capture):
            reason = governed_invocations.DEADLINE_STOP_REASON
        result = self.workflow.invocation_event(invocation, 'invocation_cancelled',
            observed_at_ms=int(time.time() * 1000),
            capture_blob_id=self.store.put_blob(operator.canonical(capture)),
            reason=reason)
        if self.telemetry is not None and result['status'] == 'committed':
            fact = capture.get('state')
            terminal = late_terminal or fact == ('terminated' if 'started_at_ms' in physical else 'not-dispatched')
            if terminal:
                self.telemetry.finish_reads(invocation)
            self.telemetry.record('invocation_stopped', invocation_id=invocation,
                termination=fact if terminal else 'uncertain',
                status='cancelled' if terminal else 'uncertain',
                reason='deadline' if late_terminal or governed_invocations.is_deadline_stop(capture) else 'platform',
                transaction_id=result['receipt']['transaction_id'])
        return result


def _efficiency_notice(session):
    """Keep optional telemetry failure separate from a committed host operation."""
    try:
        return session.efficiency()
    except (OSError, ValueError, KeyError, TypeError, lc.ERROR) as error:
        return {'status': 'unavailable', 'reason': type(error).__name__}


def serve(session, source, destination, operations=None):
    """Serve closed parent-only JSON-line commands while retaining one Store.

    Args:
        session: NativeSession owned by the trusted parent controller.
        source: Binary input stream, normally stdin.
        destination: Text output stream, normally stdout.
        operations: Optional trusted additional operation-to-closed-field mapping.
            Extensions cannot replace any shared native operation.
    Returns:
        Zero after a close command or input EOF.
    Raises:
        OSError: Parent transport cannot be read or written.
    """
    fields = {'issue_batch': ('jobs',), 'status': ('invocation',), 'prepare': ('invocation',),
              'start': ('invocation', 'provider', 'handle', 'capture'),
              'request': ('invocation', 'member_key', 'request'),
              'complete': ('invocation', 'raw', 'capture'),
              'stop': ('invocation', 'capture'),
              'local_budget_status': ('assignment',), 'pause_due': ('scope',),
              'extend_local_budget': ('unit_id', 'expected_revision', 'additional_ms', 'operator_instruction_ref'),
              'stop_local_budget': ('unit_id', 'expected_revision', 'target', 'reason', 'operator_instruction_ref'),
              'efficiency': (), 'close': ()}
    optional = {'issue_batch': ('bound_ms', 'invocation_id')}
    if operations:
        if set(operations) & set(fields):
            raise ValueError('Additional host operations cannot replace shared native operations')
        fields.update(operations)
    session.store.read()
    for raw in iter(lambda: source.readline(session.workflow.dispatcher.packet_limit + 1), b''):
        identifier = None
        broken_frame = len(raw) > session.workflow.dispatcher.packet_limit or not raw.endswith(b'\n')
        try:
            if broken_frame:
                raise dispatch.DispatchError('P_BUDGET', 'Parent command exceeds its complete frame bound')
            request = lc.loads(raw)
            if not isinstance(request, dict):
                raise dispatch.DispatchError('P_SCHEMA', 'Parent command must be an object')
            identifier, operation = request.get('id'), request.get('operation')
            required = {'id', 'operation', *fields.get(operation, ())}
            allowed = required | set(optional.get(operation, ()))
            if operation not in fields or not required <= set(request) or not set(request) <= allowed or not isinstance(identifier, str):
                raise dispatch.DispatchError('P_SCHEMA', 'Closed parent host command required')
            if operation == 'close':
                print(json.dumps({'id': identifier, 'ok': True, 'result': {'closed': True}, 'efficiency': _efficiency_notice(session)}), file=destination, flush=True)
                return 0
            result = getattr(session, operation)(**{name: request[name] for name in
                (*fields[operation], *optional.get(operation, ())) if name in request})
            response = {'id': identifier, 'ok': True, 'result': result}
            if operation in {'complete', 'checkpoint', 'next'}:
                response['efficiency'] = _efficiency_notice(session)
        except (dispatch.DispatchError, lc.ERROR, ValueError, OSError, KeyError, TypeError) as error:
            response = {'id': identifier, 'ok': False,
                        'error': {'code': getattr(error, 'code', 'P_CONTEXT'), 'message': str(error)}}
        print(json.dumps(response, ensure_ascii=False), file=destination, flush=True)
        if broken_frame:
            return 1
    return 0


def main(argv=None):
    """Open the foreground host session; this never launches a provider.

    Args:
        argv: Explicit host arguments, otherwise process arguments.
    Returns:
        Zero on clean parent transport completion.
    Raises:
        ValueError, OSError: Configuration or initial engagement history is invalid.
    """
    import execution_profiles
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--store', required=True)
    parser.add_argument('--engagement', required=True)
    parser.add_argument('--config')
    parser.add_argument('--task')
    parser.add_argument('--criteria')
    parser.add_argument('--provider', choices=('codex', 'claude', 'openai-api', 'anthropic-api'))
    parser.add_argument('--work-item')
    parser.add_argument('--deadline-ms', type=int)
    parser.add_argument('--limit-ms', type=int)
    parser.add_argument('--iteration-ms', type=int)
    parser.add_argument('--max-reworks', type=int)
    parser.add_argument('--model-config')
    parser.add_argument('--project')
    parser.add_argument('--execution-profile')
    parser.add_argument('--execution-context-policy', choices=sorted(execution_profiles.CONTEXT_POLICIES))
    args = parser.parse_args(argv)
    store = lc.Store(args.store, args.engagement)
    startup = (args.task, args.criteria, args.provider, args.work_item)
    if args.config:
        if any(value is not None for value in (*startup, args.deadline_ms, args.limit_ms,
                args.iteration_ms, args.max_reworks, args.model_config, args.execution_profile, args.execution_context_policy)):
            parser.error('Use either an existing --config or explicit new-engagement inputs')
        session = NativeSession(store, lc.loads(operator.regular(args.config)), args.project)
    else:
        if any(value is None for value in startup):
            parser.error('New startup needs --task --criteria --provider --work-item')
        import governed_native_provider
        limits = [] if args.limit_ms is None else [{'metric': 'elapsed_ms', 'unit': 'ms', 'ceiling': args.limit_ms}]
        initialized = governed_native_provider.bootstrap(store, operator.regular(args.task),
            operator.regular(args.criteria), args.provider, args.work_item, limits,
            args.deadline_ms, args.model_config, project=args.project, execution_profile=args.execution_profile,
            execution_context_policy=args.execution_context_policy, local_budget={
                'iteration_ms': 600000 if args.iteration_ms is None else args.iteration_ms,
                'max_reworks': 3 if args.max_reworks is None else args.max_reworks})
        session = NativeSession(store, initialized['config'], args.project)
        entry = session.workflow.entry('default', args.work_item, limits, args.deadline_ms)
        issued = session.issue_batch([{'assignment': entry['assignment'], 'phase': 'selection'}])
        print(json.dumps({'id': 'startup', 'ok': True, 'result': {
            **initialized, 'entry': entry, 'issued': issued,
            'prepared': session.prepare(issued['invocation_id'])}}, ensure_ascii=False), flush=True)
    return serve(session, sys.stdin.buffer, sys.stdout)


if __name__ == '__main__':
    raise SystemExit(main())
