# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Pure versioned assurance decisions over prevalidated server facts."""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping
import hashlib
import json
from pathlib import Path

from jsonschema import Draft202012Validator
from referencing import Registry, Resource

from .profiles import (
    CAPABILITIES, CEILINGS, ENDORSEMENTS, OPERATIONS, PROFILE_REQUIREMENTS,
    TRACE_REQUIRED, _NATIVE_FIRST, _command_operation,
)

_SCHEMA = json.loads(Path(__file__).with_name("contract.schema.json").read_bytes())
_URI = "urn:jai:web:assurance:1"
_REGISTRY = Registry().with_resource(_URI, Resource.from_contents(_SCHEMA))
_TYPES = frozenset({
    "request", "context", "evidence", "release_input", "manifest", "host_declaration",
    "profile_matrix", "command_matrix", "deployment_authentication",
})
_VALIDATORS = {
    kind: Draft202012Validator({"$ref": f"{_URI}#/$defs/{kind}"}, registry=_REGISTRY) for kind in _TYPES
}
_PLAN_UNKNOWN = {"unknown", "unobserved", "not-applicable"}
_GATE_CAPABILITIES = {
    "lite-feasibility", "mcp-read-feasibility", "mcp-write-feasibility",
    "lite-production", "lite-script-production", "mcp-binding-production", "native-carrier-production",
    *(f"release-gate-{letter}" for letter in "abcdefgh"),
}


def validate(kind, value):
    """Validate a versioned assurance document against its closed schema.

    Args:
        kind: One of the named versioned documents in the assurance schema.
        value: JSON-compatible document at that boundary.
    Returns:
        The validated value, with no mutation.
    Raises:
        ValueError: Unknown kind, malformed schema or inconsistent evidence.
    """
    if kind not in _VALIDATORS or not _VALIDATORS[kind].is_valid(value):
        raise ValueError(f"invalid assurance document: {kind}")
    if kind == "evidence":
        _validate_evidence(value)
    elif kind == "context":
        if "accounting" in value["carrier"] and value["carrier"]["kind"] != "api":
            raise ValueError("API accounting requires the API carrier")
        if set(value["capability_state"]) - set(CAPABILITIES):
            raise ValueError("unknown capability state")
        if not set(value["configured_profiles"]) <= set(value["design_profiles"]):
            raise ValueError("profile configured outside design scope")
        if value["scope"]["policy"] != value["policy"]["digest"]:
            raise ValueError("policy digest disagrees with context scope")
        if set(e["capability"] for e in value["evidence"]) - set(CAPABILITIES):
            raise ValueError("unknown operation evidence capability")
        _validate_evidence_set(value["evidence"])
        if any(count != 1 for count in Counter(item["kind"] for item in value["endorsements"]).values()):
            raise ValueError("ambiguous request endorsements")
    elif kind == "release_input":
        identities = [
            (target["profile"], *(target["scope"][key] for key in ("host", "surface", "plan", "workspace")))
            for target in value["targets"]
        ]
        if len(identities) != len(set(identities)):
            raise ValueError("ambiguous release profile targets")
        legacy = value["schema_version"] == "jai-web-release-input/1"
        for target in value["targets"]:
            evidence = target["evidence"]
            if not legacy:
                if any(row["profile"] != target["profile"] for row in evidence):
                    raise ValueError("release evidence is for a different profile")
                evidence = [row["evidence"] for row in evidence]
            scope = target["scope"]
            if "work_observation_sha256" in scope:
                if (legacy or target["profile"] != "A" or target["lite_mode"] != "markdown-only"
                        or (scope["host"], scope["surface"]) != ("chatgpt", "work")
                        or scope["runtime"] is not None):
                    raise ValueError("Work observation requires a v2 Markdown-only Lite target")
            elif any("work_observation_sha256" in witness["scope"] for witness in evidence):
                raise ValueError("Work observation evidence requires an observation-bound target")
            supported = _GATE_CAPABILITIES - {"lite-script-production"} if legacy else _GATE_CAPABILITIES
            if set(e["capability"] for e in evidence) - supported:
                raise ValueError("unknown release gate capability")
            _validate_evidence_set(evidence)
    return value


def _validate_evidence(value):
    classification, outcome = value["evidence_class"], value["outcome"]
    if classification == "LIVE_VERIFIED":
        expiry = value["expires_at"]
        if (value["stage"] == "research" or value["observation"] not in {"observed", "trace"}
                or expiry is None or expiry <= value["observed_at"] or outcome not in {"PASS", "FAIL"}):
            raise ValueError("invalid live evidence")
    if classification == "OPERATOR_REPORTED_CONTENT_MATCH" and (
        value["observation"] != "content" or outcome != "PASS"
    ):
        raise ValueError("invalid operator content observation")
    if classification in {"UNVERIFIED", "DEFERRED", "UNSUPPORTED", "BLOCKED"} and outcome == "PASS":
        raise ValueError("unverified evidence cannot record PASS")


def _validate_evidence_set(evidence):
    ids = set()
    for entry in evidence:
        _validate_evidence(entry)
        if entry["id"] in ids:
            raise ValueError("duplicate evidence identity")
        ids.add(entry["id"])


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")


def _digest(domain, value):
    return hashlib.sha256(domain.encode("ascii") + b"\0" + _canonical(value)).hexdigest()


def request_digest(request):
    """Return the domain-separated digest of an exact assurance request.

    Args:
        request: Closed v1 request with canonical opaque identifiers and payload digest.
    Returns:
        The SHA-256 request binding. The native signer uses its separate byte contract.
    Raises:
        ValueError: The request fails schema validation.
    """
    return _digest("jai-web-request/1", validate("request", request))


def contract_manifest(matrix, commands, *, canonical_source, policy, artifact):
    """Build the deterministic digest envelope for profile and command data.

    Args:
        matrix, commands: JSON-ready design projections.
        canonical_source, policy, artifact: Exact SHA-256 identities from their
            respective authoritative sources or candidate build.
    Returns:
        A closed manifest with independent profile and command digest domains.
    Raises:
        ValueError, TypeError: A noncanonical value or malformed digest.
    """
    validate("profile_matrix", matrix)
    validate("command_matrix", commands)
    return validate("manifest", {
        "schema_version": "jai-web-contract-manifest/1",
        "matrix_sha256": _digest("jai-web-profile-matrix/1", matrix),
        "commands_sha256": _digest("jai-web-command-matrix/1", commands),
        "canonical_source_sha256": canonical_source, "policy_sha256": policy, "artifact_sha256": artifact,
    })


def verify_contract_manifest(manifest, matrix, commands, *, canonical_source, policy, artifact):
    """Match a manifest to the exact design data and trusted build inputs.

    Args:
        manifest: Previously received v1 integrity envelope.
        matrix, commands: Candidate design projections to admit.
        canonical_source, policy, artifact: Trusted exact digest identities.
    Returns:
        The validated manifest when every binding matches.
    Raises:
        ValueError, TypeError: Malformed data or a stale or mismatched digest.
    """
    validate("manifest", manifest)
    if manifest != contract_manifest(matrix, commands, canonical_source=canonical_source,
                                     policy=policy, artifact=artifact):
        raise ValueError("contract manifest binding mismatch")
    return manifest


def _decision(outcome, reason, *, request=None, context=None, required=(), effective=(), evidence=(),
              alternatives=(), trust=None):
    return {
        "outcome": outcome, "reason": reason,
        "authorization": ("preview-only" if reason == "PREVIEW_ONLY" else
                          "feasibility-only" if reason in {"FEASIBILITY_READ", "FEASIBILITY_WORKFLOW"} else
                          "authorized" if outcome == "allow" else outcome),
        "requested_profile": request["profile"] if request else None,
        "design_supported_profiles": sorted(context["design_profiles"]) if context else [],
        "effective_capabilities": sorted(effective) if reason in {"AUTHORIZED", "DEPLOYMENT_ADMITTED"} else [],
        "verified_capabilities": sorted(effective),
        "qualification": {"AUTHORIZED": "scope-verified", "DEPLOYMENT_ADMITTED": "deployment-admitted",
                          "PREVIEW_ONLY": "preview"}.get(reason, "unqualified"),
        "required": sorted(required), "alternatives": list(alternatives), "trust": trust,
        "provenance": {
            "request_sha256": request_digest(request) if request else None,
            "scope": dict(context["scope"]) if context else None,
            "evidence_ids": sorted(evidence),
            "evidence_sha256": {
                row["id"]: _digest("jai-web-capability-evidence/1", row)
                for row in context["evidence"] if row["id"] in evidence
            } if context else {},
            "authority_receipt_sha256": (
                context["authority"]["receipt_sha256"]
                if outcome == "allow" and reason in {"AUTHORIZED", "DEPLOYMENT_ADMITTED"} and request
                and OPERATIONS[request["operation"]].authority else None
            ),
        },
    }


def _qualification(evidence, scope, capability, stage, now, *, trace=False):
    matching = [e for e in evidence if e["capability"] == capability and e["stage"] == stage and e["scope"] == scope]
    if len(matching) > 1:
        return None, "AMBIGUOUS_EVIDENCE"
    if not matching:
        return None, "MISSING_SCOPE_MATCHED_EVIDENCE"
    row = matching[0]
    if row["evidence_class"] != "LIVE_VERIFIED" or row["outcome"] != "PASS":
        return None, "UNQUALIFIED_EVIDENCE"
    if trace and row["observation"] != "trace":
        return None, "EXECUTION_TRACE_REQUIRED"
    if not row["observed_at"] <= now < row["expires_at"]:
        return None, "STALE_EVIDENCE"
    return row["id"], None


def capability_report(context, *, now):
    """Report scoped capability readiness without deciding any operation.

    Args:
        context: Closed, trusted host and evidence context.
        now: Explicit UTC epoch seconds from the evaluating host.
    Returns:
        Per-capability provider state and production qualification result.
    Raises:
        ValueError: Invalid context or evaluation clock.
    """
    validate("context", context)
    if type(now) is not int or now < 0:
        raise ValueError("invalid evaluation clock")
    scope = context["scope"]
    report = {}
    for capability in CAPABILITIES:
        provider_state = context["capability_state"].get(capability)
        if context["disposition"] != "active":
            evidence, reason = None, "SURFACE_NOT_ACTIVE"
        elif any(scope[key] in _PLAN_UNKNOWN for key in ("plan", "workspace", "host_version")):
            evidence, reason = None, "UNOBSERVED_HOST_SCOPE"
        elif provider_state != {"support": "supported", "configuration": "configured", "availability": "available"}:
            evidence, reason = None, "CAPABILITY_NOT_AVAILABLE"
        else:
            evidence, reason = _qualification(context["evidence"], scope, capability, "production", now,
                                              trace=capability in TRACE_REQUIRED)
        report[capability] = {"provider_state": dict(provider_state) if provider_state else None,
                              "qualification": "unqualified" if reason else "scope-verified",
                              "evidence_id": evidence, "reason": reason}
    return report


def _alternatives(request, context):
    profiles = set(context["design_profiles"])
    if request["profile"] in {"B0", "B1"} and "B-read" in profiles:
        return [{"profile": "B-read", "status": "separate-request-and-qualification"}]
    if (request["profile"] == "A" and request["command"] == "sabsa" and "C" in profiles
            and context["draft_enabled"] and "C" in context["configured_profiles"]):
        return [{"profile": "C", "status": "explicit-opt-in-and-separate-qualification"}]
    return []


def _caller(request, context, operation, receipt_relay):
    actor = context["actor"]
    if not actor or not actor["authenticated"]:
        return "UNAUTHENTICATED"
    if any(actor[key] != request[key] for key in ("tenant", "engagement", "object")):
        return "OBJECT_NOT_AUTHORIZED"
    if actor["revision"] != request["revision"]:
        return "STALE_REVISION"
    required_principal = "operator" if receipt_relay else operation.principal
    if required_principal and actor["kind"] != required_principal:
        return "PRINCIPAL_NOT_AUTHORIZED"
    if actor["kind"] == "reviewer" and operation.effect in {"write", "dispatch"}:
        return "REVIEWER_WRITE_DENIED"
    grant = "jai_submit_receipt" if receipt_relay else request["operation"]
    if operation.scope not in actor["scopes"] or grant not in actor["operations"]:
        return "OPERATION_NOT_AUTHORIZED"
    if not context["policy"]["allowed"] or context["policy"]["guard"] not in {"not-required", "satisfied"}:
        return "NATIVE_POLICY_DENIED"
    return None


def _authority(request, context, operation, now):
    proof = context["authority"]
    if not proof or not context["native_request_sha256"] or not proof["verified"]:
        return "MISSING_VERIFIED_RECEIPT"
    if proof["purpose"] != operation.authority:
        return "WRONG_AUTHORITY_PURPOSE"
    if proof["decision"] != "APPROVE":
        return "AUTHORITY_DENIED"
    if proof["revoked"] or proof["replayed"] or not proof["bound"]:
        return "RECEIPT_NOT_APPLICABLE"
    if not proof["verified_at"] <= now < proof["expires_at"]:
        return "STALE_AUTHORITY"
    if (proof["native_request_sha256"] != context["native_request_sha256"]
            or proof["request_sha256"] != request_digest(request)
            or proof["policy_sha256"] != context["scope"]["policy"]):
        return "AUTHORITY_BINDING_MISMATCH"
    return None


def _endorsements(request, context, now):
    required = ENDORSEMENTS.get(request["operation"], frozenset())
    binding = request_digest(request)
    valid = {
        item["kind"] for item in context["endorsements"] if item["outcome"] == "PASS"
        and item["request_sha256"] == binding and now < item["expires_at"]
    }
    return required - valid


def _budget(request, context, now):
    budget = context["budget"]
    if not context["api_enabled"]:
        return "API_DISABLED"
    if context["carrier"].get("accounting") == "operational-only":
        return None if budget is None else "BUDGET_BINDING_MISMATCH"
    if (not budget or not budget["authorized"] or not budget["reserved"] or not budget["estimated_tokens"]
            or budget["request_sha256"] != request_digest(request) or now >= budget["expires_at"]):
        return "BUDGET_NOT_READY"
    if (budget["estimated_tokens"] > budget["remaining_tokens"]
            or budget["estimated_cost_micros"] > budget["remaining_cost_micros"]):
        return "BUDGET_EXCEEDED"
    return None


def _capabilities(request, context, operation):
    required = PROFILE_REQUIREMENTS[request["profile"]] | set(operation.capabilities)
    if request["profile"].startswith("B") and operation.effect in {"write", "dispatch"}:
        required |= {"write"}
    if operation.authority:
        required |= {"receipt-verification"}
    if request["profile"] == "B1" and context["carrier"]["kind"] == "api":
        required |= {"api-dispatch"}
        if context["carrier"].get("accounting") != "operational-only":
            required |= {"budget-readiness"}
    return required


def _live_checks(request, context, operation, now, receipt_relay, probe_reason, defer_api_budget=False):
    profile, action, scope = request["profile"], request["operation"], context["scope"]
    if profile not in context["configured_profiles"]:
        return "blocked", "PROFILE_NOT_CONFIGURED", (), (), ()
    host_scope_fields = ("plan", "workspace") if probe_reason == "DEPLOYMENT_ADMITTED" else (
        "plan", "workspace", "host_version")
    if probe_reason != "FEASIBILITY_READ" and any(scope[key] in _PLAN_UNKNOWN for key in host_scope_fields):
        return "blocked", "UNOBSERVED_HOST_SCOPE", (), (), ()
    if profile.startswith("B") and scope["runtime"] is None:
        return "blocked", "RUNTIME_IDENTITY_REQUIRED", (), (), ()
    if profile == "C" and not context["draft_enabled"]:
        return "blocked", "DRAFT_PROFILE_DISABLED", (), (), ()
    if profile == "B1":
        carrier = context["carrier"]
        if (scope["carrier"] is None or carrier["kind"] == "none" or carrier["configuration"] != "configured"
                or (action in _NATIVE_FIRST and carrier["assignment"] is None
                    and not (receipt_relay and probe_reason == "DEPLOYMENT_ADMITTED"
                             and action in {"accept", "release"}))):
            return "blocked", "CARRIER_NOT_READY", ("native-delegation",), (), ()
        if request["carrier"] != carrier["kind"]:
            return "deny", "CARRIER_MISMATCH", (), (), ()
        if carrier["kind"] == "api":
            if not context["api_enabled"]:
                return "blocked", "API_DISABLED", ("api-dispatch",), (), ()
            if (operation.effect == "dispatch" and not defer_api_budget
                    and (reason := _budget(request, context, now))):
                return "blocked", reason, ("budget-readiness",), (), ()
    elif request["carrier"] != "none":
        return "deny", "UNEXPECTED_CARRIER", (), (), ()
    if reason := _caller(request, context, operation, receipt_relay):
        state = "blocked" if reason == "STALE_REVISION" else "deny"
        return state, reason, (), (), ()
    required = _capabilities(request, context, operation)
    effective, proof_ids, unmet, failures = set(), set(), set(), set()
    for capability in sorted(required):
        state = context["capability_state"].get(capability)
        if state != {"support": "supported", "configuration": "configured", "availability": "available"}:
            unmet.add(capability)
            failures.add("CAPABILITY_NOT_AVAILABLE")
            continue
        if probe_reason:
            if probe_reason == "DEPLOYMENT_ADMITTED":
                effective.add(capability)
            continue
        proof, failure = _qualification(context["evidence"], scope, capability, "production", now,
                                        trace=capability in TRACE_REQUIRED)
        if failure:
            unmet.add(capability)
            failures.add(failure)
        else:
            effective.add(capability)
            proof_ids.add(proof)
    if unmet:
        reason = next(reason for reason in (
            "AMBIGUOUS_EVIDENCE", "STALE_EVIDENCE", "EXECUTION_TRACE_REQUIRED", "UNQUALIFIED_EVIDENCE",
            "MISSING_SCOPE_MATCHED_EVIDENCE", "CAPABILITY_NOT_AVAILABLE",
        ) if reason in failures)
        return "blocked", reason, unmet, effective, proof_ids
    if operation.authority and (reason := _authority(request, context, operation, now)):
        return "blocked", reason, ("receipt-verification",), effective, proof_ids
    if missing := _endorsements(request, context, now):
        return "blocked", "MISSING_INDEPENDENT_GATES", missing, effective, proof_ids
    return "allow", probe_reason or "AUTHORIZED", (), effective, proof_ids


_WORKFLOW_PROBE_OPERATIONS = frozenset({
    "jai_capabilities", "jai_route", "jai_get_contract", "jai_list_workflows", "jai_get_status", "jai_verify",
    "jai_create_engagement", "jai_get_draft", "jai_submit_result", "jai_resume", "jai_submit_receipt", "apply_authority",
})
_GOVERNED_ADMITTED_OPERATIONS = frozenset({
    "jai_dispatch", "jai_job_status", "jai_cancel_job", "jai_submit_receipt",
    "apply_authority", "accept", "release",
})


def evaluate(request, context, *, now, commands=None, receipt_relay=False, read_probe_until=None,
             workflow_probe_until=None, workflow_admission=None, defer_api_budget=False):
    """Evaluate an exact operation over trusted server context. Never executes it.

    Args:
        request: Untrusted v1 operation request, with no authority assertions.
        context: V1 facts assembled by a trusted adapter, authorization and native
            policy layer. Never populate these facts from the model or request.
        now: Explicit UTC epoch seconds from the evaluating host.
        commands: Optional canonical command matrix for named command requests.
        receipt_relay: Trusted adapter flag for a native authority effect relayed
            by an operator explicitly granted public receipt submission. All
            native proof, profile and endorsement gates still apply.
        read_probe_until: Exclusive UTC deadline for a trusted synthetic W00-M
            fixture. Current caller and capability checks apply. No production
            qualification or capability evidence is granted.
        workflow_probe_until: Exclusive UTC deadline for an operator-enrolled
            disposable workflow fixture. All access and native proof gates still apply.
        workflow_admission: Trusted in-process managed listener admission. The
            exact deployment, scope, window and local revocation remain checked.
            No LIVE_VERIFIED evidence is created.
        defer_api_budget: Trusted managed job ingress preliminary decision, before
            the coordinator reserves the exact launch. Never set in launch authorization.
    Returns:
        Structured allow, deny, blocked or deferred decision, including scope,
        unmet evidence, optional explicit alternatives and request provenance.
        Design allow is preview only; application still requires server checks.
    """
    try:
        validate("request", request)
    except ValueError:
        return _decision("deny", "INVALID_REQUEST")
    try:
        validate("context", context)
        if type(now) is not int or now < 0:
            raise ValueError("invalid evaluation clock")
    except ValueError:
        return _decision("deny", "INVALID_CONTEXT", request=request)

    def decide(outcome, reason, **options):
        return _decision(outcome, reason, request=request, context=context, **options)

    action, profile, command = request["operation"], request["profile"], request["command"]
    operation = OPERATIONS.get(action)
    if operation is None:
        return decide("deny", "UNSUPPORTED_OPERATION")
    read_probe = read_probe_until is not None
    if read_probe and (type(read_probe_until) is not int or now >= read_probe_until
                       or profile != "B-read" or operation.effect != "read"
                       or request["mode"] != "live" or request["origin"] != "ordinary"
                       or command is not None or operation.authority or receipt_relay
                       or context["scope"]["fixture"] is None
                       or (context["scope"]["host"], context["scope"]["surface"]) != ("chatgpt", "work")):
        return decide("deny", "FEASIBILITY_BOUNDARY")
    workflow_probe = workflow_probe_until is not None
    if workflow_probe and (read_probe or type(workflow_probe_until) is not int
                           or not now < workflow_probe_until <= now + 86_400
                           or profile != "B0" or action not in _WORKFLOW_PROBE_OPERATIONS
                           or request["mode"] != "live" or request["origin"] != "ordinary"
                           or command is not None or (action == "apply_authority") != receipt_relay
                           or context["scope"]["fixture"] is None
                           or (context["scope"]["host"], context["scope"]["surface"]) != ("chatgpt", "work")):
        return decide("deny", "FEASIBILITY_BOUNDARY")
    if workflow_admission is not None:
        from authentication.workflow_admission import WorkflowAdmission

        governed = (type(workflow_admission) is WorkflowAdmission and workflow_admission.profile == "B1"
                    and workflow_admission.qualification_sha256 is not None)
        admitted_read = (type(workflow_admission) is WorkflowAdmission
                       and (workflow_admission.remote or workflow_admission.local)
                       and workflow_admission.profile == "B-read")
        expected_profile = "B1" if governed else "B-read" if admitted_read else "B0"
        admitted_operations = (_GOVERNED_ADMITTED_OPERATIONS if governed else
                               CEILINGS["B-read"] if admitted_read else _WORKFLOW_PROBE_OPERATIONS)
        if (type(workflow_admission) is not WorkflowAdmission or workflow_admission.profile != expected_profile
                or read_probe or workflow_probe or profile != expected_profile or action not in admitted_operations
                or request["mode"] != "live" or request["origin"] != "ordinary"
                or command is not None or bool(operation.authority) != receipt_relay
                or governed and (context["carrier"]["kind"] != workflow_admission.carrier_kind
                                 or (not workflow_admission.remote and
                                     (context["scope"]["host"], context["scope"]["surface"]) != ("chatgpt", "work"))
                                 or not workflow_admission.current(now))
                or not workflow_admission.covers(context["scope"], now)):
            return decide("deny", "DEPLOYMENT_ADMISSION_REQUIRED")
    if defer_api_budget and (workflow_admission is None or workflow_admission.carrier_kind != "api"
                             or action != "jai_dispatch" or receipt_relay):
        return decide("deny", "DEPLOYMENT_ADMISSION_REQUIRED")
    if receipt_relay and (not operation.authority or request["mode"] != "live" or command is not None):
        return decide("deny", "UNSUPPORTED_OPERATION")
    if operation.purpose != request["purpose"]:
        return decide("deny", "WRONG_OPERATION_PURPOSE")
    if command is not None and (not isinstance(commands, dict) or command not in commands.get("commands", {})):
        return decide("deny", "UNKNOWN_COMMAND")
    if context["disposition"] == "deferred":
        return decide("deferred", "SURFACE_DEFERRED")
    if context["disposition"] == "unsupported" or profile not in context["design_profiles"]:
        return decide("deny", "PROFILE_UNSUPPORTED")
    if action not in CEILINGS[profile]:
        return decide("deny", "PROFILE_CEILING", alternatives=_alternatives(request, context))
    if command is not None and _command_operation(command, profile) != action:
        return decide("deny", "COMMAND_UNAVAILABLE", alternatives=_alternatives(request, context))
    if profile == "C" and not request["opt_in"]:
        return decide("deny", "EXPLICIT_DRAFT_OPT_IN_REQUIRED")
    if request["origin"] == "draft-checkpoint" and action not in {
        "draft_checkpoint_import", "draft_checkpoint_handoff", "jai_import_evidence",
    }:
        return decide("deny", "DRAFT_CANNOT_CONFER_AUTHORITY")
    if request["mode"] == "design":
        return decide("allow", "PREVIEW_ONLY")
    probe_reason = ("FEASIBILITY_READ" if read_probe else "FEASIBILITY_WORKFLOW" if workflow_probe else
                    "DEPLOYMENT_ADMITTED" if workflow_admission is not None else None)
    outcome, reason, required, effective, evidence = _live_checks(
        request, context, operation, now, receipt_relay, probe_reason, defer_api_budget)
    trust = None
    if outcome == "allow":
        if profile == "C":
            trust = "draft-incomplete-not-governed"
        if action in {"draft_checkpoint_handoff", "jai_import_evidence"} and (
                profile == "C" or request["origin"] == "draft-checkpoint"):
            trust = "untrusted-input-reissue-assignments"
    return decide(outcome, reason, required=required, effective=effective, evidence=evidence, trust=trust,
                  alternatives=_alternatives(request, context) if outcome != "allow" else ())


def release_gate(candidate, *, now, active_surfaces=None, verified_work_observations=None):
    """Report scoped Lite production, MCP production or release qualification obligations without publishing anything.

    Args:
        candidate: Versioned targets assembled from verified host, production and
            release evidence. Version 1 retains the all-profile release qualification gate.
            Version 2 evaluates one profile using profile-bound evidence.
        now: Explicit UTC epoch seconds from the evaluating host.
        active_surfaces: Trusted set of (host, surface) pairs from the current
            approved handoff. Version 2 requires this authorization boundary.
        verified_work_observations: Optional trusted mapping from exact Work
            observation record digests to their verified complete target scopes.
            Required for v2 Markdown-only Lite targets carrying such a digest.
            The caller verifies the observation and its scope before admission.
    Returns:
        Gate status, exact unmet evidence per profile and matched evidence IDs.
    """
    try:
        validate("release_input", candidate)
        if type(now) is not int or now < 0:
            raise ValueError("invalid clock")
    except ValueError:
        return {"status": "deny", "reason": "INVALID_RELEASE_INPUT", "missing": {}, "evidence_ids": []}
    # Earlier evidence documents use these immutable gate identifiers.
    gate = {"W06": "lite-production", "W16": "mcp-production", "W20": "release-qualification"}.get(
        candidate["gate"], candidate["gate"]
    )
    targets = candidate["targets"]
    declared = {target["profile"] for target in targets}
    profiles = {
        "lite-production": {"A"}, "mcp-production": {"B-read", "B0", "B1"},
        "release-qualification": {"A", "B-read", "B0", "B1"},
    }[gate]
    legacy = candidate["schema_version"] == "jai-web-release-input/1"
    if legacy and gate == "release-qualification" and not profiles <= declared:
        return {"status": "blocked", "reason": "MANDATORY_PROFILES_REQUIRED",
                "missing": {profile: ["profile"] for profile in sorted(profiles - declared)}, "evidence_ids": []}
    if not declared <= profiles or (not legacy and len(declared) != 1):
        return {"status": "deny", "reason": "WRONG_GATE_PROFILE", "missing": {}, "evidence_ids": []}
    missing, evidence_ids = {}, set()
    not_applicable = {}
    dimensions = ("host", "surface", "plan", "workspace", "host_version", "source", "policy")
    release_target = None
    def target_key(target):
        return (target["profile"], *(target["scope"][key] for key in ("host", "surface", "plan", "workspace")))

    for target in sorted(targets, key=target_key):
        profile = target["profile"]
        label = ":".join(target_key(target))
        scope, feasible = target["scope"], target.get("feasibility_scope")
        requires_feasibility = legacy or profile != "A"
        evidence = target["evidence"] if legacy else [row["evidence"] for row in target["evidence"]]
        excluded = set()
        if not legacy and gate == "release-qualification":
            if profile == "A":
                excluded.update("def")
            elif profile == "B-read":
                excluded.add("e")
            not_applicable[label] = [f"release-gate-{letter}" for letter in sorted(excluded)]
            if profile != "B1":
                not_applicable[label].append("native-carrier-production")
        if not legacy and (profile != "A" or target["lite_mode"] == "markdown-only"):
            not_applicable.setdefault(label, []).append("lite-script-production")
        binding = tuple(scope[key] for key in ("host", "surface", "source", "policy"))
        if release_target is None:
            release_target = binding
        if (target["disposition"] != "active" or (not legacy and (
                not isinstance(active_surfaces, (set, frozenset))
                or (scope["host"], scope["surface"]) not in active_surfaces))):
            missing[label] = ["surface-deferred-or-unsupported"]
            continue
        observation = scope.get("work_observation_sha256")
        if observation is not None and (
                not isinstance(verified_work_observations, Mapping)
                or verified_work_observations.get(observation) != scope):
            missing[label] = ["verified-work-observation"]
            continue
        if (binding != release_target or (requires_feasibility and (
                    any(scope[key] != feasible[key] for key in dimensions) or scope["artifact"] == feasible["artifact"]
                    or scope.get("deployment_authentication") != feasible.get("deployment_authentication")))
                or (observation is None and any(
                    scope[key] in _PLAN_UNKNOWN for key in ("plan", "workspace", "host_version")))
                or (not legacy and profile != "B1" and (target["carrier"] != "none" or scope["carrier"] is not None))
                or (profile.startswith("B") and scope["runtime"] is None)
                or (profile == "B1" and scope["carrier"] is None)):
            missing[label] = ["exact-scope"]
            continue
        if profile == "A":
            checks = [("lite-production", "production")]
            if legacy:
                checks.insert(0, ("lite-feasibility", "host"))
            elif target["lite_mode"] == "bundled-script":
                checks.append(("lite-script-production", "production"))
        else:
            checks = [("mcp-read-feasibility", "host"), ("mcp-binding-production", "production")]
        if profile in {"B0", "B1"}:
            checks.append(("mcp-write-feasibility", "host"))
        if gate == "release-qualification":
            if profile == "B1":
                if target["carrier"] != "native":
                    missing[label] = ["required-native-carrier"]
                checks.append(("native-carrier-production", "production"))
            checks.extend((f"release-gate-{letter}", "production") for letter in "abcdefgh" if letter not in excluded)
        for capability, stage in checks:
            trace = capability in {"native-carrier-production", "lite-script-production"} or (
                legacy and capability in {"lite-feasibility", "lite-production"})
            proof, failure = _qualification(evidence, feasible if stage == "host" else scope,
                                            capability, stage, now, trace=trace)
            if proof:
                evidence_ids.add(proof)
            else:
                missing.setdefault(label, []).append(f"{capability}:{failure}")
    result = {"status": "blocked" if missing else "pass", "reason": "MISSING_RELEASE_EVIDENCE" if missing else "GATES_MET",
              "missing": missing, "evidence_ids": sorted(evidence_ids)}
    if not legacy:
        result["not_applicable"] = not_applicable
    return result
