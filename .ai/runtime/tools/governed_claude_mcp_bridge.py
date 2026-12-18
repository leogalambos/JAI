# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Relay the Claude worker's MCP stdio connection to its exact private host socket."""

import os
import selectors
import socket
import sys


def bridge(path):
    """Relay bytes unchanged between stdio and the isolated Unix socket path.

    The host owns the MCP SDK protocol, resource authorization and tool
    callbacks. This restricted relay has no policy or credential access.
    """
    with socket.socket(socket.AF_UNIX) as connection:
        connection.connect(path)
        _relay(connection)


def _relay(connection):
    with selectors.DefaultSelector() as streams:
        streams.register(0, selectors.EVENT_READ)
        streams.register(connection, selectors.EVENT_READ)
        while True:
            for key, _ in streams.select():
                if key.fileobj == 0:
                    data = os.read(0, 65536)
                    if data:
                        connection.sendall(data)
                    else:
                        streams.unregister(0)
                        connection.shutdown(socket.SHUT_WR)
                else:
                    data = connection.recv(65536)
                    if not data:
                        return
                    while data:
                        data = data[os.write(1, data):]


if __name__ == '__main__':
    bridge(sys.argv[1])
