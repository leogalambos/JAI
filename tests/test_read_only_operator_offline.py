# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Verify offline read-only deployment admission and local SQLite state without a listener."""

from argparse import Namespace
from hashlib import sha256
import json
import os
from pathlib import Path
import sqlite3
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".ai/setup/web"))
sys.path.insert(0, str(ROOT / ".ai/runtime/tools"))
import read_only_operator
from daemon.store import LocalState
from test_mcp_package import package, plan


@pytest.fixture
def operator_permissions():
    """Apply the private creation mode normally set by the operator CLI."""
    previous = os.umask(0o077)
    try:
        yield
    finally:
        os.umask(previous)


@pytest.mark.integration
def test_local_data_pins_real_read_only_catalogue_and_sqlite_snapshot(tmp_path, package, plan, operator_permissions):
    """Admit a verified package and reject a changed snapshot digest without restoring state."""
    stage = tmp_path / "stage"
    stage.mkdir(mode=0o700)
    args = Namespace(wheel_lock=None, fixture_snapshot=None, fixture_snapshot_sha256=None)
    pins = read_only_operator._local_data(stage, args, package, plan[2])
    state = LocalState(stage / "state")
    snapshot = state.snapshot()
    assert pins["state"] == sha256(snapshot).hexdigest()
    assert pins["catalogue"] == sha256((stage / "catalogue/manifest.json").read_bytes()).hexdigest()
    assert pins["runtime"] == sha256((stage / "runtime-manifest.json").read_bytes()).hexdigest()
    assert not state.supports_governed_jobs()
    with state.transaction(write=False) as connection:
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            connection.execute("CREATE TABLE forbidden (id INTEGER)")
    args.fixture_snapshot = tmp_path / "snapshot.sqlite3"
    args.fixture_snapshot.write_bytes(snapshot)
    args.fixture_snapshot_sha256 = "0" * 64
    reject = tmp_path / "reject"
    reject.mkdir(mode=0o700)
    with pytest.raises(ValueError, match="backup digest"):
        read_only_operator._local_data(reject, args, package, plan[2])
    assert not (reject / "state/daemon.sqlite3").exists()
    assert not (reject / "runtime-manifest.json").exists()


@pytest.mark.parametrize("reason", ["expired", "too_long", "unbound_snapshot", "occupied"])
def test_prepare_refuses_before_reading_credentials_or_creating_state(tmp_path, monkeypatch, reason):
    """Reject expired windows, incomplete restore authority and occupied directories."""
    now = 100_000
    monkeypatch.setattr(read_only_operator.time, "time", lambda: now)
    args = Namespace(approved_from=now, until=now + 60, port=18791, fixture_snapshot=None,
                     fixture_snapshot_sha256=None, tenant=None, subject=None, run=tmp_path / "run")
    if reason == "expired":
        args.until = now
    elif reason == "too_long":
        args.until = now + 86_401
    elif reason == "unbound_snapshot":
        args.fixture_snapshot = tmp_path / "snapshot.sqlite3"
    else:
        args.run.mkdir()
    with pytest.raises(ValueError, match="UTC end time|approved digest|fresh deployment"):
        read_only_operator._prepare(args)
    assert not (args.run / "state").exists()
    assert not (args.run / "deployment.json").exists()


def test_doctor_refuses_changed_private_inputs_before_listener(tmp_path):
    """Reject a changed daemon document before the runtime or transport can start."""
    run = tmp_path / "run"
    run.mkdir(mode=0o700)
    hashes = {}
    for name in read_only_operator.CONFIG_FILES:
        file = run / name
        file.write_text("{}", encoding="utf-8")
        file.chmod(0o600)
        hashes[name] = sha256(file.read_bytes()).hexdigest()
    meta = run / "deployment.json"
    meta.write_text(json.dumps({"reviewed_inputs": hashes}), encoding="utf-8")
    meta.chmod(0o600)
    (run / "daemon.json").write_text('{"profile":"B0"}', encoding="utf-8")
    with pytest.raises(ValueError, match="prepared inputs have changed"):
        read_only_operator._doctor(run)
    run.chmod(0o755)
    with pytest.raises(ValueError, match="mode 0700"):
        read_only_operator._private_directory(run)
