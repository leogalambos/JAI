# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Verify carrier's offline carrier boundary with the real assurance, canonical inventory and ledger."""

from copy import deepcopy
from hashlib import sha256
from inspect import signature
import json
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".ai/setup/web"))
sys.path.insert(0, str(ROOT / ".ai/runtime/tools"))

from assurance.profiles import PROFILE_REQUIREMENTS
from carrier.budget import BudgetPolicy, LedgerError, Pricing
from carrier.contracts import Carrier, CarrierError, authorize, document_digest, job_handle, native_model_snapshot, protocol_pins, validate
from carrier.ledger import Ledger
from carrier.service import IssuedLaunch, LocalCarrierService
from carrier.synthetic import SyntheticCarrier
from inventory import compile_inventory
import ir
import model_router
from test_web_assurance import NOW, _scenario, _sha


_WORKER = b"Isolated synthetic worker input. Ambient conversation and mock secret are excluded."
_LIMITS = {"input_tokens": 7, "output_tokens": 10, "cached_input_tokens": 3, "request": 1}
_ACTUAL = {"input_tokens": 3, "output_tokens": 5, "cached_input_tokens": 2, "request": 1}


def test_carrier_registry_bootstraps_native_runtime_from_web_entry_path():
    script = (f"import sys; sys.path.insert(0, {str(ROOT / '.ai/setup/web')!r}); "
              "from carrier.registry import CARRIERS; print(','.join(sorted(CARRIERS)))")
    result = subprocess.run([sys.executable, '-I', '-c', script], capture_output=True, check=True, text=True)
    assert result.stdout.strip() == 'anthropic-api,claude,codex,openai-api'


@pytest.fixture(scope="module")
def inventory():
    return compile_inventory(ROOT)


class Fixture:
    """Supply deterministic, isolated inputs to the carrier integration tests."""

    def __init__(self, path, inventory):
        self.now = NOW
        self.inventory = inventory
        self.model = {
            "provider": "future-provider", "model": "fixture-standard", "workload": "standard",
            "registry_sha256": _sha("fixture-registry"), "mapping_sha256": _sha("fixture-primary-mapping"),
        }
        self.capabilities = {
            "schema_version": "jai-web-carrier-capabilities/1", "carrier": "fixture-carrier",
            "kind": "api", "provenance": "synthetic",
            "supports": ["isolated-context", "readonly-review", "reconcile", "capture"],
            "models": [self.model], "tools": [{"id": "read-reference", "access": "read"}],
        }
        self.policy = BudgetPolicy.from_dict({
            "schema_version": "jai-carrier-budget-policy/1", "enabled": True,
            "tenant": "test-tenant", "project": "test-project", "provider": self.model["provider"],
            "currency": "USD", "expires_at": NOW + 100, "max_job_micros": 40,
            "max_engagement_micros": 80, "max_day_micros": 100, "max_slots": 2,
            "max_tokens": 80, "max_seconds": 50, "max_attempts": 2, "backoff_seconds": 4,
        })
        self.pricing = Pricing.from_dict({
            "schema_version": "jai-carrier-pricing/1", "source": "synthetic-pricing-not-current",
            "source_sha256": _sha("fixture-price-source"),
            **{name: self.model[name] for name in ("provider", "model", "workload")},
            "effective_at": NOW - 1, "expires_at": NOW + 100, "currency": "USD",
            "rates_micros_per_million": {unit: 1_000_000 for unit in _LIMITS},
        })
        self.job = {
            "schema_version": "jai-web-carrier-launch/1",
            "tenant": "test-tenant", "caller": "test-actor", "project": "test-project",
            "engagement": "test-engagement", "object": "test-object", "revision": _sha("snapshot"),
            "carrier": "fixture-carrier", "job": "fixture-job", "attempt": 1,
            "assignment": self.ref("Author assignment"), "work_context": self.ref("Author work context"),
            "invocation_sha256": _sha("synthetic-invocation"),
            "context_sha256": sha256(_WORKER).hexdigest(),
            "protocol": protocol_pins(inventory), "responsibility": "author",
            "permissions": {"workspace": "assigned-workspace", "tools": self.capabilities["tools"]},
            "deadline": NOW + 40, "model": self.model,
            "budget": {"mode": "metered-api", "policy_sha256": self.policy.sha256,
                       "pricing_sha256": self.pricing.sha256, "limits": dict(_LIMITS)},
        }
        self.path = path
        self.ledger = Ledger(path, clock=self.clock)
        self.carrier = SyntheticCarrier(self.capabilities, clock=self.clock)
        self.context_edit = lambda context: None
        self.issue_edit = lambda digest: digest

    @staticmethod
    def ref(label):
        """Construct only a synthetic governed-delivery reference, with a separate native engagement ID."""
        return {"engagement": "native fixture engagement", "scope": "synthetic use scope",
                "logical_id": label, "version_id": _sha(label)}

    def clock(self):
        """Return the test-controlled evaluation timestamp."""
        return self.now

    def request(self, operation="jai_dispatch", *, profile="B1", launch=None, kind="api"):
        """Create a assurance request for the supplied operation and exact launch envelope."""
        request, _ = _scenario(profile, operation, kind)
        request.update(opt_in=True, payload_sha256=document_digest("launch", launch or self.job))
        return request

    def resolve(self, request):
        """Provide illustrative assurance facts, whose witness rows model qualified test inputs only."""
        _, context = _scenario(request["profile"], request["operation"], request["carrier"])
        context["scope"].update(
            source=self.inventory["package"]["source_sha256"],
            carrier=document_digest("capabilities", self.capabilities),
            policy=self.inventory["sources"][".ai/runtime/policy.json"]["sha256"],
        )
        for row in context["evidence"]:
            row.update(scope=dict(context["scope"]), expires_at=NOW + 100)
        context["policy"]["digest"] = context["scope"]["policy"]
        context["carrier"]["assignment"] = self.job["assignment"]["version_id"]
        context["api_enabled"] = True
        self.context_edit(context)
        return IssuedLaunch(self.issue_edit(document_digest("launch", self.job)), context)

    def service(self, **overrides):
        """Reconnect to the simulation using the given ledger or policy overrides."""
        options = dict(inventory=self.inventory, ledger=self.ledger, carrier=self.carrier,
                       resolve=self.resolve, clock=self.clock, policy=self.policy, pricing=self.pricing)
        return LocalCarrierService(**(options | overrides))


@pytest.fixture
def fixture(tmp_path, inventory):
    return Fixture(tmp_path / "ledger", inventory)


def test_native_schema_pins_and_snapshot_reuse(fixture, monkeypatch, tmp_path):
    native = fixture.inventory["resources"][".ai/runtime/protocol/governed-delivery/v1/common.schema.json"]
    schema = json.loads(native["content"])
    assert protocol_pins(fixture.inventory)["common_schema_sha256"] == native["sha256"]
    source = model_router.load(ROOT / ".ai/runtime/models/model-registry.json")
    override = tmp_path / "override.json"
    override.write_text(json.dumps({"providers": {"codex": {"classes": {"standard": {
        "model_selector": "should-not-use-ambient-override",
    }}}}}))
    monkeypatch.setenv("AI_HOUSE_MODEL_CONFIG", str(override))
    mapping = native_model_snapshot(source, "codex", "standard", resolve_snapshot=model_router.resolve_snapshot)
    expected, details = model_router.resolve_snapshot(source, "codex", "standard")
    assert mapping == {"provider": "codex", "workload": "standard", "model": expected,
                       "registry_sha256": sha256(ir.encode(source)).hexdigest(),
                       "mapping_sha256": sha256(ir.encode(details)).hexdigest()}
    with pytest.raises(CarrierError, match="UNSUPPORTED_MODEL"):
        native_model_snapshot(source, "unmapped-provider", "standard", resolve_snapshot=model_router.resolve_snapshot)
    inherited = model_router.merge(source, {"providers": {"codex": {"classes": {"standard": {
        "model_selector": "inherit",
    }}}}})
    with pytest.raises(CarrierError, match="UNSUPPORTED_MODEL"):
        native_model_snapshot(inherited, "codex", "standard", resolve_snapshot=model_router.resolve_snapshot)
    with pytest.raises(CarrierError, match="MISSING_NATIVE_CONTRACT"):
        protocol_pins({"records": {}})
    for responsibility in schema["$defs"]["responsibility"]["enum"]:
        validate("launch", fixture.job | {"responsibility": responsibility,
                                         "permissions": {"workspace": "read-only", "tools": []}})


@pytest.mark.parametrize("changes", [
    {"schema_version": "jai-web-carrier-launch/2"}, {"attempt": 1.0}, {"attempt": True},
    {"context_sha256": "A" * 64}, {"context_sha256": "a" * 64 + "\n"},
    {"provider_token": "must-not-echo"}, {"project": "invalid namespace"},
])
def test_carrier_document_rejects_bad_schema_version_identity_and_digest(fixture, changes):
    with pytest.raises(CarrierError, match="^INVALID_CARRIER_DOCUMENT$"):
        document_digest("launch", fixture.job | changes)
    with pytest.raises(CarrierError):
        job_handle(fixture.job | changes)


@pytest.mark.parametrize("profile", ["A", "B-read", "B0", "C"])
def test_assurance_profiles_below_b1_have_no_dispatch(fixture, profile):
    service = fixture.service()
    with pytest.raises(CarrierError, match="PROFILE_CEILING"):
        service.launch(fixture.request(profile=profile), fixture.job, isolated_context=_WORKER)
    assert fixture.carrier.launch_count == 0


@pytest.mark.parametrize("edit,code", [
    (lambda c: c.update(evidence=[]), "MISSING_SCOPE_MATCHED_EVIDENCE"),
    (lambda c: [row.update(expires_at=NOW) for row in c["evidence"]], "STALE_EVIDENCE"),
    (lambda c: [row["scope"].update(workspace="another-workspace") for row in c["evidence"]],
     "MISSING_SCOPE_MATCHED_EVIDENCE"),
    (lambda c: [row.update(evidence_class="LOCAL_VERIFIED") for row in c["evidence"]], "UNQUALIFIED_EVIDENCE"),
    (lambda c: c["actor"].update(scopes=[]), "OPERATION_NOT_AUTHORIZED"),
    (lambda c: c["actor"].update(subject="other-caller"), "ISSUED_SCOPE_MISMATCH"),
    (lambda c: c["actor"].update(kind="reviewer"), "REVIEWER_WRITE_DENIED"),
    (lambda c: c["carrier"].update(assignment="0" * 64), "ISSUED_SCOPE_MISMATCH"),
    (lambda c: c.update(native_request_sha256="0" * 64), "AUTHORITY_HANDOFF_REQUIRED"),
    (lambda c: c.update(api_enabled=False), "API_DISABLED"),
    (lambda c: c["policy"].update(allowed=False), "NATIVE_POLICY_DENIED"),
])
def test_assurance_proof_permission_and_authority_denials_have_no_effect(fixture, edit, code):
    fixture.context_edit = edit
    request = fixture.request()
    with pytest.raises(CarrierError, match=code):
        fixture.service().launch(request, fixture.job, isolated_context=_WORKER)
    assert fixture.carrier.launch_count == 0


def test_false_opt_in_and_design_preview_cannot_dispatch(fixture):
    service = fixture.service()
    request = fixture.request()
    with pytest.raises(CarrierError, match="EXPLICIT_DISPATCH_OPT_IN_REQUIRED"):
        service.launch(request | {"opt_in": False}, fixture.job, isolated_context=_WORKER)
    with pytest.raises(CarrierError, match="INVALID_CARRIER_OPERATION"):
        service.launch(request | {"mode": "design"}, fixture.job, isolated_context=_WORKER)


def test_read_only_specialists_cannot_write_or_expand_tool_scope(fixture):
    service = fixture.service()
    for role in ("reviewer", "integration_reviewer", "receiver", "measurement"):
        bad_review = fixture.job | {"responsibility": role}
        with pytest.raises(CarrierError, match="REVIEWER_WRITE_DENIED"):
            service.launch(fixture.request(), bad_review, isolated_context=_WORKER)
    fixture.job.update(responsibility="reviewer", permissions={
        "workspace": "read-only", "tools": [{"id": "write-candidate", "access": "write"}],
    })
    with pytest.raises(CarrierError, match="READ_ONLY_TOOL_REQUIRED"):
        validate("launch", fixture.job)
    fixture.job["permissions"]["tools"] = [{"id": "ungranted-read", "access": "read"}]
    with pytest.raises(CarrierError, match="UNSUPPORTED_TOOL_POLICY"):
        service.launch(fixture.request(), fixture.job, isolated_context=_WORKER)


def test_route_price_and_context_pins_cannot_fallback(fixture):
    launch_owned_model = dict(fixture.model)
    fixture.job["model"] = launch_owned_model
    service = fixture.service()
    request = fixture.request()
    with pytest.raises(CarrierError, match="CONTEXT_BINDING_MISMATCH"):
        service.launch(request, fixture.job, isolated_context=b"ambient-credential-marker")
    for field in ("provider", "model", "workload", "mapping_sha256"):
        baseline = launch_owned_model[field]
        launch_owned_model[field] = _sha(field)
        with pytest.raises(CarrierError, match="UNSUPPORTED_MODEL"):
            service.launch(fixture.request(), fixture.job, isolated_context=_WORKER)
        launch_owned_model[field] = baseline
    fixture.job["budget"]["pricing_sha256"] = "0" * 64
    with pytest.raises(CarrierError, match="BUDGET_BINDING_MISMATCH"):
        service.launch(fixture.request(), fixture.job, isolated_context=_WORKER)
    assert fixture.carrier.launch_count == 0


def test_qualified_native_projection_has_no_monetary_dependency(fixture):
    fixture.capabilities.update(kind="native")
    fixture.job["budget"] = {"mode": "native-local", "allowance_sha256": _sha("native-local-time-token-rework-state")}
    native = SyntheticCarrier(fixture.capabilities, clock=fixture.clock)
    request = fixture.request(kind="native")
    issued = fixture.resolve(request)
    context = issued.context | {"api_enabled": False, "budget": None}
    result = authorize(request, context, fixture.job, native.capabilities(), fixture.inventory,
                       issued_sha256=issued.launch_sha256, operation="jai_dispatch", now=NOW)
    assert result["requested_profile"] == "B1"
    assert set(result["effective_capabilities"]) == PROFILE_REQUIREMENTS["B1"]
    service = fixture.service(carrier=native, policy=None, pricing=None, resolve=lambda _: IssuedLaunch(
        issued.launch_sha256, context))
    with pytest.raises(CarrierError, match="NATIVE_BRIDGE_REQUIRED"):
        service.launch(request, fixture.job, isolated_context=_WORKER)
    assert native.launch_count == 0


def test_disabled_and_exhausted_budget_are_safe_before_adapter(fixture):
    service = fixture.service(policy=None, pricing=None)
    with pytest.raises(CarrierError, match="API_DISABLED"):
        service.launch(fixture.request(), fixture.job, isolated_context=_WORKER)
    fixture.job["budget"]["limits"]["input_tokens"] = 100
    with pytest.raises(LedgerError, match="USAGE_LIMIT"):
        fixture.service().launch(fixture.request(), fixture.job, isolated_context=_WORKER)
    assert fixture.carrier.launch_count == 0


def test_synthetic_effect_replay_and_detached_observations(fixture):
    """Replaying the same launch cannot duplicate work or mutate its stored observation."""
    carrier = fixture.carrier
    handle = job_handle(fixture.job)
    permit = fixture.job["deadline"]
    assert SyntheticCarrier.launch_count.fget(carrier) == 0
    assert signature(Carrier.capabilities) == signature(SyntheticCarrier.capabilities)
    assert carrier.capabilities() == fixture.capabilities
    assert signature(Carrier.status) == signature(SyntheticCarrier.status)
    assert signature(Carrier.capture) == signature(SyntheticCarrier.capture)
    assert signature(Carrier.cancel) == signature(SyntheticCarrier.cancel)
    assert signature(Carrier.reconcile) == signature(SyntheticCarrier.reconcile)
    assert signature(Carrier.launch) == signature(SyntheticCarrier.launch)
    with pytest.raises(TypeError):
        signature(Carrier.launch).bind(carrier, handle, fixture.job, _WORKER, permit)
    assert carrier.reconcile(handle) is None
    assert SyntheticCarrier.status(carrier, handle) is None
    assert SyntheticCarrier.capture(carrier, handle) is None
    first = SyntheticCarrier.launch(carrier, handle, fixture.job, _WORKER, permit_until=permit)
    assert first["outcome"] == "running" and first["sequence"] == 1
    first["outcome"] = "completed"
    replay = SyntheticCarrier.launch(carrier, handle, fixture.job, _WORKER, permit_until=permit)
    assert replay["outcome"] == "running"
    assert carrier.launch_count == 1
    partial = SyntheticCarrier.advance(carrier, handle, "running", usage=_ACTUAL)
    assert partial["sequence"] == 2
    stopped = SyntheticCarrier.cancel(carrier, handle)
    assert stopped["outcome"] == "cancelled" and stopped["sequence"] == 3
    assert stopped["usage"] == _ACTUAL and not stopped["usage_final"]
    assert SyntheticCarrier.reconcile(carrier, handle) == stopped
    assert SyntheticCarrier.cancel(carrier, handle) == stopped
    assert SyntheticCarrier.capture(carrier, handle) is None
    assert carrier.launch_count == 1


def test_positive_synthetic_round_trip_and_redacted_capture(fixture, capsys):
    service = fixture.service()
    launch = LocalCarrierService.launch(service, fixture.request(), fixture.job, isolated_context=_WORKER)
    handle = launch["handle"]
    assert handle == job_handle(fixture.job)
    assert LocalCarrierService.capabilities(service) == fixture.capabilities and fixture.carrier.launch_count == 1
    assert launch["ledger"]["reserved_micros"] == sum(_LIMITS.values())
    get_status = fixture.request("jai_job_status")
    assert LocalCarrierService.status(service, get_status, fixture.job)["observation"]["outcome"] == "running"
    assert LocalCarrierService.capture(service, get_status, fixture.job) is None
    fixture.carrier.advance(handle, "running", usage=dict(_ACTUAL, output_tokens=1))
    first = service.reconcile(get_status, fixture.job)
    assert first["ledger"]["state"] == "pending" and first["ledger"]["usage"]["output_tokens"] == 1
    fixture.carrier.advance(handle, "completed", usage=_ACTUAL, usage_final=True)
    view = LocalCarrierService.reconcile(service, get_status, fixture.job)
    assert view["ledger"]["state"] == "settled" and view["ledger"]["estimated_micros"] == sum(_ACTUAL.values())
    assert view["ledger"]["billed_micros"] is None
    assert service.reconcile(get_status, fixture.job)["ledger"]["usage"] == _ACTUAL
    capture = LocalCarrierService.capture(service, get_status, fixture.job)
    assert capture["provenance"] == "synthetic" and capture["launch_sha256"] == document_digest("launch", fixture.job)
    with pytest.raises(ValueError):
        validate_assurance_evidence(capture)
    assert _WORKER.decode() not in json.dumps((view, capture))
    assert capsys.readouterr() == ("", "")
    for entry in fixture.path.iterdir():
        assert _WORKER not in entry.read_bytes()


def validate_assurance_evidence(capture):
    """Call the actual assurance evidence schema to show synthetic capture is not qualification."""
    from assurance.contracts import validate as validate_assurance
    return validate_assurance("evidence", capture)


def test_cancel_after_partial_usage_keeps_hold_until_final_usage(fixture):
    service = fixture.service()
    launch = service.launch(fixture.request(), fixture.job, isolated_context=_WORKER)
    handle = launch["handle"]
    partial = dict(_ACTUAL, output_tokens=2)
    fixture.carrier.advance(handle, "running", usage=partial)
    cancel = LocalCarrierService.cancel(service, fixture.request("jai_cancel_job"), fixture.job)
    assert cancel["observation"]["outcome"] == "cancelled"
    assert cancel["ledger"]["condition"] == "cancel-pending" and cancel["ledger"]["usage"] == partial
    assert cancel["ledger"]["charged_for_admission_micros"] == sum(_LIMITS.values())
    fixture.carrier.advance(handle, "cancelled", usage=_ACTUAL, failure="cancelled", usage_final=True)
    observed = service.reconcile(fixture.request("jai_job_status"), fixture.job)
    assert observed["ledger"]["state"] == "settled" and observed["ledger"]["usage"] == _ACTUAL


def test_completed_without_final_usage_keeps_hold(fixture):
    service = fixture.service()
    launch = service.launch(fixture.request(), fixture.job, isolated_context=_WORKER)
    fixture.carrier.advance(launch["handle"], "completed", usage=None)
    view = service.reconcile(fixture.request("jai_job_status"), fixture.job)
    assert view["observation"]["outcome"] == "completed"
    assert view["ledger"]["state"] == "pending" and view["ledger"]["estimated_micros"] is None


def test_lost_carrier_reply_reconnects_without_duplicate_effect(fixture, monkeypatch):
    original = fixture.carrier.launch

    def lose_reply(*args, **kwargs):
        original(*args, **kwargs)
        raise TimeoutError

    with monkeypatch.context() as patch:
        patch.setattr(fixture.carrier, "launch", lose_reply)
        view = fixture.service().launch(fixture.request(), fixture.job, isolated_context=_WORKER)
    assert view["ledger"]["state"] == "pending" and view["observation"] is None
    restarted = fixture.service(ledger=Ledger(fixture.path, clock=fixture.clock))
    repeated = restarted.launch(fixture.request(), fixture.job, isolated_context=_WORKER)
    assert repeated["handle"] == view["handle"] and fixture.carrier.launch_count == 1
    fixture.carrier.advance(view["handle"], "completed", usage=_ACTUAL, usage_final=True)
    assert restarted.reconcile(fixture.request("jai_job_status"), fixture.job)["ledger"]["state"] == "settled"


def test_failed_after_intent_before_launch_never_reissues_or_refunds(fixture, monkeypatch):
    def interrupted(*args, **kwargs):
        raise SystemExit(17)

    with monkeypatch.context() as patch:
        patch.setattr(fixture.carrier, "launch", interrupted)
        with pytest.raises(SystemExit):
            fixture.service().launch(fixture.request(), fixture.job, isolated_context=_WORKER)
    fixture.now += 31
    service = fixture.service(ledger=Ledger(fixture.path, clock=fixture.clock))
    view = service.reconcile(fixture.request("jai_job_status"), fixture.job)
    assert view["observation"] is None and view["ledger"]["next_action"] == "reconcile"
    assert view["ledger"]["charged_for_admission_micros"] == sum(_LIMITS.values())
    cancel = service.cancel(fixture.request("jai_cancel_job"), fixture.job)
    assert cancel["ledger"]["state"] == "pending"
    assert service.launch(fixture.request(), fixture.job, isolated_context=_WORKER)["ledger"]["state"] == "pending"
    assert fixture.carrier.launch_count == 0


def test_failed_after_reservation_before_intent_reauthorizes(fixture, monkeypatch):
    def interrupted(*args, **kwargs):
        raise SystemExit(17)

    request = fixture.request()
    with monkeypatch.context() as patch:
        patch.setattr(fixture.ledger, "intent", interrupted)
        with pytest.raises(SystemExit):
            fixture.service().launch(request, fixture.job, isolated_context=_WORKER)
    fixture.context_edit = lambda c: c["actor"].update(authenticated=False)
    restarted = fixture.service(ledger=Ledger(fixture.path, clock=fixture.clock))
    with pytest.raises(CarrierError, match="UNAUTHENTICATED"):
        restarted.launch(request, fixture.job, isolated_context=_WORKER)
    fixture.context_edit = lambda c: None
    assert restarted.status(fixture.request("jai_job_status"), fixture.job)["ledger"]["state"] == "reserved"
    cancelled = restarted.cancel(fixture.request("jai_cancel_job"), fixture.job)
    assert cancelled["ledger"]["state"] == "released" and cancelled["ledger"]["charged_for_admission_micros"] == 0
    assert fixture.carrier.launch_count == 0


def test_failed_before_usage_commit_reconciles_then_replays(fixture, monkeypatch):
    fixture.carrier = SyntheticCarrier(fixture.capabilities, clock=fixture.clock, outcome="completed",
                                       usage=_ACTUAL, usage_final=True)

    def interrupted(*args, **kwargs):
        raise SystemExit(19)

    with monkeypatch.context() as patch:
        patch.setattr(fixture.ledger, "observe", interrupted)
        with pytest.raises(SystemExit):
            fixture.service().launch(fixture.request(), fixture.job, isolated_context=_WORKER)
    restarted = fixture.service(ledger=Ledger(fixture.path, clock=fixture.clock))
    get_status = fixture.request("jai_job_status")
    assert restarted.status(get_status, fixture.job)["ledger"]["state"] == "pending"
    first = restarted.reconcile(get_status, fixture.job)
    assert first["ledger"]["state"] == "settled"
    second = restarted.reconcile(get_status, fixture.job)
    assert first["ledger"] == second["ledger"] and fixture.carrier.launch_count == 1


@pytest.mark.parametrize("condition,expected", [("credit-exhausted", "CREDIT_EXHAUSTED"), ("rate-limited", "PROVIDER_BACKOFF")])
def test_provider_credit_or_rate_failure_blocks_other_dispatch(fixture, condition, expected):
    fixture.carrier = SyntheticCarrier(fixture.capabilities, clock=fixture.clock, outcome="unresolved",
                                       failure=condition, usage=_ACTUAL)
    service = fixture.service()
    view = service.launch(fixture.request(), fixture.job, isolated_context=_WORKER)
    assert view["ledger"]["state"] == "pending" and view["ledger"]["condition"] == condition
    assert view["ledger"]["usage"] == _ACTUAL
    fixture.job.update(job="another-fixture-job", invocation_sha256=_sha("other-invocation"))
    with pytest.raises(LedgerError, match=expected):
        service.launch(fixture.request(), fixture.job, isolated_context=_WORKER)
    assert fixture.carrier.launch_count == 1


def test_only_exact_fresh_bound_scope_can_read_or_cancel(fixture):
    fixture.service().launch(fixture.request(), fixture.job, isolated_context=_WORKER)
    read = fixture.request("jai_job_status")
    cancel = fixture.request("jai_cancel_job")
    with pytest.raises(CarrierError, match="INVALID_CARRIER_OPERATION"):
        fixture.service().capture(cancel, fixture.job)
    with pytest.raises(CarrierError, match="OBJECT_NOT_AUTHORIZED"):
        fixture.service().cancel(cancel | {"object": "other-object"}, fixture.job)
    with pytest.raises(CarrierError, match="UNISSUED_LAUNCH"):
        fixture.service().status(read, fixture.job | {"job": "another-job"})
    fixture.context_edit = lambda c: c["actor"].update(subject="other-caller")
    with pytest.raises(CarrierError, match="ISSUED_SCOPE_MISMATCH"):
        fixture.service().reconcile(read, fixture.job)


def test_current_proof_is_rechecked_before_winning_intent(fixture):
    lookups = 0

    def reroute(request):
        nonlocal lookups
        lookups += 1
        issued = fixture.resolve(request)
        if lookups > 2:
            issued.context["actor"]["authenticated"] = False
        return issued

    with pytest.raises(CarrierError, match="UNAUTHENTICATED"):
        fixture.service(resolve=reroute).launch(fixture.request(), fixture.job, isolated_context=_WORKER)
    read = fixture.request("jai_job_status")
    assert fixture.service().status(read, fixture.job)["ledger"]["state"] == "reserved"
    assert fixture.carrier.launch_count == 0


def test_unknown_handshake_capability_is_rejected(fixture):
    declaration = deepcopy(fixture.capabilities)
    declaration["supports"].append("plugin-auth-token")
    with pytest.raises(CarrierError, match="INVALID_CARRIER_DOCUMENT"):
        SyntheticCarrier(declaration, clock=fixture.clock)
    with pytest.raises(CarrierError, match="SYNTHETIC_PROVENANCE_REQUIRED"):
        SyntheticCarrier(fixture.capabilities | {"provenance": "declared"}, clock=fixture.clock)
    with pytest.raises(CarrierError, match="SYNTHETIC_CARRIER_REQUIRED"):
        fixture.service(carrier=object())


def test_post_intent_revocation_retains_hold_and_never_touches_adapter(fixture):
    lookups = 0

    def revoke_after_intent(request):
        nonlocal lookups
        lookups += 1
        issued = fixture.resolve(request)
        if lookups > 3:
            issued.context["actor"]["authenticated"] = False
        return issued

    with pytest.raises(CarrierError, match="UNAUTHENTICATED"):
        fixture.service(resolve=revoke_after_intent).launch(fixture.request(), fixture.job, isolated_context=_WORKER)
    view = fixture.service().status(fixture.request("jai_job_status"), fixture.job)
    assert view["ledger"]["state"] == "pending"
    assert view["ledger"]["charged_for_admission_micros"] == sum(_LIMITS.values())
    assert fixture.carrier.launch_count == 0


def test_synthetic_adapter_fences_expiry_at_exact_utc_rollover(fixture, monkeypatch):
    midnight = (NOW // 86_400 + 1) * 86_400
    fixture.now = midnight - 1
    fixture.policy = BudgetPolicy.from_dict(fixture.policy.document() | {"expires_at": midnight + 100})
    fixture.pricing = Pricing.from_dict(fixture.pricing.document() | {"expires_at": midnight + 100})
    fixture.job.update(deadline=midnight + 20)
    fixture.job["budget"].update(policy_sha256=fixture.policy.sha256, pricing_sha256=fixture.pricing.sha256)
    fixture.context_edit = lambda c: [row.update(expires_at=midnight + 100) for row in c["evidence"]]
    original = fixture.carrier.launch

    def cross_day(*args, **kwargs):
        assert kwargs["permit_until"] == midnight
        fixture.now = midnight
        return original(*args, **kwargs)

    monkeypatch.setattr(fixture.carrier, "launch", cross_day)
    view = fixture.service().launch(fixture.request(), fixture.job, isolated_context=_WORKER)
    assert view["ledger"]["state"] == "pending" and view["ledger"]["intent_expires_at"] == midnight
    assert view["observation"] is None and view["ledger"]["charged_for_admission_micros"] == sum(_LIMITS.values())
    assert fixture.carrier.launch_count == 0


def test_exact_invocation_cannot_be_rekeyed_into_another_job(fixture):
    service = fixture.service()
    first = service.launch(fixture.request(), fixture.job, isolated_context=_WORKER)
    fixture.job["job"] = "another-fixture-job"
    second = fixture.request()
    with pytest.raises(LedgerError, match="INVOCATION_ALREADY_RESERVED"):
        service.launch(second, fixture.job, isolated_context=_WORKER)
    assert fixture.carrier.launch_count == 1 and first["ledger"]["state"] == "pending"


def test_resolver_failure_has_a_redacted_error_and_creates_no_effect(fixture):
    def unavailable(request):
        raise RuntimeError("credential-marker-from-resolver")

    with pytest.raises(CarrierError, match="^UNISSUED_LAUNCH$"):
        fixture.service(resolve=unavailable).launch(fixture.request(), fixture.job, isolated_context=_WORKER)
    assert fixture.carrier.launch_count == 0


def test_credit_stop_committed_after_intent_closes_effect_handoff(fixture, monkeypatch):
    service = fixture.service()
    first_job = deepcopy(fixture.job)
    first = service.launch(fixture.request(), fixture.job, isolated_context=_WORKER)
    fixture.job.update(job="second-job", invocation_sha256=_sha("second-invocation"))
    second_job = fixture.job
    original = fixture.ledger.intent

    def stop_after_intent(*args, **kwargs):
        won = original(*args, **kwargs)
        assert won
        fixture.carrier.advance(first["handle"], "unresolved", usage=_ACTUAL, failure="credit-exhausted")
        fixture.job = first_job
        try:
            observed = service.reconcile(fixture.request("jai_job_status"), first_job)
            assert observed["ledger"]["condition"] == "credit-exhausted"
        finally:
            fixture.job = second_job
        return won

    monkeypatch.setattr(fixture.ledger, "intent", stop_after_intent)
    with pytest.raises(LedgerError, match="CREDIT_EXHAUSTED"):
        service.launch(fixture.request(), second_job, isolated_context=_WORKER)
    second = service.status(fixture.request("jai_job_status"), second_job)
    assert second["ledger"]["state"] == "pending" and second["observation"] is None
    assert fixture.carrier.launch_count == 1
