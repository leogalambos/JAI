# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Resolve the fixed deployment principal from a verified local transport."""

from collections.abc import Callable

from .oauth import Principal


class TunnelAuthenticator:
    """Keep local transport admission separate from external tunnel authorization."""

    def __init__(self, principal: Principal, *, deadline: int, clock: Callable[[], int]):
        """Bind the server-owned principal to a per-listener proof and an exclusive UTC deadline."""
        self._principal = principal
        self._deadline = deadline
        self._clock = clock
        self._proof = object()

    def transport_proof(self) -> object:
        """Return the in-process marker carried only by a verified connection's ASGI state."""
        return self._proof

    def authenticate(self, proof: object) -> Principal | None:
        """Return the fixed principal for this listener's transport proof before the deadline."""
        return self._principal if proof is self._proof and self._clock() < self._deadline else None
