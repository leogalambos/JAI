# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Deterministic offline test double for a separately observable provider."""

from copy import deepcopy
from hashlib import sha256
from threading import Lock
from typing import Callable

import ir

from .contracts import CarrierError, document_digest, job_handle, validate


class SyntheticCarrier:
    """Hold synthetic observations in memory, independently of the usage ledger.

    A test can reconnect a coordinator to this same simulated provider. A fresh
    provider instance has no historic knowledge and can never prove no effect
    from a missing lookup. This adapter does no I/O and emits no native capture.
    """

    def __init__(self, declaration: dict, *, clock: Callable[[], int],
                 outcome: str = "running", usage: dict | None = None, failure: str | None = None, usage_final: bool = False):
        """Configure exact synthetic routes and the first observation returned for a launch.

        Args:
            declaration: Closed v1 capabilities with synthetic provenance.
            clock: Trusted UTC epoch seconds, controlled by the fixture.
            outcome: Initial simulated adapter state.
            usage: Optional initial cumulative quantities.
            failure: Optional failure compatible with the simulated state.
            usage_final: Whether the cumulative vector is confirmed final.
        Raises:
            CarrierError: Invalid declaration or initial observation.
        """
        self._declaration = deepcopy(validate("capabilities", declaration))
        if self._declaration["provenance"] != "synthetic":
            raise CarrierError("SYNTHETIC_PROVENANCE_REQUIRED")
        self._clock = clock
        self._initial = (outcome, deepcopy(usage), failure, usage_final)
        self._observations = {}
        self._lock = Lock()
        self._launch_count = 0
        self._observation("0" * 64, "0" * 64, 1, *self._initial)

    @property
    def launch_count(self) -> int:
        """Return the number of unique synthetic physical launch effects."""
        with self._lock:
            return self._launch_count

    def capabilities(self) -> dict:
        """Return a detached synthetic declaration carrying no live qualification."""
        return deepcopy(self._declaration)

    def _observation(self, handle, pin, sequence, outcome, usage, failure, usage_final):
        sample = {
            "schema_version": "jai-web-carrier-observation/1",
            "handle": handle, "launch_sha256": pin, "provenance": "synthetic",
            "sequence": sequence, "outcome": outcome, "failure": failure, "usage": deepcopy(usage),
            "billed_micros": None, "usage_final": usage_final,
        }
        digest = sha256(b"jai-synthetic-observation/1\0" + ir.encode(sample)).hexdigest()
        return validate("observation", sample | {"id": digest, "evidence_sha256": digest})

    def launch(self, handle: str, launch: dict, isolated_context: bytes, *, permit_until: int) -> dict | None:
        """Observe one exact simulated launch if its UTC-second permit is still live.

        Bind handle and isolated_context to the issued launch digest.
        Return None at or after permit_until or the launch deadline. A changed
        input raises CarrierError. The fixture never retains worker bytes.
        """
        if (handle != job_handle(launch) or type(isolated_context) is not bytes
                or sha256(isolated_context).hexdigest() != launch["context_sha256"]):
            raise CarrierError("CONTEXT_BINDING_MISMATCH")
        with self._lock:
            if type(permit_until) is not int or self._clock() >= min(permit_until, launch["deadline"]):
                return None
            if handle not in self._observations:
                initial = self._initial
                self._observations[handle] = self._observation(handle, document_digest("launch", launch), 1, *initial)
                self._launch_count += int(initial[0] != "not-dispatched")
            return deepcopy(self._observations[handle])

    def status(self, handle: str) -> dict | None:
        """Return the latest observation for this exact handle, or None if unseen."""
        with self._lock:
            return deepcopy(self._observations.get(handle))

    def advance(self, handle: str, outcome: str, *, usage: dict | None, failure: str | None = None,
                usage_final: bool = False) -> dict:
        """Inject a new sequenced observation for a running or unresolved synthetic effect.

        Args:
            handle: Previously observed handle.
            outcome: New observed state.
            usage: Cumulative provider quantity vector, or unknown usage.
            failure: Optional compatible failure code.
            usage_final: Whether complete actual cumulative usage has been observed.
        Returns:
            Detached observation for the selected effect.
        Raises:
            CarrierError: Unknown handle, terminal effect or invalid observation.
        """
        with self._lock:
            row = self._observations.get(handle)
            if row is None or (row["outcome"] not in {"running", "unresolved"} and (
                    row["usage_final"] or row["outcome"] != outcome or row["failure"] != failure)):
                raise CarrierError("SYNTHETIC_EFFECT_NOT_ACTIVE")
            if outcome == "not-dispatched":
                raise CarrierError("SYNTHETIC_EFFECT_ALREADY_DISPATCHED")
            observed = self._observation(handle, row["launch_sha256"], row["sequence"] + 1,
                                         outcome, usage, failure, usage_final)
            self._observations[handle] = observed
            return deepcopy(observed)

    def cancel(self, handle: str) -> dict | None:
        """Cancel the exact handle in the fixture, preserving uncertainty about final usage."""
        with self._lock:
            row = self._observations.get(handle)
            if row and row["outcome"] in {"running", "unresolved"}:
                row = self._observation(handle, row["launch_sha256"], row["sequence"] + 1,
                                        "cancelled", row["usage"], "cancelled", False)
                self._observations[handle] = row
            return deepcopy(row)

    def reconcile(self, handle: str) -> dict | None:
        """Read the exact synthetic handle without creating or redispatching an effect."""
        return self.status(handle)

    def capture(self, handle: str) -> dict | None:
        """Return fixture digests for a completed handle, or None if absent or incomplete."""
        row = self.status(handle)
        if row is None or row["outcome"] != "completed":
            return None
        return validate("capture", {
            "schema_version": "jai-web-carrier-capture/1",
            "handle": handle, "launch_sha256": row["launch_sha256"], "provenance": "synthetic",
            "observation_id": row["id"], "evidence_sha256": row["evidence_sha256"],
            "result_sha256": sha256(b"jai-synthetic-result/1\0" + row["id"].encode("ascii")).hexdigest(),
        })
