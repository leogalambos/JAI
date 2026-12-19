# Product specialization profiles

Use the [specialization table](roles.md#product-specializations) to find a role
by name, slug or professional base. Each specialist inherits the professional
base's inputs, outputs, tool tier and review gates. Its method and product
knowledge specifies the additional practices and evidence applicable to a
bounded assignment. Confirm product and support facts against the linked primary
sources for the actual deployment.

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

{{ JAI_SPECIALIZATION_PROFILES }}
