# Enterprise workflows

The enterprise library contains **{{ JAI_WORKFLOW_COVERAGE }}** with **{{ JAI_WORKFLOW_PATH_COVERAGE }}**. A workflow connects
roles, stages, gates and outcomes. Use this chooser after selecting your
assurance arrangement in [Learn with worked cases](../examples/how-to-use-JAI/index.md).
The `/commercial` extension adds supplier-side coordination; it is distinct
from these enterprise chains and their buyer-side sourcing processes.

## Choose by the outcome you need

Use this short chooser to find a starting case. For the full list of chains, their
stage inventories and registered outcomes, use the generated
[workflow reference](../reference/workflows.md). Each chain retains its
detailed page with role hand-offs, gates and an operating prompt.

| Your task | Start here |
| --- | --- |
| Deliver a new product, data product or AI system | [Commented task walkthroughs](../examples/index.md), then the matching delivery chain in the workflow reference. |
| Assess or improve an inherited system | [Inherited codebase walkthrough](../examples/inherited-codebase.md) and [executed demonstration](../demonstrations/codebase-takeover/index.md). |
| Transform an existing enterprise toward Zero Trust, design a new estate or assess existing controls | [Zero Trust readiness paths](../workflow-library/design-to-operational-readiness.md#zero-trust-and-cloud-readiness). Choose migration, greenfield or independent assessment according to the starting evidence. |
| Prepare Terraform or assess or migrate AWS, Azure or Google Cloud infrastructure | [Terraform and cloud readiness paths](../workflow-library/design-to-operational-readiness.md#zero-trust-and-cloud-readiness). Provide the exact target and intended use. |
| Promote an artifact through AWS, Azure or Google Cloud CI/CD | [Cloud delivery paths](../workflow-library/production-change.md#cloud-delivery-paths). Supply the reviewed artifact digest, deployment target and approval evidence. |
| Deliver and validate a mobile app | [Idea to production](../workflow-library/idea-to-production.md#context-and-mechanism-applicability), path `mobile-delivery`. |
| Release an ABAP Cloud extension | [Production change](../workflow-library/production-change.md#context-and-mechanism-applicability), path `normal/abap-cloud`. |
| Introduce DAST into an existing pipeline, qualify it, assess release evidence or review drift | [DAST control assurance](../workflow-library/dast-control-assurance.md). Supply the exact application scope and the evidence for the selected path. |
| Examine a bounded technical security claim | [Technical security evidence assessment](../workflow-library/technical-security-evidence-assessment.md). Identify the subject, applicable criterion and supplied evidence. |
| Assess security zones, stage separation and effective firewall policy | [Network security segmentation assessment](../workflow-library/network-security-segmentation-assessment.md). Provide the approved zoning and communication policy, enforcement inventory and supplied configuration evidence. |
| Assess the cybersecurity of a financial crime or fraud monitoring platform | [Fraud monitoring platform security assessment](../workflow-library/fraud-monitoring-platform-security-assessment.md). Provide the deployment, transaction interfaces, privileged decision logic and resilience evidence. |
| Restore service, remove a vulnerability or validate recovery | Select incident, vulnerability or resilience work from [commented task walkthroughs](../examples/index.md); retain its evidence and emergency boundaries. |
| Prepare a supplier proposal or select a supplier | [Proposal](../examples/proposal.md) for supplier-side work; the workflow reference's sourcing and supplier chains for buyer-side work. |
| Govern architecture, access, change or release | Choose the corresponding chain in the [workflow reference](../reference/workflows.md). |
| Publish an approved semantic artefact | [Enterprise publication](../examples/enterprise-publication.md). |
| The task spans several outcomes or remains unclear | Ask experimental `/hint` or `$workflow-hint`; inspect its sources and assumptions before proceeding. |

Choose the assurance method separately through
[Methodical workflows](methodical-workflows.md). A workflow title describes
the intended outcome; it is not a claim that approval or execution occurred.

## Operator interaction versus workflow execution

**You:** describe the needed outcome, name the workflow if known, provide the repository or source material, state the accountable decision owner and ask for the current gate. This is a request **inside Claude or Codex CLI**, not a terminal command. For example, in either provider:

```text
Use the migration-and-cutover workflow for our ERP replacement. First identify the current stage, mandatory inputs, unresolved dependencies, evidence gaps, acceptance owner and go/no-go decision. Do not change production or approve a waiver without explicit authority.
```

**The provider agent:** uses the workflow and role registries to plan stages, allocate role-specific work, call permitted tools, preserve evidence and present gate outcomes. A workflow definition is a **governed method**, not proof that downstream tools, approvals or integrations have run. For work that requires a recorded architecture engagement, ask for governed SABSA explicitly.

**Human accountable roles:** supply evidence and decide on approval, risk acceptance, production change, legal obligations and other reserved business actions. Provider instructions and workflow metadata cannot substitute for those decisions.

Use the grouped **Workflow library** in the navigation to open the detailed chain pages. The pages specify **what the agent should coordinate** and **which human role remains accountable**. [Source to contract to service](../workflow-library/source-to-contract-to-service.md) and [Supplier onboarding](../workflow-library/supplier-onboarding.md) describe buyer-side obligations. Use [Commercial delivery](../capabilities/commercial-delivery.md) when you are the supplier preparing and delivering a proposal.

## How to use workflows

Ask explicitly for the workflow you want, or describe the situation so the system can select one.

### Example

> Use the `migration-and-cutover` workflow for our programme. Show the next gate, the accountable role, mandatory inputs, missing evidence and the artefacts required before cutover approval.

For an existing enterprise, ask for the `zero-trust-migration` path in
`design-to-operational-readiness`. Provide the mandate, versioned inventory,
current policy, observed dependencies, service-criticality and continuity
requirements across identity, devices, networks, applications and workloads,
and data. Request the receiving role, maturity and gap evidence, target policy
traceability, dependency-aware waves and acceptance and reversal criteria.
Use the independent `zero-trust-assessment` path for the assessment commission.
Follow the [worked enterprise case](../examples/how-to-use-JAI/enterprise-zero-trust-transformation.md).

## Run specialist assessments in your JAI setup

Both security assessment specializations are development capabilities in the
current source. Use the same registered workflow, scope, criterion revisions,
and evidence and receiving duties in each deployment. An actual assessment
requires authorized access to its evidence and independent review of its
conclusions. The local deterministic helpers are available where the matching
Python runtime, schemas, method manifest and `jsonschema` dependency are
installed in an approved environment.

| Setup | What the assessment can do | Evidence processing and closure |
| --- | --- | --- |
| [JAI Lite Complete](../getting-started/chatgpt-lite.md) | Discover either specialist workflow, draft an assessment plan, interpret approved structured findings and prepare recommendations using the full advisory library. | Provide a previously prepared, permitted projection or reviewed observations in chat. The assessment needs a separate local operator for deterministic normalization and validation, and external independent review and human disposition. |
| [JAI Lite Modular](../getting-started/jai-lite-modular.md) | Select the **Network segmentation and fraud monitoring platform security assessments** module (`jai-lite-modular-technical-security-assessments`). It contains both workflows and their required existing roles. | Same advisory scope as Complete. Use a matching current source export or matching released package when available. Import and activation depend on the host. |
| [Native JAI for Codex or Claude Code](../getting-started/install.md) | Coordinate stages with local workspace evidence, run the supplied offline Python components in an authorized execution context, and retain source-linked results. | The operator controls local custody and decides which finding projections may enter model context. Follow native supported review and human authority mechanisms. A provider model still receives the permitted model inputs. |
| [Persistent Workflow Management](../operations/persistent-workflow-management.md) | Create a saved draft using the exact workflow ID, preserve permitted findings and draft revisions, and resume the assessment in another session. | The listener checks draft bytes and catalogue basis. Arrange technical processing locally and submit only authorized structured results. Independent review and reserved lifecycle decisions use the applicable native mechanisms. |
| [Governed Workflow Execution](../getting-started/install.md#jai-governed-workflow-execution) | In an independently admitted managed deployment, request a supported scoped specialist handoff with the named producer, reviewed material and exact accepting duty. | Admission, role and tool scope, evidence custody and current authority govern each actual operation. Have the authorized local operator run the offline helpers and disclose only selected structured evidence. A governed workflow definition alone does not establish analyzer access or qualification of live specialist execution. |

The local helpers examine supplied evidence. They grant no access to a bank,
firewall or fraud platform and make no administrative changes. Determine the
allowed evidence location and classification before processing. Use the actual
local procedure in the [network method](../reference/network-segmentation-methods.md)
or [fraud method](../reference/fraud-monitoring-assessment-method.md).

### When you cannot run a local script

Ask the evidence custodian or authorized specialist to prepare a structured
finding projection with the local method, or provide an independently reviewed
normalized observation. Supply only the material authorized for the receiving
session. Keep the original export, actual network or transaction identifiers,
raw source bindings and sensitive data in the approved custody location.
An observation must retain the scoped criterion, method, subject revision,
status, limitations and a permitted attributable evidence reference. A typed
observation is assessed against its evidence conditions; it cannot substitute
for unperformed technical analysis. Ask JAI to distinguish supported outcomes,
missing evidence and recommendations for the responsible owner. The
[network synthetic exercise](../examples/how-to-use-JAI/network-segmentation-assessment.md)
and [fraud synthetic exercise](../examples/how-to-use-JAI/fraud-monitoring-platform-assessment.md)
show examples of those handoffs.

## Why workflows are better than ad-hoc prompts

A role tells the system **who** is relevant. A workflow tells it **how** the work should move and **where** the governance gates are.

## Product scope and versioned outputs

In `idea-to-production`, select `mobile-delivery` for a reviewed mobile build.
Stage 14 hands build and test automation evidence to the Test Analyst at
stage 8 for an independent verdict. Supply the immutable build identity, SDK
and device scope and observed test results.

In `production-change`, select `normal/abap-cloud` for a planned ABAP Cloud
extension release. Stage 9 carries the exact release candidate, tenant,
product release and transport evidence from stage 4 into change approval at
stage 5.

An enrolled compatibility profile can require a set of output contracts for
one producer selection. The author returns separately identified outputs in the
same native result. The receiving control checks each output and its review,
verifies the common assignment and governing subject, and binds the full set
to one independent receiving decision. Profile enrollment and declared product
scope govern applicability. See [Roles and disciplines](roles.md#professional-bases-and-specializations).
