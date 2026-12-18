# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Verify exact provider registry selection for remote MCP."""

import sys

import pytest

from test_web_inventory import WEB

sys.path.insert(0, str(WEB))
from adapters.remote import remote_connection_metadata


def test_remote_connection_metadata_keeps_the_provider_and_surface():
    declaration = remote_connection_metadata("anthropic", "claude-code")
    assert declaration["provider"] == "anthropic"
    assert declaration["surface"] == "claude-code"
    assert declaration["requires_remote_https"] is False


@pytest.mark.parametrize(("provider", "surface"), [
    ("unknown", "claude-web"),
    ("chatgpt", "work"),
    ("anthropic", "unknown"),
    (None, "claude-web"),
    ("anthropic", None),
    ("anthropic", []),
])
def test_remote_connection_metadata_rejects_unregistered_targets(provider, surface):
    with pytest.raises(ValueError, match="unsupported"):
        remote_connection_metadata(provider, surface)
