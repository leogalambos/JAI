# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
# https://www.egothor.org
"""Source-owned infrastructure paths for the existing governed workflows."""

READINESS = 'design-to-operational-readiness'
PRODUCTION = 'production-change'

# A scoped rehearsal leads to the existing readiness, change and service
# receiving duties. Production execution uses its separately governed workflow.
VARIANTS = {
    READINESS: [
        ('zero-trust-migration', 'Enterprise Zero Trust transformation of an existing estate',
         'Business mandate, versioned domain inventory, independent maturity and gap assessment, traceable target architecture, dependency-aware waves and independently measured effectiveness and reversal.'),
    ],
}
PATH_STEPS = {}
MECHANISMS = {}
REQUIREMENTS = {}
EVIDENCE = {}

def _register(workflow, selector, stages):
    for step, role, outputs, record, fields, criterion, identity, predecessor in stages:
        REQUIREMENTS[workflow, step, selector] = (
            record, fields, criterion, [f'{role}:{number}' for number in outputs], role)
        path = 'normal/' + selector if workflow == PRODUCTION else selector
        EVIDENCE[workflow, path, step] = ('handoff_' + record, identity.split(), predecessor)


# Keep the receiving chain and its version-bound verification scope. Domain
# specialists contribute owned work products through the existing role contracts.
# Each step integrates those references for the selected estate and bounded wave.
_register(READINESS, 'zero-trust-migration', [
    (1, 'network-architect', (1,), 'network_baseline',
     'estate_id mandate_ref business_objectives critical_services inventory_version organizational_inventory '
     'domain_applicability assets identities devices workloads resources data_assets observed_flows approved_flows '
     'unresolved_dependencies dependencies owners access_policies segmentation_inputs specialist_inputs '
     'maturity_assessment gap_risks observation_limits verification_scope',
     'Consolidate the versioned enterprise inventory and attributable specialist evidence against the business mandate. '
     'Cover identity, devices, networks, applications and workloads, data, and cross-domain capabilities with owned '
     'applicability decisions. Include on-premises, hybrid and multi-cloud estates, shared infrastructure, '
     'production and non-production stages, suppliers, and management and operational planes where applicable. '
     'Keep observed communications, approved communications with authority, and unresolved dependencies distinct. '
     'Reference the existing network-security-segmentation-assessment outputs (zones, stages, firewall enforcement, '
     'approved, configured and observed flows, and exceptions) and the independent zero-trust-assessment findings '
     'on the same scope. Record domain and capability maturity, gaps, risks and evidence limits before design. '
     'Unresolved critical dependencies or missing approval remain explicit planning constraints.',
     'estate_id verification_scope', None),
    (2, 'security-architect', (1,), 'zero_trust_target',
     'estate_id baseline_ref requirements business_attributes target_architecture requirement_control_traceability '
     'trust_assumptions policy_decisions enforcement_points access_criteria policy_owners proposed_target_flows '
     'specialist_designs target_operating_model transformation_roadmap verification_scope',
     'Integrate the applicable specialist architectures into a resource-oriented enterprise target. Trace business '
     'requirements and SABSA attributes to contextual policy decisions, enforcement mechanisms, accountable owners '
     'and measurable acceptance criteria. Describe visibility, analytics, automation, risk governance and '
     'independent assurance in the target operating model. Retain justified segmentation and defense-in-depth. '
     'Separate proposed target communications from approved and observed communications in the accepted baseline. '
     'Reference the Transformation Manager and enterprise owners’ dependency-aware roadmap, risk priorities and decision route.',
     'estate_id baseline_ref verification_scope', 'baseline_ref'),
    (3, 'network-engineer', (2,), 'transition_candidate',
     'estate_id baseline_ref design_ref waves specialist_candidates pilot_populations observation_or_simulation '
     'enforcement_monitoring acceptance_criteria coexistence exceptions continuity_limits reversal change_scope verification_scope',
     'Supply a dependency-ordered wave candidate with domain engineer contributions and bounded implementation scope. '
     'Specify representative pilots, predeclared allow/deny and continuity criteria, observation or simulation where '
     'appropriate, monitored enforcement, staged legacy coexistence, and named exception owners and expiry. '
     'Protect shared services, production/non-production and management access; define halt thresholds, scoped '
     'rollback and reversal. Candidate preparation and authorized bounded rehearsal confer no production authority.',
     'estate_id baseline_ref verification_scope', 'design_ref'),
    (4, 'security-assurance-and-measurement-architect', (3,), 'transition_observations',
     'estate_id baseline_ref candidate_ref implemented_controls observed_enforcement proven_effectiveness '
     'evidence_gaps residual_risks allowed_paths denied_paths mandatory_dependencies readiness reversal verification_scope',
     'Independently verify the exact candidate and bounded pilot or permitted rehearsal. Assess applicable domain '
     'controls against the predeclared criteria, distinguish implemented controls, observed enforcement and demonstrated '
     'effectiveness, and retain missing or inconclusive evidence and residual risks. Verify permitted and denied '
     'resource access cases, mandatory dependency coverage and measured recovery against the exact verification scope. '
     'A design, simulation or successful pilot alone cannot prove production-wide effectiveness.',
     'estate_id baseline_ref verification_scope', 'candidate_ref'),
    (5, 'service-transition-and-operational-readiness-manager', (1,), 'transition_readiness',
     'estate_id baseline_ref observations_ref continuity_verdict unresolved_items support_owner operating_model_readiness '
     'residual_risk_route next_wave_criteria',
     'Review independent observations and their limits, accountable support, operational runbooks, service continuity '
     'thresholds, unresolved risks and wave exit criteria. Defer activation for blocking gaps or unmet continuity '
     'criteria. Route risk decisions to the named human authority.',
     'estate_id baseline_ref', 'observations_ref'),
    (6, 'change-manager', (1,), 'transition_change_route',
     'estate_id baseline_ref readiness_ref change_record authority_scope window stop_conditions wave_authority_route '
     'rollback_boundary production_verification_plan',
     'Identify each bounded change and exact approval route, window, stop and rollback criteria, and required '
     'post-change independent verification. Production execution requires prior human authority in the separate '
     'governed production-change workflow; this readiness route prepares the change package only.',
     'estate_id baseline_ref', 'readiness_ref'),
    (7, 'it-service-owner', (1,), 'transition_operational_handover',
     'estate_id baseline_ref change_route_ref named_owner monitoring recovery_obligations exceptions residual_risks '
     'operating_model_follow_up continuous_improvement production_evidence_status',
     'Receive the qualified transition package, accountable ownership, monitoring, exception and residual-risk '
     'treatment, recovery responsibilities, and continuous improvement measures. Distinguish readiness from '
     'activation and reference actual authorized change and independent production verification evidence before '
     'claiming implemented operational effectiveness. Preserve outstanding verification and human risk decisions.',
     'estate_id baseline_ref', 'change_route_ref'),
])

VARIANTS[READINESS] += [
    ('zero-trust-greenfield', 'Requirements-led Zero Trust design',
     'Attributable business requirements, applicable domain designs and independent verification of design coverage.'),
    ('zero-trust-assessment', 'Independent Zero Trust enterprise estate assessment',
     'Commissioned domain and capability scope, documented and implemented control distinctions, demonstrated effectiveness, evidence gaps and prioritized measurable remediation.'),
]
PATH_STEPS[READINESS, 'zero-trust-greenfield'] = [1, 2, 3]
PATH_STEPS[READINESS, 'zero-trust-assessment'] = [1, 2, 3]

_register(READINESS, 'zero-trust-greenfield', [
    (1, 'network-architect', (1,), 'zero_trust_requirements',
     'estate_id requirements business_attributes domain_applicability identity_population service_dependencies '
     'resource_classes environment_constraints specialist_inputs measurable_criteria owners',
     'Derive candidate design criteria from accountable service and resource access requirements across applicable '
     'enterprise domains. Reference the specialist inputs, retained defense-in-depth and measurable business attributes.',
     'estate_id', None),
    (2, 'identity-and-access-management-architect', (3,), 'zero_trust_greenfield_design',
     'estate_id requirements_ref trust_assumptions identity_lifecycle policy_decisions enforcement_points '
     'specialist_designs requirement_control_traceability policy_owners verification_plan',
     'Supply the authorization and entitlement model with resource access and failure behavior traced to exact '
     'requirements. Reference the other accountable domain architecture decisions and their test criteria; '
     'establish integration with the enterprise security design.',
     'estate_id', 'requirements_ref'),
    (3, 'security-assurance-and-measurement-architect', (2,), 'zero_trust_design_assessment',
     'estate_id design_ref criteria evidence_coverage domain_coverage unresolved_requirements disposition',
     'Independently assess design evidence for applicable domains against requirements and state limits on actual '
     'control implementation, enforcement and effectiveness assurance.',
     'estate_id', 'design_ref'),
])
_register(READINESS, 'zero-trust-assessment', [
    (1, 'network-architect', (1,), 'zero_trust_assessment_baseline',
     'estate_id commission_ref scope domain_applicability inventory_version intended_controls observed_topology '
     'specialist_inputs access_policies dependencies segmentation_inputs observation_window limitations',
     'Record the commissioned scope, documented target and versioned actual inventory, topology, dependencies and '
     'applicable domain evidence coverage. Reference specialist and segmentation assessment evidence, including '
     'approved and observed communications as separate inputs. Identify unsupported scope and evidence gaps.',
     'estate_id', None),
    (2, 'security-assurance-and-measurement-architect', (3,), 'zero_trust_estate_assessment',
     'estate_id baseline_ref documented_target implemented_controls observed_controls observed_enforcement '
     'proven_effectiveness domain_capability_maturity assessment_method supported_findings evidence_gaps '
     'residual_classic_paths residual_risks exceptions remediation_priorities measurable_acceptance_criteria',
     'Independently assess identity, devices, networks, applications and workloads, data and cross-domain '
     'visibility, analytics, automation, governance, risk and assurance capabilities. Distinguish intended design, '
     'implemented controls, observed enforcement, demonstrated effectiveness and missing or inconclusive evidence. '
     'Record maturity for each applicable domain and capability against stated criteria and evidence, with '
     'justified exclusions and no unexplained aggregate score. Link each finding, residual risk and priority '
     'to source evidence, an accountable remediation owner and measurable acceptance criteria.',
     'estate_id', 'baseline_ref'),
    (3, 'it-service-owner', (1,), 'zero_trust_assessment_disposition',
     'estate_id assessment_ref accountable_owner remediation_commitments risk_route follow_up '
     'measurable_acceptance_criteria transformation_inputs',
     'Receive independent findings, assign owned remediation and measurable reassessment, and route residual risks '
     'to the named human decision authority. Supply the reviewed assessment and gap evidence to transformation '
     'planning without implying approval of a target design or implementation.',
     'estate_id', 'assessment_ref'),
])

VARIANTS[READINESS].append(
    ('terraform-readiness', 'Terraform implementation and promotion readiness',
     'Versioned configuration, state topology, reviewed immutable plan and bounded recovery evidence.'))
PATH_STEPS[READINESS, 'terraform-readiness'] = [1, 2, 3]
_register(READINESS, 'terraform-readiness', [
    (1, 'cloud-architect', (1,), 'infrastructure_target',
     'target_id environment state_owner requirements constraints recovery_criteria',
     'Bind the IaC request to the intended environment, state owner and measurable recovery criteria.',
     'target_id environment', None),
    (2, 'infrastructure-as-code-engineer', (3,), 'immutable_iac_plan',
     'target_id environment target_ref source_revision tool_version lockfile_digest state_identity plan_digest validated_plan drift_checks sensitive_data_handling',
     'Submit the reviewed plan digest, validated state boundary and applicable provider and tool versions.',
     'target_id environment', 'target_ref'),
    (3, 'service-transition-and-operational-readiness-manager', (1,), 'iac_plan_readiness',
     'target_id environment plan_ref plan_digest recovery_observation monitoring change_authority',
     'Review exact plan and recovery evidence and identify required production authority.',
     'target_id environment plan_digest', 'plan_ref'),
])

PROVIDERS = {
    'aws': ('AWS', 'organization, organizational unit, account and Region'),
    'azure': ('Microsoft Azure', 'tenant, management group, subscription and region'),
    'google-cloud': ('Google Cloud', 'organization, folder, project and location'),
}

for provider, (name, hierarchy) in PROVIDERS.items():
    for intent, description in (
        ('greenfield', 'requirements and placement constraints'),
        ('migration', 'on-premises inventory, dependency observations and migration constraints'),
        ('assessment', 'independent commission, exact current inventory and evidence coverage'),
    ):
        variant = f'{provider}-{intent}'
        VARIANTS[READINESS].append((variant, f'{name} infrastructure {intent}',
            f'Validate the {hierarchy} against {description} and record independent receiving evidence.'))
        PATH_STEPS[READINESS, variant] = [1, 2, 3] if intent == 'assessment' else [1, 2, 3, 4]
        scope = 'provider target_id environment'
        stages = [
            (1, 'cloud-architect', (1,), 'cloud_scope',
             scope + ' hierarchy region applicability_ref requirements accountable_owners',
             f'Pin the exact {hierarchy}. Establish {description}, service eligibility and placement.',
             scope, None),
        ]
        if intent == 'assessment':
            stages += [
                (2, 'security-assurance-and-measurement-architect', (3,), 'cloud_estate_assessment',
                 scope + ' scope_ref observed_controls supported_findings evidence_gaps remediation_priorities',
                 'Independently assess identity, connectivity, policy, logging, data residency, recovery and operational evidence.',
                 scope, 'scope_ref'),
                (3, 'it-service-owner', (1,), 'cloud_assessment_disposition',
                 scope + ' assessment_ref remediation_owners risk_route monitoring follow_up',
                 'Receive independent findings and assign disposition and follow-up.',
                 scope, 'assessment_ref'),
            ]
        else:
            stages += [
                (2, 'cloud-architect', (1,), 'cloud_landing_zone',
                 scope + ' scope_ref hierarchy identity connectivity policy logging residency recovery operating_model',
                 'Trace landing-zone decisions to placement, service requirements and accountable operations.',
                 scope, 'scope_ref'),
                (3, 'cloud-engineer', (1,), 'cloud_candidate',
                 scope + ' design_ref implementation_digest validation recovery limits',
                 ('Record staged migration waves, dependency continuity and reversal evidence.'
                  if intent == 'migration' else 'Record declarative build, validation, recovery and operating constraints.'),
                 scope, 'design_ref'),
                (4, 'service-transition-and-operational-readiness-manager', (1,), 'cloud_readiness',
                 scope + ' candidate_ref implementation_digest independent_verdict observed_controls evidence_limits support_owner change_route',
                 'Independently verify readiness for the exact target and candidate. Locate blocking gaps and change authority.',
                 scope + ' implementation_digest', 'candidate_ref'),
            ]
        _register(READINESS, variant, stages)

DELIVERY = {
    'aws': ('CodePipeline and CodeBuild', 'Amazon ECS rolling deployment',
            ('codecommit', 'codeconnections'), 'ecr', 'ecs-rolling'),
    'azure': ('Azure DevOps Services and Azure Pipelines', 'Azure Container Apps revisions',
              ('azure-repos',), 'acr', 'container-apps-revisions'),
    'google-cloud': ('Cloud Build and Cloud Deploy', 'Cloud Run revision rollout',
                     ('secure-source-manager', 'cloud-build-connection', 'cloud-source-repositories'),
                     'artifact-registry', 'cloud-run'),
}
MECHANISMS[PRODUCTION, 'normal'] = [
    'application', 'infrastructure-as-code', 'configuration', 'abap-cloud', *DELIVERY,
]

for provider, (pipeline, deployment, _, _, _) in DELIVERY.items():
    target = 'provider target_id environment'
    promotion = target + ' artifact_digest'
    _register(PRODUCTION, provider, [
        (1, 'devops-engineer', (1,), 'delivery_source',
         target + ' repository integration source_revision region applicability_ref backlog_and_test_management',
         f'Identify the exact repository and source revision used by {pipeline}. Record applicable auxiliary management tools.',
         target + ' source_revision', None),
        (2, 'ci-cd-platform-engineer', (4,), 'delivery_build',
         promotion + ' source_ref source_revision build_run pipeline_digest artifact_store provenance test_results credential_scope',
         'Build and test the exact source, attest immutable output and scope short-lived build credentials.',
         promotion + ' source_revision', 'source_ref'),
        (3, 'test-analyst', (4,), 'delivery_test',
         promotion + ' build_ref independent_verdict quality_evidence limitations',
         'Independently assess the exact artifact, tests and unresolved findings.',
         promotion, 'build_ref'),
        (4, 'release-engineer', (2,), 'delivery_promotion',
         promotion + ' test_ref release_id deployment_action region applicability_ref deployment_identity rollback_target monitoring_criteria',
         f'Prepare a promotion of the immutable artifact to {deployment} with bounded deployment identity and recovery target.',
         promotion + ' release_id rollback_target', 'test_ref'),
        (5, 'change-manager', (1,), 'delivery_authority',
         promotion + ' promotion_ref release_id rollback_target change_record approval_scope change_window expiry stop_conditions',
         'Require the exact existing human authority for this artifact, environment and reviewed promotion before effect.',
         promotion + ' release_id rollback_target', 'promotion_ref'),
        (6, 'gitops-and-continuous-delivery-engineer', (4,), 'delivery_rollout',
         promotion + ' approval_ref release_id rollback_target deployment_run deployment_identity rollout_observations rollback_record',
         f'Capture {deployment} rollout and actual reversal disposition against the authorized promotion.',
         promotion + ' release_id rollback_target', 'approval_ref'),
        (7, 'site-reliability-engineer', (1,), 'delivery_health',
         promotion + ' rollout_ref release_id rollback_target independent_verdict monitoring_observations recovery_observations limitations',
         'Independently assess the exact rollout, service objectives, recovery and any evidence gaps.',
         promotion + ' release_id rollback_target', 'rollout_ref'),
        (8, 'configuration-manager', (3,), 'delivery_reconciliation',
         promotion + ' health_ref release_id observed_revision updated_baseline exceptions operational_owner',
         'Reconcile observed configuration to the effective revision and hand over ownership.',
         promotion + ' release_id', 'health_ref'),
    ])
