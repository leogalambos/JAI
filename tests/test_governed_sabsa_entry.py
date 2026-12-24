# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Verify SABSA enrollment and retirement of the general launch boundary."""

import json
import hashlib
from pathlib import Path
import subprocess
import sys

import pytest

TOOLS = Path(__file__).resolve().parents[1] / '.ai/runtime/tools'
sys.path.insert(0, str(TOOLS))

import governed_layered as layered
import governed_codex_carrier as codex
import governed_routing as routing
import governed_sabsa_entry as sabsa
from test_governed_native_batches import _finish_offered, _projected_json


def _contract():
    version = 'sample-standard'
    cells = {}
    for layer in range(1, 7):
        for number, question in enumerate(layered.provider.QUESTIONS, 1):
            coordinate = f'L{layer}.{question}'
            cells[coordinate] = {
                'version': version, 'cell_id': f'L{layer}.{number}',
                'assignment': f'Identify the applicable security architecture concerns for {coordinate}.',
                'inputs': 'Read the authoritative material.',
                'deliverables': 'Produce a traceable specification.',
                'record_schema': 'Use the specified security architecture fields.',
                'review': 'Check traceability and justify any omissions.',
                'method_discovery': 'Identify an applicable method.',
                'engagement': 'Work within the supplied service scope.',
                'common_schema': {'type': 'object'},
            }
    return {'protocol': 'jai.authoring-contract/1', 'version': version, 'cells': cells}


def _raw(contract=None):
    return json.dumps(_contract() if contract is None else contract).encode()


def test_validate_contract_rejects_missing_or_misaddressed_normative_cells():
    """A general authoring JSON package cannot masquerade as the SABSA matrix."""
    routing.validate_sabsa_contract(_raw())
    with pytest.raises(ValueError, match='compile-authoring-contract'):
        routing.validate_sabsa_contract(None)
    contract = _contract()
    contract['cells']['L6.when']['cell_id'] = 'L6.5'
    with pytest.raises(ValueError, match='L6.when'):
        routing.validate_sabsa_contract(_raw(contract))


def test_builtin_enrollment_pins_every_cell_with_optional_extension():
    """The default and custom route select the same immutable baseline."""
    default = routing.enroll_sabsa_contract()
    extension = _contract()
    combined = routing.enroll_sabsa_contract(_raw(extension))
    assert routing.baseline_digest(default) == routing.baseline_digest(combined)
    cells = json.loads(combined)['cells']
    assert len(cells) == 36
    assert all(cells[key]['assignment'] == value['assignment'] for key, value in extension['cells'].items())
    assert all('baseline' in cell for cell in cells.values())
    with pytest.raises(ValueError):
        routing.enroll_sabsa_contract(b'{}')
    with pytest.raises(ValueError):
        routing.baseline_digest(_raw())
    altered = json.loads(combined)
    altered['cells']['L6.when']['baseline']['profile_digest'] = '0' * 64
    with pytest.raises(ValueError):
        routing.baseline_digest(_raw(altered))


def test_immutable_baseline_profile_rejects_replaced_scope_or_projection():
    """The enrollment profile binds the contract independently of routing revisions."""
    raw = routing.enroll_sabsa_contract()
    models = {routing.SABSA_PROFILE_KEY: routing.SABSA_PROFILE,
              routing.SABSA_BASELINE_KEY: routing.baseline_digest(raw),
              routing.SABSA_PROJECTION_KEY: hashlib.sha256(raw).hexdigest()}
    identifier = routing.baseline_profile_id(models)
    routing.validate_baseline_binding(identifier, models, new=True)
    routing.validate_baseline_binding('native-layered', {})
    with pytest.raises(ValueError, match='current baseline enrollment marker'):
        routing.baseline_profile_id({})
    with pytest.raises(ValueError, match='immutable SABSA baseline engagement profile'):
        routing.validate_baseline_binding(identifier, {**models, routing.SABSA_SCOPE_KEY: {'scope': 'Changed'}})
    with pytest.raises(ValueError, match='current baseline enrollment marker'):
        routing.validate_baseline_binding(identifier, {})
    with pytest.raises(ValueError, match='Historical SABSA marker'):
        routing.validate_baseline_binding('native-layered', {routing.SABSA_PROFILE_KEY: 'sabsa/1'}, new=True)
    routing.validate_baseline_binding('native-layered', {routing.SABSA_PROFILE_KEY: 'sabsa/1'})
    material = {'descriptor': json.dumps({'models_blob_id': 'models',
                    'authoring_contract_blob_id': 'contract'}).encode(),
                'models': json.dumps(models).encode(), 'contract': raw}
    record = {'material': ['descriptor', 'models', 'contract']}
    routing.validate_baseline_policy_source(record, material.__getitem__, identifier)
    routing.validate_baseline_policy_source(record, material.__getitem__, identifier, new=True)
    material['contract'] = raw + b' '
    with pytest.raises(ValueError, match='does not preserve'):
        routing.validate_baseline_policy_source(record, material.__getitem__, identifier)
    with pytest.raises(ValueError, match='exact declared'):
        routing.validate_baseline_policy_source({'material': ['descriptor', 'models']}, material.__getitem__, identifier)
    material['contract'] = raw
    broken_scope = {**models, routing.SABSA_SCOPE_KEY: {'scope': 'Incomplete raw scope'}}
    material['models'] = json.dumps(broken_scope).encode()
    with pytest.raises(ValueError, match='Invalid explicit SABSA engagement scope'):
        routing.validate_baseline_policy_source(record, material.__getitem__, routing.baseline_profile_id(broken_scope), new=True)
    scope = {'format': 'jai.sabsa-engagement-scope/1', 'scope': 'Pilot service', 'purpose': 'Confirm the design',
             'stage': 'conceptual', 'required_types': {}, 'subjects': {}, 'observed_inputs': ['project-input:log.json']}
    observed_scope = {**models, routing.SABSA_SCOPE_KEY: scope}
    material['models'] = json.dumps(observed_scope).encode()
    with pytest.raises(ValueError, match='actual supplied project inputs'):
        routing.validate_baseline_policy_source(record, material.__getitem__, routing.baseline_profile_id(observed_scope), new=True)
    routing.validate_baseline_policy_source(record, material.__getitem__, routing.baseline_profile_id(observed_scope),
                                           new=True, observed_inputs={'project-input:log.json'})
    # A self-consistent new digest cannot substitute an altered normative profile.
    import lifecycle as lc
    forged = json.loads(raw)
    forged['cells']['L1.what']['baseline']['specification']['artefacts'][0]['required_properties'].clear()
    header = forged['cells']['L1.what']['baseline']['profile_header']
    canonical = {**header, 'cells': {key: cell['baseline']['specification'] for key, cell in forged['cells'].items()}}
    digest = hashlib.sha256(lc.canonical(canonical)).hexdigest()
    for cell in forged['cells'].values():
        cell['baseline']['profile_digest'] = digest
    material['contract'] = json.dumps(forged, ensure_ascii=False).encode()
    models.update({routing.SABSA_BASELINE_KEY: digest,
                   routing.SABSA_PROJECTION_KEY: hashlib.sha256(material['contract']).hexdigest()})
    material['models'] = json.dumps(models).encode()
    with pytest.raises(ValueError, match='installed normative baseline'):
        routing.validate_baseline_policy_source(record, material.__getitem__, routing.baseline_profile_id(models), new=True)


@pytest.mark.parametrize('policy_id', ['role-routing', 'other-routing-policy'])
def test_low_level_new_bootstrap_cannot_enroll_historical_sabsa_marker(tmp_path, monkeypatch, policy_id):
    """Exercise the authoritative Store ingress outside the native startup helper."""
    import lifecycle as lc
    import governed_delivery as wire
    from governed_fixtures import GovernedHarness

    host = GovernedHarness(tmp_path, monkeypatch, engagement='legacy-marker-bypass')
    message = host.bootstrap_message()
    source = next(item for item in message['payload']['l0_inputs'] if item['logical_id'] == 'role-routing')
    source['logical_id'] = policy_id
    record = source['record']
    old_descriptor = record['material'][0]
    descriptor = lc.loads(host.store._blob(old_descriptor))
    old_models = descriptor['models_blob_id']
    models = lc.loads(host.store._blob(old_models))
    models[routing.SABSA_PROFILE_KEY] = 'sabsa/1'
    descriptor['models_blob_id'] = host.store.put_blob(lc.canonical(models))
    descriptor['authoring_contract_blob_id'] = host.store.put_blob(_raw())
    record['material'] = [host.store.put_blob(lc.canonical(descriptor)), descriptor['models_blob_id'],
                          descriptor['authoring_contract_blob_id'],
                          *[item for item in record['material'] if item not in {old_descriptor, old_models}]]
    message['message_id'] = wire.message_id(message)
    result = host.send(message)
    assert result['status'] == 'rejected'
    assert 'Historical SABSA marker' in result['error']['message']
    assert not host.store.read().initialized


def test_generic_routing_source_cannot_add_historical_marker_after_bootstrap(tmp_path, monkeypatch):
    import copy
    import lifecycle as lc
    from governed_fixtures import GovernedHarness

    host = GovernedHarness(tmp_path, monkeypatch, engagement='legacy-marker-replacement')
    host.bootstrap()
    state = host.store.read()
    record = copy.deepcopy(state.resolve(state.sources[('default', 'role-routing')], 'source'))
    old_descriptor = record['material'][0]
    descriptor = lc.loads(host.store._blob(old_descriptor))
    old_models = descriptor['models_blob_id']
    models = lc.loads(host.store._blob(old_models))
    models[routing.SABSA_PROFILE_KEY] = 'sabsa/1'
    descriptor['models_blob_id'] = host.store.put_blob(lc.canonical(models))
    descriptor['authoring_contract_blob_id'] = host.store.put_blob(_raw())
    record['material'] = [host.store.put_blob(lc.canonical(descriptor)), descriptor['models_blob_id'],
                          descriptor['authoring_contract_blob_id'],
                          *[item for item in record['material'] if item not in {old_descriptor, old_models}]]
    result = host.send(host.message('record_proposal', {'record_type': 'source', 'logical_id': 'role-routing', 'record': record}))
    assert result['status'] == 'rejected'
    assert 'preserve enrolled baseline' in result['error']['message']
    assert host.store.read().head == state.head


def test_require_session_distinguishes_sabsa_from_a_historical_contract_run(tmp_path):
    """Resume only a pinned SABSA enrollment even when a historical run had the same cells."""
    for engagement, dedicated in [('historical', False), ('architecture', True)]:
        session, _ = layered.LayeredSession.create(tmp_path, engagement, b'Bounded security architecture.',
            'codex', 'backup', authoring_contract=_raw(), sabsa=dedicated)
        cold = layered.LayeredSession.open(session.locator)
        if dedicated:
            routing.require_sabsa_session(cold.store, 'codex')
            with pytest.raises(ValueError, match='provider captured at enrollment'):
                routing.require_sabsa_session(cold.store, 'claude')
        else:
            with pytest.raises(ValueError, match='retired'):
                routing.require_sabsa_session(cold.store, 'codex')


def test_sabsa_rejects_assisted_row_order_before_writing_journal(tmp_path):
    """Policy selection rejects both global and per-layer model-built prerequisites."""
    for selection in ({'sabsa_row_mode': 'llm-assisted'}, {'sabsa_row_modes': {'1': 'llm-assisted'}}):
        with pytest.raises(ValueError, match='deterministic and left-to-right'):
            layered.LayeredSession.create(tmp_path, 'architecture', b'Bounded security architecture.',
                'codex', 'backup', authoring_contract=_raw(), sabsa=True, **selection)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize(('script', 'options'), [
    ('governed_codex_carrier.py', []), ('governed_layered.py', ['--provider', 'claude']),
])
@pytest.mark.parametrize('command', ['start', 'resume'])
def test_executable_legacy_carriers_decline_run(script, options, command):
    """Direct commands cannot accidentally restart archived general work."""
    arguments = (['--session', 'unused'] if command == 'resume' else
                 ['--engagement', 'legacy', '--work-item', 'legacy', '--task', 'unused', *options])
    result = subprocess.run([sys.executable, str(TOOLS / script), command, *arguments],
                            capture_output=True, text=True, timeout=15, check=False)
    assert result.returncode == 2
    assert routing.RETIRED_LAYERED in result.stderr


def test_historical_budget_and_row_order_have_read_only_cli_boundary(tmp_path):
    """Keep archived state readable and reject attempts to alter its work plan."""
    session, _ = layered.LayeredSession.create(tmp_path, 'historical', b'Bounded security architecture.',
        'codex', 'backup')
    journal = session.store.path
    before = journal.read_bytes()
    options = [
        ['change-blocked-row-order', '--procedure', 'unused'],
        ['extend-budget', '--unit-id', 'unused', '--expected-revision', '1', '--additional-ms', '60000'],
        ['stop-budget', '--unit-id', 'unused', '--expected-revision', '1', '--target', 'task', '--reason', 'unused'],
    ]
    for args in options:
        with pytest.raises(ValueError, match='retired'):
            layered.main([*args, '--session', str(session.locator), '--operator-instruction', 'unused'], executable=True)
    assert journal.read_bytes() == before


def test_sabsa_session_enrollment_uses_builtin_without_custom_package(tmp_path):
    """The native session pins the baseline even without external contract bytes."""
    session, _ = layered.LayeredSession.create(tmp_path, 'architecture', b'Bounded security architecture.',
        'codex', 'backup', sabsa=True)
    cold = layered.LayeredSession.open(session.locator)
    routing.require_sabsa_session(cold.store, 'codex')
    state = cold.store.read()
    policy = state.resolve(state.sources[('default', 'role-routing')], 'source')
    descriptor = json.loads(cold.store._blob(policy['material'][0]))
    models = json.loads(cold.store._blob(descriptor['models_blob_id']))
    raw = cold.store._blob(descriptor['authoring_contract_blob_id'])
    assert models[routing.SABSA_BASELINE_KEY] == routing.baseline_digest(raw)
    profile = state.transactions[0]['operations'][0]['data']['message']['payload']['profile']['record']
    assert profile['profile_id'] == routing.baseline_profile_id(models)

    # An alternative core source proposal cannot stage a weaker routing policy.
    import copy
    import lifecycle as lc
    import governed_delivery as wire
    import time
    import uuid

    replacement = copy.deepcopy(policy)
    old_descriptor = replacement['material'][0]
    old_models = descriptor['models_blob_id']
    models.pop(routing.SABSA_PROFILE_KEY)
    descriptor['models_blob_id'] = cold.store.put_blob(lc.canonical(models))
    replacement['material'] = [cold.store.put_blob(lc.canonical(descriptor)), descriptor['models_blob_id'],
                               *[identifier for identifier in replacement['material'] if identifier not in {old_descriptor, old_models}]]
    controller, context = cold.workflow.dispatcher._controller(state, 'default')
    now = int(time.time() * 1000)
    message = {'protocol': wire.PROTOCOL, 'message_type': 'record_proposal', 'message_id': lc.ZERO,
               'request_id': str(uuid.uuid4()), 'correlation_id': 'baseline-policy-replacement',
               'engagement': state.engagement, 'scope': 'default', 'sender': controller, 'recipient': controller,
               'context': context, 'profile': state.resolve(context, 'context')['profile'], 'expected_head': state.head,
               'issued_at_ms': now, 'expires_at_ms': now + 60000, 'causes': [], 'attachments': [],
               'payload': {'record_type': 'source', 'logical_id': 'role-routing', 'record': replacement}}
    message['message_id'] = wire.message_id(message)
    result = cold.store.submit(lc.canonical(message))
    assert result['status'] == 'rejected' and 'preserve enrolled baseline' in result['error']['message']
    assert cold.store.read().head == state.head


def test_dedicated_codex_entry_cannot_shrink_work_to_one_question(capsys):
    """SABSA architecture runs keep the full contractual matrix."""
    with pytest.raises(SystemExit) as error:
        sabsa.main(['--transport', 'codex', 'start', '--engagement', 'architecture',
                    '--work-item', 'backup', '--task', 'unused', '--authoring-contract', 'unused',
                    '--entry-question', 'what'])
    assert error.value.code == 2
    assert 'unrecognized arguments: --entry-question what' in capsys.readouterr().err


def test_sabsa_codex_authentication_handoff_keeps_the_dedicated_entry():
    """The host command stays on the SABSA route when authentication needs attention."""
    notice = {'status': 'cancelled', 'diagnostic': {'turn_status': 'failed', 'http_status': 401}}
    launcher = (str(TOOLS / 'governed_sabsa_entry.py'), '--transport', 'codex')
    action = codex._host_handoff(notice, Path(sys.executable), Path('session.json'), 3, launcher=launcher)
    assert action['argv'][1:4] == [str(TOOLS / 'governed_sabsa_entry.py'), '--transport', 'codex']
    assert action['argv'][-3:] == ['resume', '--session', 'session.json']


def test_sabsa_setter_mandate_is_the_pinned_cell_and_row_is_deterministic(tmp_path, monkeypatch):
    """Carry the selected cell scope into actual question work over the governed Store."""
    contract = _contract()
    session, _ = layered.LayeredSession.create(tmp_path, 'architecture', b'Bounded security architecture.',
        'codex', 'backup', authoring_contract=_raw(contract), sabsa=True)
    import test_governed_native_batches as batches
    from test_sabsa_baseline import make_envelope

    original = batches._role_result

    def baseline_result(session, packet, conditional_question=None, *, state=None):
        result = original(session, packet, conditional_question, state=state)
        if result['kind'] == 'author':
            state = session.store.read() if state is None else state
            assignment = state.resolve(packet['assignment'], 'assignment')
            owner = assignment['owner']
            coordinate = f"L{owner['layer']}.{owner['question']}"
            snapshot = state.assignment_routing(assignment)['snapshot']
            cell = json.loads(snapshot['authoring_contract']['cells'][coordinate])['cell']
            envelope = make_envelope(cell, assignment['criteria']['version_id'])
            envelope['scope_source_refs'].append(state.sources[('default', 'request')]['version_id'])
            result['materials'] = [{'json': envelope}]
        return result

    monkeypatch.setattr(batches, '_role_result', baseline_result)
    _finish_offered(session, session.next())
    offered = session.next()
    [member] = offered['prepared']['model_view']['members']
    procedure = _projected_json(session, member['resources']['procedure'])
    assert procedure['row_ordering']['mode'] == 'deterministic'
    _finish_offered(session, offered)
    _finish_offered(session, session.next())
    offered = session.next()
    view = offered['prepared']['model_view']
    for member in view['members']:
        question = member['owner']['question']
        assert question not in {'why', 'how', 'when'}
        assert member['responsibility'] == 'setter'
        refs = {kind: view['resource_descriptors'][index] if isinstance(index, int) else index
                for kind, index in member['resources'].items() if kind in {'inputs', 'procedure'}}
        inputs = _projected_json(session, refs['inputs'])
        procedure = _projected_json(session, refs['procedure'])
        coordinate = f'L1.{question}'
        assignment = Path(inputs['mandate']['path']).read_text()
        assert assignment == contract['cells'][coordinate]['assignment']
        assert Path(inputs['parent_scope']['path']).read_text() != assignment
        assert _projected_json(session, procedure['authoring_contract'])['coordinate'] == coordinate
    seen = {'setter'}
    for _ in range(10):
        _finish_offered(session, offered)
        if seen == {'setter', 'author', 'reviewer'}:
            break
        offered = session.next()
        view = offered['prepared']['model_view']
        for member in view['members']:
            if member['phase'] == 'work' and member['owner']['question'] == 'what':
                reference = member['resources']['procedure']
                if isinstance(reference, int):
                    reference = view['resource_descriptors'][reference]
                procedure = _projected_json(session, reference)
                assert _projected_json(session, procedure['authoring_contract'])['coordinate'] == 'L1.what'
                seen.add(member['responsibility'])
    assert seen == {'setter', 'author', 'reviewer'}


def test_baseline_six_layer_native_progression_and_signed_scoped_acceptance(tmp_path, monkeypatch):
    """Qualify all 36 synthetic assessments through the real native Store and L0 guard."""
    import lifecycle as lc
    import governed_delivery as wire
    import sabsa_baseline as baseline
    import test_governed_native_batches as batches
    from governed_fixtures import HumanSigner
    from test_sabsa_baseline import _complete

    # One actual registered specialty is sufficient for transport qualification.
    root = layered.provider.ROOT
    catalogue = lc.loads((root / 'roles.json').read_bytes())
    role = next(row for row in catalogue['roles'] if row['slug'] == 'software-engineer')
    skills = root.parent / 'skills' if (root.parent / 'skills').is_dir() else root / 'skills'
    fixture_root = tmp_path / 'fixture-catalogue'
    fixture_root.mkdir()
    (fixture_root / 'roles.json').write_bytes(lc.canonical({**catalogue, 'count': 1, 'roles': [role]}))
    instruction = fixture_root / 'skills' / role['skill'] / 'references' / (role['slug'] + '.md')
    instruction.parent.mkdir(parents=True)
    instruction.write_bytes((skills / role['skill'] / 'references' / instruction.name).read_bytes())
    monkeypatch.setattr(layered.provider, 'ROOT', fixture_root)
    signer = HumanSigner(tmp_path / 'disposable-owner', monkeypatch)
    signer.keys['human']['entry']['signer'] = 'L0-operator'
    contract = baseline.compile_baseline()
    distances = {coordinate: 0 for coordinate in contract['cells'] if coordinate.startswith('L1.')}
    while len(distances) < 36:
        additions = {coordinate: min(distances[parent] for parent in cell['baseline']['specification']['relationships']['upstream']
                                    if parent in distances) + 1
                     for coordinate, cell in contract['cells'].items() if coordinate not in distances
                     and set(cell['baseline']['specification']['relationships']['upstream']) & distances.keys()}
        assert additions
        distances.update(additions)
    original = batches._role_result

    def result_with_baseline(session, packet, conditional_question=None, *, state=None):
        result = original(session, packet, conditional_question, state=state)
        if result['kind'] != 'author':
            return result
        state = session.store.read() if state is None else state
        assignment = state.resolve(packet['assignment'], 'assignment')
        owner = assignment['owner']
        coordinate = f"L{owner['layer']}.{owner['question']}"
        cell = contract['cells'][coordinate]
        envelope = _complete(cell)
        if coordinate == 'L1.what':
            envelope['required_types'] = ['business-objectives']
        if coordinate == 'L2.what':
            envelope['gaps'][0]['severity'] = 'material'
        if owner['layer'] > 1:
            parent = next(parent for parent in cell['baseline']['specification']['relationships']['upstream']
                          if distances[parent] < distances[coordinate])
            envelope['relations'][0].update(target_cell=parent, target_artefact='pilot-artefact')
        elif envelope['relations']:
            envelope['relations'][0]['target_artefact'] = 'pilot-artefact'
        envelope['stage'] = 'detailed-design'
        envelope = json.loads(json.dumps(envelope).replace('source-example', assignment['criteria']['version_id']))
        envelope['scope_source_refs'].append(state.sources[('default', 'request')]['version_id'])
        result['materials'] = [{'json': envelope}]
        return result

    monkeypatch.setattr(batches, '_role_result', result_with_baseline)
    scope = {'format': 'jai.sabsa-engagement-scope/1', 'scope': 'Reading service in the fictional pilot branch',
             'purpose': 'Explore candidate controls and limitations for the reading service', 'stage': 'detailed-design',
             'required_types': {'L1.what': ['business-objectives']},
             'subjects': {'L1.what': {'pilot-service': ['business-objectives']}}}
    session, _ = layered.LayeredSession.create(tmp_path, 'baseline-native', b'Pilot service scoped design.',
        'codex', 'pilot', sabsa=True, sabsa_scope=lc.canonical(scope))
    for ordinal in range(190):
        offered = session.next()
        if offered['status'] == 'waiting':
            break
        assert offered['status'] == 'invoke', (ordinal, offered)
        batches._finish_offered(session, offered)
    else:
        pytest.fail('Baseline progression did not terminate')
    [completed] = offered['completed_results']
    subject = completed['subject']['ref']
    status = session.output_status(completed['subject'])
    delivery = status['baseline_delivery']
    assert status['qualified'] and not status['accepted']
    assert set(delivery['assessed_cells']) == set(contract['cells'])
    assert not delivery['blocking'], delivery['blocking']
    assert delivery['material_limitations']
    decision = {'action': 'accept', 'reason': 'Review disposition of the complete scoped pilot deliverable.',
                'subject': subject, 'closure_hash': status['closure_hash']}
    with pytest.raises(lc.ERROR, match='acknowledge material limitations'):
        session.prepare_human(decision, 'delivery-accept')
    decision['reason'] += ' ' + ' '.join(delivery['material_limitations'])
    proposed = session.prepare_human(decision, 'delivery-accept')
    message = proposed['message']
    assert session.store.submit(lc.canonical(message))['status'] == 'rejected'
    proof = signer.wrapper('delivery-accept', Path(proposed['package']) / 'intent.json', session.store.path,
                           proposed['request']['parameters'])
    message['payload']['authority_proof'] = lc.blob(wire.proof_bytes(proof)[0])
    message['message_id'] = wire.message_id(message)
    assert session.store.submit(lc.canonical(message), authority_proof=proof)['status'] == 'committed'
    cold = layered.LayeredSession.open(session.locator)
    accepted = cold.output_status(completed['subject'])
    assert accepted['accepted'] and not accepted['release_eligible']
    assert accepted['baseline_delivery']['material_limitations'] == delivery['material_limitations']

    # Read-only views preserve exact private assessments and withhold source
    # identifiers from the public summary. Export binds the same reviewed output.
    before = cold.store.read().head
    public = cold.workflow.content_status(completed['subject'], audience='public')
    assert public['assessed_cells'] == 36 and public['accepted']
    assert 'fictional pilot branch' not in json.dumps(public)
    private = cold.workflow.content_status(completed['subject'])
    assert private['basis']['accepted'] and private['material_limitations'] == delivery['material_limitations']
    exported = cold.export_result(tmp_path / 'private-result', 'pilot')
    assert exported['accepted'] and exported['baseline_delivery']['profile_digest'] == delivery['profile_digest']
    assert cold.store.read().head == before

    def apply_human(payload, purpose):
        proposal = cold.prepare_human(payload, purpose)
        signed = proposal['message']
        proof = signer.wrapper(purpose, Path(proposal['package']) / 'intent.json', cold.store.path,
                               proposal['request']['parameters'])
        signed['payload']['authority_proof'] = lc.blob(wire.proof_bytes(proof)[0])
        signed['message_id'] = wire.message_id(signed)
        result = cold.store.submit(lc.canonical(signed), authority_proof=proof)
        assert result['status'] == 'committed', result

    apply_human({'action': 'release', 'reason': 'Release the accepted scoped draft.', 'subject': subject,
                 'closure_hash': accepted['closure_hash'], 'acceptance': accepted['acceptances'][0]}, 'delivery-release')
    assert cold.store.evaluate(subject)['release_eligible']

    # A new authoritative input changes actual causal dependencies. Prior
    # review and permission remain historical, and cannot authorize the revision.
    import copy
    import time
    import uuid
    import governed_sabsa_baseline

    state = cold.store.read()
    previous = state.sources[('default', 'request')]
    revised = copy.deepcopy(state.resolve(previous, 'source'))
    revised['material'] = [cold.store.put_blob(b'Pilot service design. The business owner now identifies an approved recovery objective.')]
    controller, context = cold.workflow.dispatcher._controller(state, 'default')
    now = int(time.time() * 1000)
    proposal = {'protocol': wire.PROTOCOL, 'message_type': 'record_proposal', 'message_id': lc.ZERO,
                'request_id': str(uuid.uuid4()), 'correlation_id': 'progressive-scope-evidence',
                'engagement': state.engagement, 'scope': 'default', 'sender': controller, 'recipient': controller,
                'context': context, 'profile': state.resolve(context, 'context')['profile'], 'expected_head': state.head,
                'issued_at_ms': now, 'expires_at_ms': now + 60000, 'causes': [], 'attachments': [],
                'payload': {'record_type': 'source', 'logical_id': 'request', 'record': revised}}
    proposal['message_id'] = wire.message_id(proposal)
    receipt = cold.store.submit(lc.canonical(proposal))
    assert receipt['status'] == 'committed', receipt
    [replacement] = [ref for ref in receipt['receipt']['created_versions'] if ref['logical_id'] == 'request']
    apply_human({'action': 'continue', 'reason': 'Use the newly supplied business evidence.',
                 'replacements': [{'previous': previous, 'replacement': replacement}],
                 'verification_path': replacement}, 'delivery-change')
    stale = cold.store.evaluate(subject)
    assert not stale['accepted'] and not stale['release_eligible']
    adoption = governed_sabsa_baseline.adoption_plan(cold.store.read(), subject)
    assert not adoption['authority_transferred']
    assert {event['kind'] for event in adoption['previous']['permission_history']} == {'accept', 'release'}
    assert cold.store.read().resolve(previous, 'source')['material'] != revised['material']
