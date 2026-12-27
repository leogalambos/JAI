# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Offline Messages API HTTP fixtures through durable jobs and native validation."""

from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import sys
import time

import httpx2
import pytest
from jsonschema import Draft202012Validator

from test_web_openai_carrier import ApiBoundary, inventory, _KEY, _choice, layered, native, _late_terminal_recovery
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".ai/setup/web"))
from authentication.secrets import InjectedSecrets, Purpose, Secret
from carrier.anthropic_api import AnthropicCarrier, AnthropicLaunchContext, _MessagesPeer, _usage
from carrier.api_runtime import ApiCarrierBase, _ProviderFailure
from carrier.contracts import CarrierError, document_digest, job_handle


def _grammar_unions(schema):
    if isinstance(schema, list):
        return sum(_grammar_unions(item) for item in schema)
    if isinstance(schema, dict):
        assert not ("anyOf" in schema and ("type" in schema or "properties" in schema))
        assert schema.get("type") != "object" or schema.get("additionalProperties") is False
        return int("anyOf" in schema) + sum(_grammar_unions(item) for item in schema.values())
    return 0


class AnthropicBoundary(ApiBoundary):
    provider = "anthropic-api"
    model = "claude-fixture-api"
    carrier_class = AnthropicCarrier
    context_class = AnthropicLaunchContext

    def make_context(self, workspace):
        return AnthropicLaunchContext(workspace, "wrkspc_fixture", self.model,
                                      InjectedSecrets(lambda purpose: Secret(_KEY, self.now + 100)
                                                      if purpose is Purpose.PROVIDER_API else None),
                                      max_requests=32, max_tool_calls=8, max_input_tokens=3000, max_output_tokens=2000)

    def install_peer(self, monkeypatch):
        original = httpx2.AsyncClient

        def client(**kwargs):
            assert kwargs["trust_env"] is False and kwargs["follow_redirects"] is False
            return original(transport=httpx2.MockTransport(self.http), **kwargs)

        monkeypatch.setattr(httpx2, "AsyncClient", client)

    def http(self, request):
        assert request.method == "POST" and request.url.host == "api.anthropic.com"
        assert request.headers["x-api-key"] == _KEY
        assert request.headers["anthropic-version"] == "2023-06-01"
        assert request.headers["anthropic-workspace-id"] == self.context.workspace_id
        assert "Authorization" not in request.headers and "OpenAI-Project" not in request.headers
        body = json.loads(request.content)
        assert body["model"] == self.model and _KEY not in json.dumps(body)
        assert "background" not in body and "previous_response_id" not in body
        assert body["output_config"]["format"]["type"] == "json_schema"
        assert body["tools"][0]["strict"] and set(body["tools"][0]) == {"name", "description", "input_schema", "strict"}
        grammar = body["output_config"]["format"]["schema"]
        tool_grammar = body["tools"][0]["input_schema"]
        Draft202012Validator.check_schema(grammar)
        Draft202012Validator.check_schema(tool_grammar)
        assert _grammar_unions(grammar) + _grammar_unions(tool_grammar) <= 16
        if self.turn == 0:
            assert body["messages"] == [{"role": "user", "content": self.prepared["invocation"]["arguments"]["prompt"]}]
        else:
            assert len(body["messages"]) == 2 * self.turn + 1
            assistant, tool = body["messages"][-2:]
            assert assistant == {"role": "assistant", "content": self.last_content}
            assert tool["role"] == "user" and tool["content"][0]["tool_use_id"] == self.last_content[-1]["id"]
        if request.url.path == "/v1/messages/count_tokens":
            assert "max_tokens" not in body
            self.requests.append(("count", body))
            return self.reply({"input_tokens": 4000 if self.mode == "input-limit" else 40})
        assert request.url.path == "/v1/messages"
        assert 16 <= body["max_tokens"] <= 2000
        self.requests.append(("create", body))
        self.created += 1
        if self.accounting is not None:
            job = self.jobs.get(self.binding)
            row = self.ledger.status(self.account_key(job.launch), input_sha256=document_digest("launch", job.launch))
            assert row["state"] == "pending" and row["reserved_micros"] > 0
        if self.mode == "ambiguous" or (self.mode == "ambiguous-continuation" and self.turn):
            raise httpx2.ReadTimeout("unobserved result")
        if self.mode == "cancel-during-create":
            self.controller.cancel(self.binding)
            raise httpx2.ReadTimeout("cancelled locally; no remote observation")
        if self.mode == "rate-limit" and self.created == 1:
            return self.reply({"type": "error", "error": {"type": "rate_limit_error"}}, status=429, retry_after="1")
        if self.mode == "spend-limit":
            return self.reply({"type": "error", "error": {"type": "rate_limit_error",
                               "details": {"error_code": "enforced_spend_limit_reached"}}}, status=429)
        if self.mode == "overload":
            return self.reply({"type": "error", "error": {"type": "overloaded_error"}}, status=529)
        if self.mode == "authentication":
            return self.reply({"type": "error", "error": {"type": "authentication_error", "message": "private"}}, status=401)
        self.turn += 1
        packet = self.prepared["members"][0]["packet"]
        if self.mode in {"refusal", "max_tokens", "pause_turn"}:
            return self.message([{"type": "text", "text": "Not an accepted structured output"}], stop=self.mode)
        if packet["execution"]["phase"] == "selection":
            if self.turn == 1 and self.mode != "missing-preparation":
                result = _choice(packet, self.provider)
                return self.tool({"id": "prepare-roles", "operation": "prepare_selection", "roles": result["specialties"]})
            if self.turn > 1:
                result = body["messages"][-1]["content"][0]
                self.selection_receipt = json.loads(json.loads(result["content"])[0]).get("selection_receipt")
                assert self.selection_receipt is None
        elif self.prepared["model_view"]["members"][0]["responsibility"] == "reviewer":
            if self.turn > 1:
                result = body["messages"][-1]["content"][0]
                assert result["is_error"] == (self.turn > 2)
                assert ("P_SCOPE" in result["content"]) == (self.turn > 2)
            if self.turn == 1:
                view = self.prepared["model_view"]["members"][0]
                return self.tool({"id": "exact-read", "operation": "read", "handle": view["resources"]["work_essentials"]["handle"]})
            if self.turn == 2:
                foreign = self.session.store.put_blob(b"Unrelated private input")
                return self.tool({"id": "foreign-read", "operation": "read", "handle": "resource:" + foreign})
            if self.turn == 3:
                return self.tool({"id": "forbid-write", "operation": "propose", "data": "unsafe"})
        text = self.content_output()[0]["content"][0]["text"]
        if self.mode == "bad-bound":
            value = json.loads(text)
            value["work"]["display_summary"] = ""
            assert Draft202012Validator(grammar).is_valid(value)
            assert not Draft202012Validator(self.prepared["worker_content_schema"]).is_valid(value)
            text = json.dumps(value)
        if self.mode == "invalid-utf8":
            text = "\ud800"
        return self.message([{"type": "text", "text": text}])

    def reply(self, body, *, status=200, retry_after=None):
        headers = {"request-id": "req_fixture"}
        if retry_after is not None:
            headers["retry-after"] = retry_after
        if self.mode in {"invalid-utf8", "invalid-continuation"}:
            return httpx2.Response(status, content=json.dumps(body).encode(), headers=headers)
        return httpx2.Response(status, json=body, headers=headers)

    def tool(self, request):
        text = "\ud800" if self.mode == "invalid-continuation" else "Reading entitled material."
        return self.message([{"type": "text", "text": text},
                             {"type": "tool_use", "id": "toolu_fixture" + str(self.created),
                              "name": native.TOOL, "input": {"request": request}}], stop="tool_use")

    def message(self, content, *, stop="end_turn"):
        self.last_content = content
        identifier = self.created - 1 if self.mode == "duplicate-id" and self.turn > 1 else self.created
        return self.reply({"type": "message", "role": "assistant", "id": "msg_fixture" + str(identifier),
                           "model": "foreign-model" if self.mode == "model-mismatch" else self.model,
                           "stop_reason": stop, "stop_sequence": None, "content": content,
                           "usage": {"input_tokens": 30, "output_tokens": 20 if self.mode != "output-limit" else 3000,
                                     "cache_read_input_tokens": 4, "cache_creation_input_tokens": 6,
                                     "cache_creation": {"ephemeral_5m_input_tokens": 4, "ephemeral_1h_input_tokens": 2},
                                     "output_tokens_details": {"thinking_tokens": 3}}})


@pytest.fixture
def anthropic(tmp_path, inventory, monkeypatch):
    return AnthropicBoundary(tmp_path, inventory, monkeypatch)


def test_selection_without_observed_preparation_is_rejected(anthropic):
    anthropic.mode = 'missing-preparation'
    result = anthropic.dispatch()
    assert result.settlement['observation']['outcome'] == 'failed'
    assert anthropic.session.status(anthropic.binding.invocation)['members'][0]['state'] == 'quarantined'
    requests = list(anthropic.requests)
    assert anthropic.reopen().reconcile(anthropic.binding).settlement == result.settlement
    assert anthropic.requests == requests


def test_exact_author_and_independent_reviewer(anthropic):
    anthropic.reach_author()
    author_binding = anthropic.binding
    author = anthropic.dispatch()
    observation = author.settlement["observation"]
    assert observation["outcome"] == "completed"
    assert observation["usage"] == {"input_tokens": 40, "output_tokens": 20, "total_tokens": 60,
                                    "cached_input_tokens": 4, "cache_write_tokens": 6, "cache_write_5m_tokens": 4,
                                    "cache_write_1h_tokens": 2, "reasoning_tokens": 3, "request": 2}
    assert observation["billed_micros"] is None
    _, carrier = anthropic.controller._carrier(author)
    handle = job_handle(author.launch)
    assert ApiCarrierBase.allowance_sha256(carrier) == author.launch["budget"]["allowance_sha256"]
    assert not ApiCarrierBase.requires_reconciliation(carrier, handle)
    _, physical = anthropic.session._invocation(author_binding.invocation)
    assert not ApiCarrierBase.admission_claim(carrier, physical, handle)
    created = anthropic.created
    anthropic.session = layered.LayeredSession.open(anthropic.session.locator)
    cold = anthropic.reopen()
    assert cold.dispatch(author_binding, deadline=anthropic.deadline) == author
    assert cold.reconcile(author_binding) == author
    assert anthropic.created == created
    anthropic.new_job()
    assert anthropic.dispatch().settlement["observation"]["outcome"] == "completed"
    anthropic.new_job()
    packet = anthropic.prepared["members"][0]["packet"]
    reviewer = anthropic.dispatch()
    assert reviewer.settlement["observation"]["outcome"] == "completed"
    state = anthropic.session.store.read()
    subject = packet["assessment_basis"]["subject"]
    author_physical = state.invocations[author_binding.invocation]
    actual_grammar = next(body['output_config']['format']['schema'] for operation, body in anthropic.requests
                          if operation == 'create' and body['messages'][0]['content'] ==
                          anthropic.session.prepare(author_binding.invocation)['invocation']['arguments']['prompt'])
    capture = json.loads(anthropic.session.store._blob(author_physical['capture_blob_id']))
    assert capture['provider_schema_sha256'] == sha256(native.lc.canonical(actual_grammar)).hexdigest()
    assert state.provenance[subject["version_id"]]["context"] == author_physical["members"][0]["context"]
    assert json.loads(anthropic.session.store._blob(state.resolve(subject)["material"][0]))["ratio"] == 0.5


@pytest.mark.parametrize("mode", ["ambiguous", "ambiguous-continuation", "overload", "duplicate-id", "cancel-during-create"])
def test_unknown_dispatch_is_never_repeated(anthropic, mode):
    anthropic.mode = mode
    job = anthropic.dispatch()
    assert job.settlement is None
    _, carrier = anthropic.controller._carrier(job)
    handle = job_handle(job.launch)
    assert ApiCarrierBase.requires_reconciliation(carrier, handle)
    _, physical = anthropic.session._invocation(anthropic.binding.invocation)
    assert not ApiCarrierBase.admission_claim(carrier, physical, "foreign-handle")
    if mode == "ambiguous":
        assert ApiCarrierBase.admission_claim(carrier, physical, handle)
        assert not ApiCarrierBase.admission_claim(carrier, {**physical, "provider": "openai-api"}, handle)
        assert not ApiCarrierBase.admission_claim(carrier, {**physical, "invocation_id": "foreign"}, handle)
    original = list(anthropic.requests)
    anthropic.session = layered.LayeredSession.open(anthropic.session.locator)
    cold = anthropic.reopen()
    recovered = cold.reconcile(anthropic.binding)
    assert recovered.settlement is None and recovered.envelope["reconcile_required"]
    assert anthropic.requests == original


@pytest.mark.parametrize("mode", ["input-limit", "authentication", "model-mismatch", "output-limit", "refusal", "max_tokens", "pause_turn", "spend-limit"])
def test_definitive_failure_or_limit(anthropic, mode):
    anthropic.mode = mode
    result = anthropic.dispatch()
    assert result.settlement is not None
    assert (result.settlement.get("observation") or {}).get("outcome") != "completed"
    assert result.settlement.get("capture") is None
    if mode == "input-limit":
        assert anthropic.created == 0


def test_rate_retry_after_is_bounded(anthropic):
    anthropic.mode = "rate-limit"
    result = anthropic.dispatch()
    assert result.settlement["observation"]["outcome"] == "completed"
    assert [operation for operation, _ in anthropic.requests][:3] == ["count", "create", "create"]


def test_wrong_model_or_explicitly_disabled_never_dispatches(anthropic):
    anthropic.enabled = False
    with pytest.raises(CarrierError, match="API_DISABLED"):
        anthropic.dispatch()
    anthropic.context = replace(anthropic.context, model="foreign-model")
    with pytest.raises(CarrierError, match="UNSUPPORTED_MODEL"):
        anthropic.reopen().dispatch(anthropic.binding, deadline=anthropic.deadline)
    assert anthropic.requests == []


@pytest.mark.parametrize("mode", ["bad-content", "bad-bound"])
def test_invalid_result_is_not_canonical_capture(anthropic, mode):
    anthropic.reach_author()
    anthropic.mode = mode
    result = anthropic.dispatch()
    assert result.settlement["observation"]["outcome"] == "failed"
    assert result.settlement["capture"] is None


@pytest.mark.parametrize("mode", ["invalid-utf8", "invalid-continuation"])
def test_unencodable_response_is_settled_without_redispatch(anthropic, mode):
    if mode == "invalid-utf8":
        anthropic.reach_author()
    anthropic.mode = mode
    result = anthropic.dispatch()
    assert result.settlement["observation"]["outcome"] == "failed"
    assert result.settlement["capture"] is None
    requests = list(anthropic.requests)
    assert anthropic.reopen().reconcile(anthropic.binding).settlement == result.settlement
    assert anthropic.requests == requests


def test_exact_observation_replays_after_crash_with_accounting(anthropic, monkeypatch):
    anthropic.reach_author()
    anthropic.metered()

    def crash(*args, **kwargs):
        raise RuntimeError("crash after observation")

    with monkeypatch.context() as transient:
        transient.setattr(AnthropicCarrier, "_capture", crash)
        with pytest.raises(RuntimeError, match="crash after observation"):
            anthropic.dispatch()
    original = list(anthropic.requests)
    anthropic.session = layered.LayeredSession.open(anthropic.session.locator)
    job = anthropic.reopen().reconcile(anthropic.binding)
    assert job.settlement["observation"]["outcome"] == "completed"
    assert job.settlement["capture"] is not None
    assert anthropic.requests == original
    row = anthropic.ledger.status(anthropic.account_key(job.launch), input_sha256=document_digest("launch", job.launch))
    assert row["state"] == "settled" and row["estimated_micros"] == 62


@pytest.mark.parametrize("metered", [False, True])
def test_terminal_observation_after_physical_deadline_settles_without_admission(anthropic, monkeypatch, metered):
    assert _late_terminal_recovery(anthropic, monkeypatch, metered).settlement["capture"] is None


def test_workspace_identity_and_workload_are_bound_before_credential_access(tmp_path):
    """Building a scoped peer neither reads credentials nor guesses another workload."""
    def forbidden(*args):
        pytest.fail("Context and peer construction must not resolve credentials")

    selectors = tuple((name, "claude-" + name) for name in ("light", "standard", "heavy", "research"))
    context = AnthropicLaunchContext(tmp_path, "wrkspc_fixture", selectors, InjectedSecrets(forbidden))
    assert context.project_id == context.workspace_id == "wrkspc_fixture"
    assert context.organization_id is None
    assert context.model_for("research") == "claude-research"
    assert context.model_for("light") == "claude-light"
    with pytest.raises(KeyError):
        context.model_for("unconfigured")
    peer = AnthropicLaunchContext.peer(context, forbidden)
    assert isinstance(peer, _MessagesPeer) and peer.context is context


def test_protected_credentials_and_rejected_http_operations(tmp_path, monkeypatch):
    absent = AnthropicLaunchContext(tmp_path, "wrkspc_fixture", "claude-fixture", InjectedSecrets(lambda _: None))
    with pytest.raises(CarrierError, match="ANTHROPIC_CREDENTIAL_UNAVAILABLE"):
        absent.secret(0)
    with pytest.raises(CarrierError, match="INVALID_ANTHROPIC_CONFIGURATION"):
        replace(absent, workspace_id="https://invalid")
    with pytest.raises(CarrierError, match="INVALID_ANTHROPIC_LIMITS"):
        replace(absent, max_requests=0)
    context = replace(absent, secret_store=InjectedSecrets(lambda _: Secret(_KEY, 100)))
    assert _KEY not in repr(context)
    peer = context.peer(lambda: 10)
    responses = [(200, {"input_tokens": 1}, {}), (429, {"error": {"type": "rate_limit_error"}}, {"retry-after": "999"}),
                 (200, {"echo": _KEY}, {}), (200, {"echo": _KEY}, {"escaped": True})]
    original = httpx2.AsyncClient

    def handler(request):
        status, body, headers = responses.pop(0)
        if headers.pop("escaped", False):
            return httpx2.Response(status, content=json.dumps(body).replace("-", "\\u002d").encode(),
                                   headers={"request-id": "req_fixture"})
        return httpx2.Response(status, json=body, headers=headers | {"request-id": "req_fixture"})

    monkeypatch.setattr(httpx2, "AsyncClient", lambda **kwargs: original(transport=httpx2.MockTransport(handler), **kwargs))

    def exchange(operation):
        return peer.request(operation, body={}, response_id=None, correlation="fixture", deadline=time.monotonic() + 5)

    assert json.loads(exchange("count")[0]) == {"input_tokens": 1}
    with pytest.raises(_ProviderFailure, match="rate-limited") as limited:
        exchange("count")
    assert not limited.value.retryable
    with pytest.raises(_ProviderFailure, match="credential-echo") as echoed:
        exchange("create")
    assert _KEY not in str(echoed.value)
    with pytest.raises(_ProviderFailure, match="credential-echo") as escaped:
        exchange("create")
    assert _KEY not in str(escaped.value)
    with pytest.raises(_ProviderFailure, match="identity"):
        exchange("retrieve")
    assert not responses


@pytest.mark.parametrize("usage", [None, {"input_tokens": -1, "output_tokens": 1},
                                  {"input_tokens": 1, "output_tokens": 1, "cache_read_input_tokens": "1"}])
def test_invalid_usage_remains_unknown(usage):
    assert _usage({"usage": usage}) is None


def test_null_cache_breakdown_is_not_invented():
    assert _usage({"usage": {"input_tokens": 5, "output_tokens": 2, "cache_read_input_tokens": None}}) == {
        "input_tokens": 5, "output_tokens": 2, "total_tokens": 7}


def test_exact_request_limit_without_remote_cancel_reservation(anthropic):
    job = anthropic.jobs.get(anthropic.binding)
    _, before = anthropic.controller._carrier(job)
    anthropic.context = replace(anthropic.context, max_requests=4)
    anthropic.controller = anthropic.reopen()
    _, after = anthropic.controller._carrier(job)
    assert before.allowance_sha256() != after.allowance_sha256()
    result = anthropic.dispatch()
    assert result.settlement["observation"]["outcome"] == "completed"
    assert [operation for operation, _ in anthropic.requests] == ["count", "create", "count", "create"]


def test_tool_limit_prevents_continuation(anthropic):
    anthropic.context = replace(anthropic.context, max_tool_calls=0)
    anthropic.controller = anthropic.reopen()
    result = anthropic.dispatch()
    assert result.settlement["observation"]["outcome"] == "failed"
    assert result.settlement["observation"]["usage"]["request"] == 2
    assert result.settlement["capture"] is None
