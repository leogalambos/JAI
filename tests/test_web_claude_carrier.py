# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Offline Claude CLI fixtures over native Fabric admission and durable service jobs."""

from hashlib import sha256
import json
from pathlib import Path
import sys
import time

import pytest
from jsonschema import Draft202012Validator

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / ".ai/setup/web"))

from carrier.claude import ClaudeCarrier, ClaudeLaunchContext
from carrier.contracts import CarrierError, document_digest, job_handle
from carrier.native_execution import NativeExecution
from carrier.native_jobs import NativeJobs
from daemon.store import LocalState
from governed_claude_transport import ClaudeProcessResult, subscription_schema, _SubscriptionBroker
from test_governed_native_batches import _choice, _role_result, layered
from test_web_assurance import _scenario, _sha
from test_web_codex_carrier import inventory, native


class Boundary:
    """Use actual singleton journal and job admission with a scripted Claude process."""

    def __init__(self, base, inventory, monkeypatch, *, seed=True):
        self.base = base
        self.inventory = inventory
        self.now = int(time.time())
        self.started_at = self.now
        self.invocations = []
        self.preflights = 0
        self.mode = "success"
        journal = base / "journal"
        journal.mkdir(mode=0o700)
        models = base / "registry.json"
        models.write_text(json.dumps({"providers": {"claude": {"classes": {
            name: {"model_selector": "claude-fixture-" + name} for name in ("light", "standard", "heavy", "research")
        }}}}))
        self.session, _ = layered.LayeredSession.create(
            journal, "claude-singleton", b"Describe and independently assess a synthetic backup service.",
            "claude", "backup", single_member=True, entry_question="what", model_config=models)
        # Seed the setter and initial author selection with ordinary native protocol
        # fixtures. They are separate from the carrier invocations tested below.
        for _ in range(3 if seed else 0):
            offered = self.session.next()
            invocation = offered["invocation_id"]
            packet = offered["prepared"]["members"][0]["packet"]
            self.session.start(invocation, "claude", invocation, {"fixture": "offline"})
            result = (_choice(packet, "claude") if packet["execution"]["phase"] == "selection"
                      else _role_result(self.session, packet))
            assert self.session.complete(invocation, json.dumps({"format": "jai.semantic-return/1", "results": [result]}),
                                         {"fixture": "offline"})["status"] == "returned"
        self.session.enable_worker_content()
        home, workspace = (base / name for name in ("claude-home", "workspace"))
        for path in (home, workspace):
            path.mkdir(mode=0o700)
        binary, backend = (base / name for name in ("claude-fixture", "sandbox-fixture"))
        for path in (binary, backend):
            path.write_bytes(b"Offline executable identity, never run")
            path.chmod(0o700)
        self.context = ClaudeLaunchContext(binary, sha256(binary.read_bytes()).hexdigest(), "2.1.285", home, workspace,
                                           _sha("fixture-account"), backend, sha256(backend.read_bytes()).hexdigest())

        def verify(context, deadline):
            self.preflights += 1
            return {"version": context.interface_version, "interface": "claude -p --json-schema", "account_sha256": context.account_sha256,
                    "auth_method": "claude.ai", "organization_id": "fixture-org"}

        def execute(context, prepared, session, *, deadline, permitted, on_started, identity):
            return self.execute(prepared, session, permitted, on_started, identity)

        monkeypatch.setattr(ClaudeLaunchContext, "verify", verify)
        monkeypatch.setattr(ClaudeLaunchContext, "execute", execute)
        self.new_job()

    def reopen(self):
        self.jobs = NativeJobs(LocalState(self.base / "daemon", governed_jobs=True), max_concurrent=1,
                               clock=lambda: self.now)

        def request_for(binding, operation, pin):
            request, _ = _scenario("B1", operation, "native")
            return request | {key: getattr(binding, key) for key in ("tenant", "engagement", "object", "revision")} | {
                "opt_in": True, "payload_sha256": pin}

        def facts(binding, request):
            _, result = _scenario("B1", request["operation"], "native")
            result["actor"].update({key: request[key] for key in ("tenant", "engagement", "object", "revision")})
            result["scope"].update(source=self.inventory["package"]["source_sha256"],
                                   policy=self.inventory["sources"][".ai/runtime/policy.json"]["sha256"],
                                   carrier=self.capability_pin)
            result["policy"]["digest"] = result["scope"]["policy"]
            result["carrier"]["assignment"] = binding.object
            for witness in result["evidence"]:
                witness.update(scope=result["scope"], observed_at=self.started_at - 1, expires_at=self.started_at + 100)
            return result

        return NativeExecution(self.jobs, inventory=self.inventory, launch_context=self.context,
                               session_for=lambda _: self.session, max_tokens=5000, max_reworks=3,
                               authorize_job=lambda *_: True, request_for=request_for, assurance_for=facts,
                               clock=lambda: self.now, execution_provider="claude")

    def new_job(self):
        offered = self.session.next()
        self.prepared = offered["prepared"]
        self.controller = self.reopen()
        self.deadline = self.now + 30
        job = self.controller.enroll(self.session, offered["invocation_id"], tenant="test-tenant", caller="test-actor",
                                     engagement="a" * 32, project="claude-singleton", deadline=self.deadline)
        self.binding = job.binding
        _, carrier = self.controller._carrier(job)
        assert carrier.prepared_prompt() == self.prepared["invocation"]["arguments"]["prompt"].encode()
        assert not carrier.requires_reconciliation("a" * 64)
        capability = document_digest("capabilities", carrier.capabilities())
        assert capability == getattr(self, "capability_pin", capability)
        self.capability_pin = capability

    def execute(self, prepared, session, permitted, on_started, identity):
        """Return scripted provider bytes through exactly the trusted carrier callback."""
        invocation = prepared["invocation_id"]
        assert invocation not in self.invocations
        self.invocations.append(invocation)
        if self.mode == "non-dispatch":
            return ClaudeProcessResult("not-dispatched", b"", None)
        model = prepared["invocation"]["arguments"]["model"]
        requested_session = f"00000000-0000-4000-8000-{len(self.invocations):012d}"
        schema = subscription_schema(prepared)
        assert permitted()  # The real CLI checks permission after the durable claim, before Popen.
        if self.mode == "claim-check":
            job = self.jobs.get(self.binding)
            _, carrier = self.controller._carrier(job)
            _, physical = session._invocation(invocation)
            assert ClaudeCarrier.admission_claim(carrier, physical, job_handle(job.launch))
            assert not ClaudeCarrier.admission_claim(carrier, physical, "foreign-handle")
            assert not ClaudeCarrier.admission_claim(carrier, {**physical, "provider": "codex"}, job_handle(job.launch))
        on_started({**identity, "pid": 9000 + len(self.invocations), "transport": "claude-print",
                    "requested_model": model, "requested_session_id": requested_session,
                    "binary_sha256": self.context.binary_sha256, "backend_sha256": self.context.backend_sha256,
                    "schema_sha256": sha256(native.lc.canonical(schema)).hexdigest()})
        member, = prepared["members"]
        packet = member["packet"]
        role = prepared["model_view"]["members"][0]["responsibility"]
        if role == "reviewer" and packet["execution"]["phase"] == "work":
            broker = _SubscriptionBroker(self.base, session, prepared, permitted)
            broker.enabled.set()
            view = prepared["model_view"]["members"][0]
            essentials = view["resources"]["work_essentials"]["handle"]
            _, denied = broker._call(native.TOOL, {"request": {"id": "exact-read", "operation": "read", "handle": essentials}})
            assert not denied
            private = session.store.put_blob(b"Unrelated private input")
            _, denied = broker._call(native.TOOL, {"request": {"id": "foreign-read", "operation": "read", "handle": "resource:" + private}})
            assert denied
            _, denied = broker._call(native.TOOL, {"request": {"id": "write", "operation": "propose"}})
            assert denied
            broker.enabled.clear()
        selection = None
        if packet["execution"]["phase"] == "selection":
            result = _choice(packet, "claude")
            if self.mode != 'missing-preparation':
                reply = native._response(session, invocation, member["member_key"], {"tool": native.TOOL, "arguments": {
                    "request": {"id": "prepare-roles", "operation": "prepare_selection", "roles": result["specialties"]}}})
                selection = reply["selection_preparation"]
            output = {"work": {key: value for key, value in result.items() if key not in {"member", "kind"}}}
        elif role == "setter":
            result = _role_result(session, packet)
            output = {"work": {key: value for key, value in result.items() if key not in {"member", "logical_id"}}}
        else:
            if role == "author":
                content = {"materials": [{"json_text": '{"ratio":0.5,"description":"Exact synthetic author contribution."}'}],
                           "display_summary": "Synthetic author contribution.", "evidence": None, "limitations": None}
            else:
                content = {"verdict": "supported", "rationale": "Independently reviewed the exact contribution.",
                           "findings": None, "conditions": None}
            output = {"work": content}
        Draft202012Validator(schema).validate(output)
        outcome = {"type": "result", "subtype": "success", "is_error": False, "session_id": requested_session,
                   "structured_output": output, "usage": {"input_tokens": 30, "output_tokens": 15,
                                                          "cache_read_input_tokens": 5},
                   "modelUsage": {model: {"inputTokens": 30, "outputTokens": 15}}}
        if self.mode == "bad-content":
            output["work"]["logical_id"] = "foreign"
        elif self.mode == "foreign-selection":
            output["work"].update(provider="codex", model_selector="gpt-foreign-model")
        elif self.mode == "model-mismatch":
            outcome["modelUsage"] = {"foreign-model": {"inputTokens": 30}}
        elif self.mode == "token-limit":
            outcome["usage"]["output_tokens"] = 5000
        elif self.mode == "provider-failed":
            outcome.update(subtype="error_during_execution", is_error=True)
        elif self.mode == "wrong-session":
            outcome["session_id"] = "unrelated"
        elif self.mode == "ambiguous":
            self.controller.cancel(self.binding)
            assert not permitted()
            return ClaudeProcessResult("ambiguous", b'{"partial":', -9, stderr=b"partial diagnostic", stdout_truncated=True,
                                       fenced="permission-ended")
        elif self.mode == "expired":
            self.now = self.deadline
            assert not permitted()
        elif self.mode == "interrupted-terminal":
            assert permitted()  # A later authorization check alone cannot clear an earlier interruption.
            return ClaudeProcessResult("terminal", json.dumps(outcome).encode(), 0, selection, fenced="permission-ended")
        return ClaudeProcessResult("terminal", json.dumps(outcome).encode(), 0, selection)

    def dispatch(self):
        return self.controller.dispatch(self.binding, deadline=self.deadline)


@pytest.fixture
def boundary(tmp_path, inventory, monkeypatch):
    return Boundary(tmp_path, inventory, monkeypatch)


def test_claude_capabilities_and_claims_are_scoped_to_the_enrolled_job(boundary):
    """The immutable model registry cannot authorize dispatch of prepared work."""
    job = boundary.jobs.get(boundary.binding)
    _, carrier = boundary.controller._carrier(job)
    capabilities = ClaudeCarrier.capabilities(carrier)
    assert capabilities["carrier"] == carrier.carrier_id
    assert {model["workload"]: model["model"] for model in capabilities["models"]} == {
        "light": "claude-fixture-light", "standard": "claude-fixture-standard",
        "heavy": "claude-fixture-heavy", "research": "claude-fixture-research",
    }
    assert document_digest("capabilities", capabilities) == boundary.capability_pin
    capabilities["models"][0]["model"] = "foreign"
    assert document_digest("capabilities", ClaudeCarrier.capabilities(carrier)) == boundary.capability_pin
    launch, _ = carrier.prepare_launch(object_id=boundary.binding.object, deadline=boundary.deadline)
    handle = job_handle(launch)
    _, physical = boundary.session._invocation(boundary.binding.invocation)
    assert physical["state"] == "prepared"
    assert not ClaudeCarrier.admission_claim(carrier, physical, handle)
    assert not ClaudeCarrier.requires_reconciliation(carrier, handle)
    assert not boundary.invocations and not boundary.preflights


def test_exact_content_author_to_independent_reviewer_and_restart(boundary):
    """Accept content only through the original exact assignment and independent review."""
    author_binding = boundary.binding
    boundary.mode = "claim-check"
    author = boundary.dispatch()
    boundary.mode = "success"
    assert author.settlement["observation"]["outcome"] == "completed"
    assert author.settlement["capture"]["result_sha256"]
    _, author_physical = boundary.session._invocation(author_binding.invocation)
    author_context = boundary.session.store.read().resolve(author_physical["members"][0]["context"], "context")
    author_return = boundary.session.store.read().run_details[author_context["run_id"]]["semantic_capture"]
    assert author_return["encoded_return_blob_id"]
    boundary.session = layered.LayeredSession.open(boundary.session.locator)
    boundary.session.enable_worker_content()
    cold = boundary.reopen()
    assert cold.dispatch(author_binding, deadline=boundary.deadline) == author
    assert cold.reconcile(author_binding) == author
    assert len(boundary.invocations) == 1

    boundary.new_job()  # Independent reviewer selection.
    selection = boundary.dispatch()
    assert selection.settlement["observation"]["outcome"] == "completed"
    boundary.new_job()  # Independent reviewer work.
    reviewer_packet = boundary.prepared["members"][0]["packet"]
    reviewer = boundary.dispatch()
    assert reviewer.settlement["observation"]["outcome"] == "completed"
    assert reviewer_packet["assignment"] != author_physical["members"][0]["assignment"]
    state = boundary.session.store.read()
    subject = reviewer_packet["assessment_basis"]["subject"]
    assert state.provenance[subject["version_id"]]["context"] == author_physical["members"][0]["context"]
    record = state.resolve(subject)
    assert json.loads(boundary.session.store._blob(record["material"][0]))["ratio"] == 0.5
    assert subject["logical_id"].startswith("worker-result:")
    assert len(boundary.invocations) == 3


@pytest.mark.parametrize("mode,outcome", [("bad-content", "failed"), ("token-limit", "failed"),
                                           ("model-mismatch", "failed"), ("provider-failed", "failed"),
                                           ("expired", "cancelled"), ("interrupted-terminal", "cancelled")])
def test_terminal_observation_cannot_override_content_or_host_controls(boundary, mode, outcome):
    """Retain exact terminal evidence but never admit rejected or fenced content."""
    boundary.mode = mode
    job = boundary.dispatch()
    assert job.settlement["observation"]["outcome"] == outcome
    assert job.settlement["capture"] is None
    assert boundary.reopen().reconcile(boundary.binding) == job
    assert len(boundary.invocations) == 1


def test_confirmed_non_dispatch_is_distinct_from_ambiguous_provider_observation(boundary):
    """A pre-process failure has a local proof and does not fabricate a provider observation."""
    boundary.mode = "non-dispatch"
    job = boundary.dispatch()
    assert job.settlement["no_dispatch"]
    assert job.settlement["observation"] is None
    assert boundary.reopen().dispatch(boundary.binding, deadline=boundary.deadline) == job
    assert len(boundary.invocations) == 1


@pytest.mark.parametrize("mode", ["ambiguous", "wrong-session"])
def test_uncertain_execution_never_redispatches_after_restart(boundary, mode):
    """A killed process or mismatched terminal envelope leaves the same job unresolved."""
    boundary.mode = mode
    job = boundary.dispatch()
    assert job.settlement is None
    assert boundary.session.status(boundary.binding.invocation)["state"] == "uncertain"
    if mode == "ambiguous":
        _, physical = boundary.session._invocation(boundary.binding.invocation)
        evidence = native.lc.loads(boundary.session.store._blob(physical["capture_blob_id"]))
        assert evidence["stdout_truncated"] is True and evidence["stderr_truncated"] is False
        assert evidence["fenced"] == "permission-ended"
        assert boundary.session.store._blob(evidence["diagnostic_blob_id"]) == b"partial diagnostic"
    boundary.session = layered.LayeredSession.open(boundary.session.locator)
    cold = boundary.reopen()
    pending = cold.reconcile(boundary.binding)
    assert pending.settlement is None
    _, carrier = cold._carrier(pending)
    assert ClaudeCarrier.requires_reconciliation(carrier, job_handle(pending.launch))
    if mode == "wrong-session":
        assert cold.dispatch(boundary.binding, deadline=boundary.deadline).settlement is None
    assert len(boundary.invocations) == 1
    assert boundary.preflights == 1


def test_terminal_receipt_recovery_is_local_and_single_dispatch(boundary, monkeypatch):
    """Recover a persisted actual terminal after interruption before Fabric admission."""
    with monkeypatch.context() as patch:
        def interrupted(*args):
            raise RuntimeError("Scripted host interruption")

        patch.setattr(ClaudeCarrier, "_admit_terminal", interrupted)
        with pytest.raises(RuntimeError, match="Scripted host interruption"):
            boundary.dispatch()
    boundary.session = layered.LayeredSession.open(boundary.session.locator)
    recovered = boundary.reopen().reconcile(boundary.binding)
    assert recovered.settlement["observation"]["outcome"] == "completed"
    assert len(boundary.invocations) == 1
    assert boundary.preflights == 1


def test_scoped_setter_and_selection_host_bind_identifiers(tmp_path, inventory, monkeypatch):
    """Use the content projection for ordinary selection and setter lifecycle phases."""
    bound = Boundary(tmp_path, inventory, monkeypatch, seed=False)
    selection = bound.dispatch()
    assert selection.settlement["observation"]["outcome"] == "completed"
    bound.new_job()
    setter = bound.dispatch()
    assert setter.settlement["observation"]["outcome"] == "completed"
    assert len(bound.invocations) == 2


def test_selection_without_observed_preparation_is_rejected(tmp_path, inventory, monkeypatch):
    bound = Boundary(tmp_path, inventory, monkeypatch, seed=False)
    bound.mode = 'missing-preparation'
    result = bound.dispatch()
    assert result.settlement['observation']['outcome'] == 'failed'
    assert bound.session.status(bound.binding.invocation)['members'][0]['state'] == 'quarantined'
    assert bound.reopen().reconcile(bound.binding).settlement == result.settlement
    assert len(bound.invocations) == 1


def _canonical_member_schema(kind):
    """Use the maintained semantic definitions and the actual member schema projector."""
    import governed_native_provider as provider
    documents = {name: json.loads((provider.wire.PACKAGE / name).read_bytes()) for name in (
        "semantic-return.schema.json", "common.schema.json", "decision.schema.json")}
    semantic = documents["semantic-return.schema.json"]
    assignment = {"criteria": {"version_id": "a" * 64}}
    packet = {"manifest": [{"ref": assignment["criteria"], "record": {"criteria": [{"id": "unit"}]}}]}
    provider._assessment_schema(documents, assignment, packet)
    definition = semantic["$defs"][kind]
    definition["properties"]["member"] = {"const": "member:fixture"}
    blocked = {"type": "object", "additionalProperties": False, "required": ["member", "kind", "reason"],
               "properties": {"member": {"const": "member:fixture"}, "kind": {"const": "return_format_blocked"},
                              "reason": {"type": "string"}}}
    definition = {"anyOf": [definition, blocked]}
    return provider._project_schema({"type": "object", "additionalProperties": False,
        "required": ["format", "results"], "properties": {"format": {"const": "jai.semantic-return/1"},
        "results": {"type": "array", "minItems": 1, "maxItems": 1, "items": definition}}}, documents)


@pytest.mark.parametrize("kind", ["integrator", "integration_reviewer", "receiver", "author"])
def test_host_binds_lifecycle_and_exact_typed_material_ids(kind):
    """Validate generic content and exact typed technical bindings against canonical schemas."""
    from governed_native_provider import bind_worker_content, STRUCTURED_OUTPUT
    from governed_structured_output import CLAUDE_WORKER_CONTENT, claude_content_schema
    canonical = _canonical_member_schema(kind)
    schema = claude_content_schema(canonical, kind)
    common = {"engagement": "fixture", "scope": "default", "logical_id": "assigned", "version_id": "a" * 64}
    context = {**common, "logical_id": "context", "version_id": "b" * 64}
    member = {"member_key": "member:fixture", "assignment": common, "context": context}
    invocation = {"provider": "claude", "phase": "work", "responsibility": kind,
                  "invocation_id": "invocation:fixture", "members": [member]}
    manifest = {"context": context, "manifest_hash": "c" * 64}
    binding = {"context_manifest": manifest, "contracts": ["contract:fixture"],
               "reviewed_semantic_hashes": ["d" * 64] if kind == "integration_reviewer" else []}
    view = {"members": [{"material_binding": binding}], "return": {"worker_projection": CLAUDE_WORKER_CONTENT}}
    capture = {"structured_projection": CLAUDE_WORKER_CONTENT, "structured_output": STRUCTURED_OUTPUT,
               "output_schema_sha256": sha256(native.lc.canonical(schema)).hexdigest()}
    if kind == "author":
        body = {"contract_id": "contract:fixture", "semantic_units": {"observed": "Substantive domain content"}}
        work = {"materials": [{"json_text": json.dumps(body)}], "evidence": None,
                "limitations": None, "display_summary": "Exact typed result."}
    elif kind == "integrator":
        work = {"kind": kind, "materials": [{"text": "Actual synthesis."}], "answers": [common],
                "related": [], "limitations": [], "display_summary": "Actual synthesis."}
    else:
        body = {"semantic_hash": "d" * 64, "compiled_spec_hash": "e" * 64, "context_hash": "f" * 64,
                "unit_reviews": [{"unit_id": "unit", "verdict": "FAIL", "rationale": "Missing evidence."}],
                "findings": ["Missing evidence."]}
        work = {"kind": kind, "verdict": "change_required" if kind == "receiver" else "rework_required",
                "rationale": "Actual observed gap.", "conditions": [], "findings": [{
                    "criterion_id": "unit", "observation": "Missing evidence.", "display_summary": "Gap.",
                    "materials": [{"json_text": json.dumps(body)}], "evidence": [], "limitations": []}]}
    # The model returns only professional result fields. The host deterministically
    # binds it and canonical validation still checks the exact required role.
    wrapped = bind_worker_content({"work": work}, invocation, capture, view, {member["member_key"]: canonical})
    Draft202012Validator(canonical).validate(wrapped)
    result, = wrapped["results"]
    assert result["member"] == member["member_key"] and result["kind"] == kind
    assert result["logical_id"].startswith("worker-result:")
    if kind == "author":
        producer = result["materials"][0]["json"]["producer"]
        assert producer == {"context_manifest": manifest, "attestation": {
            "context": context, "logical_id": result["logical_id"], "contract_id": "contract:fixture"}}
        body["producer"] = {"context_manifest": {"foreign": True}}
        foreign = {**work, "materials": [{"json_text": json.dumps(body)}]}
        with pytest.raises(ValueError, match="provenance"):
            bind_worker_content({"work": foreign}, invocation, capture, view, {member["member_key"]: canonical})
    if kind in {"integration_reviewer", "receiver"}:
        finding, = result["findings"]
        assert finding["logical_id"] == result["logical_id"] + ":finding:0"
        review = finding["materials"][0]["json"]
        if kind == "integration_reviewer":
            assert review["context_manifest"] == manifest
            assert review["attestation"] == {"context": context, "logical_id": finding["logical_id"]}
        else:
            assert "attestation" not in review
    with pytest.raises(ValueError, match="worker-content-schema"):
        bind_worker_content({"work": {**work, "logical_id": "foreign"}}, invocation, capture, view,
                            {member["member_key"]: canonical})


@pytest.mark.parametrize('carrier, marker', [('codex', 'CODEX_SCOPED_CONTENT'),
    ('claude', 'CLAUDE_SCOPED_CONTENT'), ('openai-api', 'OPENAI_SCOPED_CONTENT'),
    ('anthropic-api', 'ANTHROPIC_WIRE_CONTENT')])
def test_fixed_integration_answer_binding_requires_exact_canonical_selector(carrier, marker):
    import governed_structured_output as structured
    from governed_native_provider import bind_worker_content, STRUCTURED_OUTPUT

    canonical = _canonical_member_schema('integrator')
    target, _ = canonical['properties']['results']['items']['anyOf']
    target['properties']['answers'] = {'const': structured.ASSIGNED_REVIEWED_ANSWERS}
    schema = structured.claude_content_schema(canonical, 'integrator', bind_assigned_answers=True)
    if carrier == 'claude':
        schema = structured.claude_draft7_schema(schema)
    projection = getattr(structured, marker)
    member = {'member_key': 'member:fixture', 'assignment': 'assignment', 'context': 'context'}
    invocation = {'provider': carrier, 'phase': 'work', 'responsibility': 'integrator',
                  'invocation_id': 'invocation:fixed', 'members': [member]}
    view = {'return': {'worker_projection': projection}, 'members': [{}]}
    capture = {'structured_projection': projection, 'structured_output': STRUCTURED_OUTPUT,
               'output_schema_sha256': sha256(native.lc.canonical(schema)).hexdigest()}
    if carrier == 'anthropic-api':
        capture['provider_schema_sha256'] = sha256(native.lc.canonical(structured.anthropic_grammar(schema))).hexdigest()
    work = {'kind': 'integrator', 'materials': [{'text': 'Actual synthesis.'}],
            'related': [], 'limitations': [], 'display_summary': 'Actual synthesis.'}
    result = bind_worker_content({'work': work}, invocation, capture, view, {member['member_key']: canonical})
    Draft202012Validator(canonical).validate(result)
    assert result['results'][0]['answers'] == structured.ASSIGNED_REVIEWED_ANSWERS
    assert 'answers' not in work
    with pytest.raises(ValueError, match='worker-content-schema'):
        bind_worker_content({'work': {**work, 'answers': []}}, invocation, capture, view, {member['member_key']: canonical})
    legacy = structured.claude_content_schema(canonical, 'integrator')
    assert not Draft202012Validator(legacy).is_valid({'work': work})
    assert Draft202012Validator(legacy).is_valid({'work': {**work, 'answers': structured.ASSIGNED_REVIEWED_ANSWERS}})
    unbound = structured.claude_content_schema(_canonical_member_schema('integrator'), 'integrator', bind_assigned_answers=True)
    assert not Draft202012Validator(unbound).is_valid({'work': work})


def test_scoped_setter_cannot_bypass_content_projection_by_omitting_capture_marker(tmp_path, inventory, monkeypatch):
    """The native replay validator rejects a legacy envelope for a pinned scoped content contract."""
    bound = Boundary(tmp_path, inventory, monkeypatch, seed=False)
    assert bound.dispatch().settlement["capture"]
    bound.new_job()
    member, = bound.prepared["members"]
    invocation = bound.binding.invocation
    bound.session.start(invocation, "claude", "fixture-unmarked-start", {"fixture": "offline malformed capture"})
    legacy = {"format": "jai.semantic-return/1", "results": [_role_result(bound.session, member["packet"])]}
    bound.session.complete(invocation, json.dumps(legacy), {"fixture": "offline missing structured marker"})
    assert bound.session.status(invocation)["members"][0]["state"] == "quarantined"


def test_scoped_intent_blocks_foreground_and_recovers_confirmed_preclaim_stop(boundary, monkeypatch):
    """The shared effect fence rules out a second foreground launch before a durable claim."""
    with monkeypatch.context() as patch:
        def interrupted(*args, **kwargs):
            raise RuntimeError("Scripted pre-claim interruption")

        patch.setattr(layered.LayeredSession, "claim_claude_dispatch", interrupted)
        with pytest.raises(RuntimeError, match="Scripted pre-claim interruption"):
            boundary.dispatch()
    assert boundary.invocations == []
    with pytest.raises(native.CarrierError, match="Scoped launch intent"):
        boundary.session.claim_claude_dispatch(boundary.binding.invocation, "print")
    recovered = boundary.reopen().reconcile(boundary.binding)
    assert recovered.settlement["no_dispatch"]
    assert recovered.settlement["observation"] is None
    assert boundary.invocations == []


def test_scoped_selection_rejects_foreign_native_provider(tmp_path, inventory, monkeypatch):
    """The model cannot select an execution provider outside the trusted native scope."""
    bound = Boundary(tmp_path, inventory, monkeypatch, seed=False)
    bound.mode = "foreign-selection"
    job = bound.dispatch()
    assert job.settlement["observation"]["outcome"] == "failed"
    assert job.settlement["capture"] is None
    assert bound.session.status(bound.binding.invocation)["members"][0]["state"] == "quarantined"
