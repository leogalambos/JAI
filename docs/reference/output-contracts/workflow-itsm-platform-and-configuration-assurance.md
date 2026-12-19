<!-- JAI:OUTPUT-CONTRACTS:START -->
# ITSM platform and configuration assurance: source-owned handoff contracts

[Catalogue](index.md)

<a id="output-handoff-itsm-platform-and-configuration-assurance-1"></a>

## ITSM platform assessment and process-to-platform requirements mapping

**Handoff content contract:** `handoff/itsm-platform-and-configuration-assurance:1`.

**Basis:** JAI-authored exact handoff information; complements the source gate and role obligations without granting authority.

These requirements supplement the linked role output contracts. A related policy or published view does not replace the specific decision or repository/interchange records required here.

### Required information (MUST)

- **`handoff_itsm_current_state`**: For ITSM platform assessment and process-to-platform requirements mapping, supply the actual versioned itsm current state record, including mandate_ref, scope_ref, process_inventory, service_inventory, supplier_boundaries, evidence_refs, maturity_gaps, process_owners, requirements_mapping, acceptance_criteria. Independently assess the evidence against this exact criterion: Scope, policy, evidence revisions, process owners, requirements and actual maturity gaps are attributable. Product adoption alone cannot demonstrate process effectiveness.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `mandate_ref`, `scope_ref`, `process_inventory`, `service_inventory`, `supplier_boundaries`, `evidence_refs`, `maturity_gaps`, `process_owners`, `requirements_mapping`, `acceptance_criteria`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

The existing authenticated receiver reviews each required unit against this exact handoff. A content record alone does not grant acceptance or release.

### Context-selected alternatives

Alternative bindings replace the base obligations for the selected path. Select the path from the reviewed intake context and the workflow operating profile; requirements from other paths are not cumulative.

**Selected path:** `platform-implementation-or-migration`.

**Producer:** `business-analyst`; **receiver:** `solution-architect`.

**Receiving condition:** Scope, policy, evidence revisions, process owners, requirements and actual maturity gaps are attributable. Product adoption alone cannot demonstrate process effectiveness.

**Next:** Step 2.

**Role output contracts:** `business-analyst:1`, `business-analyst:4`.

- **`handoff_itsm_current_state`**: For ITSM platform assessment and process-to-platform requirements mapping, supply the actual versioned itsm current state record, including mandate_ref, scope_ref, process_inventory, service_inventory, supplier_boundaries, evidence_refs, maturity_gaps, process_owners, requirements_mapping, acceptance_criteria. Independently assess the evidence against this exact criterion: Scope, policy, evidence revisions, process owners, requirements and actual maturity gaps are attributable. Product adoption alone cannot demonstrate process effectiveness.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `mandate_ref`, `scope_ref`, `process_inventory`, `service_inventory`, `supplier_boundaries`, `evidence_refs`, `maturity_gaps`, `process_owners`, `requirements_mapping`, `acceptance_criteria`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

**Selected path:** `cmdb-quality-assessment`.

**Producer:** `business-analyst`; **receiver:** `configuration-manager`.

**Receiving condition:** Scope, policy, evidence revisions, process owners, requirements and actual maturity gaps are attributable. Product adoption alone cannot demonstrate process effectiveness.

**Next:** Step 3.

**Role output contracts:** `business-analyst:1`, `business-analyst:4`.

- **`handoff_itsm_current_state`**: For ITSM platform assessment and process-to-platform requirements mapping, supply the actual versioned itsm current state record, including mandate_ref, scope_ref, process_inventory, service_inventory, supplier_boundaries, evidence_refs, maturity_gaps, process_owners, requirements_mapping, acceptance_criteria. Independently assess the evidence against this exact criterion: Scope, policy, evidence revisions, process owners, requirements and actual maturity gaps are attributable. Product adoption alone cannot demonstrate process effectiveness.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `mandate_ref`, `scope_ref`, `process_inventory`, `service_inventory`, `supplier_boundaries`, `evidence_refs`, `maturity_gaps`, `process_owners`, `requirements_mapping`, `acceptance_criteria`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

**Selected path:** `integration-automation-assurance`.

**Producer:** `business-analyst`; **receiver:** `solution-architect`.

**Receiving condition:** Scope, policy, evidence revisions, process owners, requirements and actual maturity gaps are attributable. Product adoption alone cannot demonstrate process effectiveness.

**Next:** Step 2.

**Role output contracts:** `business-analyst:1`, `business-analyst:4`.

- **`handoff_itsm_current_state`**: For ITSM platform assessment and process-to-platform requirements mapping, supply the actual versioned itsm current state record, including mandate_ref, scope_ref, process_inventory, service_inventory, supplier_boundaries, evidence_refs, maturity_gaps, process_owners, requirements_mapping, acceptance_criteria. Independently assess the evidence against this exact criterion: Scope, policy, evidence revisions, process owners, requirements and actual maturity gaps are attributable. Product adoption alone cannot demonstrate process effectiveness.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `mandate_ref`, `scope_ref`, `process_inventory`, `service_inventory`, `supplier_boundaries`, `evidence_refs`, `maturity_gaps`, `process_owners`, `requirements_mapping`, `acceptance_criteria`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

<a id="output-handoff-itsm-platform-and-configuration-assurance-2"></a>

## target ITSM architecture and decision records

**Handoff content contract:** `handoff/itsm-platform-and-configuration-assurance:2`.

**Basis:** JAI-authored exact handoff information; complements the source gate and role obligations without granting authority.

These requirements supplement the linked role output contracts. A related policy or published view does not replace the specific decision or repository/interchange records required here.

### Required information (MUST)

- **`handoff_itsm_target_architecture`**: For target ITSM architecture and decision records, supply the actual versioned itsm target architecture record, including requirements_ref, architecture_ref, product_scope, version_edition, deployment_model, entitlements, feasibility_evidence, service_boundaries, access_controls, audit_retention, continuity_design, design_decisions, pending_prerequisites. Independently assess the evidence against this exact criterion: The design maps approved requirements, service and information boundaries, access segregation, audit retention and continuity to applicable product capabilities. Unsupported or unknown product applicability remains pending.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `requirements_ref`, `architecture_ref`, `product_scope`, `version_edition`, `deployment_model`, `entitlements`, `feasibility_evidence`, `service_boundaries`, `access_controls`, `audit_retention`, `continuity_design`, `design_decisions`, `pending_prerequisites`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

The existing authenticated receiver reviews each required unit against this exact handoff. A content record alone does not grant acceptance or release.

### Context-selected alternatives

Alternative bindings replace the base obligations for the selected path. Select the path from the reviewed intake context and the workflow operating profile; requirements from other paths are not cumulative.

**Selected path:** `platform-implementation-or-migration`.

**Producer:** `solution-architect`; **receiver:** `configuration-manager`.

**Receiving condition:** The design maps approved requirements, service and information boundaries, access segregation, audit retention and continuity to applicable product capabilities. Unsupported or unknown product applicability remains pending.

**Next:** Step 3.

**Role output contracts:** `solution-architect:1`, `solution-architect:4`.

- **`handoff_itsm_target_architecture`**: For target ITSM architecture and decision records, supply the actual versioned itsm target architecture record, including requirements_ref, architecture_ref, product_scope, version_edition, deployment_model, entitlements, feasibility_evidence, service_boundaries, access_controls, audit_retention, continuity_design, design_decisions, pending_prerequisites. Independently assess the evidence against this exact criterion: The design maps approved requirements, service and information boundaries, access segregation, audit retention and continuity to applicable product capabilities. Unsupported or unknown product applicability remains pending.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `requirements_ref`, `architecture_ref`, `product_scope`, `version_edition`, `deployment_model`, `entitlements`, `feasibility_evidence`, `service_boundaries`, `access_controls`, `audit_retention`, `continuity_design`, `design_decisions`, `pending_prerequisites`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

**Selected path:** `integration-automation-assurance`.

**Producer:** `solution-architect`; **receiver:** `integration-architect`.

**Receiving condition:** The design maps approved requirements, service and information boundaries, access segregation, audit retention and continuity to applicable product capabilities. Unsupported or unknown product applicability remains pending.

**Next:** Step 4.

**Role output contracts:** `solution-architect:1`, `solution-architect:4`.

- **`handoff_itsm_target_architecture`**: For target ITSM architecture and decision records, supply the actual versioned itsm target architecture record, including requirements_ref, architecture_ref, product_scope, version_edition, deployment_model, entitlements, feasibility_evidence, service_boundaries, access_controls, audit_retention, continuity_design, design_decisions, pending_prerequisites. Independently assess the evidence against this exact criterion: The design maps approved requirements, service and information boundaries, access segregation, audit retention and continuity to applicable product capabilities. Unsupported or unknown product applicability remains pending.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `requirements_ref`, `architecture_ref`, `product_scope`, `version_edition`, `deployment_model`, `entitlements`, `feasibility_evidence`, `service_boundaries`, `access_controls`, `audit_retention`, `continuity_design`, `design_decisions`, `pending_prerequisites`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

<a id="output-handoff-itsm-platform-and-configuration-assurance-3"></a>

## CMDB data quality assessment, relationship and service mapping, and improvement plan

**Handoff content contract:** `handoff/itsm-platform-and-configuration-assurance:3`.

**Basis:** JAI-authored exact handoff information; complements the source gate and role obligations without granting authority.

These requirements supplement the linked role output contracts. A related policy or published view does not replace the specific decision or repository/interchange records required here.

### Required information (MUST)

- **`handoff_itsm_configuration_assessment`**: For CMDB data quality assessment, relationship and service mapping, and improvement plan, supply the actual versioned itsm configuration assessment record, including scope_ref, evidence_refs, class_model, ci_asset_identity, authoritative_sources, approved_configuration, observed_inventory, inferred_dependencies, maintained_relationships, service_owners, quality_denominators, quality_results, stewardship, remediation_plan, specialist_evidence_record. Independently assess the evidence against this exact criterion: Classification, CI/asset identity, data quality denominators and relationship evidence are traceable. Observed infrastructure and inferred dependencies are distinguished from approved configuration and formally maintained service relationships. Unverified inference remains provisional. Reference the versioned specialist evidence record and base-role disposition if a specialist contributed separately; otherwise record the actual base-role producer and its method evidence.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `scope_ref`, `evidence_refs`, `class_model`, `ci_asset_identity`, `authoritative_sources`, `approved_configuration`, `observed_inventory`, `inferred_dependencies`, `maintained_relationships`, `service_owners`, `quality_denominators`, `quality_results`, `stewardship`, `remediation_plan`, `specialist_evidence_record`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

The existing authenticated receiver reviews each required unit against this exact handoff. A content record alone does not grant acceptance or release.

### Context-selected alternatives

Alternative bindings replace the base obligations for the selected path. Select the path from the reviewed intake context and the workflow operating profile; requirements from other paths are not cumulative.

**Selected path:** `platform-implementation-or-migration`.

**Producer:** `configuration-manager`; **receiver:** `integration-architect`.

**Receiving condition:** Classification, CI/asset identity, data quality denominators and relationship evidence are traceable. Observed infrastructure and inferred dependencies are distinguished from approved configuration and formally maintained service relationships. Unverified inference remains provisional. Reference the versioned specialist evidence record and base-role disposition if a specialist contributed separately; otherwise record the actual base-role producer and its method evidence.

**Next:** Step 4.

**Role output contracts:** `configuration-manager:2`, `configuration-manager:3`, `configuration-manager:4`.

- **`handoff_itsm_configuration_assessment`**: For CMDB data quality assessment, relationship and service mapping, and improvement plan, supply the actual versioned itsm configuration assessment record, including scope_ref, evidence_refs, class_model, ci_asset_identity, authoritative_sources, approved_configuration, observed_inventory, inferred_dependencies, maintained_relationships, service_owners, quality_denominators, quality_results, stewardship, remediation_plan, specialist_evidence_record. Independently assess the evidence against this exact criterion: Classification, CI/asset identity, data quality denominators and relationship evidence are traceable. Observed infrastructure and inferred dependencies are distinguished from approved configuration and formally maintained service relationships. Unverified inference remains provisional. Reference the versioned specialist evidence record and base-role disposition if a specialist contributed separately; otherwise record the actual base-role producer and its method evidence.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `scope_ref`, `evidence_refs`, `class_model`, `ci_asset_identity`, `authoritative_sources`, `approved_configuration`, `observed_inventory`, `inferred_dependencies`, `maintained_relationships`, `service_owners`, `quality_denominators`, `quality_results`, `stewardship`, `remediation_plan`, `specialist_evidence_record`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

**Selected path:** `cmdb-quality-assessment`.

**Producer:** `configuration-manager`; **receiver:** `test-manager`.

**Receiving condition:** Classification, CI/asset identity, data quality denominators and relationship evidence are traceable. Observed infrastructure and inferred dependencies are distinguished from approved configuration and formally maintained service relationships. Unverified inference remains provisional. Reference the versioned specialist evidence record and base-role disposition if a specialist contributed separately; otherwise record the actual base-role producer and its method evidence.

**Next:** Step 6.

**Role output contracts:** `configuration-manager:2`, `configuration-manager:3`, `configuration-manager:4`.

- **`handoff_itsm_configuration_assessment`**: For CMDB data quality assessment, relationship and service mapping, and improvement plan, supply the actual versioned itsm configuration assessment record, including scope_ref, evidence_refs, class_model, ci_asset_identity, authoritative_sources, approved_configuration, observed_inventory, inferred_dependencies, maintained_relationships, service_owners, quality_denominators, quality_results, stewardship, remediation_plan, specialist_evidence_record. Independently assess the evidence against this exact criterion: Classification, CI/asset identity, data quality denominators and relationship evidence are traceable. Observed infrastructure and inferred dependencies are distinguished from approved configuration and formally maintained service relationships. Unverified inference remains provisional. Reference the versioned specialist evidence record and base-role disposition if a specialist contributed separately; otherwise record the actual base-role producer and its method evidence.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `scope_ref`, `evidence_refs`, `class_model`, `ci_asset_identity`, `authoritative_sources`, `approved_configuration`, `observed_inventory`, `inferred_dependencies`, `maintained_relationships`, `service_owners`, `quality_denominators`, `quality_results`, `stewardship`, `remediation_plan`, `specialist_evidence_record`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

<a id="output-handoff-itsm-platform-and-configuration-assurance-4"></a>

## integration architecture, interface inventory and automation design

**Handoff content contract:** `handoff/itsm-platform-and-configuration-assurance:4`.

**Basis:** JAI-authored exact handoff information; complements the source gate and role obligations without granting authority.

These requirements supplement the linked role output contracts. A related policy or published view does not replace the specific decision or repository/interchange records required here.

### Required information (MUST)

- **`handoff_itsm_integration_design`**: For integration architecture, interface inventory and automation design, supply the actual versioned itsm integration design record, including requirements_ref, design_ref, interface_inventory, authoritative_sources, mappings, correlation_ids, idempotency, duplicate_suppression, status_sync, loop_prevention, retry_recovery, permissions, audit_trails, qualification_criteria, owners, specialist_evidence_record. Independently assess the evidence against this exact criterion: Source authority, identities, mapping, correlation, idempotency, duplicate suppression, status synchronization, loop prevention, failure and retry handling, permissions and audit trails have testable criteria and accountable owners. Reference the versioned specialist evidence record and base-role disposition if a specialist contributed separately; otherwise record the actual base-role producer and its method evidence.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `requirements_ref`, `design_ref`, `interface_inventory`, `authoritative_sources`, `mappings`, `correlation_ids`, `idempotency`, `duplicate_suppression`, `status_sync`, `loop_prevention`, `retry_recovery`, `permissions`, `audit_trails`, `qualification_criteria`, `owners`, `specialist_evidence_record`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

The existing authenticated receiver reviews each required unit against this exact handoff. A content record alone does not grant acceptance or release.

### Context-selected alternatives

Alternative bindings replace the base obligations for the selected path. Select the path from the reviewed intake context and the workflow operating profile; requirements from other paths are not cumulative.

**Selected path:** `platform-implementation-or-migration`.

**Producer:** `integration-architect`; **receiver:** `platform-engineer`.

**Receiving condition:** Source authority, identities, mapping, correlation, idempotency, duplicate suppression, status synchronization, loop prevention, failure and retry handling, permissions and audit trails have testable criteria and accountable owners. Reference the versioned specialist evidence record and base-role disposition if a specialist contributed separately; otherwise record the actual base-role producer and its method evidence.

**Next:** Step 5.

**Role output contracts:** `integration-architect:1`, `integration-architect:2`, `integration-architect:4`.

- **`handoff_itsm_integration_design`**: For integration architecture, interface inventory and automation design, supply the actual versioned itsm integration design record, including requirements_ref, design_ref, interface_inventory, authoritative_sources, mappings, correlation_ids, idempotency, duplicate_suppression, status_sync, loop_prevention, retry_recovery, permissions, audit_trails, qualification_criteria, owners, specialist_evidence_record. Independently assess the evidence against this exact criterion: Source authority, identities, mapping, correlation, idempotency, duplicate suppression, status synchronization, loop prevention, failure and retry handling, permissions and audit trails have testable criteria and accountable owners. Reference the versioned specialist evidence record and base-role disposition if a specialist contributed separately; otherwise record the actual base-role producer and its method evidence.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `requirements_ref`, `design_ref`, `interface_inventory`, `authoritative_sources`, `mappings`, `correlation_ids`, `idempotency`, `duplicate_suppression`, `status_sync`, `loop_prevention`, `retry_recovery`, `permissions`, `audit_trails`, `qualification_criteria`, `owners`, `specialist_evidence_record`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

**Selected path:** `integration-automation-assurance`.

**Producer:** `integration-architect`; **receiver:** `platform-engineer`.

**Receiving condition:** Source authority, identities, mapping, correlation, idempotency, duplicate suppression, status synchronization, loop prevention, failure and retry handling, permissions and audit trails have testable criteria and accountable owners. Reference the versioned specialist evidence record and base-role disposition if a specialist contributed separately; otherwise record the actual base-role producer and its method evidence.

**Next:** Step 5.

**Role output contracts:** `integration-architect:1`, `integration-architect:2`, `integration-architect:4`.

- **`handoff_itsm_integration_design`**: For integration architecture, interface inventory and automation design, supply the actual versioned itsm integration design record, including requirements_ref, design_ref, interface_inventory, authoritative_sources, mappings, correlation_ids, idempotency, duplicate_suppression, status_sync, loop_prevention, retry_recovery, permissions, audit_trails, qualification_criteria, owners, specialist_evidence_record. Independently assess the evidence against this exact criterion: Source authority, identities, mapping, correlation, idempotency, duplicate suppression, status synchronization, loop prevention, failure and retry handling, permissions and audit trails have testable criteria and accountable owners. Reference the versioned specialist evidence record and base-role disposition if a specialist contributed separately; otherwise record the actual base-role producer and its method evidence.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `requirements_ref`, `design_ref`, `interface_inventory`, `authoritative_sources`, `mappings`, `correlation_ids`, `idempotency`, `duplicate_suppression`, `status_sync`, `loop_prevention`, `retry_recovery`, `permissions`, `audit_trails`, `qualification_criteria`, `owners`, `specialist_evidence_record`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

<a id="output-handoff-itsm-platform-and-configuration-assurance-5"></a>

## platform capabilities, configuration plan and guardrails

**Handoff content contract:** `handoff/itsm-platform-and-configuration-assurance:5`.

**Basis:** JAI-authored exact handoff information; complements the source gate and role obligations without granting authority.

These requirements supplement the linked role output contracts. A related policy or published view does not replace the specific decision or repository/interchange records required here.

### Required information (MUST)

- **`handoff_itsm_platform_plan`**: For platform capabilities, configuration plan and guardrails, supply the actual versioned itsm platform plan record, including design_refs, profile_ref, version_edition, deployment_model, product_applicability, configuration_plan, guardrails, change_boundaries, migration_recovery_plan, proposed_changes, supplied_observations, specialist_evidence_record. Independently assess the evidence against this exact criterion: Configuration recommendations trace to approved requirements and applicable product constraints. Proposed changes, supplied observations and synthetic qualification are labelled distinctly. Any implementation requires separate applicable authority and tested recovery. Reference the versioned specialist evidence record and base-role disposition if a specialist contributed separately; otherwise record the actual base-role producer and its method evidence. Record the selected product profile reference where applicable or the explicit no-applicable-profile or pending-applicability disposition; product selection is optional for product-independent design.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `design_refs`, `profile_ref`, `version_edition`, `deployment_model`, `product_applicability`, `configuration_plan`, `guardrails`, `change_boundaries`, `migration_recovery_plan`, `proposed_changes`, `supplied_observations`, `specialist_evidence_record`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

The existing authenticated receiver reviews each required unit against this exact handoff. A content record alone does not grant acceptance or release.

### Context-selected alternatives

Alternative bindings replace the base obligations for the selected path. Select the path from the reviewed intake context and the workflow operating profile; requirements from other paths are not cumulative.

**Selected path:** `platform-implementation-or-migration`.

**Producer:** `platform-engineer`; **receiver:** `test-manager`.

**Receiving condition:** Configuration recommendations trace to approved requirements and applicable product constraints. Proposed changes, supplied observations and synthetic qualification are labelled distinctly. Any implementation requires separate applicable authority and tested recovery. Reference the versioned specialist evidence record and base-role disposition if a specialist contributed separately; otherwise record the actual base-role producer and its method evidence. Record the selected product profile reference where applicable or the explicit no-applicable-profile or pending-applicability disposition; product selection is optional for product-independent design.

**Next:** Step 6.

**Role output contracts:** `platform-engineer:1`, `platform-engineer:4`.

- **`handoff_itsm_platform_plan`**: For platform capabilities, configuration plan and guardrails, supply the actual versioned itsm platform plan record, including design_refs, profile_ref, version_edition, deployment_model, product_applicability, configuration_plan, guardrails, change_boundaries, migration_recovery_plan, proposed_changes, supplied_observations, specialist_evidence_record. Independently assess the evidence against this exact criterion: Configuration recommendations trace to approved requirements and applicable product constraints. Proposed changes, supplied observations and synthetic qualification are labelled distinctly. Any implementation requires separate applicable authority and tested recovery. Reference the versioned specialist evidence record and base-role disposition if a specialist contributed separately; otherwise record the actual base-role producer and its method evidence. Record the selected product profile reference where applicable or the explicit no-applicable-profile or pending-applicability disposition; product selection is optional for product-independent design.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `design_refs`, `profile_ref`, `version_edition`, `deployment_model`, `product_applicability`, `configuration_plan`, `guardrails`, `change_boundaries`, `migration_recovery_plan`, `proposed_changes`, `supplied_observations`, `specialist_evidence_record`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

**Selected path:** `integration-automation-assurance`.

**Producer:** `platform-engineer`; **receiver:** `test-manager`.

**Receiving condition:** Configuration recommendations trace to approved requirements and applicable product constraints. Proposed changes, supplied observations and synthetic qualification are labelled distinctly. Any implementation requires separate applicable authority and tested recovery. Reference the versioned specialist evidence record and base-role disposition if a specialist contributed separately; otherwise record the actual base-role producer and its method evidence. Record the selected product profile reference where applicable or the explicit no-applicable-profile or pending-applicability disposition; product selection is optional for product-independent design.

**Next:** Step 6.

**Role output contracts:** `platform-engineer:1`, `platform-engineer:4`.

- **`handoff_itsm_platform_plan`**: For platform capabilities, configuration plan and guardrails, supply the actual versioned itsm platform plan record, including design_refs, profile_ref, version_edition, deployment_model, product_applicability, configuration_plan, guardrails, change_boundaries, migration_recovery_plan, proposed_changes, supplied_observations, specialist_evidence_record. Independently assess the evidence against this exact criterion: Configuration recommendations trace to approved requirements and applicable product constraints. Proposed changes, supplied observations and synthetic qualification are labelled distinctly. Any implementation requires separate applicable authority and tested recovery. Reference the versioned specialist evidence record and base-role disposition if a specialist contributed separately; otherwise record the actual base-role producer and its method evidence. Record the selected product profile reference where applicable or the explicit no-applicable-profile or pending-applicability disposition; product selection is optional for product-independent design.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `design_refs`, `profile_ref`, `version_edition`, `deployment_model`, `product_applicability`, `configuration_plan`, `guardrails`, `change_boundaries`, `migration_recovery_plan`, `proposed_changes`, `supplied_observations`, `specialist_evidence_record`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

<a id="output-handoff-itsm-platform-and-configuration-assurance-6"></a>

## qualification and coverage assessment

**Handoff content contract:** `handoff/itsm-platform-and-configuration-assurance:6`.

**Basis:** JAI-authored exact handoff information; complements the source gate and role obligations without granting authority.

These requirements supplement the linked role output contracts. A related policy or published view does not replace the specific decision or repository/interchange records required here.

### Required information (MUST)

- **`handoff_itsm_qualification`**: For qualification and coverage assessment, supply the actual versioned itsm qualification record, including criteria_refs, evidence_refs, tested_revisions, expected_scope, observed_scope, positive_results, negative_results, indeterminate_criteria, limitations, verdict. Independently assess the evidence against this exact criterion: Actual observations and positive and negative results trace to exact criteria and tested versions. Missing, stale, contradictory or unauthorized mandatory evidence blocks qualification. Draft designs and planned tests cannot establish production readiness.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `criteria_refs`, `evidence_refs`, `tested_revisions`, `expected_scope`, `observed_scope`, `positive_results`, `negative_results`, `indeterminate_criteria`, `limitations`, `verdict`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

The existing authenticated receiver reviews each required unit against this exact handoff. A content record alone does not grant acceptance or release.

### Context-selected alternatives

Alternative bindings replace the base obligations for the selected path. Select the path from the reviewed intake context and the workflow operating profile; requirements from other paths are not cumulative.

**Selected path:** `platform-implementation-or-migration`.

**Producer:** `test-manager`; **receiver:** `service-transition-and-operational-readiness-manager`.

**Receiving condition:** Actual observations and positive and negative results trace to exact criteria and tested versions. Missing, stale, contradictory or unauthorized mandatory evidence blocks qualification. Draft designs and planned tests cannot establish production readiness.

**Next:** Step 7.

**Role output contracts:** `test-manager:2`.

- **`handoff_itsm_qualification`**: For qualification and coverage assessment, supply the actual versioned itsm qualification record, including criteria_refs, evidence_refs, tested_revisions, expected_scope, observed_scope, positive_results, negative_results, indeterminate_criteria, limitations, verdict. Independently assess the evidence against this exact criterion: Actual observations and positive and negative results trace to exact criteria and tested versions. Missing, stale, contradictory or unauthorized mandatory evidence blocks qualification. Draft designs and planned tests cannot establish production readiness.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `criteria_refs`, `evidence_refs`, `tested_revisions`, `expected_scope`, `observed_scope`, `positive_results`, `negative_results`, `indeterminate_criteria`, `limitations`, `verdict`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

**Selected path:** `cmdb-quality-assessment`.

**Producer:** `test-manager`; **receiver:** `service-transition-and-operational-readiness-manager`.

**Receiving condition:** Independently evaluate the quality assessment against the scoped inventory denominator and criteria. Challenge duplicate, stale and orphan records, source conflicts and unsupported relationships. Retain uncertainty and actual sample coverage; a quality assessment cannot establish operational readiness.

**Next:** Step 7.

**Role output contracts:** `test-manager:2`.

- **`handoff_itsm_cmdb_qualification`**: Independently evaluate the quality assessment against the scoped inventory denominator and criteria. Challenge duplicate, stale and orphan records, source conflicts and unsupported relationships. Retain uncertainty and actual sample coverage; a quality assessment cannot establish operational readiness.
  Required fields: `scope_ref`, `criteria_refs`, `assessment_ref`, `evidence_refs`, `quality_denominators`, `observed_results`, `sample_coverage`, `contradictory_records`, `unverified_relationships`, `limitations`, `verdict`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

**Selected path:** `integration-automation-assurance`.

**Producer:** `test-manager`; **receiver:** `service-transition-and-operational-readiness-manager`.

**Receiving condition:** Independently qualify interface design and supplied or synthetic results for duplicate, replayed, stale, unauthorized and failed events; verify loop prevention and attributable recovery. Distinguish unimplemented designs and untested deployment mechanisms from actual observations.

**Next:** Step 7.

**Role output contracts:** `test-manager:2`.

- **`handoff_itsm_interface_qualification`**: Independently qualify interface design and supplied or synthetic results for duplicate, replayed, stale, unauthorized and failed events; verify loop prevention and attributable recovery. Distinguish unimplemented designs and untested deployment mechanisms from actual observations.
  Required fields: `criteria_refs`, `design_ref`, `tested_revisions`, `expected_interfaces`, `observed_results`, `deduplication_results`, `replay_results`, `failure_recovery_results`, `unauthorized_event_results`, `loop_prevention_results`, `limitations`, `verdict`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

<a id="output-handoff-itsm-platform-and-configuration-assurance-7"></a>

## operational readiness criteria, handover and improvement recommendations

**Handoff content contract:** `handoff/itsm-platform-and-configuration-assurance:7`.

**Basis:** JAI-authored exact handoff information; complements the source gate and role obligations without granting authority.

These requirements supplement the linked role output contracts. A related policy or published view does not replace the specific decision or repository/interchange records required here.

### Required information (MUST)

- **`handoff_itsm_handoff`**: For operational readiness criteria, handover and improvement recommendations, supply the actual versioned itsm handoff record, including scope_ref, dossier_refs, qualification_ref, qualified_scope, unresolved_criteria, prioritized_actions, accountable_owners, supplier_responsibilities, support_model, readiness_criteria, metrics, review_triggers, authority_dependencies. Independently assess the evidence against this exact criterion: The dossier identifies qualified scope, open gaps, operating and process owners, supplier duties, support, metrics, review triggers and separate production authorization. For assessment-only scope, hand over remediation without claiming operational activation.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `scope_ref`, `dossier_refs`, `qualification_ref`, `qualified_scope`, `unresolved_criteria`, `prioritized_actions`, `accountable_owners`, `supplier_responsibilities`, `support_model`, `readiness_criteria`, `metrics`, `review_triggers`, `authority_dependencies`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

The existing authenticated receiver reviews each required unit against this exact handoff. A content record alone does not grant acceptance or release.

### Context-selected alternatives

Alternative bindings replace the base obligations for the selected path. Select the path from the reviewed intake context and the workflow operating profile; requirements from other paths are not cumulative.

**Selected path:** `platform-implementation-or-migration`.

**Producer:** `service-transition-and-operational-readiness-manager`; **receiver:** `internal-it-auditor`.

**Receiving condition:** The dossier identifies qualified scope, open gaps, operating and process owners, supplier duties, support, metrics, review triggers and separate production authorization. For assessment-only scope, hand over remediation without claiming operational activation.

**Next:** Step 8.

**Role output contracts:** `service-transition-and-operational-readiness-manager:2`, `service-transition-and-operational-readiness-manager:3`.

- **`handoff_itsm_handoff`**: For operational readiness criteria, handover and improvement recommendations, supply the actual versioned itsm handoff record, including scope_ref, dossier_refs, qualification_ref, qualified_scope, unresolved_criteria, prioritized_actions, accountable_owners, supplier_responsibilities, support_model, readiness_criteria, metrics, review_triggers, authority_dependencies. Independently assess the evidence against this exact criterion: The dossier identifies qualified scope, open gaps, operating and process owners, supplier duties, support, metrics, review triggers and separate production authorization. For assessment-only scope, hand over remediation without claiming operational activation.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `scope_ref`, `dossier_refs`, `qualification_ref`, `qualified_scope`, `unresolved_criteria`, `prioritized_actions`, `accountable_owners`, `supplier_responsibilities`, `support_model`, `readiness_criteria`, `metrics`, `review_triggers`, `authority_dependencies`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

**Selected path:** `cmdb-quality-assessment`.

**Producer:** `service-transition-and-operational-readiness-manager`; **receiver:** `internal-it-auditor`.

**Receiving condition:** Hand over the assessed scope, prioritized remediation, accountable data owners and future verification criteria. Distinguish accepted assessment use from acceptance of proposed configuration changes or service activation.

**Next:** Step 8.

**Role output contracts:** `service-transition-and-operational-readiness-manager:3`.

- **`handoff_itsm_cmdb_remediation_handoff`**: Hand over the assessed scope, prioritized remediation, accountable data owners and future verification criteria. Distinguish accepted assessment use from acceptance of proposed configuration changes or service activation.
  Required fields: `scope_ref`, `assessment_ref`, `qualification_ref`, `quality_gaps`, `remediation_actions`, `accountable_owners`, `sequencing`, `review_criteria`, `residual_limitations`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

**Selected path:** `integration-automation-assurance`.

**Producer:** `service-transition-and-operational-readiness-manager`; **receiver:** `internal-it-auditor`.

**Receiving condition:** The dossier identifies qualified scope, open gaps, operating and process owners, supplier duties, support, metrics, review triggers and separate production authorization. For assessment-only scope, hand over remediation without claiming operational activation.

**Next:** Step 8.

**Role output contracts:** `service-transition-and-operational-readiness-manager:2`, `service-transition-and-operational-readiness-manager:3`.

- **`handoff_itsm_handoff`**: For operational readiness criteria, handover and improvement recommendations, supply the actual versioned itsm handoff record, including scope_ref, dossier_refs, qualification_ref, qualified_scope, unresolved_criteria, prioritized_actions, accountable_owners, supplier_responsibilities, support_model, readiness_criteria, metrics, review_triggers, authority_dependencies. Independently assess the evidence against this exact criterion: The dossier identifies qualified scope, open gaps, operating and process owners, supplier duties, support, metrics, review triggers and separate production authorization. For assessment-only scope, hand over remediation without claiming operational activation.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `scope_ref`, `dossier_refs`, `qualification_ref`, `qualified_scope`, `unresolved_criteria`, `prioritized_actions`, `accountable_owners`, `supplier_responsibilities`, `support_model`, `readiness_criteria`, `metrics`, `review_triggers`, `authority_dependencies`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

<a id="output-handoff-itsm-platform-and-configuration-assurance-8"></a>

## independent assurance report

**Handoff content contract:** `handoff/itsm-platform-and-configuration-assurance:8`.

**Basis:** JAI-authored exact handoff information; complements the source gate and role obligations without granting authority.

These requirements supplement the linked role output contracts. A related policy or published view does not replace the specific decision or repository/interchange records required here.

### Required information (MUST)

- **`handoff_itsm_independent_review`**: For independent assurance report, supply the actual versioned itsm independent review record, including reviewer, independence, dossier_ref, criteria_refs, evidence_refs, findings, limitations, verdict. Independently assess the evidence against this exact criterion: A distinct reviewer records evidence revisions, scope, independence, assessed criteria, findings, limitations and verdict. Mandatory failures are referred to the accountable producers.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `reviewer`, `independence`, `dossier_ref`, `criteria_refs`, `evidence_refs`, `findings`, `limitations`, `verdict`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

The existing authenticated receiver reviews each required unit against this exact handoff. A content record alone does not grant acceptance or release.

### Context-selected alternatives

Alternative bindings replace the base obligations for the selected path. Select the path from the reviewed intake context and the workflow operating profile; requirements from other paths are not cumulative.

**Selected path:** `platform-implementation-or-migration`.

**Producer:** `internal-it-auditor`; **receiver:** `engagement:named-authority`.

**Receiving condition:** A distinct reviewer records evidence revisions, scope, independence, assessed criteria, findings, limitations and verdict. Mandatory failures are referred to the accountable producers.

**Next:** Step 9.

**Role output contracts:** `internal-it-auditor:3`.

- **`handoff_itsm_independent_review`**: For independent assurance report, supply the actual versioned itsm independent review record, including reviewer, independence, dossier_ref, criteria_refs, evidence_refs, findings, limitations, verdict. Independently assess the evidence against this exact criterion: A distinct reviewer records evidence revisions, scope, independence, assessed criteria, findings, limitations and verdict. Mandatory failures are referred to the accountable producers.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `reviewer`, `independence`, `dossier_ref`, `criteria_refs`, `evidence_refs`, `findings`, `limitations`, `verdict`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

**Selected path:** `cmdb-quality-assessment`.

**Producer:** `internal-it-auditor`; **receiver:** `engagement:named-authority`.

**Receiving condition:** A distinct reviewer records evidence revisions, scope, independence, assessed criteria, findings, limitations and verdict. Mandatory failures are referred to the accountable producers.

**Next:** Step 9.

**Role output contracts:** `internal-it-auditor:3`.

- **`handoff_itsm_independent_review`**: For independent assurance report, supply the actual versioned itsm independent review record, including reviewer, independence, dossier_ref, criteria_refs, evidence_refs, findings, limitations, verdict. Independently assess the evidence against this exact criterion: A distinct reviewer records evidence revisions, scope, independence, assessed criteria, findings, limitations and verdict. Mandatory failures are referred to the accountable producers.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `reviewer`, `independence`, `dossier_ref`, `criteria_refs`, `evidence_refs`, `findings`, `limitations`, `verdict`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

**Selected path:** `integration-automation-assurance`.

**Producer:** `internal-it-auditor`; **receiver:** `engagement:named-authority`.

**Receiving condition:** A distinct reviewer records evidence revisions, scope, independence, assessed criteria, findings, limitations and verdict. Mandatory failures are referred to the accountable producers.

**Next:** Step 9.

**Role output contracts:** `internal-it-auditor:3`.

- **`handoff_itsm_independent_review`**: For independent assurance report, supply the actual versioned itsm independent review record, including reviewer, independence, dossier_ref, criteria_refs, evidence_refs, findings, limitations, verdict. Independently assess the evidence against this exact criterion: A distinct reviewer records evidence revisions, scope, independence, assessed criteria, findings, limitations and verdict. Mandatory failures are referred to the accountable producers.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `reviewer`, `independence`, `dossier_ref`, `criteria_refs`, `evidence_refs`, `findings`, `limitations`, `verdict`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

**Selected path:** `periodic-control-review`.

**Producer:** `internal-it-auditor`; **receiver:** `engagement:named-authority`.

**Receiving condition:** A distinct reviewer records evidence revisions, scope, independence, assessed criteria, findings, limitations and verdict. Mandatory failures are referred to the accountable producers.

**Next:** Step 9.

**Role output contracts:** `internal-it-auditor:3`.

- **`handoff_itsm_independent_review`**: For independent assurance report, supply the actual versioned itsm independent review record, including reviewer, independence, dossier_ref, criteria_refs, evidence_refs, findings, limitations, verdict. Independently assess the evidence against this exact criterion: A distinct reviewer records evidence revisions, scope, independence, assessed criteria, findings, limitations and verdict. Mandatory failures are referred to the accountable producers.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `reviewer`, `independence`, `dossier_ref`, `criteria_refs`, `evidence_refs`, `findings`, `limitations`, `verdict`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

<a id="output-handoff-itsm-platform-and-configuration-assurance-9"></a>

## formal disposition and accountable handoff

**Handoff content contract:** `handoff/itsm-platform-and-configuration-assurance:9`.

**Basis:** JAI-authored exact handoff information; complements the source gate and role obligations without granting authority.

These requirements supplement the linked role output contracts. A related policy or published view does not replace the specific decision or repository/interchange records required here.

### Required information (MUST)

- **`handoff_itsm_disposition`**: For formal disposition and accountable handoff, supply the actual versioned itsm disposition record, including review_ref, exact_scope, human_decision, authority_ref, effective_conditions, accountable_owners, referral_outcomes, review_date. Independently assess the evidence against this exact criterion: The actual named human decision binds reviewed evidence, exact scope, conditions, owners and referrals. Separate change, process, risk and production acceptance authority remains required where applicable.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `review_ref`, `exact_scope`, `human_decision`, `authority_ref`, `effective_conditions`, `accountable_owners`, `referral_outcomes`, `review_date`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

The existing authenticated receiver reviews each required unit against this exact handoff. A content record alone does not grant acceptance or release.

### Context-selected alternatives

Alternative bindings replace the base obligations for the selected path. Select the path from the reviewed intake context and the workflow operating profile; requirements from other paths are not cumulative.

**Selected path:** `platform-implementation-or-migration`.

**Producer:** `engagement:named-authority`; **receiver:** `engagement:named-authority`.

**Receiving condition:** The actual named human decision binds reviewed evidence, exact scope, conditions, owners and referrals. Separate change, process, risk and production acceptance authority remains required where applicable.

**Next:** Terminal disposition; no downstream step.

**Role output contracts:** Source-owned handoff only.

- **`handoff_itsm_disposition`**: For formal disposition and accountable handoff, supply the actual versioned itsm disposition record, including review_ref, exact_scope, human_decision, authority_ref, effective_conditions, accountable_owners, referral_outcomes, review_date. Independently assess the evidence against this exact criterion: The actual named human decision binds reviewed evidence, exact scope, conditions, owners and referrals. Separate change, process, risk and production acceptance authority remains required where applicable.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `review_ref`, `exact_scope`, `human_decision`, `authority_ref`, `effective_conditions`, `accountable_owners`, `referral_outcomes`, `review_date`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

**Selected path:** `cmdb-quality-assessment`.

**Producer:** `engagement:named-authority`; **receiver:** `engagement:named-authority`.

**Receiving condition:** The actual named human decision binds reviewed evidence, exact scope, conditions, owners and referrals. Separate change, process, risk and production acceptance authority remains required where applicable.

**Next:** Terminal disposition; no downstream step.

**Role output contracts:** Source-owned handoff only.

- **`handoff_itsm_disposition`**: For formal disposition and accountable handoff, supply the actual versioned itsm disposition record, including review_ref, exact_scope, human_decision, authority_ref, effective_conditions, accountable_owners, referral_outcomes, review_date. Independently assess the evidence against this exact criterion: The actual named human decision binds reviewed evidence, exact scope, conditions, owners and referrals. Separate change, process, risk and production acceptance authority remains required where applicable.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `review_ref`, `exact_scope`, `human_decision`, `authority_ref`, `effective_conditions`, `accountable_owners`, `referral_outcomes`, `review_date`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

**Selected path:** `integration-automation-assurance`.

**Producer:** `engagement:named-authority`; **receiver:** `engagement:named-authority`.

**Receiving condition:** The actual named human decision binds reviewed evidence, exact scope, conditions, owners and referrals. Separate change, process, risk and production acceptance authority remains required where applicable.

**Next:** Terminal disposition; no downstream step.

**Role output contracts:** Source-owned handoff only.

- **`handoff_itsm_disposition`**: For formal disposition and accountable handoff, supply the actual versioned itsm disposition record, including review_ref, exact_scope, human_decision, authority_ref, effective_conditions, accountable_owners, referral_outcomes, review_date. Independently assess the evidence against this exact criterion: The actual named human decision binds reviewed evidence, exact scope, conditions, owners and referrals. Separate change, process, risk and production acceptance authority remains required where applicable.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `review_ref`, `exact_scope`, `human_decision`, `authority_ref`, `effective_conditions`, `accountable_owners`, `referral_outcomes`, `review_date`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

**Selected path:** `periodic-control-review`.

**Producer:** `engagement:named-authority`; **receiver:** `engagement:named-authority`.

**Receiving condition:** The actual named human decision binds reviewed evidence, exact scope, conditions, owners and referrals. Separate change, process, risk and production acceptance authority remains required where applicable.

**Next:** Terminal disposition; no downstream step.

**Role output contracts:** Source-owned handoff only.

- **`handoff_itsm_disposition`**: For formal disposition and accountable handoff, supply the actual versioned itsm disposition record, including review_ref, exact_scope, human_decision, authority_ref, effective_conditions, accountable_owners, referral_outcomes, review_date. Independently assess the evidence against this exact criterion: The actual named human decision binds reviewed evidence, exact scope, conditions, owners and referrals. Separate change, process, risk and production acceptance authority remains required where applicable.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `review_ref`, `exact_scope`, `human_decision`, `authority_ref`, `effective_conditions`, `accountable_owners`, `referral_outcomes`, `review_date`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

<a id="output-itsm-platform-and-configuration-assurance-9"></a>

## formal disposition and accountable handoff

**Producer:** Named authority.

**Basis:** JAI-authored source handoff practice; supplements the existing workflow gate without granting authority.

### Required information (MUST)

- Record the named human decision for the exact independently reviewed scope, intended use, conditions, evidence limits and accountable operating or remediation owner.
- Record attributable handoff acknowledgements, review triggers and retained open findings. Assessment acceptance does not grant production change or service activation authority.

### Conditionally required information

- **When:** A residual risk or exception disposition is relied upon. **Required:** Reference the separate decision of the named applicable risk or policy authority and retain original findings.

### Optional information (MAY)


**Receiving condition:** The actual named human decision binds reviewed evidence, exact scope, conditions, owners and referrals. Separate change, process, risk and production acceptance authority remains required where applicable.

Unknown applicability and missing evidence remain explicit gaps. A proposed contract, a drafted decision or a successful rendition grants no acceptance or release permission.

<a id="output-handoff-itsm-platform-and-configuration-assurance-10"></a>

## periodic maturity and improvement review

**Handoff content contract:** `handoff/itsm-platform-and-configuration-assurance:10`.

**Basis:** JAI-authored exact handoff information; complements the source gate and role obligations without granting authority.

These requirements supplement the linked role output contracts. A related policy or published view does not replace the specific decision or repository/interchange records required here.

### Required information (MUST)

- **`handoff_itsm_periodic_review`**: For periodic maturity and improvement review, supply the actual versioned itsm periodic review record, including baseline_ref, review_period, process_outcomes, cmdb_quality, integration_reliability, evidence_refs, drift, exceptions, unresolved_findings, action_owners, requalification_scope. Independently assess the evidence against this exact criterion: The current accepted baseline, operating period, actual measurements and unresolved evidence gaps are attributable. Material changes trigger affected reassessment and each action has an accountable owner.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `baseline_ref`, `review_period`, `process_outcomes`, `cmdb_quality`, `integration_reliability`, `evidence_refs`, `drift`, `exceptions`, `unresolved_findings`, `action_owners`, `requalification_scope`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.

The existing authenticated receiver reviews each required unit against this exact handoff. A content record alone does not grant acceptance or release.

### Context-selected alternatives

Alternative bindings replace the base obligations for the selected path. Select the path from the reviewed intake context and the workflow operating profile; requirements from other paths are not cumulative.

**Selected path:** `periodic-control-review`.

**Producer:** `continual-improvement-manager`; **receiver:** `internal-it-auditor`.

**Receiving condition:** The current accepted baseline, operating period, actual measurements and unresolved evidence gaps are attributable. Material changes trigger affected reassessment and each action has an accountable owner.

**Next:** Step 8.

**Role output contracts:** `continual-improvement-manager:1`, `continual-improvement-manager:3`.

- **`handoff_itsm_periodic_review`**: For periodic maturity and improvement review, supply the actual versioned itsm periodic review record, including baseline_ref, review_period, process_outcomes, cmdb_quality, integration_reliability, evidence_refs, drift, exceptions, unresolved_findings, action_owners, requalification_scope. Independently assess the evidence against this exact criterion: The current accepted baseline, operating period, actual measurements and unresolved evidence gaps are attributable. Material changes trigger affected reassessment and each action has an accountable owner.. Do not substitute a related policy, plan or claimed execution for the required work product and observations.
  Required fields: `baseline_ref`, `review_period`, `process_outcomes`, `cmdb_quality`, `integration_reliability`, `evidence_refs`, `drift`, `exceptions`, `unresolved_findings`, `action_owners`, `requalification_scope`.
- **`workflow_context`**: Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.
  Required fields: `context_ref`, `route`, `input_refs`, `route_evidence`.
<!-- JAI:OUTPUT-CONTRACTS:END -->
