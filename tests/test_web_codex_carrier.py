# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Exercise the local daemon and carrier join through the actual native Store and scripted RPC."""

from contextlib import contextmanager, nullcontext
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import sys
import time

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".ai/setup/web"))

from carrier.codex import CARRIER, TOOLS, CodexCarrier, CodexLaunchContext, JobLease, Qualification
from carrier.contracts import CarrierError, document_digest, job_handle, protocol_pins
from carrier.service import IssuedLaunch
from daemon.jobs import new_job, transition
from inventory import compile_inventory
from test_governed_codex_carrier import AppServer, carrier as native
from test_governed_native_batches import _finish_offered, _layer_session, _role_result, layered
from test_web_assurance import _scenario, _sha


@pytest.fixture(scope="module")
def inventory():
    return compile_inventory(ROOT)


class SubscriptionPeer(AppServer):
    """Script the read-only App Server acknowledgment and one selected turn."""

    interface_version = "codex-fixture/1"

    @contextmanager
    def open(self):
        yield self

    def call(self, method, params, deadline, observe=None):
        if method == "account/read":
            assert params == {"refreshToken": False}
            return {"account": {"type": self.account, "planType": "plus"},
                    "requiresOpenaiAuth": True}
        if method == "account/rateLimits/read":
            return {"ordinaryUsageAllowed": self.included, "accountId": "fixture-account"}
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

    def __init__(self, base, inventory, monkeypatch, *, reviewer=False):
        self.base = base
        self.inventory = inventory
        self.now = int(time.time())
        self.issued_at = self.now
        self.ledger = base / "journal"
        self.ledger.mkdir(mode=0o700)
        if reviewer:
            self.session, _ = layered.LayeredSession.create(
                self.ledger, "native-reviewer", b"Independently assess one synthetic backup-service answer.",
                "codex", "backup", single_member=True, entry_question="what")
            for _ in range(5):
                _finish_offered(self.session, self.session.next())
        else:
            self.session = _layer_session(self.ledger, single_member=True, aggregate_limit_ms=None)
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
                                          _sha("fixture-account"), "plus", True)
        self.peer = SubscriptionPeer(workspace, self.prepared, malformed=reviewer)
        self.peer.account = "chatgpt"
        self.peer.included = True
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


def test_subscription_route_rejects_ambiguous_account_and_executable(bound, monkeypatch):
    """Pin the exact client and require the included-only account observation."""
    monkeypatch.setenv("OPENAI_API_KEY", "synthetic-should-not-forward")
    args = []
    with monkeypatch.context() as patch:
        patch.setattr(native, "Stdio", lambda *a, **k: args.append((a, k)))
        bound.context.peer()
    assert args[0][1]["env"]["CODEX_HOME"] == str(bound.context.codex_home)
    assert "OPENAI_API_KEY" not in args[0][1]["env"]
    assert 'forced_login_method="chatgpt"' in args[0][1]["config"]
    with pytest.raises(CarrierError, match="INVALID_NATIVE_LAUNCH_CONTEXT"):
        replace(bound.context, binary_sha256="0" * 64).peer()
    bound.context.verify_peer(bound.peer, 1)
    bound.peer.included = False
    with pytest.raises(CarrierError, match="ALLOWANCE_UNCONFIRMED"):
        bound.context.verify_peer(bound.peer, 1)
    bound.context.verify_peer(bound.peer, 1, recovery_only=True)
    bound.peer.account = "apiKey"
    with pytest.raises(CarrierError, match="SUBSCRIPTION_UNCONFIRMED"):
        bound.context.verify_peer(bound.peer, 1)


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
    assert bound.start() is None
    assert bound.make().reconcile(bound.handle) is None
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
