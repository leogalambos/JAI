# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Validate the release prerequisite graph and evaluate readiness and release evidence."""

from collections.abc import Mapping
from datetime import datetime, timedelta
from graphlib import TopologicalSorter
from hashlib import sha256
import re

from jsonschema import Draft202012Validator

from assurance.contracts import _PLAN_UNKNOWN, _REGISTRY, _qualification, release_gate, validate
from assurance.profiles import PROFILE_REQUIREMENTS
from ir import _decode, encode
from scoped_qualification import validate_completion, validate_scope


_LEGACY = "jai-web-release-readiness/3"
_CURRENT = "jai-web-release-readiness/4"
_RELEASE_PROFILES = PROFILE_REQUIREMENTS.keys() - {"C"}
_DIGEST = re.compile(r"[a-f0-9]{64}")
_REVISION = re.compile(r"[a-f0-9]{40}|[a-f0-9]{64}")
_LEGACY_RELEASE_POLICY_FIELDS = {"schema_version", "artifact_signing_default", "chatgpt_work_a_lite_signing"}
_SOURCE_RELEASE_POLICY_FIELDS = {"schema_version", "artifact_signing_default", "canonical_repository"}
_RELEASE_VERSION = re.compile(r"[0-9]{2}\.(0[1-9]|1[0-2])\.[0-9]+")
_REPOSITORY = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+")
_DEPLOYMENT_BOUND = {"mcp-host-support", "mcp-production"}
_OFFLINE_RELEASE = "jai-web-release-input/4"
_OFFLINE_COMPLETION = "jai-web-distribution-release-completion/1"
_GOVERNED_OFFLINE_COMPLETION = "jai-web-distribution-release-completion/2"
_OFFLINE_GATES = frozenset("ABCDEFGH")
_COMPOSITIONAL = {"mcp-binding-production", "release-gate-c"}
_CRITERIA = sorted(_COMPOSITIONAL | {f"release-gate-{letter}" for letter in "abdfgh"})
_RECORD = Draft202012Validator({
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "B-read compositional release qualification",
    "$defs": {
        "digest": {"$ref": "urn:jai:web:assurance:1#/$defs/sha256"},
        "criterion": {
            "type": "object",
            "properties": {
                "evidence_class": {"enum": ["COMPOSITIONAL", "COMPONENT_VERIFIED"]},
                "evidence_sha256": {"$ref": "#/$defs/digest"}
            },
            "required": ["evidence_class", "evidence_sha256"],
            "additionalProperties": False,
        }
    },
    "type": "object",
    "properties": {
        "schema_version": {"const": "jai-web-compositional-qualification/1"},
        "profile": {"const": "B-read"},
        "scope": {"$ref": "urn:jai:web:assurance:1#/$defs/scope"},
        "feasibility_scope": {"$ref": "urn:jai:web:assurance:1#/$defs/scope"},
        "host_witness_sha256": {"$ref": "#/$defs/digest"},
        "verified_at": {"$ref": "urn:jai:web:assurance:1#/$defs/utc_seconds"},
        "expires_at": {"$ref": "urn:jai:web:assurance:1#/$defs/utc_seconds"},
        "predecessors": {
            "type": "object",
            "properties": {
                "mcp-host-support": {"$ref": "#/$defs/digest"},
                "mcp-production": {"$ref": "#/$defs/digest"},
                "installer-verification": {"$ref": "#/$defs/digest"}
            },
            "required": ["mcp-host-support", "mcp-production", "installer-verification"],
            "additionalProperties": False,
        },
        "owner_decision_sha256": {"$ref": "#/$defs/digest"},
        "residual_limitations": {
            "type": "object",
            "properties": {
                "zip_import": {"const": "NOT_OBSERVED"},
                "zip_attachment": {"const": "NOT_OBSERVED"},
                "zip_attached_operations": {"const": "NOT_OBSERVED"}
            },
            "required": ["zip_import", "zip_attachment", "zip_attached_operations"],
            "additionalProperties": False,
        },
        "criteria": {
            "type": "object",
            "propertyNames": {"enum": _CRITERIA},
            "additionalProperties": {"$ref": "#/$defs/criterion"}
        }
    },
    "required": [
        "schema_version", "profile", "scope", "feasibility_scope", "host_witness_sha256",
        "verified_at", "expires_at", "predecessors", "owner_decision_sha256",
        "residual_limitations", "criteria",
    ],
    "additionalProperties": False,
}, registry=_REGISTRY)


def _compositional_target(candidate):
    if candidate.keys() != {"schema_version", "gate", "targets", "qualification_evidence_sha256"}:
        raise ValueError("invalid compositional release input fields")
    validate("release_input", {"schema_version": "jai-web-release-input/2",
                               "gate": candidate["gate"], "targets": candidate["targets"]})
    reference = candidate["qualification_evidence_sha256"]
    if (candidate["schema_version"] != "jai-web-release-input/3"
            or candidate["gate"] not in {"W20", "release-qualification"}
            or len(candidate["targets"]) != 1
            or not isinstance(reference, str) or not _DIGEST.fullmatch(reference)):
        raise ValueError("invalid compositional release input")
    target, = candidate["targets"]
    scope = target["scope"]
    if (target["profile"] != "B-read" or (scope["host"], scope["surface"]) != ("chatgpt", "work")
            or scope.get("deployment_authentication", {}).get("mode") != "private-tunnel-single-user"
            or scope.get("work_observation_sha256") is not None
            or target["carrier"] != "none" or scope["carrier"] is not None):
        raise ValueError("unsupported compositional release target")
    return target, reference


def _compositional_release_gate(candidate: dict, *, now: int, active_surfaces,
                               verified_qualification_evidence: Mapping | None = None) -> dict:
    """Evaluate the exact v3 B-read target using a trusted evidence admission.

    Args:
        candidate: Single B-read release input with an exact evidence record digest.
        now: Explicit nonnegative UTC epoch seconds.
        active_surfaces: Trusted owner-approved host/surface pairs.
        verified_qualification_evidence: Trusted map from canonical record digests
            to exact admitted records. The admitting caller verifies each predecessor,
            the owner decision, attributable live evidence, gate proofs, scope and
            currency before adding a record to this map.
    Returns:
        Decision with unmet requirements, live evidence IDs, and, for admitted
        records, the distinct component and compositional gate proofs.
    """
    try:
        target, reference = _compositional_target(candidate)
        if type(now) is not int or now < 0:
            raise ValueError("invalid clock")
    except (AttributeError, ValueError):
        return {"status": "deny", "reason": "INVALID_RELEASE_INPUT", "missing": {}, "evidence_ids": []}

    scope, feasible = target["scope"], target["feasibility_scope"]
    surface = scope["host"], scope["surface"]
    label = ":".join(("B-read", *surface, scope["plan"], scope["workspace"]))
    not_applicable = {label: ["release-gate-e", "native-carrier-production", "lite-script-production"]}
    result = {"status": "blocked", "reason": "MISSING_RELEASE_EVIDENCE", "missing": {},
              "evidence_ids": [], "not_applicable": not_applicable}
    if target["disposition"] != "active" or not isinstance(active_surfaces, (set, frozenset)) or surface not in active_surfaces:
        return result | {"missing": {label: ["surface-deferred-or-unsupported"]}}
    if (scope["artifact"] == feasible["artifact"] or scope["runtime"] is None
            or scope["workspace"] in _PLAN_UNKNOWN
            or scope != feasible | {"artifact": scope["artifact"]}):
        return result | {"missing": {label: ["exact-scope"]}}

    admission = (verified_qualification_evidence.get(reference)
                 if isinstance(verified_qualification_evidence, Mapping) else None)
    if (not _RECORD.is_valid(admission) or sha256(encode(admission)).hexdigest() != reference
            or admission["scope"] != scope or admission["feasibility_scope"] != feasible):
        return result | {"missing": {label: ["verified-qualification-evidence"]}}
    if not admission["verified_at"] <= now < admission["expires_at"]:
        return result | {"missing": {label: ["stale-qualification-evidence"]}}

    witnesses = [row["evidence"] for row in target["evidence"]]
    missing = []
    if (len(witnesses) != 1 or sha256(encode(witnesses[0])).hexdigest() != admission["host_witness_sha256"]
            or witnesses[0]["expires_at"] is None or witnesses[0]["expires_at"] > admission["expires_at"]):
        missing.append("mcp-read-feasibility:UNVERIFIED_ADMITTED_WITNESS")
    else:
        proof, failure = _qualification(witnesses, feasible, "mcp-read-feasibility", "host", now)
        if failure:
            missing.append(f"mcp-read-feasibility:{failure}")
        else:
            result["evidence_ids"].append(proof)
    accepted = {}
    for capability in _CRITERIA:
        witness = admission["criteria"].get(capability)
        expected = "COMPOSITIONAL" if capability in _COMPOSITIONAL else "COMPONENT_VERIFIED"
        if witness is None or witness["evidence_class"] != expected:
            missing.append(f"{capability}:UNVERIFIED_ADMITTED_CRITERION")
        else:
            accepted[capability] = dict(witness)
    result.update(qualification_evidence_sha256=reference, acceptance_route="COMPOSITIONAL",
                  criterion_evidence=accepted, predecessors=dict(admission["predecessors"]),
                  owner_decision_sha256=admission["owner_decision_sha256"],
                  residual_limitations=dict(admission["residual_limitations"]))
    if missing:
        return result | {"missing": {label: missing}}
    return result | {"status": "pass", "reason": "GATES_MET"}


def _dependencies(node, profile):
    scoped = node.get("depends_on_by_profile")
    if scoped is None:
        return node["depends_on"]
    return node["depends_on"] + scoped[profile]


def validate_dag(document: dict) -> dict:
    """Validate nodes and edges of a revision 3 or 4 release prerequisite graph.

    Args:
        document: Decoded authoritative DAG document. Revision 4 may add
            conditional predecessors indexed by an existing release profile.
    Returns:
        A lookup of node IDs to the original node objects.
    Raises:
        ValueError: Unsupported revision, inconsistent node counts, unavailable
            profile, missing or duplicate predecessor, invalid edge, or cycle.
    """
    if not isinstance(document, dict) or document.get("schema_version") not in (_LEGACY, _CURRENT):
        raise ValueError("unsupported release prerequisite graph")
    rows = document.get("nodes")
    if not isinstance(rows, list) or not rows:
        raise ValueError("missing DAG nodes")
    nodes = {}
    deferred = set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("invalid DAG node")
        task = row.get("id")
        if (not isinstance(task, str) or not task or task in nodes
                or type(row.get("rank")) is not int or row["rank"] < 0
                or not isinstance(row.get("scope"), str) or type(row.get("optional")) is not bool):
            raise ValueError("invalid or duplicate DAG node")
        nodes[task] = row
        if row["scope"].endswith("-deferred"):
            deferred.add(task)
    if document.get("current_nodes") != len(nodes) - len(deferred) or document.get("deferred_nodes") != len(deferred):
        raise ValueError("incorrect DAG node counts")

    ordering = TopologicalSorter()
    for task, row in nodes.items():
        common = row.get("depends_on")
        conditional = row.get("depends_on_by_profile")
        if not isinstance(common, list):
            raise ValueError(f"{task} has invalid predecessors")
        if "depends_on_by_profile" in row and (
                document["schema_version"] == _LEGACY or not isinstance(conditional, dict)
                or not conditional or not conditional.keys() <= _RELEASE_PROFILES
                or any(not isinstance(edges, list) for edges in conditional.values())):
            raise ValueError(f"{task} has invalid profile predecessors")
        if "target_bound" in row and (row["target_bound"] is not True or not conditional):
            raise ValueError(f"{task} has invalid target bindings")
        for profile in conditional if conditional is not None else (None,):
            edges = _dependencies(row, profile)
            if any(not isinstance(edge, str) or edge not in nodes for edge in edges) or len(set(edges)) != len(edges):
                raise ValueError(f"{task} has missing or duplicate predecessors")
            for edge in edges:
                source = nodes[edge]
                if (("depends_on_by_profile" in source and profile not in source["depends_on_by_profile"]
                     and not (profile is None and task in deferred))
                        or (source.get("target_bound") and not row.get("target_bound") and task not in deferred)
                        or (edge in deferred and task not in deferred)
                        or (source["optional"] and not row["optional"])
                        or source["rank"] >= row["rank"]):
                    raise ValueError(f"{task} has an invalid predecessor: {edge}")
            ordering.add(task, *edges)
    tuple(ordering.static_order())
    return nodes


def _offline_completion(record):
    if not isinstance(record, dict) or record.get("schema_version") not in {_OFFLINE_COMPLETION, _GOVERNED_OFFLINE_COMPLETION}:
        return validate_completion(record)
    if (record.keys() != {"schema_version", "task_id", "scope", "status", "installer_sha256",
                          "qualification_evidence_sha256"}
            or record["task_id"] != "release-qualification" or record["status"] != "PASS"):
        raise ValueError("invalid unbound release completion")
    validate_scope(record["scope"])
    expected_profile = "B1" if record["schema_version"] == _GOVERNED_OFFLINE_COMPLETION else "B0"
    if (record["scope"]["kind"] != "DISTRIBUTION" or record["scope"]["profile"] != expected_profile
            or any(not isinstance(record[key], str) or not _DIGEST.fullmatch(record[key])
                   for key in ("installer_sha256", "qualification_evidence_sha256"))):
        raise ValueError("invalid unbound release completion pins")
    return sha256(encode(record)).hexdigest()


def _offline_readiness(nodes, task, completions, target, verified):
    target_digest = validate_scope(target)
    profile = target["profile"]
    if target["kind"] == "PRODUCT":
        product_tasks = {"mcp-host-support", "mcp-production"}
        if profile == "B1":
            product_tasks |= {"native-carrier", "trusted-admission"}
        if task not in product_tasks:
            raise ValueError("select an exact distribution target")
        product_scope = target_digest
    elif task not in {"mcp-production", "installer-verification", "release-qualification", "publication-readiness"}:
        raise ValueError("unsupported distribution prerequisite")
    else:
        product_scope = target["product_scope_sha256"]

    accepted_records = {}
    if not isinstance(verified, Mapping):
        raise ValueError("scoped qualification requires a trusted evidence map")
    for digest, record in verified.items():
        if _offline_completion(record) != digest:
            raise ValueError("scoped completion digest mismatch")
        if record["scope"]["profile"] != profile:
            continue
        key = (record["task_id"], validate_scope(record["scope"]))
        if key in accepted_records:
            raise ValueError("ambiguous scoped completion")
        accepted_records[key] = (digest, record if key[0] == "release-qualification" else record["witnesses"])

    shared = {}
    seen = set()
    for record in completions:
        issuer = record["task_id"]
        if issuer not in nodes or "depends_on_by_profile" in nodes[issuer] or record.get("profile") is not None:
            continue
        if issuer in seen:
            raise ValueError("ambiguous prerequisite completion")
        seen.add(issuer)
        if (record.get("status") == "PASS" and isinstance(record.get("completion_sha256"), str)
                and _DIGEST.fullmatch(record["completion_sha256"])
                and (issuer != "authority-relay" or (record.get("native_purpose") == "delivery-change"
                                                     and record.get("evidence_class") == "LOCAL_VERIFIED"))):
            shared[issuer] = record["completion_sha256"]

    def linked(node, scope, **expected):
        digest, witnesses = accepted_records.get((node, scope), (None, {}))
        return digest if all(value and witnesses.get(key) == value for key, value in expected.items()) else None

    product = linked("mcp-host-support", product_scope, native_authority=shared.get("authority-relay"))
    distribution = linked("mcp-production", target_digest, product=product,
                          archive_packaging=shared.get("archive-packaging"),
                          mcp_transport=shared.get("mcp-transport"), native_authority=shared.get("authority-relay"))
    installer = linked("installer-verification", target_digest, distribution=distribution)
    release = linked("release-qualification", target_digest, installer_sha256=installer)
    accepted = shared | {"mcp-host-support": product, "mcp-production": distribution,
                         "installer-verification": installer, "release-qualification": release}
    if profile == "B1":
        native = linked("native-carrier", product_scope)
        accepted["native-carrier"] = native
        accepted["trusted-admission"] = linked("trusted-admission", product_scope,
                                                native_carrier=native, mcp_transport=shared.get("mcp-transport"),
                                                native_authority=shared.get("authority-relay"))

    def has_acceptance(node):
        return bool(accepted.get(node) and (
            "depends_on_by_profile" not in nodes[node]
            or all(has_acceptance(edge) for edge in _dependencies(nodes[node], profile))))

    missing = [edge for edge in _dependencies(nodes[task], profile) if not has_acceptance(edge)]
    if task == "mcp-host-support" and "authority-relay" not in shared:
        missing.append("authority-relay")
    return {"status": "blocked" if missing else ("accepted" if has_acceptance(task) else "ready"),
            "profile": profile, "acceptance_domain": target["kind"], "scope_sha256": target_digest, "missing": missing}


def readiness(document: dict, task: str, completions, *, profile: str | None = None,
              scope_sha256: str | None = None, deployment_authentication: dict | None = None,
              scoped_target: dict | None = None, verified_scoped_completions=None) -> dict:
    """Evaluate release readiness from verified prerequisite completions.

    Args:
        document: Revision 3 or 4 authoritative DAG.
        task: Existing prerequisite ID.
        completions: Previously verified completion records. Profile-scoped
            acceptances use the same record fields plus the exact profile and
            DAG revision 4. Target-bound records also carry the digest of
            their exact verified qualification scope. A shared acceptance
            already verifies its own inputs.
        profile: Exact release profile for a profile-scoped node. A node with
            one applicable profile defaults to that profile.
        scope_sha256: Digest of the exact assurance target scope for an installer,
            release or publication decision. The same pin binds those acceptances.
        deployment_authentication: Exact versioned authentication binding for a B
            deployment. None selects records predating the deployment binding.
        scoped_target: Exact typed PRODUCT or DISTRIBUTION scope for B0 or B1.
            Mutually exclusive with legacy target and deployment bindings.
        verified_scoped_completions: Trusted canonical digest-to-receipt map.
            The caller verifies the cited evidence before admitting records.
            An accepted W20 must link to the exact installer receipt.
            Publication still requires evaluate_publication.
    Returns:
        Applicability, status, selected profile, and missing predecessors.
        Readiness never grants release or publication authorization.
    Raises:
        ValueError: Invalid graph, task, profile, or ambiguous completions.
    """
    nodes = validate_dag(document)
    if task not in nodes or (profile is not None and profile not in _RELEASE_PROFILES):
        raise ValueError("unknown prerequisite or release profile")
    scoped = nodes[task].get("depends_on_by_profile")
    if scoped is not None and profile is None:
        if len(scoped) != 1:
            raise ValueError("select an exact release profile")
        profile = next(iter(scoped))
    if ((scoped is not None and profile not in scoped)
            or (document["schema_version"] == _CURRENT and nodes[task]["scope"].endswith("-deferred"))):
        return {"status": "not-applicable", "profile": profile, "missing": []}

    if scoped_target is not None or verified_scoped_completions is not None:
        if (profile not in {"B0", "B1"} or document["schema_version"] != _CURRENT
                or not isinstance(scoped_target, dict) or scoped_target.get("profile") != profile
                or scope_sha256 is not None or deployment_authentication is not None):
            raise ValueError("select a distinct typed offline qualification scope")
        return _offline_readiness(nodes, task, completions, scoped_target, verified_scoped_completions)

    if nodes[task].get("target_bound") and (
            not isinstance(scope_sha256, str) or not _DIGEST.fullmatch(scope_sha256)):
        raise ValueError("select an exact release target scope")

    def authentication_key(binding):
        return encode(validate("deployment_authentication", binding))

    selected_authentication = (authentication_key(deployment_authentication)
                               if deployment_authentication is not None else None)
    records = {}
    for record in completions:
        version = record.get("schema_version")
        if isinstance(version, str) and version.startswith(("jai-web-scoped-completion/",
                                                            "jai-web-distribution-release-completion/")):
            continue
        issuer = record["task_id"]
        accepted_profile = record.get("profile")
        authentication = authentication_key(record["deployment_authentication"]) if "deployment_authentication" in record else None
        key = (issuer, accepted_profile, record.get("scope_sha256"), authentication)
        if key in records:
            raise ValueError("ambiguous prerequisite completion")
        records[key] = record

    def accepted(node_id):
        node = nodes[node_id]
        if "depends_on_by_profile" not in node:
            return records.get((node_id, None, None, None), {}).get("status") == "PASS"
        scope = scope_sha256 if node.get("target_bound") else None
        authentication = selected_authentication if node_id in _DEPLOYMENT_BOUND else None
        record = records.get((node_id, profile, scope, authentication), {})
        return (record.get("status") == "PASS" and record.get("dag_revision") == 4
                and all(accepted(edge) for edge in _dependencies(node, profile)))

    missing = [edge for edge in _dependencies(nodes[task], profile) if not accepted(edge)]
    status = "blocked" if missing else ("accepted" if accepted(task) else "ready")
    return {"status": status, "profile": profile, "missing": missing}


def _qualify_offline(document, candidate, completions, *, active_surfaces, now, evidence, scoped):
    try:
        if (candidate.keys() != {"schema_version", "gate", "targets", "qualification_evidence_sha256"}
                or type(candidate["targets"]) is not list or len(candidate["targets"]) != 1
                or type(now) is not int or now < 0):
            raise ValueError("invalid unbound release input")
        target, = candidate["targets"]
        if (type(target) is not dict or target.keys() != {"profile", "scope"}
                or target["profile"] not in {"B0", "B1"}):
            raise ValueError("invalid unbound release target")
        scope, reference = target["scope"], candidate["qualification_evidence_sha256"]
        digest = validate_scope(scope)
        if (scope["kind"] != "DISTRIBUTION" or scope["profile"] != target["profile"]
                or not isinstance(reference, str) or not _DIGEST.fullmatch(reference)):
            raise ValueError("invalid unbound release scope")
    except ValueError:
        return {"status": "deny", "reason": "INVALID_RELEASE_INPUT", "missing": {}}

    result = {"status": "blocked", "reason": "MISSING_RELEASE_EVIDENCE", "scope_sha256": digest,
              "acceptance_domain": "DISTRIBUTION", "acceptance_route": "COMPOSITIONAL",
              "qualification_evidence_sha256": reference, "deployment_status": "NOT_VERIFIED"}

    def blocked(*requirements):
        return result | {"missing": {digest: list(requirements)}}

    surface = scope["host"], scope["surface"]
    if not isinstance(active_surfaces, (set, frozenset)) or surface not in active_surfaces:
        return blocked("surface-deferred-or-unsupported")
    admission = evidence.get(reference) if isinstance(evidence, Mapping) else None
    governed = scope["profile"] == "B1"
    schema_version = "jai-web-distribution-release-evidence/2" if governed else "jai-web-distribution-release-evidence/1"
    fields = {"schema_version", "scope", "verified_at", "expires_at", "predecessors", "criteria"}
    if (type(admission) is not dict or admission.keys() != fields
            or admission["schema_version"] != schema_version
            or admission["scope"] != scope or sha256(encode(admission)).hexdigest() != reference):
        return blocked("verified-qualification-evidence")
    start, end = admission["verified_at"], admission["expires_at"]
    if type(start) is not int or type(end) is not int or not 0 <= start <= now < end:
        return blocked("stale-qualification-evidence")

    scoped = {} if scoped is None else scoped
    state = readiness(document, "release-qualification", completions, profile=scope["profile"], scoped_target=scope,
                      verified_scoped_completions=scoped)
    if state["missing"]:
        return blocked(*state["missing"])
    predecessors = admission["predecessors"]
    expected = {"mcp-host-support": scope["product_scope_sha256"], "mcp-production": digest,
                "installer-verification": digest}
    if governed:
        expected.update(dict.fromkeys(("native-carrier", "trusted-admission"), scope["product_scope_sha256"]))
    if type(predecessors) is not dict or predecessors.keys() != expected.keys():
        return blocked("exact-predecessor-evidence")
    for task, scope_pin in expected.items():
        pin = predecessors[task]
        receipt = scoped.get(pin) if isinstance(pin, str) else None
        if not receipt or receipt["task_id"] != task or validate_scope(receipt["scope"]) != scope_pin:
            return blocked("exact-predecessor-evidence")
    product = scoped[predecessors["mcp-host-support"]]
    required = {"C": predecessors["mcp-production"], "E": product["witnesses"]["native_authority"]}
    if governed:
        integration = scoped[predecessors["trusted-admission"]]
        required.update(D=predecessors["native-carrier"], E=integration["witnesses"]["authority_parity"])
    criteria = admission["criteria"]
    if (type(criteria) is not dict or not criteria.keys() <= _OFFLINE_GATES
            or any(not isinstance(pin, str) or not _DIGEST.fullmatch(pin) for pin in criteria.values())):
        return blocked("invalid-release-criteria")
    result.update(predecessors=predecessors, criterion_evidence=criteria,
                  residual_limitations=product["limitations"])
    missing = [f"release-gate-{letter.lower()}" for letter in sorted(_OFFLINE_GATES)
               if letter not in criteria or (letter in required and criteria[letter] != required[letter])]
    return blocked(*missing) if missing else result | {"status": "pass", "reason": "GATES_MET", "missing": {}}



_REBOUND_RELEASE = "jai-web-release-input/5"
_REBOUND_CRITERIA = {
    "A": {"lite-production", *(f"release-gate-{letter}" for letter in "abcgh")},
    "B-read": {"mcp-read-feasibility", *_CRITERIA},
}
_REBOUND_LIMITATIONS = {
    "A": {"zip_import": "NOT_OBSERVED"},
    "B-read": dict.fromkeys(("zip_import", "zip_attachment", "zip_attached_operations"), "NOT_OBSERVED"),
}
_RELEASE_SCOPE = Draft202012Validator({"$ref": "urn:jai:web:assurance:1#/$defs/release_scope"}, registry=_REGISTRY)


def _rebound_scope(scope, profile):
    fixed = {"schema_version": "jai-web-rebound-distribution-scope/1", "kind": "DISTRIBUTION", "profile": profile,
             "host": "chatgpt", "surface": "work", "format": "agent-plugins/1.0.0"}
    pins = {"artifact_sha256", "source_sha256", "policy_sha256"}
    if profile == "A":
        fixed["runtime_sha256"] = None
    elif profile == "B-read":
        fixed["auth_mode"] = "private-tunnel-single-user"
        pins.add("runtime_sha256")
    else:
        return False
    return (type(scope) is dict and scope.keys() == fixed.keys() | pins
            and all(scope[key] == value for key, value in fixed.items())
            and all(isinstance(scope[key], str) and _DIGEST.fullmatch(scope[key]) for key in pins))


def _admitted_record(evidence, reference, fixed, pins=()):
    record = evidence.get(reference) if isinstance(evidence, Mapping) and isinstance(reference, str) else None
    if (not isinstance(reference, str) or not _DIGEST.fullmatch(reference) or type(record) is not dict
            or record.keys() != fixed.keys() | set(pins)
            or any(record[key] != value for key, value in fixed.items())
            or any(not isinstance(record[key], str) or not _DIGEST.fullmatch(record[key]) for key in pins)
            or sha256(encode(record)).hexdigest() != reference):
        return None
    return record


def _qualify_rebound(document, candidate, *, active_surfaces, now, evidence):
    """Evaluate an exact release-only rebind of historically accepted A or B-read evidence.

    The caller verifies the historical acceptance at its original decision time,
    actual host witness lineage, current component/delta evidence and residual
    risk continuity against the new package. Those independent admissions remain
    distinct records. Historical expiry cannot grant current deployment authority;
    current qualification requires a fresh verified rebind with all gate proofs.
    """
    nodes = validate_dag(document)
    try:
        if (candidate.keys() != {"schema_version", "gate", "targets", "qualification_evidence_sha256"}
                or type(candidate["targets"]) is not list or len(candidate["targets"]) != 1
                or type(now) is not int or now < 0):
            raise ValueError("invalid rebound release input")
        target, = candidate["targets"]
        profile, scope = target["profile"], target["scope"]
        fixed = {"profile": profile, "scope": scope} | ({"lite_mode": "markdown-only"} if profile == "A" else {})
        if target != fixed or not _rebound_scope(scope, profile):
            raise ValueError("invalid release distribution scope")
    except (AttributeError, KeyError, TypeError, ValueError):
        return {"status": "deny", "reason": "INVALID_RELEASE_INPUT", "missing": {}}
    digest = sha256(encode(scope)).hexdigest()
    reference = candidate["qualification_evidence_sha256"]
    limitations = _REBOUND_LIMITATIONS[profile]
    result = {"status": "blocked", "reason": "MISSING_RELEASE_EVIDENCE", "scope_sha256": digest,
              "acceptance_domain": "DISTRIBUTION", "acceptance_route": "COMPOSITIONAL",
              "qualification_evidence_sha256": reference, "deployment_status": "NOT_VERIFIED",
              "residual_limitations": limitations}

    def blocked(*requirements):
        return result | {"missing": {digest: list(requirements)}}

    if (not isinstance(active_surfaces, (set, frozenset))
            or (scope["host"], scope["surface"]) not in active_surfaces):
        return blocked("surface-deferred-or-unsupported")
    admission = evidence.get(reference) if isinstance(evidence, Mapping) and isinstance(reference, str) else None
    fields = {"schema_version", "scope", "prior_sha256", "verified_at", "expires_at", "installer_sha256", "criteria",
              "residual_limitations", "residual_risk_equivalence_sha256"}
    if (type(admission) is not dict or admission.keys() != fields
            or admission["schema_version"] != "jai-web-rebound-release-evidence/1"
            or admission["scope"] != scope or sha256(encode(admission)).hexdigest() != reference
            or admission["residual_limitations"] != limitations
            or not isinstance(admission["residual_risk_equivalence_sha256"], str)
            or not _DIGEST.fullmatch(admission["residual_risk_equivalence_sha256"])):
        return blocked("verified-qualification-evidence")
    start, end = admission["verified_at"], admission["expires_at"]
    if type(start) is not int or type(end) is not int or not 0 <= start <= now < end:
        return blocked("stale-qualification-evidence")

    prior_pin = admission["prior_sha256"]
    prior = evidence.get(prior_pin) if isinstance(prior_pin, str) else None
    prior_fields = {"schema_version", "profile", "status", "scope", "accepted_at", "expires_at", "candidate_sha256",
                    "decision_sha256", "criteria", "residual_limitations", "owner_decision_sha256"}
    expected_criteria = _REBOUND_CRITERIA[profile]
    if (type(prior) is not dict or prior.keys() != prior_fields
            or prior["schema_version"] != "jai-web-historical-release-acceptance/1" or prior["profile"] != profile
            or prior["status"] != "PASS" or sha256(encode(prior)).hexdigest() != prior_pin
            or not _RELEASE_SCOPE.is_valid(prior["scope"])
            or any(not isinstance(prior[key], str) or not _DIGEST.fullmatch(prior[key])
                   for key in ("candidate_sha256", "decision_sha256"))
            or type(prior["criteria"]) is not dict or prior["criteria"].keys() != expected_criteria
            or any(not isinstance(pin, str) or not _DIGEST.fullmatch(pin) for pin in prior["criteria"].values())):
        return blocked("historical-release-acceptance")
    accepted_scope = prior["scope"]
    if ((accepted_scope["host"], accepted_scope["surface"], accepted_scope["carrier"]) != ("chatgpt", "work", None)
            or (profile == "A" and (accepted_scope["runtime"] is not None
                                   or accepted_scope.get("work_observation_sha256") is None
                                   or prior["residual_limitations"] != {} or prior["owner_decision_sha256"] is not None))
            or (profile == "B-read" and (accepted_scope["runtime"] is None
                                        or accepted_scope.get("deployment_authentication", {}).get("mode") != scope["auth_mode"]
                                        or "work_observation_sha256" in accepted_scope
                                        or prior["residual_limitations"] != limitations
                                        or not isinstance(prior["owner_decision_sha256"], str)
                                        or not _DIGEST.fullmatch(prior["owner_decision_sha256"])))):
        return blocked("historical-release-scope")
    accepted_at, prior_expiry = prior["accepted_at"], prior["expires_at"]
    if (type(accepted_at) is not int or type(prior_expiry) is not int
            or not 0 <= accepted_at <= start or accepted_at >= prior_expiry):
        return blocked("historical-acceptance-currency")

    criteria = admission["criteria"]
    if type(criteria) is not dict or not criteria.keys() <= expected_criteria:
        return blocked("invalid-release-criteria")
    missing = []
    for name in sorted(expected_criteria):
        proof = criteria.get(name)
        if (type(proof) is not dict or proof.keys() != {"prior_evidence_sha256", "current_evidence_sha256", "evidence_class"}
                or proof["evidence_class"] not in {"COMPONENT_EQUIVALENCE", "DELTA_VERIFIED"}
                or proof["prior_evidence_sha256"] != prior["criteria"][name]
                or not isinstance(proof["current_evidence_sha256"], str)
                or not _DIGEST.fullmatch(proof["current_evidence_sha256"])):
            missing.append(name)
    if missing:
        return blocked(*missing)

    production_task = "lite-production" if profile == "A" else "mcp-production"
    production_criterion = "lite-production" if profile == "A" else "mcp-binding-production"
    if (set(_dependencies(nodes["installer-verification"], profile)) != {production_task}
            or set(_dependencies(nodes["release-qualification"], profile)) != {"installer-verification"}
            or set(_dependencies(nodes["publication-readiness"], profile)) != {"release-qualification"}):
        raise ValueError("rebound release prerequisites disagree with the release DAG")
    installer = _admitted_record(evidence, admission["installer_sha256"], {
        "schema_version": "jai-web-rebound-installer-completion/1", "task_id": "installer-verification", "status": "PASS",
        "scope": scope, "predecessor_sha256": criteria[production_criterion]["current_evidence_sha256"],
    }, ("installer_verification_sha256",))
    if installer is None:
        return blocked("installer-verification")
    result.update(prior_sha256=prior_pin, criterion_evidence=criteria,
                  installer_sha256=admission["installer_sha256"],
                  residual_risk_equivalence_sha256=admission["residual_risk_equivalence_sha256"])
    return result | {"status": "pass", "reason": "GATES_MET", "missing": {}}

def qualify_profile(document: dict, candidate: dict, completions, *, active_surfaces, now: int,
                    verified_work_observations=None, verified_qualification_evidence=None,
                    verified_scoped_completions=None) -> dict:
    """Evaluate revision 4 release qualification evidence with exact installer prerequisites.

    Args:
        document: Authoritative revision 4 DAG.
        candidate: Version 2 direct, version 3 B-read compositional or version
            4 unbound B0 or B1 release input, or version 5 release-only rebound
            A or B-read distribution input for one exact target.
        completions: Previously verified common and scoped completion records.
        active_surfaces: Trusted owner-approved host/surface pairs.
        now: Explicit UTC epoch seconds for evidence validity.
        verified_work_observations: Optional trusted mapping from Work observation
            record digests to their exact scopes, as defined by assurance.
        verified_qualification_evidence: Trusted canonical digest-to-record map
            for version 3 or 4 admissions. In version 3 the W00-M, W16 and W19
            completion inputs carry their independently verified file digests
            in the completion_sha256 field. For version 4, the caller verifies
            each criterion, scope, decision, evidence currency and provenance.
            Version 5 joins a separately verified historical release-acceptance
            record, current installer receipt and exact target equivalence/delta
            record using their canonical digest pins.
        verified_scoped_completions: Trusted typed receipts for version 4.
    Returns:
        Existing assurance release decision plus missing prerequisite acceptances
        keyed by exact target digest. Does not authorize publication.
    Raises:
        ValueError: The DAG, release candidate revision or work records are
            outside this entry point's contract.
    """
    version = candidate.get("schema_version")
    if (document.get("schema_version") != _CURRENT
            or version not in {"jai-web-release-input/2", "jai-web-release-input/3", _OFFLINE_RELEASE, _REBOUND_RELEASE}
            or candidate.get("gate") not in {"release-qualification", "W20"}):
        raise ValueError("revision 4 release qualification input required")
    if version == _REBOUND_RELEASE:
        return _qualify_rebound(document, candidate, active_surfaces=active_surfaces, now=now,
                                evidence=verified_qualification_evidence)
    if version == _OFFLINE_RELEASE:
        return _qualify_offline(document, candidate, completions, active_surfaces=active_surfaces, now=now,
                                evidence=verified_qualification_evidence, scoped=verified_scoped_completions)
    if version == "jai-web-release-input/3":
        result = _compositional_release_gate(candidate, now=now, active_surfaces=active_surfaces,
                                             verified_qualification_evidence=verified_qualification_evidence)
    else:
        result = release_gate(candidate, now=now, active_surfaces=active_surfaces,
                              verified_work_observations=verified_work_observations)
    if result["status"] == "deny":
        return result
    records = tuple(completions)
    missing = {}
    for target in candidate["targets"]:
        scope = sha256(encode(target["scope"])).hexdigest()
        state = readiness(document, "release-qualification", records, profile=target["profile"], scope_sha256=scope,
                          deployment_authentication=target["scope"].get("deployment_authentication"))
        if state["status"] not in {"ready", "accepted"}:
            missing[scope] = state["missing"]
        if result.get("acceptance_route") == "COMPOSITIONAL":
            unmatched = _missing_composition_predecessors(target, records, result)
            if unmatched:
                missing[scope] = sorted(set(missing.get(scope, ())) | set(unmatched))
    if missing:
        return result | {"status": "blocked", "reason": "MISSING_PREREQUISITE_EVIDENCE",
                         "missing_prerequisites": missing}
    return result


def _missing_composition_predecessors(target, records, composition):
    scope, feasible = target["scope"], target["feasibility_scope"]
    bindings = {
        "mcp-host-support": {
            "candidate_sha256": feasible["artifact"],
            "runtime_manifest_sha256": feasible["runtime"],
            "fixture_snapshot_sha256": feasible["fixture"],
            "deployment_authentication": scope["deployment_authentication"],
        },
        "mcp-production": {
            "qualification_scope": scope,
            "acceptance_route": "COMPOSITIONAL",
            "deployment_authentication": scope["deployment_authentication"],
            **{f"actual_{key}": observation for key, observation in composition["residual_limitations"].items()},
        },
        "installer-verification": {"scope_sha256": sha256(encode(scope)).hexdigest()},
    }
    def owner_decision_matches(record):
        risk = record.get("residual_risk")
        reference = risk.get("reference") if isinstance(risk, dict) else None
        return (isinstance(reference, dict) and risk.get("decision") == "OWNER_ACCEPTED"
                and reference.get("sha256") == composition["owner_decision_sha256"])

    return [
        task for task, digest in composition["predecessors"].items()
        if not any(record["task_id"] == task and record.get("profile") == target["profile"]
                   and record.get("status") == "PASS" and record.get("dag_revision") == 4
                   and record.get("completion_sha256") == digest
                   and all(record.get(key) == value for key, value in bindings[task].items())
                   and (task != "mcp-production" or owner_decision_matches(record))
                   for record in records)
    ]


def _owner_approved(approval, binding, profile, destination, now):
    if not isinstance(approval, dict) or any(approval.get(key) != value for key, value in binding.items()):
        return False
    owner = approval.get("owner")
    if (approval.get("outcome") != "approve" or approval.get("profile") != profile
            or approval.get("destination") != destination or not isinstance(owner, str) or not owner.strip()):
        return False
    try:
        decided = datetime.fromisoformat(approval.get("decided_at_utc"))
        return decided.utcoffset() == timedelta(0) and decided.timestamp() <= now
    except (TypeError, ValueError, OverflowError):
        return False


def _source_release_policy(policy):
    return (isinstance(policy, dict) and policy.keys() == _SOURCE_RELEASE_POLICY_FIELDS
            and policy.get("schema_version") == "jai-web-release-policy/2"
            and policy.get("artifact_signing_default") == "not-required"
            and _REPOSITORY.fullmatch(str(policy.get("canonical_repository"))) is not None)


def _source_binding_errors(release, source_revision, verification):
    if (not isinstance(release, str) or not _RELEASE_VERSION.fullmatch(release)
            or not isinstance(source_revision, str) or not _REVISION.fullmatch(source_revision)
            or not isinstance(verification, dict)
            or verification.get("source_revision") != source_revision
            or verification.get("release_tag") != f"release@{release}"
            or verification.get("source_commit_signature") != "PASS"
            or verification.get("tagged_source") != "PASS"):
        return ["source-identity"]
    return []


def validate_source_publication(policy, *, release, source_revision, destination, verification,
                                owner_authorisation):
    """Evaluate the trusted CI source and owner-tag binding for public software distribution.

    Args:
        policy: Source-bound software release policy read from reviewed source.
        release: Version from the exact clean source and manifest.
        source_revision: Source commit recorded by the build and manifest.
        destination: Configured ordinary GitHub releases URL.
        verification: Source revision, release tag, source commit signature and
            tagged-source verification results obtained from trusted CI checks.
        owner_authorisation: Verified owner push event for that repository,
            release tag and source commit. The caller validates the authenticated
            event actor and its authorization against repository ownership.
    Returns:
        Unmet requirements. No publication or authority receipt is created here.
    """
    if not _source_release_policy(policy):
        return ["release-policy"]
    repository = policy["canonical_repository"]
    missing = _source_binding_errors(release, source_revision, verification)
    if destination != f"https://github.com/{repository}/releases":
        missing.append("distribution-destination")
    expected = {"schema_version": "jai-web-release-tag-authorisation/1", "repository": repository,
                "release_tag": f"release@{release}", "source_revision": source_revision,
                "event": "push", "outcome": "approve", "owner": repository.split("/")[0]}
    if (not isinstance(owner_authorisation, dict)
            or any(owner_authorisation.get(key) != value for key, value in expected.items())):
        missing.append("owner-authorisation")
    return missing


def evaluate_publication(document: dict, candidate: dict, completions, *, release_policy: dict,
                 release_manifest: bytes | None, verification: dict | None,
                 owner_authorisation: dict | None, destination: str | None,
                 active_surfaces, now: int, verified_work_observations=None,
                 verified_qualification_evidence=None, verified_scoped_completions=None) -> dict:
    """Evaluate the exact publication release against current qualification and owner approval.

    Args:
        document: Authoritative revision 4 DAG.
        candidate: Exact single-target release qualification release input.
        completions: Previously verified prerequisite records, including release qualification if accepted.
        release_policy: Trusted publication policy from `.ai/setup/web/release-policy.json`.
            Version 2 uses source-bound publication for every distribution.
            Version 1 remains readable for historical policy evaluation.
        release_manifest: Exact distribution release manifest bytes.
        verification: Trusted local verification of integrity, canonical-source
            provenance and reproducibility. Each PASS is bound to the exact
            manifest, artifact and assurance scope SHA-256. Version 2 also
            requires the verified source identity and signed commit.
        owner_authorisation: Verified owner tag push for ordinary publication.
            A nonstandard destination requires an explicit exact owner decision.
            Version 1 uses the historical explicit approval contract.
        destination: Exact trusted distribution destination proposed for use.
        active_surfaces: Trusted owner-approved host/surface pairs.
        now: Explicit UTC epoch seconds for current qualification and approval.
        verified_work_observations: Trusted exact Work observation scope mapping.
        verified_qualification_evidence: Trusted version 3 or 4 digest-to-record map,
            with exact predecessor completions as documented by qualify_profile.
        verified_scoped_completions: Trusted version 4 typed receipts, including
            W20 bound to the exact installer and current release evidence.
    Returns:
        A decision with unmet requirements, current release qualification results and artifact signing applicability.
        The evaluator does not create owner approval or perform publication.
    Raises:
        ValueError: Invalid DAG, work records or release qualification input revision.
    """
    records = tuple(completions)
    qualification = qualify_profile(document, candidate, records, active_surfaces=active_surfaces,
                                    now=now, verified_work_observations=verified_work_observations,
                                    verified_qualification_evidence=verified_qualification_evidence,
                                    verified_scoped_completions=verified_scoped_completions)
    source_policy = _source_release_policy(release_policy)
    if qualification["status"] == "deny" or len(candidate["targets"]) != 1:
        return {"status": "blocked", "missing": ["qualification"],
                "artifact_signing": "not-required" if source_policy else "required",
                "signature_verification": "not-required" if source_policy else "unverified",
                "qualification": qualification}

    target, = candidate["targets"]
    profile, scope = target["profile"], target["scope"]
    scope_sha256 = sha256(encode(scope)).hexdigest()
    offline = candidate["schema_version"] == _OFFLINE_RELEASE
    rebound = candidate["schema_version"] == _REBOUND_RELEASE
    artifact = scope["artifact_sha256"] if offline or rebound else scope["artifact"]
    historical_policy = (
        isinstance(release_policy, dict) and release_policy.keys() == _LEGACY_RELEASE_POLICY_FIELDS
        and release_policy.get("schema_version") == "jai-web-release-policy/1"
        and release_policy.get("artifact_signing_default") == "required"
        and release_policy.get("chatgpt_work_a_lite_signing") in ("required", "not-required")
    )
    valid_policy = source_policy or historical_policy
    unsigned = source_policy or (
        historical_policy and (profile, scope["host"], scope["surface"]) == ("A", "chatgpt", "work")
        and release_policy.get("chatgpt_work_a_lite_signing") == "not-required"
    )
    if rebound:
        evidence = verified_qualification_evidence if isinstance(verified_qualification_evidence, Mapping) else {}
        expected = {"schema_version": "jai-web-rebound-release-completion/1", "task_id": "release-qualification",
                    "status": "PASS", "scope": scope, "installer_sha256": qualification.get("installer_sha256"),
                    "qualification_evidence_sha256": candidate["qualification_evidence_sha256"]}
        completion_pin = sha256(encode(expected)).hexdigest()
        accepted = qualification["status"] == "pass" and _admitted_record(evidence, completion_pin, expected) is not None
        readiness_result = {"status": "ready" if accepted else "blocked", "profile": profile,
                            "missing": [] if accepted else ["release-qualification"]}
    elif offline:
        scoped = {} if verified_scoped_completions is None else verified_scoped_completions
        readiness_result = readiness(document, "publication-readiness", records, profile=profile,
                                     scoped_target=scope, verified_scoped_completions=scoped)
        current_completion = any(
            record["task_id"] == "release-qualification" and record["scope"] == scope
            and record["qualification_evidence_sha256"] == candidate["qualification_evidence_sha256"]
            for record in scoped.values())
        if qualification["status"] != "pass" or not current_completion:
            readiness_result = readiness_result | {"status": "blocked", "missing": ["release-qualification"]}
    else:
        readiness_result = readiness(document, "publication-readiness", records, profile=profile,
                                     scope_sha256=scope_sha256,
                                     deployment_authentication=scope.get("deployment_authentication"))
    missing = []
    if qualification["status"] != "pass" or readiness_result["status"] not in {"ready", "accepted"}:
        missing.append("qualification")
    if not valid_policy:
        missing.append("release-policy")

    manifest = {}
    if isinstance(release_manifest, bytes):
        try:
            decoded = _decode(release_manifest)
            if isinstance(decoded, dict):
                manifest = decoded
        except ValueError:
            pass
    manifest_sha256 = sha256(release_manifest).hexdigest() if manifest else None
    binding = {"scope_sha256": scope_sha256, "artifact_sha256": artifact,
               "release_manifest_sha256": manifest_sha256}
    qualified_scope = manifest.get("target_scope", manifest.get("qualified_scope", {}))
    artifacts = manifest.get("artifacts", [])
    if (manifest.get("scope_sha256") != scope_sha256 or not isinstance(qualified_scope, dict)
            or qualified_scope.get("profile") != profile
            or str(qualified_scope.get("host")).casefold() != scope["host"]
            or str(qualified_scope.get("surface")).casefold() != scope["surface"]
            or (profile == "A" and not rebound and str(qualified_scope.get("mode")).casefold() != target["lite_mode"])
            or not isinstance(artifacts, list)
            or not any(isinstance(row, dict) and row.get("sha256") == artifact for row in artifacts)):
        missing.append("release-manifest")
    elif candidate["schema_version"] == "jai-web-release-input/3":
        compatibility = manifest.get("qualification")
        if (not isinstance(compatibility, dict) or compatibility.get("route") != "COMPOSITIONAL"
                or compatibility.get("residual_limitations") != qualification.get("residual_limitations")):
            missing.append("release-manifest")
    elif rebound:
        compatibility = manifest.get("qualification")
        if (qualified_scope != scope or not isinstance(compatibility, dict)
                or compatibility.get("status") != "PASS" or compatibility.get("route") != "COMPOSITIONAL"
                or compatibility.get("deployment_status") != "NOT_VERIFIED"
                or compatibility.get("residual_limitations") != qualification.get("residual_limitations")
                or compatibility.get("gates") != dict.fromkeys(_REBOUND_CRITERIA[profile], "PASS")):
            missing.append("release-manifest")
    elif offline:
        compatibility = manifest.get("qualification")
        if (qualified_scope != scope or not isinstance(compatibility, dict)
                or compatibility.get("status") != "PASS" or compatibility.get("route") != "COMPOSITIONAL"
                or compatibility.get("deployment_status") != "NOT_VERIFIED"
                or compatibility.get("residual_limitations") != qualification.get("residual_limitations")
                or compatibility.get("gates") != dict.fromkeys(_OFFLINE_GATES, "PASS") | {"C": "COMPOSITIONAL"}):
            missing.append("release-manifest")

    if not isinstance(verification, dict) or any(verification.get(key) != value for key, value in binding.items()):
        verification = {}
    if verification.get("integrity") != "PASS":
        missing.append("integrity")
    provenance = manifest.get("provenance", {})
    source = scope.get("source_sha256") if rebound else scope.get("source")
    if offline and qualification["status"] == "pass":
        source = scoped[qualification["predecessors"]["mcp-host-support"]]["scope"]["source_sha256"]
    if (verification.get("provenance") != "PASS" or not isinstance(provenance, dict)
            or source is None or provenance.get("canonical_source_sha256") != source
            or (source_policy and provenance.get("source_state") != "clean")
            or (rebound and (provenance.get("policy_sha256") != scope["policy_sha256"]
                             or provenance.get("runtime_sha256") != scope["runtime_sha256"]
                             or provenance.get("format") != scope["format"]))
            or not _REVISION.fullmatch(str(provenance.get("baseline_revision")))
            or not _DIGEST.fullmatch(str(provenance.get("ir_sha256")))):
        missing.append("provenance")
    if verification.get("reproducibility") != "PASS":
        missing.append("reproducibility")

    signature = manifest.get("signature")
    if unsigned:
        signature_status = "not-required"
        if historical_policy and signature != {"status": "not-required"}:
            missing.append("signature-policy")
    else:
        verified = (verification.get("signature") == "PASS" and isinstance(signature, dict)
                    and signature.get("algorithm") == "Ed25519"
                    and signature.get("file") == "RELEASE-MANIFEST.json.sig")
        signature_status = "PASS" if verified else "unverified"
        if not verified:
            missing.append("signature")

    if source_policy:
        canonical_destination = f"https://github.com/{release_policy['canonical_repository']}/releases"
        source_revision = provenance.get("baseline_revision") if isinstance(provenance, dict) else None
        release = manifest.get("release")
        if destination == canonical_destination or not destination:
            missing.extend(validate_source_publication(
                release_policy, release=release, source_revision=source_revision, destination=destination,
                verification=verification, owner_authorisation=owner_authorisation))
        else:
            missing.extend(_source_binding_errors(release, source_revision, verification))
            if not isinstance(destination, str) or not destination.strip():
                missing.append("distribution-destination")
            if not _owner_approved(owner_authorisation, binding, profile, destination, now):
                missing.append("owner-authorisation")
    else:
        if not isinstance(destination, str) or not destination.strip():
            missing.append("distribution-destination")
        if not _owner_approved(owner_authorisation, binding, profile, destination, now):
            missing.append("owner-authorisation")
    return {"status": "blocked" if missing else "pass", "missing": missing,
            "artifact_signing": "not-required" if unsigned else "required",
            "signature_verification": signature_status, "qualification": qualification,
            "publication_readiness": readiness_result}
