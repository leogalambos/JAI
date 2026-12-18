<!-- JAI:OUTPUT-CONTRACTS:START -->
# Fraud monitoring platform security assessment: source-owned handoff contracts

[Catalogue](index.md)

<a id="output-handoff-fraud-monitoring-platform-security-assessment-1"></a>

## assessment scope record

**Handoff content contract:** `handoff/fraud-monitoring-platform-security-assessment:1`.

**Basis:** JAI-authored exact handoff information; complements the source gate and role obligations without granting authority.

These requirements supplement the linked role output contracts. A related policy or published view does not replace the specific decision or repository/interchange records required here.

### Required information (MUST)

- **`handoff_technical_assessment_scope`**: For assessment scope record, supply the actual versioned technical assessment scope record, including scope_ref, intended_use, subjects, accountable_duties, policy_ref, custody_scope, evidence_availability, evidence_authority_ref, criterion_source_refs. Independently assess the evidence against this exact criterion: Scope identifies exact subjects, accountable duties, policy/criterion sources, evidence custody, exact authorized handling scope and supplied evidence. Fraud detection effectiveness is outside the cybersecurity scope unless independently requested. Do not substitute a related policy, plan or claimed execution for the required work product and observations. Apply the applicable evidence and limitation requirements in it-role-workflows/references/fraud-monitoring-assessment-method.md and the shared technical-security-evidence-assessment.md lifecycle. For banking scope, record applicability using banking-ict-assessment-applicability.md.
  Required fields: `scope_ref`, `intended_use`, `subjects`, `accountable_duties`, `policy_ref`, `custody_scope`, `evidence_availability`, `evidence_authority_ref`, `criterion_source_refs`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

The existing authenticated receiver reviews each required unit against this exact handoff. A content record alone does not grant acceptance or release.

### Context-selected alternatives

Alternative bindings replace the base obligations for the selected path. Select the path from the reviewed intake context and the workflow operating profile; requirements from other paths are not cumulative.

**Selected path:** `supplied-evidence`.

**Producer:** `solution-architect`; **receiver:** `application-architect`.

**Receiving condition:** Scope identifies exact subjects, accountable duties, policy/criterion sources, evidence custody, exact authorized handling scope and supplied evidence. Fraud detection effectiveness is outside the cybersecurity scope unless independently requested

**Next:** Step 2.

**Role output contracts:** Source-owned handoff only.

- **`handoff_technical_assessment_scope`**: For assessment scope record, supply the actual versioned technical assessment scope record, including scope_ref, intended_use, subjects, accountable_duties, policy_ref, custody_scope, evidence_availability, evidence_authority_ref, criterion_source_refs. Independently assess the evidence against this exact criterion: Scope identifies exact subjects, accountable duties, policy/criterion sources, evidence custody, exact authorized handling scope and supplied evidence. Fraud detection effectiveness is outside the cybersecurity scope unless independently requested. Do not substitute a related policy, plan or claimed execution for the required work product and observations. Apply the applicable evidence and limitation requirements in it-role-workflows/references/fraud-monitoring-assessment-method.md and the shared technical-security-evidence-assessment.md lifecycle. For banking scope, record applicability using banking-ict-assessment-applicability.md.
  Required fields: `scope_ref`, `intended_use`, `subjects`, `accountable_duties`, `policy_ref`, `custody_scope`, `evidence_availability`, `evidence_authority_ref`, `criterion_source_refs`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

<a id="output-fraud-monitoring-platform-security-assessment-1"></a>

## assessment scope record

**Producer:** Solution Architect.

**Basis:** JAI-authored source handoff practice; supplements the existing workflow gate without granting authority.

### Required information (MUST)

- Identify the exact subjects, system boundary, intended use and accountable platform or application duties.
- Record available evidence revisions, custody and gaps relevant to assessment planning.
- Bind the exact evidence and handling scope to its existing authorization record and identify client policy, regulatory, industry or vendor criterion source revisions separately.
- Define the exact platform cybersecurity scope, product profile applicability and evidence limits; exclude commercial fraud detection effectiveness unless independently scoped.

### Conditionally required information


### Optional information (MAY)


**Receiving condition:** Scope identifies exact subjects, accountable duties, policy/criterion sources, evidence custody, exact authorized handling scope and supplied evidence. Fraud detection effectiveness is outside the cybersecurity scope unless independently requested

Unknown applicability and missing evidence remain explicit gaps. A proposed contract, a drafted decision or a successful rendition grants no acceptance or release permission.

<a id="output-handoff-fraud-monitoring-platform-security-assessment-2"></a>

## deployment and interface baseline

**Handoff content contract:** `handoff/fraud-monitoring-platform-security-assessment:2`.

**Basis:** JAI-authored exact handoff information; complements the source gate and role obligations without granting authority.

These requirements supplement the linked role output contracts. A related policy or published view does not replace the specific decision or repository/interchange records required here.

### Required information (MUST)

- **`handoff_fraud_platform_deployment_baseline`**: For deployment and interface baseline, supply the actual versioned fraud platform deployment baseline record, including scope_ref, baseline_ref, product_version, installed_modules, deployment_model, component_inventory, interface_inventory, transaction_flows, data_classification, trust_boundaries, accountable_duties, evidence_gaps. Independently assess the evidence against this exact criterion: Product/version and modules, deployment model, interfaces and data flow revisions are attributable. Unknown or contradictory inventory facts are explicit and assigned to accountable owners; product assumptions cannot resolve applicability. Do not substitute a related policy, plan or claimed execution for the required work product and observations. Apply the applicable evidence and limitation requirements in it-role-workflows/references/fraud-monitoring-assessment-method.md and the shared technical-security-evidence-assessment.md lifecycle. For banking scope, record applicability using banking-ict-assessment-applicability.md.
  Required fields: `scope_ref`, `baseline_ref`, `product_version`, `installed_modules`, `deployment_model`, `component_inventory`, `interface_inventory`, `transaction_flows`, `data_classification`, `trust_boundaries`, `accountable_duties`, `evidence_gaps`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

The existing authenticated receiver reviews each required unit against this exact handoff. A content record alone does not grant acceptance or release.

### Context-selected alternatives

Alternative bindings replace the base obligations for the selected path. Select the path from the reviewed intake context and the workflow operating profile; requirements from other paths are not cumulative.

**Selected path:** `supplied-evidence`.

**Producer:** `application-architect`; **receiver:** `security-architect`.

**Receiving condition:** Product/version and modules, deployment model, interfaces and data flow revisions are attributable. Unknown or contradictory inventory facts are explicit and assigned to accountable owners; product assumptions cannot resolve applicability

**Next:** Step 3.

**Role output contracts:** Source-owned handoff only.

- **`handoff_fraud_platform_deployment_baseline`**: For deployment and interface baseline, supply the actual versioned fraud platform deployment baseline record, including scope_ref, baseline_ref, product_version, installed_modules, deployment_model, component_inventory, interface_inventory, transaction_flows, data_classification, trust_boundaries, accountable_duties, evidence_gaps. Independently assess the evidence against this exact criterion: Product/version and modules, deployment model, interfaces and data flow revisions are attributable. Unknown or contradictory inventory facts are explicit and assigned to accountable owners; product assumptions cannot resolve applicability. Do not substitute a related policy, plan or claimed execution for the required work product and observations. Apply the applicable evidence and limitation requirements in it-role-workflows/references/fraud-monitoring-assessment-method.md and the shared technical-security-evidence-assessment.md lifecycle. For banking scope, record applicability using banking-ict-assessment-applicability.md.
  Required fields: `scope_ref`, `baseline_ref`, `product_version`, `installed_modules`, `deployment_model`, `component_inventory`, `interface_inventory`, `transaction_flows`, `data_classification`, `trust_boundaries`, `accountable_duties`, `evidence_gaps`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

<a id="output-fraud-monitoring-platform-security-assessment-2"></a>

## deployment and interface baseline

**Producer:** Application Architect.

**Basis:** JAI-authored source handoff practice; supplements the existing workflow gate without granting authority.

### Required information (MUST)

- Supply exact deployment, modules, version, component, interface, data-flow, classification and trust-boundary revisions with accountable duties.
- Record unavailable and contradictory deployment evidence and route precise evidence requests. Product assumptions do not establish applicability.

### Conditionally required information


### Optional information (MAY)


**Receiving condition:** Product/version and modules, deployment model, interfaces and data flow revisions are attributable. Unknown or contradictory inventory facts are explicit and assigned to accountable owners; product assumptions cannot resolve applicability

Unknown applicability and missing evidence remain explicit gaps. A proposed contract, a drafted decision or a successful rendition grants no acceptance or release permission.

<a id="output-handoff-fraud-monitoring-platform-security-assessment-3"></a>

## assessment plan

**Handoff content contract:** `handoff/fraud-monitoring-platform-security-assessment:3`.

**Basis:** JAI-authored exact handoff information; complements the source gate and role obligations without granting authority.

These requirements supplement the linked role output contracts. A related policy or published view does not replace the specific decision or repository/interchange records required here.

### Required information (MUST)

- **`handoff_technical_assessment_plan`**: For assessment plan, supply the actual versioned technical assessment plan record, including plan_ref, scope_ref, assessment_objectives, examination_objects, criteria_refs, method_refs, evidence_requirements, independence_requirements. Independently assess the evidence against this exact criterion: Plan traces each criterion to its versioned source, applicability and evidence requirements, method and independence requirements. Product and shared-interface methods require supported deployment facts; missing prerequisites remain pending. Do not substitute a related policy, plan or claimed execution for the required work product and observations. Apply the applicable evidence and limitation requirements in it-role-workflows/references/fraud-monitoring-assessment-method.md and the shared technical-security-evidence-assessment.md lifecycle. For banking scope, record applicability using banking-ict-assessment-applicability.md.
  Required fields: `plan_ref`, `scope_ref`, `assessment_objectives`, `examination_objects`, `criteria_refs`, `method_refs`, `evidence_requirements`, `independence_requirements`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

The existing authenticated receiver reviews each required unit against this exact handoff. A content record alone does not grant acceptance or release.

### Context-selected alternatives

Alternative bindings replace the base obligations for the selected path. Select the path from the reviewed intake context and the workflow operating profile; requirements from other paths are not cumulative.

**Selected path:** `supplied-evidence`.

**Producer:** `security-architect`; **receiver:** `application-security-engineer`.

**Receiving condition:** Plan traces each criterion to its versioned source, applicability and evidence requirements, method and independence requirements. Product and shared-interface methods require supported deployment facts; missing prerequisites remain pending

**Next:** Step 4.

**Role output contracts:** Source-owned handoff only.

- **`handoff_technical_assessment_plan`**: For assessment plan, supply the actual versioned technical assessment plan record, including plan_ref, scope_ref, assessment_objectives, examination_objects, criteria_refs, method_refs, evidence_requirements, independence_requirements. Independently assess the evidence against this exact criterion: Plan traces each criterion to its versioned source, applicability and evidence requirements, method and independence requirements. Product and shared-interface methods require supported deployment facts; missing prerequisites remain pending. Do not substitute a related policy, plan or claimed execution for the required work product and observations. Apply the applicable evidence and limitation requirements in it-role-workflows/references/fraud-monitoring-assessment-method.md and the shared technical-security-evidence-assessment.md lifecycle. For banking scope, record applicability using banking-ict-assessment-applicability.md.
  Required fields: `plan_ref`, `scope_ref`, `assessment_objectives`, `examination_objects`, `criteria_refs`, `method_refs`, `evidence_requirements`, `independence_requirements`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

<a id="output-fraud-monitoring-platform-security-assessment-3"></a>

## assessment plan

**Producer:** Security Architect.

**Basis:** JAI-authored source handoff practice; supplements the existing workflow gate without granting authority.

### Required information (MUST)

- Identify scoped assessment objectives, approved method and criterion revisions, and required evidence objects.
- Include mandatory controls even without an ATT&CK mapping. Record intended coverage and limits.

### Conditionally required information

- **When:** The assessment requires an independent assessor. **Required:** Specify the applicable independence requirement and how it will be validated.

### Optional information (MAY)


**Receiving condition:** Plan traces each criterion to its versioned source, applicability and evidence requirements, method and independence requirements. Product and shared-interface methods require supported deployment facts; missing prerequisites remain pending

Unknown applicability and missing evidence remain explicit gaps. A proposed contract, a drafted decision or a successful rendition grants no acceptance or release permission.

<a id="output-handoff-fraud-monitoring-platform-security-assessment-4"></a>

## platform, transaction integrity and access security findings

**Handoff content contract:** `handoff/fraud-monitoring-platform-security-assessment:4`.

**Basis:** JAI-authored exact handoff information; complements the source gate and role obligations without granting authority.

These requirements supplement the linked role output contracts. A related policy or published view does not replace the specific decision or repository/interchange records required here.

### Required information (MUST)

- **`handoff_fraud_platform_security_findings`**: For platform, transaction integrity and access security findings, supply the actual versioned fraud platform security findings record, including plan_ref, baseline_ref, evidence_refs, criterion_outcomes, transaction_integrity, interface_security, identity_access, data_protection, monitoring, vulnerability_management, coverage, limitations. Independently assess the evidence against this exact criterion: Outcomes bind exact evidence revisions and attributable observations for each criterion. Missing, unsupported or contradictory evidence remains indeterminate; raw transactions and configuration stay within approved custody. Do not substitute a related policy, plan or claimed execution for the required work product and observations. Apply the applicable evidence and limitation requirements in it-role-workflows/references/fraud-monitoring-assessment-method.md and the shared technical-security-evidence-assessment.md lifecycle. For banking scope, record applicability using banking-ict-assessment-applicability.md.
  Required fields: `plan_ref`, `baseline_ref`, `evidence_refs`, `criterion_outcomes`, `transaction_integrity`, `interface_security`, `identity_access`, `data_protection`, `monitoring`, `vulnerability_management`, `coverage`, `limitations`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

The existing authenticated receiver reviews each required unit against this exact handoff. A content record alone does not grant acceptance or release.

### Context-selected alternatives

Alternative bindings replace the base obligations for the selected path. Select the path from the reviewed intake context and the workflow operating profile; requirements from other paths are not cumulative.

**Selected path:** `supplied-evidence`.

**Producer:** `application-security-engineer`; **receiver:** `security-engineer`.

**Receiving condition:** Outcomes bind exact evidence revisions and attributable observations for each criterion. Missing, unsupported or contradictory evidence remains indeterminate; raw transactions and configuration stay within approved custody

**Next:** Step 5.

**Role output contracts:** Source-owned handoff only.

- **`handoff_fraud_platform_security_findings`**: For platform, transaction integrity and access security findings, supply the actual versioned fraud platform security findings record, including plan_ref, baseline_ref, evidence_refs, criterion_outcomes, transaction_integrity, interface_security, identity_access, data_protection, monitoring, vulnerability_management, coverage, limitations. Independently assess the evidence against this exact criterion: Outcomes bind exact evidence revisions and attributable observations for each criterion. Missing, unsupported or contradictory evidence remains indeterminate; raw transactions and configuration stay within approved custody. Do not substitute a related policy, plan or claimed execution for the required work product and observations. Apply the applicable evidence and limitation requirements in it-role-workflows/references/fraud-monitoring-assessment-method.md and the shared technical-security-evidence-assessment.md lifecycle. For banking scope, record applicability using banking-ict-assessment-applicability.md.
  Required fields: `plan_ref`, `baseline_ref`, `evidence_refs`, `criterion_outcomes`, `transaction_integrity`, `interface_security`, `identity_access`, `data_protection`, `monitoring`, `vulnerability_management`, `coverage`, `limitations`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

<a id="output-fraud-monitoring-platform-security-assessment-4"></a>

## platform, transaction integrity and access security findings

**Producer:** Application Security Engineer.

**Basis:** JAI-authored source handoff practice; supplements the existing workflow gate without granting authority.

### Required information (MUST)

- Supply scoped transaction integrity, platform, interface, identity/access, data protection, monitoring and vulnerability-management findings bound to exact criteria and sources.
- Report pending and unsupported evidence, actual coverage and limitations. Keep raw supplied material and transaction data inside authorized custody.

### Conditionally required information


### Optional information (MAY)


**Receiving condition:** Outcomes bind exact evidence revisions and attributable observations for each criterion. Missing, unsupported or contradictory evidence remains indeterminate; raw transactions and configuration stay within approved custody

Unknown applicability and missing evidence remain explicit gaps. A proposed contract, a drafted decision or a successful rendition grants no acceptance or release permission.

<a id="output-handoff-fraud-monitoring-platform-security-assessment-5"></a>

## decision integrity, privileged control and operational resilience findings

**Handoff content contract:** `handoff/fraud-monitoring-platform-security-assessment:5`.

**Basis:** JAI-authored exact handoff information; complements the source gate and role obligations without granting authority.

These requirements supplement the linked role output contracts. A related policy or published view does not replace the specific decision or repository/interchange records required here.

### Required information (MUST)

- **`handoff_fraud_decision_resilience_findings`**: For decision integrity, privileged control and operational resilience findings, supply the actual versioned fraud decision resilience findings record, including plan_ref, evidence_refs, criterion_outcomes, rule_threshold_governance, decision_integrity, model_applicability, case_access, audit_integrity, recovery, availability, fail_behavior, supplier_responsibilities, coverage, limitations. Independently assess the evidence against this exact criterion: Evidence supports actual privilege, approval, decision, audit and failure/recovery behavior claims. Unknown model applicability, undocumented fail behavior or untested resilience leaves affected conclusions pending. Do not substitute a related policy, plan or claimed execution for the required work product and observations. Apply the applicable evidence and limitation requirements in it-role-workflows/references/fraud-monitoring-assessment-method.md and the shared technical-security-evidence-assessment.md lifecycle. For banking scope, record applicability using banking-ict-assessment-applicability.md.
  Required fields: `plan_ref`, `evidence_refs`, `criterion_outcomes`, `rule_threshold_governance`, `decision_integrity`, `model_applicability`, `case_access`, `audit_integrity`, `recovery`, `availability`, `fail_behavior`, `supplier_responsibilities`, `coverage`, `limitations`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

The existing authenticated receiver reviews each required unit against this exact handoff. A content record alone does not grant acceptance or release.

### Context-selected alternatives

Alternative bindings replace the base obligations for the selected path. Select the path from the reviewed intake context and the workflow operating profile; requirements from other paths are not cumulative.

**Selected path:** `supplied-evidence`.

**Producer:** `security-engineer`; **receiver:** `it-risk-manager`.

**Receiving condition:** Evidence supports actual privilege, approval, decision, audit and failure/recovery behavior claims. Unknown model applicability, undocumented fail behavior or untested resilience leaves affected conclusions pending

**Next:** Step 6.

**Role output contracts:** Source-owned handoff only.

- **`handoff_fraud_decision_resilience_findings`**: For decision integrity, privileged control and operational resilience findings, supply the actual versioned fraud decision resilience findings record, including plan_ref, evidence_refs, criterion_outcomes, rule_threshold_governance, decision_integrity, model_applicability, case_access, audit_integrity, recovery, availability, fail_behavior, supplier_responsibilities, coverage, limitations. Independently assess the evidence against this exact criterion: Evidence supports actual privilege, approval, decision, audit and failure/recovery behavior claims. Unknown model applicability, undocumented fail behavior or untested resilience leaves affected conclusions pending. Do not substitute a related policy, plan or claimed execution for the required work product and observations. Apply the applicable evidence and limitation requirements in it-role-workflows/references/fraud-monitoring-assessment-method.md and the shared technical-security-evidence-assessment.md lifecycle. For banking scope, record applicability using banking-ict-assessment-applicability.md.
  Required fields: `plan_ref`, `evidence_refs`, `criterion_outcomes`, `rule_threshold_governance`, `decision_integrity`, `model_applicability`, `case_access`, `audit_integrity`, `recovery`, `availability`, `fail_behavior`, `supplier_responsibilities`, `coverage`, `limitations`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

<a id="output-fraud-monitoring-platform-security-assessment-5"></a>

## decision integrity, privileged control and operational resilience findings

**Producer:** Security Engineer.

**Basis:** JAI-authored source handoff practice; supplements the existing workflow gate without granting authority.

### Required information (MUST)

- Supply evidence of privileged decision and rule/threshold governance, applicable model governance, case access and audit integrity, and resilience, recovery, fail behavior and supplier responsibilities.
- Preserve control applicability and unsupported conclusions, especially missing dual-control approval, audit or behavioral resilience evidence.

### Conditionally required information


### Optional information (MAY)


**Receiving condition:** Evidence supports actual privilege, approval, decision, audit and failure/recovery behavior claims. Unknown model applicability, undocumented fail behavior or untested resilience leaves affected conclusions pending

Unknown applicability and missing evidence remain explicit gaps. A proposed contract, a drafted decision or a successful rendition grants no acceptance or release permission.

<a id="output-handoff-fraud-monitoring-platform-security-assessment-6"></a>

## technical and executive assessment reports and exception register

**Handoff content contract:** `handoff/fraud-monitoring-platform-security-assessment:6`.

**Basis:** JAI-authored exact handoff information; complements the source gate and role obligations without granting authority.

These requirements supplement the linked role output contracts. A related policy or published view does not replace the specific decision or repository/interchange records required here.

### Required information (MUST)

- **`handoff_technical_assessment_report`**: For technical and executive assessment reports and exception register, supply the actual versioned technical assessment report record, including report_ref, plan_ref, scope_ref, evidence_refs, attribution, criterion_outcomes, coverage, limitations, assessed_impact, technical_report_ref, executive_report_ref, exception_register_ref, prioritized_remediation_refs, assessment_participants. Independently assess the evidence against this exact criterion: Reports identify exact evidence and method revisions, coverage and limitations, accountable actions and unresolved mandatory questions. Regulatory and policy applicability are recorded separately and commercial detection effectiveness is excluded. Do not substitute a related policy, plan or claimed execution for the required work product and observations. Apply the applicable evidence and limitation requirements in it-role-workflows/references/fraud-monitoring-assessment-method.md and the shared technical-security-evidence-assessment.md lifecycle. For banking scope, record applicability using banking-ict-assessment-applicability.md.
  Required fields: `report_ref`, `plan_ref`, `scope_ref`, `evidence_refs`, `attribution`, `criterion_outcomes`, `coverage`, `limitations`, `assessed_impact`, `technical_report_ref`, `executive_report_ref`, `exception_register_ref`, `prioritized_remediation_refs`, `assessment_participants`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

The existing authenticated receiver reviews each required unit against this exact handoff. A content record alone does not grant acceptance or release.

### Context-selected alternatives

Alternative bindings replace the base obligations for the selected path. Select the path from the reviewed intake context and the workflow operating profile; requirements from other paths are not cumulative.

**Selected path:** `supplied-evidence`.

**Producer:** `it-risk-manager`; **receiver:** `internal-it-auditor`.

**Receiving condition:** Reports identify exact evidence and method revisions, coverage and limitations, accountable actions and unresolved mandatory questions. Regulatory and policy applicability are recorded separately and commercial detection effectiveness is excluded

**Next:** Step 7.

**Role output contracts:** Source-owned handoff only.

- **`handoff_technical_assessment_report`**: For technical and executive assessment reports and exception register, supply the actual versioned technical assessment report record, including report_ref, plan_ref, scope_ref, evidence_refs, attribution, criterion_outcomes, coverage, limitations, assessed_impact, technical_report_ref, executive_report_ref, exception_register_ref, prioritized_remediation_refs, assessment_participants. Independently assess the evidence against this exact criterion: Reports identify exact evidence and method revisions, coverage and limitations, accountable actions and unresolved mandatory questions. Regulatory and policy applicability are recorded separately and commercial detection effectiveness is excluded. Do not substitute a related policy, plan or claimed execution for the required work product and observations. Apply the applicable evidence and limitation requirements in it-role-workflows/references/fraud-monitoring-assessment-method.md and the shared technical-security-evidence-assessment.md lifecycle. For banking scope, record applicability using banking-ict-assessment-applicability.md.
  Required fields: `report_ref`, `plan_ref`, `scope_ref`, `evidence_refs`, `attribution`, `criterion_outcomes`, `coverage`, `limitations`, `assessed_impact`, `technical_report_ref`, `executive_report_ref`, `exception_register_ref`, `prioritized_remediation_refs`, `assessment_participants`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

<a id="output-fraud-monitoring-platform-security-assessment-6"></a>

## technical and executive assessment reports and exception register

**Producer:** IT Risk Manager.

**Basis:** JAI-authored source handoff practice; supplements the existing workflow gate without granting authority.

### Required information (MUST)

- Bind each reported observation and outcome to the exact assessment plan, criterion, method and evidence revisions.
- Report scope, demonstrated coverage, indeterminate criteria and evidentiary limitations. Claim impact only where supported by observation.
- Supply technical and executive report references with traceable findings, exception and approval register, prioritized remediation recommendations and participant identities.
- Keep evidence-based outcomes, professional risk interpretation and the accountable owner decision distinguishable.

### Conditionally required information


### Optional information (MAY)


**Receiving condition:** Reports identify exact evidence and method revisions, coverage and limitations, accountable actions and unresolved mandatory questions. Regulatory and policy applicability are recorded separately and commercial detection effectiveness is excluded

Unknown applicability and missing evidence remain explicit gaps. A proposed contract, a drafted decision or a successful rendition grants no acceptance or release permission.

<a id="output-handoff-fraud-monitoring-platform-security-assessment-7"></a>

## independent technical assessment review

**Handoff content contract:** `handoff/fraud-monitoring-platform-security-assessment:7`.

**Basis:** JAI-authored exact handoff information; complements the source gate and role obligations without granting authority.

These requirements supplement the linked role output contracts. A related policy or published view does not replace the specific decision or repository/interchange records required here.

### Required information (MUST)

- **`handoff_technical_assessment_independent_review`**: For independent technical assessment review, supply the actual versioned technical assessment independent review record, including review_ref, report_ref, reviewer, independence, assessment_participants, criteria_refs, evidence_refs, findings, verdict. Independently assess the evidence against this exact criterion: Reviewer independence from assessment authors and control operators is evidenced; review binds exact report/criterion/evidence revisions, findings and verdict. Failed or unsupported review blocks assessment use. Do not substitute a related policy, plan or claimed execution for the required work product and observations. Apply the applicable evidence and limitation requirements in it-role-workflows/references/fraud-monitoring-assessment-method.md and the shared technical-security-evidence-assessment.md lifecycle. For banking scope, record applicability using banking-ict-assessment-applicability.md.
  Required fields: `review_ref`, `report_ref`, `reviewer`, `independence`, `assessment_participants`, `criteria_refs`, `evidence_refs`, `findings`, `verdict`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

The existing authenticated receiver reviews each required unit against this exact handoff. A content record alone does not grant acceptance or release.

### Context-selected alternatives

Alternative bindings replace the base obligations for the selected path. Select the path from the reviewed intake context and the workflow operating profile; requirements from other paths are not cumulative.

**Selected path:** `supplied-evidence`.

**Producer:** `internal-it-auditor`; **receiver:** `control-owner`.

**Receiving condition:** Reviewer independence from assessment authors and control operators is evidenced; review binds exact report/criterion/evidence revisions, findings and verdict. Failed or unsupported review blocks assessment use

**Next:** Step 8.

**Role output contracts:** Source-owned handoff only.

- **`handoff_technical_assessment_independent_review`**: For independent technical assessment review, supply the actual versioned technical assessment independent review record, including review_ref, report_ref, reviewer, independence, assessment_participants, criteria_refs, evidence_refs, findings, verdict. Independently assess the evidence against this exact criterion: Reviewer independence from assessment authors and control operators is evidenced; review binds exact report/criterion/evidence revisions, findings and verdict. Failed or unsupported review blocks assessment use. Do not substitute a related policy, plan or claimed execution for the required work product and observations. Apply the applicable evidence and limitation requirements in it-role-workflows/references/fraud-monitoring-assessment-method.md and the shared technical-security-evidence-assessment.md lifecycle. For banking scope, record applicability using banking-ict-assessment-applicability.md.
  Required fields: `review_ref`, `report_ref`, `reviewer`, `independence`, `assessment_participants`, `criteria_refs`, `evidence_refs`, `findings`, `verdict`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

<a id="output-fraud-monitoring-platform-security-assessment-7"></a>

## independent technical assessment review

**Producer:** Internal IT Auditor.

**Basis:** JAI-authored source handoff practice; supplements the existing workflow gate without granting authority.

### Required information (MUST)

- Record the named reviewer, actual independence from all assessment authors and control operators, exact dossier, criteria and evidence revisions.
- Record the reviewed findings, gaps and verdict. Return unsupported claims and failed review to accountable authors; hold intended use until the required independent review is established.

### Conditionally required information


### Optional information (MAY)


**Receiving condition:** Reviewer independence from assessment authors and control operators is evidenced; review binds exact report/criterion/evidence revisions, findings and verdict. Failed or unsupported review blocks assessment use

Unknown applicability and missing evidence remain explicit gaps. A proposed contract, a drafted decision or a successful rendition grants no acceptance or release permission.

<a id="output-handoff-fraud-monitoring-platform-security-assessment-8"></a>

## assessment response record

**Handoff content contract:** `handoff/fraud-monitoring-platform-security-assessment:8`.

**Basis:** JAI-authored exact handoff information; complements the source gate and role obligations without granting authority.

These requirements supplement the linked role output contracts. A related policy or published view does not replace the specific decision or repository/interchange records required here.

### Required information (MUST)

- **`handoff_technical_assessment_response`**: For assessment response record, supply the actual versioned technical assessment response record, including report_ref, intended_use, finding_dispositions, accountable_receivers, authority_applicability, referral_outcomes, review_ref. Independently assess the evidence against this exact criterion: Response binds the exact independently reviewed report and intended use. Required named human authority disposition and current scoped referral permission are recorded; each referral has acknowledgment or held transfer. Unmet mandatory criteria hold intended use and treatment is referred separately. Do not substitute a related policy, plan or claimed execution for the required work product and observations. Apply the applicable evidence and limitation requirements in it-role-workflows/references/fraud-monitoring-assessment-method.md and the shared technical-security-evidence-assessment.md lifecycle. For banking scope, record applicability using banking-ict-assessment-applicability.md.
  Required fields: `report_ref`, `intended_use`, `finding_dispositions`, `accountable_receivers`, `authority_applicability`, `referral_outcomes`, `review_ref`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

The existing authenticated receiver reviews each required unit against this exact handoff. A content record alone does not grant acceptance or release.

### Context-selected alternatives

Alternative bindings replace the base obligations for the selected path. Select the path from the reviewed intake context and the workflow operating profile; requirements from other paths are not cumulative.

**Selected path:** `supplied-evidence`.

**Producer:** `control-owner`; **receiver:** `engagement:named-authority`.

**Receiving condition:** Response binds the exact independently reviewed report and intended use. Required named human authority disposition and current scoped referral permission are recorded; each referral has acknowledgment or held transfer. Unmet mandatory criteria hold intended use and treatment is referred separately

**Next:** Terminal disposition; no downstream step.

**Role output contracts:** Source-owned handoff only.

- **`handoff_technical_assessment_response`**: For assessment response record, supply the actual versioned technical assessment response record, including report_ref, intended_use, finding_dispositions, accountable_receivers, authority_applicability, referral_outcomes, review_ref. Independently assess the evidence against this exact criterion: Response binds the exact independently reviewed report and intended use. Required named human authority disposition and current scoped referral permission are recorded; each referral has acknowledgment or held transfer. Unmet mandatory criteria hold intended use and treatment is referred separately. Do not substitute a related policy, plan or claimed execution for the required work product and observations. Apply the applicable evidence and limitation requirements in it-role-workflows/references/fraud-monitoring-assessment-method.md and the shared technical-security-evidence-assessment.md lifecycle. For banking scope, record applicability using banking-ict-assessment-applicability.md.
  Required fields: `report_ref`, `intended_use`, `finding_dispositions`, `accountable_receivers`, `authority_applicability`, `referral_outcomes`, `review_ref`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

<a id="output-fraud-monitoring-platform-security-assessment-8"></a>

## assessment response record

**Producer:** Control Owner.

**Basis:** JAI-authored source handoff practice; supplements the existing workflow gate without granting authority.

### Required information (MUST)

- Record response dispositions against the exact assessment report and intended use. Name the receiving duty for each action.
- Retain the attributed acknowledgement or held transfer for each referral.
- Reference the independent review for the exact report before recording the intended-use response; hold mandatory unsupported claims and absent authority.

### Conditionally required information

- **When:** A referral transfers supplied evidence. **Required:** Check current permission for the exact named recipient and scope before transfer. Record a blocked disposition if permission is absent, ambiguous or denied.
- **When:** Engagement policy reserves the disposition to a human. **Required:** Reference the human decision for the exact report and intended use.

### Optional information (MAY)


**Receiving condition:** Response binds the exact independently reviewed report and intended use. Required named human authority disposition and current scoped referral permission are recorded; each referral has acknowledgment or held transfer. Unmet mandatory criteria hold intended use and treatment is referred separately

Unknown applicability and missing evidence remain explicit gaps. A proposed contract, a drafted decision or a successful rendition grants no acceptance or release permission.
<!-- JAI:OUTPUT-CONTRACTS:END -->
