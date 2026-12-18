# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Describe Anthropic clients which can register authenticated remote MCP URLs."""

REMOTE_SURFACES = frozenset({"claude-web", "claude-desktop", "claude-cowork", "claude-code"})


def connection_metadata(surface):
    """Return the unbound connector metadata for an exact Claude client.

    Args:
        surface: Client product identifier in REMOTE_SURFACES.
    Returns:
        Registration, transport and authentication metadata.
    Raises:
        ValueError: The client surface is outside the declared targets.

    The declaration describes the supported standard protocol boundary.
    Account eligibility and a live connection require separate observation.
    """
    if not isinstance(surface, str) or surface not in REMOTE_SURFACES:
        raise ValueError("unsupported Anthropic MCP client surface")
    return {
        "provider": "anthropic",
        "surface": surface,
        "registration": "remote-server-url",
        "transport": "streamable-http",
        "authentication": "oauth",
        "requires_remote_https": surface != "claude-code",
    }
