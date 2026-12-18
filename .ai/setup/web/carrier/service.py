# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""carrier coordinator for authorized synthetic dispatch and reconciliation."""

from copy import deepcopy
from dataclasses import dataclass
from hashlib import sha256
from typing import Callable

from assurance.contracts import request_digest, validate as validate_assurance

from .budget import BudgetPolicy, Pricing, _token_count
from .contracts import CarrierError, authorize, document_digest, job_handle, validate
from .ledger import Attempt, Ledger
from .synthetic import SyntheticCarrier


_MAX_CONTEXT_BYTES = 1024 * 1024
_KEY_FIELDS = ("tenant", "caller", "project", "carrier", "engagement", "job", "attempt")


@dataclass(frozen=True)
class IssuedLaunch:
    """Trusted resolver result binding fresh assurance facts to the complete issued launch."""

    launch_sha256: str
    context: dict
    workflow_admission: object = None


def _validate_operation(request, operation):
    try:
        validate_assurance("request", request)
    except ValueError:
        raise CarrierError("INVALID_CARRIER_REQUEST") from None
    if request["operation"] != operation or request["mode"] != "live":
        raise CarrierError("INVALID_CARRIER_OPERATION")


def _proven_budget(request, row, price_pin):
    return {
        "authorized": True, "reserved": True,
        "request_sha256": request_digest(request), "pricing_sha256": price_pin,
        "estimated_tokens": row["estimated_tokens"], "remaining_tokens": row["estimated_tokens"],
        "estimated_cost_micros": row["reserved_micros"], "remaining_cost_micros": row["reserved_micros"],
        "expires_at": row["expires_at"], "reservation": row["id"],
    }


def _usage_observation(row):
    outcome = row["outcome"]
    if outcome == "not-dispatched":
        kind = "no-effect"
    elif outcome == "running":
        kind = "progress" if row["usage"] is not None else "unknown"
    elif outcome == "unresolved":
        kind = row["failure"] if row["failure"] != "deadline" else "unknown"
    elif row["usage_final"]:
        kind = "final"
    else:
        kind = "cancel-pending" if outcome == "cancelled" else "unknown"
    return {
        "schema_version": "jai-carrier-usage-observation/1",
        "id": row["id"], "sequence": row["sequence"], "kind": kind,
        "usage": row["usage"], "billed_micros": row["billed_micros"],
        "evidence_sha256": row["evidence_sha256"],
    }


class LocalCarrierService:
    """Run only the synthetic adapter behind the production-shaped boundaries.

    Real authorization, native acceptance, provider billing and deployment belong
    to separate integrations. Neither the service nor its adapter imports a
    provider SDK or constructs real qualification or authority facts.
    """

    def __init__(self, *, inventory: dict, ledger: Ledger, carrier: SyntheticCarrier,
                 resolve: Callable[[dict], IssuedLaunch | None], clock: Callable[[], int],
                 policy: BudgetPolicy | None = None, pricing: Pricing | None = None):
        """Bind canonical inventory, trusted policy and transaction inputs for local fixture execution.

        Args:
            inventory: Trusted canonical inventory already validated by its loader or compiler.
            ledger: Local budget ledger sharing the same clock domain.
            carrier: Exact synthetic implementation. It cannot reach a provider.
            resolve: Trusted service resolver for the validated assurance request. It
                supplies current assurance evidence, authorization and native policy,
                including the issued envelope digest for the exact object.
            clock: Trusted UTC epoch seconds, controlled by the fixture.
            policy: Explicit synthetic policy. Omission disables metered launch.
            pricing: Explicit synthetic price snapshot. Omission also disables launch.
        Raises:
            CarrierError: The adapter is outside the carrier synthetic boundary.
        """
        if type(carrier) is not SyntheticCarrier:
            raise CarrierError("SYNTHETIC_CARRIER_REQUIRED")
        self._inventory = inventory
        self._ledger = ledger
        self._carrier = carrier
        self._resolve = resolve
        self._clock = clock
        self._policy = policy
        self._pricing = pricing

    def capabilities(self) -> dict:
        """Return the redacted synthetic declaration; no execution is authorized."""
        return self._carrier.capabilities()

    def _issued_context(self, request, pin):
        try:
            issued = self._resolve(deepcopy(request))
        except Exception:
            raise CarrierError("UNISSUED_LAUNCH") from None
        if type(issued) is not IssuedLaunch or issued.launch_sha256 != pin or type(issued.context) is not dict:
            raise CarrierError("UNISSUED_LAUNCH")
        return deepcopy(issued.context)

    def _authorize(self, request, launch, pin, operation, *, context=None, budget=None):
        fresh = self._issued_context(request, pin) if context is None else context
        # The request's caller never supplies entitlement or reservation facts.
        price_pin = launch["budget"].get("pricing_sha256")
        facts = fresh | {"budget": _proven_budget(request, budget, price_pin) if budget else None}
        decision = authorize(request, facts, launch, self.capabilities(), self._inventory,
                             issued_sha256=pin, operation=operation, now=self._clock())
        witnesses = set(decision["provenance"]["evidence_ids"])
        return min(row["expires_at"] for row in facts["evidence"] if row["id"] in witnesses)

    def _bound(self, request, launch, operation):
        _validate_operation(request, operation)
        payload = deepcopy(validate("launch", launch))
        pin = document_digest("launch", payload)
        if request["payload_sha256"] != pin:
            raise CarrierError("UNISSUED_LAUNCH")
        return payload, pin, Attempt(*(payload[field] for field in _KEY_FIELDS)), job_handle(payload)

    def _view(self, key, pin, handle, *, observe=False):
        status = self._ledger.status(key, input_sha256=pin)
        candidate = self._carrier.status(handle) if observe and status and status["intent_at"] is not None else None
        return {"handle": handle, "ledger": status, "observation": self._provider_observation(candidate, pin, handle)}

    @staticmethod
    def _provider_observation(row, pin, handle):
        if row is None:
            return None
        validate("observation", row)
        if (row["handle"], row["launch_sha256"], row["provenance"]) != (handle, pin, "synthetic"):
            raise CarrierError("OBSERVATION_BINDING_MISMATCH")
        return row

    def _record(self, key, pin, handle, observation):
        row = self._provider_observation(observation, pin, handle)
        if row is not None:
            status = self._ledger.observe(key, input_sha256=pin, observation=_usage_observation(row))
            return {"handle": handle, "ledger": status, "observation": row}
        return self._view(key, pin, handle)

    def launch(self, request: dict, launch: dict, *, isolated_context: bytes) -> dict:
        """Authorize, reserve, claim intent, and launch one synthetic metered effect.

        Args:
            request: Exact assurance live dispatch request with explicit opt-in.
            launch: Issued v1 envelope for the scoped attempt.
            isolated_context: Only the exact bounded worker bytes whose SHA-256
                is issued in the envelope. They never enter the accounting ledger.
        Returns:
            Handle, budget row and optional synthetic observation. A prior claim
            or a lost response leaves only the prior row and never launches again.
        Raises:
            CarrierError, LedgerError: Rejected inputs, scope, capability, budget or repository state.
        """
        request = deepcopy(request)
        payload, pin, key, handle = self._bound(request, launch, "jai_dispatch")
        if (type(isolated_context) is not bytes or not 0 < len(isolated_context) <= _MAX_CONTEXT_BYTES
                or sha256(isolated_context).hexdigest() != payload["context_sha256"]):
            raise CarrierError("CONTEXT_BINDING_MISMATCH")
        context = self._issued_context(request, pin)
        meter = payload["budget"]
        if meter["mode"] != "metered-api":
            self._authorize(request, payload, pin, "jai_dispatch", context=context)
            raise CarrierError("NATIVE_BRIDGE_REQUIRED")
        if type(self._policy) is not BudgetPolicy or type(self._pricing) is not Pricing:
            raise CarrierError("API_DISABLED")
        if (meter["policy_sha256"], meter["pricing_sha256"]) != (self._policy.sha256, self._pricing.sha256):
            raise CarrierError("BUDGET_BINDING_MISMATCH")

        # Evaluate the exact prospective amount before consulting the ledger, so a
        # caller with stale grants cannot distinguish a conflict from a new key.
        # Only the later in-transaction callbacks can authorize an effect.
        limits = meter["limits"]
        candidate = {
            "id": key.sha256, "estimated_tokens": _token_count(limits),
            "reserved_micros": self._pricing.cost(limits),
            "expires_at": min(payload["deadline"], self._policy.document()["expires_at"],
                              self._pricing.document()["expires_at"]),
        }
        self._authorize(request, payload, pin, "jai_dispatch", context=context, budget=candidate)

        def authorize_reservation(row):
            self._authorize(request, payload, pin, "jai_dispatch", budget=row)
            return True

        def authorize_intent(row):
            self._authorize(request, payload, pin, "jai_dispatch", budget=row)
            return True

        route = payload["model"]
        self._ledger.reserve(key, input_sha256=pin, invocation_sha256=payload["invocation_sha256"],
                             provider=route["provider"], model=route["model"], workload=route["workload"],
                             deadline=payload["deadline"],
                             limits=limits, policy=self._policy, pricing=self._pricing, authorize=authorize_reservation)
        if not self._ledger.intent(key, input_sha256=pin, authorize=authorize_intent):
            return self._view(key, pin, handle)

        intent = self._ledger.status(key, input_sha256=pin)
        if self._clock() >= intent["intent_expires_at"]:
            # Nothing has acknowledged the intent. Expiry is only a reconciliation trigger.
            return {"handle": handle, "ledger": intent, "observation": None}
        proof_expires = self._authorize(request, payload, pin, "jai_dispatch", budget=intent)
        cutoff = self._ledger.dispatch_cutoff(key, input_sha256=pin)
        permit_until = min(cutoff, proof_expires)
        try:
            observation = self._carrier.launch(handle, payload, isolated_context, permit_until=permit_until)
        except (TimeoutError, ConnectionError):
            return self._view(key, pin, handle)
        return self._record(key, pin, handle, observation)

    def status(self, request: dict, launch: dict) -> dict:
        """Read the exact budget and known observation under current assurance authorization.

        The status request must bind the issued launch envelope. Returns the
        handle and redacted ledger and observation view or raises CarrierError.
        """
        payload, pin, key, handle = self._bound(request, launch, "jai_job_status")
        self._authorize(request, payload, pin, "jai_job_status")
        return self._view(key, pin, handle, observe=True)

    def reconcile(self, request: dict, launch: dict) -> dict:
        """Authorize status and persist the exact trusted provider observation.

        The status request must bind the issued launch envelope. Return the
        ledger view after recording any exact accounting facts. A missing
        effect remains uncertain. A pre-intent reservation cannot acquire a
        provider observation. Authorization and persistence errors propagate.
        """
        payload, pin, key, handle = self._bound(request, launch, "jai_job_status")
        self._authorize(request, payload, pin, "jai_job_status")
        view = self._view(key, pin, handle)
        if not view["ledger"] or view["ledger"]["state"] != "pending":
            return view
        return self._record(key, pin, handle, self._carrier.reconcile(handle))

    def capture(self, request: dict, launch: dict) -> dict | None:
        """Return synthetic capture provenance or None for the exact issued launch.

        The status request authorizes access to the launch envelope. Unknown
        effects, ongoing effects and cancelled effects provide no capture.
        CarrierError reports authorization or provenance rejection.
        """
        payload, pin, key, handle = self._bound(request, launch, "jai_job_status")
        self._authorize(request, payload, pin, "jai_job_status")
        view = self._view(key, pin, handle, observe=True)
        if view["observation"] is None or view["observation"]["outcome"] != "completed":
            return None
        capture = self._carrier.capture(handle)
        if capture is None:
            return None
        validate("capture", capture)
        if (capture["handle"], capture["launch_sha256"], capture["provenance"],
                capture["observation_id"], capture["evidence_sha256"]) != (
                    handle, pin, "synthetic", view["observation"]["id"], view["observation"]["evidence_sha256"]):
            raise CarrierError("CAPTURE_BINDING_MISMATCH")
        return capture

    def cancel(self, request: dict, launch: dict) -> dict:
        """Return the cancellation view for the exact issued launch.

        The cancel request must pass current assurance authorization. Only final
        accounting or pre-intent absence can release unused bounds. Errors in
        authorization or reconciliation propagate without optimistic release.
        """
        payload, pin, key, handle = self._bound(request, launch, "jai_cancel_job")
        self._authorize(request, payload, pin, "jai_cancel_job")
        view = self._view(key, pin, handle)
        row = view["ledger"]
        if row is None or row["state"] in {"released", "settled"}:
            return view
        if row["state"] == "reserved" and self._ledger.cancel_before_intent(key, input_sha256=pin):
            return self._view(key, pin, handle)
        return self._record(key, pin, handle, self._carrier.cancel(handle))
