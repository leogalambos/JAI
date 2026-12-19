# ITSM platform and configuration assurance

## Trigger

An accountable service or process owner requests ITSM platform implementation or migration planning, CMDB quality assessment, integration assurance or periodic configuration and control review.

## Intended outcome

A scoped, independently reviewed ITSM platform, configuration or integration evidence pack with an attributable human disposition, accountable remediation and operational handoff.

<!-- BEGIN workflow-operator-guidance -->
## Running this workflow: operator and implementer boundary

The workflow qualifies supplied evidence and controlled
synthetic results. In Lite, prepare assessments, design proposals, criteria,
remediation and referrals to accountable implementers and reviewers. Native
host permissions and separate current authority govern execution; the workflow
itself authorizes no live operations.

## Select the bounded assignment

- `platform-implementation-or-migration` covers current-state process and
  platform assessment, target design, configuration and interface design,
  migration recommendations, qualification and readiness handoff.
- `cmdb-quality-assessment` covers service dependencies, configuration-data
  quality and accountable remediation. Retain the exact source inventory and
  the unverified scope in the assessment denominator.
- `integration-automation-assurance` covers the scoped integration design and
  evidence of automation behaviour, including adverse events and recovery.
- `periodic-control-review` starts with a currently accepted control or
  configuration baseline and the operating period. Material changes trigger
  affected requalification through the appropriate design path.

Select the path once for its actual scope. An assignment may contain several
related work packages. Use separate scoped evidence and reference common
approved inputs.

## Responsible producers and review

The Business Analyst gathers requirements with the IT Service Owner, process
owners, Service Catalogue Manager, Service Level Manager and SIAM Manager as
applicable. These owners retain the definition, acceptance and governance of
their respective processes and services. The Solution Architect owns the target
architecture, including reviewed security and resilience requirements.

Activate the ITSM Platform Specialist for platform and configuration engineering,
the CMDB and Service Mapping Specialist for configuration-data quality and
relationships, and the ITSM Integration and Automation Specialist for integration
architecture and automation design. Use the applicable product profile only
after confirming the product scope, version, edition, deployment model,
entitlements and official documentation. Native handoffs retain the exact
registered professional base roles: Platform Engineer, Configuration Manager
and Integration Architect. Direct specialist use at these endpoints requires
an eligible reviewed compatibility enrollment; otherwise supply a versioned
specialist evidence record to the corresponding base role and record its
reviewed disposition. Record the actual producer, assignment scope, selected
profile if applicable, source revisions, evidence and its limits. If the base
role supplies method evidence directly, record that producer and its evidence
in the handoff's specialist evidence record field. For product-independent
work or unavailable product guidance, record the no-applicable-profile or
pending-applicability status in the profile reference field; unsupported
product-specific claims remain pending.

Test management assesses qualification independently of the design and
implementation producer. The Service Transition and Operational Readiness
Manager coordinates the evidence pack; the Internal IT Auditor independently
assesses the exact pack. The named human authority records its disposition,
including acceptance limited to advisory use, further qualification, rejection
or deferral. No missing test, unverified relationship or pending approval can
be converted to a production readiness claim. Preserve open findings and
refer them to accountable owners.

## Required inputs and evidence

- Mandate, intended use, service and supplier boundaries, process ownership,
  current maturity and requirements, baseline and quality criteria.
- Product/version/edition/deployment evidence and applicable entitlements;
  architecture, service inventory, authoritative source matrix, configuration
  exports and approved relationship records as applicable.
- Scoped interface inventory, message contracts, identity mapping, event
  correlation and status semantics, privileges, audit records, supplied tests
  and operating observations. Record unavailable evidence and unsupported
  mechanisms explicitly.
- Scope-specific requirements-to-evidence mapping, acceptance criteria,
  qualification observations and remediation actions, owners and dependencies.

CMDB evidence should preserve four categories: observed infrastructure,
approved configuration, inferred dependencies and formally maintained service
relationships. Each relationship has a source, version or observation time,
owner, evidence and verification status. Keep a proposed association distinct
from an approved service relationship. Compute attribute completeness, duplicate,
stale and orphan records and verified relationships against declared populations
and sampling limits; report unknown denominators as incomplete evidence.

For integrations, qualify replay and duplicate suppression using stable
correlation and idempotency keys, permitted state transitions, retry and failure
recovery, access control, and provenance-aware loop detection. Include stale,
out-of-order, unauthorized and failed operations. A synthetic fixture establishes
only the tested behaviour and version. Retain the actual test limitations.

Send authorized delivery to [production change](production-change.md),
[migration and cutover](migration-and-cutover.md), [new service onboarding](new-service-onboarding.md)
and [enterprise release orchestration](enterprise-release-orchestration.md) as
applicable. Route process incidents to [incident to problem](incident-to-problem.md),
supplier handoffs to [SIAM multi-supplier](siam-multi-supplier.md) and retirement
to [service retirement and decommission](service-retirement-and-decommission.md).
Use their existing decision and acceptance gates. Record transfer scope and
acknowledgement; retain the finding until the responsible owner resolves it.

## Synthetic enterprise example

A fictional retailer operates Checkout and Returns. Monitoring observes both
applications contacting a shared database. The CMDB has a Checkout application
record but no verified database relationship for Returns, and two inventory
records may identify the same database. The approved service relationship
register covers Checkout only. The Configuration Manager reconciles the
inventory identifiers and records the observed contact, suspected duplicate,
inferred dependency and approved Checkout relationship separately. Returns
impact analysis remains incomplete until its owner validates the relationship.

The Integration Architect proposes an alert-to-incident design. Synthetic events
include an identical replay, an older status update and an event emitted by an
incident update. Qualification checks that each produces the intended result
without duplicate incidents, status regression or circular automation. An
unexpected missing incident or unknown product entitlement stays an open
criterion. The independent evidence review assigns remediation and specifies
which scope can be accepted for advisory use. The named owner can accept the
assessment and commission validation; separate change and readiness workflows
must authorize any platform implementation or production activation.
<!-- END workflow-operator-guidance -->

<!-- BEGIN workflow-applicability -->
## Context and mechanism applicability

Use the actual bounded request, current environment and decision rights to select one applicable mechanism variant. Unknown applicability remains pending; the routing record grants no authority.

**Invariant outcomes:**

- A scoped, independently reviewed ITSM platform, configuration or integration evidence pack with an attributable human disposition, accountable remediation and operational handoff.
- Retain source-version traceability, accountable receiving duties and every applicable existing gate.

| Context | Mechanisms | Required evidence |
| --- | --- | --- |
| platform-implementation-or-migration | Assess and design introduction or migration of an enterprise ITSM platform | Current-state requirements mapping, target architecture, configuration and interface design, implementation and migration recommendations, qualification, independent review and handoff |
| cmdb-quality-assessment | Assess CI and service relationship quality within an existing platform | Scoped process requirements, authoritative-source and ownership mapping, measured quality and evidence qualification, remediation and independent disposition |
| integration-automation-assurance | Design or assess materially changed ITSM integrations and automation | Requirements mapping, applicable architecture, interface and automation design, controlled configuration plan, qualification and independent handoff |
| periodic-control-review | Assess operating evidence against an accepted ITSM control or configuration baseline | Current baseline, actual period results and drift, prioritized remediation and independent review and disposition |

Return missing evidence, unsupported applicability, stale or conflicting records and failed criteria to the accountable owners. Reuse unchanged scoped evidence and reassess material changes. Hold mandatory gaps, untrusted evidence or absent applicable human authority. Use supplied evidence and controlled synthetic fixtures. Planning and assessment grant no live integration, customer-system access, change or production acceptance authority. Bind the independently reviewed scope and actual human disposition to operating and remediation owners. Refer production changes, migration execution, onboarding, releases, incidents and supplier handoffs to their existing workflows. Preserve evidence limits and open findings. Mechanism selection is not a waiver of security, legal or acceptance obligations.

**Entry information (selected once per actual context version):**

- Bounded request, intended use, named process/service owners, applicable policies, human decision authority and allowed evidence scope
- Versioned inventory of services, configuration data, interfaces, process criteria and supplied evidence relevant to the selected path
- Actual product, release, edition, deployment model and entitlements where applicable; record unknowns
- Accepted configuration/control baseline and operating period for periodic review

Select intake and mechanism variant once per actual context version. Carry the reviewed record by versioned evidence reference. Reuse unchanged evidence; recheck mutable prerequisites only at the action they govern. A new context version requires its own relevant review, not reconstruction of historical work.

**Continuation, rework, stop and exit:**

- **continue** — The current handoff criteria and applicable prerequisites are satisfied. Continue to the registered receiving duty with exact output and evidence references.
- **rework** — A current criterion fails or required information changes. Return missing evidence, unsupported applicability, stale or conflicting records and failed criteria to the accountable owners. Reuse unchanged scoped evidence and reassess material changes.
- **stop** — An applicable authority, legal, safety or mandatory-control boundary forbids the effect. Hold mandatory gaps, untrusted evidence or absent applicable human authority. Use supplied evidence and controlled synthetic fixtures. Planning and assessment grant no live integration, customer-system access, change or production acceptance authority.
- **exit** — The bounded outcome is accepted or the entitled owner rejects, cancels or defers the scope. Bind the independently reviewed scope and actual human disposition to operating and remediation owners. Refer production changes, migration execution, onboarding, releases, incidents and supplier handoffs to their existing workflows. Preserve evidence limits and open findings.

**Bounded paths and scope:**

Select platform implementation or migration for a broad target design and implementation plan; CMDB quality assessment for configuration-data and service mapping evidence; integration automation assurance for scoped interface and process automation engineering. Periodic control review requires a current accepted baseline and an identified operating period. Product scope supplements method selection; unsupported or unknown deployment facts remain pending.

| Selected path | Applicable stages | Terminal stage |
| --- | --- | ---: |
| platform-implementation-or-migration | 1, 2, 3, 4, 5, 6, 7, 8, 9 | 9 |
| cmdb-quality-assessment | 1, 3, 6, 7, 8, 9 | 9 |
| integration-automation-assurance | 1, 2, 4, 5, 6, 7, 8, 9 | 9 |
| periodic-control-review | 10, 8, 9 | 9 |

A path with a separate mechanism requires that explicit mechanism selection in the versioned intake record. Unknown selection remains pending. Later out-of-scope stages cannot claim acceptance; a terminal exit still needs the registered exact-scope authority.
<!-- END workflow-applicability -->

<!-- JAI:WORKFLOW-DIAGRAM:START -->
<div class="ai-workflow-overview">
<ol class="ai-workflow-steps" role="list" aria-label="ITSM platform and configuration assurance workflow steps">
<li data-step="1"><span class="ai-workflow-step-number" aria-hidden="true">1</span><div><strong>Business Analyst</strong><p>Assess the current service management processes, services, stakeholders and supplier boundaries against the agreed mandate. Map process requirements, maturity gaps and acceptance criteria to the platform scope.</p></div></li>
<li data-step="2"><span class="ai-workflow-step-number" aria-hidden="true">2</span><div><strong>Solution Architect</strong><p>Compare feasible target platform options with architectural, security, service, licensing, deployment, supplier and continuity constraints. Record applicable product profile and design decisions.</p></div></li>
<li data-step="3"><span class="ai-workflow-step-number" aria-hidden="true">3</span><div><strong>Configuration Manager</strong><p>Assess the CMDB and service model against source inventory, ownership and approved configuration. Identify quality gaps, authoritative sources and remediation. Review versioned specialist evidence where assigned separately.</p></div></li>
<li data-step="4"><span class="ai-workflow-step-number" aria-hidden="true">4</span><div><strong>Integration Architect</strong><p>Design the scoped interface and automation contracts with process owners and supplier teams. Review versioned specialist design evidence where assigned separately.</p></div></li>
<li data-step="5"><span class="ai-workflow-step-number" aria-hidden="true">5</span><div><strong>Platform Engineer</strong><p>Specify proposed platform configuration, controlled implementation and reversible migration or integration work packages. Review versioned specialist engineering evidence where assigned separately.</p></div></li>
<li data-step="6"><span class="ai-workflow-step-number" aria-hidden="true">6</span><div><strong>Test Manager</strong><p>Independently assess the exact supplied evidence and controlled fixture results against scoped acceptance criteria. Record untested cases and residual limitations.</p></div></li>
<li data-step="7"><span class="ai-workflow-step-number" aria-hidden="true">7</span><div><strong>Service Transition and Operational Readiness Manager</strong><p>Consolidate the exact scoped assessment, design and qualification evidence into handoff recommendations with prioritized actions, owners, recovery and readiness criteria.</p></div></li>
<li data-step="8"><span class="ai-workflow-step-number" aria-hidden="true">8</span><div><strong>Internal IT Auditor</strong><p>Independently examine the exact readiness or periodic review dossier, source reliability, control criteria, limitations and accountable ownership.</p></div></li>
<li data-step="9"><span class="ai-workflow-step-number" aria-hidden="true">9</span><div><strong>Named authority</strong><p>Record the exact human disposition of the independently reviewed advisory scope or qualified evidence and the operating owner handoff.</p></div></li>
<li data-step="10"><span class="ai-workflow-step-number" aria-hidden="true">10</span><div><strong>Continual Improvement Manager</strong><p>Assess the operating period against the accepted baseline, process outcomes, CMDB quality, integration reliability and exceptions. Prioritize improvements and affected requalification.</p></div></li>
</ol>
</div>

[Open the full-size workflow diagram](../assets/diagrams/workflow-itsm-platform-and-configuration-assurance.svg). Use the applicable path table for the sequence, including variant-only stages.
<!-- JAI:WORKFLOW-DIAGRAM:END -->

## Workflow steps and gates

| Step | Producer | Activity | Handoff | Receiving gate |
| --- | --- | --- | --- | --- |
| 1 | Business Analyst | Assess the current service management processes, services, stakeholders and supplier boundaries against the agreed mandate. Map process requirements, maturity gaps and acceptance criteria to the platform scope. | ITSM platform assessment and process-to-platform requirements mapping | Scope, policy, evidence revisions, process owners, requirements and actual maturity gaps are attributable. Product adoption alone cannot demonstrate process effectiveness. |
| 2 | Solution Architect | Compare feasible target platform options with architectural, security, service, licensing, deployment, supplier and continuity constraints. Record applicable product profile and design decisions. | target ITSM architecture and decision records | The design maps approved requirements, service and information boundaries, access segregation, audit retention and continuity to applicable product capabilities. Unsupported or unknown product applicability remains pending. |
| 3 | Configuration Manager | Assess the CMDB and service model against source inventory, ownership and approved configuration. Identify quality gaps, authoritative sources and remediation. Review versioned specialist evidence where assigned separately. | CMDB data quality assessment, relationship and service mapping, and improvement plan | Classification, CI/asset identity, data quality denominators and relationship evidence are traceable. Observed infrastructure and inferred dependencies are distinguished from approved configuration and formally maintained service relationships. Unverified inference remains provisional. Reference the versioned specialist evidence record and base-role disposition if a specialist contributed separately; otherwise record the actual base-role producer and its method evidence. |
| 4 | Integration Architect | Design the scoped interface and automation contracts with process owners and supplier teams. Review versioned specialist design evidence where assigned separately. | integration architecture, interface inventory and automation design | Source authority, identities, mapping, correlation, idempotency, duplicate suppression, status synchronization, loop prevention, failure and retry handling, permissions and audit trails have testable criteria and accountable owners. Reference the versioned specialist evidence record and base-role disposition if a specialist contributed separately; otherwise record the actual base-role producer and its method evidence. |
| 5 | Platform Engineer | Specify proposed platform configuration, controlled implementation and reversible migration or integration work packages. Review versioned specialist engineering evidence where assigned separately. | platform capabilities, configuration plan and guardrails | Configuration recommendations trace to approved requirements and applicable product constraints. Proposed changes, supplied observations and synthetic qualification are labelled distinctly. Any implementation requires separate applicable authority and tested recovery. Reference the versioned specialist evidence record and base-role disposition if a specialist contributed separately; otherwise record the actual base-role producer and its method evidence. Record the selected product profile reference where applicable or the explicit no-applicable-profile or pending-applicability disposition; product selection is optional for product-independent design. |
| 6 | Test Manager | Independently assess the exact supplied evidence and controlled fixture results against scoped acceptance criteria. Record untested cases and residual limitations. | qualification and coverage assessment | Actual observations and positive and negative results trace to exact criteria and tested versions. Missing, stale, contradictory or unauthorized mandatory evidence blocks qualification. Draft designs and planned tests cannot establish production readiness. |
| 7 | Service Transition and Operational Readiness Manager | Consolidate the exact scoped assessment, design and qualification evidence into handoff recommendations with prioritized actions, owners, recovery and readiness criteria. | operational readiness criteria, handover and improvement recommendations | The dossier identifies qualified scope, open gaps, operating and process owners, supplier duties, support, metrics, review triggers and separate production authorization. For assessment-only scope, hand over remediation without claiming operational activation. |
| 8 | Internal IT Auditor | Independently examine the exact readiness or periodic review dossier, source reliability, control criteria, limitations and accountable ownership. | independent assurance report | A distinct reviewer records evidence revisions, scope, independence, assessed criteria, findings, limitations and verdict. Mandatory failures are referred to the accountable producers. |
| 9 | Named authority | Record the exact human disposition of the independently reviewed advisory scope or qualified evidence and the operating owner handoff. | formal disposition and accountable handoff | The actual named human decision binds reviewed evidence, exact scope, conditions, owners and referrals. Separate change, process, risk and production acceptance authority remains required where applicable. |
| 10 | Continual Improvement Manager | Assess the operating period against the accepted baseline, process outcomes, CMDB quality, integration reliability and exceptions. Prioritize improvements and affected requalification. | periodic maturity and improvement review | The current accepted baseline, operating period, actual measurements and unresolved evidence gaps are attributable. Material changes trigger affected reassessment and each action has an accountable owner. |
