# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Versioned monetary budgets and immutable prices for the metered carrier seam."""

from dataclasses import dataclass
import hashlib
import json
import re


_POLICY = "jai-carrier-budget-policy/1"
_PRICING = "jai-carrier-pricing/1"
_MICROS_PER_USD = 1_000_000
_MAX_QUANTITY = 10**12
_MAX_MONEY = 10**18
_TOKENS = frozenset({"input_tokens", "output_tokens", "cached_input_tokens",
                     "cache_write_tokens", "reasoning_tokens"})
_UNITS = _TOKENS | {"request"}
_REQUIRED_UNITS = frozenset({"input_tokens", "output_tokens"})
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:/-]{0,127}", re.ASCII)
_SHA256 = re.compile(r"[0-9a-f]{64}", re.ASCII)
_POLICY_FIELDS = {
    "schema_version", "enabled", "tenant", "project", "provider", "currency", "expires_at",
    "max_job_micros", "max_engagement_micros", "max_day_micros", "max_slots",
    "max_tokens", "max_seconds", "max_attempts", "backoff_seconds",
}
_PRICING_FIELDS = {
    "schema_version", "provider", "model", "workload", "currency", "source", "source_sha256",
    "effective_at", "expires_at", "rates_micros_per_million",
}


class LedgerError(ValueError):
    """Report a stable fail-closed accounting code without input or credential data."""

    def __init__(self, code: str):
        """Set the stable rejection code exposed as `code` and the error message."""
        super().__init__(code)
        self.code = code


def _identifier(value):
    return type(value) is str and _IDENTIFIER.fullmatch(value) is not None


def _digest(value):
    return type(value) is str and _SHA256.fullmatch(value) is not None


def _integer(value, *, minimum=0, maximum=_MAX_QUANTITY):
    return type(value) is int and minimum <= value <= maximum


def _closed(value, fields):
    return type(value) is dict and value.keys() == fields


def _encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
                      allow_nan=False)


def _pin(raw):
    return hashlib.sha256((raw + "\n").encode("ascii")).hexdigest()


def _token_count(quantities):
    return sum(count for name, count in quantities.items() if name in _TOKENS)


@dataclass(frozen=True)
class BudgetPolicy:
    """Immutable USD-micro policy for a trusted tenant, provider and project.

    Use `from_dict` at the configuration boundary. The canonical document bytes
    are retained for deterministic identity and historical reconciliation.
    """

    _canonical: str

    @classmethod
    def from_dict(cls, value: dict):
        """Parse the closed v1 policy `value` or raise LedgerError.

        Monetary caps are positive integer USD micros. Expiry is UTC epoch seconds.
        Slots, tokens, seconds, attempts and retry backoff are explicit positive limits.
        `enabled` is an explicit boolean. An absent policy gives no API allowance.
        """
        if (not _closed(value, _POLICY_FIELDS) or value["schema_version"] != _POLICY
                or type(value["enabled"]) is not bool or value["currency"] != "USD"
                or not all(_identifier(value[field]) for field in ("tenant", "project", "provider"))
                or not all(_integer(value[field], minimum=1, maximum=_MAX_MONEY) for field in (
                    "max_job_micros", "max_engagement_micros", "max_day_micros"))
                or not all(_integer(value[field], minimum=1) for field in (
                    "expires_at", "max_slots", "max_tokens", "max_seconds", "max_attempts",
                    "backoff_seconds"))):
            raise LedgerError("INVALID_BUDGET")
        return cls(_encode(value))

    def document(self) -> dict:
        """Return a detached v1 policy document with the original configuration."""
        return json.loads(self._canonical)

    @property
    def sha256(self) -> str:
        """Identify the canonical policy JSON and final LF by SHA-256."""
        return _pin(self._canonical)


@dataclass(frozen=True)
class Pricing:
    """Immutable v1 price quote with disjoint units and explicit USD micro rates."""

    _canonical: str

    @classmethod
    def from_dict(cls, value: dict):
        """Parse the closed v1 price `value` or raise LedgerError for invalid fields or units.

        The exact provider, model and workload identify the route. The source ID
        and content digest pin its provenance. Rates are integer USD micros per
        million units. Input and output token rates are mandatory. Optional
        cached, reasoning and ordinary token counters must be disjoint.
        """
        if (not _closed(value, _PRICING_FIELDS) or value["schema_version"] != _PRICING
                or value["currency"] != "USD"
                or not all(_identifier(value[field]) for field in ("provider", "model", "workload", "source"))
                or not _digest(value["source_sha256"])
                or not all(_integer(value[field]) for field in ("effective_at", "expires_at"))
                or value["effective_at"] >= value["expires_at"]):
            raise LedgerError("INVALID_PRICE")
        rates = value["rates_micros_per_million"]
        if (type(rates) is not dict or not _REQUIRED_UNITS <= rates.keys() <= _UNITS
                or not all(_integer(rate) for rate in rates.values()) or not any(rates.values())):
            raise LedgerError("INVALID_PRICE_UNITS")
        return cls(_encode(value))

    def document(self) -> dict:
        """Return a detached v1 price document with the original configuration."""
        return json.loads(self._canonical)

    @property
    def sha256(self) -> str:
        """Identify the canonical price JSON and final LF by SHA-256."""
        return _pin(self._canonical)

    def cost(self, quantities: dict) -> int:
        """Compute an estimated USD micro amount from the exact `quantities` unit vector.

        Each quoted unit needs an explicit nonnegative integer count. Rounded
        cost is the single upward rounding of the combined amount. Unknown,
        omitted or invalid counts raise LedgerError. Zero observations cost zero.
        """
        rates = self.document()["rates_micros_per_million"]
        if not _closed(quantities, rates.keys()) or not all(_integer(count) for count in quantities.values()):
            raise LedgerError("INVALID_USAGE_UNITS")
        scaled = sum(rates[unit] * count for unit, count in quantities.items())
        return (scaled + _MICROS_PER_USD - 1) // _MICROS_PER_USD
