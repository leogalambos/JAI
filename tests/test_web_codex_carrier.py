# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Exercise the local daemon and carrier join through the actual native Store and scripted RPC."""

from contextlib import contextmanager, nullcontext
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import sys
import time

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".ai/setup/web"))

from carrier.codex import CARRIER, CodexCarrier, CodexLaunchContext
from carrier.native_base import TOOLS, JobLease, NativeCarrierBase, Qualification
from carrier.native_limits import NativeExecutionLimits
from carrier.contracts import CarrierError, document_digest, job_handle, protocol_pins
from carrier.service import IssuedLaunch
from daemon.jobs import new_job, transition
from inventory import compile_inventory
import ir
from test_governed_codex_carrier import AppServer, carrier as native
from test_governed_native_batches import _finish_offered, _layer_session, _role_result, layered
from test_web_assurance import _scenario, _sha


@pytest.fixture(scope="module")
def inventory():
    return compile_inventory(ROOT)


class SubscriptionPeer(AppServer):
    """Script the read-only App Server acknowledgment and one selected turn."""

    interface_version = "codex-fixture/1"

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.account_response = {
            "account": {"type": "chatgpt", "email": None, "planType": "plus", "workspaceName": None},
            "userId": "fixture-user", "requiresOpenaiAuth": True,
            "workspaceRouting": {"chatgptAccountId": "fixture-account", "backendOrigin": "https://chatgpt.com",
                                 "accountRoutingOverride": "NO_CONSTRAINT"},
        }
        self.account_reads = []
        self.account_error = None
        self.turn_error = None

    @contextmanager
    def open(self, *, deadline=None):
        yield self

    def call(self, method, params, deadline, observe=None):
        if method == "account/read":
            assert params == {"refreshToken": False}
            self.account_reads.append(method)
            if self.account_error is not None:
                raise self.account_error
            return self.account_response
        if method == "account/rateLimits/read":
            pytest.fail("Native admission and recovery must work without the allowance endpoint.")
        if method == "turn/interrupt":
            self.methods.append(method)
            assert params == {"threadId": self.thread, "turnId": self.turn}
            return {}
        response = super().call(method, params, deadline, observe)
        if method == "thread/start":
            assert params["allowProviderModelFallback"] is False
            if params.get("serviceTier") is not None:
                assert params["serviceTier"] == "default"
            response["thread"].update(turns=[], ephemeral=False, historyMode="legacy")
            response.update(model=params["model"], modelProvider="openai", cwd=str(self.directory),
                            runtimeWorkspaceRoots=[str(self.directory)], instructionSources=[],
                            reasoningEffort=params.get("config", {}).get("model_reasoning_effort"),
                            serviceTier="default")
        if method == "turn/start":
            if self.turn_error is not None:
                self.history[0]["error"] = {"codexErrorInfo": self.turn_error}
            self.frames.insert(0, {"id": 101, "method": "item/tool/call", "params": {
                "threadId": self.thread, "turnId": self.turn, "tool": native.TOOL,
                "arguments": {"request": {"id": "test-effect", "operation": "propose"}},
            }})
            self.frames.insert(-1, {"method": "thread/tokenUsage/updated", "params": {
                "threadId": self.thread, "turnId": self.turn, "tokenUsage": {"total": {
                    "totalTokens": 14, "inputTokens": 10, "outputTokens": 4,
                    "cachedInputTokens": 2, "reasoningOutputTokens": 1,
                }},
            }})
        return response

    def receive(self, deadline):
        if self.before_frame is not None:
            action, self.before_frame = self.before_frame, None
            action()
        return super().receive(deadline)


class Boundary:
    """Hold an actual native singleton plus a controlled local daemon lease and assurance resolver."""

    def __init__(self, base, inventory, monkeypatch, *, reviewer=False, worker_content=False,
                 scoped_selection=False):
        self.base = base
        self.inventory = inventory
        self.now = int(time.time())
        self.issued_at = self.now
        self.ledger = base / "journal"
        self.ledger.mkdir(mode=0o700)
        if reviewer or worker_content:
            self.session, _ = layered.LayeredSession.create(
                self.ledger, "native-singleton" if worker_content else "native-reviewer",
                b"Describe and independently assess a synthetic backup service." if worker_content
                else b"Independently assess one synthetic backup-service answer.",
                "codex", "backup", single_member=True, entry_question="what")
            for _ in range(5 if reviewer else 3):
                _finish_offered(self.session, self.session.next())
        else:
            self.session = _layer_session(self.ledger, single_member=True, aggregate_limit_ms=None)
        if worker_content or scoped_selection:
            self.session.enable_worker_content()
        offered = self.session.next()
        self.invocation = offered["invocation_id"]
        self.prepared = offered["prepared"]
        self.prompt = self.prepared["invocation"]["arguments"]["message"].encode()
        home, codex_home, workspace = (base / name for name in ("home", "codex-home", "workspace"))
        for path in (home, codex_home, workspace):
            path.mkdir(mode=0o700)
        binary = base / "codex-test-bin"
        binary.write_bytes(b"synthetic executable identity, never run")
        binary.chmod(0o700)
        self.context = CodexLaunchContext(binary, sha256(binary.read_bytes()).hexdigest(),
                                          SubscriptionPeer.interface_version, home, codex_home, workspace,
                                          _sha("fixture-account"))
        self.peer = SubscriptionPeer(workspace, self.prepared, malformed=reviewer or worker_content)
        self.peer.before_frame = None
        self.peer.role_reads = ("software-engineer",)
        if reviewer:
            packet = self.prepared["members"][0]["packet"]
            self.peer.prepare_roles = None
            self.peer.role_reads = ()
            self.peer.final["text"] = self.peer.raw = native.json.dumps({
                "format": "jai.semantic-return/1", "results": [_role_result(self.session, packet)],
            })
        self.peer.instance_id = "fixture-instance"

        class FixtureStdio(type):
            def __instancecheck__(cls, instance):
                return instance is self.peer

        class PeerFactory(metaclass=FixtureStdio):
            def __new__(cls, *args, **kwargs):
                return self.peer

        monkeypatch.setattr(native, "Stdio", PeerFactory)
        state = transition(new_job(), "ready", now=self.now)
        state = transition(state, "assign", now=self.now)
        self.token = "a" * 32
        self.envelope = transition(state, "start", now=self.now, token=self.token, ttl=20)
        self.witness = lambda facts: None
        self.adapter = self.make()
        view, = self.prepared["model_view"]["members"]
        member, = self.prepared["members"]
        request, _ = _scenario("B1", "jai_dispatch", "native")
        self.launch = {
            "schema_version": "jai-web-carrier-launch/1", "carrier": CARRIER,
            **{name: request[name] for name in ("tenant", "engagement", "revision", "object")},
            "caller": "test-actor", "project": "test-project", "job": "fixture-job", "attempt": 1,
            "assignment": dict(member["assignment"]), "work_context": dict(member["context"]),
            "responsibility": view["responsibility"], "invocation_sha256": self.adapter.invocation_sha256(),
            "context_sha256": sha256(self.prompt).hexdigest(),
            "protocol": protocol_pins(inventory), "model": self.adapter.capabilities()["models"][0],
            "permissions": {"workspace": "read-only", "tools": TOOLS}, "deadline": self.now + 15,
            "budget": {"mode": "native-local", "allowance_sha256": self.adapter.allowance_sha256()},
        }
        self.handle = job_handle(self.launch)

    def lease(self):
        return JobLease(**{key: self.launch[key] for key in
                          ("tenant", "caller", "project", "engagement", "job", "revision")},
                        state=self.envelope.copy())

    def request(self, operation):
        request, _ = _scenario("B1", operation, "native")
        return request | {"opt_in": True, "payload_sha256": document_digest("launch", self.launch)}

    def resolve(self, request):
        _, facts = _scenario("B1", request["operation"], "native")
        facts["scope"].update(source=self.inventory["package"]["source_sha256"],
                              policy=self.inventory["sources"][".ai/runtime/policy.json"]["sha256"],
                              carrier=document_digest("capabilities", self.adapter.capabilities()))
        facts["carrier"]["assignment"] = self.launch["assignment"]["version_id"]
        facts["policy"]["digest"] = facts["scope"]["policy"]
        for witness in facts["evidence"]:
            witness.update(scope=facts["scope"], observed_at=self.issued_at - 1, expires_at=self.issued_at + 40)
        self.witness(facts)
        return IssuedLaunch(document_digest("launch", self.launch), facts)

    def make(self, **overrides):
        options = dict(session=self.session, invocation=self.invocation, launch_context=self.context,
                       inventory=self.inventory, read_job=self.lease, hold_job=lambda: nullcontext(self.lease()),
                       lease_token=self.token,
                       max_tokens=5000, max_reworks=0, expires_at=self.issued_at + 30,
                       request=self.request, resolve=self.resolve, clock=lambda: self.now)
        return CodexCarrier(**(options | overrides))

    def start(self):
        """Pass the original request and isolated native bytes through carrier."""
        return self.adapter.launch(self.handle, self.launch, self.prompt, permit_until=self.issued_at + 15)


@pytest.fixture
def bound(tmp_path, inventory, monkeypatch):
    return Boundary(tmp_path, inventory, monkeypatch)


@pytest.mark.parametrize('preparation, expected', [('matching', 'returned'), ('missing', 'quarantined'),
                                                   ('different', 'quarantined')])
def test_scoped_selection_binds_host_identity_and_replays(tmp_path, inventory, monkeypatch, preparation, expected):
    boundary = Boundary(tmp_path, inventory, monkeypatch, scoped_selection=True)
    prepared = boundary.prepared
    output = prepared['worker_content_schema']
    from jsonschema import Draft202012Validator
    work = json.loads(boundary.peer.raw)['results'][0]
    work.pop('member')
    work.pop('kind')
    assert Draft202012Validator(output).is_valid({'work': work})
    assert not Draft202012Validator(output).is_valid({'work': {**work, 'member': 'foreign'}})
    assert not Draft202012Validator(output).is_valid({'work': {**work, 'selection_receipt': '0' * 16}})
    assert 'member_semantic_contract' not in prepared['model_view']['return']['rule']
    boundary.peer.raw = boundary.peer.final['text'] = json.dumps({'work': work})
    if preparation == 'missing':
        boundary.peer.prepare_roles = None
    elif preparation == 'different':
        boundary.peer.prepare_roles = ['requirements-engineer']
    assert boundary.start()['outcome'] == ('completed' if expected == 'returned' else 'failed')
    receipt = native.read_scoped_receipt(boundary.adapter._directory, boundary.invocation, boundary.handle)
    assert json.loads(receipt['raw'])['work']['specialties'] == work['specialties']
    session = type(boundary.session).open(boundary.session.locator)
    assert session.status(boundary.invocation)['members'][0]['state'] == expected
    assert session.prepare(boundary.invocation)['worker_content_schema'] == output


@pytest.mark.parametrize("role, outcome", [
    ("author", "admitted"), ("reviewer", "admitted"),
    ("reviewer", "admitted-finding"),
    ("author", "professional-block"), ("author", "foreign-member"), ("author", "wrong-start-schema"),
    ("reviewer", "unknown-criterion"),
])
def test_scoped_worker_content_is_projected_and_replayed(tmp_path, inventory, monkeypatch, role, outcome):
    boundary = Boundary(tmp_path, inventory, monkeypatch, reviewer=role == "reviewer", worker_content=True)
    member_view, = boundary.prepared["model_view"]["members"]
    essentials = member_view["resources"]["work_essentials"]
    raw_essentials = boundary.session.store._blob(essentials["handle"].removeprefix("resource:"))
    exact = json.loads(raw_essentials)
    member = boundary.prepared["members"][0]
    assignment = boundary.session.store.read().resolve(member["assignment"], "assignment")
    assert exact["assignment_criteria"] == assignment["criteria"]
    criteria = next(row for row in member["packet"]["manifest"] if row["ref"] == assignment["criteria"])
    assert any(row["ref"] == criteria["ref"] and row["criteria"] == criteria["record"]["criteria"]
               for row in exact["records"])
    assert exact["selected_instructions"]
    if role == "reviewer":
        assert exact["assessment_basis"] == member["packet"]["assessment_basis"]
        assert any(row["ref"] == exact["assessment_basis"]["subject"] for row in exact["records"])

    def request_essentials():
        boundary.peer.frames.insert(0, {"id": 102, "method": "item/tool/call", "params": {
            "threadId": boundary.peer.thread, "turnId": boundary.peer.turn, "tool": native.TOOL,
            "arguments": {"request": {"id": "essential-work", "operation": "read",
                                       "handle": essentials["handle"]}}}})

    boundary.peer.before_frame = request_essentials
    if role == "author":
        content = {"materials": [{"text": "Actual scoped answer."}], "display_summary": "Scoped answer.",
                   "evidence": None, "limitations": None}
    else:
        content = {"verdict": "supported", "rationale": "The exact candidate meets its criterion.",
                   "findings": None, "conditions": None}
    if outcome == "professional-block":
        content = {"blocked_on": "missing_input", "blocked_reason": "An independent source is unavailable."}
    elif outcome == "foreign-member":
        content["member"] = "member:foreign"
    elif outcome == "wrong-start-schema":
        bind = native._bind

        def bind_wrong_schema(session, invocation, receipt):
            bind(session, invocation, {**receipt, "output_schema_sha256": "0" * 64})

        monkeypatch.setattr(native, "_bind", bind_wrong_schema)
    elif outcome in {"admitted-finding", "unknown-criterion"}:
        content["verdict"] = "rework_required"
        content["findings"] = [{"criterion_id": "unit" if outcome == "admitted-finding" else "unissued",
                                "observation": "The answer omits a requirement.",
                                "display_summary": "Omitted requirement.", "materials": [{"text": "Required detail"}],
                                "evidence": None, "limitations": None}]
    raw = json.dumps({"work": content})
    boundary.peer.raw = boundary.peer.final["text"] = raw
    boundary.peer.prepare_roles = None
    accepted = outcome in {"admitted", "admitted-finding"}
    assert boundary.start()["outcome"] == ("completed" if accepted else "failed")
    receipt = native.read_scoped_receipt(boundary.adapter._directory, boundary.invocation, boundary.handle)
    replies = {item["id"]: item for item in boundary.peer.sent}
    assert replies[102]["result"]["contentItems"][1]["text"].encode() == raw_essentials
    assert receipt["raw"] == raw and receipt["capture"]["structured_projection"] == "codex-worker-content/1"
    session = type(boundary.session).open(boundary.session.locator)
    state = session.store.read()
    status = session.status(boundary.invocation)
    member, = status["members"]
    run = state.resolve(member["context"], "context")["run_id"]
    semantic = state.run_details[run]["semantic_capture"]
    assert state.invocations[boundary.invocation]["raw_return_blob_id"] == native.lc.blob(raw.encode())
    assert session.prepare(boundary.invocation)["worker_content_schema"] == boundary.prepared["worker_content_schema"]
    if accepted:
        assert member["state"] == "returned"
        assert semantic["encoded_return_blob_id"] and semantic["error"] is None
        if outcome == "admitted-finding":
            encoded = json.loads(session.store._blob(semantic["encoded_return_blob_id"]))
            finding, = [proposal for proposal in encoded["records"]
                        if proposal["record"].get("product_kind") == "finding"]
            assert finding["logical_id"].endswith(":finding:0")
    else:
        assert member["state"] == "quarantined" and semantic["encoded_return_blob_id"] is None
        expected = {"professional-block": "owner-blocked",
                    "wrong-start-schema": "differs from the original carrier start"}
        assert expected.get(outcome, "worker-content-schema") in semantic["error"]


def test_unbound_recovery_confirms_and_replays_the_exact_native_stop(bound):
    with NativeCarrierBase.unbound_recovery(bound.adapter) as confirm:
        proof = confirm()
    _, physical = bound.session._invocation(bound.invocation)
    assert physical["state"] == "cancelled"
    assert proof == {
        "invocation_sha256": bound.adapter.invocation_sha256(),
        "capture_blob_id": physical["capture_blob_id"],
        "reason": "permission-ended",
    }
    head = bound.session.store.read().head
    with NativeCarrierBase.unbound_recovery(bound.adapter) as confirm:
        assert confirm() == proof
    assert bound.session.store.read().head == head
    assert bound.peer.methods == []


def test_unbound_recovery_does_not_replace_a_different_native_stop(bound):
    bound.session.stop(bound.invocation, {"state": "not-dispatched", "reason": "deadline"})
    head = bound.session.store.read().head
    with bound.adapter.unbound_recovery() as confirm:
        assert confirm() is None
    assert bound.session.store.read().head == head
    assert bound.peer.methods == []


def test_unbound_recovery_declines_when_a_dispatch_intent_exists(bound):
    native._save(bound.adapter._intent, {"possible": "native effect"})
    head = bound.session.store.read().head
    with bound.adapter.unbound_recovery() as confirm:
        assert confirm() is None
    assert bound.session.store.read().head == head
    assert bound.session.status(bound.invocation)["state"] == "prepared"
    assert bound.peer.methods == []


def test_prepare_launch_binds_server_issued_context_and_current_job(bound):
    launch, prompt = bound.adapter.prepare_launch(object_id=bound.launch["object"],
                                                  deadline=bound.launch["deadline"])
    assert launch == bound.launch
    assert prompt == bound.prompt
    assert bound.adapter.prepared_prompt() == bound.prompt
    assert not bound.adapter.requires_reconciliation(bound.handle)
    _, physical = bound.session._invocation(bound.invocation)
    assert not bound.adapter.admission_claim(physical, bound.handle)
    assert bound.peer.account_reads == []
    with pytest.raises(CarrierError, match="NATIVE_ALLOWANCE_EXHAUSTED"):
        bound.adapter.prepare_launch(object_id=launch["object"], deadline=bound.now)


def test_subscription_route_pins_executable_and_cleans_environment(bound, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "synthetic-should-not-forward")
    args = []
    with monkeypatch.context() as patch:
        patch.setattr(native, "Stdio", lambda *a, **k: args.append((a, k)))
        CodexLaunchContext.peer(bound.context)
    assert args[0][0] == (bound.context.binary, bound.context.workspace)
    assert args[0][1]["quiet"] is True
    assert set(args[0][1]["env"]) == {"HOME", "CODEX_HOME", "PATH"}
    assert args[0][1]["env"]["CODEX_HOME"] == str(bound.context.codex_home)
    assert "OPENAI_API_KEY" not in args[0][1]["env"]
    assert 'forced_login_method="chatgpt"' in args[0][1]["config"]
    assert 'model_provider="openai"' in args[0][1]["config"]
    assert 'chatgpt_base_url="https://chatgpt.com/backend-api/"' in args[0][1]["config"]
    with pytest.raises(CarrierError, match="INVALID_NATIVE_LAUNCH_CONTEXT") as rejected:
        CodexLaunchContext.peer(replace(bound.context, binary_sha256="0" * 64))
    assert rejected.value.code == "INVALID_NATIVE_LAUNCH_CONTEXT"
    assert len(args) == 1
    CodexLaunchContext.verify_peer(bound.context, bound.peer, 1)
    assert bound.peer.account_reads == ["account/read"]
    assert bound.peer.methods == []


def test_subscription_peer_rejects_interface_and_account_before_a_turn(bound):
    """An incompatible interface must not even perform the read-only account lookup."""
    incompatible = replace(bound.context, interface_version="foreign")
    with pytest.raises(CarrierError, match="NATIVE_INTERFACE_MISMATCH") as mismatch:
        CodexLaunchContext.verify_peer(incompatible, bound.peer, 1)
    assert mismatch.value.code == "NATIVE_INTERFACE_MISMATCH"
    assert bound.peer.account_reads == []
    bound.peer.account_response["workspaceRouting"]["chatgptAccountId"] = "foreign"
    with pytest.raises(CarrierError, match="NATIVE_SUBSCRIPTION_UNCONFIRMED") as denied:
        CodexLaunchContext.verify_peer(bound.context, bound.peer, 1)
    assert denied.value.code == "NATIVE_SUBSCRIPTION_UNCONFIRMED"
    assert bound.peer.account_reads == ["account/read"]
    assert not bound.adapter._intent.exists()
    assert bound.peer.methods == []


@pytest.mark.parametrize("plan", [None, "changed-plan"])
def test_native_launch_uses_workspace_identity_without_billing_facts(bound, plan):
    bound.peer.account_response["account"]["planType"] = plan
    result = bound.start()
    assert result["outcome"] == "completed"
    assert bound.peer.account_reads == ["account/read"]
    assert bound.peer.methods.count("turn/start") == 1


@pytest.mark.parametrize("change", [
    {"account": {"type": "apiKey"}},
    {"requiresOpenaiAuth": False},
    {"workspaceRouting": None, "userId": "fixture-account"},
    {"workspaceRouting": {"chatgptAccountId": "foreign", "backendOrigin": "https://chatgpt.com"}},
    {"workspaceRouting": {"chatgptAccountId": "fixture-account", "backendOrigin": "https://foreign.invalid"}},
])
def test_subscription_requires_matching_chatgpt_workspace_before_intent(bound, change):
    bound.peer.account_response.update(change)
    with pytest.raises(CarrierError, match="SUBSCRIPTION_UNCONFIRMED"):
        bound.start()
    assert bound.peer.account_reads == ["account/read"]
    assert bound.adapter.status(bound.handle) is None
    assert not bound.adapter._intent.exists()
    assert "turn/start" not in bound.peer.methods


def test_preflight_outage_leaves_no_intent_and_allows_explicit_restart(bound):
    bound.peer.account_error = native.CarrierDeadline("fixture response deadline")
    with pytest.raises(CarrierError, match="NATIVE_PROVIDER_UNAVAILABLE"):
        bound.start()
    assert bound.adapter.status(bound.handle) is None
    assert not bound.adapter._intent.exists()
    assert bound.peer.methods == []

    bound.peer.account_error = None
    assert bound.start()["outcome"] == "completed"
    assert bound.peer.methods.count("turn/start") == 1


def test_preflight_does_not_spend_an_expired_launch_permit(bound, monkeypatch):
    call = bound.peer.call

    def account_reply_at_cutoff(method, params, deadline, observe=None):
        response = call(method, params, deadline, observe)
        if method == "account/read":
            bound.now = bound.launch["deadline"]
        return response

    monkeypatch.setattr(bound.peer, "call", account_reply_at_cutoff)
    with pytest.raises(CarrierError, match="NATIVE_ALLOWANCE_EXHAUSTED"):
        bound.start()
    assert not bound.adapter._intent.exists()
    assert bound.peer.methods == []


def test_native_attempt_uses_exact_issued_singleton_and_rejects_altered_state(bound):
    """Derive the attempt from the journal, never from a caller-selected physical state."""
    state, physical = bound.session._invocation(bound.invocation)
    limits = NativeExecutionLimits(max_attempts=1)
    assert NativeExecutionLimits.attempt(limits, state, physical) == bound.launch["attempt"] == 1
    with pytest.raises(CarrierError, match="NATIVE_ASSIGNMENT_MISMATCH"):
        NativeExecutionLimits.attempt(limits, state, {**physical, "state": "running"})
    assert bound.session.status(bound.invocation)["state"] == "prepared"
    assert bound.peer.methods == []


def test_launch_requires_server_derived_attempt(bound):
    bound.launch["attempt"] = 2
    with pytest.raises(CarrierError, match="NATIVE_ATTEMPT_MISMATCH"):
        bound.adapter.launch(job_handle(bound.launch), bound.launch, bound.prompt,
                             permit_until=bound.now + 5)
    assert not bound.adapter._intent.exists()
    assert bound.peer.account_reads == []


@pytest.mark.parametrize("reason", ["rateLimitExceeded", "usageLimitExceeded", "serverOverloaded", "badRequest"])
def test_recorded_provider_failure_replays_without_redispatch(bound, reason):
    bound.peer.status = "failed"
    bound.peer.turn_error = reason
    outcome = bound.start()
    assert outcome["outcome"] == "failed"
    assert outcome["failure"] == "unavailable"
    assert bound.adapter.capture(bound.handle) is None
    assert bound.make().reconcile(bound.handle) == outcome
    assert bound.start() == outcome
    assert bound.peer.methods.count("turn/start") == 1


@pytest.mark.parametrize("method, error", [
    ("thread/start", native.CarrierError("App Server disconnected")),
    ("mcpServerStatus/list", native.RpcDenied("mcpServerStatus/list", {"code": -32603})),
])
def test_worker_preparation_failure_commits_exact_no_dispatch(bound, monkeypatch, method, error):
    call = bound.peer.call

    def unavailable(name, params, deadline, observe=None):
        if name == method:
            bound.peer.methods.append(name)
            raise error
        return call(name, params, deadline, observe)

    monkeypatch.setattr(bound.peer, "call", unavailable)
    with pytest.raises(CarrierError, match="NATIVE_PROVIDER_UNAVAILABLE"):
        bound.start()
    receipt = bound.adapter._native_receipt(bound.adapter._record(bound.handle))
    assert receipt["stage"] == "not-dispatched"
    assert receipt["capture"] == {"state": "not-dispatched", "reason": "provider-unavailable"}
    assert "turn" not in receipt and "app_server_usage" not in receipt
    status = bound.session.status(bound.invocation)
    assert status["state"] == "cancelled" and status["handle"] is None
    assert bound.adapter.capture(bound.handle) is None
    for read in (lambda: bound.adapter.status(bound.handle),
                 lambda: bound.make().reconcile(bound.handle), bound.start):
        with pytest.raises(CarrierError, match="NATIVE_PROVIDER_UNAVAILABLE"):
            read()
    assert bound.peer.methods.count(method) == 1
    assert bound.peer.account_reads == ["account/read"]
    assert "turn/start" not in bound.peer.methods


def test_reconcile_commits_preparation_stop_from_receipt_without_provider(bound, monkeypatch):
    call = bound.peer.call

    def unavailable(method, params, deadline, observe=None):
        if method == "thread/start":
            raise native.CarrierError("App Server disconnected")
        return call(method, params, deadline, observe)

    def crash(*args, **kwargs):
        raise RuntimeError("interrupted before native stop")

    monkeypatch.setattr(bound.peer, "call", unavailable)
    with monkeypatch.context() as patch:
        patch.setattr(bound.session, "stop", crash)
        with pytest.raises(RuntimeError, match="interrupted before native stop"):
            bound.start()
    assert bound.adapter.status(bound.handle) is None
    assert bound.session.status(bound.invocation)["state"] == "prepared"

    def unreachable(*args, **kwargs):
        pytest.fail("A durable no-dispatch receipt must be replayed locally.")

    monkeypatch.setattr(CodexLaunchContext, "peer", unreachable)
    with pytest.raises(CarrierError, match="NATIVE_PROVIDER_UNAVAILABLE"):
        bound.make().reconcile(bound.handle)
    assert bound.session.status(bound.invocation)["state"] == "cancelled"
    resume = bound.session.next()
    assert resume["status"] == "invoke"
    assert resume["invocation_id"] != bound.invocation
    renewed = bound.make(invocation=resume["invocation_id"])
    launch, _ = renewed.prepare_launch(object_id=bound.launch["object"], deadline=bound.launch["deadline"])
    assert launch["attempt"] == 2


def test_legacy_intent_binding_replays_without_allowance_read(bound):
    bound.context = replace(bound.context, plan_type="plus", included_only=True)
    bound.adapter = bound.make()
    expected = bound.start()
    row = native._decode(bound.adapter._intent.read_bytes())
    row.pop("intent_sha256")
    row["host_sha256"] = bound.adapter._binding_pin(legacy=True)
    native._save(bound.adapter._intent, row | {"intent_sha256": sha256(ir.encode(row)).hexdigest()})
    assert bound.make().reconcile(bound.handle)["outcome"] == expected["outcome"]
    assert bound.peer.account_reads == ["account/read"]
    assert bound.peer.methods.count("turn/start") == 1


def test_exact_scope_carrier_round_trip(bound):
    """Admit one observed synthetic protocol turn through the genuine native validator."""
    assert bound.adapter.status(bound.handle) is None
    outcome = bound.start()
    assert outcome["outcome"] == "completed"
    assert outcome["usage"]["input_tokens"] == 10 and outcome["usage"]["output_tokens"] == 4
    capture = bound.adapter.capture(bound.handle)
    assert capture["observation_id"] == outcome["id"]
    assert capture["result_sha256"] == sha256(bound.peer.raw.encode()).hexdigest()
    assert bound.adapter.status("0" * 64) is None
    assert bound.start() == bound.make().reconcile(bound.handle) == outcome
    assert bound.peer.methods.count("turn/start") == 1
    assert any(msg.get("error") or not msg["result"]["success"] for msg in bound.peer.sent)


@pytest.mark.parametrize("changes", [
    {"responsibility": "reviewer"},
    {"context_sha256": "0" * 64},
    {"invocation_sha256": "0" * 64},
    {"budget": {"mode": "native-local", "allowance_sha256": "0" * 64}},
    {"permissions": {"workspace": "assigned-workspace", "tools": TOOLS}},
    {"work_context": {"engagement": "foreign", "scope": "default",
                      "logical_id": "foreign", "version_id": "0" * 64}},
])
def test_changed_native_inputs_fail_before_effect(bound, changes):
    """The trusted request cannot make a fabricated native identity applicable."""
    bound.launch.update(changes)
    with pytest.raises(CarrierError):
        bound.adapter.launch(job_handle(bound.launch), bound.launch, bound.prompt,
                             permit_until=bound.now + 5)
    assert bound.peer.methods == []


def test_expired_evidence_and_stale_lease_fail_before_effect(bound):
    """Resolve authorization and exact local daemon lease at the effect boundary."""
    bound.witness = lambda facts: facts.update(evidence=[])
    with pytest.raises(CarrierError):
        bound.start()
    bound.witness = lambda facts: None
    bound.now += 20
    # Keep the assurance facts current to isolate the local daemon lease failure.
    bound.launch["deadline"] = bound.now + 2
    bound.handle = job_handle(bound.launch)
    with pytest.raises(CarrierError):
        bound.start()
    assert bound.peer.methods == []


@pytest.mark.parametrize("fault", ["after_send", "after_ack"])
def test_restart_reconciles_exact_turn_without_duplicate(bound, fault):
    """An acknowledged or ambiguous send can only observe its original thread."""
    bound.peer.interrupt = fault
    assert bound.start()["outcome"] in {"running", "unresolved"}
    bound.peer.interrupt = None
    # The original stream, model continuity and usage are incomplete.
    outcome = bound.make().reconcile(bound.handle)
    assert outcome["outcome"] == "cancelled"
    assert outcome["usage_final"] is False
    assert bound.adapter.capture(bound.handle) is None
    assert bound.peer.methods.count("turn/start") == 1
    assert "thread/read" in bound.peer.methods


def test_committed_intent_without_transport_never_relaunches(bound, monkeypatch):
    """A crash after carrier intent and before a native receipt retains uncertainty."""
    def crash(*args, **kwargs):
        raise RuntimeError("controlled crash before carrier")
    with monkeypatch.context() as patch:
        patch.setattr(bound.adapter, "_drive", crash)
        with pytest.raises(RuntimeError, match="controlled crash"):
            bound.start()
    alias = layered.LayeredSession.open(bound.session.locator, config=bound.session.workflow.dispatcher.config)
    assert alias.locator != bound.session.locator
    reopened = bound.make(session=alias)
    assert reopened.launch(bound.handle, bound.launch, bound.prompt, permit_until=bound.now + 5) is None
    assert reopened.reconcile(bound.handle) is None
    assert not bound.peer.methods


def test_cancellation_fences_late_output(bound):
    """Keep the original provider terminal observation and deny its capture."""
    bound.peer.before_frame = lambda: bound.adapter.cancel(bound.handle)
    outcome = bound.start()
    assert outcome["outcome"] == "cancelled"
    assert bound.adapter.capture(bound.handle) is None
    assert bound.peer.methods.count("turn/start") == 1


def test_qualification_requires_exact_approval_and_never_exports_capture(bound):
    """Use a separate disposable enrollment with no production assurance override."""
    approval = Qualification("separate-test-owner-approval", bound.base,
                             document_digest("launch", bound.launch), bound.issued_at + 30)
    bound.adapter = bound.make(qualification=approval, request=None, resolve=None)
    assert bound.start()["outcome"] == "completed"
    assert bound.adapter.capture(bound.handle) is None


def test_reviewer_permissions_and_exact_subject(bound, tmp_path, inventory, monkeypatch):
    """Use a separate issued reviewer against a previously seeded synthetic candidate."""
    root = tmp_path / "independent-review"
    root.mkdir(mode=0o700)
    reviewer = Boundary(root, inventory, monkeypatch, reviewer=True)
    assert reviewer.launch["responsibility"] == "reviewer"
    packet, = (member["packet"] for member in reviewer.prepared["members"])
    before = reviewer.session.store.read()
    assignment = before.resolve(packet["assignment"], "assignment")
    subjects = list(assignment["inputs"])
    assert subjects
    result = reviewer.start()
    assert result["outcome"] == "completed"
    denial, = [frame for frame in reviewer.peer.sent if frame["id"] == 101]
    assert denial["result"]["success"] is False
    after = reviewer.session.store.read()
    assert after.resolve(packet["assignment"], "assignment")["inputs"] == subjects
    assert "test-effect" not in after.run_details[packet["run_id"]].get("broker_requests", {})
    assert reviewer.adapter.capture(bound.handle) is None


def test_native_intent_prevents_alias_relaunch(bound):
    """A fresh locator must find the same intent and original uncertain send."""
    bound.peer.interrupt = "after_send"
    assert bound.start()["outcome"] == "unresolved"
    alias = layered.LayeredSession.open(bound.session.locator, config=bound.session.workflow.dispatcher.config)
    assert alias.locator != bound.session.locator
    same = bound.make(session=alias)
    assert same.launch(bound.handle, bound.launch, bound.prompt,
                       permit_until=bound.now + 5)["outcome"] == "unresolved"
    assert bound.peer.methods.count("turn/start") == 1


def test_changed_persisted_cutoff_is_rejected(bound):
    """Detect corrupt intent before accepting stale or widened admission."""
    bound.start()
    row = native._decode(bound.adapter._intent.read_bytes())
    row["cutoff"] += 1
    native._save(bound.adapter._intent, row)
    with pytest.raises(CarrierError, match="NATIVE_CARRIER_INTEGRITY"):
        bound.adapter.reconcile(bound.handle)


def test_current_job_fence_controls_terminal_admission(bound):
    """An obsolete CAS lease at commit cannot admit otherwise valid output."""
    rotated = bound.envelope | {"lease_token": "b" * 32}
    bound.adapter = bound.make(hold_job=lambda: nullcontext(replace(bound.lease(), state=rotated)))
    outcome = bound.start()
    assert outcome["outcome"] == "cancelled"
    assert bound.adapter.capture(bound.handle) is None


def test_terminal_receipt_replays_without_opening_provider(bound, monkeypatch):
    """Recover a locally persisted final item after interruption before native admission."""
    with monkeypatch.context() as patch:
        def lost(*args, **kwargs):
            raise native.CarrierError("controlled admission interruption")
        patch.setattr(bound.session, "complete", lost)
        assert bound.start()["outcome"] == "unresolved"

    def unreachable(*args, **kwargs):
        pytest.fail("A durable terminal receipt must be replayed locally.")
    with monkeypatch.context() as patch:
        patch.setattr(CodexLaunchContext, "peer", unreachable)
        result = bound.adapter.reconcile(bound.handle)
    assert result["outcome"] == "completed"
    assert result["usage_final"] is False
    assert bound.adapter.capture(bound.handle) is not None
    assert bound.peer.methods.count("turn/start") == 1

def test_native_base_pins_invocation_allowance_and_read_only_capabilities(bound):
    """Distinguish a changed local allowance from the same immutable invocation."""
    adapter = bound.adapter
    capabilities = NativeCarrierBase.capabilities(adapter)
    assert capabilities['carrier'] == CARRIER and capabilities['kind'] == 'native'
    assert capabilities['tools'] == TOOLS
    assert capabilities['models'] == [bound.launch['model']]
    assert 'readonly-review' in capabilities['supports']
    launch, prompt = NativeCarrierBase.prepare_launch(
        adapter, object_id=bound.launch['object'], deadline=bound.launch['deadline'])
    assert launch == bound.launch
    assert prompt == NativeCarrierBase.prepared_prompt(adapter) == bound.prompt
    assert launch['context_sha256'] == sha256(prompt).hexdigest()
    assert NativeCarrierBase.invocation_sha256(adapter) == launch['invocation_sha256']
    assert NativeCarrierBase.allowance_sha256(adapter) == launch['budget']['allowance_sha256']
    changed = bound.make(max_tokens=4999)
    assert NativeCarrierBase.invocation_sha256(changed) == launch['invocation_sha256']
    assert NativeCarrierBase.allowance_sha256(changed) != launch['budget']['allowance_sha256']
    with pytest.raises(CarrierError, match='NATIVE_ASSIGNMENT_MISMATCH') as rejected:
        NativeCarrierBase.launch(changed, bound.handle, launch, prompt, permit_until=bound.now + 5)
    assert rejected.value.code == 'NATIVE_ASSIGNMENT_MISMATCH'
    assert bound.peer.methods == []
    assert bound.session.status(bound.invocation)['state'] == 'prepared'


def test_native_base_absent_intent_never_exposes_or_recreates_a_turn(bound):
    """Observe an unlaunched job without allowing any provider or journal effect."""
    adapter = bound.adapter
    before = bound.session.store.read().head
    _, physical = bound.session._invocation(bound.invocation)
    assert not NativeCarrierBase.admission_claim(adapter, physical, bound.handle)
    assert not NativeCarrierBase.requires_reconciliation(adapter, bound.handle)
    assert NativeCarrierBase.status(adapter, bound.handle) is None
    assert NativeCarrierBase.capture(adapter, bound.handle) is None
    assert NativeCarrierBase.confirmed_no_dispatch(adapter, bound.handle) is None
    assert NativeCarrierBase.cancel(adapter, bound.handle) is None
    assert NativeCarrierBase.reconcile(adapter, bound.handle) is None
    assert bound.peer.methods == []
    assert bound.session.store.read().head == before
    assert not adapter._intent.exists() and not adapter._cancel.exists()


def test_native_base_rejects_foreign_lease_without_touching_peer(bound):
    """A missing or wrongly typed lease cannot mint another launch envelope."""
    adapter = bound.make(read_job=lambda: None)
    before = bound.session.store.read().head
    with pytest.raises(CarrierError, match='NATIVE_JOB_SCOPE_MISMATCH'):
        NativeCarrierBase.prepare_launch(adapter, object_id=bound.launch['object'],
                                         deadline=bound.launch['deadline'])
    assert bound.session.store.read().head == before
    assert not adapter._intent.exists()
    assert bound.peer.methods == []
