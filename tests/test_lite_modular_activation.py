# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Check Modular discovery signals offline without predicting provider routing."""

from collections import Counter
from copy import deepcopy
from dataclasses import replace
from fractions import Fraction
from io import BytesIO
from itertools import combinations
import json
import re
from zipfile import ZipFile

import pytest
import yaml

from test_web_lite_modular import ROOT, _reader, modular


_SINGLE_DOMAIN = (
    ("Outline repository governance for a shared architecture model.", "architecture"),
    ("Summarize vulnerability remediation handoff.", "cyber-assurance"),
    ("Summarize DAST control assurance handoff.", "application-security"),
    ("Draft enterprise application security testing and control assurance.", "application-security"),
    ("Prepare an access review and incident response checklist for a possible breach.", "cyber-defense"),
    ("Draft a data product delivery plan and outline what an AI system needs before approval.", "data-ai-innovation"),
    ("Sketch cloud networking capacity needs before a production change.", "infrastructure"),
    ("Outline portfolio funding decisions and a business case for realised benefits.", "leadership"),
    ("Sketch a user experience and agile product delivery plan.", "product-design"),
    ("Draft an enterprise release and cutover rehearsal plan for a migration.", "release-cutover"),
    ("Summarize how a regulatory change affects our compliance audit and privacy evidence.", "risk-compliance"),
    ("Use SABSA to draft a contextual security architecture.", "security-architecture"),
    ("Draft a service onboarding checklist for operational readiness.", "service-design"),
    ("Assess enterprise ITSM platform configuration and CMDB relationship quality.", "itsm-platform"),
    ("Draft a service retirement plan with evidence from resilience validation.", "service-operations"),
    ("Outline an inherited codebase takeover and its software testing priorities.", "software-quality"),
    ("Draft a supplier onboarding and contract handoff plan for commercial sourcing.", "sourcing"),
    ("Assess network segmentation and firewall communication rules.", "technical-security-assessments"),
    ("Assess fraud monitoring platform security and privileged decision rules.", "technical-security-assessments"),
)
_CROSS_DOMAIN = (
    (
        ("Draft a supplier onboarding checklist.", "sourcing"),
        ("Outline the new service's operational readiness review.", "service-design"),
    ),
    (
        ("Outline cutover readiness for an enterprise release.", "release-cutover"),
        ("Draft a privacy compliance and regulatory evidence summary.", "risk-compliance"),
    ),
    (
        ("Draft DAST control assurance handoff.", "application-security"),
        ("Draft a vulnerability remediation handoff.", "cyber-assurance"),
    ),
)
_COMMON_WORDS = frozenset(
    "a about an and before for from help in into it me of on or our the to use we what with".split()
    + ["draft", "guidance", "outline", "plan", "prepare", "sketch", "summarize", "checklist"]
)


@pytest.fixture(scope="module")
def ownership():
    """Return canonical projection and ownership before dependency expansion."""
    source = modular.lite._projection(ROOT)
    policy, _, _ = modular._policy(ROOT, None)
    return source, modular._partition(source.index, policy)


@pytest.fixture(scope="module")
def descriptions(ownership):
    """Generate the metadata signal for each module in the current inventory."""
    source, owners = ownership
    return {key: modular._description(source, module) for key, module in owners.items()}


def _terms(text):
    return set(re.findall(r"[^\W_]+", text.casefold())) - _COMMON_WORDS


def _strongest_signals(prompt, descriptions):
    # This vocabulary probe only detects textual signals. It neither models host
    # selection nor resolves a tie or decomposes the user's request at runtime.
    terms = _terms(prompt)
    signatures = {key: _terms(description) for key, description in descriptions.items()}
    frequency = Counter(term for signature in signatures.values() for term in signature)
    scores = {key: sum(Fraction(1, frequency[term]) for term in terms & signature)
              for key, signature in signatures.items()}
    strongest = max(scores.values())
    return {key for key, score in scores.items() if score == strongest and score > 0}


@pytest.mark.parametrize(("prompt", "owner"), _SINGLE_DOMAIN, ids=[owner for _, owner in _SINGLE_DOMAIN])
def test_single_domain_description_signals(prompt, owner, descriptions):
    """Each independently chosen prompt has one strongest lexical ownership signal."""
    assert _strongest_signals(prompt, descriptions) == {owner}


def test_vulnerability_remediation_signal_does_not_depend_on_dast_terms(descriptions):
    """The remediation workflow retains its own discovery terms."""
    prompt = "Draft a vulnerability remediation handoff."
    assert _strongest_signals(prompt, descriptions) == {"cyber-assurance"}


@pytest.mark.parametrize("clauses", _CROSS_DOMAIN, ids=("supplier-service", "cutover-compliance", "security-remediation"))
def test_cross_domain_description_signals(clauses, descriptions):
    """Independent work items in a cross-domain request retain their different owners."""
    owners = [_strongest_signals(prompt, descriptions) for prompt, _ in clauses]
    assert owners == [{owner} for _, owner in clauses]
    assert len(set.union(*owners)) == len(clauses)


def test_underspecified_or_off_topic_signals_do_not_identify_a_single_owner(descriptions):
    """An overloaded term remains ambiguous and unrelated content has no signal."""
    owners = _strongest_signals("Help me with security.", descriptions)
    assert {"cyber-defense", "security-architecture"} <= owners
    assert _strongest_signals("Write a lullaby about hedgehogs.", descriptions) == set()


def test_descriptions_are_distinct_bounded_and_independent_of_record_order(ownership, descriptions):
    """Every description fits the stricter adapter and survives map reordering."""
    source, owners = ownership
    reversed_index = source.index | {
        "entries": {kind: dict(reversed(list(rows.items()))) for kind, rows in source.index["entries"].items()},
        "categories": dict(reversed(list(source.index["categories"].items()))),
    }
    reordered = replace(source, index=reversed_index)
    for key, module in owners.items():
        description = descriptions[key]
        assert 0 < len(description) <= 200 and description.isprintable() and description == description.strip()
        assert description == modular._description(reordered, module)
    for (first, left), (second, right) in combinations(descriptions.items(), 2):
        a, b = _terms(left), _terms(right)
        assert Fraction(len(a & b), len(a | b)) < Fraction(3, 4), (first, second)


def test_dependency_only_and_guarded_role_deliverables_cannot_influence_descriptions(ownership, descriptions):
    """Workflow closure includes foreign roles without inheriting their activation terms."""
    source, owners = ownership
    service = owners["service-design"]
    assert not service.roles
    workflow = source.index["entries"]["workflow"]["new-service-onboarding"]
    assert any(step["target"]["id"] == "cloud-architect" for step in workflow["steps"])
    guarded = next(role for role in sorted(owners["cyber-assurance"].roles)
                   if source.index["entries"]["role"][role]["status"] == "GUARD_REQUIRED")
    index = deepcopy(source.index)
    snapshot = deepcopy(source.snapshot)
    for role in ("cloud-architect", guarded):
        index["entries"]["role"][role]["deliverables"] = ["Unrelated moonbase charter"]
        snapshot["records"]["role"][role]["data"]["native"]["primary_deliverables"] = ["Unrelated moonbase charter"]
    changed = replace(source, index=index, snapshot=snapshot)
    for key in ("service-design", "cyber-assurance"):
        assert modular._description(changed, owners[key]) == descriptions[key]


def test_owned_role_deliverable_updates_the_role_only_module_description(ownership, descriptions):
    """Canonical deliverable changes reach descriptions without a second directory of copy."""
    source, owners = ownership
    module = owners["security-architecture"]
    assert module.roles and not module.workflows
    index = deepcopy(source.index)
    sample = "SABSA security architecture briefing"
    for role in module.roles:
        index["entries"]["role"][role]["deliverables"] = [sample]
    changed = modular._description(replace(source, index=index), module)
    assert sample in changed
    assert changed != descriptions[module.identifier]


@pytest.mark.parametrize("target", modular._TARGETS)
def test_selected_packages_expose_matching_metadata_and_keep_dependency_context(target, descriptions, tmp_path):
    """All import layouts carry the same scope signals with locally resolvable dependencies."""
    version, files = modular.build_export(ROOT, modules=("service-design", "sourcing"), target=target)
    suffix = "-" + target
    catalogue = json.loads(files[f"jai-lite-modular-{version}{suffix}.catalogue.json"])
    assert {row["id"] for row in catalogue["modules"]} == {"service-design", "sourcing"}
    module_names = set()
    for module in catalogue["modules"]:
        name = module["skill_name"]
        root = {"chatgpt": f"skills/{name}/", "claude": name + "/", "copilot": ""}[target]
        assert name not in module_names and name.startswith("jai-lite-modular-")
        module_names.add(name)
        with ZipFile(BytesIO(files[module["archive"]])) as member_zip:
            entry = member_zip.read(root + "SKILL.md").decode()
            _, front_matter, body = entry.split("---\n", 2)
            yaml_fields = yaml.safe_load(front_matter)
            assert yaml_fields == {"name": name, "description": descriptions[module["id"]]}
            assert module["description"] == yaml_fields["description"]
            assert yaml_fields["description"] not in body
            assert "When to use this module" in body
            assert "OUT_OF_SCOPE" in body
            if target == "chatgpt":
                plugin = json.loads(member_zip.read("plugin.json"))
                assert plugin["name"] == name
                assert plugin["description"] == yaml_fields["description"]
            navigation = member_zip.read(root + "references/catalogue/navigation.md").decode()
            primary, supporting = navigation.split("### Supporting roles for owned workflows", 1)
            scope = primary.split("### Primary roles", 1)[1]
            dependency_scope = supporting.split("\n## ", 1)[0]
            if module["id"] == "service-design":
                assert "cloud-architect" not in scope and "cloud-architect" in dependency_scope
                assert "cloud architect" not in yaml_fields["description"].casefold()
                reader = _reader(files, module, tmp_path / "service-design")
                workflow = "new-service-onboarding"
                context = reader.context("workflow", workflow, step=1)
                assert context["result"]["target"]["id"] == "cloud-architect"
                assert reader.index["entries"]["role"]["cloud-architect"]["module_role"] == "workflow-dependency"
            else:
                assert "Bid Manager" in scope and "Bid Manager" not in dependency_scope
                assert "third-party-risk-manager" not in scope and "third-party-risk-manager" in dependency_scope
