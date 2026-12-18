# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Verify native dispatch limits at the durable invocation boundary."""

from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".ai/setup/web"))

from carrier.contracts import CarrierError
from carrier.native_limits import NativeExecutionLimits


def _invocation(identifier, *, state="prepared", phase="work", assignment="author"):
    return {"invocation_id": identifier, "state": state, "phase": phase,
            "members": [{"assignment": {"version_id": assignment}}]}


def _state(*invocations):
    return SimpleNamespace(invocations={item["invocation_id"]: item for item in invocations})


@pytest.mark.parametrize("limits", [{"max_invocations": 0}, {"max_attempts": True}, {"max_concurrent": 7}])
def test_invalid_ceilings_are_rejected(limits):
    with pytest.raises(CarrierError, match="INVALID_NATIVE_EXECUTION_LIMITS"):
        NativeExecutionLimits(**limits)


def test_attempts_are_scoped_to_native_assignment_and_phase():
    selection = _invocation("one", state="returned", phase="selection")
    author = _invocation("two", state="cancelled")
    retry = _invocation("three")
    assert NativeExecutionLimits(max_attempts=2).attempt(_state(selection, author, retry), retry) == 2
    with pytest.raises(CarrierError, match="NATIVE_ATTEMPT_LIMIT"):
        NativeExecutionLimits(max_attempts=1).attempt(_state(selection, author, retry), retry)


def test_step_limit_bounds_the_entire_engagement():
    first = _invocation("one", state="returned")
    second = _invocation("two", assignment="reviewer")
    assert NativeExecutionLimits(max_invocations=1).attempt(_state(first), first) == 1
    with pytest.raises(CarrierError, match="NATIVE_STEP_LIMIT"):
        NativeExecutionLimits(max_invocations=1).attempt(_state(first, second), second)


def test_unresolved_sibling_keeps_its_capacity_until_reconciled():
    first = _invocation("one", state="uncertain")
    second = _invocation("two", assignment="reviewer")
    journal = _state(first, second)
    with pytest.raises(CarrierError, match="NATIVE_CAPACITY_PENDING"):
        NativeExecutionLimits().attempt(journal, second)
    assert NativeExecutionLimits(max_concurrent=2).attempt(journal, second) == 1
    first["state"] = "cancelled"
    assert NativeExecutionLimits().attempt(journal, second) == 1


def test_unissued_invocation_cannot_supply_an_attempt():
    with pytest.raises(CarrierError, match="NATIVE_ASSIGNMENT_MISMATCH"):
        NativeExecutionLimits().attempt(_state(), _invocation("foreign"))
