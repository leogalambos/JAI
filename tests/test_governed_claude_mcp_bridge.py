# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Exercise the worker's byte relay over a real local Unix socket."""

import errno
import socket
import subprocess
import sys
from pathlib import Path
from threading import Thread

import pytest

ROOT = Path(__file__).resolve().parents[1]
BRIDGE = ROOT / '.ai/runtime/tools/governed_claude_mcp_bridge.py'
sys.path.insert(0, str(ROOT / '.ai/runtime/tools'))

from governed_claude_mcp_bridge import bridge


def test_bridge_relays_exact_bytes_and_handles_end_of_input():
    # A real socketpair supplies deterministic local transport without requiring
    # the test environment to admit a filesystem-named listening socket.
    first, second = socket.socketpair()
    with first, second:
        payload = b'first\nsecond\x00' * 8192
        def respond():
            received = bytearray()
            while True:
                chunk = first.recv(65536)
                if not chunk:
                    break
                received.extend(chunk)
            first.sendall(received)
            first.shutdown(socket.SHUT_WR)
        thread = Thread(target=respond)
        thread.start()
        try:
            code = ('import runpy,socket,sys; '
                    'relay=runpy.run_path(sys.argv[1])["_relay"]; '
                    'relay(socket.socket(fileno=int(sys.argv[2])))')
            output = subprocess.run([sys.executable, '-I', '-c', code, str(BRIDGE), str(second.fileno())],
                                    pass_fds=(second.fileno(),), input=payload, capture_output=True,
                                    timeout=5, check=True)
            assert output.stdout == payload
        finally:
            thread.join(timeout=5)
        assert not thread.is_alive()


def test_bridge_rejects_missing_socket(tmp_path, monkeypatch):
    """A failed Unix connect closes the unconnected transport and never begins relaying."""
    from unittest.mock import MagicMock

    transport = MagicMock()
    transport.__enter__.return_value = transport
    transport.connect.side_effect = FileNotFoundError(errno.ENOENT, 'Missing socket')
    factory = MagicMock(return_value=transport)
    monkeypatch.setattr(socket, 'socket', factory)
    monkeypatch.setattr('governed_claude_mcp_bridge._relay', lambda *_: pytest.fail('unexpected relay'))
    with pytest.raises(FileNotFoundError) as missing:
        bridge(str(tmp_path / 'missing'))
    assert missing.value.errno == errno.ENOENT
    factory.assert_called_once_with(socket.AF_UNIX)
    transport.connect.assert_called_once_with(str(tmp_path / 'missing'))
    transport.__exit__.assert_called_once()
    assert not (tmp_path / 'missing').exists()
