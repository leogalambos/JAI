# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Verify the thin Anthropic remote connector declaration."""

import sys

import pytest

from test_web_inventory import WEB

sys.path.insert(0, str(WEB))
from adapters import anthropic


@pytest.mark.parametrize("surface", sorted(anthropic.REMOTE_SURFACES))
def test_connection_metadata_declares_remote_protocol_without_credentials(surface):
    assert anthropic.connection_metadata(surface) == {
        "provider": "anthropic", "surface": surface, "registration": "remote-server-url",
        "transport": "streamable-http", "authentication": "oauth",
        "requires_remote_https": surface != "claude-code",
    }


@pytest.mark.parametrize("surface", ["", "chatgpt", "claude-code-execution", "private-tunnel"])
def test_connection_metadata_rejects_undeclared_surfaces(surface):
    with pytest.raises(ValueError, match="unsupported"):
        anthropic.connection_metadata(surface)
