# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Resolve the registered adapters for standard authenticated remote MCP clients."""

from adapters import anthropic

_ADAPTERS = {"anthropic": anthropic.connection_metadata}
REMOTE_ADAPTER_SOURCES = ("adapters/remote.py", "adapters/anthropic.py")


def remote_connection_metadata(provider, surface):
    """Resolve the exact provider and surface to remote client metadata.

    Args:
        provider: Registered MCP client provider identifier.
        surface: Client product surface identifier declared by that provider.
    Returns:
        The adapter's unbound connection metadata.
    Raises:
        ValueError: Unregistered provider or surface.
    """
    adapter = _ADAPTERS.get(provider) if isinstance(provider, str) else None
    if adapter is None:
        raise ValueError("unsupported remote MCP provider")
    return adapter(surface)
