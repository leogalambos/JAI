# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Exercise the reference evaluator with isolated synthetic authority facts."""

import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / ".ai/setup/web"
sys.path.insert(0, str(WEB))

from assurance.contracts import (
    capability_report, contract_manifest, evaluate, release_gate, request_digest, validate, verify_contract_manifest,
)
from assurance.profiles import CAPABILITIES, OPERATIONS, command_matrix, profile_matrix


NOW = 1_800_000_000


def _sha(label):
    return hashlib.sha256(label.encode()).hexdigest()


def _scope():
    return {
        "host": "synthetic-provider", "surface": "interactive", "plan": "synthetic-plan",
        "workspace": "synthetic-workspace", "host_version": "synthetic-version",
        **{key: _sha(key) for key in ("source", "artifact", "policy", "fixture", "runtime", "carrier")},
    }


def _proof(capability, scope, stage="production"):
    return {
        "id": f"witness-{stage}-{capability}", "capability": capability, "scope": dict(scope), "stage": stage,
        "evidence_class": "LIVE_VERIFIED", "outcome": "PASS", "observation": "trace",
        "observed_at": NOW - 20, "expires_at": NOW + 20, "evidence_refs": ["synthetic-witness"],
    }


def _scenario(profile="B-read", operation="jai_get_status", carrier=None):
    if carrier is None:
        carrier = "native" if profile == "B1" else "none"
    op = OPERATIONS[operation]
    scope = _scope()
    request = {
        "schema_version": "jai-web-request/1", "id": "test-request", "mode": "live",
        "profile": profile, "operation": operation, "purpose": op.purpose, "command": None,
        "tenant": "test-tenant", "engagement": "test-engagement", "object": "test-object",
        "revision": _sha("snapshot"), "payload_sha256": _sha("payload"), "origin": "ordinary",
        "carrier": carrier, "opt_in": profile == "C",
    }
    context = {
        "schema_version": "jai-web-context/1", "scope": scope, "disposition": "active",
        "design_profiles": ["A", "B-read", "B0", "B1", "C"], "configured_profiles": [profile],
        "capability_state": {
            cap: {"support": "supported", "configuration": "configured", "availability": "available"}
            for cap in CAPABILITIES
        },
        "evidence": [_proof(cap, scope) for cap in CAPABILITIES],
        "actor": {key: request[key] for key in ("tenant", "engagement", "object", "revision")} | {
            "subject": "test-actor", "kind": op.principal or "operator", "authenticated": True,
            "scopes": [op.scope], "operations": [operation],
        },
        "policy": {"allowed": True, "guard": "not-required", "digest": scope["policy"]},
        "carrier": {"kind": carrier, "configuration": "configured", "assignment": _sha("issued-assignment")},
        "native_request_sha256": None, "authority": None, "endorsements": [],
        "draft_enabled": profile == "C", "api_enabled": False, "budget": None,
    }
    return request, context


def _verified_receipt(request, context):
    binding = request_digest(request)
    context["native_request_sha256"] = _sha("native-request")
    context["authority"] = {
        "verified": True, "keyring": "governed-keyring/1", "purpose": OPERATIONS[request["operation"]].authority,
        "decision": "APPROVE", "bound": True, "revoked": False, "replayed": False,
        "native_request_sha256": context["native_request_sha256"], "request_sha256": binding,
        "policy_sha256": context["scope"]["policy"], "verified_at": NOW - 3, "expires_at": NOW + 10,
        "receipt_sha256": _sha("local-receipt"),
    }


@pytest.mark.parametrize("location", ["context", "witness"])
def test_work_release_observation_is_rejected_by_runtime_contracts(location):
    _, context = _scenario()
    witness = context["evidence"][0]
    if location == "context":
        context["scope"]["work_observation_sha256"] = _sha("observed-work")
    else:
        witness["scope"]["work_observation_sha256"] = _sha("observed-work")
        with pytest.raises(ValueError, match="invalid assurance document: evidence"):
            validate("evidence", witness)
    with pytest.raises(ValueError, match="invalid assurance document: context"):
        validate("context", context)


def _endorse(request, context):
    kinds = ("capture", "independent-review", "handoff", "accepted-output", "owner-release", "production-release")
    context["endorsements"] = [
        {"kind": k, "outcome": "PASS", "request_sha256": request_digest(request),
         "reference": f"test-{k}", "expires_at": NOW + 10}
        for k in kinds
    ]


def _budget(request, context):
    context["api_enabled"] = True
    context["budget"] = {
        "authorized": True, "reserved": True, "request_sha256": request_digest(request),
        "pricing_sha256": _sha("pricing"), "remaining_tokens": 10, "estimated_tokens": 2,
        "remaining_cost_micros": 50, "estimated_cost_micros": 10,
        "expires_at": NOW + 10, "reservation": "test-budget",
    }


@pytest.mark.parametrize("profile,op", [
    ("A", "read_reference"), ("B-read", "jai_get_artifact"), ("B0", "jai_import_evidence"),
    ("B1", "jai_dispatch"), ("C", "draft_checkpoint_handoff"),
])
def test_authorizes_exact_supported_operation(profile, op):
    request, context = _scenario(profile, op)
    before = copy.deepcopy((request, context))
    result = evaluate(request, context, now=NOW)
    assert result["outcome"] == "allow"
    assert result["requested_profile"] == profile
    assert result["authorization"] == "authorized"
    assert result["provenance"]["request_sha256"] == request_digest(request)
    assert result["provenance"]["evidence_ids"]
    assert (request, context) == before


@pytest.mark.parametrize("operation", [op for op, row in OPERATIONS.items() if row.effect in {"write", "dispatch"}])
def test_b_read_denies_all_mutations_regardless_of_grants_or_labels(operation):
    request, context = _scenario("B-read", operation)
    assert evaluate(request, context, now=NOW)["reason"] == "PROFILE_CEILING"
    request["purpose"] = "read"
    if OPERATIONS[operation].purpose != "read":
        assert evaluate(request, context, now=NOW)["reason"] == "WRONG_OPERATION_PURPOSE"
    request["readOnlyHint"] = True
    assert evaluate(request, context, now=NOW)["reason"] == "INVALID_REQUEST"


@pytest.mark.parametrize("profile", ["A", "C"])
@pytest.mark.parametrize("operation", ["jai_dispatch", "accept", "release"])
def test_draft_profiles_cannot_dispatch_or_formally_decide(profile, operation):
    request, context = _scenario(profile, operation)
    assert evaluate(request, context, now=NOW)["reason"] == "PROFILE_CEILING"


@pytest.mark.parametrize("op", ["admit_capture", "admit_independent_review", "accept", "release"])
def test_b0_cannot_claim_independent_gen2_assurance(op):
    request, context = _scenario("B0", op)
    assert evaluate(request, context, now=NOW)["reason"] == "PROFILE_CEILING"


@pytest.mark.parametrize("status,reason", [
    ("DOCUMENTED_ONLY", "UNQUALIFIED_EVIDENCE"), ("LOCAL_VERIFIED", "UNQUALIFIED_EVIDENCE"),
    ("OPERATOR_REPORTED_CONTENT_MATCH", "UNQUALIFIED_EVIDENCE"), ("UNVERIFIED", "UNQUALIFIED_EVIDENCE"),
    ("LIVE_VERIFIED", "UNQUALIFIED_EVIDENCE"),
])
def test_nonlive_or_failed_evidence_cannot_authorize_operation(status, reason):
    request, context = _scenario()
    row = next(item for item in context["evidence"] if item["capability"] == "read")
    row["evidence_class"] = status
    if status == "OPERATOR_REPORTED_CONTENT_MATCH":
        row["observation"] = "content"
    if status in {"UNVERIFIED", "LIVE_VERIFIED"}:
        row["outcome"] = "FAIL" if status == "LIVE_VERIFIED" else "NOT_RUN"
    assert evaluate(request, context, now=NOW)["reason"] == reason


@pytest.mark.parametrize("key", ["plan", "surface", "workspace", "artifact", "source", "policy", "fixture", "runtime", "carrier"])
def test_evidence_from_another_material_scope_does_not_transfer(key):
    request, context = _scenario("B1", "jai_dispatch")
    row = next(item for item in context["evidence"] if item["capability"] == "capture-integrity")
    row["scope"][key] = _sha("different")
    assert evaluate(request, context, now=NOW)["reason"] == "MISSING_SCOPE_MATCHED_EVIDENCE"


@pytest.mark.parametrize("capability,op,profile", [
    ("script-execution", "sandbox_helper", "A"), ("context-isolation", "jai_dispatch", "B1"),
    ("capture-integrity", "jai_dispatch", "B1"),
])
def test_sensitive_capability_requires_actual_trace(capability, op, profile):
    request, context = _scenario(profile, op)
    row = next(item for item in context["evidence"] if item["capability"] == capability)
    row["observation"] = "observed"
    assert evaluate(request, context, now=NOW)["reason"] == "EXECUTION_TRACE_REQUIRED"
    row["evidence_class"] = "OPERATOR_REPORTED_CONTENT_MATCH"
    row["observation"] = "content"
    assert evaluate(request, context, now=NOW)["reason"] == "UNQUALIFIED_EVIDENCE"


def test_selective_loading_requires_separate_proof_in_operation_and_release_contracts():
    # Selected reference success proves that action only. Profile readiness cannot inherit selective-loading.
    request, context = _scenario("A", "read_reference")
    row = next(item for item in context["evidence"] if item["capability"] == "selective-loading")
    row["evidence_class"], row["observation"] = "OPERATOR_REPORTED_CONTENT_MATCH", "content"
    result = evaluate(request, context, now=NOW)
    assert result["outcome"] == "allow" and "selective-loading" not in result["effective_capabilities"]
    proof = capability_report(context, now=NOW)
    assert proof["selective-loading"]["qualification"] == "unqualified"
    assert proof["packaged-reference"]["qualification"] == "scope-verified"
    with pytest.raises(ValueError):
        capability_report(context, now=-1)
    target = _release_target("A")
    synthetic_sample = next(e for e in target["evidence"] if e["capability"] == "lite-feasibility")
    synthetic_sample["evidence_class"], synthetic_sample["observation"] = "OPERATOR_REPORTED_CONTENT_MATCH", "content"
    assert release_gate(_release("W06", target), now=NOW)["status"] == "blocked"


def test_freshness_boundary_and_ambiguous_evidence():
    request, context = _scenario()
    row = next(item for item in context["evidence"] if item["capability"] == "read")
    row["expires_at"] = NOW
    assert evaluate(request, context, now=NOW - 1)["outcome"] == "allow"
    assert evaluate(request, context, now=NOW)["reason"] == "STALE_EVIDENCE"
    context["evidence"].append({**row, "id": "second-read-proof"})
    assert evaluate(request, context, now=NOW)["reason"] == "AMBIGUOUS_EVIDENCE"


def test_deferred_chat_remains_deferred_with_work_evidence():
    request, context = _scenario("A", "read_reference")
    context["scope"].update(host="chatgpt", surface="work")
    for item in context["evidence"]:
        item["scope"] = dict(context["scope"])
    assert evaluate(request, context, now=NOW)["outcome"] == "allow"
    context["scope"]["surface"] = "chat"
    context["disposition"] = "deferred"
    assert evaluate(request, context, now=NOW)["outcome"] == "deferred"


@pytest.mark.parametrize("key", ["tenant", "engagement", "object"])
def test_cross_scope_request_denied(key):
    request, context = _scenario()
    request[key] = "foreign"
    assert evaluate(request, context, now=NOW)["reason"] == "OBJECT_NOT_AUTHORIZED"


def test_permission_policy_and_unsupported_tool_fail_closed():
    request, context = _scenario("B0", "jai_submit_result")
    context["actor"]["kind"] = "reviewer"
    assert evaluate(request, context, now=NOW)["reason"] == "REVIEWER_WRITE_DENIED"
    context["actor"]["kind"] = "operator"
    context["actor"]["operations"] = []
    assert evaluate(request, context, now=NOW)["reason"] == "OPERATION_NOT_AUTHORIZED"
    context["actor"]["operations"] = [request["operation"]]
    context["policy"]["guard"] = "unverified"
    assert evaluate(request, context, now=NOW)["reason"] == "NATIVE_POLICY_DENIED"
    request["operation"] = "generic-shell"
    assert evaluate(request, context, now=NOW)["reason"] == "UNSUPPORTED_OPERATION"


def test_cannot_downgrade_to_b_read_or_assert_write_from_ui():
    request, context = _scenario("B1", "jai_dispatch")
    context["capability_state"]["write"]["availability"] = "unavailable"
    result = evaluate(request, context, now=NOW)
    assert result["outcome"] == "blocked"
    assert result["requested_profile"] == "B1" and result["required"] == ["write"]
    assert result["alternatives"] == [{"profile": "B-read", "status": "separate-request-and-qualification"}]


def test_b1_even_reads_require_qualified_carrier():
    request, context = _scenario("B1", "jai_get_status")
    context["carrier"]["configuration"] = "unknown"
    assert evaluate(request, context, now=NOW)["reason"] == "CARRIER_NOT_READY"
    context["carrier"]["configuration"] = "configured"
    context["evidence"] = [item for item in context["evidence"] if item["capability"] != "native-delegation"]
    assert evaluate(request, context, now=NOW)["reason"] == "MISSING_SCOPE_MATCHED_EVIDENCE"


@pytest.mark.parametrize("op", ["apply_authority", "accept", "release"])
def test_requires_purpose_bound_l0_and_complete_native_gates(op):
    request, context = _scenario("B0" if op == "apply_authority" else "B1", op)
    assert evaluate(request, context, now=NOW)["reason"] == "MISSING_VERIFIED_RECEIPT"
    _verified_receipt(request, context)
    if op != "apply_authority":
        blocked = evaluate(request, context, now=NOW)
        assert blocked["reason"] == "MISSING_INDEPENDENT_GATES"
        assert not blocked["effective_capabilities"]
        assert "acceptance" in blocked["verified_capabilities"] or "release" in blocked["verified_capabilities"]
        _endorse(request, context)
    assert evaluate(request, context, now=NOW)["outcome"] == "allow"
    proof = context["authority"]
    proof["purpose"] = "delivery-accept" if op != "accept" else "delivery-release"
    assert evaluate(request, context, now=NOW)["reason"] == "WRONG_AUTHORITY_PURPOSE"
    proof["purpose"] = OPERATIONS[op].authority
    proof["expires_at"] = NOW
    assert evaluate(request, context, now=NOW)["reason"] == "STALE_AUTHORITY"
    proof["expires_at"] = NOW + 10
    proof["replayed"] = True
    assert evaluate(request, context, now=NOW)["reason"] == "RECEIPT_NOT_APPLICABLE"
    proof["replayed"] = False
    request["payload_sha256"] = _sha("changed-payload")
    assert evaluate(request, context, now=NOW)["reason"] == "AUTHORITY_BINDING_MISMATCH"


def test_optional_api_off_without_budget_and_exhausted():
    request, context = _scenario("B1", "jai_dispatch", carrier="api")
    assert evaluate(request, context, now=NOW)["reason"] == "API_DISABLED"
    context["api_enabled"] = True
    assert evaluate(request, context, now=NOW)["reason"] == "BUDGET_NOT_READY"
    _budget(request, context)
    context["budget"]["remaining_tokens"] = 1
    assert evaluate(request, context, now=NOW)["reason"] == "BUDGET_EXCEEDED"
    context["budget"]["remaining_tokens"] = 2
    assert evaluate(request, context, now=NOW)["outcome"] == "allow"


def test_c_explicit_opt_in_and_draft_as_untrusted_inputs_only():
    request, context = _scenario("C", "draft_checkpoint_handoff")
    request["opt_in"] = False
    assert evaluate(request, context, now=NOW)["reason"] == "EXPLICIT_DRAFT_OPT_IN_REQUIRED"
    request["opt_in"] = True
    request["origin"] = "draft-checkpoint"
    assert evaluate(request, context, now=NOW)["trust"] == "untrusted-input-reissue-assignments"
    request, context = _scenario("B1", "accept")
    request["origin"] = "draft-checkpoint"
    assert evaluate(request, context, now=NOW)["reason"] == "DRAFT_CANNOT_CONFER_AUTHORITY"
    request, context = _scenario("B1", "jai_import_evidence")
    request["origin"] = "draft-checkpoint"
    assert evaluate(request, context, now=NOW)["trust"] == "untrusted-input-reissue-assignments"


def _release_target(profile):
    scope = _scope()
    feasible = {**scope, "fixture": _sha("feasibility-fixture"), "artifact": _sha("feasibility-artifact")}
    caps = ["lite-feasibility"] if profile == "A" else ["mcp-read-feasibility"]
    if profile in {"B0", "B1"}:
        caps.append("mcp-write-feasibility")
    production = ["lite-production"] if profile == "A" else ["mcp-binding-production"]
    if profile == "B1":
        production.append("native-carrier-production")
    production += [f"release-gate-{letter}" for letter in "abcdefgh"]
    return {
        "profile": profile, "scope": scope, "feasibility_scope": feasible, "disposition": "active",
        "carrier": "native" if profile == "B1" else "none",
        "evidence": [_proof(cap, feasible, "host") for cap in caps] + [_proof(cap, scope) for cap in production],
    }


def _release(gate, *targets):
    return {"schema_version": "jai-web-release-input/1", "gate": gate, "targets": list(targets)}


def test_research_and_b_read_do_not_clear_mandatory_release():
    lite = _release_target("A")
    lite["evidence"][0].update(stage="research", evidence_class="LOCAL_VERIFIED")
    assert release_gate(_release("W06", lite), now=NOW)["status"] == "blocked"
    read_only = _release_target("B-read")
    assert release_gate(_release("W16", read_only), now=NOW)["status"] == "pass"
    assert release_gate(_release("W20", read_only), now=NOW)["reason"] == "MANDATORY_PROFILES_REQUIRED"
    governed = _release_target("B1")
    governed["evidence"] = [row for row in governed["evidence"] if row["capability"] != "mcp-write-feasibility"]
    assert release_gate(_release("W16", governed), now=NOW)["status"] == "blocked"


def test_release_requires_all_mandatory_gates_and_scope_matched_native_carrier():
    targets = [_release_target(profile) for profile in ("A", "B-read", "B0", "B1")]
    candidate = _release("W20", *targets)
    assert release_gate(candidate, now=NOW)["status"] == "pass"
    targets[-1]["carrier"] = "api"
    assert release_gate(candidate, now=NOW)["status"] == "blocked"
    targets[-1]["carrier"] = "native"
    targets[-1]["evidence"] = [row for row in targets[-1]["evidence"] if row["capability"] != "release-gate-e"]
    assert release_gate(candidate, now=NOW)["status"] == "blocked"
    assert release_gate(_release("W06", targets[0]), now=NOW)["status"] == "pass"
    targets[0]["feasibility_scope"]["fixture"] = _sha("wrong-fixture")
    assert release_gate(_release("W06", targets[0]), now=NOW)["status"] == "blocked"


def test_release_keeps_separate_plan_evidence_for_read_only_profile():
    targets = [_release_target(profile) for profile in ("A", "B-read", "B0", "B1")]
    read_only = targets[1]
    read_only["scope"]["plan"] = "synthetic-read-only"
    read_only["feasibility_scope"]["plan"] = "synthetic-read-only"
    for row in read_only["evidence"]:
        row["scope"]["plan"] = "synthetic-read-only"
    assert release_gate(_release("W20", *targets), now=NOW)["status"] == "pass"


def test_authority_purposes_match_native_governed_contract(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / ".ai/runtime/tools"))
    from operator_actions import GOVERNED_DECISIONS, PURPOSE_CAPABILITIES

    purposes = {operation.authority for operation in OPERATIONS.values() if operation.authority}
    assert purposes == GOVERNED_DECISIONS
    assert {PURPOSE_CAPABILITIES[purpose] for purpose in purposes} == {"lifecycle-update", "accept", "release"}


def test_command_map_and_manifest_use_actual_ir():
    import inventory
    import ir

    source = inventory.compile_inventory(ROOT)
    adapter = json.loads((ROOT / "tests/fixtures/web-assurance/synthetic-adapter.json").read_text())
    validate("host_declaration", adapter)
    commands = command_matrix(source, adapter["invocation_aliases"])
    assert set(commands["commands"]) == set(source["records"]["command"])
    assert commands["commands"]["guide"]["host_aliases"] == ["synthetic-help"]
    assert not commands["commands"]["guide"]["host_invocation_verified"]
    assert commands["commands"]["sabsa"]["profiles"]["A"]["support"] == "unavailable"
    deferred = command_matrix(source, {}, disposition="deferred")
    assert deferred["commands"]["guide"]["profiles"]["A"]["support"] == "deferred"
    with pytest.raises(ValueError):
        command_matrix(source, {"invented": ["synthetic"]})
    request, context = _scenario("A", "draft")
    request["command"] = "unregistered"
    assert evaluate(request, context, now=NOW, commands=commands)["reason"] == "UNKNOWN_COMMAND"
    request["command"] = "sabsa"
    assert evaluate(request, context, now=NOW, commands=commands)["reason"] == "COMMAND_UNAVAILABLE"
    request["command"], request["mode"] = "analyse", "design"
    assert evaluate(request, context, now=NOW, commands=commands)["authorization"] == "preview-only"
    matrix = profile_matrix()
    inputs = {"canonical_source": source["package"]["source_sha256"], "policy": _sha("policy"), "artifact": _sha("artifact")}
    manifest = contract_manifest(matrix, commands, **inputs)
    assert verify_contract_manifest(manifest, matrix, commands, **inputs) == manifest
    assert contract_manifest(dict(reversed(list(matrix.items()))), commands, **inputs) == manifest
    with pytest.raises(ValueError, match="binding mismatch"):
        verify_contract_manifest(manifest, matrix, commands, **(inputs | {"artifact": _sha("other")}))


def test_closed_schema_unknown_profile_and_synthetic_provider_without_sdks():
    request, context = _scenario()
    assert validate("request", request) == request
    request["profile"] = "unknown"
    assert evaluate(request, context, now=NOW)["reason"] == "INVALID_REQUEST"
    request, context = _scenario()
    context["capability_state"]["unsafe-extra"] = context["capability_state"]["read"]
    assert evaluate(request, context, now=NOW)["reason"] == "INVALID_CONTEXT"
    request, context = _scenario()
    probe = (
        "import json,sys; from assurance.contracts import evaluate; "
        "r,c,n=json.load(sys.stdin); assert evaluate(r,c,now=n)['outcome']=='allow'; "
        "assert not {'openai','anthropic','mcp'}.intersection(sys.modules)"
    )
    subprocess.run([sys.executable, "-B", "-c", probe], cwd=WEB,
                   input=json.dumps([request, context, NOW]), text=True, check=True)


def test_operational_api_accounting_is_explicit_and_never_waives_existing_reservation():
    request, context = _scenario('B1', 'jai_dispatch', carrier='api')
    context['api_enabled'] = True
    assert evaluate(request, context, now=NOW)['reason'] == 'BUDGET_NOT_READY'
    context['carrier']['accounting'] = 'operational-only'
    context['capability_state'].pop('budget-readiness')
    context['evidence'] = [row for row in context['evidence'] if row['capability'] != 'budget-readiness']
    assert evaluate(request, context, now=NOW)['outcome'] == 'allow'
    assert evaluate(request, context, now=NOW, defer_api_budget=True)['outcome'] == 'deny'
    _budget(request, context)
    assert evaluate(request, context, now=NOW)['reason'] == 'BUDGET_BINDING_MISMATCH'
    context['carrier']['accounting'] = 'reserved'
    assert evaluate(request, context, now=NOW)['outcome'] == 'blocked'
    native_request, native_context = _scenario('B1', 'jai_dispatch', carrier='native')
    native_context['carrier']['accounting'] = 'operational-only'
    assert evaluate(native_request, native_context, now=NOW)['reason'] == 'INVALID_CONTEXT'
