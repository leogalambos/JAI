# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Offline tests for the provider-neutral metered policy and SQLite ledger."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
import multiprocessing
import os
import sqlite3
import sys
from threading import Barrier

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".ai/setup/web"))
from carrier.budget import BudgetPolicy, LedgerError, Pricing
from carrier.ledger import Attempt, Ledger


PIN = "a" * 64
OTHER = "b" * 64
KEY = Attempt("tenant", "owner", "project", "test-carrier", "engagement", "job", 1)
NOW = 23


@pytest.fixture
def settings():
    """Provide deterministic synthetic cost, clock and distinct quote limits."""
    config = {
        "schema_version": "jai-carrier-budget-policy/1", "enabled": True,
        "tenant": "tenant", "provider": "test-provider", "project": "project", "currency": "USD",
        "expires_at": 200000, "max_job_micros": 200, "max_engagement_micros": 250,
        "max_day_micros": 300, "max_slots": 2, "max_tokens": 40, "max_seconds": 90,
        "max_attempts": 2, "backoff_seconds": 5,
    }
    price = {
        "schema_version": "jai-carrier-pricing/1", "provider": "test-provider",
        "model": "test-model", "workload": "standard", "currency": "USD",
        "source": "synthetic-fixture", "source_sha256": PIN, "effective_at": 0, "expires_at": 200000,
        "rates_micros_per_million": {"input_tokens": 4_000_000, "output_tokens": 5_000_000,
                                    "cached_input_tokens": 500_000, "request": 1_000_000},
    }
    return {
        "now": [NOW], "policy": config, "price": price,
        "limits": {"input_tokens": 10, "output_tokens": 10, "cached_input_tokens": 3, "request": 1},
    }


def _reserve(ledger, settings, key=KEY, **overrides):
    options = {
        "input_sha256": PIN, "invocation_sha256": key.sha256,
        "provider": "test-provider", "model": "test-model",
        "workload": "standard", "deadline": settings["now"][0] + 30, "limits": settings["limits"],
        "policy": BudgetPolicy.from_dict(settings["policy"]), "pricing": Pricing.from_dict(settings["price"]),
    }
    return ledger.reserve(key, **(options | overrides))


def _intent(ledger, key=KEY, **overrides):
    return ledger.intent(key, **({"input_sha256": PIN, "authorize": lambda row: row["state"] == "reserved"}
                                 | overrides))


def _observe(ledger, seq, kind, key=KEY, *, units=None, billed=None, obs_id=None):
    return ledger.observe(key, input_sha256=PIN, observation={
        "schema_version": "jai-carrier-usage-observation/1", "sequence": seq,
        "id": obs_id or f"{key.job}-{key.attempt}-{seq}", "kind": kind, "usage": units,
        "billed_micros": billed, "evidence_sha256": OTHER,
    })


def _ledger(tmp_path, settings, **options):
    return Ledger(tmp_path / "ledger", clock=lambda: settings["now"][0], **options)


def _small():
    return {"input_tokens": 4, "output_tokens": 3, "cached_input_tokens": 1, "request": 1}


def test_quotes_are_strict_deterministic_and_use_one_upward_rounding(settings):
    """Bind canonical quote and policy hashes to their entire validated documents."""
    config, raw = settings["policy"], settings["price"]
    policy = BudgetPolicy.from_dict(config)
    quote = Pricing.from_dict(raw)
    assert quote.cost(settings["limits"]) == 93
    assert quote.cost(_small()) == 33
    assert quote.cost(dict.fromkeys(settings["limits"], 0)) == 0
    assert quote.sha256 == Pricing.from_dict(dict(reversed(list(raw.items())))).sha256
    assert policy.sha256 == BudgetPolicy.from_dict(dict(reversed(list(config.items())))).sha256
    assert policy.document() == config
    assert policy.sha256 != BudgetPolicy.from_dict(config | {"max_slots": 1}).sha256
    assert quote.sha256 != Pricing.from_dict(raw | {"expires_at": 200001}).sha256
    quote.document()["rates_micros_per_million"]["input_tokens"] = 0
    assert quote.document()["rates_micros_per_million"]["input_tokens"] == 4_000_000
    for changes in ({"schema_version": "future/2"}, {"currency": "EUR"}, {"source_sha256": PIN.upper()},
                    {"expires_at": -1}, {"rates_micros_per_million": {"input_tokens": 1.5}}):
        with pytest.raises(LedgerError):
            Pricing.from_dict(raw | changes)
    for changes in ({"enabled": 1}, {"version": 1}, {"max_day_micros": True}, {"backoff_seconds": 0}):
        with pytest.raises(LedgerError):
            BudgetPolicy.from_dict(config | changes)
    for changes in ({"input_tokens": 1.0}, {"output_tokens": -1}, {"unknown": 1}):
        with pytest.raises(LedgerError, match="INVALID_USAGE_UNITS"):
            quote.cost(settings["limits"] | changes)


@pytest.mark.integration
def test_sqlite_reservation_and_intent_replay_and_scope(tmp_path, settings):
    """One immutable attempt can occupy only one reservation and one dispatch intent."""
    ledger = Ledger(tmp_path / "ledger", clock=lambda: settings["now"][0])
    assert ledger.status(KEY, input_sha256=PIN) is None
    with pytest.raises(LedgerError, match="INVALID_ATTEMPT"):
        ledger.status(replace(KEY, attempt=True), input_sha256=PIN)
    with pytest.raises(LedgerError, match="RESERVATION_DENIED"):
        _reserve(ledger, settings, authorize=lambda row: False)
    assert ledger.status(KEY, input_sha256=PIN) is None
    reserved = ledger.reserve(
        KEY, input_sha256=PIN, invocation_sha256=KEY.sha256, provider="test-provider",
        model="test-model", workload="standard", deadline=NOW + 30, limits=settings["limits"],
        policy=BudgetPolicy.from_dict(settings["policy"]), pricing=Pricing.from_dict(settings["price"]),
        authorize=lambda row: row["reserved_micros"] == 93)
    assert reserved["id"] == KEY.sha256
    assert reserved["estimated_tokens"] == 23 and reserved["state"] == "reserved"
    assert _reserve(ledger, settings) == reserved
    with pytest.raises(LedgerError, match="RESERVATION_DENIED"):
        _reserve(ledger, settings, authorize=lambda row: False)
    with pytest.raises(LedgerError, match="IDEMPOTENCY_CONFLICT"):
        _reserve(ledger, settings, input_sha256=OTHER)
    with pytest.raises(LedgerError, match="IDEMPOTENCY_CONFLICT"):
        _reserve(ledger, settings, limits=settings["limits"] | {"input_tokens": 9})
    assert ledger.status(replace(KEY, caller="different"), input_sha256=PIN) is None
    with pytest.raises(LedgerError, match="INTENT_DENIED"):
        _intent(ledger, authorize=lambda row: False)
    assert ledger.status(KEY, input_sha256=PIN)["state"] == "reserved"
    assert ledger.intent(KEY, input_sha256=PIN, authorize=lambda row: row["state"] == "reserved")
    assert not _intent(_ledger(tmp_path, settings))
    assert not ledger.cancel_before_intent(KEY, input_sha256=PIN)


@pytest.mark.integration
def test_alias_job_or_caller_cannot_reserve_the_same_issued_invocation(tmp_path, settings):
    ledger = _ledger(tmp_path, settings)
    _reserve(ledger, settings, invocation_sha256=OTHER)
    assert ledger.cancel_before_intent(KEY, input_sha256=PIN)
    with pytest.raises(LedgerError, match="INVOCATION_ALREADY_RESERVED"):
        _reserve(ledger, settings, replace(KEY, job="alias", caller="another", carrier="alternate"),
                 invocation_sha256=OTHER)
    assert _reserve(ledger, settings, invocation_sha256=OTHER)["state"] == "released"


@pytest.mark.integration
def test_mixed_case_opaque_ids_are_accepted_without_normalization(tmp_path, settings):
    ledger = _ledger(tmp_path, settings)
    key = Attempt("Tenant", "Owner", "Project", "Test-Carrier", "Engagement", "Job", 1)
    settings["policy"].update(tenant=key.tenant, project=key.project, provider="Test-Provider")
    settings["price"].update(provider="Test-Provider", model="Test-Model", source="Synthetic-Fixture")
    row = _reserve(ledger, settings, key, provider="Test-Provider", model="Test-Model")
    assert row["caller"] == "Owner" and row["model"] == "Test-Model"
    assert ledger.status(key, input_sha256=PIN) == row
    assert ledger.status(replace(key, caller="owner"), input_sha256=PIN) is None
    with pytest.raises(LedgerError, match="MAPPING_MISMATCH"):
        _reserve(ledger, settings, key, provider="Test-Provider", model="test-model")


@pytest.mark.integration
@pytest.mark.parametrize(("changes", "code"), [
    ({"policy": None}, "API_DISABLED"),
    ({"pricing": None}, "API_DISABLED"),
    ({"model": "undeclared"}, "MAPPING_MISMATCH"),
    ({"deadline": NOW}, "STALE_OR_UNBOUNDED"),
    ({"deadline": NOW + 91}, "STALE_OR_UNBOUNDED"),
    ({"limits": {"input_tokens": 10, "output_tokens": 0, "cached_input_tokens": 0, "request": 1}}, "USAGE_LIMIT"),
])
def test_unpriced_disabled_or_unbounded_attempt_rejected(tmp_path, settings, changes, code):
    ledger = _ledger(tmp_path, settings)
    with pytest.raises(LedgerError, match=code):
        _reserve(ledger, settings, **changes)
    assert ledger.status(KEY, input_sha256=PIN) is None


@pytest.mark.integration
def test_disabled_and_stale_snapshots_never_hold_budget(tmp_path, settings):
    ledger = _ledger(tmp_path, settings)
    with pytest.raises(LedgerError, match="API_DISABLED"):
        _reserve(ledger, settings, policy=BudgetPolicy.from_dict(settings["policy"] | {"enabled": False}))
    with pytest.raises(LedgerError, match="STALE_OR_UNBOUNDED"):
        _reserve(ledger, settings, pricing=Pricing.from_dict(settings["price"] | {"expires_at": NOW}))
    with pytest.raises(LedgerError, match="STALE_OR_UNBOUNDED"):
        _reserve(ledger, settings, pricing=Pricing.from_dict(settings["price"] | {"effective_at": NOW + 1}))
    with pytest.raises(LedgerError, match="STALE_OR_UNBOUNDED"):
        _reserve(ledger, settings, pricing=Pricing.from_dict(settings["price"] | {"expires_at": NOW + 1}))


@pytest.mark.integration
@pytest.mark.parametrize(("cap", "code"), [
    ("max_job_micros", "JOB_CAP"),
    ("max_engagement_micros", "ENGAGEMENT_CAP"),
    ("max_day_micros", "DAY_CAP"),
])
def test_cost_cap_accepts_exact_boundary_and_rejects_excess(tmp_path, settings, cap, code):
    settings["policy"][cap] = 92
    with pytest.raises(LedgerError, match=code):
        _reserve(_ledger(tmp_path, settings), settings)
    settings["policy"][cap] = 93
    assert _reserve(_ledger(tmp_path, settings), settings)["reserved_micros"] == 93


@pytest.mark.integration
@pytest.mark.parametrize(("updates", "code"), [
    ({"max_slots": 1}, "SLOT_CAP"),
    ({"max_day_micros": 100}, "DAY_CAP"),
    ({"max_engagement_micros": 100}, "ENGAGEMENT_CAP"),
])
def test_competing_connections_share_project_caps(tmp_path, settings, updates, code):
    settings["policy"].update(updates)
    ledger = _ledger(tmp_path, settings)
    ready = Barrier(2)

    def try_reserve(key):
        ready.wait(timeout=5)
        try:
            return _reserve(ledger, settings, key)["state"]
        except LedgerError as error:
            return error.code

    keys = [KEY, replace(KEY, caller="another", carrier="alternate", job="different")]
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(try_reserve, keys)) == [code, "reserved"]


@pytest.mark.integration
def test_cancellation_and_dispatch_intent_cannot_both_win(tmp_path, settings):
    ledger = _ledger(tmp_path, settings)
    _reserve(ledger, settings)
    ready = Barrier(2)

    def claim_or_cancel(claim):
        ready.wait(timeout=5)
        if claim:
            return _intent(ledger)
        return ledger.cancel_before_intent(KEY, input_sha256=PIN)

    with ThreadPoolExecutor(max_workers=2) as pool:
        claimed, released = pool.map(claim_or_cancel, (True, False))
    assert claimed != released
    expected = "pending" if claimed else "released"
    assert ledger.status(KEY, input_sha256=PIN)["state"] == expected


@pytest.mark.integration
def test_lease_cannot_be_committed_after_authorization_crosses_its_deadline(tmp_path, settings):
    ledger = _ledger(tmp_path, settings)
    _reserve(ledger, settings)

    def boundary(_reservation):
        settings["now"][0] += 30
        return True

    with pytest.raises(LedgerError, match="STALE_RESERVATION"):
        _intent(ledger, authorize=boundary)
    assert ledger.cancel_before_intent(KEY, input_sha256=PIN)


@pytest.mark.integration
@pytest.mark.parametrize(("kind", "code", "units"), [
    ("credit-exhausted", "CREDIT_EXHAUSTED", None),
    ("rate-limited", "PROVIDER_BACKOFF", None),
    ("progress", "BUDGET_BREACH", {"input_tokens": 40, "output_tokens": 0,
                                 "cached_input_tokens": 0, "request": 1}),
])
def test_dispatch_cutoff_rechecks_project_state_after_intent(tmp_path, settings, kind, code, units):
    """An existing intent cannot outlive its cutoff or a new account-wide hold."""
    root = Ledger(tmp_path / "ledger", clock=lambda: settings["now"][0])
    with pytest.raises(LedgerError, match="PENDING_INTENT_REQUIRED"):
        root.dispatch_cutoff(KEY, input_sha256=PIN)
    _reserve(root, settings)
    assert _intent(root)
    assert root.dispatch_cutoff(KEY, input_sha256=PIN) == NOW + 30
    other = replace(KEY, job="other")
    competing = _ledger(tmp_path, settings)
    _reserve(competing, settings, other)
    assert _intent(competing, other)
    _observe(competing, 1, kind, other, units=units)
    with pytest.raises(LedgerError, match=code):
        root.dispatch_cutoff(KEY, input_sha256=PIN)
    assert not _intent(root)
    assert not root.cancel_before_intent(KEY, input_sha256=PIN)
    settings["now"][0] += 30
    with pytest.raises(LedgerError, match="STALE_INTENT"):
        root.dispatch_cutoff(KEY, input_sha256=PIN)


@pytest.mark.integration
def test_actuals_cumulative_replay_and_distinct_billing(tmp_path, settings):
    ledger = _ledger(tmp_path, settings)
    _reserve(ledger, settings)
    assert _intent(ledger)
    partial = _observe(ledger, 1, "progress", units=_small())
    assert partial["estimated_micros"] == 33 and partial["charged_for_admission_micros"] == 93
    assert _observe(ledger, 1, "progress", units=_small()) == partial
    with pytest.raises(LedgerError, match="OBSERVATION_CONFLICT"):
        _observe(ledger, 1, "progress", units=_small() | {"input_tokens": 8})
    with pytest.raises(LedgerError, match="NON_MONOTONIC_USAGE"):
        _observe(ledger, 2, "progress", units=_small() | {"input_tokens": 1})
    with pytest.raises(LedgerError, match="INVALID_USAGE_UNITS"):
        _observe(ledger, 2, "final", units={"input_tokens": 5, "output_tokens": 5})
    with pytest.raises(LedgerError, match="USAGE_ALREADY_OBSERVED"):
        _observe(ledger, 2, "no-effect")
    final_usage = _small() | {"input_tokens": 5}
    final = _observe(ledger, 2, "final", units=final_usage)
    assert final["usage"]["input_tokens"] == 5
    assert final["state"] == "settled" and final["billed_micros"] is None
    assert final["charged_for_admission_micros"] == 37
    billed = _observe(ledger, 3, "billing", units=final_usage, billed=39)
    assert billed["estimated_micros"] == 37 and billed["billed_micros"] == 39
    with pytest.raises(LedgerError, match="NON_MONOTONIC_USAGE"):
        _observe(ledger, 4, "billing", units=final_usage, billed=38)
    assert billed == _ledger(tmp_path, settings).status(KEY, input_sha256=PIN)


@pytest.mark.integration
def test_overrun_preserves_every_unit_and_freezes_new_effects(tmp_path, settings):
    """Preserve the overrun even after an authorized account reconciliation."""
    ledger = Ledger(tmp_path / "ledger", clock=lambda: settings["now"][0])
    _reserve(ledger, settings)
    assert _intent(ledger)
    overflow = _small() | {"input_tokens": 100}
    partial = ledger.observe(KEY, input_sha256=PIN, observation={
        "schema_version": "jai-carrier-usage-observation/1", "sequence": 1,
        "id": f"{KEY.job}-{KEY.attempt}-1", "kind": "progress", "usage": overflow,
        "billed_micros": None, "evidence_sha256": OTHER,
    })
    assert partial["usage"]["input_tokens"] == 100
    assert partial["estimated_micros"] == 417 and partial["breach"]
    with pytest.raises(LedgerError, match="BUDGET_BREACH"):
        _reserve(ledger, settings, replace(KEY, job="next"))
    account = {"tenant": "tenant", "provider": "test-provider", "project": "project",
               "evidence_sha256": "c" * 64}
    with pytest.raises(LedgerError, match="RECONCILIATION_DENIED"):
        ledger.reconcile_account(**account, authorize=lambda reason, evidence: True)
    settled = _observe(ledger, 2, "final", units=overflow, billed=450)
    assert settled["billed_micros"] == settled["charged_for_admission_micros"] == 450
    with pytest.raises(LedgerError, match="RECONCILIATION_DENIED"):
        ledger.reconcile_account(**account, authorize=lambda reason, evidence: False)
    assert ledger.reconcile_account(**account, authorize=lambda reason, evidence: reason == "BUDGET_BREACH")
    assert not ledger.reconcile_account(**account, authorize=lambda reason, evidence: False)
    with pytest.raises(LedgerError, match="DAY_CAP"):
        _reserve(ledger, settings, replace(KEY, engagement="new", job="next"))
    assert ledger.status(KEY, input_sha256=PIN)["breach"]


@pytest.mark.integration
def test_rollover_retains_unresolved_holds_and_never_uses_old_reservation(tmp_path, settings):
    settings["now"][0] = 86_390
    settings["policy"]["max_day_micros"] = 100
    ledger = _ledger(tmp_path, settings)
    reserved = _reserve(ledger, settings)
    assert reserved["utc_day"] == 0
    assert _intent(ledger, lease_until=86_401)
    assert ledger.status(KEY, input_sha256=PIN)["intent_expires_at"] == 86_400
    settings["now"][0] = 86_401
    with pytest.raises(LedgerError, match="DAY_CAP"):
        _reserve(ledger, settings, replace(KEY, engagement="new", job="next"))
    assert ledger.status(KEY, input_sha256=PIN)["next_action"] == "reconcile"
    assert _observe(ledger, 1, "final", units=_small())["utc_day"] == 0
    other = replace(KEY, engagement="new", job="next")
    assert _reserve(ledger, settings, other)["utc_day"] == 1
    settings["now"][0] = 172_800
    with pytest.raises(LedgerError, match="STALE_RESERVATION"):
        _intent(ledger, other)
    assert ledger.status(other, input_sha256=PIN)["next_action"] == "cancel-before-intent"
    assert ledger.cancel_before_intent(other, input_sha256=PIN)


@pytest.mark.integration
def test_late_billing_uses_original_day_and_price(tmp_path, settings):
    settings["now"][0] = 86_390
    settings["policy"]["max_day_micros"] = 200
    ledger = _ledger(tmp_path, settings)
    _reserve(ledger, settings)
    assert _intent(ledger)
    _observe(ledger, 1, "final", units=settings["limits"])
    pending = replace(KEY, job="pending")
    _reserve(ledger, settings, pending)
    assert _intent(ledger, pending)
    settings["now"][0] = 86_401
    new_price = settings["price"] | {
        "rates_micros_per_million": settings["price"]["rates_micros_per_million"] | {"output_tokens": 6_000_000},
    }
    new = replace(KEY, caller="other", engagement="next", job="new-day")
    assert _reserve(ledger, settings, new, pricing=Pricing.from_dict(new_price))["reserved_micros"] == 103
    original = _observe(ledger, 1, "final", key=pending, units=_small())
    assert original["estimated_micros"] == 33 and original["utc_day"] == 0
    billed = _observe(ledger, 2, "billing", key=pending, units=_small(), billed=80)
    assert not billed["breach"] and billed["estimated_micros"] == 33
    assert _intent(ledger, new)


@pytest.mark.integration
def test_known_late_bill_records_actual_when_released_funds_were_reused(tmp_path, settings):
    settings["policy"]["max_day_micros"] = 200
    ledger = _ledger(tmp_path, settings)
    _reserve(ledger, settings)
    assert _intent(ledger)
    _observe(ledger, 1, "final", units=_small())
    second = replace(KEY, job="second")
    _reserve(ledger, settings, second)
    assert _intent(ledger, second)
    _observe(ledger, 1, "final", key=second, units=_small())
    _reserve(ledger, settings, replace(KEY, job="third"))
    billed = _observe(ledger, 2, "billing", units=_small(), billed=80)
    assert billed["breach"] and billed["billed_micros"] == 80
    with pytest.raises(LedgerError, match="BUDGET_BREACH"):
        _intent(ledger, replace(KEY, job="third"))


@pytest.mark.integration
@pytest.mark.parametrize("reason", ["rate-limited", "unavailable", "credit-exhausted"])
def test_provider_stop_has_no_auto_retry_or_recharge(tmp_path, settings, reason):
    ledger = _ledger(tmp_path, settings)
    _reserve(ledger, settings)
    assert _intent(ledger)
    assert _observe(ledger, 1, reason)["state"] == "pending"
    retry = replace(KEY, attempt=2)
    code = "CREDIT_EXHAUSTED" if reason == "credit-exhausted" else "PROVIDER_BACKOFF"
    with pytest.raises(LedgerError, match=code):
        _reserve(ledger, settings, retry)
    settings["now"][0] += 5
    if reason == "credit-exhausted":
        with pytest.raises(LedgerError, match="CREDIT_EXHAUSTED"):
            _reserve(ledger, settings, retry)
    else:
        with pytest.raises(LedgerError, match="RETRY_NOT_PROVEN_SAFE"):
            _reserve(ledger, settings, retry)
    assert _observe(ledger, 2, "no-effect")["state"] == "released"
    if reason == "credit-exhausted":
        assert ledger.reconcile_account(tenant="tenant", provider="test-provider", project="project",
                                        evidence_sha256=OTHER, authorize=lambda reason, evidence: True)
    with pytest.raises(LedgerError, match="RETRY_BACKOFF"):
        _reserve(ledger, settings, retry)
    settings["now"][0] += 5
    assert _reserve(ledger, settings, retry)["attempt"] == 2
    assert not _intent(ledger)
    with pytest.raises(LedgerError, match="ATTEMPT_CAP"):
        _reserve(ledger, settings, replace(KEY, attempt=3))


@pytest.mark.integration
def test_credit_exhaustion_can_include_partial_usage_without_releasing_it(tmp_path, settings):
    ledger = _ledger(tmp_path, settings)
    _reserve(ledger, settings)
    assert _intent(ledger)
    partial = _observe(ledger, 1, "credit-exhausted", units=_small())
    assert partial["estimated_micros"] == 33 and partial["charged_for_admission_micros"] == 93
    with pytest.raises(LedgerError, match="USAGE_ALREADY_OBSERVED"):
        _observe(ledger, 2, "no-effect")
    settled = _observe(ledger, 2, "final", units=_small())
    assert settled["state"] == "settled" and settled["estimated_micros"] == 33
    with pytest.raises(LedgerError, match="CREDIT_EXHAUSTED"):
        _reserve(ledger, settings, replace(KEY, job="different"))


class _BeforeCommitCrash(Ledger):
    """Raise after the write body while SQLite can still roll back the transaction."""

    crash = False

    @contextmanager
    def _transaction(self, *, write):
        with super()._transaction(write=write) as db:
            yield db
            if self.crash and write:
                raise RuntimeError("simulated crash before commit")


def _crash_during_intent(root, committed):
    ledger = Ledger(root, clock=lambda: NOW)
    if committed:
        assert _intent(ledger)
    else:
        _intent(ledger, authorize=lambda row: os._exit(22))
    os._exit(23)


@pytest.mark.integration
def test_crash_and_restart_preserve_pending_intent_and_usage(tmp_path, settings):
    root = tmp_path / "ledger"
    ledger = _BeforeCommitCrash(root, clock=lambda: settings["now"][0])
    _reserve(ledger, settings)
    context = multiprocessing.get_context("fork")
    for committed, exit_code, state in ((False, 22, "reserved"), (True, 23, "pending")):
        process = context.Process(target=_crash_during_intent, args=(root, committed))
        process.start()
        process.join(timeout=5)
        if process.is_alive():
            process.terminate()
            process.join()
        assert process.exitcode == exit_code
        assert _ledger(tmp_path, settings).status(KEY, input_sha256=PIN)["state"] == state
    settings["now"][0] += 31
    assert not ledger.cancel_before_intent(KEY, input_sha256=PIN)
    assert not _intent(ledger)
    unknown = _observe(ledger, 1, "unknown")
    assert unknown["charged_for_admission_micros"] == 93 and unknown["next_action"] == "reconcile"
    ledger.crash = True
    with pytest.raises(RuntimeError, match="before commit"):
        _observe(ledger, 2, "final", units=_small())
    reopened = _ledger(tmp_path, settings)
    assert reopened.status(KEY, input_sha256=PIN)["sequence"] == 1
    settled = _observe(reopened, 2, "final", units=_small())
    assert _observe(_ledger(tmp_path, settings), 2, "final", units=_small()) == settled


@pytest.mark.integration
def test_local_sqlite_rejects_foreign_format_and_unsafe_root(tmp_path, settings):
    root = tmp_path / "unsafe"
    root.mkdir(mode=0o755)
    with pytest.raises(LedgerError, match="INVALID_LEDGER_DIRECTORY"):
        Ledger(root, clock=lambda: NOW)
    root.chmod(0o700)
    db_path = root / "carrier-budget.sqlite3"
    with sqlite3.connect(db_path) as db:
        db.execute("PRAGMA user_version=9")
    db_path.chmod(0o600)
    with pytest.raises(LedgerError, match="INCOMPATIBLE_LEDGER"):
        Ledger(root, clock=lambda: NOW)
