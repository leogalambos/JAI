# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""State owns mutable data, not the external material-reader capability."""
from governed_fixtures import GovernedHarness
import lifecycle as lc
import copy
import pytest


class _ExternalReader:
    """A resource-ownership collaborator, not a qualified Store or authority."""

    def __deepcopy__(self, memo):
        raise AssertionError('A State fork must not copy its external reader provider')

    def read(self, identifier):
        return identifier.encode('ascii')


def test_state_stage_retains_reader_capability_and_isolates_mutations():
    # These synthetic fields exercise ownership only, never journal qualification.
    provider = _ExternalReader()
    reader = provider.read
    state = lc.State('fork-ownership', blob_reader=reader)
    point = ('default', 'a' * 64)
    state.states[point] = {'validity': 'pending', 'applicable': False}
    state.versions['a' * 64] = lc._freeze({'content': {'notes': ['original']}})
    state.transactions.append(lc._freeze({'nested': {'values': ['accepted']}}))
    state.requests['request'] = lc._freeze({'receipt': {'items': ['original']}})

    staged = state._stage()

    assert staged is not state
    assert staged.blob_reader is reader
    assert staged.blob_reader.__self__ is provider
    assert staged.blob_reader('material') == b'material'
    lc._edit_entry(staged.states, point)['validity'] = 'invalid'
    assert staged.versions['a' * 64] is state.versions['a' * 64]
    with pytest.raises(TypeError):
        staged.versions['a' * 64]['content']['notes'].append('fork-only')
    with pytest.raises(TypeError):
        staged.transactions[0]['nested']['values'].clear()
    with pytest.raises(TypeError):
        staged.requests['request']['receipt']['items'].append('fork-only')
    proposal = copy.deepcopy(staged.versions['a' * 64])
    proposal['content']['notes'].append('proposed')
    staged.transactions.append(lc._freeze({'nested': {'values': ['candidate']}}))
    del staged.versions['a' * 64]
    assert state.states[point] == {'validity': 'pending', 'applicable': False}
    assert state.versions['a' * 64]['content']['notes'] == ['original']
    assert len(state.transactions) == 1
    assert state.transactions[0]['nested']['values'] == ['accepted']
    assert state.requests['request']['receipt']['items'] == ['original']


def test_publish_only_visits_changed_keys_and_new_rows():
    class UntouchedMap(dict):
        def __iter__(self):
            pytest.fail('An unrelated projection index was traversed')

        def keys(self):
            pytest.fail('An unrelated projection index was copied')

    class AppendOnlyRows(list):
        def __iter__(self):
            pytest.fail('The previously admitted rows were traversed')

    base = lc.State()
    base.versions = UntouchedMap({'version': {'large': ['prior', 'record']}})
    base.transactions = AppendOnlyRows([lc._freeze({'hash': 'previous'})])
    base.run_details['run'] = {'usage': {'metric': 1}, 'last_observed_at_ms': 3}
    untouched = AppendOnlyRows(['previous-run'])
    base.local_budget['units']['unit'] = {'state': 'ready', 'runs': untouched}

    stage = base._stage()
    details = lc._edit_entry(stage.run_details, 'run', maps=('usage',))
    details['usage']['metric'] = 2
    stage._apply([{'op': 'local-update', 'unit_id': 'unit', 'value': {'state': 'running'}}],
                 {'scope': 'default'}, {}, None)
    assert base.local_budget['units']['unit']['state'] == 'ready'
    stage.transactions.append(lc._freeze({'hash': 'next'}))
    assert base.run_details['run']['usage']['metric'] == 1
    assert len(base.transactions) == 1

    stage._publish(base)

    assert base.run_details['run']['usage']['metric'] == 2
    assert len(base.transactions) == 2
    assert base.transactions[-1]['hash'] == 'next'
    assert base.local_budget['units']['unit']['state'] == 'running'
    assert base.local_budget['units']['unit']['runs'] is untouched


def test_broker_requests_publish_by_id_without_changing_old_readers():
    base = lc.State(checkpoint=True)
    base.run_details['one'] = {}
    base._apply_broker_request(base.run_details['one'], 'id', {'status': 'pending'})
    prior = base._reader()

    discarded = base._stage()
    lc._edit_entry(discarded.run_details, 'one')
    discarded._apply_broker_request(discarded.run_details['one'], 'uncommitted', {'status': 'pending'})
    assert 'uncommitted' not in base.run_details['one']['broker_requests']

    stage = base._stage()
    lc._edit_entry(stage.run_details, 'one')
    stage._apply_broker_request(stage.run_details['one'], 'denied', {'status': 'ack'})
    assert stage.run_details['one']['pending_broker_request'] == 'id'
    stage._apply_broker_request(stage.run_details['one'], 'id', {'status': 'ack'})
    assert 'pending_broker_request' not in stage.run_details['one']
    stage._apply_broker_request(stage.run_details['one'], 'new', {'status': 'pending'})
    stage._publish(base)

    assert prior.run_details['one']['broker_requests'] == {'id': {'status': 'pending'}}
    assert prior.run_details['one']['pending_broker_request'] == 'id'
    assert base.run_details['one']['pending_broker_request'] == 'new'
    assert base.run_details['one']['broker_requests'] == {
        'id': {'status': 'ack'}, 'denied': {'status': 'ack'}, 'new': {'status': 'pending'}}


def test_signed_return_never_copies_store_provider_or_leaks_public_mutations(tmp_path, monkeypatch):
    host = GovernedHarness(tmp_path, monkeypatch, engagement='fork-signed-return')
    host.bootstrap()
    before = host.path.read_bytes()

    def reject_provider_copy(provider, memo):
        raise AssertionError('A semantic State fork copied the external Store checkpoint')

    # The real planner, signed return, candidate verifier and public read still run.
    monkeypatch.setattr(lc.Store, '__deepcopy__', reject_provider_copy, raising=False)
    actor = host.setup_author(suffix='fork-owned-result')
    subject, record = host.product('fork-owned-result', actor)
    receipt = host.commit(host.submission(actor, subject, record))
    public = host.store.read()
    assert public.head == receipt['after_head']
    assert host.path.read_bytes().startswith(before)
    run = public.resolve(actor['author_context'], 'context')['run_id']
    assert public.run_states[run] == 'returned'
    assert public.resolve(subject, 'product')['owner'] == actor['owner']
    assert public.blob_reader.__self__ is host.store

    expected_validity = public.states[(host.scope, subject['version_id'])]['validity']
    public.states[(host.scope, subject['version_id'])]['validity'] = 'caller-invalidated'
    with pytest.raises(TypeError):
        public.resolve(subject, 'product')['limitations'].append('Detached caller note')
    public.transactions.clear()
    fresh = host.store.read()
    assert fresh.head == receipt['after_head']
    assert fresh.transactions
    assert fresh.states[(host.scope, subject['version_id'])]['validity'] == expected_validity
    assert fresh.resolve(subject, 'product')['limitations'] == []
    assert fresh.blob_reader.__self__ is host.store


def test_read_projection_does_not_scan_indexes_or_history(tmp_path, monkeypatch):
    """Create a warm reader without reading unrelated admitted entries."""
    host = GovernedHarness(tmp_path, monkeypatch, engagement='read-projection')
    host.bootstrap()
    before = host.store.read()
    accepted = host.store._checkpoint[1]

    def reject_scan(*args):
        pytest.fail('Reader creation traversed an admitted index or history')

    class UnvisitedHistory(list):
        __iter__ = __getitem__ = reject_scan

    accepted.transactions = UnvisitedHistory(accepted.transactions)
    with monkeypatch.context() as guarded:
        guarded.setattr(lc._LedgerMap, '__iter__', reject_scan)
        guarded.setattr(lc._LedgerMap, '__getitem__', reject_scan)
        current = host.store.read()
    assert current.head == before.head
    assert len(current.transactions) == len(before.transactions)
    assert current.resolve(host.profile) is before.resolve(host.profile)


def test_reader_retains_original_order_and_values_after_append_publication():
    """Older readers see their exact prefix across replacements and deletions."""
    accepted = lc.State(checkpoint=True)
    accepted.states.update({'a': {'validity': 'old'}, 'b': {'validity': 'old'}})
    accepted.transactions.append(lc._freeze({'hash': 'first'}))
    first = accepted._reader()

    next_stage = accepted._stage()
    lc._edit_entry(next_stage.states, 'a')['validity'] = 'new'
    del next_stage.states['b']
    next_stage.states['c'] = {'validity': 'new'}
    next_stage.transactions.append(lc._freeze({'hash': 'second'}))
    next_stage._publish(accepted)
    second = accepted._reader()

    latest_stage = accepted._stage()
    latest_stage.states['b'] = {'validity': 'latest'}
    latest_stage._publish(accepted)
    latest = accepted._reader()

    assert list(first.states) == ['a', 'b']
    assert list(second.states) == ['a', 'c']
    assert list(latest.states) == ['a', 'c', 'b']
    assert first.states['a']['validity'] == 'old'
    assert first.states['b']['validity'] == 'old'
    assert second.states['a']['validity'] == 'new'
    assert latest.states['b']['validity'] == 'latest'
    assert list(first.transactions) == [{'hash': 'first'}]
    assert list(second.transactions) == [{'hash': 'first'}, {'hash': 'second'}]


def test_reader_projects_requested_run_without_scanning_broker_history(monkeypatch):
    """Read scalar run metadata without walking the run's prior requests."""
    accepted = lc.State(checkpoint=True)
    requests = lc._LedgerMap()
    requests['read-1'] = lc._freeze({'status': 'ack'})
    accepted.run_details['run'] = {'state': 'running', 'broker_requests': requests._pin()}
    reader = accepted._reader()

    def fail_scan(*args):
        pytest.fail('Accessing run metadata traversed independent broker requests')

    with monkeypatch.context() as guard:
        guard.setattr(lc._PinnedMap, '__iter__', fail_scan)
        assert reader.run_details['run']['state'] == 'running'
    requests['read-2'] = lc._freeze({'status': 'ack'})
    assert list(reader.run_details['run']['broker_requests']) == ['read-1']
