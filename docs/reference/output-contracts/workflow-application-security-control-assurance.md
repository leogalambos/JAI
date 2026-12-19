<!-- JAI:OUTPUT-CONTRACTS:START -->
# Enterprise application security integration and control assurance (SAST and SCA): source-owned handoff contracts

[Catalogue](index.md)

<a id="output-handoff-application-security-control-assurance-1"></a>

## integration mandate

**Handoff content contract:** `handoff/application-security-control-assurance:1`.

**Basis:** JAI-authored exact handoff information; complements the source gate and role obligations without granting authority.

These requirements supplement the linked role output contracts. A related policy or published view does not replace the specific decision or repository/interchange records required here.

### Required information (MUST)

- **`handoff_appsec_mandate`**: For integration mandate, supply the actual versioned appsec mandate record, including mandate_ref, application_scope, intended_use, policy_ref, owners, authorised_scope. Independently assess the evidence against this exact criterion: An accountable human records the bounded mandate and permitted work. Production changes require separate current authority.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `mandate_ref`, `application_scope`, `intended_use`, `policy_ref`, `owners`, `authorised_scope`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

The existing authenticated receiver reviews each required unit against this exact handoff. A content record alone does not grant acceptance or release.

### Context-selected alternatives

Alternative bindings replace the base obligations for the selected path. Select the path from the reviewed intake context and the workflow operating profile; requirements from other paths are not cumulative.

**Selected path:** `sast-integration`.

**Producer:** `engagement:named-authority`; **receiver:** `solution-architect`.

**Receiving condition:** An accountable human records the bounded mandate and permitted work. Production changes require separate current authority.

**Next:** Step 2.

**Role output contracts:** Source-owned handoff only.

- **`handoff_appsec_mandate`**: For integration mandate, supply the actual versioned appsec mandate record, including mandate_ref, application_scope, intended_use, policy_ref, owners, authorised_scope. Independently assess the evidence against this exact criterion: An accountable human records the bounded mandate and permitted work. Production changes require separate current authority.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `mandate_ref`, `application_scope`, `intended_use`, `policy_ref`, `owners`, `authorised_scope`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

**Selected path:** `sca-integration`.

**Producer:** `engagement:named-authority`; **receiver:** `solution-architect`.

**Receiving condition:** An accountable human records the bounded mandate and permitted work. Production changes require separate current authority.

**Next:** Step 2.

**Role output contracts:** Source-owned handoff only.

- **`handoff_appsec_mandate`**: For integration mandate, supply the actual versioned appsec mandate record, including mandate_ref, application_scope, intended_use, policy_ref, owners, authorised_scope. Independently assess the evidence against this exact criterion: An accountable human records the bounded mandate and permitted work. Production changes require separate current authority.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `mandate_ref`, `application_scope`, `intended_use`, `policy_ref`, `owners`, `authorised_scope`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

<a id="output-application-security-control-assurance-1"></a>

## integration mandate

**Producer:** Named authority.

**Basis:** JAI-authored source handoff practice; supplements the existing workflow gate without granting authority.

### Required information (MUST)

- Record the named application owner mandate, exact application and delivery scope, applicable policies, resources and permitted work.
- Identify accountable human authorities, delivery and control owners. Production changes require separate current authority.

### Conditionally required information


### Optional information (MAY)


**Receiving condition:** An accountable human records the bounded mandate and permitted work. Production changes require separate current authority.

Unknown applicability and missing evidence remain explicit gaps. A proposed contract, a drafted decision or a successful rendition grants no acceptance or release permission.

<a id="output-handoff-application-security-control-assurance-2"></a>

## current-state baseline and readiness architecture decision

**Handoff content contract:** `handoff/application-security-control-assurance:2`.

**Basis:** JAI-authored exact handoff information; complements the source gate and role obligations without granting authority.

These requirements supplement the linked role output contracts. A related policy or published view does not replace the specific decision or repository/interchange records required here.

### Required information (MUST)

- **`handoff_appsec_current_state`**: For current-state baseline and readiness architecture decision, supply the actual versioned appsec current state record, including mandate_ref, application_inventory, repository_inventory, build_inventory, artifact_inventory, delivery_paths, coverage_gaps, owners, architecture_decision_ref, feasibility_evidence, pending_prerequisites. Independently assess the evidence against this exact criterion: The independent inventory denominator, exact revisions, current coverage and gaps reconcile to the requested scope. The readiness decision records the feasible integration option, evidence, constraints, and pending prerequisites.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `mandate_ref`, `application_inventory`, `repository_inventory`, `build_inventory`, `artifact_inventory`, `delivery_paths`, `coverage_gaps`, `owners`, `architecture_decision_ref`, `feasibility_evidence`, `pending_prerequisites`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

The existing authenticated receiver reviews each required unit against this exact handoff. A content record alone does not grant acceptance or release.

### Context-selected alternatives

Alternative bindings replace the base obligations for the selected path. Select the path from the reviewed intake context and the workflow operating profile; requirements from other paths are not cumulative.

**Selected path:** `sast-integration`.

**Producer:** `solution-architect`; **receiver:** `secure-delivery-devsecops-architect`.

**Receiving condition:** The independent inventory denominator, exact revisions, current coverage and gaps reconcile to the requested scope. The readiness decision records the feasible integration option, evidence, constraints, and pending prerequisites.

**Next:** Step 3.

**Role output contracts:** `solution-architect:4`.

- **`handoff_appsec_current_state`**: For current-state baseline and readiness architecture decision, supply the actual versioned appsec current state record, including mandate_ref, application_inventory, repository_inventory, build_inventory, artifact_inventory, delivery_paths, coverage_gaps, owners, architecture_decision_ref, feasibility_evidence, pending_prerequisites. Independently assess the evidence against this exact criterion: The independent inventory denominator, exact revisions, current coverage and gaps reconcile to the requested scope. The readiness decision records the feasible integration option, evidence, constraints, and pending prerequisites.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `mandate_ref`, `application_inventory`, `repository_inventory`, `build_inventory`, `artifact_inventory`, `delivery_paths`, `coverage_gaps`, `owners`, `architecture_decision_ref`, `feasibility_evidence`, `pending_prerequisites`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

**Selected path:** `sca-integration`.

**Producer:** `solution-architect`; **receiver:** `secure-delivery-devsecops-architect`.

**Receiving condition:** The independent inventory denominator, exact revisions, current coverage and gaps reconcile to the requested scope. The readiness decision records the feasible integration option, evidence, constraints, and pending prerequisites.

**Next:** Step 3.

**Role output contracts:** `solution-architect:4`.

- **`handoff_appsec_current_state`**: For current-state baseline and readiness architecture decision, supply the actual versioned appsec current state record, including mandate_ref, application_inventory, repository_inventory, build_inventory, artifact_inventory, delivery_paths, coverage_gaps, owners, architecture_decision_ref, feasibility_evidence, pending_prerequisites. Independently assess the evidence against this exact criterion: The independent inventory denominator, exact revisions, current coverage and gaps reconcile to the requested scope. The readiness decision records the feasible integration option, evidence, constraints, and pending prerequisites.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `mandate_ref`, `application_inventory`, `repository_inventory`, `build_inventory`, `artifact_inventory`, `delivery_paths`, `coverage_gaps`, `owners`, `architecture_decision_ref`, `feasibility_evidence`, `pending_prerequisites`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

<a id="output-handoff-application-security-control-assurance-3"></a>

## security control design

**Handoff content contract:** `handoff/application-security-control-assurance:3`.

**Basis:** JAI-authored exact handoff information; complements the source gate and role obligations without granting authority.

These requirements supplement the linked role output contracts. A related policy or published view does not replace the specific decision or repository/interchange records required here.

### Required information (MUST)

- **`handoff_appsec_design`**: For security control design, supply the actual versioned appsec design record, including scope_ref, risk_refs, requirements, policy_ref, product_applicability, coverage_criteria, evidence_validity, exception_rules, authority_matrix, qualification_plan. Independently assess the evidence against this exact criterion: Risk, mandatory coverage, evidence validity, decision authority and negative cases trace to testable requirements. Product edition and version applicability are confirmed or pending.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `scope_ref`, `risk_refs`, `requirements`, `policy_ref`, `product_applicability`, `coverage_criteria`, `evidence_validity`, `exception_rules`, `authority_matrix`, `qualification_plan`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

The existing authenticated receiver reviews each required unit against this exact handoff. A content record alone does not grant acceptance or release.

### Context-selected alternatives

Alternative bindings replace the base obligations for the selected path. Select the path from the reviewed intake context and the workflow operating profile; requirements from other paths are not cumulative.

**Selected path:** `sast-integration`.

**Producer:** `secure-delivery-devsecops-architect`; **receiver:** `application-security-engineer`.

**Receiving condition:** Risk, mandatory coverage, evidence validity, decision authority and negative cases trace to testable requirements. Product edition and version applicability are confirmed or pending.

**Next:** Step 4.

**Role output contracts:** `secure-delivery-devsecops-architect:2`.

- **`handoff_appsec_design`**: For security control design, supply the actual versioned appsec design record, including scope_ref, risk_refs, requirements, policy_ref, product_applicability, coverage_criteria, evidence_validity, exception_rules, authority_matrix, qualification_plan. Independently assess the evidence against this exact criterion: Risk, mandatory coverage, evidence validity, decision authority and negative cases trace to testable requirements. Product edition and version applicability are confirmed or pending.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `scope_ref`, `risk_refs`, `requirements`, `policy_ref`, `product_applicability`, `coverage_criteria`, `evidence_validity`, `exception_rules`, `authority_matrix`, `qualification_plan`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

**Selected path:** `sca-integration`.

**Producer:** `secure-delivery-devsecops-architect`; **receiver:** `application-security-engineer`.

**Receiving condition:** Risk, mandatory coverage, evidence validity, decision authority and negative cases trace to testable requirements. Product edition and version applicability are confirmed or pending.

**Next:** Step 4.

**Role output contracts:** `secure-delivery-devsecops-architect:2`.

- **`handoff_appsec_design`**: For security control design, supply the actual versioned appsec design record, including scope_ref, risk_refs, requirements, policy_ref, product_applicability, coverage_criteria, evidence_validity, exception_rules, authority_matrix, qualification_plan. Independently assess the evidence against this exact criterion: Risk, mandatory coverage, evidence validity, decision authority and negative cases trace to testable requirements. Product edition and version applicability are confirmed or pending.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `scope_ref`, `risk_refs`, `requirements`, `policy_ref`, `product_applicability`, `coverage_criteria`, `evidence_validity`, `exception_rules`, `authority_matrix`, `qualification_plan`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

<a id="output-handoff-application-security-control-assurance-4"></a>

## method control configuration and evidence baseline

**Handoff content contract:** `handoff/application-security-control-assurance:4`.

**Basis:** JAI-authored exact handoff information; complements the source gate and role obligations without granting authority.

These requirements supplement the linked role output contracts. A related policy or published view does not replace the specific decision or repository/interchange records required here.

### Required information (MUST)

- **`handoff_appsec_method_baseline`**: For method control configuration and evidence baseline, supply the actual versioned appsec method baseline record, including design_ref, scope_ref, product_version, profile_ref, configuration_ref, technical_observations, finding_dispositions, coverage_limits, specialist_evidence_record. Independently assess the evidence against this exact criterion: The exact method, product, scope, analysis policy and exclusions are justified, versioned and attributable. Findings retain original evidence and limits. Specialist evidence is pinned to its producer, assignment scope, source revisions, findings and limits.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `design_ref`, `scope_ref`, `product_version`, `profile_ref`, `configuration_ref`, `technical_observations`, `finding_dispositions`, `coverage_limits`, `specialist_evidence_record`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

The existing authenticated receiver reviews each required unit against this exact handoff. A content record alone does not grant acceptance or release.

### Context-selected alternatives

Alternative bindings replace the base obligations for the selected path. Select the path from the reviewed intake context and the workflow operating profile; requirements from other paths are not cumulative.

**Selected path:** `sast-integration`.

**Producer:** `application-security-engineer`; **receiver:** `ci-cd-platform-engineer`.

**Receiving condition:** Reconcile the repository and module inventory, supported languages and frameworks, source and build prerequisites, full or incremental analysis, rules, exclusions and baseline. Bind product guidance and installed version and edition to confirmed applicability. Keep security findings distinct from code quality; record attributed triage and unresolved coverage. Reference the versioned specialist evidence record when the specialist contributes separately and record the accountable base-role disposition; otherwise identify the actual enrolled producer and its method evidence.

**Next:** Step 5.

**Role output contracts:** `application-security-engineer:2`.

- **`handoff_sast_method_baseline`**: Reconcile the repository and module inventory, supported languages and frameworks, source and build prerequisites, full or incremental analysis, rules, exclusions and baseline. Bind product guidance and installed version and edition to confirmed applicability. Keep security findings distinct from code quality; record attributed triage and unresolved coverage. Reference the versioned specialist evidence record when the specialist contributes separately and record the accountable base-role disposition; otherwise identify the actual enrolled producer and its method evidence.
  Required fields: `design_ref`, `repository_revisions`, `language_framework_inventory`, `module_inventory`, `build_prerequisites`, `product_version`, `product_edition`, `product_profile_ref`, `analyzer_profile`, `rule_revision`, `analysis_mode`, `baseline_ref`, `scope_exclusions`, `finding_dispositions`, `coverage_limits`, `specialist_evidence_record`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

**Selected path:** `sca-integration`.

**Producer:** `application-security-engineer`; **receiver:** `ci-cd-platform-engineer`.

**Receiving condition:** Reconcile resolved direct and transitive components, supported ecosystems and applicable binary or container scope to exact artifacts. Bind product guidance and installed version and edition to confirmed applicability. Record SBOM scope, provenance, vulnerability and licence policy and triage. Component detection alone cannot establish runtime exposure or exploitability. Reference the versioned specialist evidence record when the specialist contributes separately and record the accountable base-role disposition; otherwise identify the actual enrolled producer and its method evidence.

**Next:** Step 5.

**Role output contracts:** `application-security-engineer:2`.

- **`handoff_sca_method_baseline`**: Reconcile resolved direct and transitive components, supported ecosystems and applicable binary or container scope to exact artifacts. Bind product guidance and installed version and edition to confirmed applicability. Record SBOM scope, provenance, vulnerability and licence policy and triage. Component detection alone cannot establish runtime exposure or exploitability. Reference the versioned specialist evidence record when the specialist contributes separately and record the accountable base-role disposition; otherwise identify the actual enrolled producer and its method evidence.
  Required fields: `design_ref`, `artifact_digests`, `resolved_dependency_inventory`, `package_ecosystems`, `product_version`, `product_edition`, `product_profile_ref`, `profile_ref`, `sbom_ref`, `provenance_ref`, `vulnerability_data_ref`, `licence_policy`, `finding_dispositions`, `coverage_limits`, `specialist_evidence_record`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

<a id="output-handoff-application-security-control-assurance-5"></a>

## reviewed delivery integration and gate evidence

**Handoff content contract:** `handoff/application-security-control-assurance:5`.

**Basis:** JAI-authored exact handoff information; complements the source gate and role obligations without granting authority.

These requirements supplement the linked role output contracts. A related policy or published view does not replace the specific decision or repository/interchange records required here.

### Required information (MUST)

- **`handoff_appsec_integration`**: For reviewed delivery integration and gate evidence, supply the actual versioned appsec integration record, including design_ref, profile_ref, pipeline_revision, repository_revision, subject_binding, evidence_integrity, gate_policy, integration_tests, negative_results, recovery. Independently assess the evidence against this exact criterion: Evidence binds immutable subjects to the policy and control run. Tested missing, failed, stale, mismatched and unauthorised evidence cannot satisfy mandatory promotion conditions.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `design_ref`, `profile_ref`, `pipeline_revision`, `repository_revision`, `subject_binding`, `evidence_integrity`, `gate_policy`, `integration_tests`, `negative_results`, `recovery`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

The existing authenticated receiver reviews each required unit against this exact handoff. A content record alone does not grant acceptance or release.

### Context-selected alternatives

Alternative bindings replace the base obligations for the selected path. Select the path from the reviewed intake context and the workflow operating profile; requirements from other paths are not cumulative.

**Selected path:** `sast-integration`.

**Producer:** `ci-cd-platform-engineer`; **receiver:** `test-manager`.

**Receiving condition:** Evidence binds immutable subjects to the policy and control run. Tested missing, failed, stale, mismatched and unauthorised evidence cannot satisfy mandatory promotion conditions.

**Next:** Step 6.

**Role output contracts:** `ci-cd-platform-engineer:1`.

- **`handoff_appsec_integration`**: For reviewed delivery integration and gate evidence, supply the actual versioned appsec integration record, including design_ref, profile_ref, pipeline_revision, repository_revision, subject_binding, evidence_integrity, gate_policy, integration_tests, negative_results, recovery. Independently assess the evidence against this exact criterion: Evidence binds immutable subjects to the policy and control run. Tested missing, failed, stale, mismatched and unauthorised evidence cannot satisfy mandatory promotion conditions.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `design_ref`, `profile_ref`, `pipeline_revision`, `repository_revision`, `subject_binding`, `evidence_integrity`, `gate_policy`, `integration_tests`, `negative_results`, `recovery`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

**Selected path:** `sca-integration`.

**Producer:** `ci-cd-platform-engineer`; **receiver:** `test-manager`.

**Receiving condition:** Evidence binds immutable subjects to the policy and control run. Tested missing, failed, stale, mismatched and unauthorised evidence cannot satisfy mandatory promotion conditions.

**Next:** Step 6.

**Role output contracts:** `ci-cd-platform-engineer:1`.

- **`handoff_appsec_integration`**: For reviewed delivery integration and gate evidence, supply the actual versioned appsec integration record, including design_ref, profile_ref, pipeline_revision, repository_revision, subject_binding, evidence_integrity, gate_policy, integration_tests, negative_results, recovery. Independently assess the evidence against this exact criterion: Evidence binds immutable subjects to the policy and control run. Tested missing, failed, stale, mismatched and unauthorised evidence cannot satisfy mandatory promotion conditions.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `design_ref`, `profile_ref`, `pipeline_revision`, `repository_revision`, `subject_binding`, `evidence_integrity`, `gate_policy`, `integration_tests`, `negative_results`, `recovery`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

<a id="output-handoff-application-security-control-assurance-6"></a>

## qualification verdict

**Handoff content contract:** `handoff/application-security-control-assurance:6`.

**Basis:** JAI-authored exact handoff information; complements the source gate and role obligations without granting authority.

These requirements supplement the linked role output contracts. A related policy or published view does not replace the specific decision or repository/interchange records required here.

### Required information (MUST)

- **`handoff_appsec_qualification`**: For qualification verdict, supply the actual versioned appsec qualification record, including plan_ref, tested_revisions, expected_coverage, observed_coverage, positive_results, negative_results, validity_results, limits, verdict. Independently assess the evidence against this exact criterion: Applicable positive and negative outcomes, coverage denominator, actual tested versions and untested scope trace to requirements. Failed or missing mandatory evidence blocks qualification.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `plan_ref`, `tested_revisions`, `expected_coverage`, `observed_coverage`, `positive_results`, `negative_results`, `validity_results`, `limits`, `verdict`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

The existing authenticated receiver reviews each required unit against this exact handoff. A content record alone does not grant acceptance or release.

### Context-selected alternatives

Alternative bindings replace the base obligations for the selected path. Select the path from the reviewed intake context and the workflow operating profile; requirements from other paths are not cumulative.

**Selected path:** `sast-integration`.

**Producer:** `test-manager`; **receiver:** `control-owner`.

**Receiving condition:** Independent qualification reconciles module and language coverage, build requirements, baseline validity, partial runs, rule behavior and evidence binding to exact source. Missing, stale, partial or failed mandatory analysis and disputed gate outcomes are tested. Preserve limits and actual observations.

**Next:** Step 7.

**Role output contracts:** `test-manager:2`.

- **`handoff_sast_qualification`**: Independent qualification reconciles module and language coverage, build requirements, baseline validity, partial runs, rule behavior and evidence binding to exact source. Missing, stale, partial or failed mandatory analysis and disputed gate outcomes are tested. Preserve limits and actual observations.
  Required fields: `plan_ref`, `source_revision`, `build_revision`, `analyzer_revision`, `expected_module_scope`, `observed_analysis_scope`, `coverage_results`, `finding_validation`, `gate_negative_results`, `rescan_evidence`, `limits`, `verdict`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

**Selected path:** `sca-integration`.

**Producer:** `test-manager`; **receiver:** `control-owner`.

**Receiving condition:** Independent qualification reconciles direct and transitive components, applicable containers and binaries and SBOM scope to exact released artifact identities. Test wrong digest, stale data, incomplete coverage and policy or exception enforcement. Record rebuild and rescan evidence without inferring runtime exposure.

**Next:** Step 7.

**Role output contracts:** `test-manager:2`.

- **`handoff_sca_qualification`**: Independent qualification reconciles direct and transitive components, applicable containers and binaries and SBOM scope to exact released artifact identities. Test wrong digest, stale data, incomplete coverage and policy or exception enforcement. Record rebuild and rescan evidence without inferring runtime exposure.
  Required fields: `plan_ref`, `artifact_digests`, `sbom_ref`, `expected_component_scope`, `observed_component_scope`, `dependency_resolution_results`, `provenance_results`, `vulnerability_licence_results`, `gate_negative_results`, `rebuild_rescan_evidence`, `limits`, `verdict`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

<a id="output-handoff-application-security-control-assurance-7"></a>

## control qualification dossier

**Handoff content contract:** `handoff/application-security-control-assurance:7`.

**Basis:** JAI-authored exact handoff information; complements the source gate and role obligations without granting authority.

These requirements supplement the linked role output contracts. A related policy or published view does not replace the specific decision or repository/interchange records required here.

### Required information (MUST)

- **`handoff_appsec_dossier`**: For control qualification dossier, supply the actual versioned appsec dossier record, including design_ref, implementation_refs, qualification_ref, qualified_scope, unresolved_criteria, exceptions, findings_ref, runbook, owners, metrics, requalification_triggers. Independently assess the evidence against this exact criterion: The versioned dossier has accountable owners, qualified scope, runbook, requalification triggers and referred findings. Unsupported effectiveness remains unresolved.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `design_ref`, `implementation_refs`, `qualification_ref`, `qualified_scope`, `unresolved_criteria`, `exceptions`, `findings_ref`, `runbook`, `owners`, `metrics`, `requalification_triggers`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

The existing authenticated receiver reviews each required unit against this exact handoff. A content record alone does not grant acceptance or release.

### Context-selected alternatives

Alternative bindings replace the base obligations for the selected path. Select the path from the reviewed intake context and the workflow operating profile; requirements from other paths are not cumulative.

**Selected path:** `sast-integration`.

**Producer:** `control-owner`; **receiver:** `internal-it-auditor`.

**Receiving condition:** The versioned dossier has accountable owners, qualified scope, runbook, requalification triggers and referred findings. Unsupported effectiveness remains unresolved.

**Next:** Step 8.

**Role output contracts:** `control-owner:2`.

- **`handoff_appsec_dossier`**: For control qualification dossier, supply the actual versioned appsec dossier record, including design_ref, implementation_refs, qualification_ref, qualified_scope, unresolved_criteria, exceptions, findings_ref, runbook, owners, metrics, requalification_triggers. Independently assess the evidence against this exact criterion: The versioned dossier has accountable owners, qualified scope, runbook, requalification triggers and referred findings. Unsupported effectiveness remains unresolved.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `design_ref`, `implementation_refs`, `qualification_ref`, `qualified_scope`, `unresolved_criteria`, `exceptions`, `findings_ref`, `runbook`, `owners`, `metrics`, `requalification_triggers`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

**Selected path:** `sca-integration`.

**Producer:** `control-owner`; **receiver:** `internal-it-auditor`.

**Receiving condition:** The versioned dossier has accountable owners, qualified scope, runbook, requalification triggers and referred findings. Unsupported effectiveness remains unresolved.

**Next:** Step 8.

**Role output contracts:** `control-owner:2`.

- **`handoff_appsec_dossier`**: For control qualification dossier, supply the actual versioned appsec dossier record, including design_ref, implementation_refs, qualification_ref, qualified_scope, unresolved_criteria, exceptions, findings_ref, runbook, owners, metrics, requalification_triggers. Independently assess the evidence against this exact criterion: The versioned dossier has accountable owners, qualified scope, runbook, requalification triggers and referred findings. Unsupported effectiveness remains unresolved.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `design_ref`, `implementation_refs`, `qualification_ref`, `qualified_scope`, `unresolved_criteria`, `exceptions`, `findings_ref`, `runbook`, `owners`, `metrics`, `requalification_triggers`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

<a id="output-handoff-application-security-control-assurance-8"></a>

## independent assurance report

**Handoff content contract:** `handoff/application-security-control-assurance:8`.

**Basis:** JAI-authored exact handoff information; complements the source gate and role obligations without granting authority.

These requirements supplement the linked role output contracts. A related policy or published view does not replace the specific decision or repository/interchange records required here.

### Required information (MUST)

- **`handoff_appsec_independent_review`**: For independent assurance report, supply the actual versioned appsec independent review record, including reviewer, independence, dossier_ref, criteria_refs, evidence_refs, findings, limits, verdict. Independently assess the evidence against this exact criterion: A distinct reviewer identifies actual reviewed versions, independence, criteria, findings, limitations and verdict. Mandatory failures return to the responsible producer.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `reviewer`, `independence`, `dossier_ref`, `criteria_refs`, `evidence_refs`, `findings`, `limits`, `verdict`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

The existing authenticated receiver reviews each required unit against this exact handoff. A content record alone does not grant acceptance or release.

### Context-selected alternatives

Alternative bindings replace the base obligations for the selected path. Select the path from the reviewed intake context and the workflow operating profile; requirements from other paths are not cumulative.

**Selected path:** `sast-integration`.

**Producer:** `internal-it-auditor`; **receiver:** `engagement:named-authority`.

**Receiving condition:** A distinct reviewer identifies actual reviewed versions, independence, criteria, findings, limitations and verdict. Mandatory failures return to the responsible producer.

**Next:** Step 9.

**Role output contracts:** `internal-it-auditor:3`.

- **`handoff_appsec_independent_review`**: For independent assurance report, supply the actual versioned appsec independent review record, including reviewer, independence, dossier_ref, criteria_refs, evidence_refs, findings, limits, verdict. Independently assess the evidence against this exact criterion: A distinct reviewer identifies actual reviewed versions, independence, criteria, findings, limitations and verdict. Mandatory failures return to the responsible producer.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `reviewer`, `independence`, `dossier_ref`, `criteria_refs`, `evidence_refs`, `findings`, `limits`, `verdict`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

**Selected path:** `sca-integration`.

**Producer:** `internal-it-auditor`; **receiver:** `engagement:named-authority`.

**Receiving condition:** A distinct reviewer identifies actual reviewed versions, independence, criteria, findings, limitations and verdict. Mandatory failures return to the responsible producer.

**Next:** Step 9.

**Role output contracts:** `internal-it-auditor:3`.

- **`handoff_appsec_independent_review`**: For independent assurance report, supply the actual versioned appsec independent review record, including reviewer, independence, dossier_ref, criteria_refs, evidence_refs, findings, limits, verdict. Independently assess the evidence against this exact criterion: A distinct reviewer identifies actual reviewed versions, independence, criteria, findings, limitations and verdict. Mandatory failures return to the responsible producer.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `reviewer`, `independence`, `dossier_ref`, `criteria_refs`, `evidence_refs`, `findings`, `limits`, `verdict`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

**Selected path:** `sast-periodic-review`.

**Producer:** `internal-it-auditor`; **receiver:** `engagement:named-authority`.

**Receiving condition:** A distinct reviewer identifies actual reviewed versions, independence, criteria, findings, limitations and verdict. Mandatory failures return to the responsible producer.

**Next:** Step 9.

**Role output contracts:** `internal-it-auditor:3`.

- **`handoff_appsec_independent_review`**: For independent assurance report, supply the actual versioned appsec independent review record, including reviewer, independence, dossier_ref, criteria_refs, evidence_refs, findings, limits, verdict. Independently assess the evidence against this exact criterion: A distinct reviewer identifies actual reviewed versions, independence, criteria, findings, limitations and verdict. Mandatory failures return to the responsible producer.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `reviewer`, `independence`, `dossier_ref`, `criteria_refs`, `evidence_refs`, `findings`, `limits`, `verdict`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

**Selected path:** `sca-periodic-review`.

**Producer:** `internal-it-auditor`; **receiver:** `engagement:named-authority`.

**Receiving condition:** A distinct reviewer identifies actual reviewed versions, independence, criteria, findings, limitations and verdict. Mandatory failures return to the responsible producer.

**Next:** Step 9.

**Role output contracts:** `internal-it-auditor:3`.

- **`handoff_appsec_independent_review`**: For independent assurance report, supply the actual versioned appsec independent review record, including reviewer, independence, dossier_ref, criteria_refs, evidence_refs, findings, limits, verdict. Independently assess the evidence against this exact criterion: A distinct reviewer identifies actual reviewed versions, independence, criteria, findings, limitations and verdict. Mandatory failures return to the responsible producer.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `reviewer`, `independence`, `dossier_ref`, `criteria_refs`, `evidence_refs`, `findings`, `limits`, `verdict`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

<a id="output-handoff-application-security-control-assurance-9"></a>

## formal control disposition and operating handoff

**Handoff content contract:** `handoff/application-security-control-assurance:9`.

**Basis:** JAI-authored exact handoff information; complements the source gate and role obligations without granting authority.

These requirements supplement the linked role output contracts. A related policy or published view does not replace the specific decision or repository/interchange records required here.

### Required information (MUST)

- **`handoff_appsec_disposition`**: For formal control disposition and operating handoff, supply the actual versioned appsec disposition record, including review_ref, exact_scope, human_decision, authority_ref, effective_conditions, exception_disposition, runbook_ref, accountable_owner, review_date. Independently assess the evidence against this exact criterion: The decision binds the review, scope and effective conditions to the named human authority. Exceptions require separate current risk and policy decisions. This decision provides no release or production change authority.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `review_ref`, `exact_scope`, `human_decision`, `authority_ref`, `effective_conditions`, `exception_disposition`, `runbook_ref`, `accountable_owner`, `review_date`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

The existing authenticated receiver reviews each required unit against this exact handoff. A content record alone does not grant acceptance or release.

### Context-selected alternatives

Alternative bindings replace the base obligations for the selected path. Select the path from the reviewed intake context and the workflow operating profile; requirements from other paths are not cumulative.

**Selected path:** `sast-integration`.

**Producer:** `engagement:named-authority`; **receiver:** `engagement:named-authority`.

**Receiving condition:** The decision binds the review, scope and effective conditions to the named human authority. Exceptions require separate current risk and policy decisions. This decision provides no release or production change authority.

**Next:** Terminal disposition; no downstream step.

**Role output contracts:** Source-owned handoff only.

- **`handoff_appsec_disposition`**: For formal control disposition and operating handoff, supply the actual versioned appsec disposition record, including review_ref, exact_scope, human_decision, authority_ref, effective_conditions, exception_disposition, runbook_ref, accountable_owner, review_date. Independently assess the evidence against this exact criterion: The decision binds the review, scope and effective conditions to the named human authority. Exceptions require separate current risk and policy decisions. This decision provides no release or production change authority.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `review_ref`, `exact_scope`, `human_decision`, `authority_ref`, `effective_conditions`, `exception_disposition`, `runbook_ref`, `accountable_owner`, `review_date`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

**Selected path:** `sca-integration`.

**Producer:** `engagement:named-authority`; **receiver:** `engagement:named-authority`.

**Receiving condition:** The decision binds the review, scope and effective conditions to the named human authority. Exceptions require separate current risk and policy decisions. This decision provides no release or production change authority.

**Next:** Terminal disposition; no downstream step.

**Role output contracts:** Source-owned handoff only.

- **`handoff_appsec_disposition`**: For formal control disposition and operating handoff, supply the actual versioned appsec disposition record, including review_ref, exact_scope, human_decision, authority_ref, effective_conditions, exception_disposition, runbook_ref, accountable_owner, review_date. Independently assess the evidence against this exact criterion: The decision binds the review, scope and effective conditions to the named human authority. Exceptions require separate current risk and policy decisions. This decision provides no release or production change authority.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `review_ref`, `exact_scope`, `human_decision`, `authority_ref`, `effective_conditions`, `exception_disposition`, `runbook_ref`, `accountable_owner`, `review_date`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

**Selected path:** `sast-periodic-review`.

**Producer:** `engagement:named-authority`; **receiver:** `engagement:named-authority`.

**Receiving condition:** The decision binds the review, scope and effective conditions to the named human authority. Exceptions require separate current risk and policy decisions. This decision provides no release or production change authority.

**Next:** Terminal disposition; no downstream step.

**Role output contracts:** Source-owned handoff only.

- **`handoff_appsec_disposition`**: For formal control disposition and operating handoff, supply the actual versioned appsec disposition record, including review_ref, exact_scope, human_decision, authority_ref, effective_conditions, exception_disposition, runbook_ref, accountable_owner, review_date. Independently assess the evidence against this exact criterion: The decision binds the review, scope and effective conditions to the named human authority. Exceptions require separate current risk and policy decisions. This decision provides no release or production change authority.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `review_ref`, `exact_scope`, `human_decision`, `authority_ref`, `effective_conditions`, `exception_disposition`, `runbook_ref`, `accountable_owner`, `review_date`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

**Selected path:** `sca-periodic-review`.

**Producer:** `engagement:named-authority`; **receiver:** `engagement:named-authority`.

**Receiving condition:** The decision binds the review, scope and effective conditions to the named human authority. Exceptions require separate current risk and policy decisions. This decision provides no release or production change authority.

**Next:** Terminal disposition; no downstream step.

**Role output contracts:** Source-owned handoff only.

- **`handoff_appsec_disposition`**: For formal control disposition and operating handoff, supply the actual versioned appsec disposition record, including review_ref, exact_scope, human_decision, authority_ref, effective_conditions, exception_disposition, runbook_ref, accountable_owner, review_date. Independently assess the evidence against this exact criterion: The decision binds the review, scope and effective conditions to the named human authority. Exceptions require separate current risk and policy decisions. This decision provides no release or production change authority.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `review_ref`, `exact_scope`, `human_decision`, `authority_ref`, `effective_conditions`, `exception_disposition`, `runbook_ref`, `accountable_owner`, `review_date`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

<a id="output-application-security-control-assurance-9"></a>

## formal control disposition and operating handoff

**Producer:** Named authority.

**Basis:** JAI-authored source handoff practice; supplements the existing workflow gate without granting authority.

### Required information (MUST)

- Reference the exact independently reviewed qualification or operating dossier, accepted scope, named human decision, conditions and accountable operating owner.
- Record the runbook, support responsibilities, referral ownership and review and requalification triggers. Acceptance grants no release or production change authority.

### Conditionally required information

- **When:** A permitted exception is relied upon. **Required:** Reference the current exact policy and separate human risk decision while preserving original technical findings.

### Optional information (MAY)


**Receiving condition:** The decision binds the review, scope and effective conditions to the named human authority. Exceptions require separate current risk and policy decisions. This decision provides no release or production change authority.

Unknown applicability and missing evidence remain explicit gaps. A proposed contract, a drafted decision or a successful rendition grants no acceptance or release permission.

<a id="output-handoff-application-security-control-assurance-10"></a>

## periodic assurance dossier

**Handoff content contract:** `handoff/application-security-control-assurance:10`.

**Basis:** JAI-authored exact handoff information; complements the source gate and role obligations without granting authority.

These requirements supplement the linked role output contracts. A related policy or published view does not replace the specific decision or repository/interchange records required here.

### Required information (MUST)

- **`handoff_appsec_periodic_review`**: For periodic assurance dossier, supply the actual versioned appsec periodic review record, including baseline_ref, review_period, operating_evidence, coverage_drift, invalid_runs, unresolved_findings, exception_status, remediation_refs, requalification_scope, owners. Independently assess the evidence against this exact criterion: The review references the current accepted baseline, operating period and actual evidence. Material changes trigger affected requalification and open findings retain accountable remediation ownership.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `baseline_ref`, `review_period`, `operating_evidence`, `coverage_drift`, `invalid_runs`, `unresolved_findings`, `exception_status`, `remediation_refs`, `requalification_scope`, `owners`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

The existing authenticated receiver reviews each required unit against this exact handoff. A content record alone does not grant acceptance or release.

### Context-selected alternatives

Alternative bindings replace the base obligations for the selected path. Select the path from the reviewed intake context and the workflow operating profile; requirements from other paths are not cumulative.

**Selected path:** `sast-periodic-review`.

**Producer:** `control-owner`; **receiver:** `internal-it-auditor`.

**Receiving condition:** Assess actual analysis scope, invalid or missed runs, rule and baseline drift, findings, exceptions and remediation rescanning against the qualified baseline. Identify newly unsupported repositories or technologies and requalification needs.

**Next:** Step 8.

**Role output contracts:** `control-owner:3`.

- **`handoff_sast_periodic_review`**: Assess actual analysis scope, invalid or missed runs, rule and baseline drift, findings, exceptions and remediation rescanning against the qualified baseline. Identify newly unsupported repositories or technologies and requalification needs.
  Required fields: `baseline_ref`, `review_period`, `repository_module_inventory`, `analysis_runs`, `coverage_drift`, `rule_changes`, `invalid_runs`, `unresolved_findings`, `exception_status`, `remediation_rescan_refs`, `requalification_scope`, `owners`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

**Selected path:** `sca-periodic-review`.

**Producer:** `control-owner`; **receiver:** `internal-it-auditor`.

**Receiving condition:** Assess exact released artifact and component coverage, SBOM scope, detection and policy changes, vulnerability and licence findings, exceptions and rebuild verification against the qualified baseline. Identify evidence gaps, requalification needs and accountable remediation referrals.

**Next:** Step 8.

**Role output contracts:** `control-owner:3`.

- **`handoff_sca_periodic_review`**: Assess exact released artifact and component coverage, SBOM scope, detection and policy changes, vulnerability and licence findings, exceptions and rebuild verification against the qualified baseline. Identify evidence gaps, requalification needs and accountable remediation referrals.
  Required fields: `baseline_ref`, `review_period`, `artifact_inventory`, `component_coverage`, `sbom_scope`, `evidence_runs`, `vulnerability_data_changes`, `licence_policy_changes`, `unresolved_findings`, `exception_status`, `remediation_rebuild_refs`, `requalification_scope`, `owners`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.
<!-- JAI:OUTPUT-CONTRACTS:END -->
