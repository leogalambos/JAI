# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Pure immutable identity contracts; signed runtime cases live in governed tests."""
import sys
from pathlib import Path
import unittest
import pytest
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '.ai/runtime/tools'))
import lifecycle as lc


class LifecycleTests(unittest.TestCase):
    def test_canonical_unicode_collision_types_and_order(self):
        self.assertEqual(lc.normal('e\u0301'), 'é')
        self.assertEqual(lc.canonical({'é': '  A  '}), lc.canonical({'e\u0301': '  A  '}))
        self.assertNotEqual(lc.canonical([1, 2]), lc.canonical([2, 1]))
        for value in (1.5, float('nan'), {'é': 1, 'e\u0301': 2}, {1: 'bad'}):
            with self.assertRaises(lc.LifecycleError):
                lc.canonical(value)
        for raw in ('{"a":1,"a":2}', '{"é":1,"e\\u0301":2}', '1.5', 'NaN'):
            with self.assertRaises(lc.LifecycleError):
                lc.loads(raw)
        self.assertEqual(lc.loads('{}'), {})

    def test_identity_composite_and_distinct_conclusions(self):
        a = {'role': 'source', 'logical_id': 'a', 'version_id': 'v1'}
        b = {'role': 'source', 'logical_id': 'b', 'version_id': 'v2'}
        first = lc.manifest('subject', 'conclusion', {'text': 'x'}, members=[a, b])
        self.assertEqual(lc.version_id(first), lc.version_id(lc.manifest('subject', 'conclusion', {'text': 'x'}, members=[b, a])))
        self.assertNotEqual(lc.version_id(first), lc.version_id(lc.manifest('other', 'conclusion', {'text': 'x'}, members=[a, b])))
        self.assertNotEqual(lc.blob(b''), lc.blob(b' '))
        with self.assertRaises(lc.LifecycleError):
            lc.manifest('subject', 'conclusion', {}, members=[a, a])

@pytest.mark.parametrize('operations', [
    [{'op': 'version', 'data': {}}],
    [{'op': 'node', 'data': {}}],
    [{'op': 'governed', 'message': {}, 'effects': []}],
])
def test_low_level_commit_cannot_skip_signed_admission(tmp_path, operations):
    path = tmp_path / 'untrusted.jsonl'
    with pytest.raises(ValueError):
        lc.commit(path, 'untrusted', lc.ZERO, operations,
                  candidate_validator=lambda candidate: None)
    assert not path.exists()


def test_exact_manifest_identity_keeps_logical_identity_separate_from_versions():
    base = lc.manifest('claim', 'delivery.product', {'conclusion': 'supported'})
    changed = lc.manifest('claim', 'delivery.product', {'conclusion': 'contradicted'})
    assert base['logical_id'] == changed['logical_id']
    assert lc.version_id(base) != lc.version_id(changed)
    assert lc.version_id(base) == lc.version_id(lc.loads(lc.canonical(base)))
    assert lc.blob(lc.canonical(base)) != lc.version_id(base)


def test_immutable_material_is_idempotent_and_refuses_conflicting_bytes(tmp_path):
    """A repeated upload preserves the object and cannot repair a corrupted identity silently."""
    store = lc.Store(tmp_path / 'ledger.jsonl', 'material-only')
    payload = b'bounded source'
    identifier = store.put_blob(payload)
    assert identifier == lc.blob(payload)
    target = store.material / identifier
    inode = target.stat().st_ino
    assert store.put_blob(payload) == identifier
    assert target.stat().st_ino == inode
    target.write_bytes(b'changed source')
    with pytest.raises(ValueError, match='identity conflict'):
        store.put_blob(payload)
    assert target.read_bytes() == b'changed source'
    assert not store.path.exists()
    with pytest.raises(ValueError, match='bounded exact'):
        store.put_blob('not bytes')


@pytest.mark.skipif(sys.platform == 'win32', reason='Native journal locking requires POSIX flock')
def test_journal_lock_serializes_writers_and_preserves_inode(tmp_path):
    """Competing writers fail immediately and a reader may borrow its own writer lock."""
    journal = tmp_path / 'ledger.jsonl'
    lock = tmp_path / 'ledger.jsonl.lock'
    with lc.store_lock(journal):
        inode = lock.stat().st_ino
        with lc.store_lock(journal, shared=True):
            assert lock.stat().st_ino == inode
        with pytest.raises(lc.ERROR) as competing:
            with lc.store_lock(journal):
                pytest.fail('A competing writer entered an occupied lock')
        assert competing.value.code == 'P_HEAD'
    with lc.store_lock(journal):
        assert lock.stat().st_ino == inode
    assert not journal.exists()
