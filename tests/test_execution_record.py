# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""ExecutionRecord compatibility and tamper detection do not imply immutable storage."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '.ai/runtime/tools'))
import execution_record as records


class ExecutionRecordTests(unittest.TestCase):
    def test_append_rejects_stale_submitted_digest_before_writing_or_relinking(self):
        """A changed payload must never be accepted or silently rehashed during linking."""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'events.jsonl'
            first = records.make(agent='author')
            corrupt = dict(first, agent='substituted')
            with self.assertRaisesRegex(ValueError, 'record_hash mismatch'):
                records.append(path, corrupt)
            self.assertFalse(path.exists())
            records.append(path, first)
            before = path.read_bytes()
            for previous in (None, first['record_hash']):
                submitted = records.make(agent='reviewer', previous_record_hash=previous)
                submitted['agent'] = 'substituted'
                with self.assertRaisesRegex(ValueError, 'record_hash mismatch'):
                    records.append(path, submitted)
                self.assertEqual(path.read_bytes(), before)
            self.assertEqual(records.verify(path), 1)

    def test_append_links_exact_persisted_predecessor_without_mutating_input(self):
        """Bind the next record to the stored tail and reject a damaged predecessor."""
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'events.jsonl'
            first = records.make(agent='author')
            self.assertEqual(records.append(path, first), first['record_hash'])
            second = records.make(agent='reviewer')
            submitted = dict(second)
            digest = records.append(path, second)
            self.assertEqual(second, submitted)
            saved = [json.loads(row) for row in path.read_text().splitlines()]
            self.assertEqual(saved[1]['previous_record_hash'], saved[0]['record_hash'])
            self.assertEqual(saved[1]['record_hash'], digest)
            self.assertNotEqual(digest, second['record_hash'])
            self.assertEqual(records.verify(path), 2)
            saved[1]['agent'] = 'changed'
            path.write_text(''.join(json.dumps(row) + '\n' for row in saved))
            before = path.read_bytes()
            with self.assertRaisesRegex(ValueError, 'record_hash mismatch'):
                records.append(path, records.make(agent='observer'))
            self.assertEqual(path.read_bytes(), before)

    def test_schema_chain_order_deletion_truncation_and_selftest_contract(self):
        binding = records.jai_binding('author', [], [])
        self.assertEqual(binding['layer'], 6)
        self.assertEqual(records.canonical({'b': 1, 'a': 2}), b'{"a":2,"b":1}')
        first = records.make(agent='author')
        self.assertEqual(records.digest_record(first), first['record_hash'])
        self.assertTrue(records.validate(first))
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'events.jsonl'
            for agent in ('author', 'reviewer', 'observer'):
                records.append(path, records.make(agent=agent))
            self.assertEqual(records.verify(path), 3)
            rows = path.read_text().splitlines()
            corruptions = {
                'reordered': [rows[1], rows[0], rows[2]],
                'middle-record-deleted': [rows[0], rows[2]],
                'truncated-json-record': [rows[0], rows[1], rows[2][:-1]],
            }
            for scenario, corrupted in corruptions.items():
                with self.subTest(scenario=scenario):
                    path.write_text('\n'.join(corrupted) + '\n')
                    with self.assertRaises(ValueError):
                        records.verify(path)
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(records.self_test(), 0)
        self.assertIn('local storage remains mutable', output.getvalue())


if __name__ == '__main__':
    unittest.main()
