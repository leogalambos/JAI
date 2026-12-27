# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Exercise native lock ownership, persistent sentinels and link rejection."""
import errno
from pathlib import Path
import select
import subprocess
import sys

import pytest

from governed_fixtures import GovernedHarness
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '.ai/runtime/tools'))
import lifecycle as lc
from test_governed_incremental_store import _selection_request


def test_store_lock_borrows_shared_access_but_excludes_competing_writers(tmp_path):
    """Keep the original writer lock across a nested read and release it on exit."""
    journal = tmp_path / 'ledger.jsonl'
    if sys.platform == 'win32':
        with pytest.raises(lc.ERROR) as unsupported:
            with lc.store_lock(journal):
                pytest.fail('A writer entered without the native lock backend')
        assert unsupported.value.code == 'P_BACKEND'
        return
    with lc.store_lock(journal) as held:
        assert held is None
        with lc.store_lock(journal, shared=True):
            with pytest.raises(lc.ERROR) as conflict:
                with lc.store_lock(journal):
                    pytest.fail('A second exclusive writer entered')
            assert conflict.value.code == 'P_HEAD'
    with lc.store_lock(journal):
        assert not journal.exists()


@pytest.mark.skipif(sys.platform != 'linux', reason='Linux O_NOFOLLOW reports ELOOP for sentinel links')
def test_store_lock_rejects_linked_sentinel_without_touching_target(tmp_path):
    """A linked sentinel cannot substitute another inode for the journal lock."""
    journal = tmp_path / 'ledger.jsonl'
    sentinel = tmp_path / 'ledger.jsonl.lock'
    target = tmp_path / 'foreign'
    target.write_bytes(b'foreign lock')
    sentinel.symlink_to(target)
    with pytest.raises(OSError) as refused:
        with lc.store_lock(journal):
            pytest.fail('A linked sentinel was accepted')
    assert refused.value.errno == errno.ELOOP
    assert target.read_bytes() == b'foreign lock'
    assert sentinel.is_symlink()
    assert not journal.exists()


def test_actual_writer_excludes_concurrent_submit_and_death_releases_ownership(tmp_path, monkeypatch):
    host = GovernedHarness(tmp_path, monkeypatch, engagement='native-lock-lifetime')
    host.bootstrap()
    assignment, record = host.assignment('next-local-task', 'setter')
    message = _selection_request(host, assignment, record, 'after-writer-death')
    before = host.path.read_bytes()
    sentinel = Path(str(host.path) + '.lock')
    identity = sentinel.stat().st_ino
    code = ('import sys; sys.path.insert(0, sys.argv[1]); import lifecycle as lc; '
            'lock=lc.store_lock(sys.argv[2]); lock.__enter__(); '
            'print("LOCKED", flush=True); sys.stdin.readline()')
    process = subprocess.Popen([sys.executable, '-B', '-c', code,
        str(Path(lc.__file__).parent), str(host.path)], stdin=subprocess.PIPE,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        assert select.select([process.stdout], [], [], 10)[0]
        assert process.stdout.readline().strip() == 'LOCKED'
        blocked = lc.Store(host.path, host.engagement).submit(lc.canonical(message))
        assert blocked['status'] == 'rejected' and blocked['error']['code'] == 'P_HEAD'
        assert host.path.read_bytes() == before
        process.kill()
        process.wait(timeout=10)
        assert sentinel.is_file() and sentinel.stat().st_ino == identity
        # A new Store must acquire the same inode after death, without a PID/TTL
        # cleanup path or manual deletion of anything in the accepted history.
        result = lc.Store(host.path, host.engagement).submit(lc.canonical(message))
        assert result['status'] == 'committed', result
        assert host.path.read_bytes().startswith(before)
        assert sentinel.stat().st_ino == identity
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=10)
        for stream in (process.stdin, process.stdout, process.stderr):
            stream.close()
