# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Optional conservative monetary reservations over existing carrier accounting."""

from hashlib import sha256

from .budget import BudgetPolicy, Pricing, LedgerError, _digest, _token_count
from .contracts import CarrierError, document_digest, job_handle, validate
from .ledger import Attempt, Ledger
from .service import _proven_budget, _usage_observation


class ApiAccounting:
    """Bind explicit operator price quotes and a policy to the durable API ledger.

    Quotes cover total input/output tokens at conservative rates, optionally
    including a per-request rate. Cached and reasoning counts remain telemetry.
    No inferred provider prices or billed charges enter the ledger.
    """

    def __init__(self, ledger: Ledger, policy: BudgetPolicy, prices: tuple[Pricing, ...]):
        """Validate the immutable accounting configuration before any execution."""
        if type(ledger) is not Ledger or type(policy) is not BudgetPolicy or not prices:
            raise CarrierError("INVALID_API_ACCOUNTING")
        self._ledger = ledger
        self._policy = policy
        self._prices = {}
        for price in prices:
            if type(price) is not Pricing:
                raise CarrierError("INVALID_API_ACCOUNTING")
            quote = price.document()
            key = tuple(quote[field] for field in ("provider", "model", "workload"))
            if (key in self._prices or quote["rates_micros_per_million"].keys()
                    - {"input_tokens", "output_tokens", "request"}):
                raise CarrierError("INVALID_API_ACCOUNTING")
            self._prices[key] = price

    def _price(self, model):
        key = tuple(model[field] for field in ("provider", "model", "workload"))
        try:
            return self._prices[key]
        except KeyError:
            raise CarrierError("API_PRICE_NOT_CONFIGURED") from None

    def launch_budget(self, model: dict, context) -> dict:
        """Return a conservative reservation vector for the bounded invocation."""
        price = self._price(model)
        ceilings = {"input_tokens": context.max_input_tokens,
                    "output_tokens": context.max_output_tokens,
                    "request": context.max_requests}
        return {"mode": "metered-api", "policy_sha256": self._policy.sha256,
                "pricing_sha256": price.sha256,
                "limits": {unit: ceilings[unit] for unit in price.document()["rates_micros_per_million"]}}

    def _check_budget(self, launch, context):
        """Bind the metered quote and every limit to the trusted execution context.

        The carrier independently verifies its optional local allowance pin.
        """
        validate("launch", launch)
        supplied = launch["budget"]
        try:
            expected = self.launch_budget(launch["model"], context)
        except AttributeError:
            raise CarrierError("API_BUDGET_MISMATCH") from None
        if {key: value for key, value in supplied.items() if key != "allowance_sha256"} != expected:
            raise CarrierError("API_BUDGET_MISMATCH")

    def _key(self, launch, context):
        # Each Fabric physical invocation has its own durable job even on rework.
        # The Fabric attempt ordinal is checked separately against the policy.
        return Attempt(launch["tenant"], launch["caller"], context.project_id, launch["carrier"],
                       launch["engagement"], launch["job"], 1)

    def proof(self, request: dict, launch: dict, context, *, budget=None, prospective=False) -> dict:
        """Build assurance facts from this exact stored or prospective reservation.

        Prospective facts are used solely before the actual ledger reservation.
        The committed reservation and lease are mandatory at the effect boundary.
        """
        self._check_budget(launch, context)
        pin = document_digest("launch", launch)
        key = self._key(launch, context)
        price = self._price(launch["model"])
        if budget is None:
            budget = self._ledger.status(key, input_sha256=pin)
        if budget is None and prospective:
            limits = launch["budget"]["limits"]
            budget = {"id": key.sha256, "estimated_tokens": _token_count(limits),
                      "reserved_micros": price.cost(limits),
                      "expires_at": min(launch["deadline"], self._policy.document()["expires_at"],
                                        price.document()["expires_at"])}
        if not budget or budget.get("state") in {"released", "settled"}:
            raise CarrierError("API_RESERVATION_REQUIRED")
        return _proven_budget(request, budget, price.sha256)

    def reserve(self, launch: dict, context, authorize):
        """Reserve exact API bounds under fresh host authorization, or fail closed."""
        self._check_budget(launch, context)
        route = launch["model"]
        price = self._price(route)
        if launch["attempt"] > self._policy.document()["max_attempts"]:
            raise CarrierError("API_BUDGET_ATTEMPT_LIMIT")
        try:
            self._ledger.reserve(self._key(launch, context), input_sha256=document_digest("launch", launch),
                                 invocation_sha256=launch["invocation_sha256"], provider=route["provider"],
                                 model=route["model"], workload=route["workload"], deadline=launch["deadline"],
                                 limits=launch["budget"]["limits"], policy=self._policy, pricing=price,
                                 authorize=lambda row: authorize(row) is None)
        except LedgerError as error:
            raise CarrierError(error.code) from None

    def claim(self, launch: dict, context, authorize, *, lease_until: int) -> int:
        """Commit the single metered dispatch intent and return its exclusive cutoff."""
        key, pin = self._key(launch, context), document_digest("launch", launch)
        try:
            if not self._ledger.intent(key, input_sha256=pin, authorize=lambda row: authorize(row) is None, lease_until=lease_until):
                raise CarrierError("API_ACCOUNTING_RECONCILIATION_REQUIRED")
            return self._ledger.dispatch_cutoff(key, input_sha256=pin)
        except LedgerError as error:
            raise CarrierError(error.code) from None

    def current(self, launch: dict, context) -> int:
        """Recheck the committed account hold and exact intent before a new effect."""
        try:
            return self._ledger.dispatch_cutoff(self._key(launch, context),
                                                input_sha256=document_digest("launch", launch))
        except LedgerError as error:
            raise CarrierError(error.code) from None

    def observe(self, launch: dict, context, observation: dict | None, *, no_dispatch=None):
        """Reconcile exact cumulative usage; retain reservations if usage is unknown.

        A positive local no-dispatch proof releases only the original reservation.
        Actual bill amounts are unavailable from the inference response.
        """
        key, pin = self._key(launch, context), document_digest("launch", launch)
        saved = self._ledger.status(key, input_sha256=pin)
        if saved is None:
            if observation is not None or (no_dispatch is not None and no_dispatch.get("request_count", 0)):
                raise CarrierError("API_RESERVATION_REQUIRED")
            return
        if no_dispatch is not None:
            if (no_dispatch.get("handle") != job_handle(launch) or no_dispatch.get("launch_sha256") != pin
                    or not _digest(no_dispatch.get("evidence_sha256"))):
                raise CarrierError("API_ACCOUNTING_OBSERVATION_MISMATCH")
            if saved["state"] == "reserved":
                self._ledger.cancel_before_intent(key, input_sha256=pin)
                return
            if saved["state"] == "released":
                return
            evidence = no_dispatch["evidence_sha256"]
            sequence = no_dispatch.get("sequence", 1) * 2
            count = no_dispatch.get("request_count", 0)
            failure = no_dispatch.get("provider_failure")
            row = {"schema_version": "jai-carrier-usage-observation/1", "id": evidence,
                   "sequence": sequence, "kind": "no-effect", "usage": None, "billed_micros": None,
                   "evidence_sha256": evidence}
            if failure in {"rate-limited", "credit-exhausted", "unavailable"}:
                # Preserve the account-wide hold even when inference was
                # conclusively rejected. Both observations are replayable.
                condition_id = sha256((evidence + ":condition").encode()).hexdigest()
                self._ledger.observe(key, input_sha256=pin, observation=row | {
                    "id": condition_id, "sequence": sequence - 1, "kind": failure})
            if "request" in saved["limits"] and count:
                # No generation was dispatched. The local request count may
                # still have a conservative price assigned by the operator.
                row.update(kind="final", usage={"input_tokens": 0, "output_tokens": 0, "request": count})
        elif observation is not None:
            validate("observation", observation)
            if (observation["handle"] != job_handle(launch) or observation["launch_sha256"] != pin
                    or observation["provenance"] != "provider-observed" or observation["billed_micros"] is not None):
                raise CarrierError("API_ACCOUNTING_OBSERVATION_MISMATCH")
            row = _usage_observation(observation)
            row["sequence"] *= 2
            failure = observation["failure"]
            if observation["outcome"] == "failed" and failure in {"rate-limited", "credit-exhausted", "unavailable"}:
                if row["kind"] == "final":
                    # A terminal result can report exact cumulative usage and
                    # a provider account condition from a failed continuation.
                    condition_id = sha256((row["id"] + ":condition").encode()).hexdigest()
                    self._ledger.observe(key, input_sha256=pin, observation=row | {
                        "id": condition_id, "sequence": row["sequence"] - 1,
                        "kind": failure, "usage": None})
                else:
                    row["kind"] = failure
            if row["usage"] is not None:
                units = saved["limits"].keys()
                if not units <= row["usage"].keys():
                    # No missing quantity may be invented to close a reservation.
                    return
                row["usage"] = {unit: row["usage"][unit] for unit in units}
        else:
            return
        self._ledger.observe(key, input_sha256=pin, observation=row)
