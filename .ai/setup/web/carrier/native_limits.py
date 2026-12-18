# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Operator-set dispatch ceilings over verified Fabric invocation state."""

from dataclasses import dataclass

from .contracts import CarrierError


_PENDING = frozenset({"prepared", "running", "uncertain"})


@dataclass(frozen=True)
class NativeExecutionLimits:
    """Finite limits for a governed engagement's physical execution.

    ``max_invocations`` covers all issued physical steps across the journal.
    ``max_attempts`` includes the initial attempt for an assignment phase.
    ``max_concurrent`` includes unresolved prepared or dispatched work in the
    journal. The native driver still coordinates and locks the carrier session.
    The host supplies these values and workers cannot set them through returns.
    """

    max_invocations: int = 1024
    max_attempts: int = 3
    max_concurrent: int = 1

    def __post_init__(self):
        """Reject non-integral or out-of-range operational ceilings."""
        for value, maximum in ((self.max_invocations, 1_000_000), (self.max_attempts, 1000),
                               (self.max_concurrent, 6)):
            if type(value) is not int or not 1 <= value <= maximum:
                raise CarrierError("INVALID_NATIVE_EXECUTION_LIMITS")

    def attempt(self, state, physical) -> int:
        """Return the attempt ordinal for an exact issued singleton.

        Args:
            state: Current verified Fabric state that owns the invocation.
            physical: Exact physical invocation selected from that state.
        Returns:
            One-based ordinal within the assignment and phase.
        Raises:
            CarrierError: A ceiling is reached or the supplied invocation is foreign.
        """
        invocations = state.invocations
        invocation_id = physical["invocation_id"]
        if invocations.get(invocation_id) != physical or len(physical["members"]) != 1:
            raise CarrierError("NATIVE_ASSIGNMENT_MISMATCH")
        if len(invocations) > self.max_invocations:
            raise CarrierError("NATIVE_STEP_LIMIT")

        assignment = physical["members"][0]["assignment"]
        phase = physical["phase"]
        attempt = pending = 0
        before_current = True
        for identifier, item in invocations.items():
            if before_current and item["phase"] == phase and any(
                member["assignment"] == assignment for member in item["members"]
            ):
                attempt += 1
            if identifier == invocation_id:
                before_current = False
            elif item["state"] in _PENDING:
                pending += 1

        if attempt > self.max_attempts:
            raise CarrierError("NATIVE_ATTEMPT_LIMIT")
        if pending >= self.max_concurrent:
            raise CarrierError("NATIVE_CAPACITY_PENDING")
        return attempt
