# Plan an enterprise Zero Trust transformation

A fictional regulated payments organization, Northbank Services, operates two
on-premises data centers, Azure-hosted customer services and AWS-hosted
analytics. Staff and suppliers access services from multiple locations. Its
production, test and development environments are separated into user,
application, data, management and shared-service security zones. A legacy
settlement application uses a shared service account and a fixed database
protocol. The board wants to reduce unauthorized access and lateral movement
while preserving settlement continuity and the confidentiality of customer data.

This teaching case follows the existing
[design to operational readiness](../../workflow-library/design-to-operational-readiness.md#zero-trust-and-cloud-readiness)
workflow. It uses `zero-trust-assessment` for independent baseline assessment
and `zero-trust-migration` for target design and readiness. The example records
illustrative evidence and decisions for a fictional estate. It involves no
executed production change, real client evidence or actual acceptance.

## 1. Commission the assessment and establish the baseline

The sponsor commissions a bounded assessment of settlement, customer service
and analytics. The service owners define business attributes and indicative
acceptance criteria, including authorized access, confidentiality, traceability
and availability. The risk owner determines applicable legal and contractual
obligations. NIST and CISA publications provide professional guidance; their
applicability is determined for this engagement.

## Run this scenario in the provider CLI

Ask JAI in either JAI-enabled Claude Code or Codex CLI, or adapt the same
request to a supported Lite advisory setup. Use authorized supplied evidence.
The operator controls evidence custody; actual implementation and independent
verification follow the eligible native and human authority routes.

```text
Use design-to-operational-readiness, path zero-trust-assessment, for the
fictional Northbank estate. Review the supplied inventory and existing policy
independently across identity, devices, networks, applications and workloads,
and data. Identify evidence coverage and unresolved dependencies. Trace gaps
to the business attributes, owners and measurable improvement criteria.
```

The initial versioned baseline `NB-B1` covers the following scoped inventory.
Each entry in the actual assessment would carry exact identifiers, owners,
location, identity and resource bindings, evidence source, observation period,
confidence and coverage gaps. These illustrative entries use a 30-day observation
window, with a separate month-end settlement exercise still outstanding.

| Domain | Example inventory / source evidence | Initial finding |
| --- | --- | --- |
| Identity | Workforce directory, supplier accounts, privileged administrators, settlement service account; directory and access-review export | Workforce MFA policy exists; supplier expiry and non-human identity ownership incomplete. |
| Devices | Managed laptops, build runners, supplier-managed endpoints; asset and endpoint telemetry | Posture visibility covers managed laptops; supplier device posture unproven. |
| Networks | On-premises zones, Azure virtual networks, AWS VPCs, hybrid links, shared DNS and management networks; approved zone policy, firewall exports and flow logs | Configured stage separation has an exception; some encrypted tunnels lack resource-level observation. |
| Applications and workloads | Customer API in Azure, settlement service and database on-premises, AWS analytics ingestion; service inventory, identity binding and application traces | Legacy shared account lacks workload-specific attribution; API authenticates users but downstream authorization evidence is incomplete. |
| Data | Settlement records, customer identifiers, analytics extracts; classification register and access logs | Restricted settlement data has an owner; analytics retention enforcement and access-log completeness unproven. |

Use [network security segmentation assessment](../../workflow-library/network-security-segmentation-assessment.md)
with the approved zone taxonomy, stage rules, enforcement inventory, allowed
communication matrix and available route and firewall evidence. Carry its
versioned coverage, deviations and unresolved assignments into `NB-B1`.
The [method reference](../../reference/network-segmentation-methods.md)
explains how to interpret configured and observed traffic evidence. Keep
segmentation and stage isolation as defense-in-depth while moving access
policy toward named subjects, resources and contextual authorization.

| Dependency | Observed | Approved current policy | Proposed target | Disposition |
| --- | --- | --- | --- | --- |
| F1 workforce to Azure customer API | HTTPS during working hours | Named staff group to API | User identity and managed posture, application authorization | Pilot with representative staff. |
| F2 settlement service to on-premises database | Fixed database protocol, shared account | Approved named service path | Service-specific identity and resource policy through constrained enforcement | Investigate protocol compatibility before migration. |
| F3 dev runner to production data zone | Seen in flow logs | No matching approval located | Deny unless a separately approved bounded requirement is established | Investigate; observation alone grants no permission. |
| F4 AWS ingestion to shared DNS | Seen in sampled flow logs | Approved resolver dependency | Workload-bound route and DNS policy | Preserve continuity and test resolver failure. |
| F5 supplier endpoint to management gateway | Sporadic encrypted sessions | Time-limited maintenance access | Named supplier identity, posture or isolated broker, recorded session | Confirm device coverage and expiry. |
| F6 on-premises batch to AWS analytics | Unknown at month-end | Policy coverage unresolved | Pending classification and data-owner decision | Hold dependent wave pending evidence. |

## 2. Assess capability and agree improvement priorities

The independent assurance duty records the documented policy, implementation,
observed enforcement and effectiveness evidence separately for each applicable
capability. This example uses CISA maturity descriptors (Traditional, Initial,
Advanced, Optimal) as reference anchors per capability. A level requires evidence
of its applicable characteristics; absent evidence leaves the rating open.
The following illustrative partial assessment has no overall average.

| Capability | Documented / implemented | Enforcement and effectiveness evidence | Assessment / priority |
| --- | --- | --- | --- |
| Workforce authentication | MFA documented and deployed for employees | Sampled successful MFA events; bypass and recovery scenarios pending | Initial, provisional within workforce scope; test bypass and recovery. |
| Device-based access | Managed-device policy documented; subset enrolled | Managed posture claims observed; unmanaged/supplier denial evidence missing | Undetermined; establish device coverage. |
| Network resource boundaries | Zone policy and regional firewall rules configured | F3 discrepancy and month-end blind spot | Traditional for fixed zone-based scope; resolve unauthorized path and verify scope. |
| Workload authentication | Target service identity documented; legacy shared account still used | Shared account events observed; per-workload deny tests absent | Traditional for the legacy workload; pilot replacement. |
| Sensitive data access | Classification and group rules exist | Restricted-resource authorization and retention outcomes inconclusive | Undetermined; evidence collection and data-owner decision. |

Cross-domain review covers telemetry attribution and correlation, policy
versioning and orchestration, governance and exceptions, independent testing,
service monitoring and evidence custody. The assurance report records subject
revision, criteria, evidence, coverage, confidence, residual risk and remedial
owner. An owner may accept or defer risk under the applicable human authority.

## 3. Design the enterprise target and trace policy

Use `zero-trust-migration` with `NB-B1`, the independent assessment and the
specific improvement priorities. The Security Architect coordinates the design
with IAM, network, cloud, endpoint, application, data and operations specialists.
The SABSA business attributes and the service risk model inform policy and
architecture traceability. The target architecture records trust boundaries,
resource identities, decision and administration functions, enforcement points,
telemetry, control ownership, availability dependencies and recovery behavior.

| Requirement / attribute | Policy decision | Enforcement and evidence | Accountable owner |
| --- | --- | --- | --- |
| R1 customer confidentiality | Allow staff to specific customer resources only with eligible identity, context and posture | Identity policy plus gateway and application permission check; authorized/unauthorized resource tests and correlated decision logs | Customer service owner |
| R2 settlement integrity | Allow only the assigned settlement workload to the production database | Workload identity, constrained zone path and database authorization; wrong-workload and cross-stage deny tests | Settlement service owner |
| R3 data protection and retention | Permit classified analytics inputs only to eligible ingestion and processing resources | Data policy, workload authorization, encryption and retention enforcement; access-denial and disposal evidence | Data owner |
| R4 availability | Preserve essential resolver and settlement dependencies; bound policy-service failures | Resilient policy services and monitored dependencies; recovery and reversal exercises | Operations owner |
| R5 supplier accountability | Permit authorized maintenance only within the approved window and resource scope | Named identity, isolated gateway, approval expiry and session audit; expired-access and out-of-scope deny tests | Supplier access owner |

The operating model makes policy owners responsible for criteria, engineering
teams responsible for controlled implementation, service operations responsible
for monitoring and recovery, risk owners responsible for exception disposition,
and independent assurance responsible for evaluating evidence of effectiveness.
Change authority remains with the entitled human decision owner. The design
specifies policy behavior when required signals or policy services are unavailable,
with documented availability trade-offs and explicitly owned emergency access.

## 4. Prioritize a dependency-aware migration roadmap

Prepare bounded wave plans and measurable acceptance criteria. A candidate
rehearsal binds the versioned baseline, policy design, candidate and exact
required allowed/denied access, dependency and reversal scenarios. A proposed
wave can be deferred independently. Production change uses the separate
applicable change authority and approved change procedure.

| Wave | Scope and dependencies | Representative pilot / illustrative acceptance and reversal |
| --- | --- | --- |
| W0 discovery and visibility | Complete service and identity ownership, stage assignments, policy decision logs and F6 month-end coverage | Observe without enforcement in approved scope; reconcile known critical services and identify unclassified dependencies. No access-policy activation. |
| W1 workforce and supplier access | W0 identity ownership and telemetry; managed and unmanaged device policy | Customer API staff, remote users, accessibility and supplier support cases. Required allowed and denied access tests pass with attributable logs; no loss of critical support. Halt on unauthorized granted access or unresolved service disruption; revert only the pilot policy to its approved baseline. |
| W2 workload and network boundaries | W0 dependency coverage, W1 identity foundation where shared; retain existing zone and stage rules | A non-production settlement replica, representative service accounts, DNS and management-plane dependencies. Test wrong workload, cross-stage deny, service failure and reversal. Legacy shared-account exception has bounded service path, monitoring, named owner and expiry. |
| W3 restricted data and cloud workloads | Classified data, F6 approved dependency, workload identities and demonstrated W2 coverage | Azure API to authorized data resource, AWS ingestion and analytics controls; verify permitted and prohibited read/write and retention enforcement. Hold data migration if ownership, dependency or control evidence is absent. |
| W4 staged expansion and operations | Independent acceptance of pilots; change and risk-owner decisions | Expand by criticality and service cohort. Validate operations runbooks, alarm attribution, supplier expiry, policy drift monitoring, recovery and exception removal at each receiving gate. |

For this teaching exercise the settlement owner proposes a maximum 60-second
reversal and a five-minute service interruption threshold for the pilot, subject
to actual service requirements and approval. The candidate defines the saved
configuration/policy references, disposition of in-flight sessions, reversal
responsibility, monitoring and independently measured recovery. For each pilot,
record observed results for every required allowed/denied scenario and critical
dependency, including unavailable-signal behavior. Use “not tested” or
“inconclusive” if evidence is missing. Halt if a mandatory criterion fails;
return to the appropriate owner for remediation and reassessment.

## 5. Verify, hand over and improve

The independent assurance report compares actual implemented controls and
observed enforcement against the exact reviewed candidate and criteria. It
includes effective access decisions, negative cases, dependency and service
continuity measurements, source evidence, coverage limits and residual risks.
The readiness receiver checks runbooks, escalation, monitoring, operational
ownership, emergency access, exception expiry and residual-risk treatment.
In this example F6 remains unresolved, so W3 cannot advance. The sponsor can
fund discovery and remediation while the owner holds the affected migration
scope. Actual activation requires the applicable production-change process.

Retain the assessment, current-state and dependency baseline, business-control
traceability, reference architecture, risk and exception register, roadmap,
wave plans, policy/enforcement map, acceptance and reversal plan, independent
verification report and operating model as versioned professional deliverables.
Use existing role output and workflow handoff contracts, with evidence references
linking those deliverables, and revisit affected decisions after material drift,
new resources, expired exceptions, incidents or changed requirements.
