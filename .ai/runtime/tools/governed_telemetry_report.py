# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Read-only timing and causal projections for a Layered engagement."""

import argparse
from collections import defaultdict
import json
from pathlib import Path

import lifecycle as lc

QUESTIONS = ('what', 'why', 'how', 'who', 'where', 'when')
_NS_PER_MS = 1_000_000


def _latest(rows, event):
    return next((row for row in reversed(rows) if row['event'] == event), {})


def _first(rows, event):
    return next((row for row in rows if row['event'] == event), {})


def _sum_known(values):
    known = [value for value in values if type(value) is int]
    return sum(known) if known else None


def _observed_time(row):
    return row.get('observed_wall_ns', row.get('wall_ns'))


def _union_duration(intervals):
    if not intervals:
        return None
    total, end = 0, None
    for start, stop in sorted(intervals):
        start = max(start, end) if end is not None else start
        total += max(0, stop - start)
        end = max(end, stop) if end is not None else stop
    return total


def _handoffs(state, scope):
    steps = defaultdict(dict)
    causes = defaultdict(int)
    time_by_version = {}
    for identifier, provenance in state.provenance.items():
        sequence = provenance['sequence']
        if 0 < sequence <= len(state.transactions):
            time_by_version[identifier] = state.transactions[sequence - 1]['timestamp'] * _NS_PER_MS
    for transaction in state.transactions:
        data = transaction['operations'][0]['data']
        message = data['message']
        if message['scope'] != scope:
            continue
        for effect in data['effects']:
            if effect['op'] == 'source-select':
                causes['input_invalidation'] += 1
            if (effect['op'] == 'local-update' and effect['value'].get('stage') == 'rework'
                    and effect['value'].get('reworks_used', 0) > 0):
                causes['substantive_rework'] += 1
            if effect['op'] == 'procedure-step':
                procedure = effect['procedure']
                owner = state.resolve(state.resolve(procedure)['message']['payload']['assignment'], 'assignment')['owner']
                layer = owner['layer']
                if not 1 <= layer < 6:
                    continue
                if effect['step'] in {'handoff', 'receiving_proof', 'receiver_evidence_repair'}:
                    steps[layer].setdefault(procedure['version_id'], {})[effect['step']] = (
                        transaction['timestamp'] * _NS_PER_MS, effect['resolved'], effect['triggers'])
                if effect['step'] == 'receiver_evidence_repair':
                    causes['technical_handoff_repair'] += 1
    edges = []
    for layer in range(1, 6):
        offers = []
        for procedure_id, observed in steps[layer].items():
            if 'handoff' not in observed:
                continue
            offered, references, triggers = observed['handoff']
            subject = references[0]
            accepted = observed.get('receiving_proof')
            valid = state._status(subject, scope)
            repair = observed.get('receiver_evidence_repair')
            bundle = state.resolve(triggers[1], 'product')
            retained = [ref['version_id'] for relationship in bundle.get('related', [])
                        if relationship['slot_id'] == 'answers' for ref in relationship['refs']]
            offers.append({'procedure_id': procedure_id, 'handoff_id': subject['version_id'],
                           'integration_bundle_id': triggers[1]['version_id'],
                           'integration_review_id': triggers[2]['version_id'],
                           'offered_ns': offered, 'accepted_ns': accepted[0] if accepted else None,
                           'time_to_accept_ns': max(0, accepted[0] - offered) if accepted else None,
                           'acceptance_id': accepted[1][0]['version_id'] if accepted else None,
                           'acceptance_assessment_id': accepted[2][-1]['version_id'] if accepted else None,
                           'technical_retry': repair is not None,
                           'reassessment_assignment_id': repair[1][0]['version_id'] if repair else None,
                           'original_receiving_assessment_id': repair[2][2]['version_id'] if repair else None,
                           'retained_answer_ids': retained if repair else [],
                           'applicable': valid['applicable'], 'validity': valid['validity']})
        edges.append({'from_layer': layer, 'to_layer': layer + 1, 'offers': offers})
    return edges, causes, time_by_version


def _prior_attempts(turns):
    previous = {}
    for turn in turns:
        key = (turn['assignment_id'], turn['phase'], turn['basis_id'])
        earlier = previous.get(key)
        if earlier is not None and turn['basis_id'] is not None:
            turn['predecessors'].add(earlier['run_id'])
            if earlier['outcome'] != 'returned':
                turn['retry_of'] = earlier['run_id']
                turn['retry_reason'] = earlier['cause']
        previous[key] = turn


def _receiving_retries(state, turns, edges):
    replacements = {}
    for edge in edges:
        for offer in edge['offers']:
            identifier = offer['original_receiving_assessment_id']
            if identifier is not None:
                context = state.resolve(state.provenance[identifier]['context'], 'context')
                replacements[offer['reassessment_assignment_id']] = context['run_id']
    for turn in turns:
        previous = replacements.get(turn['assignment_id'])
        if previous is not None:
            turn['predecessors'].add(previous)
            if turn['phase'] == 'work' and turn['retry_of'] is None:
                turn['retry_of'] = previous
                turn['retry_reason'] = 'technical_handoff_repair'


def _wait_intervals(rows, scope):
    totals = defaultdict(list)
    begin = {}
    categories = {
        'parallel-capacity': 'capacity', 'question_prerequisites': 'dependency',
        'question-prerequisites': 'dependency', 'receiving_evidence_unavailable': 'dependency',
        'unclassified-question-dependencies': 'dependency', 'human': 'human',
        'operator': 'human', 'operator-paused': 'human', 'l0': 'human',
    }
    for row in rows:
        if row.get('scope', scope) != scope:
            continue
        event = row['event']
        if event not in {'wait_observation', 'invocation_issued'}:
            continue
        reason = row.get('reason', '')
        group = categories.get(reason) if event == 'wait_observation' else None
        if group is None and event == 'wait_observation':
            group = categories.get(row.get('status', ''))
        at = row['monotonic_ns']
        segment = row['segment']
        opened = begin.get(segment)
        if opened is not None:
            previous, start = opened
            if previous != group and start <= at:
                totals[previous, segment].append((start, at))
            if previous == group:
                continue
        if group is not None:
            begin[segment] = group, at
        else:
            begin.pop(segment, None)
    return {kind: _sum_known(_union_duration(intervals)
                             for (category, _), intervals in totals.items() if category == kind)
            for kind in ('dependency', 'capacity', 'human')}


def _operator_wait(state, scope):
    """Calculate closed operator waits supported by exact journal transitions."""
    pauses = {}
    intervals = []
    escalations = {}
    authority_intervals = []
    for transaction in state.transactions:
        data = transaction['operations'][0]['data']
        message = data['message']
        if message['scope'] != scope:
            continue
        at = transaction['timestamp'] * _NS_PER_MS
        event = message['payload'].get('event')
        for effect in data['effects']:
            if effect['op'] == 'episode' and effect['layer'] == 1:
                escalations.setdefault(effect['root']['version_id'], at)
            if effect['op'] == 'event':
                intent = effect['payload']
                if effect['kind'] == 'relay' and intent.get('to_layer') == 0:
                    escalations.setdefault(intent['episode']['version_id'], at)
                elif effect['kind'] == 'owner-resolution' and message['sender']['kind'] == 'authority':
                    begin = escalations.pop(intent['escalation']['version_id'], None)
                    if begin is not None:
                        authority_intervals.append((begin, at))
            if effect['op'] != 'local-update':
                continue
            unit = effect['unit_id']
            status = effect['value'].get('state')
            if status == 'paused' and (event == 'local_budget_pause'
                                       or effect['value'].get('deadline_timeouts')):
                pauses.setdefault(unit, at)
            elif event in {'local_budget_extend', 'local_budget_stop'} and unit in pauses:
                intervals.append((pauses.pop(unit), at))
    return ({'closed_wall_union_ns': _union_duration(intervals), 'open_budget_waits': len(pauses)},
            {'closed_wall_union_ns': _union_duration(authority_intervals),
             'open_authority_waits': len(escalations)})


def _turns(state, rows, scope, times):
    indexed = defaultdict(list)
    ready = defaultdict(list)
    for row in rows:
        if row['event'] == 'work_ready':
            ready[(row.get('assignment_id'), row.get('phase'), row.get('basis_id'))].append(row)
        if row.get('invocation_id'):
            indexed[row['invocation_id']].append(row)
    turns = []
    for invocation_id, invocation in state.invocations.items():
        if invocation['scope'] != scope:
            continue
        physical = indexed[invocation_id]
        for member in invocation['members']:
            context = state.resolve(member['context'], 'context')
            run_id = context['run_id']
            member_key = member['member_key']
            member_rows = [row for row in physical if row.get('run_id', run_id) == run_id
                           and row.get('member_key', member_key) == member_key]
            assignment = context['assignment']
            identifier = assignment['version_id']
            record = state.resolve(assignment, 'assignment')
            phase = context['execution']['phase']
            basis = _latest(member_rows, 'invocation_issued').get('basis_id')
            # The captured ready basis remains the identity when the dispatch
            # telemetry is absent or an older producer omitted its digest.
            if basis is None and 'ready_basis' in context:
                basis = lc._hash(context['ready_basis'])
            issued = invocation['issued_at_ms'] * _NS_PER_MS
            eligible = ready.get((identifier, phase, basis), []) or ready.get((identifier, phase, None), [])
            observed_ready = next((row['wall_ns'] for row in reversed(eligible) if row['wall_ns'] <= issued + _NS_PER_MS), None)
            start = invocation.get('started_at_ms')
            finish = invocation.get('finished_at_ms')
            admitted = _latest(member_rows, 'fabric_complete')
            terminal = _latest(physical, 'provider_timeout')
            final_observation = _latest(physical, 'provider_terminal') or _latest(physical, 'invocation_stopped')
            usage = _latest(physical, 'provider_usage')
            broker = [row for row in member_rows if row['event'] == 'broker']
            detail = [row for row in member_rows if row['event'] == 'broker_detail']
            traffic = detail or broker
            provider_broker = [row for row in physical if row['event'] == 'broker_boundary']
            outcome = state.run_states.get(run_id)
            cause = ('timeout' if terminal or invocation.get('reason') == 'Confirmed native deadline without a result'
                     else 'output_rejection' if outcome == 'quarantined'
                     else 'cancelled' if outcome == 'cancelled' else None)
            started = start * _NS_PER_MS if start is not None else None
            ended = admitted.get('wall_ns', finish * _NS_PER_MS if finish is not None else None)
            duration = max(0, ended - started) if started is not None and ended is not None else None
            durations = {event: _sum_known(row.get('duration_ns') for row in member_rows if row['event'] == event)
                         for event in ('plan', 'context_prepare', 'provider_dispatch_result',
                                       'result_admission', 'fabric_validate', 'fabric_commit')}
            reads = [row for row in member_rows if row['event'] == 'store_read']
            turns.append({
                'run_id': run_id, 'invocation_id': invocation_id, 'assignment_id': identifier,
                'layer': record['owner']['layer'], 'question': record['owner']['question'],
                'responsibility': record['responsibility'], 'phase': phase, 'basis_id': basis,
                'issued_ns': issued, 'ready_observed_ns': observed_ready, 'registered_ns': times.get(identifier),
                'registration_to_ready_ns': (max(0, observed_ready - times[identifier])
                                             if observed_ready is not None and identifier in times else None),
                'ready_to_issue_ns': max(0, issued - observed_ready) if observed_ready is not None else None,
                'started_ns': started, 'finished_ns': ended, 'active_observed_ns': duration,
                'provider_dispatch_ns': _observed_time(_first(physical, 'provider_dispatch')),
                'first_provider_event_ns': _observed_time(_first(physical, 'provider_first')),
                'last_provider_event_ns': _observed_time(_latest(physical, 'provider_last')),
                'provider_internal_breakdown': None,
                'broker': {'calls': len(broker) if broker else None,
                           'latency_ns': _sum_known(row.get('duration_ns') for row in broker),
                           'bytes': _sum_known(row.get('bytes_delta') for row in traffic),
                           'repeated_reads': sum(row.get('repeated_read', False) for row in traffic) if traffic else None},
                'provider_broker_wrapper': {'calls': len(provider_broker) if provider_broker else None,
                                            'latency_ns': _sum_known(row.get('duration_ns') for row in provider_broker)},
                'tokens_cumulative': {key: usage[key] for key in (
                    'input_tokens', 'cached_input_tokens', 'output_tokens', 'reasoning_tokens', 'total_tokens',
                    'cache_creation_input_tokens', 'thread_tokens')
                    if key in usage} or None,
                'token_scope': usage.get('token_scope'),
                'store_reads': {'count': len(reads) if reads else None,
                                **{key: _sum_known(row.get(key) for row in reads)
                                   for key in ('duration_ns', 'lock_wait_ns', 'verify_ns', 'clone_ns', 'projection_ns')}},
                'durations_ns': durations, 'outcome': outcome, 'cause': cause,
                'timeout_phase': terminal.get('last_phase', terminal.get('phase')),
                'termination_status': final_observation.get('termination', final_observation.get(
                    'status', terminal.get('termination', terminal.get('status')))),
                'predecessors': set(), 'retry_of': None, 'retry_reason': None,
            })
    return sorted(turns, key=lambda turn: turn['issued_ns'])


def _dependencies(state, turns, scope):
    ready_runs = {turn['run_id'] for turn in turns}
    choices = {}
    producers = {}
    for identifier, provenance in state.provenance.items():
        reference = provenance.get('context')
        if reference is None:
            continue
        context = state.resolve(reference)
        run = context.get('run_id')
        if run in ready_runs:
            producers[identifier] = run
    for turn in turns:
        context = state.resolve(state.run_details[turn['run_id']]['context'], 'context')
        selection = context['execution'].get('selection')
        if selection and selection['version_id'] in producers:
            turn['predecessors'].add(producers[selection['version_id']])
        assignment = turn['assignment_id']
        point = (scope, assignment)
        if point not in choices:
            # Resolve the exact immutable input path, including mechanical
            # procedure records that have no physical execution of their own.
            pending = list(state.reliance.get(point, []))
            visited = {point}
            required = set()
            while pending:
                item = pending.pop()
                key = state._key(item)
                if key in visited:
                    continue
                visited.add(key)
                run = producers.get(item['ref']['version_id'])
                if run:
                    required.add(run)
                pending.extend(state.reliance.get(key, []))
            choices[point] = required
        turn['predecessors'].update(choices[point])
        turn['predecessors'].discard(turn['run_id'])


def _critical_path(turns, target=None):
    """Find the longest observed active causal chain without counting a batch twice."""
    best = {}
    by_run = {turn['run_id']: turn for turn in turns}
    order = sorted(turns, key=lambda turn: (turn['finished_ns'] is None,
                                            turn['finished_ns'] or turn['issued_ns'], turn['issued_ns']))
    for turn in order:
        if turn['active_observed_ns'] is None:
            continue
        candidates = []
        for run in turn['predecessors']:
            prior = by_run[run]
            if (run in best and prior['invocation_id'] != turn['invocation_id']
                    and prior['finished_ns'] <= turn['started_ns']):
                candidates.append(best[run])
        elapsed, path = max(candidates, default=(0, ()))
        best[turn['run_id']] = elapsed + turn['active_observed_ns'], (*path, turn['run_id'])
    duration, path = best.get(target, (None, ())) if target else max(best.values(), default=(None, ()))
    span = by_run[path[-1]]['finished_ns'] - by_run[path[0]]['started_ns'] if path else None
    return {'active_observed_ns': duration, 'wall_span_ns': span,
            'unclassified_between_turns_ns': max(0, span - duration) if span is not None else None,
            'runs': list(path), 'target_run_id': target,
            'basis': 'Exact recorded input causality and same-mandate attempts with observed nonoverlapping active intervals'}


def _controlling_path(turns, target=None):
    """Trace the latest observed available prerequisite at each causal join."""
    by_run = {turn['run_id']: turn for turn in turns if turn['active_observed_ns'] is not None}
    current = by_run.get(target) if target else max(by_run.values(), key=lambda turn: turn['finished_ns'], default=None)
    end = current
    reverse = []
    visited = set()
    while current is not None:
        reverse.append(current)
        visited.add(current['run_id'])
        prior = [by_run[run] for run in current['predecessors'] if run in by_run and run not in visited
                 and by_run[run]['invocation_id'] != current['invocation_id']
                 and by_run[run]['finished_ns'] <= current['started_ns']]
        current = max(prior, key=lambda turn: (turn['finished_ns'], turn['started_ns'], turn['run_id']), default=None)
    elapsed = sum(turn['active_observed_ns'] for turn in reverse) if reverse else None
    span = end['finished_ns'] - reverse[-1]['started_ns'] if reverse else None
    return {'runs': [turn['run_id'] for turn in reversed(reverse)], 'target_run_id': target,
            'active_observed_ns': elapsed, 'wall_span_ns': span,
            'unclassified_between_turns_ns': max(0, span - elapsed) if span is not None else None,
            'basis': 'Latest observed finished prerequisite at each exact causal join'}


def report(state, rows, scope='default', observation='runtime'):
    """Project a verified Store snapshot and optional telemetry rows.

    Args:
        state: Verified lifecycle snapshot for the engagement, read once by the caller.
        rows: Metadata-only telemetry rows in observed append order.
        scope: Exact admitted use scope to report.
        observation: How the observations were collected, such as controlled fixture.
    Returns:
        JSON-compatible per-turn, matrix, handoff and critical-path observations.
        Durations use integer nanoseconds and unknown measurements use null.
    Raises:
        ValueError: An unknown scope or invalid telemetry version was supplied.
    """
    if scope not in {key[0] for key in state.states} or any(row.get('version') != 1 for row in rows):
        raise ValueError('Expected declared engagement scope and telemetry version 1')
    edges, causes, times = _handoffs(state, scope)
    turns = _turns(state, rows, scope, times)
    _prior_attempts(turns)
    _dependencies(state, turns, scope)
    _receiving_retries(state, turns, edges)
    selected = defaultdict(list)
    for (use, _), reference in state.selections.items():
        if use != scope:
            continue
        record = state.resolve(reference)
        if record.get('product_kind') == 'answer' and state._status(reference, scope)['applicable']:
            owner = record['owner']
            selected[owner['layer'], owner['question']].append(reference['version_id'])
    grouped = defaultdict(list)
    for work in turns:
        grouped[work['layer'], work['question']].append(work)
        if work['cause'] in {'timeout', 'output_rejection'}:
            causes[work['cause']] += 1
        work['predecessors'] = sorted(work['predecessors'])
    matrix = [{'layer': layer, 'question': question,
               'run_ids': [item['run_id'] for item in grouped[layer, question]],
               'current_result_ids': selected[layer, question]}
              for layer in range(1, 7) for question in QUESTIONS]
    accepted = [offer for edge in edges for offer in edge['offers'] if offer['accepted_ns'] is not None]
    bootstrapped = state.transactions[0]['timestamp'] * _NS_PER_MS if state.transactions else None
    turn_ids = {turn['run_id'] for turn in turns}
    for offer in accepted:
        offer['engagement_to_accept_ns'] = max(0, offer['accepted_ns'] - bootstrapped) if bootstrapped is not None else None
        assessment = offer['acceptance_assessment_id']
        context = state.provenance.get(assessment, {}).get('context')
        if context is not None:
            run = state.resolve(context, 'context')['run_id']
            if run in turn_ids:
                offer['causal_path'] = _critical_path(turns, run)
                offer['controlling_predecessor_path'] = _controlling_path(turns, run)
    work_intervals = [(work['started_ns'], work['finished_ns']) for work in turns
                      if work['active_observed_ns'] is not None]
    repeated = [item for item in turns if item['retry_of']]
    without = {work['invocation_id'] for work in turns if work['outcome'] in {'quarantined', 'cancelled'}}
    without.difference_update(work['invocation_id'] for work in turns if work['outcome'] == 'returned')
    spans = {}
    for work in turns:
        if work['active_observed_ns'] is not None:
            spans.setdefault(work['invocation_id'], work)
    largest = sorted(spans.values(), key=lambda item: item['active_observed_ns'], reverse=True)[:5]
    store_reads = [row for row in rows if row['event'] == 'store_read']
    reads_by_source = defaultdict(list)
    for read in store_reads:
        reads_by_source[read.get('source', 'unknown')].append(read)
    budget_wait, authority_wait = _operator_wait(state, scope)
    return {'schema': 'jai.layered-telemetry-report/1', 'engagement': state.engagement,
            'scope': scope, 'journal_head': state.head, 'observation': observation, 'duration_unit': 'ns',
            'matrix': matrix, 'handoffs': edges, 'turns': turns,
            'summary': {'accepted_handoffs': len(accepted),
                        'time_to_accepted_handoff_ns': [item['time_to_accept_ns'] for item in accepted],
                        'engagement_to_accepted_handoff_ns': [item['engagement_to_accept_ns'] for item in accepted],
                        'physical_turns_without_accepted_result': len(without),
                        'repeated_physical_turns': len({item['invocation_id'] for item in repeated}),
                        'active_work_union_ns': _union_duration(work_intervals),
                        'observed_wait_ns': _wait_intervals(rows, scope),
                        'operator_budget_wait': budget_wait, 'operator_authority_wait': authority_wait,
                        'store_reads_by_source': {
                            source: {'count': len(observations),
                                     **{key: _sum_known(row.get(key) for row in observations)
                                        for key in ('duration_ns', 'lock_wait_ns', 'verify_ns', 'clone_ns', 'projection_ns')}}
                            for source, observations in reads_by_source.items()},
                        'largest_active_spans': [{key: item[key] for key in (
                            'invocation_id', 'layer', 'question', 'responsibility', 'phase',
                            'active_observed_ns', 'durations_ns', 'outcome')} for item in largest],
                        'causes': dict(causes), 'critical_path': _critical_path(turns),
                        'controlling_predecessor_path': _controlling_path(turns)},
            'limits': ['Critical path is the longest observed active chain over exact recorded inputs, '
                       'without assigning unobserved wall time to provider reasoning.',
                       'The wall span between chain turns includes unclassified gaps. Explicit waits are '
                       'reported separately and can overlap active physical work.',
                       'Broker, Store read and provider wrapper durations can be nested. Physical shared '
                       'observations appearing on batch members are attributed to the same invocation.',
                       'Clock source is the host UTC clock for admitted journal links and cross-process '
                       'ordering, and each observing process monotonic clock for recorded durations.',
                       'Waits use closed observation intervals within the same process segment.',
                       'A null duration denotes unavailable timing or an open observation.']}


def main(argv=None):
    """Read a private telemetry stream and one verified Store snapshot.

    Args:
        argv: CLI arguments or None for process arguments.
    Returns:
        Zero after writing JSON to stdout.
    Raises:
        OSError, ValueError, ProtocolError: Input cannot be read or verified.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('engagement')
    parser.add_argument('--home', required=True, type=Path)
    parser.add_argument('--telemetry', type=Path)
    parser.add_argument('--scope', default='default')
    parser.add_argument('--observation', default='runtime')
    args = parser.parse_args(argv)
    if Path(args.engagement).name != args.engagement or args.engagement in {'.', '..'}:
        parser.error('Expected exact local engagement identifier')
    rows = []
    timeline = args.telemetry or (args.home / f'{args.engagement}.telemetry.jsonl')
    incomplete_tail = False
    try:
        with timeline.open(encoding='utf-8') as source:
            for line in source:
                if not line.endswith('\n'):
                    incomplete_tail = True
                    break
                if line.strip():
                    rows.append(json.loads(line))
    except FileNotFoundError:
        if args.telemetry is not None:
            raise
    state = lc.Store(args.home / f'{args.engagement}.jsonl', args.engagement).read()
    result = report(state, rows, args.scope, args.observation)
    if incomplete_tail:
        result['limits'].append('An incomplete final telemetry row was omitted. The verified Fabric snapshot remains available.')
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
