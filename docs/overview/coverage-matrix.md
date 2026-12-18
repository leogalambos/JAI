# Catalogue and runtime coverage

Use this reference to check what the universal JAI distribution includes.
JAI {{ JAI_VERSION }} packages **{{ JAI_PACKAGED_ROLE_COVERAGE }}**,
**{{ JAI_WORKFLOW_COVERAGE }}** and **{{ JAI_ARTIFACT_COUNT }} typed artefact classes**.
For help choosing between JAI Lite, local installation and read-only access,
see [Choose your JAI setup](../getting-started/deployment-options.md).

## Discipline coverage

{{ JAI_DISCIPLINE_COVERAGE }}

These figures describe the complete source catalogue of
**{{ JAI_ROLE_COVERAGE }}**, including **{{ JAI_SPECIALIZATION_COVERAGE }}**.
Use the [role catalogue](../reference/roles.md) to find a specialist by
discipline. Historical release counts are recorded with their releases.

## Workflow coverage

The [workflow catalogue](../reference/workflows.md) covers
**{{ JAI_WORKFLOW_PATH_COVERAGE }}** and **{{ JAI_WORKFLOW_HANDOFF_COVERAGE }}**.
Each workflow describes when it applies, its intended outcome, the
responsible roles, and the handoffs and conditions for progressing. Use
[Choose how to work](../using/usage-modes.md) to select a workflow for a task.

## Runtime and assurance coverage { #runtimeassurance-coverage }

| Area | Scope in the universal distribution |
| --- | --- |
| Local integrations | JAI integrates with Codex and Claude Code. See the [compatibility reference](../reference/compatibility.md) for provider and installation boundaries. |
| Governed security architecture | The content projection covers all six perspectives and 36 cells of Sherwood Applied Business Security Architecture (SABSA). The workflow records independent reviews and handoffs, and a human makes reserved approval decisions. [SABSA delivery profile](../reference/sabsa-delivery-profile.md) · [Human authority](../operations/human-authority.md). |
| Records and output formats | Native tools write Artifact Contract v3 records. The package includes {{ JAI_SCHEMA_COUNT }} registered schemas. [Output contract catalogue](../reference/output-contracts/index.md). |
| Enterprise architecture repository | JAI supports a scoped enterprise architecture projection using the Open Exchange format. [Architecture repository walkthrough](../examples/architecture-repository.md). |
| Publication | The v4 publication projection manifest records the Document Content Specification, rendering evidence and visual checks. [Publication and visual quality assurance](../capabilities/artifacts-publication.md). |
| Release preparation | Release checks cover package identity and archive integrity. Offline behaviour checks use maintained examples and evaluation criteria. See [Validation and release controls](../operations/validation.md) for the applicable boundaries. |

## Publication coverage

Publication profiles cover executive briefings, architecture and solution
design, risk and assurance, implementation, migration, operational handover,
roadmaps, benefits reviews and audit evidence. Start with
[Working with deliverables](../using/deliverables.md) to select an output
and see which checks apply.
