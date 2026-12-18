# Network security segmentation assessment

## Trigger

An owner requests an assessment of security-zone and stage separation, approved communications and firewall rules, such as Check Point, Azure Firewall or Palo Alto NGFW policies.

## Intended outcome

An independently reviewed zoning and network baseline, normalized evidence, communication comparison, enforcement coverage and prioritized technical and executive assessment reports with accountable disposition.

<!-- BEGIN workflow-operator-guidance -->
## Running this workflow: operator and implementer boundary

Use this route for an assessment of an existing network design or
firewall estate where the owner needs a reviewed segmentation baseline,
communication comparison, rule quality findings and treatment priorities.
The assessment may cover on-premises enforcement, cloud firewall policy
and additional Azure or AWS network controls. Select the actual product
methods by evidence format and scope. For migration or design of a target
estate, select the corresponding design/change chain after the assessment.

For an isolated technical security question, such as a single firewall management
setting, use the [technical security evidence assessment](technical-security-evidence-assessment.md).
Use the segmentation specialist when the owner needs the integrated zoning,
communication comparison and enforcement coverage dossier. Both use the common
scope, plan, evidence, assessment report and owner response lifecycle. For
European banking engagements, establish [banking ICT applicability](../reference/banking-ict-assessment-applicability.md)
against actual client policy, regulatory scope and evidence.

**Who participates.** The assessment or service owner establishes the
decision question and scope. The Solution Architect and Network Architect
establish the baseline and plan; the Firewall and Perimeter Engineer
prepares approved configuration evidence. The Security Engineer and
Security Architect assess the evidence and its limitations. The IT Risk
Manager interprets impact and assembles treatment priorities. The
Internal IT Auditor reviews independently. The Control Owner records
the receiving duty, permitted referrals and exact disposition. The
professional role selection establishes the duty; actual participant and
authority identities still come from the engagement.

**Where to work.** For a native runtime with the matching local Python
components, versioned schemas, method manifest and `jsonschema` dependency, the operator can normalize approved evidence and run the
deterministic analysis in a protected local environment. The
[network segmentation methods](../reference/network-segmentation-methods.md) define
the inputs, exact commands, supported semantics, structured output and
projection boundary. JAI Lite supplies the advisory assessment route and
draft interpretation; local deterministic execution requires an available
and authorized execution environment. Give the agent only selected, authorized compact findings or separately authorized
reviewed observations. Keep native exports, normalized evidence and the full local
report in approved local storage. Use the existing technical security evidence
authorization and projection boundary.

### Gather the required inputs

- Exact assessed systems, intended use, named owner, review duty, approved
  evidence scope and handling restrictions.
- Versioned client-approved security zoning and stage guidelines, approved
  communication matrix and known assignments or exceptions.
- Network/enforcement point inventory identifying actual products, product
  versions, policy revision, gateway scope, network addresses and paths.
- Attributable local configuration copies for the applicable documented
  adapter format or a reviewed canonical evidence extract.

Request applicable topology, routes/NAT, endpoint and cloud-control
evidence, the traffic observation interval and counters, management-plane
access, rule approvals, logging, anti-spoofing and periodic review records
as separate sources. Missing evidence limits the corresponding criterion.
A candidate network-to-zone assignment remains proposed until an
authorized approval is evidenced.

### Ask the provider

Enter these prompts in the installed provider's conversation. They are
requests for professional workflow coordination. The local adapter and
analyzer commands are terminal commands and operate only on approved
supplied evidence.

**Ordinary request**

```text
Assess our network segmentation using the network-security-segmentation-assessment
workflow. Start with the approved zoning guidelines, communication matrix,
network-to-zone assignments and supplied firewall inventory. Identify the
current gate, evidence still required and responsible roles. Keep unresolved
assignments and unsupported features explicit, prepare a reviewed assessment
with prioritized remediation, and hold decisions requiring authority.
```

**Detailed request**

```text
Use network-security-segmentation-assessment for this bounded bank estate.
Record the intended use, approved policy/matrix revisions, exact product
versions, enforcement points, evidence custody and independent review duty.
Plan the applicable evidence groups in the registered method, including later
traffic and control evidence. Choose supported adapters only for approved
supplied records and normalize locally in the authorized environment.
Compare approved, configured and observed communications separately; leave
reachability indeterminate unless supported. Report unmapped/conflicting
assignments, cross-stage exceptions, default-deny coverage, rule quality,
management access, logging, anti-spoofing, rule approvals and limitations.
Produce scoped technical and executive findings, business impact, priority,
accountable remediation and acceptance evidence. Obtain independent review
of the exact report before referring findings or asking the owner for a
limited, usable, deferred or cancelled disposition. Do not collect from
or administer any live firewall.
```

For each stage ask the provider to report the actual evidence, output
reference, acceptance criterion, receiving duty and unresolved questions
before continuing. Return missing or contradictory input to the owner.

### Review and hand off

The expected dossier contains the agreed assessment scope and evidence plan,
approved zoning/stage baseline, network and enforcement inventory, unmapped
network register, normalized policy evidence and coverage, communication
comparison, rule-quality and control findings, prioritized technical and
executive reports, exception register, independent review and assessment
response. The local analysis produces structured findings. The professional
roles assess the client business context, risk and recommended treatment.

Hold intended use when a mandatory conclusion is indeterminate, the
independent review has unresolved blocking findings, or the required
authority is unavailable. Keep proposals for firewall changes in the
separate controlled change workflow. Changes to an enforcement point require
separate change authority. Record current referral permission for the exact
recipient and acknowledgment, or a held transfer.
<!-- END workflow-operator-guidance -->

[Choose your assessment setup](../using/workflows.md#run-specialist-assessments-in-your-jai-setup).
Use the [worked network segmentation case](../examples/how-to-use-JAI/network-segmentation-assessment.md)
to practice the offline method with synthetic native and normalized inputs.
Use the [exact receiving contracts](../reference/output-contracts/workflow-network-security-segmentation-assessment.md)
for each registered handoff.

<!-- BEGIN workflow-applicability -->
## Context and mechanism applicability

Use the actual bounded request, current environment and decision rights to select one applicable mechanism variant. Unknown applicability remains pending; the routing record grants no authority.

**Invariant outcomes:**

- An independently reviewed zoning and network baseline, normalized evidence, communication comparison, enforcement coverage and prioritized technical and executive assessment reports with accountable disposition.
- Retain source-version traceability, accountable receiving duties and every applicable existing gate.

| Context | Mechanisms | Required evidence |
| --- | --- | --- |
| supplied-evidence | Normalize authorized supplied network records locally, compare approved and evaluated communications and independently review findings | Scope, zoning and stage baseline, normalized model, communication comparison, control findings, reviewed report and exact response |

Return missing assignments, contradictory policy, unsupported semantics and evidence gaps to the accountable owners; reassess only the affected scope. Hold use on mandatory indeterminate conclusions, unsupported effective-policy claims, failed independent review or missing exact authority. Decline live collection or administration. Record usable, limited, deferred or cancelled disposition against the reviewed report and intended use; refer findings with permission and acknowledgment. Mechanism selection is not a waiver of security, legal or acceptance obligations.

**Entry information (selected once per actual context version):**

- Exact network and enforcement scope, intended use, named accountable duties and evidence authority
- Approved zoning and stage guidelines, communication matrix and exception/assignment revisions
- Supplied configuration exports, topology, routes/NAT, traffic observations and control evidence with custody limits and platform versions

Select intake and mechanism variant once per actual context version. Carry the reviewed record by versioned evidence reference. Reuse unchanged evidence; recheck mutable prerequisites only at the action they govern. A new context version requires its own relevant review, not reconstruction of historical work.

**Continuation, rework, stop and exit:**

- **continue** — The current handoff criteria and applicable prerequisites are satisfied. Continue to the registered receiving duty with exact output and evidence references.
- **rework** — A current criterion fails or required information changes. Return missing assignments, contradictory policy, unsupported semantics and evidence gaps to the accountable owners; reassess only the affected scope.
- **stop** — An applicable authority, legal, safety or mandatory-control boundary forbids the effect. Hold use on mandatory indeterminate conclusions, unsupported effective-policy claims, failed independent review or missing exact authority. Decline live collection or administration.
- **exit** — The bounded outcome is accepted or the entitled owner rejects, cancels or defers the scope. Record usable, limited, deferred or cancelled disposition against the reviewed report and intended use; refer findings with permission and acknowledgment.

**Bounded paths and scope:**

Select supplied-evidence for an approved zoning or stage policy baseline and a normalized network assessment. Select adapters only for their documented formats and supported semantics. Missing topology, NAT or policy ordering limits effective-policy and reachability conclusions.

| Selected path | Applicable stages | Terminal stage |
| --- | --- | ---: |
| supplied-evidence | 1, 2, 3, 4, 5, 6, 7, 8 | 8 |

A path with a separate mechanism requires that explicit mechanism selection in the versioned intake record. Unknown selection remains pending. Later out-of-scope stages cannot claim acceptance; a terminal exit still needs the registered exact-scope authority.
<!-- END workflow-applicability -->

<!-- JAI:WORKFLOW-DIAGRAM:START -->
<div class="ai-workflow-overview">
<ol class="ai-workflow-steps" role="list" aria-label="Network security segmentation assessment workflow steps">
<li data-step="1"><span class="ai-workflow-step-number" aria-hidden="true">1</span><div><strong>Solution Architect</strong><p>Establish segmentation assessment scope, authority, intended use and client policy baseline.</p></div></li>
<li data-step="2"><span class="ai-workflow-step-number" aria-hidden="true">2</span><div><strong>Network Architect</strong><p>Inventory networks, stages, zones, enforcement points and communication paths; specify criteria and the evidence plan.</p></div></li>
<li data-step="3"><span class="ai-workflow-step-number" aria-hidden="true">3</span><div><strong>Firewall and Perimeter Engineer</strong><p>Acquire supplied configuration evidence within current approval and normalize locally using applicable documented adapters.</p></div></li>
<li data-step="4"><span class="ai-workflow-step-number" aria-hidden="true">4</span><div><strong>Security Engineer</strong><p>Evaluate approved, configured and observed communications, stage separation and available path evidence.</p></div></li>
<li data-step="5"><span class="ai-workflow-step-number" aria-hidden="true">5</span><div><strong>Security Architect</strong><p>Assess rule quality, enforcement coverage and governance controls using normalized findings and exact criterion evidence.</p></div></li>
<li data-step="6"><span class="ai-workflow-step-number" aria-hidden="true">6</span><div><strong>IT Risk Manager</strong><p>Consolidate technical conclusions, business risks, approval and exception evidence and prioritized remediation recommendations.</p></div></li>
<li data-step="7"><span class="ai-workflow-step-number" aria-hidden="true">7</span><div><strong>Internal IT Auditor</strong><p>Independently review exact baseline, methods, normalized evidence, findings, risk interpretation and reports.</p></div></li>
<li data-step="8"><span class="ai-workflow-step-number" aria-hidden="true">8</span><div><strong>Control Owner</strong><p>Transfer reviewed segmentation assessment and owned actions to accountable receiving duties.</p></div></li>
</ol>
</div>

[Open the full-size workflow diagram](../assets/diagrams/workflow-network-security-segmentation-assessment.svg). Follow the numbered order. The table below specifies the outputs and receiving conditions for each handoff.
<!-- JAI:WORKFLOW-DIAGRAM:END -->

## Workflow steps and gates

| Step | Producer | Activity | Handoff | Receiving gate |
| --- | --- | --- | --- | --- |
| 1 | Solution Architect | Establish segmentation assessment scope, authority, intended use and client policy baseline. | assessment scope record | Exact subjects, accountable duties, client-approved zoning/stage guidelines, communication matrix revisions, evidence custody and exact authorized handling scope are identified; disputed or missing policy remains explicit. Scope permits only supplied offline evidence |
| 2 | Network Architect | Inventory networks, stages, zones, enforcement points and communication paths; specify criteria and the evidence plan. | approved zoning and stage baseline, network and enforcement inventory, unmapped network register and assessment plan | Inventory separates approved assignments from proposed or unresolved assignments. Plan identifies exact policy and method revisions, coverage, required evidence and independent review requirements |
| 3 | Firewall and Perimeter Engineer | Acquire supplied configuration evidence within current approval and normalize locally using applicable documented adapters. | normalized configuration evidence | Source identity and policy hierarchy/order are attributable. Unsupported objects, actions and features remain unresolved; raw evidence stays within approved custody and only authorized projections leave the host |
| 4 | Security Engineer | Evaluate approved, configured and observed communications, stage separation and available path evidence. | communication comparison and segmentation enforcement coverage findings | Approved, configured and observed evidence remain separate. Missing zone assignments remain unresolved; unsupported policy semantics, absent routes/NAT or other enforcement evidence block definitive effective-policy or reachability claims |
| 5 | Security Architect | Assess rule quality, enforcement coverage and governance controls using normalized findings and exact criterion evidence. | firewall rule quality, management-plane, logging, anti-spoofing and governance findings | Deterministic findings are separated from professional interpretation. Rule approval, review, management access, logging and anti-spoofing gaps remain indeterminate with accountable evidence requests |
| 6 | IT Risk Manager | Consolidate technical conclusions, business risks, approval and exception evidence and prioritized remediation recommendations. | technical and executive assessment reports and exception register | Reports bind assessed scope, criteria, evidence, technical findings, limitations and supported impact. All unresolved mandatory claims and proposed dispositions remain visible; exception and remediation decisions remain with entitled owners |
| 7 | Internal IT Auditor | Independently review exact baseline, methods, normalized evidence, findings, risk interpretation and reports. | independent technical assessment review | Review identifies actual reviewer and evidence of independence from assessment authors and control operators, exact report/evidence revisions, criterion-specific findings, coverage and verdict. Failed or unsupported review blocks assessment use |
| 8 | Control Owner | Transfer reviewed segmentation assessment and owned actions to accountable receiving duties. | assessment response record | Response binds the exact independently reviewed report and intended use. Required named human authority disposition and current scoped referral permission are recorded; each referral has acknowledgment or held transfer. Unmet mandatory criteria hold intended use and treatment is referred separately |
