# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Exercise delivery identity and admission boundaries with unsigned offline material."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import threading

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '.ai/runtime/tools'))
import governed_delivery as delivery
import lifecycle as lc


def test_message_identity_binds_payload_and_scope_but_not_its_own_digest():
    """Compare with the published vector and distinguish semantic changes from digest replacement."""
    message = json.loads((delivery.PACKAGE / 'examples/submission.json').read_text())
    assert delivery.message_id(message) == message['message_id']
    assert delivery.message_id(dict(message, message_id='0' * 64)) == message['message_id']
    assert delivery.message_id(dict(message, scope='outside')) != message['message_id']
    changed = deepcopy(message)
    changed['payload']['limitations'] = ['A different limitation.']
    assert delivery.message_id(changed) != message['message_id']


def test_unsigned_intent_preserves_exact_subject_origin_and_policy():
    """Describe a fictional proposal without accepting it or enrolling a signer."""
    message = json.loads((delivery.PACKAGE / 'examples/decision-accept.json').read_text())
    expected = deepcopy(message)
    intent = delivery.action_descriptor(message, '1' * 64)
    assert intent['policy_digest'] == '1' * 64
    assert intent['delivery_request_id'] == expected['request_id']
    assert intent['decision'] == {key: value for key, value in expected['payload'].items()
                                  if key != 'authority_proof'}
    assert intent['origin'] == expected['sender']
    assert intent['expected_head'] == expected['expected_head']
    message['sender']['ref']['scope'] = 'another'
    message['payload']['subject']['scope'] = 'another'
    assert intent['origin'] == expected['sender']
    assert intent['decision']['subject'] == expected['payload']['subject']
    with pytest.raises(delivery.ProtocolError) as rejected:
        delivery.action_descriptor(dict(message, message_type='review'), '1' * 64)
    assert rejected.value.code == 'P_SCHEMA'


def test_proof_wrapper_preserves_bytes_and_rejects_malformed_or_wrong_purpose(monkeypatch):
    """Reject ambiguous wrappers and purpose mismatches before any cryptographic operation."""
    raw = b'{ "request": {"kind":"delivery-change"}, "receipt": {} }\n'
    retained, wrapper = delivery.proof_bytes(raw)
    assert retained == raw
    assert wrapper == {'request': {'kind': 'delivery-change'}, 'receipt': {}}
    assert delivery.proof_bytes(wrapper)[1] == wrapper
    for invalid in (b'{"request":{},"request":{},"receipt":{}}',
                    b'{"request":NaN,"receipt":{}}', b'{"receipt":{}}'):
        with pytest.raises(delivery.ProtocolError) as refused:
            delivery.proof_bytes(invalid)
        assert refused.value.code == 'P_ORIGIN'

    def unreachable(*args, **kwargs):
        pytest.fail('A wrong purpose must fail before receipt verification')

    monkeypatch.setattr(delivery.operator, 'verify_receipt', unreachable)
    with pytest.raises(delivery.ProtocolError) as rejected_acceptance:
        delivery.verify_proof(wrapper, 'delivery-accept', 1000)
    assert rejected_acceptance.value.code == 'P_ORIGIN'
    for purpose in ('delivery-release', 'unrelated'):
        with pytest.raises(delivery.ProtocolError) as rejected:
            delivery.verify_proof(wrapper, purpose, 1000)
        assert rejected.value.code == 'P_ORIGIN'


def test_missing_replay_basis_cannot_create_work_or_resolve_policy():
    """A well-formed reference outside the actual journal grants no local mandate."""
    message = json.loads((delivery.PACKAGE / 'examples/submission.json').read_text())
    state = lc.State(message['engagement'])
    assignment = message['payload']['assignment']
    assert state.transactions == []
    with pytest.raises(lc.ERROR) as episode:
        state.handling_entry(assignment, 'collect')
    assert episode.value.code == 'P_CONTEXT'
    with pytest.raises(lc.ERROR) as attempt:
        state.attempt_status(assignment)
    assert attempt.value.code == 'P_CONTEXT'
    with pytest.raises(lc.ERROR) as policy:
        state.capability_policy(message['profile'])
    assert policy.value.code == 'P_CONTEXT'
    with pytest.raises(lc.ERROR) as entry:
        state.local_entry({'ref': message['payload']['candidate'], 'use_scope': message['scope']}, 'receiver')
    assert entry.value.code == 'P_CONTEXT'
    with pytest.raises(lc.ERROR) as procedure:
        state.procedure_next(assignment)
    assert procedure.value.code == 'P_CONTEXT'
    assert not state.versions and not state.transactions

def test_published_message_uses_the_closed_local_schema_and_named_definition():
    """Reject an extra field without changing the exact message supplied for validation."""
    message = json.loads((delivery.PACKAGE / 'examples/submission.json').read_text())
    assert delivery.validator('message.schema.json').is_valid(message)
    assert delivery.validate(message) is message
    invalid = dict(message, unexpected=True)
    assert not delivery.validator('message.schema.json').is_valid(invalid)
    with pytest.raises(delivery.ProtocolError) as rejected:
        delivery.validate(invalid)
    assert rejected.value.code == 'P_SCHEMA'
    assignment = json.loads((delivery.PACKAGE / 'examples/assignment.json').read_text())
    with pytest.raises(ValueError, match='unknown governed schema'):
        delivery.validator('message.schema.json', 'unavailable-definition')
    assert delivery.validate(assignment) is assignment


def test_derivation_rejects_an_expired_bootstrap_without_creating_state():
    """Use a published bootstrap only as an expired input to an empty replay state."""
    message = json.loads((delivery.PACKAGE / 'examples/bootstrap.json').read_text())
    state = lc.State(message['engagement'])
    with pytest.raises(lc.ERROR) as rejected:
        state.derive(message, message['sender'], message['expires_at_ms'])
    assert rejected.value.code == 'P_EXPIRED'
    assert not state.transactions and not state.versions and not state.initialized


@pytest.mark.skipif(sys.platform == 'win32', reason='Native journal locking requires POSIX flock')
def test_competing_reader_cannot_borrow_a_different_threads_writer_lock(tmp_path):
    """Only the current thread may borrow its held lock and the inode survives contention."""
    journal = tmp_path / 'ledger.jsonl'
    lock = tmp_path / 'ledger.jsonl.lock'
    failures = []

    def competing_reader():
        try:
            with lc.store_lock(journal, shared=True):
                failures.append('unexpected access')
        except lc.ERROR as error:
            failures.append(error.code)

    with lc.store_lock(journal):
        inode = lock.stat().st_ino
        with lc.store_lock(journal, shared=True):
            assert lock.stat().st_ino == inode
        reader = threading.Thread(target=competing_reader)
        reader.start()
        reader.join(timeout=10)
        assert not reader.is_alive()
        assert failures == ['P_HEAD']
    with lc.store_lock(journal, shared=True):
        assert lock.stat().st_ino == inode
    assert not journal.exists()


def test_unrecorded_procedure_cannot_advance_or_change_order(tmp_path):
    """An empty enrolled dispatcher cannot advance a foreign procedure or add an intervention."""
    import governed_dispatch
    import governed_workflow

    message = json.loads((delivery.PACKAGE / 'examples/decision-accept.json').read_text())
    store = lc.Store(tmp_path / 'ledger.jsonl', message['engagement'])
    config = {'protocol': governed_dispatch.HOST_PROTOCOL, 'workers': [], 'destinations': [], 'tools': [],
              'limits': {'packet_bytes': 4096, 'total_bytes': 8192}}
    workflow = governed_workflow.Workflow(store, config)
    missing = message['payload']['subject']
    with pytest.raises(lc.ERROR) as advancement:
        workflow.advance(missing)
    assert advancement.value.code == 'P_CONTEXT'
    with pytest.raises(lc.ERROR) as intervention:
        workflow.change_blocked_row_order(missing, lc.blob(b'Unrecorded procedure.'))
    assert intervention.value.code == 'P_CONTEXT'
    assert not store.path.exists()
    assert not store.read().transactions
