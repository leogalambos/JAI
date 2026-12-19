# Enterprise application security integration and control assurance (SAST and SCA)

## Trigger

An application owner requests integration, qualification or periodic assurance of enterprise static application security testing or software composition analysis controls.

## Intended outcome

An independently reviewed, human-dispositioned application security control baseline with evidenced scope, protected delivery integration, accountable operations and remediation referrals.

<!-- BEGIN workflow-operator-guidance -->
## Running this workflow: operator and implementer boundary

Use the registered workflow path for draft planning and evidence assessment.
The operator supplies applicable scope, policy and actual evidence. Native
execution requires the applicable host permissions and separate current
authority. Implementation work proceeds under the assigned engineering role;
independent review and human disposition remain receiving duties. Lite
operators can prepare the same evidence pack and route requests to their
authorised implementation and assurance teams.

## Method selection and professional responsibilities

Select `sast-integration` or `sca-integration` for the introduction or material
requalification of the corresponding control. For an existing control, reuse the
exact unchanged implementation evidence and assess gaps against current criteria.
Select `sast-periodic-review` or `sca-periodic-review` to assess the operating
period against a currently accepted control baseline. A review discovering
material changes refers the affected scope to integration and qualification.
Where both methods apply, maintain separately scoped runs and findings. Common
mandates and unchanged implementation evidence may be reused by reference.

The Application Security Engineer owns method configuration and finding triage.
Activate the Static Application Security Testing Specialist or Software
Composition Analysis Specialist for the respective technical competence. Their
inherited professional deliverables remain the basis of engineering work. The
canonical governed handoff uses the exact registered base role contract. A
specialist assignment to that native endpoint requires the maintained reviewed
compatibility enrollment. If the specialist is assigned separately, supply a
versioned specialist evidence record to the Application Security Engineer at
stage 4. Identify the specialist assignment, method, product profile reference
when applicable, input revisions, scope, observations, findings and limits.
The base role reviews and records its disposition of the specialist input
under its existing professional contract. If a specialist is directly eligible
for the governed endpoint, record that producer and its actual method evidence.
Retain separate independent qualification and assurance. Product knowledge is
supplemental to method expertise.
For the SAST specialist, select product scope `sonarqube` to include the
SonarQube Server profile. For the SCA specialist, select `jfrog-xray` to include
the JFrog Xray profile. Apply product-specific guidance after confirming the product, version, edition, deployment model, entitlement and
applicable official vendor documentation. Record the selected guidance module
(`products/sonarsource/sonarqube/sast` or `products/jfrog/xray/sca`) separately
from the installed scanner settings. Other products can use the same path
with separately confirmed evidence. Use the existing [DAST control assurance](dast-control-assurance.md)
workflow for dynamic testing.

## Required inputs and evidence

- Exact application, repository, build, pipeline and artifact identities, scope,
  accountable owners, security policy and authority reference.
- Product profile and documentation applicable to the installed version and edition,
  versioned analysis settings and rules, coverage denominator, exclusions and
  complementary security controls.
- Source and build prerequisites for static analysis or resolved component and
  immutable artifact identities for composition analysis.
- Attributable reports, run status, validity and coverage evidence, protected gate
  observations, remediation references, exception policy and accountable risk owner.

For SAST, reconcile language, framework and module inventories with the analysis
scope and build requirements. Label partial and incremental results, validate the
baseline for absolute or new-code criteria, and distinguish security findings from
other code-quality findings. Retain the finding, triage justification, source
revision and rescan evidence. For SCA, reconcile direct and transitive resolved
components to the produced artifact and its digest, including supported binary
and container analysis where applicable. Record SBOM generation scope, licence
policy, vulnerability data provenance and remaining uncertainty. Detection of a
component alone does not establish runtime exposure or exploitability.

The Secure Delivery / DevSecOps Architect reuses the security architecture and
risk requirements to design the delivery control and contributes its existing
pipeline and software supply-chain assurance guidance. The Security Architect
retains responsibility for the security requirements and residual risks.

The CI/CD Platform Engineer owns the integration of evidence into the delivery
platform. Release engineering owns its protected decision interface. Test
management independently qualifies coverage and integration using supplied or
controlled synthetic evidence. The Control Owner consolidates and maintains the
operating record, the Internal IT Auditor independently reviews it and the named
human authority accepts the exact reviewed scope, subject to outstanding controls.
The workflow does not confer authority to scan live targets, change production,
accept risk or promote a release. Escalate missing authority or eligibility and
hold the affected action. Refer confirmed findings and retest/rebuild requests to
[vulnerability to remediation](vulnerability-to-remediation.md), retaining the
exact source or artifact reference and acknowledgement. Retain the original
technical finding and current time-bound exception separately from its disposition.

## Worked enterprise examples

**Static analysis:** A synthetic retail application has a Java service and a
TypeScript client in a monorepo. The inventory includes two build modules and
shared code. The team proposes SonarQube and confirms the deployed edition's
applicable analyzer and branch capabilities. Qualification records the analyzed
commit, module/build inputs, rule configuration, excluded generated code and
an independently expected coverage denominator. An incomplete module analysis
and a stale report are rejected by the protected evidence gate. A reviewed
security finding is referred for source remediation and rescanning. The auditor
reviews actual coverage and negative observations; an application owner accepts
only the evidenced scope with a runbook and periodic coverage review.

**Composition analysis:** A synthetic payments service produces a package and
container image. The team proposes JFrog Xray and confirms the installed product
and repository/build integration capabilities. The component inventory and SBOM
reference the exact image digest and record resolved direct and transitive
components, applicable licence policy and vulnerability data revision. Evidence
for another build cannot satisfy the gate. A detected library is triaged with
runtime and exploitability evidence separately. The remediation team rebuilds
and returns a new signed candidate and rescan evidence. Independent review and
human disposition bind the accepted control and exact scope. A subsequent change
to the supported ecosystems triggers affected requalification.
<!-- END workflow-operator-guidance -->

See the [application security product profiles](../reference/product-specializations.md)
and the [exact workflow output contracts](../reference/output-contracts/workflow-application-security-control-assurance.md).

<!-- BEGIN workflow-applicability -->
## Context and mechanism applicability

Use the actual bounded request, current environment and decision rights to select one applicable mechanism variant. Unknown applicability remains pending; the routing record grants no authority.

**Invariant outcomes:**

- An independently reviewed, human-dispositioned application security control baseline with evidenced scope, protected delivery integration, accountable operations and remediation referrals.
- Retain source-version traceability, accountable receiving duties and every applicable existing gate.

| Context | Mechanisms | Required evidence |
| --- | --- | --- |
| sast-integration | Introduce or materially requalify static application security testing | Mandate, repository and build scope, analysis configuration, protected integration, coverage and validity qualification, independent review and takeover |
| sca-integration | Introduce or materially requalify software composition analysis | Mandate, component and artifact scope, SBOM and policy evidence, protected integration, qualification, independent review and takeover |
| sast-periodic-review | Assess operation of a qualified SAST control | Accepted baseline, actual analysis scope, missed or invalid runs, finding and exception dispositions, independent review and human disposition |
| sca-periodic-review | Assess operation of a qualified SCA control | Accepted baseline, exact artifact and component coverage, vulnerability and licence policy operation, exceptions, independent review and human disposition |

Return missing evidence, unsupported scope and failed qualification to accountable owners. Reuse unchanged scoped evidence and requalify materially changed scope. Hold mandatory gaps, untrusted evidence or absent human authority. Use supplied evidence and authorised synthetic fixtures only. Workflow selection grants no live testing, production change or release authority. Bind the exact reviewed scope and human decision to operational ownership. Refer confirmed findings through vulnerability-to-remediation; keep unresolved findings and time-bound exceptions visible. Mechanism selection is not a waiver of security, legal or acceptance obligations.

**Entry information (selected once per actual context version):**

- Exact application and delivery scope, product version and edition, confirmed applicability, policy, control owner and human decision authority
- Versioned inventory, evidence and existing qualification if applicable

Select intake and mechanism variant once per actual context version. Carry the reviewed record by versioned evidence reference. Reuse unchanged evidence; recheck mutable prerequisites only at the action they govern. A new context version requires its own relevant review, not reconstruction of historical work.

**Continuation, rework, stop and exit:**

- **continue** — The current handoff criteria and applicable prerequisites are satisfied. Continue to the registered receiving duty with exact output and evidence references.
- **rework** — A current criterion fails or required information changes. Return missing evidence, unsupported scope and failed qualification to accountable owners. Reuse unchanged scoped evidence and requalify materially changed scope.
- **stop** — An applicable authority, legal, safety or mandatory-control boundary forbids the effect. Hold mandatory gaps, untrusted evidence or absent human authority. Use supplied evidence and authorised synthetic fixtures only. Workflow selection grants no live testing, production change or release authority.
- **exit** — The bounded outcome is accepted or the entitled owner rejects, cancels or defers the scope. Bind the exact reviewed scope and human decision to operational ownership. Refer confirmed findings through vulnerability-to-remediation; keep unresolved findings and time-bound exceptions visible.

**Bounded paths and scope:**

Select SAST for source analysis or SCA for component and artifact analysis. Select integration for new or materially changed control scope; periodic review references a currently accepted control baseline. Both methods applying to one application retain distinct scoped evidence. Product choice supplements the method; unknown product applicability remains pending.

| Selected path | Applicable stages | Terminal stage |
| --- | --- | ---: |
| sast-integration | 1, 2, 3, 4, 5, 6, 7, 8, 9 | 9 |
| sca-integration | 1, 2, 3, 4, 5, 6, 7, 8, 9 | 9 |
| sast-periodic-review | 10, 8, 9 | 9 |
| sca-periodic-review | 10, 8, 9 | 9 |

A path with a separate mechanism requires that explicit mechanism selection in the versioned intake record. Unknown selection remains pending. Later out-of-scope stages cannot claim acceptance; a terminal exit still needs the registered exact-scope authority.
<!-- END workflow-applicability -->

<!-- JAI:WORKFLOW-DIAGRAM:START -->
<div class="ai-workflow-overview">
<ol class="ai-workflow-steps" role="list" aria-label="Enterprise application security integration and control assurance (SAST and SCA) workflow steps">
<li data-step="1"><span class="ai-workflow-step-number" aria-hidden="true">1</span><div><strong>Named authority</strong><p>Record the application owner mandate, intended use, applicable policies, resources and permitted change scope.</p></div></li>
<li data-step="2"><span class="ai-workflow-step-number" aria-hidden="true">2</span><div><strong>Solution Architect</strong><p>Inventory applications, repositories, build and artifact boundaries, owners, delivery mechanisms and current controls. Compare integration options and decide readiness with the applicable constraints.</p></div></li>
<li data-step="3"><span class="ai-workflow-step-number" aria-hidden="true">3</span><div><strong>Secure Delivery / DevSecOps Architect</strong><p>Translate security architecture and risk requirements into the delivery control design, policy, evidence interface, exception governance, qualification criteria and protected delivery decisions.</p></div></li>
<li data-step="4"><span class="ai-workflow-step-number" aria-hidden="true">4</span><div><strong>Application Security Engineer</strong><p>Prepare the applicable method profile, configuration and tuning with the approved scope and product documentation. Where a specialist is assigned separately, consume the versioned specialist evidence record and record the accountable base-role disposition.</p></div></li>
<li data-step="5"><span class="ai-workflow-step-number" aria-hidden="true">5</span><div><strong>CI/CD Platform Engineer</strong><p>Integrate control evidence into governed build, review, repository and release paths within approved change scope. Coordinate protected gate ownership and recovery with release engineering.</p></div></li>
<li data-step="6"><span class="ai-workflow-step-number" aria-hidden="true">6</span><div><strong>Test Manager</strong><p>Independently qualify method coverage, validity, integration and gate effectiveness against the design using controlled fixtures and supplied attributable evidence.</p></div></li>
<li data-step="7"><span class="ai-workflow-step-number" aria-hidden="true">7</span><div><strong>Control Owner</strong><p>Consolidate exact design, configuration, integration and qualification records with coverage gaps, exceptions, support, metrics and lifecycle responsibilities.</p></div></li>
<li data-step="8"><span class="ai-workflow-step-number" aria-hidden="true">8</span><div><strong>Internal IT Auditor</strong><p>Independently examine the exact qualification or periodic review dossier and assess evidence reliability, coverage, control effectiveness and ownership.</p></div></li>
<li data-step="9"><span class="ai-workflow-step-number" aria-hidden="true">9</span><div><strong>Named authority</strong><p>Record the exact human acceptance or rejection of the reviewed control scope and the accountable owner operational takeover or periodic disposition.</p></div></li>
<li data-step="10"><span class="ai-workflow-step-number" aria-hidden="true">10</span><div><strong>Control Owner</strong><p>Review operating evidence for drift, missed analysis, coverage loss, disputed findings, expired exceptions, policy changes and remediation referrals. Identify the requalification scope.</p></div></li>
</ol>
</div>

[Open the full-size workflow diagram](../assets/diagrams/workflow-application-security-control-assurance.svg). Use the applicable path table for the sequence, including variant-only stages.
<!-- JAI:WORKFLOW-DIAGRAM:END -->

## Workflow steps and gates

| Step | Producer | Activity | Handoff | Receiving gate |
| --- | --- | --- | --- | --- |
| 1 | Named authority | Record the application owner mandate, intended use, applicable policies, resources and permitted change scope. | integration mandate | An accountable human records the bounded mandate and permitted work. Production changes require separate current authority. |
| 2 | Solution Architect | Inventory applications, repositories, build and artifact boundaries, owners, delivery mechanisms and current controls. Compare integration options and decide readiness with the applicable constraints. | current-state baseline and readiness architecture decision | The independent inventory denominator, exact revisions, current coverage and gaps reconcile to the requested scope. The readiness decision records the feasible integration option, evidence, constraints, and pending prerequisites. |
| 3 | Secure Delivery / DevSecOps Architect | Translate security architecture and risk requirements into the delivery control design, policy, evidence interface, exception governance, qualification criteria and protected delivery decisions. | security control design | Risk, mandatory coverage, evidence validity, decision authority and negative cases trace to testable requirements. Product edition and version applicability are confirmed or pending. |
| 4 | Application Security Engineer | Prepare the applicable method profile, configuration and tuning with the approved scope and product documentation. Where a specialist is assigned separately, consume the versioned specialist evidence record and record the accountable base-role disposition. | method control configuration and evidence baseline | The exact method, product, scope, analysis policy and exclusions are justified, versioned and attributable. Findings retain original evidence and limits. Specialist evidence is pinned to its producer, assignment scope, source revisions, findings and limits. |
| 5 | CI/CD Platform Engineer | Integrate control evidence into governed build, review, repository and release paths within approved change scope. Coordinate protected gate ownership and recovery with release engineering. | reviewed delivery integration and gate evidence | Evidence binds immutable subjects to the policy and control run. Tested missing, failed, stale, mismatched and unauthorised evidence cannot satisfy mandatory promotion conditions. |
| 6 | Test Manager | Independently qualify method coverage, validity, integration and gate effectiveness against the design using controlled fixtures and supplied attributable evidence. | qualification verdict | Applicable positive and negative outcomes, coverage denominator, actual tested versions and untested scope trace to requirements. Failed or missing mandatory evidence blocks qualification. |
| 7 | Control Owner | Consolidate exact design, configuration, integration and qualification records with coverage gaps, exceptions, support, metrics and lifecycle responsibilities. | control qualification dossier | The versioned dossier has accountable owners, qualified scope, runbook, requalification triggers and referred findings. Unsupported effectiveness remains unresolved. |
| 8 | Internal IT Auditor | Independently examine the exact qualification or periodic review dossier and assess evidence reliability, coverage, control effectiveness and ownership. | independent assurance report | A distinct reviewer identifies actual reviewed versions, independence, criteria, findings, limitations and verdict. Mandatory failures return to the responsible producer. |
| 9 | Named authority | Record the exact human acceptance or rejection of the reviewed control scope and the accountable owner operational takeover or periodic disposition. | formal control disposition and operating handoff | The decision binds the review, scope and effective conditions to the named human authority. Exceptions require separate current risk and policy decisions. This decision provides no release or production change authority. |
| 10 | Control Owner | Review operating evidence for drift, missed analysis, coverage loss, disputed findings, expired exceptions, policy changes and remediation referrals. Identify the requalification scope. | periodic assurance dossier | The review references the current accepted baseline, operating period and actual evidence. Material changes trigger affected requalification and open findings retain accountable remediation ownership. |
