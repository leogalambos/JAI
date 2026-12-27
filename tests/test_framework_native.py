# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Replay explicit methodology through the native transport and governed Store."""

import io
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

TOOLS = Path(__file__).resolve().parents[1] / '.ai/runtime/tools'
sys.path.insert(0, str(TOOLS))
import framework_registry
import framework_risk
import governed_claude_transport as claude
import governed_codex_carrier as codex
import governed_dispatch
import governed_layered as layered
import governed_routing as routing
import governed_sabsa_entry as entry
import lifecycle as lc
from test_governed_claude_transport import observation
from test_governed_codex_carrier import AppServer
from test_governed_framework import EXAMPLES, _contribution
from test_governed_native_batches import _choice, _projected_json, _role_result
from test_sabsa_baseline import _complete, make_envelope
import test_governed_native_batches as batches


def _session(tmp_path, transport):
    session_type = layered.ClaudeLayeredSession if transport == 'claude' else layered.LayeredSession
    session, _ = session_type.create(tmp_path, 'pilot', b'Assess the pilot service.',
        transport, 'pilot', single_member=True, sabsa=True, sabsa_row_mode='left-to-right',
        framework_selection=(EXAMPLES / 'native.json').read_bytes())
    return session


def _launch(tmp_path, transport, monkeypatch):
    task = tmp_path / 'task.txt'
    task.write_text('Assess the pilot service.')
    args = ['--transport', transport]
    command = ['start', '--sabsa-row-mode', 'left-to-right', '--home', str(tmp_path), '--engagement', 'pilot',
               '--work-item', 'pilot', '--task', str(task),
               '--framework-selection', str(EXAMPLES / 'native.json')]
    if transport == 'codex':
        # Stop at the external process boundary, then replay each turn through
        # the real carrier against its standard in-process App Server peer.
        def disconnected(_):
            raise ConnectionError('Synthetic App Server is offline')

        monkeypatch.setattr(codex.Stdio, 'open', disconnected)
        with pytest.raises(ConnectionError, match='offline'):
            entry.main(args + ['--codex', sys.executable] + command)
        session_type = layered.LayeredSession
    else:
        stdin = SimpleNamespace(buffer=io.BytesIO(b'{"id":"close","operation":"close"}\n'))
        monkeypatch.setattr(sys, 'stdin', stdin)
        assert entry.main(args + command) == 0
        session_type = layered.ClaudeLayeredSession
    [locator] = tmp_path.glob('*.session.json')
    return session_type.open(locator)


def _contract(session):
    state = session.store.read()
    policy = state.resolve(state.sources[('default', 'role-routing')], 'source')
    descriptor = lc.loads(session.store._blob(policy['material'][0]))
    identifier = descriptor['authoring_contract_blob_id']
    return identifier, lc.loads(session.store._blob(identifier))


@pytest.mark.parametrize('transport', ['codex', 'claude'])
def test_dedicated_ingress_rejects_bad_selection_before_creating_session(tmp_path, transport):
    task = tmp_path / 'task.txt'
    task.write_text('Review a pilot service.')
    selection = tmp_path / 'selection.json'
    selection.write_text('{"profile":"A","profile":"B"}')
    args = ['--transport', transport]
    if transport == 'codex':
        args.extend(['--codex', sys.executable])
    args.extend(['start', '--home', str(tmp_path / 'work'), '--engagement', 'pilot',
                 '--work-item', 'pilot', '--task', str(task), '--framework-selection', str(selection)])
    with pytest.raises(ValueError, match='duplicate'):
        entry.main(args)
    assert not (tmp_path / 'work').exists()


def test_resume_requires_exact_captured_bytes_and_ignores_changed_registry(tmp_path, monkeypatch):
    session = _session(tmp_path, 'codex')
    identifier, contract = _contract(session)

    def unavailable(*args, **kwargs):
        raise AssertionError('Cold resume attempted to resolve a current registry')

    monkeypatch.setattr(framework_registry, 'resolve', unavailable)
    cold = layered.LayeredSession.open(session.locator)
    routing.require_sabsa_session(cold.store, 'codex')
    assert _contract(cold) == (identifier, contract)
    path = cold.store.material / identifier
    path.rename(path.with_suffix('.offline'))
    with pytest.raises((OSError, ValueError)):
        routing.require_sabsa_session(cold.store, 'codex')


def _result(session, packet, transport, cell):
    if packet['execution']['phase'] == 'selection':
        return _choice(packet, transport)
    result = _role_result(session, packet)
    if cell is None:
        return result
    state = session.store.read()
    assignment = state.resolve(packet['assignment'], 'assignment')
    request = state.sources[('default', 'request')]['version_id']
    projection = cell['framework']
    if result['kind'] == 'setter' and projection['mode'] == 'direct':
        result['criteria'].append(dict(projection['criterion'], requirement=assignment['criteria']))
    elif result['kind'] == 'author':
        envelope = make_envelope(cell, source=request)
        if projection['mode'] == 'direct':
            envelope = json.loads(json.dumps(_complete(cell)).replace('source-example', request))
        envelope['scope'] = projection['scope']
        result['materials'] = [{'json': envelope}]
        if projection['mode'] == 'direct':
            result['materials'].append({'json': _contribution(cell, request)})
        result['display_summary'] = 'Pilot charter and scoped design proposal.'
    return result


def _claude_probe(model, schema, value):
    """Simulate the provider's separate response to the redacted shape challenge."""
    shape = claude._synthetic_schema(schema)
    aliases = {}

    def collect(original, redacted):
        if isinstance(original, dict):
            for key, child in redacted.items():
                collect(original[key], child)
        elif isinstance(original, list):
            for child, synthetic in zip(original, redacted):
                collect(child, synthetic)
        elif isinstance(original, str) and original != redacted:
            aliases[original] = redacted

    def substitute(item):
        if isinstance(item, dict):
            return {key: substitute(child) for key, child in item.items()}
        if isinstance(item, list):
            return [substitute(child) for child in item]
        return aliases.get(item, item)

    collect(schema, shape)
    probe = observation('probe', model=model)
    probe.update(status='qualified', probe_result={'enum': {'criterion_id': 'TEST-1'},
                 'shape': substitute(value), 'schema_sha256': claude._digest(shape)})
    return probe


def _complete_native(session, offered, transport, result, directory, *, expected='returned'):
    invocation, prepared = offered['invocation_id'], offered['prepared']
    if transport == 'codex':
        peer = AppServer(directory, prepared, malformed=result['kind'] != 'selection')
        peer.thread, peer.turn = 'thread-' + invocation, 'turn-' + invocation
        if result['kind'] != 'selection':
            peer.prepare_roles = None
            if result['kind'] == 'author':
                result['materials'] = [{'json_text': json.dumps(value['json'])}
                                       for value in result['materials']]
            peer.raw = json.dumps({'format': 'jai.semantic-return/1', 'results': [result]})
            peer.final['text'] = peer.raw
        codex.carry(session, invocation, peer, directory)
    else:
        model = prepared['model_observation']['requested']
        value = {'format': 'jai.semantic-return/1', 'results': [result]}
        probe = _claude_probe(model, prepared['output_schema'], value)
        assert session.claude_route(invocation, probe)['route'] == 'native'
        session.start(invocation, 'claude', 'agent-' + invocation, {'tool': 'Agent'})
        raw = json.dumps(value)
        session.complete(invocation, raw, {'tool': 'Agent', 'status': 'completed'})
    assert session.status(invocation)['members'][0]['state'] == expected


@pytest.mark.parametrize('transport', ['codex', 'claude'])
def test_real_carrier_replay_delivers_same_scoped_method_to_each_question_role(tmp_path, transport, monkeypatch,
                                                                              capsys):
    from governed_fixtures import HumanSigner

    signer = HumanSigner(tmp_path / 'owner', monkeypatch)
    signer.keys['human']['entry']['signer'] = 'L0-operator'
    session = _launch(tmp_path, transport, monkeypatch)
    directory = tmp_path / 'receipts'
    directory.mkdir()
    before = _review_first_cell(session, transport, directory)
    proposal = _revise(session, transport, 'customer', capsys)
    result = session.store.submit(*_signed(session, signer, proposal['owner_decision']))
    assert result['status'] == 'committed', result
    cold = type(session).open(session.locator)
    assert not cold.store.read()._governing_input(cold.store.read()._point(before, 'default'), True)
    after = _review_first_cell(cold, transport, directory)
    assert before != after
    assert cold.store.read()._baseline_deliveries[after['version_id']]['framework']['digest'] == proposal['impact']['after']


def _review_first_cell(session, transport, directory):
    """Deliver and independently review one current cell over the actual carrier."""
    _, contract = _contract(session)
    seen = set()
    for ordinal in range(24):
        offered = session.next()
        if ordinal == 0 and transport == 'claude':
            assert session.status(offered['invocation_id'])['state'] == 'prepared'
            offered['prepared'] = session.prepare(offered['invocation_id'])
        prepared = offered['prepared']
        [member] = prepared['model_view']['members']
        [executed] = prepared['members']
        packet = executed['packet']
        cell = None
        owner = member['owner']
        if owner['work_kind'] == 'question' and member['phase'] == 'work':
            coordinate = f"L{owner['layer']}.{owner['question']}"
            procedure = _projected_json(session, member['resources']['procedure'])
            cell = _projected_json(session, procedure['authoring_contract'])['cell']
            assert cell == contract['cells'][coordinate]
            assert 'methodology' not in cell
            if coordinate == 'L1.what':
                seen.add(member['responsibility'])
                if member['responsibility'] == 'reviewer':
                    checked = _projected_json(session, procedure['framework_assessment'])
                    assert checked['digest'] == contract['methodology']['lock']['digest']
                    assert not checked['blocking']
        result = _result(session, packet, transport, cell)
        _complete_native(session, offered, transport, result, directory)
        if seen == {'setter', 'author', 'reviewer'}:
            break
    assert seen == {'setter', 'author', 'reviewer'}
    cold = type(session).open(session.locator)
    routing.require_sabsa_session(cold.store, transport)
    state = cold.store.read()
    assert any(item['coordinate'] == 'L1.what' for item in state._baseline_deliveries.values())
    assert any(value['kind'] == 'delivery.assessment' for value in state.versions.values())
    return packet['assessment_basis']['subject']


def test_missing_framework_material_cannot_get_a_positive_review(tmp_path):
    session = _session(tmp_path, 'codex')
    directory = tmp_path / 'receipts'
    directory.mkdir()
    for _ in range(24):
        offered = session.next()
        [member] = offered['prepared']['members']
        packet = member['packet']
        state = session.store.read()
        assignment = state.resolve(packet['assignment'], 'assignment')
        owner = assignment['owner']
        cell = None
        if owner['work_kind'] == 'question':
            coordinate = f"L{owner['layer']}.{owner['question']}"
            snapshot = state.assignment_routing(assignment)['snapshot']
            cell = json.loads(snapshot['authoring_contract']['cells'][coordinate])['cell']
        result = _result(session, packet, 'codex', cell)
        if result['kind'] == 'author' and coordinate == 'L1.what':
            result['materials'] = result['materials'][:1]
        if result['kind'] == 'reviewer' and coordinate == 'L1.what':
            answer = packet['assessment_basis']['subject']['version_id']
            assert state._baseline_deliveries[answer]['framework']['blocking']
            _complete_native(session, offered, 'codex', result, directory, expected='quarantined')
            current = session.store.read()
            assert not any(value['kind'] == 'delivery.assessment' and
                           value['content']['record']['subject']['version_id'] == answer
                           for value in current.versions.values())
            return
        _complete_native(session, offered, 'codex', result, directory)
    pytest.fail('The simulation did not reach independent review')


def _pilot_sources(session, report):
    """Replace fictional report identities with the exact admitted synthetic inputs."""
    state = session.store.read()
    substitutions = {}
    for item in report['evidence']:
        ref = state.sources[('default', 'project-input:' + item['kind'])]
        source = state.resolve(ref, 'source')
        substitutions[item['id']] = ref['version_id']
        substitutions[item['blob']] = source['material'][0]
    raw = lc.canonical(report).decode()
    for original, current in substitutions.items():
        raw = raw.replace(original, current)
    return lc.loads(raw)


def _pilot_distances(cells):
    distances = {name: 0 for name in cells if name.startswith('L1.')}
    while len(distances) < len(cells):
        additions = {name: min(distances[parent] for parent in spec['relationships']['upstream']
                               if parent in distances) + 1
                     for name, cell in cells.items() if name not in distances
                     for spec in [cell['baseline']['specification']]
                     if set(spec['relationships']['upstream']) & distances.keys()}
        assert additions
        distances.update(additions)
    return distances


@pytest.mark.parametrize('transport', ['codex', 'claude'])
def test_six_layer_native_store_reconciles_the_shared_risk_report(tmp_path, monkeypatch, capsys, transport):
    """Exercise all 36 real assignments, reviews, handoffs and output gates offline."""
    from governed_fixtures import HumanSigner

    signer = HumanSigner(tmp_path / 'owner', monkeypatch)
    signer.keys['human']['entry']['signer'] = 'L0-operator'
    report = lc.loads((EXAMPLES / 'composed-report.json').read_bytes())
    inputs = {item['kind']: ('Synthetic pilot record for ' + item['kind']).encode()
              for item in report['evidence']}
    scope = {'format': 'jai.sabsa-engagement-scope/1', 'scope': report['context']['scope'],
             'purpose': 'Explore candidate controls and limitations for the reading service',
             'stage': 'detailed-design', 'required_types': {}, 'subjects': {},
             'observed_inputs': ['project-input:operation']}
    session_type = layered.ClaudeLayeredSession if transport == 'claude' else layered.LayeredSession
    session, _ = session_type.create(tmp_path, 'six-layer-pilot', b'Pilot service scoped design.',
        transport, 'pilot', sabsa=True, sabsa_scope=lc.canonical(scope), project_inputs=inputs,
        single_member=transport == 'claude',
        framework_selection=(EXAMPLES / 'composed.json').read_bytes())
    _, contract = _contract(session)
    cells = contract['cells']
    distances = _pilot_distances(cells)
    report = _pilot_sources(session, report)
    identities = framework_risk.identities(report)
    original = batches._role_result

    def pilot(session, packet, conditional_question=None, *, state=None):
        if packet['execution']['phase'] == 'selection':
            return _choice(packet, transport)
        result = original(session, packet, conditional_question, state=state)
        if transport == 'claude' and result['kind'] == 'integrator':
            result['answers'] = batches.provider.ASSIGNED_REVIEWED_ANSWERS
            result['display_summary'] = 'Integrate the six independently reviewed answers.'
        if result['kind'] not in {'setter', 'author'}:
            return result
        state = session.store.read() if state is None else state
        assignment = state.resolve(packet['assignment'], 'assignment')
        owner = assignment['owner']
        if owner['work_kind'] != 'question':
            return result
        coordinate = f"L{owner['layer']}.{owner['question']}"
        cell = cells[coordinate]
        projection = cell['framework']
        if result['kind'] == 'setter':
            if projection['mode'] == 'direct':
                result['criteria'].append(dict(projection['criterion'], requirement=assignment['criteria']))
            return result
        targets = {target for group in projection.get('baseline_targets', {}).values() for target in group}
        envelope = _complete(cell, kind=sorted(targets)[0] if targets else None)
        if owner['layer'] > 1:
            parent = next(name for name in cell['baseline']['specification']['relationships']['upstream']
                          if distances[name] < distances[coordinate])
            envelope['relations'][0].update(target_cell=parent, target_artefact='pilot-artefact')
        elif envelope['relations']:
            envelope['relations'][0]['target_artefact'] = 'pilot-artefact'
        envelope.update(scope=scope['scope'], stage=scope['stage'])
        envelope = json.loads(json.dumps(envelope).replace('source-example', assignment['criteria']['version_id']))
        request = state.sources[('default', 'request')]['version_id']
        envelope['scope_source_refs'].append(request)
        result['materials'] = [{'json': envelope}]
        if projection['mode'] == 'direct':
            contribution = _contribution(cell, request)
            for name, row in contribution['contributions'].items():
                row['refs'] = {kind: sorted(identities[kind]) for kind in row['refs']}
                if name in projection['upstream_targets']:
                    [version] = [key for key, answer in state._baseline_deliveries.items()
                                 if answer['coordinate'] == 'L1.why' and state._status(
                                     state._reference(key), 'default')['applicable']]
                    row['upstream_product'] = version
            result['materials'].append({'json': contribution})
            if coordinate == 'L6.why':
                result['materials'].append({'json': report})
        return result

    monkeypatch.setattr(batches, '_role_result', pilot)

    def complete(session):
        # Claude issues individual selections and work for each local role.
        for ordinal in range(264 if transport == 'claude' else 190):
            offered = session.next()
            if offered['status'] == 'waiting':
                break
            assert offered['status'] == 'invoke', (ordinal, offered)
            if transport == 'codex':
                batches._finish_offered(session, offered)
            else:
                [member] = offered['prepared']['members']
                result = pilot(session, member['packet'])
                _complete_native(session, offered, transport, result, tmp_path)
        else:
            pytest.fail('Synthetic progression did not terminate')
        [completed] = offered['completed_results']
        subject = completed['subject']
        status = session.output_status(subject)
        assert status['qualified'] and not status['accepted'] and not status['release_eligible']
        delivery = status['baseline_delivery']
        assert set(delivery['assessed_cells']) == set(cells)
        assert not delivery['blocking'], delivery['blocking']
        assessments = delivery['assessed_cells']
        final = assessments['L6.why']['assessment']['framework']
        assert final['assessment']['status'] == 'complete'
        for name in cells['L6.why']['framework']['upstream_targets']:
            assert final['contributions'][name]['upstream_product'] == assessments['L1.why']['product']['version_id']
        assert session.store.read().sources['default', 'role-routing']['version_id'] in {
            point['ref']['version_id'] for point in status['closure']}
        return subject, status

    subject, status = complete(session)
    cold = session_type.open(session.locator)
    assert cold.output_status(subject)['baseline_delivery'] == status['baseline_delivery']
    old_action = _accept_and_release(cold, signer, subject, status, tmp_path)
    proposal = _revise(cold, transport, 'customer', capsys)
    affected = {point['ref']['version_id'] for point in proposal['impact']['affected']}
    assert subject['ref']['version_id'] in affected
    assert {cell['product']['version_id'] for cell in status['baseline_delivery']['assessed_cells'].values()} <= affected
    raw, proof = _signed(cold, signer, proposal['owner_decision'])
    result = cold.store.submit(raw, authority_proof=proof)
    assert result['status'] == 'committed', result
    stale = cold.store.evaluate(subject['ref'])
    assert not stale['qualified'] and not stale['accepted'] and not stale['release_eligible']
    state = cold.store.read()
    assert all(not state._governing_input(point, True) for point in status['proofs'])
    handoffs = [point for point in status['closure']
                if state.resolve(point['ref']).get('product_kind') == 'handoff']
    assert handoffs
    with pytest.raises(lc.ERROR):
        cold.local_entry(handoffs[0], 'receiver')
    assert state.sources['default', 'request'] == session.methodology()['inputs'][0]
    assert state._governing_input(state._point(state.sources['default', 'request'], 'default'), True)
    assert cold.store.submit(*old_action)['status'] == 'rejected'
    with pytest.raises(lc.ERROR):
        cold.prepare_human({'action': 'accept', 'subject': subject['ref'], 'reason': 'Historical basis',
                            'closure_hash': status['closure_hash']}, 'delivery-accept')
    cold = session_type.open(session.locator)
    _, contract = _contract(cold)
    cells = contract['cells']
    report = _pilot_sources(cold, lc.loads((EXAMPLES / 'customer-report.json').read_bytes()))
    identities = framework_risk.identities(report)
    renewed, reviewed = complete(cold)
    assert renewed != subject and reviewed['closure_hash'] != status['closure_hash']
    _reject_historical_subject(cold, signer, subject, status, renewed, reviewed, tmp_path)
    _accept_and_release(cold, signer, renewed, reviewed, tmp_path)
    replayed = session_type.open(session.locator)
    assert replayed.store.evaluate(renewed['ref'])['release_eligible']
    assert not replayed.store.evaluate(subject['ref'])['accepted']
    signer.rotate('human', previous_state='revoked')
    assert not replayed.store.evaluate(renewed['ref'])['release_eligible']


def _reject_historical_subject(session, signer, old, historical, current, reviewed, tmp_path):
    """Deliberately sign a stale subject at the current head to test admission itself."""
    import governed_delivery as wire

    decision = {'action': 'accept', 'subject': current['ref'], 'reason': 'Synthetic disposition',
                'closure_hash': reviewed['closure_hash']}
    prepared = session.prepare_human(decision, 'delivery-accept')
    raw, proof = _signed(session, signer, prepared)
    wrong = lc.loads(raw)
    wrong['payload']['subject'] = old['ref']
    wrong['message_id'] = wire.message_id(wrong)
    assert session.store.submit(lc.canonical(wrong), proof)['status'] == 'rejected'
    wrong['payload']['closure_hash'] = historical['closure_hash']
    intent = wire.action_descriptor(wrong, session.store.read().policy_digest(wrong))
    path = tmp_path / 'historical-intent.json'
    path.write_bytes(lc.canonical(intent))
    proof = signer.wrapper('delivery-accept', path, session.store.path,
                           {'intent': intent, 'intent_digest': lc._hash(intent)})
    wrong['payload']['authority_proof'] = lc.blob(wire.proof_bytes(proof)[0])
    wrong['message_id'] = wire.message_id(wrong)
    result = session.store.submit(lc.canonical(wrong), proof)
    assert result['status'] == 'rejected' and result['error']['code'] == 'P_PROOF', result


def _accept_and_release(session, signer, subject, status, tmp_path):
    """Exercise exact signed use, including stale, unsigned and altered authority."""
    import governed_delivery as wire

    reason = 'Synthetic disposition. ' + ' '.join(status['baseline_delivery']['material_limitations'])
    decision = {'action': 'accept', 'subject': subject['ref'], 'reason': reason,
                'closure_hash': status['closure_hash']}
    proposal = session.prepare_human(decision, 'delivery-accept')
    assert session.store.submit(lc.canonical(proposal['message']))['status'] == 'rejected'
    raw, proof = _signed(session, signer, proposal)
    state = session.store.read()
    product = status['baseline_delivery']['assessed_cells']['L6.why']['product']
    report = state.resolve(product, 'product')['material'][-1]
    evidence = state.resolve(state.sources['default', 'project-input:operation'], 'source')['material'][0]
    for identifier in (report, evidence):
        path = session.store.material / identifier
        original = path.read_bytes()
        try:
            path.write_bytes(b'altered')
            assert session.store.submit(raw, proof)['status'] == 'rejected'
        finally:
            path.write_bytes(original)
    wrong = lc.loads(raw)
    wrong['scope'] = 'other'
    wrong['message_id'] = wire.message_id(wrong)
    assert session.store.submit(lc.canonical(wrong), proof)['status'] == 'rejected'
    import copy
    altered = copy.deepcopy(proof)
    altered['receipt']['signature'] = 'A' * len(proof['receipt']['signature'])
    wrong = lc.loads(raw)
    wrong['payload']['authority_proof'] = lc.blob(wire.proof_bytes(altered)[0])
    wrong['message_id'] = wire.message_id(wrong)
    assert session.store.submit(lc.canonical(wrong), altered)['status'] == 'rejected'
    result = session.store.submit(raw, proof)
    assert result['status'] == 'committed', result
    accepted = session.output_status(subject)
    assert accepted['accepted'] and not accepted['release_eligible']
    release = dict(decision, action='release', acceptance=accepted['acceptances'][0])
    proposal = session.prepare_human(release, 'delivery-release')
    stale = _signed(session, signer, session.prepare_human(decision, 'delivery-accept'))
    result = session.store.submit(*_signed(session, signer, proposal))
    assert result['status'] == 'committed', result
    assert session.store.evaluate(subject['ref'])['release_eligible']
    export = session.export_result(tmp_path / subject['ref']['version_id'], 'pilot')
    assert export['accepted']
    return stale


def _signed(session, signer, prepared):
    """Bind the disposable owner's proof to the exact prepared decision."""
    import governed_delivery as wire

    message = prepared['message']
    proof = signer.wrapper(prepared['request']['kind'], Path(prepared['package']) / 'intent.json',
                           session.store.path, prepared['request']['parameters'])
    message['payload']['authority_proof'] = lc.blob(wire.proof_bytes(proof)[0])
    message['message_id'] = wire.message_id(message)
    return lc.canonical(message), proof


def _revise(session, transport, selection, capsys):
    state = session.store.read()
    old = state.sources['default', 'role-routing']
    args = ['--transport', transport, 'revise', '--session', str(session.locator),
            '--expected-head', state.head, '--previous', old['version_id'],
            '--framework-selection', str(EXAMPLES / (selection + '.json')),
            '--reason', 'Adopt the revised service tolerance.', '--evidence', 'request']
    capsys.readouterr()
    assert entry.main(args) == 0
    proposal = json.loads(capsys.readouterr().out)
    with pytest.raises(lc.ERROR, match='exact current head'):
        entry.main(args)
    return proposal


@pytest.mark.parametrize('transport', ['codex', 'claude'])
def test_methodology_revision_uses_signed_current_source(tmp_path, monkeypatch, capsys, transport):
    """Exercise proposal, rejection, activation, retry and cold continuation through both launchers."""
    from governed_fixtures import HumanSigner

    signer = HumanSigner(tmp_path / 'owner', monkeypatch)
    signer.keys['human']['entry']['signer'] = 'L0-operator'
    session = _session(tmp_path, transport)
    original, old = _contract(session)
    proposal = _revise(session, transport, 'customer', capsys)
    assert _contract(session)[0] == original
    assert proposal['impact']['before'] == old['methodology']['lock']['digest']
    assert len(proposal['impact']['cells']) == 36
    prepared = proposal['owner_decision']
    head = session.store.read().head
    recovered = session.methodology(proposal['proposal']['version_id'], head)
    assert recovered['impact'] == proposal['impact']
    assert recovered['owner_decision']['message']['payload'] == prepared['message']['payload']
    assert session.store.submit(lc.canonical(prepared['message']))['status'] == 'rejected'
    raw, proof = _signed(session, signer, prepared)
    if transport == 'codex':
        import time

        signer.rotate('human', previous_state='retired')
        signer.keys['human']['entry']['signer'] = 'Different-owner'
        other = _revise_owner_attempt(session, signer, prepared)
        assert other['status'] == 'rejected' and other['error']['code'] == 'P_SCOPE'
        signer.keys['human']['entry']['signer'] = 'L0-operator'
        raw, proof = _signed(session, signer, session.methodology(
            proposal['proposal']['version_id'], head)['owner_decision'])
        with monkeypatch.context() as clock:
            clock.setattr(time, 'time', lambda: (prepared['message']['expires_at_ms'] + 1) / 1000)
            assert session.store.submit(raw, proof)['status'] == 'rejected'
        path = session.store.material / proposal['impact']['projection']
        material = path.read_bytes()
        path.write_bytes(b'changed')
        assert session.store.submit(raw, proof)['status'] == 'rejected'
        path.write_bytes(material)
        inode = session.store.path.stat().st_ino
        original_write = lc.os.write

        def partial(fd, data):
            if lc.os.fstat(fd).st_ino == inode:
                original_write(fd, data[:27])
                raise OSError('Interrupted journal append')
            return original_write(fd, data)

        with monkeypatch.context() as fault:
            fault.setattr(lc.os, 'write', partial)
            assert session.store.submit(raw, proof)['status'] == 'rejected'
        assert session.store.read().head == head
        assert _contract(session)[0] == original
    result = session.store.submit(raw, authority_proof=proof)
    assert result['status'] == 'committed', result
    assert session.store.submit(raw, authority_proof=proof)['status'] == 'already_committed'
    monkeypatch.setattr(framework_registry, 'resolve', lambda *args, **kwargs: pytest.fail('ambient registry'))
    import governed_framework

    monkeypatch.setattr(governed_framework, '_matrix', lambda *args: pytest.fail('ambient elements'))
    monkeypatch.setattr(framework_registry, '_registry_schema', lambda: pytest.fail('ambient schema'))
    cold = type(session).open(session.locator)
    routing.require_sabsa_session(cold.store, transport)
    revised, contract = _contract(cold)
    assert revised == proposal['impact']['projection']
    assert contract['methodology']['lock']['digest'] == proposal['impact']['after']
    assert len(cold._roots()) == 2
    assert cold.store._blob(original) == lc.canonical(old)
    signer.rotate('human', previous_state='revoked')
    with pytest.raises(governed_dispatch.DispatchError, match='revoked'):
        cold.next()
    assert type(session).open(session.locator).store.read().head == cold.store.read().head
    (cold.store.material / revised).unlink()
    with pytest.raises((OSError, ValueError, lc.ERROR)):
        type(session).open(session.locator)


def _revise_owner_attempt(session, signer, prepared):
    """Submit an authentic test signature from a different enrolled identity."""
    pending = prepared['message']['payload']['verification_path']
    candidate = session.methodology(pending['version_id'], session.store.read().head)
    return session.store.submit(*_signed(session, signer, candidate['owner_decision']))


def test_methodology_proposal_requires_current_lock_and_evidence(tmp_path):
    """Reject missing enrollment, incompatible scope and stale or unknown sources before registration."""
    session = _session(tmp_path, 'codex')
    state = session.store.read()
    current = session.methodology()
    selection = (EXAMPLES / 'customer.json').read_bytes()
    request = state.sources['default', 'request']
    replacement, impact = routing.propose_methodology(session.store, state, selection, 'Pilot', [request])
    assert replacement['owner'] == impact['owner']
    assert impact['previous'] == current['source']
    assert session.store.read().head == current['head']
    with pytest.raises(ValueError, match='current input'):
        routing.propose_methodology(session.store, state, selection, 'Pilot', [current['source']])
    with pytest.raises(lc.ERROR, match='exact current'):
        session.propose_methodology(selection, expected_head=current['head'], previous='wrong',
                                    reason='Pilot', evidence=['request'])
    with pytest.raises(ValueError):
        session.propose_methodology(lc.canonical({**lc.loads(selection), 'scope': 'Different service'}),
            expected_head=current['head'], previous=current['source']['version_id'],
            reason='Pilot', evidence=['request'])
    historical, _ = layered.LayeredSession.create(tmp_path, 'historical', b'Pilot.', 'codex',
                                                   'pilot', sabsa=True)
    assert historical.methodology()['lock'] is None
    prior = historical.methodology()
    with pytest.raises(ValueError, match='prior methodology'):
        historical.propose_methodology(selection, expected_head=prior['head'],
            previous=prior['source']['version_id'], reason='Pilot', evidence=['request'])
