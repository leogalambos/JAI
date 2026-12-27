# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Offline Responses API protocol fixtures over durable jobs and native validation."""

from dataclasses import replace
from copy import deepcopy
import json
from pathlib import Path
import sys
import time

import pytest
from jsonschema import Draft202012Validator

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".ai/setup/web"))

from authentication.secrets import InjectedSecrets, Purpose, Secret
from carrier.contracts import CarrierError, document_digest, job_handle
from carrier.api_accounting import ApiAccounting
from carrier import api_runtime
from carrier.api_runtime import ApiCarrierBase, ApiContext, ApiPeer
from carrier.budget import BudgetPolicy, Pricing
from carrier.ledger import Attempt, Ledger
from carrier.native_execution import NativeExecution
from carrier.native_base import NativeCarrierBase
from carrier.native_jobs import NativeJobs
from daemon.jobs import JobError
from carrier.openai_api import OpenAICarrier, OpenAILaunchContext, _ProviderFailure, _ResponsesPeer, _usage
from daemon.store import LocalState
from test_governed_native_batches import _choice, _role_result, layered
from test_web_assurance import _scenario
from test_web_codex_carrier import inventory, native

_MODEL = "gpt-fixture-api"
_KEY = "fixture-secret-never-transmitted"


class ApiBoundary:
    provider = "openai-api"
    model = _MODEL
    carrier_class = OpenAICarrier
    context_class = OpenAILaunchContext

    def __init__(self, base, inventory, monkeypatch):
        self.base, self.inventory = base, inventory
        self.now = int(time.time())
        self.mode = "success"
        self.requests = []
        self.previous = {}
        self.created = 0
        self.turn = 0
        self.selection_receipt = None
        self.enabled = True
        self.allow_cancel = True
        self.allow_status = True
        self.accounting = None
        journal, workspace = base / "journal", base / "workspace"
        for path in (journal, workspace):
            path.mkdir(mode=0o700)
        models = base / "registry.json"
        models.write_text(json.dumps({"providers": {self.provider: {"adapter": self.provider, "strategy_scope": "project-internal", "classes": {
            name: {"model_selector": self.model} for name in ("light", "standard", "heavy", "research")
        }}}}))
        self.session, _ = layered.LayeredSession.create(journal, "api-fixture", b"Describe a synthetic backup service.",
                                                        self.provider, "backup", single_member=True,
                                                        entry_question="what", model_config=models)
        self.context = self.make_context(workspace)
        self.install_peer(monkeypatch)
        monkeypatch.setattr(self.carrier_class, "_wait", staticmethod(lambda deadline, permitted, duration: self.check_wait(permitted)))
        self.new_job()

    def make_context(self, workspace):
        return OpenAILaunchContext(workspace, "proj_fixture", None, self.model,
                                   InjectedSecrets(lambda purpose: Secret(_KEY, self.now + 100)
                                                   if purpose is Purpose.PROVIDER_API else None),
                                   max_requests=32, max_tool_calls=8, max_input_tokens=3000, max_output_tokens=2000)

    def install_peer(self, monkeypatch):
        monkeypatch.setattr(self.context_class, "peer", lambda context, clock: self)

    def check_wait(self, permitted):
        if not permitted():
            raise _ProviderFailure("permission-ended", definitive=True)

    def reopen(self):
        self.jobs = NativeJobs(LocalState(self.base / "daemon", governed_jobs=True), max_concurrent=1,
                               clock=lambda: self.now)

        def request_for(binding, operation, pin):
            request, _ = _scenario("B1", operation, "api")
            return request | {key: getattr(binding, key) for key in ("tenant", "engagement", "object", "revision")} | {
                "opt_in": True, "payload_sha256": pin}

        def facts(binding, request):
            _, result = _scenario("B1", request["operation"], "api")
            result["api_enabled"] = self.enabled
            if self.accounting is None:
                result["carrier"]["accounting"] = "operational-only"
            if ((request["operation"] == "jai_cancel_job" and not self.allow_cancel)
                    or (request["operation"] == "jai_job_status" and not self.allow_status)):
                result["policy"]["allowed"] = False
            result["actor"].update({key: request[key] for key in ("tenant", "engagement", "object", "revision")})
            result["scope"].update(source=self.inventory["package"]["source_sha256"],
                                   policy=self.inventory["sources"][".ai/runtime/policy.json"]["sha256"],
                                   carrier=self.capability_pin)
            result["policy"]["digest"] = result["scope"]["policy"]
            result["carrier"]["assignment"] = binding.object
            for witness in result["evidence"]:
                witness.update(scope=result["scope"], observed_at=self.now - 1, expires_at=self.now + 100)
            return result

        return NativeExecution(self.jobs, inventory=self.inventory, launch_context=self.context,
                               session_for=lambda _: self.session, max_tokens=5000, max_reworks=3,
                               authorize_job=lambda *_: True, request_for=request_for, assurance_for=facts,
                               clock=lambda: self.now, execution_provider=self.provider, api_accounting=self.accounting)

    def new_job(self):
        self.turn = 0
        offered = self.session.next()
        self.prepared = offered["prepared"]
        self.controller = self.reopen()
        self.deadline = self.now + 60
        job = self.controller.enroll(self.session, offered["invocation_id"], tenant="test-tenant", caller="test-actor",
                                     engagement="a" * 32, project="api-fixture", deadline=self.deadline)
        self.binding = job.binding
        _, carrier = self.controller._carrier(job)
        capability = document_digest("capabilities", carrier.capabilities())
        assert capability == getattr(self, "capability_pin", capability)
        self.capability_pin = capability

    def dispatch(self):
        return self.controller.dispatch(self.binding, deadline=self.deadline)

    def request(self, operation, *, body, response_id, correlation, deadline):
        self.requests.append((operation, body, response_id, correlation))
        if operation == "count":
            if self.mode == "global-rate" and len(self.requests) == 1:
                raise _ProviderFailure("rate-limited", definitive=True, retryable=True, http_status=429)
            value = {"object": "response.input_tokens", "input_tokens": 4000 if self.mode == "input-limit" else 40}
            return json.dumps(value).encode(), "req_fixture"
        if operation == "cancel":
            if self.mode == "pending":
                raise _ProviderFailure("transport")
            return self.response(response_id, status="cancelled")
        if operation == "retrieve":
            if self.mode == "pending":
                raise _ProviderFailure("transport")
            return self.response(response_id, status="completed", output=self.content_output())
        assert operation == "create"
        self.created += 1
        if self.accounting is not None:
            job = self.jobs.get(self.binding)
            row = self.ledger.status(self.account_key(job.launch), input_sha256=document_digest("launch", job.launch))
            assert row["state"] == "pending" and row["reserved_micros"] > 0
        if self.mode == "ambiguous":
            raise _ProviderFailure("transport")
        if self.mode == "deep-response":
            return b'{"value":' + b'[' * 2000 + b'0' + b']' * 2000 + b'}', "req_fixture"
        if (self.mode == "global-rate" or (self.mode == "rate-limit" and self.created == 1)
                or (self.mode == "continuation-rate" and self.turn > 0)):
            raise _ProviderFailure("rate-limited", definitive=True, retryable=True, http_status=429)
        if self.mode == "authentication":
            raise _ProviderFailure("authentication", definitive=True, http_status=401)
        assert body["model"] == _MODEL and body["background"] and body["store"]
        assert body["text"]["format"]["strict"] and body["truncation"] == "disabled"
        assert body["parallel_tool_calls"] is False and 16 <= body["max_output_tokens"] <= 2000
        assert "conversation" not in body and _KEY not in json.dumps(body)
        if self.turn == 0:
            assert "previous_response_id" not in body
            assert body["input"].encode() == self.prepared["invocation"]["arguments"]["prompt"].encode()
        else:
            assert body["previous_response_id"] == "resp_fixture" + str(self.created - 1)
        self.turn += 1
        identifier = "resp_fixture" + str(self.created)
        self.previous[identifier] = body.get("previous_response_id")
        if self.mode == "pending":
            return self.response(identifier, status="queued")
        if self.mode == "recover":
            return self.response(identifier, status="queued")
        packet = self.prepared["members"][0]["packet"]
        if packet["execution"]["phase"] == "selection" and self.turn == 1 and self.mode != "missing-preparation":
            result = _choice(packet, self.provider)
            call = {"type": "function_call", "name": native.TOOL, "call_id": "call_selection",
                    "arguments": json.dumps({"request": {"id": "prepare-roles", "operation": "prepare_selection",
                                                          "roles": result["specialties"]}})}
            return self.response(identifier, output=[call])
        if packet["execution"]["phase"] == "selection" and self.turn > 1:
            output = json.loads(body["input"][0]["output"])
            self.selection_receipt = json.loads(output[0]).get("selection_receipt")
            assert self.selection_receipt is None
        role = self.prepared["model_view"]["members"][0]["responsibility"]
        if role == "reviewer" and packet["execution"]["phase"] == "work" and self.turn <= 3:
            # Exact resource read, foreign resource, and forbidden mutation.
            if self.turn > 1:
                output = body["input"][0]["output"]
                assert ("P_SCOPE" in output) == (self.turn > 2)
            view = self.prepared["model_view"]["members"][0]
            if self.turn == 1:
                request = {"id": "exact-read", "operation": "read", "handle": view["resources"]["work_essentials"]["handle"]}
            elif self.turn == 2:
                foreign = self.session.store.put_blob(b"Unrelated private input")
                request = {"id": "foreign-read", "operation": "read", "handle": "resource:" + foreign}
            else:
                request = {"id": "forbid-write", "operation": "propose", "data": "unsafe"}
            return self.response(identifier, output=[{"type": "function_call", "name": native.TOOL,
                                                     "call_id": "call_" + str(self.turn), "arguments": json.dumps({"request": request})}])
        if role == "reviewer" and packet["execution"]["phase"] == "work":
            assert "P_SCOPE" in body["input"][0]["output"]
        if self.mode == "duplicate-id":
            identifier = body["previous_response_id"]
        return self.response(identifier, output=self.content_output())

    def content_output(self):
        packet = self.prepared["members"][0]["packet"]
        role = self.prepared["model_view"]["members"][0]["responsibility"]
        if packet["execution"]["phase"] == "selection":
            result = _choice(packet, self.provider)
            if self.selection_receipt is not None:
                result["selection_receipt"] = self.selection_receipt
            content = {key: value for key, value in result.items() if key not in {"member", "kind"}}
        elif role == "setter":
            content = {key: value for key, value in _role_result(self.session, packet).items()
                       if key not in {"member", "logical_id"}}
        elif role == "author":
            content = {"materials": [{"json_text": '{"ratio":0.5,"description":"Exact synthetic author contribution."}'}],
                       "display_summary": "Synthetic author contribution.", "evidence": None, "limitations": None}
        else:
            content = {"verdict": "supported", "rationale": "Independently reviewed exact contribution.",
                       "findings": None, "conditions": None}
        output = {"work": content}
        Draft202012Validator(self.prepared["worker_content_schema"]).validate(output)
        if self.mode == "bad-content":
            content["logical_id"] = "untrusted"
        text = "\ud800" if self.mode == "invalid-utf8" else json.dumps(output)
        return [{"type": "message", "role": "assistant", "status": "completed",
                 "content": [{"type": "output_text", "text": text}]}]

    def response(self, identifier, *, status="completed", output=None):
        value = {"object": "response", "id": identifier, "status": status,
                 "model": "foreign-model" if self.mode == "model-mismatch" else _MODEL,
                 "usage": {"input_tokens": 40, "output_tokens": 20, "total_tokens": 60,
                           "input_tokens_details": {"cached_tokens": 4}, "output_tokens_details": {"reasoning_tokens": 3}},
                 "output": output or []}
        if self.mode != "duplicate-id":
            value["previous_response_id"] = self.previous.get(identifier)
        if self.mode == "foreign-lineage":
            value["previous_response_id"] = "resp_foreign"
        if self.mode == "output-limit":
            value["usage"] = {"input_tokens": 40, "output_tokens": 3000, "total_tokens": 3040}
        return json.dumps(value).encode(), "req_fixture"

    def metered(self):
        self.ledger = Ledger(self.base / "api-ledger", clock=lambda: self.now)
        policy = BudgetPolicy.from_dict({"schema_version": "jai-carrier-budget-policy/1", "enabled": True,
            "tenant": "test-tenant", "project": self.context.project_id, "provider": self.provider, "currency": "USD",
            "expires_at": self.now + 300, "max_job_micros": 10000, "max_engagement_micros": 30000,
            "max_day_micros": 30000, "max_slots": 1, "max_tokens": 5000, "max_seconds": 100,
            "max_attempts": 3, "backoff_seconds": 2})
        prices = tuple(Pricing.from_dict({"schema_version": "jai-carrier-pricing/1", "provider": self.provider, "model": self.model,
            "workload": workload, "currency": "USD", "source": "fixture-local-quote", "source_sha256": "a" * 64,
            "effective_at": self.now - 1, "expires_at": self.now + 300,
            "rates_micros_per_million": {"input_tokens": 1_000_000, "output_tokens": 1_000_000, "request": 1_000_000}})
            for workload in ("light", "standard", "heavy", "research"))
        self.accounting = ApiAccounting(self.ledger, policy, prices)
        self.controller = self.reopen()

    def account_key(self, launch):
        return Attempt(launch["tenant"], launch["caller"], self.context.project_id, launch["carrier"], launch["engagement"], launch["job"], 1)

    def reach_author(self):
        for _ in range(3):
            result = self.dispatch()
            assert result.settlement["observation"]["outcome"] == "completed"
            self.new_job()
        assert self.prepared["model_view"]["members"][0]["responsibility"] == "author"
        assert self.prepared["model_view"]["members"][0]["phase"] == "work"


@pytest.fixture
def api(tmp_path, inventory, monkeypatch):
    return ApiBoundary(tmp_path, inventory, monkeypatch)


def test_selection_without_observed_preparation_is_rejected(api):
    api.mode = 'missing-preparation'
    result = api.dispatch()
    assert result.settlement['observation']['outcome'] == 'failed'
    assert api.session.status(api.binding.invocation)['members'][0]['state'] == 'quarantined'
    requests = list(api.requests)
    assert api.reopen().reconcile(api.binding).settlement == result.settlement
    assert api.requests == requests


def test_exact_author_and_independent_reviewer(api):
    api.reach_author()
    author_binding = api.binding
    author = api.dispatch()
    assert author.settlement["observation"]["outcome"] == "completed"
    assert author.settlement["observation"]["usage"]["total_tokens"] == 60
    created = api.created
    api.session = layered.LayeredSession.open(api.session.locator)
    cold = api.reopen()
    assert cold.dispatch(author_binding, deadline=api.deadline) == author
    assert cold.reconcile(author_binding) == author
    assert api.created == created
    api.new_job()
    assert api.dispatch().settlement["observation"]["outcome"] == "completed"
    api.new_job()
    packet = api.prepared["members"][0]["packet"]
    reviewer = api.dispatch()
    assert reviewer.settlement["observation"]["outcome"] == "completed"
    state = api.session.store.read()
    subject = packet["assessment_basis"]["subject"]
    author_physical = state.invocations[author_binding.invocation]
    assert state.provenance[subject["version_id"]]["context"] == author_physical["members"][0]["context"]
    assert json.loads(api.session.store._blob(state.resolve(subject)["material"][0]))["ratio"] == 0.5


def test_explicit_enablement_and_exact_configured_model(api):
    api.enabled = False
    with pytest.raises(CarrierError, match="API_DISABLED"):
        api.dispatch()
    assert api.requests == []
    wrong = replace(api.context, model="foreign-model")
    api.context = wrong
    with pytest.raises(CarrierError, match="UNSUPPORTED_MODEL"):
        api.reopen().dispatch(api.binding, deadline=api.deadline)
    assert api.requests == []


@pytest.mark.parametrize("mode", ["ambiguous", "input-limit", "authentication", "model-mismatch"])
def test_exact_recovery_and_bounded_failures(api, mode):
    api.mode = mode
    result = api.dispatch()
    creates = api.created
    cold = api.reopen()
    settled = cold.reconcile(api.binding)
    assert api.created == creates
    if mode == "ambiguous":
        assert result.settlement is None and settled.settlement is None
        assert settled.envelope["reconcile_required"]
    else:
        assert settled.settlement is not None
        assert (settled.settlement.get("observation") or {}).get("outcome") != "completed"
    if mode == "input-limit":
        assert creates == 0


def test_rate_limit_retry_is_bounded_and_authorized(api):
    api.mode = "rate-limit"
    assert api.dispatch().settlement["observation"]["outcome"] == "completed"
    assert [entry[0] for entry in api.requests][:3] == ["count", "create", "create"]
    assert len({entry[3] for entry in api.requests}) == len(api.requests)


def test_malformed_content_is_quarantined(api):
    api.reach_author()
    api.mode = "bad-content"
    result = api.dispatch()
    assert result.settlement["observation"]["outcome"] == "failed"
    assert result.settlement["capture"] is None


def test_unencodable_terminal_content_is_settled_without_redispatch(api):
    api.reach_author()
    api.mode = "invalid-utf8"
    result = api.dispatch()
    assert result.settlement["observation"]["outcome"] == "failed"
    assert result.settlement["capture"] is None
    requests = list(api.requests)
    assert api.reopen().reconcile(api.binding).settlement == result.settlement
    assert api.requests == requests


def test_unparseable_create_response_preserves_uncertain_effect(api):
    api.mode = "deep-response"
    result = api.dispatch()
    assert result.settlement is None
    requests = list(api.requests)
    reconciled = api.reopen().reconcile(api.binding)
    assert reconciled.settlement is None and reconciled.envelope["reconcile_required"]
    assert api.requests == requests


def test_cumulative_usage_beyond_safe_integer_range_is_unknown(api):
    _, carrier = api.controller._carrier(api.jobs.get(api.binding))
    counter = 9007199254740991
    usage = {"input_tokens": counter - 1, "output_tokens": 1, "total_tokens": counter}
    receipt = {"usage_by_response": {"resp_a": usage, "resp_b": usage}, "requests": [{}, {}]}
    assert carrier._totals(receipt) is None


def test_openai_cache_write_observations_preserve_disjoint_counts(api):
    response = {"usage": {"input_tokens": 12000, "output_tokens": 200, "total_tokens": 12200,
                          "input_tokens_details": {"cached_tokens": 4000, "cache_write_tokens": 7000,
                              "cache_write_tokens_details": {"ttl_30m_tokens": 3000, "ttl_12h_tokens": 4000}}}}
    usage = _usage(response)
    assert usage["cache_write_tokens"] == 7000
    assert usage["cache_write_30m_tokens"] == 3000 and usage["cache_write_12h_tokens"] == 4000
    assert usage["input_tokens"] == 12000 and usage["cached_input_tokens"] == 4000
    _, carrier = api.controller._carrier(api.jobs.get(api.binding))
    receipt = {"usage_by_response": {"resp_a": usage, "resp_b": usage}, "requests": [{}, {}]}
    assert carrier._totals(receipt)["cache_write_tokens"] == 14000
    details = response["usage"]["input_tokens_details"]
    details["cache_write_tokens_details"]["ttl_12h_tokens"] = 5000
    assert "cache_write_12h_tokens" not in _usage(response)
    details["cache_write_tokens"] = 9000
    assert "cache_write_tokens" not in _usage(response)
    del details["cache_write_tokens"]
    assert "cache_write_tokens" not in _usage(response)


def test_immutable_capabilities_reuse_returns_independent_snapshot(api, monkeypatch):
    _, carrier = api.controller._carrier(api.jobs.get(api.binding))
    expected = ApiCarrierBase.capabilities(carrier)
    assert expected["kind"] == "api"
    assert expected["carrier"] == carrier.carrier_id
    assert {model["provider"] for model in expected["models"]} == {"openai-api"}
    assert {model["model"] for model in expected["models"]} == {_MODEL}

    def forbidden(*args, **kwargs):
        pytest.fail("The enrolled registry must not be resolved again")

    monkeypatch.setattr(api_runtime, "resolve_snapshot", forbidden)
    snapshot = carrier.capabilities()
    snapshot["models"][0]["model"] = "foreign"
    assert ApiCarrierBase.capabilities(carrier) == expected


@pytest.mark.parametrize("headers, expected_retry, expected_delay", [
    ({}, True, 0),
    ({"x-should-retry": "false"}, False, 0),
    ({"retry-after": "5"}, True, 5),
    ({"retry-after": "120"}, False, 120),
])
def test_rate_limit_honors_provider_backoff(api, headers, expected_retry, expected_delay):
    peer = _ResponsesPeer(api.context, lambda: api.now)
    failure = peer._classify(429, "req_fixture", b'{"error":{"code":"rate_limit_exceeded"}}', headers)
    assert failure.definitive and failure.retryable == expected_retry
    assert failure.retry_after == expected_delay


def test_configuration_and_secret_rejection(tmp_path):
    absent = InjectedSecrets(lambda _: None)
    context = OpenAILaunchContext(tmp_path, "proj_fixture", None, _MODEL, absent)
    assert ApiContext.model_for(context, "light") == _MODEL
    with pytest.raises(CarrierError, match="OPENAI_CREDENTIAL_UNAVAILABLE"):
        context.secret(1)
    with pytest.raises(CarrierError, match="INVALID_OPENAI_LIMITS"):
        replace(context, max_requests=0)
    with pytest.raises(CarrierError, match="INVALID_OPENAI_CONFIGURATION"):
        replace(context, project_id="https://untrusted")
    valid = replace(context, secret_store=InjectedSecrets(lambda purpose: Secret(_KEY, 5)))
    assert _KEY not in repr(valid)
    assert ApiContext.secret(valid, 4).value == _KEY
    with pytest.raises(CarrierError, match="OPENAI_CREDENTIAL_UNAVAILABLE"):
        ApiContext.secret(valid, 5)
    assert _usage({"usage": {"input_tokens": 1, "output_tokens": 2, "total_tokens": 3}})["total_tokens"] == 3
    assert _usage({"usage": {"input_tokens": 1, "output_tokens": 2, "total_tokens": 4}}) is None


@pytest.mark.parametrize("mode", ["output-limit", "request-limit"])
def test_provider_request_and_output_limits(api, mode):
    api.mode = mode
    if mode == "request-limit":
        api.context = replace(api.context, max_requests=3)
        api.controller = api.reopen()
    result = api.dispatch()
    assert result.settlement["observation"]["outcome"] == "failed"
    assert api.created == 1
    assert len(api.requests) == 2


@pytest.mark.parametrize("cancel_allowed", [True, False])
def test_known_response_recovery_never_creates_again(api, cancel_allowed):
    api.reach_author()
    api.mode = "pending"
    api.allow_cancel = cancel_allowed
    pending = api.dispatch()
    assert pending.settlement is None and pending.envelope["reconcile_required"]
    created = api.created
    known_id = "resp_fixture" + str(created)
    api.mode = "success"
    api.session = layered.LayeredSession.open(api.session.locator)
    cold = api.reopen()
    recovered = cold.reconcile(api.binding)
    assert api.created == created
    assert recovered.settlement["observation"]["outcome"] == "cancelled"
    assert recovered.settlement["capture"] is None
    assert api.requests[-1][0] == ("cancel" if cancel_allowed else "retrieve")
    assert api.requests[-1][2] == known_id


def test_native_accounting_replays_only_the_exact_metered_observation(api):
    """Replaying the bound result preserves actual usage and never dispatches again."""
    api.metered()
    job = api.dispatch()
    _, carrier = api.controller._carrier(job)
    key = api.account_key(job.launch)
    pin = document_digest("launch", job.launch)
    before = api.ledger.status(key, input_sha256=pin)
    assert before["state"] == "settled"
    requests = list(api.requests)
    observation = job.settlement["observation"]
    NativeCarrierBase.record_accounting(carrier, job.launch, observation)
    assert api.ledger.status(key, input_sha256=pin) == before
    with pytest.raises(CarrierError, match="API_ACCOUNTING_OBSERVATION_MISMATCH"):
        NativeCarrierBase.record_accounting(carrier, job.launch, {**observation, "launch_sha256": "f" * 64})
    assert api.ledger.status(key, input_sha256=pin) == before
    assert api.requests == requests


@pytest.mark.parametrize("mode,expected", [("success", "settled"), ("ambiguous", "pending")])
def test_real_job_optional_metered_accounting(api, mode, expected):
    api.metered()
    api.mode = mode
    job = api.dispatch()
    row = api.ledger.status(api.account_key(job.launch), input_sha256=document_digest("launch", job.launch))
    assert row["state"] == expected
    assert row["billed_micros"] is None
    if mode == "success":
        assert row["estimated_micros"] == 124
    else:
        assert job.settlement is None and job.envelope["reconcile_required"]
        assert row["reserved_micros"] == 5032


def test_https_transport_uses_explicit_project_and_redacts_provider_errors(tmp_path, monkeypatch):
    import httpx2
    responses = [(200, {"object": "response.input_tokens", "input_tokens": 1}),
                 (401, {"error": {"message": "private provider diagnostic"}}),
                 (429, {"error": {"code": "rate_limit_exceeded"}}),
                 (200, {"unexpected": _KEY})]
    seen = []

    def handler(request):
        seen.append(request)
        assert str(request.url) == "https://api.openai.com/v1/responses/input_tokens"
        assert request.headers["Authorization"] == "Bearer " + _KEY
        assert request.headers["OpenAI-Project"] == "proj_fixture"
        assert request.headers["OpenAI-Organization"] == "org_fixture"
        assert request.headers["X-Client-Request-Id"] == "fixture-correlation"
        status, body = responses.pop(0)
        return httpx2.Response(status, json=body, headers={"x-request-id": "req_fixture"})

    original = httpx2.AsyncClient

    def client(**kwargs):
        assert kwargs["trust_env"] is False and kwargs["follow_redirects"] is False
        return original(transport=httpx2.MockTransport(handler), **kwargs)

    monkeypatch.setattr(httpx2, "AsyncClient", client)
    context = OpenAILaunchContext(tmp_path, "proj_fixture", "org_fixture", _MODEL,
                                  InjectedSecrets(lambda *_: Secret(_KEY, 100)))
    peer = OpenAILaunchContext.peer(context, lambda: 10)
    assert isinstance(peer, _ResponsesPeer) and peer.context is context

    def count():
        return peer.request("count", body={"model": _MODEL, "input": "fixture"}, response_id=None,
                            correlation="fixture-correlation", deadline=time.monotonic() + 5)

    raw, request_id = ApiPeer.request(
        peer, "count", body={"model": _MODEL, "input": "fixture"}, response_id=None,
        correlation="fixture-correlation", deadline=time.monotonic() + 5)
    assert json.loads(raw)["input_tokens"] == 1 and request_id == "req_fixture"
    with pytest.raises(_ProviderFailure, match="authentication") as rejected:
        count()
    assert rejected.value.definitive and "private provider diagnostic" not in str(rejected.value)
    with pytest.raises(_ProviderFailure, match="rate-limited") as limited:
        count()
    assert limited.value.retryable
    with pytest.raises(_ProviderFailure, match="credential-echo") as echoed:
        count()
    assert _KEY not in str(echoed.value)
    assert len(seen) == 4


@pytest.mark.parametrize("mode", ["duplicate-id", "foreign-lineage"])
def test_ambiguous_lineage_is_not_rebound_after_restart(api, mode):
    api.mode = mode
    job = api.dispatch()
    assert job.settlement is None and job.envelope["reconcile_required"]
    requests = list(api.requests)
    api.session = layered.LayeredSession.open(api.session.locator)
    recovered = api.reopen().reconcile(api.binding)
    assert recovered.settlement is None and recovered.envelope["reconcile_required"]
    assert api.requests == requests


def test_rate_retry_ceiling_is_global_to_invocation(api):
    api.mode = "global-rate"
    api.context = replace(api.context, max_rate_retries=1)
    api.controller = api.reopen()
    result = api.dispatch()
    assert [entry[0] for entry in api.requests] == ["count", "count", "create"]
    assert result.settlement["no_dispatch"]["provider_failure"] == "rate-limited"
    assert result.settlement["no_dispatch"]["request_count"] == 3


@pytest.mark.parametrize("boundary,metered", [("observed", False), ("terminal", False), ("observed", True), ("terminal", True)])
def test_crash_replays_exact_known_result_under_original_lease(api, monkeypatch, boundary, metered):
    api.reach_author()
    if metered:
        api.metered()

    def crash(*args, **kwargs):
        raise RuntimeError("simulated local crash after provider observation")

    with monkeypatch.context() as transient:
        if boundary == "observed":
            transient.setattr(OpenAICarrier, "_capture", crash)
        else:
            transient.setattr(layered.LayeredSession, "complete", crash)
        with pytest.raises(RuntimeError, match="simulated local crash"):
            api.dispatch()
    original_requests = list(api.requests)
    api.session = layered.LayeredSession.open(api.session.locator)
    recovered = api.reopen().reconcile(api.binding)
    assert recovered.settlement["observation"]["outcome"] == "completed"
    assert recovered.settlement["capture"] is not None
    assert api.requests == original_requests
    if metered:
        row = api.ledger.status(api.account_key(recovered.launch), input_sha256=document_digest("launch", recovered.launch))
        assert row["state"] == "settled" and row["estimated_micros"] == 62


def _late_terminal_recovery(api, monkeypatch, metered, *, tamper=None, provider_failure=None):
    api.reach_author()
    if provider_failure is not None:
        api.mode = provider_failure
    if metered:
        api.metered()

    def crash(*args, **kwargs):
        raise RuntimeError("crash before binding the observed response")

    with monkeypatch.context() as transient:
        transient.setattr(api.carrier_class, "_observe_response", crash)
        with pytest.raises(RuntimeError, match="crash before binding"):
            api.dispatch()
    requests = list(api.requests)
    _, physical = api.session._invocation(api.binding.invocation)
    api.now = physical["deadline_ms"] // 1000 + 1
    monkeypatch.setattr(time, "time", lambda: api.now)
    api.session = layered.LayeredSession.open(api.session.locator)
    cold = api.reopen()
    if tamper == "status-denied":
        api.allow_status = False
        api.allow_cancel = False
        with pytest.raises(CarrierError):
            cold.reconcile(api.binding)
        assert api.jobs.get(api.binding).settlement is None
        assert api.session.status(api.binding.invocation)["state"] == "uncertain"
        with pytest.raises(JobError, match="JOB_PENDING"):
            api.jobs.reserve(replace(api.binding, job="next", invocation_sha256="f" * 64), expires_at=api.now + 10)
        api.allow_status = True  # A confirmed terminal can now be observed without a provider cancellation.
    elif tamper is not None:
        stop = api.session.stop

        def altered_stop(invocation, capture):
            assert capture["state"] == "terminated-before-bind"
            changed = deepcopy(capture)
            proof = changed["late_api_terminal"]
            if tamper == "scope":
                proof["scope_binding"] = "f" * 64
            else:
                raw = json.loads(api.session.store._blob(proof["observation_blob_id"]))
                raw["status"] = "queued"
                proof["observation_blob_id"] = api.session.store.put_blob(json.dumps(raw).encode())
                changed["observations"].append(proof["observation_blob_id"])
            return stop(invocation, changed)

        with monkeypatch.context() as transient:
            transient.setattr(api.session, "stop", altered_stop)
            with pytest.raises(ValueError, match="Late API"):
                cold.reconcile(api.binding)
        assert api.jobs.get(api.binding).settlement is None
        assert api.session.status(api.binding.invocation)["state"] == "uncertain"
        with pytest.raises(JobError, match="JOB_PENDING"):
            api.jobs.reserve(replace(api.binding, job="next", invocation_sha256="f" * 64), expires_at=api.now + 10)
    recovered = cold.reconcile(api.binding)
    assert recovered.settlement is not None
    assert recovered.envelope["state"] == ("CANCELLED" if provider_failure is None else "FAILED")
    assert not recovered.envelope["reconcile_required"]
    _, carrier = api.controller._carrier(recovered)
    assert isinstance(carrier, NativeCarrierBase)
    handle = job_handle(recovered.launch)
    observation = carrier.status(handle)
    assert (observation["outcome"], observation["failure"]) == (
        ("cancelled", "deadline") if provider_failure is None else ("failed", "unknown"))
    assert observation["usage"]["total_tokens"] == 60 and observation["usage_final"]
    assert carrier.capture(handle) is None
    assert not carrier.requires_reconciliation(handle)
    assert recovered.settlement["capture"] is None
    state, physical = api.session._invocation(api.binding.invocation)
    assert physical["state"] == "cancelled" and "started_at_ms" not in physical and physical.get("handle") is None
    assert "raw_return_blob_id" not in physical
    native_capture = json.loads(api.session.store._blob(physical["capture_blob_id"]))
    assert native_capture["reason"] == (provider_failure or "deadline")
    proof = native_capture["late_api_terminal"]
    provider_handle = carrier.handle_prefix + proof["response_id"]
    run_id = state.native_handles[(api.provider, provider_handle)]["run_id"]
    assert state.run_states[run_id] == "cancelled" and "native" not in state.run_details[run_id]
    assert json.loads(api.session.store._blob(proof["observation_blob_id"]))["id"] == proof["response_id"]
    replayed = layered.LayeredSession.open(api.session.locator).store.read()
    assert replayed.native_handles == state.native_handles and replayed.head == state.head
    assert cold.reconcile(api.binding) == recovered
    assert api.session.store.read().head == state.head
    api.jobs.reserve(replace(api.binding, job="next", invocation_sha256="f" * 64), expires_at=api.now + 10)
    assert api.requests == requests
    if metered:
        row = api.ledger.status(api.account_key(recovered.launch), input_sha256=document_digest("launch", recovered.launch))
        assert row["state"] == "settled"
        assert row["usage"] == {"input_tokens": 40, "output_tokens": 20, "request": 2}
        carrier.record_accounting(recovered.launch, observation)
        assert api.ledger.status(api.account_key(recovered.launch), input_sha256=document_digest("launch", recovered.launch)) == row
    return recovered


@pytest.mark.parametrize("metered", [False, True])
def test_terminal_observation_after_physical_deadline_settles_without_admission(api, monkeypatch, metered):
    assert _late_terminal_recovery(api, monkeypatch, metered).settlement["capture"] is None


@pytest.mark.parametrize("tamper", ["scope", "non-terminal-response", "status-denied"])
def test_late_terminal_capacity_requires_exact_native_claim_and_terminal_response(api, monkeypatch, tamper):
    assert _late_terminal_recovery(api, monkeypatch, False, tamper=tamper).settlement["capture"] is None


def test_late_terminal_preserves_provider_failure_disposition(api, monkeypatch):
    recovered = _late_terminal_recovery(api, monkeypatch, False, provider_failure="model-mismatch")
    assert recovered.settlement["observation"]["outcome"] == "failed"


def test_missing_credential_closes_exact_metered_intent_without_network(api, monkeypatch):
    import httpx2

    def forbidden(*args, **kwargs):
        pytest.fail("Credential rejection must precede any HTTP connection")

    monkeypatch.setattr(httpx2, "AsyncClient", forbidden)
    monkeypatch.setattr(OpenAILaunchContext, "peer", lambda context, clock: _ResponsesPeer(context, clock))
    api.context = replace(api.context, secret_store=InjectedSecrets(lambda *_: None))
    api.metered()
    result = api.dispatch()
    assert result.settlement["no_dispatch"]["provider_failure"] == "unavailable"
    row = api.ledger.status(api.account_key(result.launch), input_sha256=document_digest("launch", result.launch))
    assert row["state"] in {"released", "settled"}


def test_rate_limited_continuation_retains_known_usage(api):
    api.mode = "continuation-rate"
    api.context = replace(api.context, max_rate_retries=0)
    api.controller = api.reopen()
    result = api.dispatch()
    observation = result.settlement["observation"]
    assert observation["outcome"] == "failed" and observation["failure"] == "rate-limited"
    assert observation["usage_final"] and observation["usage"]["total_tokens"] == 60
    assert observation["usage"]["request"] == 4
    assert result.settlement["capture"] is None
