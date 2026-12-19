# Design to operational readiness

`workflow: design-to-operational-readiness`  ·  `steps: 7`  ·  `tool-tier: route`

## Trigger

A solution design is becoming build/release ready and must prove it can be operated safely before go-live.

## Intended outcome

The receiving service organisation explicitly accepts an evidenced, supportable and recoverable service.

This chain is an enterprise hand-off model, not a rigid project schedule. Run steps in parallel where sensible, but do not skip the acceptance gate between accountable roles.

## Chain

| # | Role | Does | Hands over | Gate before the hand-off |
| --- | --- | --- | --- | --- |
| 1 | [Solution Architect](../../it-roles-architecture/references/solution-architect.md) | defines the target architecture, NFRs, dependencies and failure modes | solution architecture and decision records | Quality attributes and failure modes are explicit and testable |
| 2 | [Security Architect](../../it-roles-architecture/references/security-architect.md) | defines security controls and residual security risks | security architecture and control requirements | Controls trace to risks and objectives |
| 3 | [Operational and Technology Resilience Architect](../../it-roles-architecture/references/operational-and-technology-resilience-architect.md) | tests the design against failure domains, impact tolerances and recovery paths | resilience architecture and validation scenarios | Resilience claims identify dependencies, failure domains and validation method |
| 4 | [Site Reliability Engineer](../../it-roles-infrastructure-cloud-and-operations/references/site-reliability-engineer.md) | defines SLOs, observability, alerting and operability signals | SLO/monitoring design and runbook requirements | Alerts are actionable and every SLO has a data source |
| 5 | [Service Transition and Operational Readiness Manager](../../it-roles-service-management-and-support/references/service-transition-and-operational-readiness-manager.md) | assembles and assesses operational acceptance evidence | operational readiness assessment and evidence pack | Every readiness criterion is pass/fail/waived with evidence and owner |
| 6 | [Change Manager](../../it-roles-service-management-and-support/references/change-manager.md) | checks the production change path and risk-class approval | change authorisation decision | Change risk and readiness evidence match the approval route |
| 7 | [IT Service Owner](../../it-roles-executive-and-leadership/references/it-service-owner.md) | accepts service ownership and residual operational risk | service acceptance | Support ownership, SLOs and residual risks are explicitly accepted |

## Operating this chain

Read the linked role reference before acting as a step and use the operator agent declared for that role's tool tier. A hand-off is complete only when the receiving step applies the stated gate and accepts the evidence. Failed gates remain explicit; they are not converted into assumptions simply to preserve a milestone.

<!-- BEGIN workflow-applicability -->
## Context and mechanism applicability

Use the actual bounded request, current environment and decision rights to select one applicable mechanism variant. Unknown applicability remains pending; the routing record grants no authority.

**Invariant outcomes:**

- The receiving service organisation explicitly accepts an evidenced, supportable and recoverable service.
- Retain source-version traceability, accountable receiving duties and every applicable existing gate.

| Context | Mechanisms | Required evidence |
| --- | --- | --- |
| new-service | Establish complete receiving operations evidence | Runbooks, monitoring, access, recovery and support rehearsal |
| existing-service-delta | Assess affected readiness and dependencies while reusing unchanged approved evidence | Exact design delta, impact and current evidence references |
| zero-trust-migration | Enterprise Zero Trust transformation of an existing estate | Business mandate, versioned domain inventory, independent maturity and gap assessment, traceable target architecture, dependency-aware waves and independently measured effectiveness and reversal. |
| zero-trust-greenfield | Requirements-led Zero Trust design | Attributable business requirements, applicable domain designs and independent verification of design coverage. |
| zero-trust-assessment | Independent Zero Trust enterprise estate assessment | Commissioned domain and capability scope, documented and implemented control distinctions, demonstrated effectiveness, evidence gaps and prioritized measurable remediation. |
| terraform-readiness | Terraform implementation and promotion readiness | Versioned configuration, state topology, reviewed immutable plan and bounded recovery evidence. |
| aws-greenfield | AWS infrastructure greenfield | Validate the organization, organizational unit, account and Region against requirements and placement constraints and record independent receiving evidence. |
| aws-migration | AWS infrastructure migration | Validate the organization, organizational unit, account and Region against on-premises inventory, dependency observations and migration constraints and record independent receiving evidence. |
| aws-assessment | AWS infrastructure assessment | Validate the organization, organizational unit, account and Region against independent commission, exact current inventory and evidence coverage and record independent receiving evidence. |
| azure-greenfield | Microsoft Azure infrastructure greenfield | Validate the tenant, management group, subscription and region against requirements and placement constraints and record independent receiving evidence. |
| azure-migration | Microsoft Azure infrastructure migration | Validate the tenant, management group, subscription and region against on-premises inventory, dependency observations and migration constraints and record independent receiving evidence. |
| azure-assessment | Microsoft Azure infrastructure assessment | Validate the tenant, management group, subscription and region against independent commission, exact current inventory and evidence coverage and record independent receiving evidence. |
| google-cloud-greenfield | Google Cloud infrastructure greenfield | Validate the organization, folder, project and location against requirements and placement constraints and record independent receiving evidence. |
| google-cloud-migration | Google Cloud infrastructure migration | Validate the organization, folder, project and location against on-premises inventory, dependency observations and migration constraints and record independent receiving evidence. |
| google-cloud-assessment | Google Cloud infrastructure assessment | Validate the organization, folder, project and location against independent commission, exact current inventory and evidence coverage and record independent receiving evidence. |

Return failed readiness criteria to the accountable design/platform/support owner before the change decision. Stop go-live for unowned critical readiness gaps or absent required change authority. Accept operational responsibility with explicit residual risks or defer activation with owned remediation. Mechanism selection is not a waiver of security, legal or acceptance obligations.

**Entry information (selected once per actual context version):**

- Versioned solution and measurable quality requirements
- Receiving service owner and support model
- Risk, resilience and readiness criteria

Select intake and mechanism variant once per actual context version. Carry the reviewed record by versioned evidence reference. Reuse unchanged evidence; recheck mutable prerequisites only at the action they govern. A new context version requires its own relevant review, not reconstruction of historical work.

**Continuation, rework, stop and exit:**

- **continue** — The current handoff criteria and applicable prerequisites are satisfied. Continue to the registered receiving duty with exact output and evidence references.
- **rework** — A current criterion fails or required information changes. Return failed readiness criteria to the accountable design/platform/support owner before the change decision.
- **stop** — An applicable authority, legal, safety or mandatory-control boundary forbids the effect. Stop go-live for unowned critical readiness gaps or absent required change authority.
- **exit** — The bounded outcome is accepted or the entitled owner rejects, cancels or defers the scope. Accept operational responsibility with explicit residual risks or defer activation with owned remediation.

**Bounded paths and scope:**

New-service and changed-service readiness share evidence types; unchanged valid platform evidence is referenced rather than re-executed.

| Selected path | Applicable stages | Terminal stage |
| --- | --- | ---: |
| new-service | 1, 2, 3, 4, 5, 6, 7 | 7 |
| existing-service-delta | 1, 2, 3, 4, 5, 6, 7 | 7 |
| zero-trust-migration | 1, 2, 3, 4, 5, 6, 7 | 7 |
| zero-trust-greenfield | 1, 2, 3 | 3 |
| zero-trust-assessment | 1, 2, 3 | 3 |
| terraform-readiness | 1, 2, 3 | 3 |
| aws-greenfield | 1, 2, 3, 4 | 4 |
| aws-migration | 1, 2, 3, 4 | 4 |
| aws-assessment | 1, 2, 3 | 3 |
| azure-greenfield | 1, 2, 3, 4 | 4 |
| azure-migration | 1, 2, 3, 4 | 4 |
| azure-assessment | 1, 2, 3 | 3 |
| google-cloud-greenfield | 1, 2, 3, 4 | 4 |
| google-cloud-migration | 1, 2, 3, 4 | 4 |
| google-cloud-assessment | 1, 2, 3 | 3 |

A path with a separate mechanism requires that explicit mechanism selection in the versioned intake record. Unknown selection remains pending. Later out-of-scope stages cannot claim acceptance; a terminal exit still needs the registered exact-scope authority.
<!-- END workflow-applicability -->

<!-- BEGIN workflow-operator-guidance -->
## Zero Trust and cloud readiness

Select `zero-trust-migration` for a transformation of an existing estate,
`zero-trust-greenfield` for requirements-led design, or
`zero-trust-assessment` for independent assessment of an existing estate.
These paths use professional guidance from NIST SP 800-207 (resource-oriented
architecture), SP 800-207A (cloud-native application access control in hybrid
and multi-cloud environments), SP 1800-35 (implementation examples), and
CISA Zero Trust Maturity Model 2.0 (five pillars and cross-cutting capabilities).
Determine applicability to the specific organization and jurisdiction. Retain
SABSA business attributes, requirements, risk rationale and evidence traceability.

For migration, establish the business mandate, critical services, current
organizational and technical inventory, and versioned policy and dependency
baseline. Cover identity, devices, networks, applications and workloads, and
data, including visibility, analytics, orchestration, governance and assurance.
Distinguish observed, approved, proposed target and unresolved communications.
Reuse the independent `zero-trust-assessment` and
[network segmentation assessment](network-security-segmentation-assessment.md)
outputs, including actual zones, stage separation, approved-flow comparisons,
firewall enforcement limitations and exceptions. Retain necessary segmentation
and defense-in-depth as resource-oriented access decisions evolve.

Integrate specialist designs through the Security Architect, with a requirement
and business-attribute traceability matrix linking policy decisions, enforcement,
owners and measurable criteria. Include an owned operating model and risk-based
roadmap. Network, identity, device, application, cloud and data engineering
contribute bounded wave candidates, representative pilots, coexistence,
exception expiry, continuity limits, monitored enforcement and recovery plans.
Use observation or simulation where appropriate. Route unresolved dependencies
and failed acceptance criteria to accountable owners; hold affected waves until
evidence and decisions permit continuation.

The baseline's `verification_scope` includes exact `allowed_flow_ids`,
`denied_flow_ids`, `dependency_ids` and `reversal_limit_seconds`. Use scenario
identifiers for resource access as well as network flows. Carry that scope
through target, candidate and independent observations. Evidence must cover
each required allow, deny and dependency scenario and measured reversal against
the declared limit. Separate independent control verification from design and
implementation. The readiness receiver evaluates operational ownership,
monitoring, residual risks, and the next-wave criteria. Actual activation and
post-change verification use the applicable production-change process and
human authority. Continue monitoring, exception review and improvement after
handoff.

For `zero-trust-assessment`, establish the commissioned domain and capability
scope and assessed revision. Distinguish the documented target, implemented
controls, observed enforcement, demonstrated effectiveness, missing or
inconclusive evidence, and residual risk. Record maturity per applicable
capability against stated criteria, with evidence, limitations and justified
exclusions. Avoid an unexplained aggregate score. Link improvement priorities
to owners, risks, source observations and measurable acceptance criteria.
Greenfield uses the same domains and business traceability, with independent
assessment of design coverage and explicit limits on effectiveness claims.

The `terraform-readiness` path binds the saved plan digest to its target,
environment, source version, toolchain and state identity. Protect the saved
plan and state as sensitive. Replan after relevant drift or an input change.
Identify the selected Terraform or OpenTofu edition and licensing separately.

The `aws-*`, `azure-*` and `google-cloud-*` variants distinguish
`greenfield`, `migration` and `assessment`. Pin the exact hierarchy,
placement, identity, connectivity, policy, logging, data residency, recovery
and operating model. For migration, capture the on-premises dependencies and
continuity requirements. For assessment, compare intended controls with
observed evidence under an independent receiving duty.

- [NIST SP 800-207 Zero Trust Architecture](https://doi.org/10.6028/NIST.SP.800-207)
- [NIST SP 800-207A Cloud-Native Application Access Control](https://doi.org/10.6028/NIST.SP.800-207A)
- [NIST SP 1800-35 Implementing a Zero Trust Architecture](https://doi.org/10.6028/NIST.SP.1800-35)
- [CISA Zero Trust Maturity Model 2.0](https://www.cisa.gov/resources-tools/resources/zero-trust-maturity-model)
- [Terraform state locking](https://developer.hashicorp.com/terraform/language/state/locking)
- [OpenTofu documentation](https://opentofu.org/docs/intro/)
<!-- END workflow-operator-guidance -->
