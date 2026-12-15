# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Validate the release prerequisite graph and evaluate readiness and release evidence."""

from datetime import datetime, timedelta
from graphlib import TopologicalSorter
from hashlib import sha256
import re

from assurance.contracts import release_gate
from ir import _decode, encode
from assurance.profiles import PROFILE_REQUIREMENTS


_LEGACY = "jai-web-release-readiness/3"
_CURRENT = "jai-web-release-readiness/4"
_RELEASE_PROFILES = PROFILE_REQUIREMENTS.keys() - {"C"}
_DIGEST = re.compile(r"[a-f0-9]{64}")
_REVISION = re.compile(r"[a-f0-9]{40}|[a-f0-9]{64}")
_RELEASE_POLICY_FIELDS = {"schema_version", "artifact_signing_default", "chatgpt_work_a_lite_signing"}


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


def readiness(document: dict, task: str, completions, *, profile: str | None = None,
              scope_sha256: str | None = None) -> dict:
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

    if nodes[task].get("target_bound") and (
            not isinstance(scope_sha256, str) or not _DIGEST.fullmatch(scope_sha256)):
        raise ValueError("select an exact release target scope")

    records = {}
    for record in completions:
        issuer = record["task_id"]
        accepted_profile = record.get("profile")
        key = (issuer, accepted_profile, record.get("scope_sha256"))
        if key in records:
            raise ValueError("ambiguous prerequisite completion")
        records[key] = record

    def accepted(node_id):
        node = nodes[node_id]
        if "depends_on_by_profile" not in node:
            return records.get((node_id, None, None), {}).get("status") == "PASS"
        scope = scope_sha256 if node.get("target_bound") else None
        record = records.get((node_id, profile, scope), {})
        return (record.get("status") == "PASS" and record.get("dag_revision") == 4
                and all(accepted(edge) for edge in _dependencies(node, profile)))

    missing = [edge for edge in _dependencies(nodes[task], profile) if not accepted(edge)]
    status = "blocked" if missing else ("accepted" if accepted(task) else "ready")
    return {"status": status, "profile": profile, "missing": missing}


def qualify_profile(document: dict, candidate: dict, completions, *, active_surfaces, now: int,
                    verified_work_observations=None) -> dict:
    """Evaluate revision 4 release qualification evidence with exact installer prerequisites.

    Args:
        document: Authoritative revision 4 DAG.
        candidate: Existing assurance version 2 release input for one profile.
        completions: Previously verified common and scoped completion records.
        active_surfaces: Trusted owner-approved host/surface pairs.
        now: Explicit UTC epoch seconds for evidence validity.
        verified_work_observations: Optional trusted mapping from Work observation
            record digests to their exact scopes, as defined by assurance.
    Returns:
        Existing assurance release decision plus missing prerequisite acceptances
        keyed by exact target digest. Does not authorize publication.
    Raises:
        ValueError: The DAG, release candidate revision or work records are
            outside this entry point's contract.
    """
    if (document.get("schema_version") != _CURRENT
            or candidate.get("schema_version") != "jai-web-release-input/2" or candidate.get("gate") not in {"release-qualification", "W20"}):
        raise ValueError("revision 4 release qualification input required")
    result = release_gate(candidate, now=now, active_surfaces=active_surfaces,
                          verified_work_observations=verified_work_observations)
    if result["status"] == "deny":
        return result
    records = tuple(completions)
    missing = {}
    for target in candidate["targets"]:
        scope = sha256(encode(target["scope"])).hexdigest()
        state = readiness(document, "release-qualification", records, profile=target["profile"], scope_sha256=scope)
        if state["status"] not in {"ready", "accepted"}:
            missing[scope] = state["missing"]
    if missing:
        return result | {"status": "blocked", "reason": "MISSING_PREREQUISITE_EVIDENCE",
                         "missing_prerequisites": missing}
    return result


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


def evaluate_publication(document: dict, candidate: dict, completions, *, release_policy: dict,
                 release_manifest: bytes | None, verification: dict | None,
                 owner_authorisation: dict | None, destination: str | None,
                 active_surfaces, now: int, verified_work_observations=None) -> dict:
    """Evaluate the exact publication release against current qualification and owner approval.

    Args:
        document: Authoritative revision 4 DAG.
        candidate: Exact single-target release qualification release input.
        completions: Previously verified prerequisite records, including release qualification if accepted.
        release_policy: Trusted publication policy from `.ai/setup/web/release-policy.json`.
            Without the explicit ChatGPT Work A Lite exception, the web artifact
            signing requirement applies.
        release_manifest: Exact distribution release manifest bytes.
        verification: Trusted local verification of integrity, canonical-source
            provenance, reproducibility and, if required, signature. Each PASS
            is bound to the exact manifest, artifact and assurance scope SHA-256.
        owner_authorisation: Decision obtained directly from the trusted owner
            for those same digests, profile and destination, with UTC decision time.
        destination: Exact trusted distribution destination proposed for use.
        active_surfaces: Trusted owner-approved host/surface pairs.
        now: Explicit UTC epoch seconds for current qualification and approval.
        verified_work_observations: Trusted exact Work observation scope mapping.
    Returns:
        A decision with unmet requirements, current release qualification results and artifact signing applicability.
        The evaluator does not create owner approval or perform publication.
    Raises:
        ValueError: Invalid DAG, work records or release qualification input revision.
    """
    records = tuple(completions)
    qualification = qualify_profile(document, candidate, records, active_surfaces=active_surfaces,
                                    now=now, verified_work_observations=verified_work_observations)
    if qualification["status"] == "deny" or len(candidate["targets"]) != 1:
        return {"status": "blocked", "missing": ["qualification"], "artifact_signing": "required",
                "signature_verification": "unverified", "qualification": qualification}

    target, = candidate["targets"]
    profile, scope = target["profile"], target["scope"]
    scope_sha256 = sha256(encode(scope)).hexdigest()
    valid_policy = (
        isinstance(release_policy, dict) and release_policy.keys() == _RELEASE_POLICY_FIELDS
        and release_policy.get("schema_version") == "jai-web-release-policy/1"
        and release_policy.get("artifact_signing_default") == "required"
        and release_policy.get("chatgpt_work_a_lite_signing") in ("required", "not-required")
    )
    unsigned = (
        valid_policy and (profile, scope["host"], scope["surface"]) == ("A", "chatgpt", "work")
        and release_policy.get("chatgpt_work_a_lite_signing") == "not-required"
    )
    readiness_result = readiness(document, "publication-readiness", records, profile=profile, scope_sha256=scope_sha256)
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
    binding = {"scope_sha256": scope_sha256, "artifact_sha256": scope["artifact"],
               "release_manifest_sha256": manifest_sha256}
    qualified_scope = manifest.get("target_scope", manifest.get("qualified_scope", {}))
    artifacts = manifest.get("artifacts", [])
    if (manifest.get("scope_sha256") != scope_sha256 or not isinstance(qualified_scope, dict)
            or qualified_scope.get("profile") != profile
            or str(qualified_scope.get("host")).casefold() != scope["host"]
            or str(qualified_scope.get("surface")).casefold() != scope["surface"]
            or (profile == "A" and str(qualified_scope.get("mode")).casefold() != target["lite_mode"])
            or not isinstance(artifacts, list)
            or not any(isinstance(row, dict) and row.get("sha256") == scope["artifact"] for row in artifacts)):
        missing.append("release-manifest")

    if not isinstance(verification, dict) or any(verification.get(key) != value for key, value in binding.items()):
        verification = {}
    if verification.get("integrity") != "PASS":
        missing.append("integrity")
    provenance = manifest.get("provenance", {})
    if (verification.get("provenance") != "PASS" or not isinstance(provenance, dict)
            or provenance.get("canonical_source_sha256") != scope["source"]
            or not _REVISION.fullmatch(str(provenance.get("baseline_revision")))
            or not _DIGEST.fullmatch(str(provenance.get("ir_sha256")))):
        missing.append("provenance")
    if verification.get("reproducibility") != "PASS":
        missing.append("reproducibility")

    signature = manifest.get("signature")
    if unsigned:
        signature_status = "not-required"
        if signature != {"status": "not-required"}:
            missing.append("signature-policy")
    else:
        verified = (verification.get("signature") == "PASS" and isinstance(signature, dict)
                    and signature.get("algorithm") == "Ed25519"
                    and signature.get("file") == "RELEASE-MANIFEST.json.sig")
        signature_status = "PASS" if verified else "unverified"
        if not verified:
            missing.append("signature")

    if not isinstance(destination, str) or not destination.strip():
        missing.append("distribution-destination")
    if not _owner_approved(owner_authorisation, binding, profile, destination, now):
        missing.append("owner-authorisation")
    return {"status": "blocked" if missing else "pass", "missing": missing,
            "artifact_signing": "not-required" if unsigned else "required",
            "signature_verification": signature_status, "qualification": qualification,
            "publication_readiness": readiness_result}
