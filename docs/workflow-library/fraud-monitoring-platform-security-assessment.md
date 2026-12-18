# Fraud monitoring platform security assessment

## Trigger

An owner requests cybersecurity assessment of a financial crime or fraud monitoring platform, such as Feedzai, including transaction interfaces, privileged decisions or operational resilience.

## Intended outcome

An independently reviewed deployment and interface baseline, transaction integrity, privileged decision-logic and resilience findings, prioritized technical and executive assessment reports and accountable disposition.

<!-- BEGIN workflow-operator-guidance -->
## Running this workflow: operator and implementer boundary

The assessment sponsor or platform owner starts with the cybersecurity question,
actual deployment, decision owner and permitted evidence scope. The specialist
workflow carries the assessment through a deployment and interface baseline,
criterion plan, scoped findings, risk interpretation, independent review and
owner disposition. Risk owners and auditors can use its findings to direct
remediation and request missing evidence. The professional assessment addresses
transaction integrity, decision control, access, data protection and resilient
operation. Commercial fraud detection effectiveness requires its own scope.

For a bounded individual technical security question, such as the TLS evidence
for one messaging channel, choose the [technical security evidence assessment](technical-security-evidence-assessment.md).
Choose this specialist workflow when the accountable owner needs an integrated
platform dossier connecting deployment, transaction and decision integrity with
operational resilience.

Select `fraud-monitoring-platform-security-assessment` through the existing
`it-role-workflows` skill. In a native JAI-enabled provider conversation, state
which workflow to apply and what supplied evidence is authorized. A concise
starting request is:

```text
Use fraud-monitoring-platform-security-assessment. Help assess the cybersecurity
of our supplied fraud-platform deployment evidence, identify gaps and prepare
findings for the accountable platform owner.
```

A more precise request, when the initial records are available, is:

```text
Apply fraud-monitoring-platform-security-assessment, supplied-evidence path.
Establish versioned deployment, interface and trust-boundary baselines against
our approved cybersecurity criteria. Include transaction integrity, identity
and data protection, privileged rule/threshold changes, applicable model
controls, audit and operational resilience. Use exact product/version evidence
and record unsupported or unavailable product behavior as pending. Perform
only authorized local evidence processing. Use compact authorized findings in
model context. Produce the technical and executive findings, prioritized owner
recommendations and identified evidence requests. Independently review the
exact dossier before relying on its conclusions and obtain the accountable
owner's disposition for the exact intended use.
```

A native host with the required local Python runtime and its `jsonschema`
dependency can run the deterministic assessment on explicitly supplied reviewed
observations. Lite users can apply intake, evidence requests, interpretation,
role handoffs and reporting guidance. Deterministic contract validation and
pseudonymous projection require an available local execution environment.
The assessor interprets the evidence under the authorized scope, and the
accountable owner decides permitted use.

## Prepare the initial evidence

| Input | Supply or identify |
| --- | --- |
| Scope and authority | Exact system and environment, intended use, named owner and authorized custody and projection conditions, approved policy/criterion revisions. |
| Deployment baseline | Product and version, modules, actual architecture, components, trust boundaries, operating model and service/data owners. Document unavailable or conflicting version facts. |
| Interfaces and data | Protocols, endpoint identities, actual data flows and transaction purpose, evidence of reconciliation, data classification and protection requirements. |
| Privileged decisions | Effective administrative and analyst access, applicable rule/model/threshold processes, versioned change identities, approval and audit evidence. |
| Operational evidence | Backup/restore, service availability, failure-mode and resilience observations in the assessed scope. |

Additional records may include applicable model governance, case management,
third-party contracts, retention/deletion, encryption and key management,
security monitoring and vulnerability-management evidence. Choose them according
to the actual criteria and documented applicability. Each evidence source needs
an attributable owner, revision and handling scope. If information is missing,
record the owner and evidence request before treating the related criterion as
resolved.

## Apply specialist methods

Use [fraud monitoring assessment methods](../reference/fraud-monitoring-assessment-method.md)
for the versioned intake, exact evidence roles, local CLI invocation, product
profile guidance and authorization-bound projection. The initial Feedzai profile
supplies targeted evidence requests; the method remains product-neutral. Request
actual product/version, enabled modules and official version-specific security
documentation. Use existing common application-server, messaging and
shared-interface methods where the actual deployment and scope support their
use. Keep the approved original sources and private report in local custody.
For model-context interpretation, project only selected findings with current
verified permission for the exact recipient and purpose.

Apply the [technical security evidence assessment](technical-security-evidence-assessment.md)
lifecycle for evidence attribution, approved collection and projection,
conclusion limitations, receiving review and human disposition. For European
banking engagements, use [banking ICT applicability](../reference/banking-ict-assessment-applicability.md)
to establish client and regulatory scope. An assertion of regulatory compliance
requires the actual applicable criteria and evidence.

## Review the report and transfer the outcome

Expect the normalized assessment report to identify scoped criterion outcomes,
source references, missing evidence and limitations. A reviewed issue such as an
unexplained transaction mismatch supports a deviation. Absent change approval,
unknown model applicability, incomplete deployment evidence or unverified
service resilience remains pending for the affected criteria. A supported
component observation carries its own scoped coverage. Report technical and
executive findings and owned recommendations with exact report and input
revisions.

An Internal IT Auditor independently reviews the exact assessment dossier.
Preserve the participant identities and responsibilities. The reviewer must be
independent of earlier assessment authors and control operators. The Control
Owner records the accountable receiving duty and exact intended-use response,
including verified human authority where required. A missing mandatory
conclusion, failed review or missing required authority holds use. Referral
requires current permission and receiving acknowledgment or a held transfer.

If the local input is rejected, check the exact schema, method, criterion and
subject revision within private custody. If coverage is pending, follow the
precise evidence request and receiving duty. Re-run changed evidence against
its scope, preserve prior report versions and review the new report before
changing the disposition. If no approved local processing environment exists,
continue evidence planning and reporting using established role and authority
boundaries, without asserting deterministic outcomes.
<!-- END workflow-operator-guidance -->

[Choose your assessment setup](../using/workflows.md#run-specialist-assessments-in-your-jai-setup).
For a complete locally reproducible fictional case with representative intake,
commands, outputs and recommendations, follow the
[fraud monitoring platform worked example](../examples/how-to-use-JAI/fraud-monitoring-platform-assessment.md).
Review the [source-owned handoff output contracts](../reference/output-contracts/workflow-fraud-monitoring-platform-security-assessment.md) for the exact receiving evidence.

<!-- BEGIN workflow-applicability -->
## Context and mechanism applicability

Use the actual bounded request, current environment and decision rights to select one applicable mechanism variant. Unknown applicability remains pending; the routing record grants no authority.

**Invariant outcomes:**

- An independently reviewed deployment and interface baseline, transaction integrity, privileged decision-logic and resilience findings, prioritized technical and executive assessment reports and accountable disposition.
- Retain source-version traceability, accountable receiving duties and every applicable existing gate.

| Context | Mechanisms | Required evidence |
| --- | --- | --- |
| supplied-evidence | Evaluate authorized supplied platform and governance records offline with applicable product and shared-interface methods and independent review | Scope, deployment/interface baseline, assessment plan, transaction and decision control findings, resilience findings, reviewed report and exact response |

Return missing, contradictory or unsupported deployment, interface, decision or resilience evidence to accountable owners and reassess affected criteria. Hold use on mandatory indeterminate criteria, failed independent review or missing exact authority. Decline live collection or commercial fraud detection effectiveness assessment. Record usable, limited, deferred or cancelled disposition against the reviewed report and intended use; refer findings with permission and acknowledgment. Mechanism selection is not a waiver of security, legal or acceptance obligations.

**Entry information (selected once per actual context version):**

- Exact platform scope, intended cybersecurity use, accountable duties and evidence authority
- Product/version, modules, deployment, interfaces and data-flow inventory; record unknowns
- Applicable policy and criterion sources, identity/decision governance, audit and resilience evidence with custody limits

Select intake and mechanism variant once per actual context version. Carry the reviewed record by versioned evidence reference. Reuse unchanged evidence; recheck mutable prerequisites only at the action they govern. A new context version requires its own relevant review, not reconstruction of historical work.

**Continuation, rework, stop and exit:**

- **continue** — The current handoff criteria and applicable prerequisites are satisfied. Continue to the registered receiving duty with exact output and evidence references.
- **rework** — A current criterion fails or required information changes. Return missing, contradictory or unsupported deployment, interface, decision or resilience evidence to accountable owners and reassess affected criteria.
- **stop** — An applicable authority, legal, safety or mandatory-control boundary forbids the effect. Hold use on mandatory indeterminate criteria, failed independent review or missing exact authority. Decline live collection or commercial fraud detection effectiveness assessment.
- **exit** — The bounded outcome is accepted or the entitled owner rejects, cancels or defers the scope. Record usable, limited, deferred or cancelled disposition against the reviewed report and intended use; refer findings with permission and acknowledgment.

**Bounded paths and scope:**

Select supplied-evidence for cybersecurity of a financial crime or fraud monitoring platform. Product profile and method applicability depend on attributable deployment facts; refer questions of commercial fraud detection effectiveness separately.

| Selected path | Applicable stages | Terminal stage |
| --- | --- | ---: |
| supplied-evidence | 1, 2, 3, 4, 5, 6, 7, 8 | 8 |

A path with a separate mechanism requires that explicit mechanism selection in the versioned intake record. Unknown selection remains pending. Later out-of-scope stages cannot claim acceptance; a terminal exit still needs the registered exact-scope authority.
<!-- END workflow-applicability -->

<!-- JAI:WORKFLOW-DIAGRAM:START -->
<div class="ai-workflow-overview">
<ol class="ai-workflow-steps" role="list" aria-label="Fraud monitoring platform security assessment workflow steps">
<li data-step="1"><span class="ai-workflow-step-number" aria-hidden="true">1</span><div><strong>Solution Architect</strong><p>Establish deployment scope, authority, intended cybersecurity use and applicable assessment criteria.</p></div></li>
<li data-step="2"><span class="ai-workflow-step-number" aria-hidden="true">2</span><div><strong>Application Architect</strong><p>Inventory platform components, interfaces, data flows, deployment and trust boundaries.</p></div></li>
<li data-step="3"><span class="ai-workflow-step-number" aria-hidden="true">3</span><div><strong>Security Architect</strong><p>Plan applicable technical and governance evidence collection from supplied records and select methods per asset and criterion.</p></div></li>
<li data-step="4"><span class="ai-workflow-step-number" aria-hidden="true">4</span><div><strong>Application Security Engineer</strong><p>Assess platform, integration, transaction and data integrity, interface identity, privacy and access security.</p></div></li>
<li data-step="5"><span class="ai-workflow-step-number" aria-hidden="true">5</span><div><strong>Security Engineer</strong><p>Assess decision integrity, privileged rule and threshold changes, applicable model governance, audit and operational resilience.</p></div></li>
<li data-step="6"><span class="ai-workflow-step-number" aria-hidden="true">6</span><div><strong>IT Risk Manager</strong><p>Consolidate findings, supported business impact, exceptions and remediation priorities into bounded reports.</p></div></li>
<li data-step="7"><span class="ai-workflow-step-number" aria-hidden="true">7</span><div><strong>Internal IT Auditor</strong><p>Independently review exact deployment baseline, criterion applicability, evidence, findings and assessment conclusions.</p></div></li>
<li data-step="8"><span class="ai-workflow-step-number" aria-hidden="true">8</span><div><strong>Control Owner</strong><p>Transfer the reviewed platform cybersecurity assessment and owned remediation actions to the accountable platform owner.</p></div></li>
</ol>
</div>

[Open the full-size workflow diagram](../assets/diagrams/workflow-fraud-monitoring-platform-security-assessment.svg). Follow the numbered order. The table below specifies the outputs and receiving conditions for each handoff.
<!-- JAI:WORKFLOW-DIAGRAM:END -->

## Workflow steps and gates

| Step | Producer | Activity | Handoff | Receiving gate |
| --- | --- | --- | --- | --- |
| 1 | Solution Architect | Establish deployment scope, authority, intended cybersecurity use and applicable assessment criteria. | assessment scope record | Scope identifies exact subjects, accountable duties, policy/criterion sources, evidence custody, exact authorized handling scope and supplied evidence. Fraud detection effectiveness is outside the cybersecurity scope unless independently requested |
| 2 | Application Architect | Inventory platform components, interfaces, data flows, deployment and trust boundaries. | deployment and interface baseline | Product/version and modules, deployment model, interfaces and data flow revisions are attributable. Unknown or contradictory inventory facts are explicit and assigned to accountable owners; product assumptions cannot resolve applicability |
| 3 | Security Architect | Plan applicable technical and governance evidence collection from supplied records and select methods per asset and criterion. | assessment plan | Plan traces each criterion to its versioned source, applicability and evidence requirements, method and independence requirements. Product and shared-interface methods require supported deployment facts; missing prerequisites remain pending |
| 4 | Application Security Engineer | Assess platform, integration, transaction and data integrity, interface identity, privacy and access security. | platform, transaction integrity and access security findings | Outcomes bind exact evidence revisions and attributable observations for each criterion. Missing, unsupported or contradictory evidence remains indeterminate; raw transactions and configuration stay within approved custody |
| 5 | Security Engineer | Assess decision integrity, privileged rule and threshold changes, applicable model governance, audit and operational resilience. | decision integrity, privileged control and operational resilience findings | Evidence supports actual privilege, approval, decision, audit and failure/recovery behavior claims. Unknown model applicability, undocumented fail behavior or untested resilience leaves affected conclusions pending |
| 6 | IT Risk Manager | Consolidate findings, supported business impact, exceptions and remediation priorities into bounded reports. | technical and executive assessment reports and exception register | Reports identify exact evidence and method revisions, coverage and limitations, accountable actions and unresolved mandatory questions. Regulatory and policy applicability are recorded separately and commercial detection effectiveness is excluded |
| 7 | Internal IT Auditor | Independently review exact deployment baseline, criterion applicability, evidence, findings and assessment conclusions. | independent technical assessment review | Reviewer independence from assessment authors and control operators is evidenced; review binds exact report/criterion/evidence revisions, findings and verdict. Failed or unsupported review blocks assessment use |
| 8 | Control Owner | Transfer the reviewed platform cybersecurity assessment and owned remediation actions to the accountable platform owner. | assessment response record | Response binds the exact independently reviewed report and intended use. Required named human authority disposition and current scoped referral permission are recorded; each referral has acknowledgment or held transfer. Unmet mandatory criteria hold intended use and treatment is referred separately |
