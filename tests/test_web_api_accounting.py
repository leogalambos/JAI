# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Verify optional metered API reservations over the governed job contract."""

from pathlib import Path
import sys
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".ai/setup/web"))
from carrier.api_accounting import ApiAccounting
from carrier.budget import BudgetPolicy, Pricing
from carrier.contracts import CarrierError, document_digest, job_handle
from carrier.ledger import Attempt, Ledger
from carrier.native_jobs import NativeJobs
from daemon.store import LocalState
from test_web_native_jobs import _binding, _document, NOW
from test_web_assurance import _scenario


@pytest.fixture(params=[("openai-api", "openai-responses-api"), ("anthropic-api", "anthropic-messages-api")])
def metered(tmp_path, request):
    provider, carrier = request.param
    now = [NOW]
    ledger = Ledger(tmp_path / "ledger", clock=lambda: now[0])
    policy = BudgetPolicy.from_dict({
        "schema_version": "jai-carrier-budget-policy/1", "enabled": True,
        "tenant": "tenant-a", "project": "authorized-api-project", "provider": provider, "currency": "USD",
        "expires_at": NOW + 100, "max_job_micros": 100, "max_engagement_micros": 200,
        "max_day_micros": 300, "max_slots": 1, "max_tokens": 60, "max_seconds": 50,
        "max_attempts": 2, "backoff_seconds": 2,
    })
    price = Pricing.from_dict({
        "schema_version": "jai-carrier-pricing/1", "provider": provider, "model": "fixture-model",
        "workload": "standard", "currency": "USD", "source": "local-test-quote", "source_sha256": "a" * 64,
        "effective_at": NOW, "expires_at": NOW + 100,
        "rates_micros_per_million": {"input_tokens": 1_000_000, "output_tokens": 2_000_000, "request": 1_000_000},
    })
    account = ApiAccounting(ledger, policy, (price,))
    context = SimpleNamespace(project_id="authorized-api-project", max_requests=3,
                              max_input_tokens=10, max_output_tokens=5)
    jobs = NativeJobs(LocalState(tmp_path / "state", governed_jobs=True), max_concurrent=1, clock=lambda: now[0])
    launch = _document(jobs.reserve(_binding(), expires_at=NOW + 20))
    launch.update(carrier=carrier, model=launch["model"] | {"provider": provider})
    launch["budget"] = account.launch_budget(launch["model"], context)
    key = Attempt("tenant-a", "owner", context.project_id, launch["carrier"], "engagement", "job-a", 1)
    return account, ledger, context, launch, key, jobs, now


def _status(ledger, key, launch):
    return ledger.status(key, input_sha256=document_digest("launch", launch))


def _observation(launch, *, sequence=1, final=True, usage=None):
    return {
        "schema_version": "jai-web-carrier-observation/1", "handle": job_handle(launch),
        "launch_sha256": document_digest("launch", launch), "provenance": "provider-observed",
        "id": str(sequence) * 64, "sequence": sequence,
        "outcome": "completed" if final else "unresolved", "failure": None if final else "unknown",
        "usage": usage, "billed_micros": None, "evidence_sha256": "e" * 64,
        "usage_final": final and usage is not None,
    }


def test_metered_quote_and_intent_remain_bound_to_exact_ceiling(metered):
    """A changed price pin or reduced token ceiling must never create a cheaper hold."""
    account, ledger, context, launch, key, _, now = metered
    request, _ = _scenario("B1", "jai_dispatch", carrier="api")
    budget = ApiAccounting.launch_budget(account, launch["model"], context)
    assert budget == launch["budget"]
    expected = ApiAccounting.proof(account, request, launch, context, prospective=True)
    assert expected["estimated_cost_micros"] == 23
    assert expected["reservation"] == key.sha256
    assert _status(ledger, key, launch) is None
    for changed in ({"pricing_sha256": "f" * 64}, {"policy_sha256": "f" * 64},
                    {"limits": budget["limits"] | {"input_tokens": 1}},
                    {"limits": budget["limits"] | {"request": 1}}):
        wrong = launch | {"budget": budget | changed}
        with pytest.raises(CarrierError, match="API_BUDGET_MISMATCH"):
            account.proof(request, wrong, context, prospective=True)
        with pytest.raises(CarrierError, match="API_BUDGET_MISMATCH"):
            account.reserve(wrong, context, lambda row: None)
        assert _status(ledger, key, wrong) is None
    changed_context = SimpleNamespace(**(vars(context) | {"max_requests": 4}))
    with pytest.raises(CarrierError, match="API_BUDGET_MISMATCH"):
        account.reserve(launch, changed_context, lambda row: None)
    with pytest.raises(CarrierError, match="API_BUDGET_MISMATCH"):
        account.reserve(launch, SimpleNamespace(project_id=context.project_id), lambda row: None)
    assert _status(ledger, key, launch) is None
    ApiAccounting.reserve(account, launch, context, lambda row: None)
    assert ApiAccounting.proof(account, request, launch, context) == expected
    assert ApiAccounting.claim(account, launch, context, lambda row: None, lease_until=NOW + 5) == NOW + 5
    assert ApiAccounting.current(account, launch, context) == NOW + 5
    now[0] += 5
    with pytest.raises(CarrierError, match="STALE_INTENT"):
        account.current(launch, context)


def test_metered_api_reservation_and_exact_observed_usage(metered):
    """Reserve each provider's exact launch once and settle cumulative usage once."""
    account, ledger, context, launch, key, jobs, _ = metered
    assert jobs.bind_launch(_binding(), launch).launch == launch
    assert launch["budget"]["limits"] == {"input_tokens": 10, "output_tokens": 5, "request": 3}
    ApiAccounting.reserve(account, launch, context, lambda row: None)
    held = ledger.status(key, input_sha256=document_digest("launch", launch))
    assert held["reserved_micros"] == 23 and held["state"] == "reserved"
    assert account.claim(launch, context, lambda row: None, lease_until=NOW + 20) == NOW + 20
    with pytest.raises(CarrierError, match="RECONCILIATION_REQUIRED"):
        account.claim(launch, context, lambda row: None, lease_until=NOW + 20)
    account.observe(launch, context, _observation(launch, final=False))
    assert _status(ledger, key, launch)["state"] == "pending"
    usage = {"input_tokens": 8, "output_tokens": 3, "request": 1, "cached_input_tokens": 2}
    if launch["model"]["provider"] == "anthropic-api":
        usage.update(cache_write_tokens=1, cache_write_5m_tokens=1, cache_write_1h_tokens=0)
    final = _observation(launch, sequence=2, usage=usage)
    ApiAccounting.observe(account, launch, context, final)
    assert _status(ledger, key, launch)["estimated_micros"] == 15
    account.observe(launch, context, final)
    result = _status(ledger, key, launch)
    assert result["state"] == "settled" and result["estimated_micros"] == 15
    assert result["billed_micros"] is None


def test_metered_binding_and_limit_denial(metered):
    account, ledger, context, launch, key, _, _ = metered
    with pytest.raises(CarrierError, match="MAPPING_MISMATCH"):
        account.reserve(launch, SimpleNamespace(**(vars(context) | {"project_id": "other"})), lambda row: None)
    with pytest.raises(CarrierError, match="ATTEMPT_LIMIT"):
        account.reserve(launch | {"attempt": 3}, context, lambda row: None)
    oversized = SimpleNamespace(**(vars(context) | {"max_input_tokens": 60, "max_output_tokens": 15}))
    with pytest.raises(CarrierError, match="USAGE_LIMIT"):
        account.reserve(launch | {"budget": account.launch_budget(launch["model"], oversized)},
                        oversized, lambda row: None)
    assert _status(ledger, key, launch) is None


def test_local_api_mode_pins_same_durable_job_contract(metered):
    _, _, _, launch, _, jobs, now = metered
    launch["budget"] = {"mode": "api-local", "allowance_sha256": "b" * 64}
    assert jobs.bind_launch(_binding(), launch).launch == launch
    now[0] += 20
    assert jobs.fence(_binding()).envelope["reconcile_required"]


def test_known_rejected_api_dispatch_keeps_provider_hold_and_counts_local_requests(metered):
    account, ledger, context, launch, key, _, _ = metered
    account.reserve(launch, context, lambda row: None)
    account.claim(launch, context, lambda row: None, lease_until=NOW + 20)
    proof = {"handle": job_handle(launch), "launch_sha256": document_digest("launch", launch),
             "evidence_sha256": "a" * 64, "request_count": 2, "provider_failure": "credit-exhausted", "sequence": 3}
    with pytest.raises(CarrierError, match="OBSERVATION_MISMATCH"):
        account.observe(launch, context, None, no_dispatch=proof | {"handle": "b" * 64})
    assert _status(ledger, key, launch)["state"] == "pending"
    account.observe(launch, context, None, no_dispatch=proof)
    account.observe(launch, context, None, no_dispatch=proof)
    saved = _status(ledger, key, launch)
    assert saved["state"] == "settled" and saved["estimated_micros"] == 2
    assert saved["billed_micros"] is None
    another = launch | {"job": "another", "invocation_sha256": "b" * 64}
    with pytest.raises(CarrierError, match="CREDIT_EXHAUSTED"):
        account.reserve(another, context, lambda row: None)


def test_missing_metered_reservation_cannot_hide_observed_effect(metered):
    account, _, context, launch, _, _, _ = metered
    with pytest.raises(CarrierError, match="API_RESERVATION_REQUIRED"):
        account.observe(launch, context, _observation(launch, usage={"input_tokens": 1, "output_tokens": 1, "request": 1}))


def test_terminal_failed_continuation_settles_usage_and_holds_account(metered):
    account, ledger, context, launch, key, _, _ = metered
    account.reserve(launch, context, lambda row: None)
    account.claim(launch, context, lambda row: None, lease_until=NOW + 20)
    observation = _observation(launch, usage={"input_tokens": 8, "output_tokens": 3, "request": 3}) | {
        "outcome": "failed", "failure": "credit-exhausted"}
    account.observe(launch, context, observation)
    account.observe(launch, context, observation)
    saved = _status(ledger, key, launch)
    assert saved["state"] == "settled" and saved["estimated_micros"] == 17
    with pytest.raises(CarrierError, match="CREDIT_EXHAUSTED"):
        account.reserve(launch | {"job": "another", "invocation_sha256": "b" * 64}, context, lambda row: None)
