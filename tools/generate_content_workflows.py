#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
# https://www.egothor.org
"""Build explicit proposed workflow acceptance bindings from editorial mappings."""
from pathlib import Path
import argparse
import copy
import json
import re
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '.ai/runtime/tools'))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from content_spec import canonical_hash
from technical_security_evidence import load_method_manifest
from generate_output_contract_docs import replace_block
from workflow_professional_definitions import workflow_discovery_groups

from content_workflow import HANDOFF_CONTENT_CONTRACTS, SELECTIONS
import infrastructure_workflow_definitions as infrastructure
from workflow_professional_definitions import (ASSESSMENT_METHOD_REFERENCES, DAST_METHOD_SECTIONS, HANDOFF_REQUIREMENTS, WORKFLOW_PROFILES,
    WORKFLOW_VARIANT_CONDITIONS, WORKFLOW_MECHANISMS, WORKFLOW_MECHANISM_BASES,
    WORKFLOW_PATH_MECHANISMS, WORKFLOW_PATH_STEPS,
    VARIANT_HANDOFF_REQUIREMENTS, ONBOARDING_MECHANISMS, ONBOARDING_OVERLAYS,
    VARIANT_SCOPE_ASSESSMENTS, ONBOARDING_OVERLAY_REQUIREMENTS)


# Explicit source-owned handoff contracts; these stages intentionally have no
# professional role-deliverable ID. Their requirements remain canonical here.
SOURCE_HANDOFF_CONTENT = {
    'itsm-platform-and-configuration-assurance:9': {
        'required': [
            'Record the named human decision for the exact independently reviewed scope, intended use, conditions, evidence limits and accountable operating or remediation owner.',
            'Record attributable handoff acknowledgements, review triggers and retained open findings. Assessment acceptance does not grant production change or service activation authority.'],
        'conditional': [{'when': 'A residual risk or exception disposition is relied upon.',
                         'requirement': 'Reference the separate decision of the named applicable risk or policy authority and retain original findings.'}],
        'optional': []},
    'application-security-control-assurance:1': {
        'required': [
            'Record the named application owner mandate, exact application and delivery scope, applicable policies, resources and permitted work.',
            'Identify accountable human authorities, delivery and control owners. Production changes require separate current authority.'],
        'conditional': [], 'optional': []},
    'application-security-control-assurance:9': {
        'required': [
            'Reference the exact independently reviewed qualification or operating dossier, accepted scope, named human decision, conditions and accountable operating owner.',
            'Record the runbook, support responsibilities, referral ownership and review and requalification triggers. Acceptance grants no release or production change authority.'],
        'conditional': [{'when': 'A permitted exception is relied upon.',
                         'requirement': 'Reference the current exact policy and separate human risk decision while preserving original technical findings.'}],
        'optional': []},
    'technical-security-evidence-assessment:1': {
        'required': [
            'Identify the exact subjects, system boundary, intended use and accountable platform or application duties.',
            'Record available evidence revisions, custody and gaps relevant to assessment planning.'],
        'conditional': [], 'optional': []},
    'technical-security-evidence-assessment:2': {
        'required': [
            'Identify scoped assessment objectives, approved method and criterion revisions, and required evidence objects.',
            'Include mandatory controls even without an ATT&CK mapping. Record intended coverage and limits.'],
        'conditional': [{'when': 'The assessment requires an independent assessor.',
                         'requirement': 'Specify the applicable independence requirement and how it will be validated.'}],
        'optional': []},
    'technical-security-evidence-assessment:3': {
        'required': [
            'Bind each reported observation and outcome to the exact assessment plan, criterion, method and evidence revisions.',
            'Report scope, demonstrated coverage, indeterminate criteria and evidentiary limitations. Claim impact only where supported by observation.'],
        'conditional': [], 'optional': []},
    'technical-security-evidence-assessment:4': {
        'required': [
            'Record response dispositions against the exact assessment report and intended use. Name the receiving duty for each action.',
            'Retain the attributed acknowledgement or held transfer for each referral.'],
        'conditional': [
            {'when': 'A referral transfers supplied evidence.',
             'requirement': 'Check current permission for the exact named recipient and scope before transfer. Record a blocked disposition if permission is absent, ambiguous or denied.'},
            {'when': 'Engagement policy reserves the disposition to a human.',
             'requirement': 'Reference the human decision for the exact report and intended use.'}],
        'optional': []},
    'dast-control-assurance:9': {
        'required': [
            'Record exact application and existing pipeline scope, the named application owner mandate, delivery ownership, funding and capacity.',
            'Identify applicable policy, accountable authorities and integration bounds.'],
        'conditional': [], 'optional': []},
    'dast-control-assurance:19': {
        'required': [
            'Reference the accepted control baseline and versioned runbook, support responsibilities, follow-up and requalification triggers.',
            'Record the named application owner decision for the exact qualified scope before closing the integration.'],
        'conditional': [], 'optional': []},
    'dast-control-assurance:5': {
        'required': [
            'Bind formal security acceptance to the exact qualification, independent review, policy and application scope.',
            'Record the named security authority decision and effective conditions before operational takeover.'],
        'conditional': [{'when': 'A permitted exception is relied upon.',
                         'requirement': 'Reference the exact current governance decision and separate risk acceptance.'}],
        'optional': []},
    'dast-control-assurance:7': {
        'required': [
            'Reference the exact release manifest, assessed evidence and protected gate decision under the applicable policy revision.',
            'Record the actual release authority decision and confirm the other mandatory release controls. Untrusted evidence or a non-waivable failure blocks promotion.'],
        'conditional': [{'when': 'The gate relies on an exception.',
                         'requirement': 'Show authority, scope and validity for each affected finding or control requirement; retain the original technical status.'}],
        'optional': []},
    'ai-system-approval:6': {
        'required': [
            'Identify the named human authority, exact candidate version, intended use, deployment scope and reviewed risk and assurance evidence.',
            'Record the actual approval, rejection or conditional decision before the corresponding production effects; an agent recommendation is not authority.',
            'Identify conditions, unresolved evidence, monitoring obligations, validity and change triggers; reference verified external approval where the governing profile requires it.'],
        'conditional': [{'when': 'Evidence requires a bounded pilot before final approval.', 'requirement': 'Reference prior authority for that exact pilot scope, safeguards and stop conditions; pilot evidence does not authorise broader production use.'}],
        'optional': ['Decision communication within the authorised scope.']},
    'semantic-to-enterprise-publication:1': {
        'required': [
            'Identify the exact semantic model version, intended audience, purpose, scope and requested publication formats.',
            'State claims, decisions, alternatives and rationale; link material claims to evidence and distinguish facts, assumptions and unresolved questions.',
            'Identify acceptance criteria, source references, classification, disclosure limits and the owners of unresolved items.'],
        'conditional': [{'when': 'The publication requests a consequential decision.', 'requirement': 'Identify the accountable decision authority, exact decision requested and residual risks requiring disposition.'}],
        'optional': ['Supporting calculations and detailed source annexes referenced by material claims.']},
    'semantic-to-enterprise-publication:2': {
        'required': [
            'Identify reviewer, independence, exact source version and the criteria and evidence actually assessed.',
            'Locate each finding against a claim or criterion; record significance, evidence limits and required resolution.',
            'State a bounded semantic verdict, unresolved findings and any explicit waiver reference without treating missing evidence as a pass.'],
        'conditional': [{'when': 'The governing policy permits a waiver and one is relied upon.', 'requirement': 'Reference prior explicit authority for that exact criterion, scope, rationale, limits and expiry where specified; a reviewer cannot create permission to waive a mandatory gate.'}],
        'optional': ['Comparative recommendations that do not alter the underlying decision.']},
    'semantic-to-enterprise-publication:3': {
        'required': [
            'Identify the approved semantic input version and digest, selected publication archetype, audience and requested formats.',
            'Supply the actual rendered files with a manifest linking every rendition to the same semantic source; preserve claims, caveats and decisions.',
            'Record document identity, classification, references, generation limitations and dependencies needed to reproduce the projection.'],
        'conditional': [{'when': 'A required renderer or format is unavailable.', 'requirement': 'Identify the missing rendition and blocking limitation; do not claim it was produced or inspected.'}],
        'optional': ['Additional audience projections whose semantic equivalence is established.']},
    'semantic-to-enterprise-publication:4': {
        'required': [
            'Identify reviewer, exact rendered files, source binding, inspected formats and actual viewing or rendering method.',
            'Record located findings for legibility, hierarchy, density, tables, diagrams, document control and package integrity.',
            'State the publication verdict and limitations, defect disposition, and any explicit waiver; distinguish static checks from observed visual inspection.'],
        'conditional': [{'when': 'An output format or part of the package could not be inspected.', 'requirement': 'Record the missing inspection and its impact; retain the blocked state unless the governing policy permits and the exact authority explicitly approves a scoped disposition before release.'}],
        'optional': ['Annotated previews and presentation recommendations supporting the findings.']},
    'semantic-to-enterprise-publication:5': {
        'required': [
            'Identify the actual accountable authority, exact publication version and files, permitted audience and release scope.',
            'Reference the applicable semantic and publication reviews, unresolved risks and any authorised conditions or waivers.',
            'Record the explicit decision and its effective conditions using the existing authority mechanism; a drafted request or agent assertion is not approval.'],
        'conditional': [{'when': 'The governing decision requires an L0 signature.', 'requirement': 'Reference the actual operator-signed decision bound to these effects; do not manufacture a signature or inherit another output approval.'}],
        'optional': ['Communication instructions that stay within the approved audience and scope.']},
}


# Share the scope, planning, reporting and response obligations from the
# common lifecycle. Only the specialist outcomes introduce new requirements.
for workflow_key in ('network-security-segmentation-assessment',
                     'fraud-monitoring-platform-security-assessment'):
    for stage, common_stage in ((1, 1), (6, 3), (8, 4)):
        SOURCE_HANDOFF_CONTENT[f'{workflow_key}:{stage}'] = copy.deepcopy(
            SOURCE_HANDOFF_CONTENT[f'technical-security-evidence-assessment:{common_stage}'])
    SOURCE_HANDOFF_CONTENT[f'{workflow_key}:1']['required'].append(
        'Bind the exact evidence and handling scope to its existing authorization record and identify client policy, regulatory, industry or vendor criterion source revisions separately.')
    SOURCE_HANDOFF_CONTENT[f'{workflow_key}:6']['required'].extend([
        'Supply technical and executive report references with traceable findings, exception and approval register, prioritized remediation recommendations and participant identities.',
        'Keep evidence-based outcomes, professional risk interpretation and the accountable owner decision distinguishable.'])
    SOURCE_HANDOFF_CONTENT[f'{workflow_key}:7'] = {
        'required': [
            'Record the named reviewer, actual independence from all assessment authors and control operators, exact dossier, criteria and evidence revisions.',
            'Record the reviewed findings, gaps and verdict. Return unsupported claims and failed review to accountable authors; hold intended use until the required independent review is established.'],
        'conditional': [], 'optional': []}
    SOURCE_HANDOFF_CONTENT[f'{workflow_key}:8']['required'].append(
        'Reference the independent review for the exact report before recording the intended-use response; hold mandatory unsupported claims and absent authority.')

SOURCE_HANDOFF_CONTENT['network-security-segmentation-assessment:1']['required'].append(
    'Identify client-approved zoning/stage guideline, approved communication matrix and exception/assignment source revisions; state policy gaps.')
SOURCE_HANDOFF_CONTENT['fraud-monitoring-platform-security-assessment:1']['required'].append(
    'Define the exact platform cybersecurity scope, product profile applicability and evidence limits; exclude commercial fraud detection effectiveness unless independently scoped.')
SOURCE_HANDOFF_CONTENT['network-security-segmentation-assessment:2'] = {
    'required': [
        *SOURCE_HANDOFF_CONTENT['technical-security-evidence-assessment:2']['required'],
        'Supply approved zoning/stage baseline, approved and unresolved assignment registers, versioned inventory of networks, enforcement points and communication paths.',
        'Retain proposed assignments separately from approved assignments; bind the evidence plan to the actual policy revision and applicable adapter coverage.'],
    'conditional': copy.deepcopy(SOURCE_HANDOFF_CONTENT['technical-security-evidence-assessment:2']['conditional']),
    'optional': []}
SOURCE_HANDOFF_CONTENT['network-security-segmentation-assessment:3'] = {
    'required': [
        'Bind normalized policy and selector records to supplied original evidence digests, vendor identity, policy hierarchy, order and enforcement point scope.',
        'Record normalization coverage, unsupported features and unresolved references. Retain raw sources locally and project only authorized fields.'],
    'conditional': [], 'optional': []}
SOURCE_HANDOFF_CONTENT['network-security-segmentation-assessment:4'] = {
    'required': [
        'Supply the communication comparison against the exact approved matrix, with independent configured and observed evidence and scope of reachability evidence.',
        'Identify cross-stage exceptions, unresolved assignments, enforcement coverage and technical findings. Missing routing, NAT or policy semantics leave affected conclusions indeterminate.'],
    'conditional': [], 'optional': []}
SOURCE_HANDOFF_CONTENT['network-security-segmentation-assessment:5'] = {
    'required': [
        'Supply rule quality, management access, logging, anti-spoofing, lateral movement and periodic governance findings against versioned criteria.',
        'Record actual check coverage, approval and exception evidence, and the difference between deterministic findings and professional interpretation. Zero counters without a reliable observation interval establish no unused-rule conclusion.'],
    'conditional': [], 'optional': []}
SOURCE_HANDOFF_CONTENT['fraud-monitoring-platform-security-assessment:2'] = {
    'required': [
        'Supply exact deployment, modules, version, component, interface, data-flow, classification and trust-boundary revisions with accountable duties.',
        'Record unavailable and contradictory deployment evidence and route precise evidence requests. Product assumptions do not establish applicability.'],
    'conditional': [], 'optional': []}
SOURCE_HANDOFF_CONTENT['fraud-monitoring-platform-security-assessment:3'] = copy.deepcopy(
    SOURCE_HANDOFF_CONTENT['technical-security-evidence-assessment:2'])
SOURCE_HANDOFF_CONTENT['fraud-monitoring-platform-security-assessment:4'] = {
    'required': [
        'Supply scoped transaction integrity, platform, interface, identity/access, data protection, monitoring and vulnerability-management findings bound to exact criteria and sources.',
        'Report pending and unsupported evidence, actual coverage and limitations. Keep raw supplied material and transaction data inside authorized custody.'],
    'conditional': [], 'optional': []}
SOURCE_HANDOFF_CONTENT['fraud-monitoring-platform-security-assessment:5'] = {
    'required': [
        'Supply evidence of privileged decision and rule/threshold governance, applicable model governance, case access and audit integrity, and resilience, recovery, fail behavior and supplier responsibilities.',
        'Preserve control applicability and unsupported conclusions, especially missing dual-control approval, audit or behavioral resilience evidence.'],
    'conditional': [], 'optional': []}


def _variant_requirement(workflow, step, selector, base):
    return infrastructure.REQUIREMENTS.get((workflow, step, selector),
        VARIANT_HANDOFF_REQUIREMENTS.get((workflow, step, selector),
            VARIANT_HANDOFF_REQUIREMENTS.get((workflow, step, base))))


def professional_workflows(root=ROOT):
    """Return canonical workflows enriched by exact authored professional profiles.

    Args:
        root: Checkout containing canonical workflow rows.
    Returns:
        A copy of the complete workflow registry with explicit intake, route and
        handoff requirements. Shared intake evidence is referenced, not repeated.
    Raises:
        ValueError: An authored workflow/step is missing or has an invalid field list.
        OSError: The canonical source cannot be read.
    """
    document = json.loads((Path(root) / '.ai/runtime/workflows.json').read_text())
    workflows = document['workflows']
    keys = {workflow['key'] for workflow in workflows}
    if keys != set(HANDOFF_REQUIREMENTS) or keys != set(WORKFLOW_PROFILES) or keys != set(SELECTIONS):
        raise ValueError('WORKFLOW_PROFESSIONAL_PROFILE_COVERAGE')
    for workflow in workflows:
        key = workflow['key']
        if key == 'new-service-onboarding':
            workflow['outcome'] = 'An owned service with controlled configuration and change, proportionate validation, observability, support, recovery and service-level evidence.'
            neutral = {
                2: ('controlled service configuration baseline and verification evidence', 'Service configuration is versioned, reviewed and verified against the selected mechanism and applicable guardrails'),
                3: ('service dependency and supply-chain assurance evidence', 'Critical dependencies have provenance, accountable ownership, controlled privileges and bounded assurance'),
                4: ('controlled service change path with identity and provenance evidence', 'Changes use governed identities, traceable inputs and an authorised observable change path'),
                7: ('service promotion or supplier-change model and recovery evidence', 'Change identity and sequence are traceable; recovery and escalation limits are explicit and validated'),
            }
            for step in workflow['steps']:
                if step['step'] in neutral:
                    step['hands_over'], step['gate'] = neutral[step['step']]
        definitions = HANDOFF_REQUIREMENTS[key]
        if len(definitions) != len(workflow['steps']):
            raise ValueError('WORKFLOW_PROFESSIONAL_STEP_COVERAGE: ' + key)
        if len(SELECTIONS[key]) != len(workflow['steps']):
            raise ValueError('WORKFLOW_PROFESSIONAL_SELECTION_COVERAGE: ' + key)
        inputs, variants, rework, stop, exit_rule = WORKFLOW_PROFILES[key]
        profile = {
            'id': 'workflow-profile/' + key, 'version': '1.0.0',
            'basis': 'JAI-authored professional intake and route practice; independent professional qualification remains separate.',
            'entry_inputs': inputs,
            'variants': [{'id': name, 'mechanisms': mechanisms, 'evidence': evidence}
                         for name, mechanisms, evidence in (*variants, *infrastructure.VARIANTS.get(key, []))],
            'routes': [
                {'id': 'continue', 'trigger': 'The current handoff criteria and applicable prerequisites are satisfied.',
                 'action': 'Continue to the registered receiving duty with exact output and evidence references.'},
                {'id': 'rework', 'trigger': 'A current criterion fails or required information changes.', 'action': rework},
                {'id': 'stop', 'trigger': 'An applicable authority, legal, safety or mandatory-control boundary forbids the effect.', 'action': stop},
                {'id': 'exit', 'trigger': 'The bounded outcome is accepted or the entitled owner rejects, cancels or defers the scope.', 'action': exit_rule}],
            'context_policy': 'Select intake and mechanism variant once per actual context version. Carry the reviewed record by versioned evidence reference. Reuse unchanged evidence; recheck mutable prerequisites only at the action they govern. A new context version requires its own relevant review, not reconstruction of historical work.',
            'scope_assessment': VARIANT_SCOPE_ASSESSMENTS[key],
            'paths': [],
        }
        for variant in profile['variants']:
            name = variant['id']
            mechanisms = (ONBOARDING_MECHANISMS if key == 'new-service-onboarding' and name in ONBOARDING_OVERLAYS
                          else WORKFLOW_MECHANISMS.get(key, [None]))
            mechanisms = infrastructure.MECHANISMS.get((key, name),
                WORKFLOW_PATH_MECHANISMS.get((key, name), mechanisms))
            if key == 'vulnerability-to-remediation' and name == 'risk-acceptance':
                mechanisms = [None]
            for mechanism in mechanisms:
                path_id = name + '/' + mechanism if mechanism else name
                default_steps = [step['step'] for step in workflow['steps'] if not step.get('variant_only')]
                path_steps = WORKFLOW_PATH_STEPS.get((key, path_id), WORKFLOW_PATH_STEPS.get((key, name), default_steps))
                path_steps = infrastructure.PATH_STEPS.get((key, path_id), path_steps)
                profile['paths'].append({'id': path_id,
                    'variant': name, 'mechanism': mechanism or name,
                    'steps': path_steps, 'terminal_step': path_steps[-1]})
        workflow['operating_profile'] = profile
        for variant in profile['variants']:
            condition = WORKFLOW_VARIANT_CONDITIONS.get((key, variant['id']))
            if condition:
                variant['when'] = copy.deepcopy(condition)
        if key != 'new-service-onboarding':
            workflow['applicability'] = {
                'selection_rule': 'Use the actual bounded request, current environment and decision rights to select one applicable mechanism variant. Unknown applicability remains pending; the routing record grants no authority.',
                'invariant_outcomes': [workflow['outcome'], 'Retain source-version traceability, accountable receiving duties and every applicable existing gate.'],
                'variants': [{'context': name, 'mechanisms': mechanisms, 'evidence': evidence}
                             for name, mechanisms, evidence in (*variants, *infrastructure.VARIANTS.get(key, []))],
                'disposition_rule': rework + ' ' + stop + ' ' + exit_rule + ' Mechanism selection is not a waiver of security, legal or acceptance obligations.',
            }
        for step, (record, fields) in zip(workflow['steps'], definitions):
            fields = fields.split()
            if len(fields) != len(set(fields)) or len(fields) < 4:
                raise ValueError('WORKFLOW_PROFESSIONAL_FIELDS: ' + key)
            ident = f"{key}:{step['step']}"
            contract = copy.deepcopy(HANDOFF_CONTENT_CONTRACTS.get(ident, {
                'id': 'handoff/' + ident, 'version': '1.0.0',
                'basis': 'JAI-authored exact handoff information; complements the source gate and role obligations without granting authority.',
                'units': [{
                    'id': 'handoff/' + ident + '.' + record,
                    'semantic_field': 'handoff_' + record,
                    'required_fields': fields,
                    'acceptance_criterion': 'For ' + step['hands_over'] + ', supply the actual versioned ' + record.replace('_', ' ') + ' record, including ' + ', '.join(fields) + '. Independently assess the evidence against this exact criterion: ' + step['gate'] + '. Do not substitute a related policy, plan or claimed execution for the required work product and observations.'}]}))
            if key == 'dast-control-assurance':
                sections = DAST_METHOD_SECTIONS[step['step']]
                contract['units'][0]['acceptance_criterion'] += (
                    ' Apply the relevant requirements and evidence criteria in dast-methodology.md: '
                    + sections + '. Record each unmet or inapplicable obligation and its disposition.')
            if key in ASSESSMENT_METHOD_REFERENCES:
                contract['units'][0]['acceptance_criterion'] += (
                    ' Apply the applicable evidence and limitation requirements in it-role-workflows/references/'
                    + ASSESSMENT_METHOD_REFERENCES[key] +
                    ' and the shared technical-security-evidence-assessment.md lifecycle. '
                    'For banking scope, record applicability using banking-ict-assessment-applicability.md.')
            contract['subject'] = step['hands_over']
            contract['workflow_profile_hash'] = canonical_hash(profile)
            contract['units'].append({
                'id': 'handoff/' + ident + '.workflow_context',
                'semantic_field': 'workflow_context',
                'required_fields': ['context_ref', 'route', 'input_refs', 'route_evidence'],
                'acceptance_criterion': 'Reference the already-reviewed versioned intake context and selected mechanism variant; identify actual input versions and current continue/rework/stop/exit disposition with evidence. Do not reconstruct unchanged intake or historical decisions. Recheck only mutable prerequisites governing this action; a context reference cannot grant approval.'})
            step['handoff_content_contract'] = contract
        for step in workflow['steps']:
            step['variant_bindings'] = {}
            for path in profile['paths']:
                if step['step'] not in path['steps']:
                    continue
                mechanism = path['mechanism']
                selector = (mechanism if key in WORKFLOW_MECHANISMS or key == 'new-service-onboarding'
                            else path['variant'])
                base_selector = WORKFLOW_MECHANISM_BASES.get((key, selector), selector)
                override = _variant_requirement(key, step['step'], selector, base_selector)
                chosen = copy.deepcopy(step['handoff_content_contract'])
                criterion = step['gate']
                contract_role = {'architecture-repository-engineer': 'architecture-repository-and-modelling-lead',
                                 'model-consistency-reviewer': 'architecture-repository-and-modelling-lead'}.get(step['slug'], step['slug'])
                choice = SELECTIONS[key][step['step'] - 1]
                ids = [] if choice == 'source' else [f'{contract_role}:{number}' for number in choice.split(',')]
                producer = ('agent:' if step['skill'] == 'agent' else 'engagement:' if step['skill'] in ('dynamic', 'external') else '') + step['slug']
                if override:
                    record, fields, criterion, ids, producer = override
                    chosen['units'] = [{
                        'id': chosen['id'] + '.' + record,
                        'semantic_field': 'handoff_' + record,
                        'required_fields': fields.split(),
                        'acceptance_criterion': criterion}, copy.deepcopy(chosen['units'][-1])]
                if key == 'new-service-onboarding' and mechanism == 'cloud-native':
                    criterion = {2: 'Applies idempotently from clean; plan reviewed before apply',
                                 3: 'Non-root, no build secrets, pinned digests',
                                 4: 'No static cloud credentials in the CI system',
                                 7: 'The same immutable artefact is promoted, never rebuilt'}.get(step['step'], criterion)
                    chosen['units'][0]['acceptance_criterion'] += ' Cloud-native mechanism criterion: ' + criterion + '.'
                overlay = ONBOARDING_OVERLAY_REQUIREMENTS.get((path['variant'], step['step'])) if key == 'new-service-onboarding' else None
                if overlay:
                    record, fields, acceptance = overlay
                    chosen['units'].insert(-1, {'id': chosen['id'] + '.' + record,
                        'semantic_field': 'handoff_' + record, 'required_fields': fields.split(),
                        'acceptance_criterion': acceptance})
                position = path['steps'].index(step['step'])
                next_steps = path['steps'][position + 1:]
                if next_steps:
                    next_step = workflow['steps'][next_steps[0] - 1]
                    next_override = _variant_requirement(key, next_step['step'], selector, base_selector)
                    receiver = next_override[4] if next_override else ('agent:' if next_step['skill'] == 'agent' else 'engagement:' if next_step['skill'] in ('dynamic', 'external') else '') + next_step['slug']
                else:
                    receiver = 'engagement:named-authority'
                step['variant_bindings'][path['id']] = {
                    'contract_ids': ids, 'producer_role': producer, 'receiving_role': receiver,
                    'acceptance_criterion': criterion, 'handoff_content_contract': chosen,
                    'next_step': next_steps[0] if next_steps else None}
    return document


def build(root=ROOT):
    """Return proposed bindings with source hashes and exact registered contract IDs.

    Args:
        root: Repository containing canonical workflow references and contracts.
    Returns:
        JSON-compatible workflow catalogue covering every explicit selected
        stage exactly once; the handoff total follows the canonical chains.
    Raises:
        ValueError: If source rows, roles or editorial selections no longer match.
    """
    root = Path(root)
    contracts = {c['id']:c for c in json.loads((root/'.ai/runtime/artifacts/contracts/role-deliverables.v3.json').read_text())['contracts']}
    rows = []
    workflows=professional_workflows(root)['workflows']
    source_keys = [source['key'] for source in workflows]
    if len(source_keys) != len(set(source_keys)) or set(source_keys) != set(SELECTIONS):
        raise ValueError('WORKFLOW_KEY_COVERAGE: canonical chains and explicit selections must cover the same workflows')
    for source in sorted(workflows,key=lambda item:item['key']):
        workflow=source['key']
        selections=SELECTIONS[workflow]
        path=root/'.ai/runtime/workflows.json'
        chain=[]
        for step in source['steps']:
            role=step['slug']
            if step['skill']=='agent':
                role='agent:'+role
            elif step['skill'] in ('dynamic','external'):
                role='engagement:'+role
            cells=[str(step['step']),step['role'],step['does'],step['hands_over'],step['gate']]
            chain.append((cells,role))
        if len(chain)!=len(selections):
            raise ValueError(f'WORKFLOW_SOURCE_CHANGED: {workflow}')
        for index,((cells,role),choice) in enumerate(zip(chain,selections)):
            contract_role = {'agent:architecture-repository-engineer':'architecture-repository-and-modelling-lead',
                             'agent:model-consistency-reviewer':'architecture-repository-and-modelling-lead'}.get(role,role)
            ids=[] if choice=='source' else [f'{contract_role}:{n}' for n in choice.split(',')]
            if any(c not in contracts for c in ids):
                raise ValueError(f'UNKNOWN_CONTRACT: {workflow}:{index+1}')
            step = source['steps'][index]
            if step.get('variant_only'):
                receiving_role = next(iter(step['variant_bindings'].values()))['receiving_role']
            else:
                receiving_role = next(
                    (chain[item['step'] - 1][1] for item in source['steps'][index + 1:]
                     if not item.get('variant_only')), 'engagement:named-authority')
            rows.append({'handoff_id':f'{workflow}:{index+1}','workflow_id':workflow,'step':index+1,
                'producer_role':role,'receiving_role':receiving_role,
                'handover':cells[3],'acceptance_criterion':cells[4], 'contract_ids':ids,
                'contract_selection':'explicit-source-contract' if choice=='source' else 'registered-contracts',
                'artifact_types':sorted({contracts[c]['jai']['semantics']['artifact_type'] for c in ids}),
                'source_ref':str(path.relative_to(root)), 'source_hash':canonical_hash(source),
                'obligation_basis':'Existing workflow handover/gate and explicit professional contract mapping; proposed, pending domain approval.',
                'receiver_checks':['exact-contract-binding','content-qa-replay','existing-gates-preserved','independent-receiver-attestation','specific-gate-evidence']})
            rows[-1]['handoff_content_contract'] = copy.deepcopy(source['steps'][index]['handoff_content_contract'])
            rows[-1]['variant_bindings'] = copy.deepcopy(source['steps'][index]['variant_bindings'])
    for row in rows:
        if row['contract_selection'] == 'explicit-source-contract':
            row['source_content_contract'] = {
                'id': row['handoff_id'], 'version': '1.0.0',
                'basis': 'JAI-authored source handoff practice; supplements the existing workflow gate without granting authority.',
                **SOURCE_HANDOFF_CONTENT[row['handoff_id']]}
    expected_handoffs = sum(len(SELECTIONS[key]) for key in source_keys)
    if len(rows) != expected_handoffs or len({row['handoff_id'] for row in rows}) != expected_handoffs:
        raise ValueError(f'WORKFLOW_COUNT_CHANGED: {len(rows)}')
    result={'schema_version':'1.0.0','status':'proposed','workflow_count':len(SELECTIONS),'handoff_count':len(rows),
            'profiles': {source['key']: source['operating_profile'] for source in workflows}, 'bindings':rows}
    result['catalog_hash']=canonical_hash(result)
    return result


def professional_projection(root=ROOT):
    """Return the source-owned enriched workflow registry as deterministic JSON.

    Args:
        root: Checkout containing the registry and exact maintained definitions.
    Returns:
        Mapping with the single canonical workflow-registry path and JSON text.
    Raises:
        ValueError, OSError: Source definitions are incomplete or unreadable.
    """
    return {'.ai/runtime/workflows.json': json.dumps(professional_workflows(root), indent=2, ensure_ascii=False) + '\n'}


def summary_projections(root=ROOT):
    """Return routing summaries with counts derived from canonical catalogues.

    Args:
        root: Repository containing workflow/role registries and existing skills.
    Returns:
        Relative skill paths mapped to complete updated text. Manual prose,
        role rows and surrounding prose are retained. Discovery tables use canonical rows.
    Raises:
        ValueError: If a required projection or expected count location is absent.
        OSError: If a canonical registry cannot be read.

    This projection runs at catalogue generation/check boundaries, never on a
    productive handoff. Canonical records, rather than a second count registry,
    determine the summaries.
    """
    root = Path(root)
    workflows = json.loads((root / '.ai/runtime/workflows.json').read_text())['workflows']
    roles = json.loads((root / '.ai/runtime/roles.json').read_text())['roles']
    result = {}

    def read(relative):
        path = root / relative
        if not path.is_file():
            raise ValueError(f'SUMMARY_PROJECTION_MISSING: {relative}')
        return path.read_text()

    def replace(pattern, replacement, text, location):
        updated, count = re.subn(pattern, replacement, text, flags=re.M)
        if count != 1:
            raise ValueError(f'SUMMARY_COUNT_LOCATION: {location}')
        return updated

    relative = '.ai/skills/it-role-workflows/SKILL.md'
    text = read(relative)
    text = replace(r'`workflows: \d+`', f'`workflows: {len(workflows)}`', text, relative)
    text = replace(r'across \d+ end-to-end workflow chains',
                   f'across {len(workflows)} end-to-end workflow chains', text, relative)
    groups = []
    for label, members in workflow_discovery_groups(workflows).items():
        groups.extend((f'### {label}', '', '| Workflow | Steps | Trigger |', '| --- | --- | --- |'))
        for workflow in members:
            trigger = workflow['trigger'].replace('|', '&#124;')
            groups.append(f"| [{workflow['title']}](references/{workflow['key']}.md) | "
                          f"{len(workflow['steps'])} | {trigger} |")
        groups.append('')
    text = replace_block(text, '\n'.join(groups), '<!-- JAI:WORKFLOW-GROUPS:START -->',
                         '<!-- JAI:WORKFLOW-GROUPS:END -->')
    result[relative] = text
    for skill in sorted({role['skill'] for role in roles}):
        selected = [role for role in roles if role['skill'] == skill]
        relative = f'.ai/skills/{skill}/SKILL.md'
        text = read(relative)
        text = replace(r'role skills: \d+ (?:defined|base) roles', f'role skills: {len(selected)} base roles', text, relative)
        text = replace(r'`(?:base )?roles: \d+`', f'`base roles: {len(selected)}`', text, relative)
        advises = sum(role['tool_tier'] == 'advise' for role in selected)
        if advises:
            text = replace(r'\d+ of the \d+ (?:base )?roles here', f'{advises} of the {len(selected)} base roles here', text, relative)
        result[relative] = text
    return result


def _product_profile_text(profile, method):
    if (profile.get('schema') != 'jai.technical-security-product-profile/v1'
            or profile.get('method') != method['id']
            or not profile.get('aliases') or not profile.get('revision')):
        raise ValueError('Invalid technical security product profile')
    title = profile['aliases'][0] + ' assessment product profile'
    sources = {row['id']: row for row in profile['vendor_sources']}
    if len(sources) != len(profile['vendor_sources']):
        raise ValueError('Duplicate product profile source identity')
    lines = [f'# {title}', '',
             f"Profile revision `{profile['revision']}`. Applicable assessment method `{method['id']}`.", '',
             'Use this profile to identify product-specific questions and obtain attributable evidence for the actual deployment.', '',
             '## Qualification and scope', '',
             f"**Qualification** {profile['qualification'].replace('-', ' ').capitalize()}.", '']
    scopes = profile['qualified_product_scopes']
    if scopes:
        lines += ['Qualified product scopes supplied by the profile:', '', '```json',
                  json.dumps(scopes, indent=2, ensure_ascii=False), '```', '']
    else:
        lines += ['The profile contains no qualified product release or deployment scope.', '']
    lines += ['## Vendor-described product capabilities', '']
    for fact in profile['verified_product_facts']:
        source = sources[fact['source']]
        lines.append(f"- {fact['fact']} [Official vendor overview]({source['url']}).")
    for heading, key in (('Version-dependent behavior', 'version_dependent'),
                         ('Customer deployment decisions', 'customer_deployment'),
                         ('Unknown or unavailable evidence', 'unknown_or_unavailable')):
        lines += ['', f'## {heading}', '', *['- ' + item for item in profile[key]]]
    lines += ['', '## Evidence request template', '',
              '| Evidence area | Request |', '| --- | --- |',
              *[f"| {item['id'].replace('-', ' ').capitalize()} | {item['request']} |"
                for item in profile['intake_template']], '', profile['unavailable_evidence'], '',
              '## Sources', '']
    for source in sources.values():
        lines.append(f"- {source['scope']} Accessed {source['accessed']}. [Official vendor source]({source['url']}).")
    lines += ['', 'Maintained by the technical security evidence method maintainer. Review when official product facts, the evidence contract or qualification changes.', '']
    return '\n'.join(lines)


def method_reference_projections(root=ROOT):
    """Project maintained method guides and registered product profiles.

    Args:
        root: Repository containing skill references and the method manifest.
    Returns:
        Mapping of public method/profile pages and installed profile guides to text.
    Raises:
        ValueError: A profile reference, declared method or profile identity is invalid.
        OSError: A required source reference is absent.
    """
    root = Path(root)
    directory = '.ai/skills/it-role-workflows/references'
    references = root / directory
    names = ('dast-methodology.md', *dict.fromkeys(ASSESSMENT_METHOD_REFERENCES.values()),
             'banking-ict-assessment-applicability.md')
    result = {f'docs/reference/{name}': (references / name).read_text() for name in names}
    manifest = load_method_manifest(references / 'technical-security-evidence-methods.v1.json')
    for method in manifest.methods.values():
        for profile_ref in method.get('profile_refs', []):
            if not isinstance(profile_ref, str) or not re.fullmatch(r'[a-z0-9-]+\.v[0-9]+\.json', profile_ref):
                raise ValueError('Invalid product profile reference')
            profile = json.loads((references / profile_ref).read_text())
            name = profile_ref.split('.v', 1)[0] + '.md'
            public = f'docs/reference/{name}'
            if public in result:
                raise ValueError('Duplicate product profile projection')
            result[public] = result[f'{directory}/{name}'] = _product_profile_text(profile, method)
    return result


def _project_operator_guidance(source, public, workflow_names, reference_names):
    start = '<!-- BEGIN workflow-operator-guidance -->'
    end = '<!-- END workflow-operator-guidance -->'
    if not any(marker in text for text in (source, public) for marker in (start, end)):
        return public
    if source.count(start) != 1 or source.count(end) != 1 or source.index(end) < source.index(start):
        raise ValueError('Expected exactly one ordered source operator-guidance marker pair')
    content = source.split(start, 1)[1].split(end, 1)[0].strip()
    if not content:
        raise ValueError('Source operator guidance is empty')

    def public_link(match):
        name, fragment = match.group(1), match.group(2) or ''
        if name in workflow_names:
            return match.group(0)
        if name in reference_names:
            return f'](../reference/{name}{fragment})'
        raise ValueError(f'No public projection for operator guidance reference {name}')

    content = re.sub(r'\]\(([a-z0-9-]+\.md)(#[^\s)]+)?\)', public_link, content)
    return replace_block(public, content, start, end)


def _workflow_navigation(root, method_pages):
    path = root / 'mkdocs.yml'
    text = path.read_text()
    workflows = json.loads((root / '.ai/runtime/workflows.json').read_text())['workflows']
    groups = workflow_discovery_groups(workflows)
    start = '# JAI:SPECIALIST-WORKFLOWS:START'
    end = '# JAI:SPECIALIST-WORKFLOWS:END'
    rows = []
    for workflow in groups['Specialist workflows']:
        title = json.dumps(workflow['title'], ensure_ascii=False)
        rows.append(f"          - {title}: workflow-library/{workflow['key']}.md")
    rendered = replace_block(text, '\n'.join(rows), start, end)
    rendered = rendered.replace(f'\n{end}', f'\n          {end}')
    method_start = '# JAI:WORKFLOW-METHODS:START'
    method_end = '# JAI:WORKFLOW-METHODS:END'
    method_rows = []
    for relative, content in method_pages.items():
        if relative.startswith('docs/reference/'):
            title = json.dumps(content.splitlines()[0].removeprefix('# '), ensure_ascii=False)
            method_rows.append(f"          - {title}: {relative.removeprefix('docs/')}")
    rendered = replace_block(rendered, '\n'.join(method_rows), method_start, method_end)
    rendered = rendered.replace(f'\n{method_end}', f'\n          {method_end}')
    library = rendered.split('  - Workflow library:\n', 1)[1].split('  - Capabilities:', 1)[0]
    base_navigation = library.split('      - Specialist workflows:', 1)[0]
    base_keys = re.findall(r'workflow-library/([\w-]+)\.md', base_navigation)
    if sorted(base_keys) != sorted(workflow['key'] for workflow in groups['Base workflows']):
        raise ValueError('Base workflow navigation must cover its registered workflows exactly once')
    return rendered


def applicability_projections(root=ROOT, method_pages=None):
    """Return workflow skill and public guidance with canonical context rules.

    Args:
        root: Repository root containing workflows and maintained references.
        method_pages: Optional projected method and profile pages for public links.
    Returns:
        Relative skill/public paths mapped to text. Public guidance precedes
        the reference diagram or step table. Only workflows with an explicit
        applicability record participate; no branch is inferred from a title.
    Raises:
        ValueError: If an owned marker is incomplete or duplicated.
        OSError: If a participating reference cannot be read.
    """
    root = Path(root)
    workflows = json.loads((root / '.ai/runtime/workflows.json').read_text())['workflows']
    if {workflow['key'] for workflow in workflows} == set(WORKFLOW_PROFILES):
        workflows = professional_workflows(root)['workflows']
    workflow_names = {workflow['key'] + '.md' for workflow in workflows}
    reference_names = {Path(path).name for path in (method_pages or {}) if path.startswith('docs/reference/')}
    reference_names.update(path.name for path in (root / 'docs/reference').glob('*.md'))
    start = '<!-- BEGIN workflow-applicability -->'
    end = '<!-- END workflow-applicability -->'
    result = {}
    for workflow in workflows:
        if 'applicability' not in workflow:
            continue
        profile = workflow['applicability']
        lines = [start, '## Context and mechanism applicability', '', profile['selection_rule'], '',
                 '**Invariant outcomes:**', '']
        lines.extend('- ' + outcome for outcome in profile['invariant_outcomes'])
        lines += ['', '| Context | Mechanisms | Required evidence |', '| --- | --- | --- |']
        lines.extend('| ' + ' | '.join(variant[key] for key in ('context', 'mechanisms', 'evidence')) + ' |'
                     for variant in profile['variants'])
        lines += ['', profile['disposition_rule'], end]
        operating = workflow.get('operating_profile')
        if operating:
            lines[-1:-1] = ['', '**Entry information (selected once per actual context version):**', '',
                *['- ' + value for value in operating['entry_inputs']], '',
                operating['context_policy'], '', '**Continuation, rework, stop and exit:**', '',
                *['- **' + route['id'] + '** — ' + route['trigger'] + ' ' + route['action']
                  for route in operating['routes']]]
            guarded = [variant for variant in operating['variants'] if variant.get('when')]
            lines[-1:-1] = ['', '**Bounded paths and scope:**', '', operating['scope_assessment'], '',
                '| Selected path | Applicable stages | Terminal stage |', '| --- | --- | ---: |',
                *['| ' + path['id'] + ' | ' + ', '.join(str(step) for step in path['steps'])
                  + ' | ' + str(path['terminal_step']) + ' |' for path in operating['paths']],
                '', 'A path with a separate mechanism requires that explicit mechanism selection in the versioned intake record. Unknown selection remains pending. Later out-of-scope stages cannot claim acceptance; a terminal exit still needs the registered exact-scope authority.']
            if guarded:
                labels = {'processes_personal_data': 'personal data are processed',
                          'regulatory_requirement': 'a regulatory requirement applies'}
                lines[-1:-1] = ['', '**Context guards:**', '',
                    *['- **' + variant['id'] + '** requires evidence that the statement "'
                      + labels[variant['when']['field']] + '" is '
                      + str(variant['when']['value']).lower()
                      + '; unknown applicability remains pending.' for variant in guarded]]
        block = '\n'.join(lines)
        for relative in (f".ai/skills/it-role-workflows/references/{workflow['key']}.md",
                         f"docs/workflow-library/{workflow['key']}.md"):
            text = (root / relative).read_text()
            if '<!-- BEGIN workflow-operator-guidance -->' in text:
                for heading, field in (('Trigger', 'trigger'), ('Intended outcome', 'outcome')):
                    pattern = rf'(## {heading}\s*\n\s*\n)[^\n]+'
                    text, count = re.subn(pattern, lambda match: match.group(1) + workflow[field], text, count=1)
                    if count != 1:
                        raise ValueError(f'Workflow metadata heading missing: {relative} {heading}')
            if workflow.get('operating_profile'):
                by_number = {step['step']: step for step in workflow['steps']}
                def source_row(match):
                    step = by_number.get(int(match.group(1)))
                    if step is None:
                        return match.group(0)
                    cells = [str(step[field]) for field in ('step', 'role', 'does', 'hands_over', 'gate')]
                    if relative.startswith('.ai/') and step['skill'].startswith('it-roles-'):
                        cells[1] = '[' + step['role'] + '](../../' + step['skill'] + '/references/' + step['slug'] + '.md)'
                    return '| ' + ' | '.join(cells) + ' |'
                text = re.sub(r'^\|\s*(\d+)\s*\|[^\n]+$', source_row, text, flags=re.M)
                if relative.startswith('docs/'):
                    text = re.sub(r'(## Intended outcome\s*\n\s*\n)[^\n]+',
                                  lambda match: match.group(1) + workflow['outcome'], text, count=1)
            if start not in text and end not in text:
                anchors = ('<!-- JAI:WORKFLOW-DIAGRAM:START -->', '## Workflow steps and gates') if relative.startswith('docs/') else ()
                anchor = next((anchor for anchor in anchors if anchor in text), None)
                if anchor:
                    text = text.replace(anchor, block + '\n\n' + anchor, 1)
                else:
                    text = text.rstrip() + '\n\n' + block + '\n'
            elif text.count(start) == text.count(end) == 1 and text.index(start) < text.index(end):
                text = text[:text.index(start)] + block + text[text.index(end) + len(end):]
            else:
                raise ValueError(f'WORKFLOW_APPLICABILITY_MARKERS: {workflow["key"]}')
            if relative.startswith('docs/'):
                source = result[f".ai/skills/it-role-workflows/references/{workflow['key']}.md"]
                text = _project_operator_guidance(source, text, workflow_names, reference_names)
            result[relative] = text
    return result


def stage_siem_pilot(root, deployment_path):
    """Build an isolated SIEM registration with explicit candidate deployment facts.

    Args:
        root: Checkout with the canonical workflow and artifact contracts.
        deployment_path: JSON mapping of candidate product deployment tuples.
    Returns:
        Complete staged registration suitable for explicit host loading.
    Raises:
        OSError, ValueError: Missing source or invalid workflow/deployment facts.
    """
    from compose_role_library import _ClosedLoader
    from workflow_role_selection import stage_siem_workflow
    import yaml
    from content_spec import load_json

    root = Path(root)
    source = root / '.ai/role-library/workflows/siem-log-source-integration.yaml'
    draft = yaml.load(source.read_bytes(), Loader=_ClosedLoader)
    contracts = load_json(root / '.ai/runtime/artifacts/contracts/role-deliverables.v3.json')['contracts']
    return stage_siem_workflow(draft, load_json(deployment_path), build(root),
                               {row['id']: row for row in contracts})


def stage_specialist_profiles(root, source_path):
    """Compile a reviewed profile source against canonical workflows and composed roles.

    Args:
        root: Repository root containing canonical workflow and role definitions.
        source_path: Path to the reviewed specialist profile declarations.

    Returns:
        Staged workflow policy bound to the compiled role and output contracts.
    """
    from compose_role_library import compose
    from content_spec import load_json
    from lifecycle import blob
    from workflow_specialist_profiles import stage_policy

    composition = compose(root)
    roles = {row['slug']: row for row in composition.registry['roles']}
    instructions = {slug: blob(raw) for slug, raw in composition.instructions.items()}
    ancestry = {slug: entry['ancestry'] for slug, entry in composition.manifest['roles'].items()}
    contracts = load_json(root / '.ai/runtime/artifacts/contracts/role-deliverables.v3.json')['contracts']
    return stage_policy(build(root), load_json(source_path), roles, instructions,
                        {row['id']: row for row in contracts}, ancestry)


def main(argv=None):
    """Write/check the generated catalogue; return one on drift or invalid source.

    Args:
        argv: Optional command arguments.
    Returns:
        Zero on success, one on source/catalogue mismatch.
    """
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check',action='store_true')
    parser.add_argument('--stage-siem-pilot', type=Path)
    parser.add_argument('--product-scopes', type=Path)
    parser.add_argument('--specialist-profiles', type=Path)
    parser.add_argument('--stage-specialist-policy', type=Path)
    args=parser.parse_args(argv)
    if args.specialist_profiles is not None or args.stage_specialist_policy is not None:
        if not args.specialist_profiles or not args.stage_specialist_policy or args.check or args.stage_siem_pilot or args.product_scopes:
            parser.error('specialist policy staging requires --specialist-profiles and --stage-specialist-policy')
        result = stage_specialist_profiles(ROOT, args.specialist_profiles)
        with args.stage_specialist_policy.open('x', encoding='utf-8') as output:
            json.dump(result, output, indent=2, ensure_ascii=False)
            output.write('\n')
        return 0
    if args.stage_siem_pilot is not None:
        if args.check or args.product_scopes is None:
            parser.error('--stage-siem-pilot requires --product-scopes and a new output path')
        encoded = json.dumps(stage_siem_pilot(ROOT, args.product_scopes), indent=2, ensure_ascii=False) + '\n'
        with args.stage_siem_pilot.open('x', encoding='utf-8') as output:
            output.write(encoded)
        return 0
    if args.product_scopes is not None:
        parser.error('--product-scopes requires --stage-siem-pilot')
    method_pages = method_reference_projections(ROOT)
    payloads = {**professional_projection(), '.ai/runtime/content/workflow-acceptance.json': json.dumps(build(),indent=2,ensure_ascii=False)+'\n',
                **summary_projections(), **applicability_projections(ROOT, method_pages), **method_pages}
    payloads['mkdocs.yml'] = _workflow_navigation(ROOT, method_pages)
    guidance = ROOT / 'docs/architecture/specialist-workflows.md'
    payloads['.ai/skills/it-role-workflows/references/specialist-workflows.md'] = guidance.read_text()
    role_guidance = ROOT / 'docs/architecture/specialist-roles.md'
    payloads['.ai/runtime/specialist-roles.md'] = role_guidance.read_text()
    if args.check:
        return 0 if all((ROOT/path).is_file() and (ROOT/path).read_text()==payload
                        for path,payload in payloads.items()) else 1
    for path,payload in payloads.items():
        if not (ROOT/path).is_file() or (ROOT/path).read_text() != payload:
            (ROOT/path).write_text(payload)
    return 0

if __name__=='__main__':
    raise SystemExit(main())
