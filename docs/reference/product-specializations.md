# Product specialization profiles

Use the [specialization table](roles.md#product-specializations) to find a role
by name, slug or professional base. Each specialist inherits the professional
base's inputs, outputs, tool tier and review gates. Its method and product
knowledge specifies the additional practices and evidence applicable to a
bounded assignment. Confirm product and support facts against the linked primary
sources for the actual deployment.

## Enterprise Zero Trust transformation

The existing Zero Trust resource-access method is available as task-scoped
knowledge on eleven professional roles. Select the corresponding role's
reference for `zero-trust-migration`, `zero-trust-greenfield` or
`zero-trust-assessment`. Use their inherited artifact contracts and professional
scope, including independent verification and human approval duties.

| Professional role | Zero Trust contribution |
| --- | --- |
| [Security Architect](output-contracts/role-security-architect.md) | Enterprise reference architecture, business-attribute and control traceability, policy/enforcement map and residual risks |
| [IAM Architect](output-contracts/role-identity-and-access-management-architect.md) | Human, privileged, non-human and workload identities, entitlement lifecycle, contextual authentication and authorization |
| [Network Architect](output-contracts/role-network-architect.md) and [Network Engineer](output-contracts/role-network-engineer.md) | Approved and observed dependency baseline, existing segmentation and stage isolation, target network enforcement and bounded transition candidates |
| [Cloud Architect](output-contracts/role-cloud-architect.md) and [Cloud Security Engineer](output-contracts/role-cloud-security-engineer.md) | Hybrid and multi-cloud workload identity, resource authorization, architecture and implementation evidence |
| [Application Architect](output-contracts/role-application-architect.md) | Application and service dependencies, legacy integration limits, workload-to-workload authentication and authorization |
| [Security Engineer](output-contracts/role-security-engineer.md) | Device inventory and posture, managed and unmanaged access, endpoint protection and telemetry evidence |
| [Data Architect](output-contracts/role-data-architect.md) | Data classification and lineage, resource access and retention enforcement, data-owner and governance handoffs |
| [Transformation Manager](output-contracts/role-transformation-manager.md) | Dependency-aware waves, adoption, target operating model, owned exceptions and operational handoff |
| [Security Assurance and Measurement Architect](output-contracts/role-security-assurance-and-measurement-architect.md) | Independently assess current maturity, actual observed enforcement and effectiveness against measurable criteria |

Use the [Zero Trust readiness paths](../workflow-library/design-to-operational-readiness.md#zero-trust-and-cloud-readiness)
and [enterprise worked case](../examples/how-to-use-JAI/enterprise-zero-trust-transformation.md)
for the common method and specialist handoffs. The existing Microsoft Entra
identity architecture, implementation and assurance specializations below
cover bounded identity-related work. Other products and controls may contribute
specific architectural capabilities according to actual requirements, supported
features and deployment evidence. An enterprise architecture combines these
capabilities with governance, ongoing operations and independent assurance.

## Enterprise application security

Select the method specialist according to the control and deliverable needed.
Product profiles are optional knowledge for the applicable specialist. Select
them using the actual product scope and the corresponding reference; verify
the deployed release, edition, configuration and integration before applying
the guidance.

In native role context selection, use the product scope `sonarqube`,
`webinspect` or `jfrog-xray` respectively. In Lite, open the relevant workflow's
applicable assessment references and choose the matching product profile.
Lite provides the method and product evidence guidance and routes engineering
execution to the authorized operator.

| Assignment | Method specialist | Product profile | Workflow |
| --- | --- | --- | --- |
| Establish source analysis coverage and pipeline security controls | [Static application security testing](#static-application-security-testing-specialist) | SonarQube | [Application security control assurance](../workflow-library/application-security-control-assurance.md) |
| Establish authorized running-application scan coverage and validity | [Dynamic application security testing](#dynamic-application-security-testing-specialist) | OpenText WebInspect | [DAST control assurance](../workflow-library/dast-control-assurance.md) |
| Establish component, licence and vulnerability analysis tied to delivered artifacts | [Software composition analysis](#software-composition-analysis-specialist) | JFrog Xray | [Application security control assurance](../workflow-library/application-security-control-assurance.md) |

The Application Security Engineer owns the engineering deliverables. The
security architect defines the control requirements, the CI/CD platform
engineer integrates the approved controls, and an independent reviewer assesses
the exact implementation and evidence. A named human retains change, testing,
exception and residual-risk authority. For a governed handoff, use the exact
registered role binding or an eligible reviewed compatibility enrollment.
Route confirmed findings through [vulnerability to remediation](../workflow-library/vulnerability-to-remediation.md).

For example, a payment application team may adopt source analysis of its Java
and TypeScript repositories, authenticated scanning of an isolated test
environment, and component analysis of the immutable image approved for
deployment. Maintain a distinct coverage baseline for each method and reconcile
each result to the corresponding source revision, target deployment or artifact
digest. Review the three controls against their agreed acceptance criteria
before the accountable owner authorizes promotion. Uncovered repositories,
unvisited routes and unsupported artifact formats each require a recorded
disposition with an owner.

## Enterprise ITSM and configuration management

Use the [ITSM platform and configuration assurance workflow](../workflow-library/itsm-platform-and-configuration-assurance.md)
for enterprise platform assessment, migration planning, configuration-data
quality, integration design and periodic assurance. Select the professional
specialization according to the work product.

| Specialization | Required assignment inputs | Expected professional outputs |
| --- | --- | --- |
| [ITSM Platform Specialist](#itsm-platform-specialist) | Process requirements and owners, service catalogue, platform version and entitlement, control requirements, authorized scope | Platform assessment and requirements mapping, platform design and configuration baseline, migration and cutover recommendations, readiness criteria and platform service documentation |
| [CMDB and Service Mapping Specialist](#cmdb-and-service-mapping-specialist) | CI and asset inventories, discovery and change records, service definitions, identity and source rules | Configuration management model, CMDB quality assessment, dependency and ownership model, data quality improvement plan |
| [ITSM Integration and Automation Specialist](#itsm-integration-and-automation-specialist) | System and supplier landscape, interface and process contracts, authoritative sources, security and recovery requirements | Integration reference architecture, interface inventory, contract and process automation design, qualification and recovery plan |

The specialists inherit Platform Engineer, Configuration Manager and
Integration Architect respectively. The Platform Engineer may implement within
authorized scope. Configuration Manager owns configuration-data governance
and supplies primary accuracy evidence. Integration Architect defines
interfaces and routes execution to authorized implementers. Process owners
set process policy, service owners own service outcomes and commitments,
and named human authorities approve changes, exceptions and retained risk.
An independent reviewer assesses the actual evidence.

Select the product scope `servicenow`, `jira-service-management` or
`bmc-helix-itsm` in native role context selection. Lite exposes the
corresponding advisory references through the workflow. Confirm release,
edition, deployment, licensing and actual configuration against official
documentation and the organization's entitlement. Product-profile
applicability is conditional on that verification. Jira Service Management
Cloud has documented product mechanisms and plan distinctions. The ServiceNow
and BMC Helix ITSM profiles currently provide evidence-discovery guidance
because article-level vendor documentation could not be retrieved. Their
version-specific implementation and entitlement guidance requires further
verification; Jira Service Management Data Center also requires separate
version-specific qualification. The specialist role
retains its inherited professional contracts. A governed receiving endpoint
uses its exact registered binding or a separately reviewed compatibility
enrollment.

Reuse [incident to problem](../workflow-library/incident-to-problem.md),
[new service onboarding](../workflow-library/new-service-onboarding.md),
[production change](../workflow-library/production-change.md),
[service retirement and decommission](../workflow-library/service-retirement-and-decommission.md),
[enterprise release orchestration](../workflow-library/enterprise-release-orchestration.md)
and [SIAM multi-supplier integration](../workflow-library/siam-multi-supplier.md)
for their established operational gates and handoffs.

### Synthetic enterprise assessment

A fictional retailer operates Online Orders and Store Inventory. Both share
an identity service and a monitoring platform. The approved service catalogue
names two business owners, but discovery exports identify 120 infrastructure
CIs with missing owner fields on 18 records and six duplicate candidates.
Monitoring has observed traffic from Store Inventory to an order-routing
component, while the approved service model records only Online Orders as
dependent on that component.

The CMDB specialist records 102/120 owner-field completeness (85%) and
6/120 duplicate candidates (5%). These measures concern the supplied
population; discovery coverage over the whole estate is unknown. The observed
traffic is retained with source, timestamps and confidence as an inferred
dependency pending confirmation. The formally maintained service relationship
remains attributable to its approved baseline. Both owners must resolve the
difference before using the inferred dependency as authoritative change-impact
evidence.

The platform specialist maps incident routing, catalogue request fulfilment,
change approval, SLA reporting and audit retention to versioned requirements.
The integration specialist designs a monitoring-to-incident interface that
correlates events to a stable incident key, suppresses duplicate deliveries,
preserves source event identity and reconciles failures. Status updates
return to monitoring only where a documented owner-approved transition
requires them. A replay test exercises acknowledgement loss and verifies
a single business effect; a loop test checks that the returned status cannot
recreate the incident. Unmapped CI alerts are routed to triage, with their
service impact marked unknown.

Acceptance evidence includes the scoped CI population, corrections and
owner-confirmed relationships, observed-versus-expected qualification results,
access and audit checks, cutover rehearsal and a supported operational
handoff. The improvement roadmap prioritizes ambiguous identities and
unowned dependencies before automated impact routing, then measures
freshness, unresolved alerts and recovery performance. An independent
reviewer records evidence gaps and findings. The named change authority
decides whether implementation may proceed under the existing change
workflow. The example uses synthetic evidence and grants no operational
authority.

{{ JAI_SPECIALIZATION_PROFILES }}
