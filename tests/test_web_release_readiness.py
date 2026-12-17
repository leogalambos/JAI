# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Exercise revision 4 readiness and qualification with synthetic receipts."""

from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import sys

import pytest

from test_web_assurance import NOW, _proof, _release_target

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".ai/setup/web"))

from assurance.contracts import release_gate
import release_readiness
from release_readiness import evaluate_publication, qualify_profile, readiness, validate_dag
from ir import encode


_PROFILES = ("A", "B-read", "B0", "B1")
_TARGET = "1" * 64
_OTHER_TARGET = "2" * 64
_ACTIVE = {("synthetic-provider", "interactive")}


def _graph(*, legacy=False):
    """Build a synthetic dependency graph without using private handoff inputs."""
    rows = []

    def node(task, rank, *predecessors, by_profile=None, target=False, optional=False):
        row = dict(id=task, rank=rank, scope="test", optional=optional, depends_on=list(predecessors))
        if not legacy and by_profile is not None:
            row["depends_on_by_profile"] = by_profile
        if not legacy and target:
            row["target_bound"] = True
        rows.append(row)

    node("surface-support", 0)
    node("lite-host-support", 1, "surface-support")
    node("mcp-host-support", 1, "surface-support", by_profile={p: [] for p in _PROFILES if p != "A"})
    for task in ("catalogue-projection", "archive-packaging", "daemon-state", "authentication", "carrier-control"):
        node(task, 2)
    lite = ("catalogue-projection", "archive-packaging", "lite-host-support") if legacy else ("catalogue-projection", "archive-packaging")
    node("lite-production", 3, *lite, by_profile={"A": []})
    node("mcp-transport", 3, "catalogue-projection", "daemon-state", "authentication")
    node("authority-relay", 3, "daemon-state", "authentication")
    node("native-carrier", 3, "daemon-state", "carrier-control", by_profile={"B1": []})
    node("claude-carrier", 3, "carrier-control", optional=True)
    node("trusted-admission", 4, "mcp-transport", "authority-relay", "native-carrier", by_profile={"B1": []})
    mcp = ("archive-packaging", "mcp-transport", "mcp-host-support", "authority-relay") if legacy else ("archive-packaging", "mcp-transport", "mcp-host-support")
    node("mcp-production", 4, *mcp, by_profile={"B-read": [], "B0": ["authority-relay"], "B1": ["authority-relay"]})
    installer = ("lite-production", "trusted-admission", "mcp-production") if legacy else ()
    node("installer-verification", 5, *installer, target=True,
         by_profile={"A": ["lite-production"], "B-read": ["mcp-production"], "B0": ["mcp-production"], "B1": ["trusted-admission", "mcp-production"]})
    node("release-qualification", 6, "installer-verification", by_profile={p: [] for p in _PROFILES}, target=True)
    node("publication-readiness", 7, "release-qualification", by_profile={p: [] for p in _PROFILES}, target=True)
    return dict(schema_version=f"jai-web-release-readiness/{3 if legacy else 4}", nodes=rows,
                current_nodes=len(rows), deferred_nodes=0)


def _records(tasks, *, profile=None, status="PASS", scope=None):
    result = [{"task_id": task, "status": status} for task in tasks]
    if profile:
        for record in result:
            record.update(profile=profile, dag_revision=4)
    if scope is not None:
        for record in result:
            if record["task_id"] in {"installer-verification", "release-qualification", "publication-readiness"}:
                record["scope_sha256"] = scope
    return result


def _qualify(candidate, active_surfaces=_ACTIVE):
    return release_gate(candidate, now=NOW, active_surfaces=active_surfaces)


def _release(profile, *, gate="release-qualification", lite_mode="markdown-only"):
    target = _release_target(profile)
    evidence = target.pop("evidence")
    if profile != "B1":
        # The Work package does not acquire a carrier identity by sharing
        # implementation with the governed backend.
        target["scope"]["carrier"] = None
        target["feasibility_scope"]["carrier"] = None
        for item in evidence:
            item["scope"]["carrier"] = None
    if profile == "A":
        target.pop("feasibility_scope")
        target["lite_mode"] = lite_mode
        excluded = {"lite-feasibility", *(f"release-gate-{letter}" for letter in "def")}
    elif profile == "B-read":
        excluded = {"release-gate-e"}
    else:
        excluded = set()
    target["evidence"] = [
        {"profile": profile, "evidence": row} for row in evidence if row["capability"] not in excluded
    ]
    return {"schema_version": "jai-web-release-input/2", "gate": gate, "targets": [target]}


_TUNNEL_AUTH = {"schema_version": "jai-web-deployment-authentication/1",
                "mode": "private-tunnel-single-user", "boundary_sha256": _TARGET}


@pytest.mark.parametrize("other_auth", [None, _TUNNEL_AUTH | {"mode": "oauth"},
                                        _TUNNEL_AUTH | {"boundary_sha256": _OTHER_TARGET}])
def test_w16_rejects_host_evidence_and_completion_for_other_deployment(other_auth):
    profile = "B-read"
    candidate = _release(profile, gate="mcp-production")
    target, = candidate["targets"]
    target["scope"]["deployment_authentication"] = _TUNNEL_AUTH
    for row in target["evidence"]:
        if row["evidence"]["stage"] == "production":
            row["evidence"]["scope"]["deployment_authentication"] = _TUNNEL_AUTH

    graph = _graph()
    common = _records(["surface-support", "archive-packaging", "mcp-transport"])
    host_record, = _records(["mcp-host-support"], profile=profile)
    if other_auth is not None:
        target["feasibility_scope"]["deployment_authentication"] = other_auth
        host_record["deployment_authentication"] = other_auth
    host_proofs = [row["evidence"] for row in target["evidence"] if row["evidence"]["stage"] == "host"]
    for evidence in host_proofs:
        if other_auth is not None:
            evidence["scope"]["deployment_authentication"] = other_auth
    assert _qualify(candidate)["status"] == "blocked"
    assert readiness(graph, "mcp-production", common + [host_record], profile=profile,
                     deployment_authentication=_TUNNEL_AUTH)["missing"] == ["mcp-host-support"]
    target["feasibility_scope"]["deployment_authentication"] = _TUNNEL_AUTH
    assert _qualify(candidate)["status"] == "blocked"
    for evidence in host_proofs:
        evidence["scope"]["deployment_authentication"] = _TUNNEL_AUTH
    assert _qualify(candidate)["status"] == "pass"
    exact_record = host_record | {"deployment_authentication": _TUNNEL_AUTH}
    assert readiness(graph, "mcp-production", common + [host_record, exact_record], profile=profile,
                     deployment_authentication=_TUNNEL_AUTH)["status"] == "ready"


def test_legacy_readiness_requires_host_support():
    """Use revision 3 syntax to preserve the original unconditional evaluation."""
    legacy = _graph(legacy=True)
    current = _graph()
    assert set(validate_dag(legacy)) == set(validate_dag(current))
    evidence = _records(["catalogue-projection", "archive-packaging"]) + _records(["lite-host-support"], status="BLOCKED")
    assert readiness(legacy, "lite-production", evidence)["missing"] == ["lite-host-support"]
    assert readiness(current, "lite-production", evidence) == {"status": "ready", "profile": "A", "missing": []}
    assert readiness(current, "lite-production", evidence, profile="B1")["status"] == "not-applicable"
    for record in evidence[:2]:
        remaining = [row for row in evidence if row != record]
        assert readiness(current, "lite-production", remaining)["missing"] == [record["task_id"]]


@pytest.mark.parametrize("defect", ["missing", "duplicate", "cycle", "optional", "wrong-profile"])
def test_dag_rejects_bad_edges(defect):
    current = _graph()
    nodes = validate_dag(current)
    if defect == "duplicate":
        nodes["installer-verification"]["depends_on_by_profile"]["B1"].append("mcp-production")
    else:
        edge = {"missing": "WXX", "cycle": "publication-readiness", "optional": "claude-carrier", "wrong-profile": "native-carrier"}[defect]
        nodes["installer-verification"]["depends_on_by_profile"]["A"].append(edge)
    with pytest.raises(ValueError):
        validate_dag(current)


def test_scoped_installer_and_publication_follow_only_the_selected_branch():
    graph = _graph()
    common = _records(["surface-support", "catalogue-projection", "archive-packaging", "daemon-state", "authentication", "mcp-transport", "authority-relay", "carrier-control"])
    evidence = common + _records(["native-carrier"], profile="B1", status="BLOCKED")
    evidence += _records(["lite-production", "installer-verification", "release-qualification"], profile="A", scope=_TARGET)
    evidence += _records(["mcp-host-support", "mcp-production", "installer-verification", "release-qualification"], profile="B-read", scope=_TARGET)
    evidence += _records(["mcp-host-support", "mcp-production", "installer-verification"], profile="B0", scope=_TARGET)
    evidence += _records(["mcp-host-support", "mcp-production", "trusted-admission", "installer-verification"], profile="B1", scope=_TARGET)
    for profile in ("A", "B-read", "B0"):
        assert not readiness(graph, "release-qualification", evidence, profile=profile, scope_sha256=_TARGET)["missing"]
    assert readiness(graph, "release-qualification", evidence, profile="B1", scope_sha256=_TARGET)["missing"] == ["installer-verification"]
    assert readiness(graph, "trusted-admission", evidence, profile="B1")["missing"] == ["native-carrier"]
    assert readiness(graph, "native-carrier", evidence, profile="A")["status"] == "not-applicable"
    assert readiness(graph, "publication-readiness", evidence, profile="B0", scope_sha256=_TARGET)["missing"] == ["release-qualification"]
    assert readiness(graph, "publication-readiness", evidence, profile="B-read", scope_sha256=_TARGET)["status"] == "ready"
    assert readiness(graph, "mcp-production", common, profile="B0")["missing"] == ["mcp-host-support"]
    only_read_mcp = common + _records(["mcp-host-support"], profile="B-read", scope=_TARGET)
    assert readiness(graph, "mcp-production", only_read_mcp, profile="B0")["missing"] == ["mcp-host-support"]
    evidence = [row for row in evidence if row["task_id"] != "native-carrier"] + _records(["native-carrier"], profile="B1", scope=_TARGET)
    assert readiness(graph, "release-qualification", evidence, profile="B1", scope_sha256=_TARGET)["status"] == "ready"


@pytest.mark.parametrize("profile", ["A", "B-read", "B0", "B1"])
def test_revision_four_release_evidence_is_independent_and_required(profile):
    candidate = _release(profile)
    target, = candidate["targets"]
    items = target["evidence"]
    if profile == "A":
        next(row["evidence"] for row in items if row["evidence"]["capability"] == "lite-production")["observation"] = "observed"
    result = _qualify(candidate)
    assert result["status"] == "pass"
    excluded = set(next(iter(result["not_applicable"].values())))
    if profile == "A":
        assert {"release-gate-d", "release-gate-e", "release-gate-f", "native-carrier-production"} <= excluded
        assert "witness-host-lite-feasibility" not in result["evidence_ids"]
    elif profile == "B-read":
        assert "release-gate-e" in excluded
    else:
        assert "release-gate-e" not in excluded
    assert not excluded & {row["evidence"]["capability"] for row in items if row["evidence"]["id"] in result["evidence_ids"]}

    for needed in ("release-gate-a", "release-gate-c", "release-gate-h",
                   "release-gate-e" if profile in {"B0", "B1"} else "release-gate-g"):
        target["evidence"] = [row for row in items if row["evidence"]["capability"] != needed]
        result = _qualify(candidate)
        assert result["status"] == "blocked"
        assert needed in next(iter(result["missing"].values()))[0]


def test_b1_trace_and_profile_bound_evidence_cannot_be_substituted():
    candidate = _release("B1")
    target, = candidate["targets"]
    trace = next(row["evidence"] for row in target["evidence"]
                 if row["evidence"]["capability"] == "native-carrier-production")
    trace["observation"] = "observed"
    assert _qualify(candidate)["status"] == "blocked"
    trace["observation"] = "trace"
    target["carrier"] = "api"
    assert _qualify(candidate)["status"] == "blocked"
    read_only, = _release("B-read")["targets"]
    target["evidence"] = read_only["evidence"]
    assert _qualify(candidate)["status"] == "deny"


def test_lite_markdown_content_baseline_does_not_authorize_production_script_claim():
    candidate = _release("A", gate="lite-production")
    target, = candidate["targets"]
    items = target["evidence"]
    proof = next(row["evidence"] for row in items if row["evidence"]["capability"] == "lite-production")
    proof.update(evidence_class="OPERATOR_REPORTED_CONTENT_MATCH", observation="content")
    assert _qualify(candidate)["status"] == "blocked"
    proof.update(evidence_class="LIVE_VERIFIED", observation="observed")
    assert _qualify(candidate)["status"] == "pass"
    target["lite_mode"] = "bundled-script"
    assert _qualify(candidate)["status"] == "blocked"
    items.append({"profile": "A", "evidence": _proof("lite-script-production", target["scope"])})
    assert _qualify(candidate)["status"] == "pass"


def test_target_acceptance_cannot_transfer_to_another_artifact():
    graph = _graph()
    evidence = _records(["catalogue-projection", "archive-packaging"])
    evidence += _records(["lite-production", "installer-verification", "release-qualification"], profile="A", scope=_TARGET)
    evidence += _records(["installer-verification"], profile="A", scope=_OTHER_TARGET)
    assert readiness(graph, "publication-readiness", evidence, profile="A", scope_sha256=_TARGET)["status"] == "ready"
    assert readiness(graph, "publication-readiness", evidence, profile="A", scope_sha256=_OTHER_TARGET)["missing"] == ["release-qualification"]
    with pytest.raises(ValueError, match="exact release target"):
        readiness(graph, "publication-readiness", evidence, profile="A")


def _publication_inputs(profile="A"):
    candidate = _observed_work_release()[0] if profile == "A" else _release(profile)
    target, = candidate["targets"]
    scope = target["scope"]
    if profile != "A":
        scope.update(host="chatgpt", surface="work")
        target["feasibility_scope"].update(host="chatgpt", surface="work")
        for row in target["evidence"]:
            row["evidence"]["scope"].update(host="chatgpt", surface="work")
    scope_sha256 = sha256(encode(scope)).hexdigest()
    common = _records(["surface-support", "catalogue-projection", "archive-packaging", "daemon-state", "authentication", "mcp-transport", "authority-relay", "carrier-control"])
    tasks = ["lite-production"] if profile == "A" else ["mcp-host-support", "mcp-production", "native-carrier", "trusted-admission"]
    records = common + _records([*tasks, "installer-verification", "release-qualification"], profile=profile, scope=scope_sha256)
    manifest = {
        "release": "26.12.0",
        "scope_sha256": scope_sha256,
        "qualified_scope": {"profile": profile, "host": scope["host"], "surface": scope["surface"],
                            "mode": "Markdown-only" if profile == "A" else "Native"},
        "artifacts": [{"name": "plugin.zip", "bytes": 42, "sha256": scope["artifact"]}],
        "provenance": {"canonical_source_sha256": scope["source"], "baseline_revision": "4" * 40,
                       "ir_sha256": "5" * 64},
        "signature": {"status": "not-required"},
    }
    manifest_bytes = encode(manifest)
    binding = {"scope_sha256": scope_sha256, "artifact_sha256": scope["artifact"],
               "release_manifest_sha256": sha256(manifest_bytes).hexdigest()}
    destination = "https://downloads.example.org/jai"
    policy_path = ROOT / ".ai/setup/web/release-policy.json"
    return {
        "document": _graph(), "candidate": candidate, "completions": records,
        "release_policy": json.loads(policy_path.read_bytes()), "release_manifest": manifest_bytes,
        "active_surfaces": {(scope["host"], scope["surface"])}, "now": NOW,
        "verified_work_observations": {scope["work_observation_sha256"]: scope} if profile == "A" else None,
        "verification": {**binding, "integrity": "PASS", "provenance": "PASS", "reproducibility": "PASS"},
        "owner_authorisation": {**binding, "outcome": "approve", "profile": profile, "owner": "Test Owner",
                                "destination": destination,
                                "decided_at_utc": datetime.fromtimestamp(NOW, timezone.utc).isoformat()},
        "destination": destination,
    }


def _composition_digest(record):
    return sha256(encode(record)).hexdigest()


def _compositional_inputs():
    inputs = _publication_inputs("B-read")
    candidate = inputs["candidate"]
    target, = candidate["targets"]
    scope = target["scope"]
    scope.update(plan="unknown", host_version="unknown", deployment_authentication=_TUNNEL_AUTH)
    feasible = target["feasibility_scope"] = scope | {"artifact": _OTHER_TARGET}
    live = _proof("mcp-read-feasibility", feasible, stage="host")
    target["evidence"] = [{"profile": "B-read", "evidence": live}]
    record = {
        "schema_version": "jai-web-compositional-qualification/1",
        "profile": "B-read",
        "scope": dict(scope),
        "feasibility_scope": dict(feasible),
        "host_witness_sha256": _composition_digest(live),
        "verified_at": NOW - 1,
        "expires_at": NOW + 20,
        "predecessors": {name: _composition_digest(name) for name in
                         ("mcp-host-support", "mcp-production", "installer-verification")},
        "owner_decision_sha256": _TARGET,
        "residual_limitations": {name: "NOT_OBSERVED" for name in
                                 ("zip_import", "zip_attachment", "zip_attached_operations")},
        "criteria": {
            name: {"evidence_class": classification, "evidence_sha256": _composition_digest(name)}
            for name, classification in (
                ("mcp-binding-production", "COMPOSITIONAL"), ("release-gate-c", "COMPOSITIONAL"),
                *((f"release-gate-{letter}", "COMPONENT_VERIFIED") for letter in "abdfgh"),
            )
        },
    }
    candidate.update(schema_version="jai-web-release-input/3")
    _admit_composition(inputs, record)
    scope_digest = _composition_digest(scope)
    for completion in inputs["completions"]:
        task = completion["task_id"]
        if task in record["predecessors"]:
            completion["completion_sha256"] = record["predecessors"][task]
        if task == "mcp-host-support":
            completion.update(deployment_authentication=_TUNNEL_AUTH, candidate_sha256=feasible["artifact"],
                              runtime_manifest_sha256=feasible["runtime"], fixture_snapshot_sha256=feasible["fixture"])
        if task == "mcp-production":
            completion.update(deployment_authentication=_TUNNEL_AUTH, qualification_scope=scope,
                              acceptance_route="COMPOSITIONAL", residual_risk={
                                  "decision": "OWNER_ACCEPTED",
                                  "reference": {"sha256": record["owner_decision_sha256"]},
                              }, **{f"actual_{key}": observation
                                    for key, observation in record["residual_limitations"].items()})
        if "scope_sha256" in completion:
            completion["scope_sha256"] = scope_digest
    manifest = json.loads(inputs["release_manifest"])
    manifest["scope_sha256"] = scope_digest
    manifest["signature"] = {"algorithm": "Ed25519", "file": "RELEASE-MANIFEST.json.sig"}
    manifest["qualification"] = {"route": "COMPOSITIONAL", "residual_limitations": record["residual_limitations"]}
    _bind_compositional_manifest(inputs, manifest)
    return inputs, record


def _bind_compositional_manifest(inputs, manifest):
    inputs["release_manifest"] = encode(manifest)
    for name in ("verification", "owner_authorisation"):
        inputs[name].update(scope_sha256=manifest["scope_sha256"],
                            release_manifest_sha256=sha256(inputs["release_manifest"]).hexdigest())


def _admit_composition(inputs, record):
    reference = _composition_digest(record)
    inputs["candidate"]["qualification_evidence_sha256"] = reference
    inputs["verified_qualification_evidence"] = {reference: record}


def _qualify_composition(inputs):
    return qualify_profile(**{name: inputs[name] for name in
                             ("document", "candidate", "completions", "active_surfaces", "now",
                              "verified_qualification_evidence")})


def test_compositional_qualification_records_live_feasibility_and_distinct_release_criteria():
    inputs, record = _compositional_inputs()
    result = _qualify_composition(inputs)
    assert result["status"] == "pass"
    assert result["evidence_ids"] == ["witness-host-mcp-read-feasibility"]
    assert result["acceptance_route"] == "COMPOSITIONAL"
    assert result["criterion_evidence"] == record["criteria"]
    assert result["owner_decision_sha256"] == record["owner_decision_sha256"]
    assert result["residual_limitations"] == record["residual_limitations"]
    assert next(iter(result["not_applicable"].values())) == [
        "release-gate-e", "native-carrier-production", "lite-script-production",
    ]


@pytest.mark.parametrize("defect", ["missing", "tampered", "expired", "future", "unapproved-surface", "owner"])
def test_compositional_qualification_requires_current_admitted_evidence(defect):
    inputs, record = _compositional_inputs()
    if defect == "missing":
        inputs["verified_qualification_evidence"] = None
    elif defect == "tampered":
        record["owner_decision_sha256"] = _OTHER_TARGET
    elif defect == "expired":
        inputs["now"] = record["expires_at"]
    elif defect == "future":
        inputs["now"] = record["verified_at"] - 1
    elif defect == "unapproved-surface":
        inputs["active_surfaces"] = set()
    else:
        del record["owner_decision_sha256"]
        _admit_composition(inputs, record)
    assert _qualify_composition(inputs)["status"] == "blocked"


@pytest.mark.parametrize("field,replacement", [
    ("source", _TARGET), ("policy", _TARGET), ("artifact", _OTHER_TARGET), ("runtime", _OTHER_TARGET),
    ("fixture", _TARGET), ("workspace", "other-workspace"), ("plan", "other-plan"),
    ("host_version", "other-version"), ("carrier", _TARGET), ("host", "other-host"), ("surface", "chat"),
    ("deployment_authentication", _TUNNEL_AUTH | {"boundary_sha256": _OTHER_TARGET}),
    ("deployment_authentication", _TUNNEL_AUTH | {"mode": "oauth"}),
])
def test_compositional_qualification_cannot_transfer_to_a_different_scope(field, replacement):
    inputs, _ = _compositional_inputs()
    target, = inputs["candidate"]["targets"]
    target["scope"][field] = replacement
    if field != "artifact":
        target["feasibility_scope"][field] = replacement
    assert _qualify_composition(inputs)["status"] in {"deny", "blocked"}


@pytest.mark.parametrize("profile", ["A", "B0", "B1", "C"])
def test_compositional_qualification_is_reserved_for_b_read(profile):
    inputs, _ = _compositional_inputs()
    target, = inputs["candidate"]["targets"]
    target["profile"] = profile
    target["evidence"][0]["profile"] = profile
    if profile == "A":
        target["lite_mode"] = "markdown-only"
    assert _qualify_composition(inputs)["status"] == "deny"


@pytest.mark.parametrize("defect", ["class", "scope", "stage", "expired", "unbound"])
def test_compositional_qualification_requires_exact_live_host_observation(defect):
    inputs, record = _compositional_inputs()
    target, = inputs["candidate"]["targets"]
    live = target["evidence"][0]["evidence"]
    if defect == "class":
        live["evidence_class"] = "LOCAL_VERIFIED"
    elif defect == "scope":
        live["scope"]["artifact"] = _TARGET
    elif defect == "stage":
        live["stage"] = "production"
    elif defect == "expired":
        live["expires_at"] = NOW
    else:
        live["expires_at"] += 1
    if defect != "unbound":
        record["host_witness_sha256"] = _composition_digest(live)
        _admit_composition(inputs, record)
    assert _qualify_composition(inputs)["status"] == "blocked"


@pytest.mark.parametrize("criterion", ["mcp-binding-production", *(f"release-gate-{letter}" for letter in "abcdfgh")])
def test_compositional_qualification_requires_every_applicable_criterion(criterion):
    inputs, record = _compositional_inputs()
    del record["criteria"][criterion]
    _admit_composition(inputs, record)
    result = _qualify_composition(inputs)
    assert result["status"] == "blocked"
    assert f"{criterion}:UNVERIFIED_ADMITTED_CRITERION" in next(iter(result["missing"].values()))


@pytest.mark.parametrize("criterion", ["release-gate-e", "native-carrier-production", "release-gate-d"])
def test_compositional_class_cannot_be_used_for_other_requirements(criterion):
    inputs, record = _compositional_inputs()
    record["criteria"][criterion] = deepcopy(record["criteria"]["mcp-binding-production"])
    _admit_composition(inputs, record)
    assert _qualify_composition(inputs)["status"] == "blocked"


@pytest.mark.parametrize("task", ["mcp-host-support", "mcp-production", "installer-verification"])
def test_compositional_qualification_joins_exact_predecessor_admissions(task):
    inputs, _ = _compositional_inputs()
    completion = next(row for row in inputs["completions"] if row["task_id"] == task)
    completion["completion_sha256"] = _OTHER_TARGET
    result = _qualify_composition(inputs)
    assert result["status"] == "blocked"
    assert next(iter(result["missing_prerequisites"].values())) == [task]


@pytest.mark.parametrize("defect", ["owner-digest", "owner-outcome", "attachment"])
def test_compositional_qualification_requires_w16_owner_approved_unobserved_limitations(defect):
    inputs, record = _compositional_inputs()
    w16 = next(row for row in inputs["completions"] if row["task_id"] == "mcp-production")
    if defect == "owner-digest":
        record["owner_decision_sha256"] = _OTHER_TARGET
        _admit_composition(inputs, record)
    elif defect == "owner-outcome":
        w16["residual_risk"]["decision"] = "REJECTED"
    else:
        w16["actual_zip_attachment"] = "PASS"
    result = _qualify_composition(inputs)
    assert result["status"] == "blocked"
    assert next(iter(result["missing_prerequisites"].values())) == ["mcp-production"]


def test_compositional_qualification_preserves_publication_signature_and_owner_controls():
    inputs, _ = _compositional_inputs()
    assert _qualify_composition(inputs)["status"] == "pass"
    assert release_readiness.evaluate_publication(**inputs)["missing"] == ["signature"]
    inputs["verification"]["signature"] = "PASS"
    assert release_readiness.evaluate_publication(**inputs)["status"] == "pass"
    inputs["owner_authorisation"] = None
    assert release_readiness.evaluate_publication(**inputs)["missing"] == ["owner-authorisation"]


@pytest.mark.parametrize("defect", ["absent", "route", "zip_import", "zip_attachment", "zip_attached_operations"])
def test_compositional_publication_requires_manifest_disclosure_of_all_unobserved_operations(defect):
    inputs, _ = _compositional_inputs()
    manifest = json.loads(inputs["release_manifest"])
    if defect == "absent":
        del manifest["qualification"]
    elif defect == "route":
        manifest["qualification"]["route"] = "LIVE_VERIFIED"
    else:
        manifest["qualification"]["residual_limitations"][defect] = "OBSERVED"
    _bind_compositional_manifest(inputs, manifest)
    inputs["verification"]["signature"] = "PASS"
    result = release_readiness.evaluate_publication(**inputs)
    assert result["status"] == "blocked"
    assert result["missing"] == ["release-manifest"]


def test_publication_accepts_unsigned_qualified_and_authorised_a_lite():
    decision = release_readiness.evaluate_publication(**_publication_inputs())
    assert decision["status"] == "pass"
    assert decision["missing"] == []
    assert decision["artifact_signing"] == decision["signature_verification"] == "not-required"
    assert decision["qualification"]["status"] == "pass"
    assert decision["publication_readiness"]["status"] == "ready"


@pytest.mark.parametrize(("missing_input", "requirement"), [
    ("integrity", "integrity"),
    ("provenance", "provenance"),
    ("reproducibility", "reproducibility"),
    ("release_manifest", "release-manifest"),
    ("release-qualification-completion", "qualification"),
    ("release-qualification-expired", "qualification"),
    ("owner_authorisation", "owner-authorisation"),
    ("denied", "owner-authorisation"),
    ("destination", "distribution-destination"),
    ("different-destination", "owner-authorisation"),
    ("different-artifact", "owner-authorisation"),
    ("different-profile", "owner-authorisation"),
    ("different-manifest", "owner-authorisation"),
    ("future-decision", "owner-authorisation"),
])
def test_publication_blocks_unsigned_a_lite_with_missing_or_mismatched_requirements(missing_input, requirement):
    inputs = _publication_inputs()
    if missing_input in {"integrity", "provenance", "reproducibility"}:
        inputs["verification"].pop(missing_input)
    elif missing_input == "release-qualification-completion":
        inputs["completions"].pop()
    elif missing_input == "release-qualification-expired":
        inputs["now"] += 20
    elif missing_input == "different-destination":
        inputs["destination"] += "/other"
    elif missing_input == "different-artifact":
        inputs["owner_authorisation"]["artifact_sha256"] = _OTHER_TARGET
    elif missing_input == "different-profile":
        inputs["owner_authorisation"]["profile"] = "B-read"
    elif missing_input == "different-manifest":
        inputs["owner_authorisation"]["release_manifest_sha256"] = _OTHER_TARGET
    elif missing_input == "denied":
        inputs["owner_authorisation"]["outcome"] = "deny"
    elif missing_input == "future-decision":
        inputs["owner_authorisation"]["decided_at_utc"] = datetime.fromtimestamp(NOW + 1, timezone.utc).isoformat()
    else:
        inputs[missing_input] = None
    decision = release_readiness.evaluate_publication(**inputs)
    assert decision["status"] == "blocked"
    assert requirement in decision["missing"]


@pytest.mark.parametrize("profile", ["B-read", "B0", "B1"])
def test_publication_does_not_extend_a_lite_signing_policy_to_other_profiles(profile):
    decision = release_readiness.evaluate_publication(**_publication_inputs(profile))
    assert decision["status"] == "blocked"
    assert decision["artifact_signing"] == "required"
    assert decision["signature_verification"] != "PASS"
    assert decision["missing"] == ["signature"]


def test_publication_checks_the_release_manifest_against_the_qualified_source_and_target():
    inputs = _publication_inputs()
    manifest = json.loads(inputs["release_manifest"])
    manifest["provenance"]["canonical_source_sha256"] = _OTHER_TARGET
    manifest["artifacts"][0]["sha256"] = _OTHER_TARGET
    inputs["release_manifest"] = encode(manifest)
    digest = sha256(inputs["release_manifest"]).hexdigest()
    inputs["verification"]["release_manifest_sha256"] = digest
    inputs["owner_authorisation"]["release_manifest_sha256"] = digest
    decision = release_readiness.evaluate_publication(**inputs)
    assert decision["status"] == "blocked"
    assert decision["missing"] == ["release-manifest", "provenance"]


def test_publication_requires_a_signature_without_the_active_lite_policy_exception():
    inputs = _publication_inputs()
    inputs["release_policy"]["chatgpt_work_a_lite_signing"] = "required"
    decision = release_readiness.evaluate_publication(**inputs)
    assert decision["status"] == "blocked"
    assert decision["missing"] == ["signature"]


def test_publication_rejects_an_unrecognized_policy_even_when_lite_signing_is_marked_not_required():
    inputs = _publication_inputs()
    inputs["release_policy"]["unexpected"] = True
    decision = release_readiness.evaluate_publication(**inputs)
    assert decision["status"] == "blocked"
    assert decision["artifact_signing"] == "required"
    assert "release-policy" in decision["missing"]


def test_revision_four_release_respects_approved_surface_and_witness_profile():
    candidate = _release("B0")
    target, = candidate["targets"]
    target["profile"] = "B-read"
    assert _qualify(candidate)["status"] == "deny"

    candidate = _release("A")
    assert _qualify(candidate, active_surfaces=None)["status"] == "blocked"
    target, = candidate["targets"]
    target["scope"]["surface"] = "chat"
    for row in target["evidence"]:
        row["evidence"]["scope"]["surface"] = "chat"
    assert _qualify(candidate)["status"] == "blocked"


def test_qualification_joins_installer_acceptance_and_production_evidence():
    graph = _graph()
    lite = _release("A")
    native = _release("B1")
    lite_scope = sha256(encode(lite["targets"][0]["scope"])).hexdigest()
    native_scope = sha256(encode(native["targets"][0]["scope"])).hexdigest()
    records = _records(["surface-support", "catalogue-projection", "archive-packaging", "daemon-state", "authentication", "mcp-transport", "authority-relay", "carrier-control"])
    records += _records(["lite-production", "installer-verification"], profile="A", scope=lite_scope)
    records += _records(["mcp-host-support", "mcp-production", "trusted-admission", "installer-verification"], profile="B1", scope=native_scope)
    records += _records(["native-carrier"], profile="B1", status="BLOCKED")

    lite_result = qualify_profile(graph, lite, records, active_surfaces=_ACTIVE, now=NOW)
    native_result = qualify_profile(graph, native, records, active_surfaces=_ACTIVE, now=NOW)
    assert lite_result["status"] == "pass"
    assert native_result["status"] == "blocked"
    assert native_result["missing_prerequisites"] == {native_scope: ["installer-verification"]}

    records[-1]["status"] = "PASS"
    assert qualify_profile(graph, native, records, active_surfaces=_ACTIVE, now=NOW)["status"] == "pass"
    records[-2]["scope_sha256"] = _OTHER_TARGET
    assert qualify_profile(graph, native, records, active_surfaces=_ACTIVE, now=NOW)["status"] == "blocked"


def _observed_work_release():
    candidate = _release("A")
    target, = candidate["targets"]
    scope = target["scope"]
    scope.update(host="chatgpt", surface="work", plan="unknown", workspace="unobserved",
                 host_version="unknown", work_observation_sha256="3" * 64, runtime=None)
    for row in target["evidence"]:
        row["evidence"]["scope"] = dict(scope)
    return candidate, scope


def test_observation_bound_lite_requires_a_verified_work_scope():
    candidate, scope = _observed_work_release()
    active = {("chatgpt", "work")}
    label = "A:chatgpt:work:unknown:unobserved"
    assert release_gate(candidate, now=NOW, active_surfaces=active)["missing"] == {
        label: ["verified-work-observation"],
    }

    pin = scope["work_observation_sha256"]
    verified = {pin: dict(scope)}
    assert release_gate(candidate, now=NOW, active_surfaces=active,
                        verified_work_observations=verified)["status"] == "pass"
    assert release_gate(candidate, now=NOW, active_surfaces=set(),
                        verified_work_observations=verified)["missing"] == {
        label: ["surface-deferred-or-unsupported"],
    }
    scope.pop("work_observation_sha256")
    for row in candidate["targets"][0]["evidence"]:
        row["evidence"]["scope"].pop("work_observation_sha256")
    assert release_gate(candidate, now=NOW, active_surfaces=active,
                        verified_work_observations=verified)["missing"] == {label: ["exact-scope"]}


@pytest.mark.parametrize(("field", "substitute"), [
    ("artifact", "4" * 64),
    ("work_observation_sha256", "5" * 64),
    ("host_version", "other-build"),
    ("workspace", "other-workspace"),
])
def test_work_observation_and_installer_acceptance_cannot_transfer(field, substitute):
    candidate, scope = _observed_work_release()
    pin = scope["work_observation_sha256"]
    verified = {pin: dict(scope)}
    records = _records(["catalogue-projection", "archive-packaging"]) + _records(
        ["lite-production", "installer-verification"], profile="A", scope=sha256(encode(scope)).hexdigest(),
    )
    args = {"active_surfaces": {("chatgpt", "work")}, "now": NOW}
    assert qualify_profile(_graph(), candidate, records, verified_work_observations=verified,
                           **args)["status"] == "pass"
    scope[field] = substitute
    result = qualify_profile(_graph(), candidate, records, verified_work_observations=verified, **args)
    assert result["missing_prerequisites"] == {sha256(encode(scope)).hexdigest(): ["installer-verification"]}
    assert list(result["missing"].values()) == [["verified-work-observation"]]


def test_work_observation_keeps_evidence_scope_and_freshness_checks():
    candidate, scope = _observed_work_release()
    proof = next(row["evidence"] for row in candidate["targets"][0]["evidence"]
                 if row["evidence"]["capability"] == "lite-production")
    args = {"now": NOW, "active_surfaces": {("chatgpt", "work")},
            "verified_work_observations": {scope["work_observation_sha256"]: scope}}
    proof["scope"]["work_observation_sha256"] = "6" * 64
    result = release_gate(candidate, **args)
    assert list(result["missing"].values()) == [["lite-production:MISSING_SCOPE_MATCHED_EVIDENCE"]]
    proof.update(scope=dict(scope), expires_at=NOW)
    result = release_gate(candidate, **args)
    assert list(result["missing"].values()) == [["lite-production:STALE_EVIDENCE"]]
    proof.update(evidence_class="OPERATOR_REPORTED_CONTENT_MATCH", observation="content")
    result = release_gate(candidate, **args)
    assert list(result["missing"].values()) == [["lite-production:UNQUALIFIED_EVIDENCE"]]


@pytest.mark.parametrize("change", ["legacy", "B-read", "bundled-script", "chat"])
def test_work_observation_is_reserved_for_v2_markdown_work(change):
    candidate, scope = _observed_work_release()
    target, = candidate["targets"]
    if change == "legacy":
        from test_web_assurance import _release as legacy_release

        candidate = legacy_release("lite-production", _release_target("A"))
        candidate["targets"][0]["scope"].update(scope)
    elif change == "B-read":
        candidate = _release("B-read")
        candidate["targets"][0]["scope"].update(scope)
    elif change == "bundled-script":
        target["lite_mode"] = change
    else:
        scope["surface"] = change
    result = release_gate(candidate, now=NOW, active_surfaces={("chatgpt", "work")})
    assert result["reason"] == "INVALID_RELEASE_INPUT"


def _scoped_workflow():
    """Return independent synthetic product, artifact and installer acceptances."""
    from scoped_qualification import _LIMITATIONS, validate_completion, validate_scope

    product = {"schema_version": "jai-web-qualification-scope/1", "kind": "PRODUCT", "profile": "B0",
               "host": "chatgpt", "surface": "work", "auth_mode": "private-tunnel-single-user",
               **dict.fromkeys(("source_sha256", "runtime_sha256", "tool_schema_sha256", "policy_sha256"), _TARGET)}
    distribution = {key: value for key, value in product.items() if not key.endswith("_sha256")}
    distribution |= {"kind": "DISTRIBUTION", "platform": "linux", "install_scope": "local-offline-export",
                     "product_scope_sha256": validate_scope(product), "artifact_sha256": _OTHER_TARGET}
    shared = [record | {"completion_sha256": _TARGET} for record in
              _records(["surface-support", "archive-packaging", "mcp-transport", "authority-relay"])]
    shared[-1].update(native_purpose="delivery-change", evidence_class="LOCAL_VERIFIED")
    common = {"schema_version": "jai-web-scoped-completion/1", "dag_revision": 4, "status": "PASS",
              "acceptance_route": "COMPOSITIONAL", "limitations": dict.fromkeys(_LIMITATIONS, "NOT_OBSERVED")}
    host = common | {"scope": product, "task_id": "mcp-host-support", "witnesses": dict.fromkeys(
        ("read_host", "local_delta", "native_authority", "owner_decision", "compatibility"), _TARGET)}
    package = common | {"scope": distribution, "task_id": "mcp-production", "witnesses": {
        "product": validate_completion(host), "archive_packaging": _TARGET, "mcp_transport": _TARGET,
        "native_authority": _TARGET, "distribution_verification": _TARGET}}
    install = common | {"scope": distribution, "task_id": "installer-verification", "witnesses": {
        "distribution": validate_completion(package), "installer_verification": _TARGET}}
    return shared, product, distribution, {validate_completion(record): record for record in (host, package, install)}


def test_scoped_workflow_progresses_offline_with_no_deployment_grant():
    """Product admission leads to exact export readiness without a deployment or release grant."""
    shared, product, distribution, verified = _scoped_workflow()
    graph = _graph()

    def evaluate(task, scope, receipts):
        return readiness(graph, task, shared, profile="B0", scoped_target=scope, verified_scoped_completions=receipts)

    host, package, _ = verified
    assert evaluate("mcp-host-support", product, {host: verified[host]})["status"] == "accepted"
    assert evaluate("mcp-production", product, {host: verified[host]})["status"] == "ready"
    assert evaluate("mcp-production", distribution, verified)["status"] == "accepted"
    assert evaluate("installer-verification", distribution, {host: verified[host], package: verified[package]})[
        "status"] == "ready"
    assert evaluate("installer-verification", distribution, verified)["status"] == "accepted"
    assert evaluate("release-qualification", distribution, verified)["status"] == "ready"
    assert evaluate("publication-readiness", distribution, verified)["missing"] == ["release-qualification"]
    assert readiness(graph, "mcp-production", shared + list(verified.values()), profile="B0",
                     deployment_authentication=_TUNNEL_AUTH)["missing"] == ["mcp-host-support"]


def test_scoped_workflow_rejects_artifact_drift_untrusted_and_ambiguous_evidence():
    """Check receipt bytes, product lineage, native authority and exact target lookup."""
    from scoped_qualification import validate_completion

    shared, product, distribution, verified = _scoped_workflow()
    graph = _graph()

    def evaluate(receipts, *, target=distribution, predecessors=shared):
        return readiness(graph, "installer-verification", predecessors, profile="B0", scoped_target=target,
                         verified_scoped_completions=receipts)

    assert evaluate({})["status"] == "blocked"
    assert evaluate(verified, target=distribution | {"artifact_sha256": _TARGET})["status"] == "blocked"
    assert evaluate(verified, target=distribution | {"product_scope_sha256": _TARGET})["status"] == "blocked"
    assert evaluate(verified, predecessors=shared[:-1])["status"] == "blocked"
    with pytest.raises(ValueError, match="ambiguous prerequisite"):
        evaluate(verified, predecessors=[shared[0] | {"status": "BLOCKED"}, *shared])
    with pytest.raises(ValueError, match="distinct"):
        readiness(graph, "mcp-production", shared, profile="B0", scoped_target=product,
                  deployment_authentication=_TUNNEL_AUTH, verified_scoped_completions=verified)
    with pytest.raises(ValueError, match="unsupported offline"):
        evaluate(verified, target=distribution | {"kind": "DEPLOYMENT"})
    with pytest.raises(ValueError, match="invalid qualification scope"):
        evaluate(verified, target=distribution | {"workspace": "fixture"})
    with pytest.raises(ValueError, match="invalid qualification scope"):
        evaluate(verified, target=distribution | {"auth_mode": "oauth"})
    with pytest.raises(ValueError, match="digest mismatch"):
        evaluate(verified | {"f" * 64: next(iter(verified.values()))})
    host = next(iter(verified.values()))
    with pytest.raises(ValueError, match="invalid scoped completion"):
        validate_completion(host | {"acceptance_route": "LIVE_VERIFIED"})
    alternative = host | {"witnesses": host["witnesses"] | {"read_host": _OTHER_TARGET}}
    with pytest.raises(ValueError, match="ambiguous scoped completion"):
        evaluate(verified | {validate_completion(alternative): alternative})


def _unbound_release():
    """Prepare one exact unbound release input with typed synthetic predecessor evidence."""
    shared, product, distribution, scoped = _scoped_workflow()
    host, package, install = scoped
    evidence = {"schema_version": "jai-web-distribution-release-evidence/1", "scope": distribution,
                "verified_at": NOW - 1, "expires_at": NOW + 1,
                "predecessors": dict(zip(("mcp-host-support", "mcp-production", "installer-verification"), scoped)),
                "criteria": dict.fromkeys("ABCDEFGH", "3" * 64) | {"C": package, "E": _TARGET}}
    pin = sha256(encode(evidence)).hexdigest()
    candidate = {"schema_version": "jai-web-release-input/4", "gate": "W20",
                 "targets": [{"profile": "B0", "scope": distribution}], "qualification_evidence_sha256": pin}
    return shared, product, candidate, evidence, scoped


def test_unbound_release_requires_all_eight_gates_and_exact_current_inputs():
    """Exercise target, expiry, trust, installer and actual native authority gates."""
    shared, _, candidate, evidence, scoped = _unbound_release()
    graph = _graph()

    def evaluate(admission=evidence, *, target=candidate, receipts=scoped, now=NOW, trusted=True):
        digest = sha256(encode(admission)).hexdigest()
        return qualify_profile(graph, target | {"qualification_evidence_sha256": digest}, shared,
                               active_surfaces={("chatgpt", "work")}, now=now,
                               verified_qualification_evidence={digest: admission} if trusted else {},
                               verified_scoped_completions=receipts)

    passed = evaluate()
    assert passed["status"] == "pass" and passed["deployment_status"] == "NOT_VERIFIED"
    assert passed["acceptance_route"] == "COMPOSITIONAL"
    assert set(passed["residual_limitations"].values()) == {"NOT_OBSERVED"}
    for gate in "ABCDEFGH":
        missing = dict(evidence["criteria"])
        missing.pop(gate)
        assert list(evaluate(evidence | {"criteria": missing})["missing"].values()) == [[f"release-gate-{gate.lower()}"]]
    for gate in "CE":
        swapped = evidence["criteria"] | {gate: "f" * 64}
        assert list(evaluate(evidence | {"criteria": swapped})["missing"].values()) == [[f"release-gate-{gate.lower()}"]]
    assert list(evaluate(now=NOW + 1)["missing"].values()) == [["stale-qualification-evidence"]]
    assert list(evaluate(trusted=False)["missing"].values()) == [["verified-qualification-evidence"]]
    host, package, install = scoped
    assert list(evaluate(receipts={host: scoped[host], package: scoped[package]})["missing"].values()) == [["installer-verification"]]
    other = evidence["predecessors"] | {"installer-verification": "f" * 64}
    assert list(evaluate(evidence | {"predecessors": other})["missing"].values()) == [["exact-predecessor-evidence"]]
    target, = candidate["targets"]
    drift = candidate | {"targets": [target | {"scope": target["scope"] | {"artifact_sha256": "f" * 64}}]}
    assert evaluate(target=drift)["status"] == "blocked"
    deployment = candidate | {"targets": [target | {"scope": target["scope"] | {"kind": "DEPLOYMENT"}}]}
    assert evaluate(target=deployment)["status"] == "deny"


def test_unbound_publication_requires_w20_signature_and_exact_destination_approval():
    """Evaluate signed and unsigned publication paths with synthetic trust inputs."""
    from scoped_qualification import validate_scope

    shared, product, candidate, evidence, scoped = _unbound_release()
    release_pin = candidate["qualification_evidence_sha256"]
    scope = evidence["scope"]
    completion = {"schema_version": "jai-web-distribution-release-completion/1", "task_id": "release-qualification",
                  "status": "PASS", "scope": scope, "installer_sha256": evidence["predecessors"]["installer-verification"],
                  "qualification_evidence_sha256": release_pin}
    manifest = {"scope_sha256": validate_scope(scope), "target_scope": scope,
                "artifacts": [{"sha256": scope["artifact_sha256"]}],
                "qualification": {"status": "PASS", "route": "COMPOSITIONAL", "deployment_status": "NOT_VERIFIED",
                                  "gates": dict.fromkeys("ABCDEFGH", "PASS") | {"C": "COMPOSITIONAL"},
                                  "residual_limitations": next(iter(scoped.values()))["limitations"]},
                "provenance": {"canonical_source_sha256": product["source_sha256"],
                               "baseline_revision": "0" * 40, "ir_sha256": "0" * 64},
                "signature": {"algorithm": "Ed25519", "file": "RELEASE-MANIFEST.json.sig"}}
    policy = {"schema_version": "jai-web-release-policy/1", "artifact_signing_default": "required",
              "chatgpt_work_a_lite_signing": "not-required"}
    destination = "fixture-release-destination"

    def evaluate(*, signed=False, approved=None, receipt=completion, target=destination,
                 release_manifest=manifest, now=NOW):
        raw = encode(release_manifest)
        pins = {"scope_sha256": manifest["scope_sha256"], "artifact_sha256": scope["artifact_sha256"],
                "release_manifest_sha256": sha256(encode(manifest)).hexdigest()}
        verification = pins | dict.fromkeys(("integrity", "provenance", "reproducibility"), "PASS")
        if signed:
            verification["signature"] = "PASS"
        owner = None if approved is None else pins | {"outcome": "approve", "profile": "B0", "owner": "Fixture owner",
                    "destination": approved, "decided_at_utc": datetime.fromtimestamp(NOW, timezone.utc).isoformat()}
        receipts = scoped if receipt is None else scoped | {sha256(encode(receipt)).hexdigest(): receipt}
        return evaluate_publication(_graph(), candidate, shared, release_policy=policy, release_manifest=raw,
                                    verification=verification, owner_authorisation=owner, destination=target,
                                    active_surfaces={("chatgpt", "work")}, now=now,
                                    verified_qualification_evidence={release_pin: evidence}, verified_scoped_completions=receipts)

    unsigned = evaluate(target=None)
    assert unsigned["artifact_signing"] == "required"
    assert unsigned["missing"] == ["signature", "distribution-destination", "owner-authorisation"]
    assert evaluate(signed=True, approved=destination)["status"] == "pass"
    assert evaluate(signed=True, approved="other")["missing"] == ["owner-authorisation"]
    assert evaluate(signed=True, approved=destination, receipt=None)["missing"] == ["qualification"]
    expired = evaluate(signed=True, approved=destination, now=NOW + 1)
    assert expired["missing"][0] == "qualification"
    assert expired["publication_readiness"]["status"] == "blocked"
    assert evaluate(signed=True, approved=destination, receipt=completion | {"qualification_evidence_sha256": "f" * 64})[
        "missing"] == ["qualification"]
    stripped = manifest | {"qualification": manifest["qualification"] | {"residual_limitations": {}}}
    assert "release-manifest" in evaluate(signed=True, approved=destination, release_manifest=stripped)["missing"]
