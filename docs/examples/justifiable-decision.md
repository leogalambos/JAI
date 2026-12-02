# Make a consequential decision with traceability


ACME Utilities must choose how to replace an ageing field-service
application. Alice is the business sponsor, Bob owns operations and John
Doe coordinates the decision. This illustrative fiction supplies a
familiar investment and service-risk problem, not a real recommendation
or accepted risk.

The objective is a decision whose reasoning and evidence can be
inspected. The six JAI execution layers transform intent through
meaning, policy, design, realisation and evidence. External L0 human
authority remains outside those layers.

## Prepare the project

Create a new `acme-justifiable-decision/` directory with `inputs/`,
`working/` and `output/` beneath it. Keep received source files in
`inputs/` and proposed work separate from material ready for handoff.

Collect the business problem, decision remit, current service
description, constraints, candidate options, cost assumptions and
available operational evidence. Include who can authorise expenditure
and who can accept service risk; those may be different people.

Use names such as `inputs/intent.md`, `inputs/authority.md`,
`inputs/options.md` and `inputs/evidence-register.csv`. Keep source dates,
versions and owners in `inputs/source-register.md`. Write unknowns
explicitly. An absence of failure reports does not establish
reliability, and a reference document does not prove ACME's readiness.

Complete the [installation](../getting-started/install.md), then start
Claude Code or Codex in `acme-justifiable-decision/`. Confirm the
installed JAI commands or skills are available. All paths below are
relative to that project directory; do not run the example against the
JAI library itself.

## Run this scenario in the provider CLI

Use the govern workflow directly because this is a consequential
decision. Do not start with a stack of unrelated role prompts and later
claim that their outputs form a verified traceability chain.

Enter these instructions in the provider conversation, not a shell. The
Claude slash command and Codex skill request the same work. They are
workflow entry points, not a claim that routing or artefact creation is
universally automatic. Inspect the actual output locations and use those
paths if the workflow reports a different location from `working/`.

### 1. Clarify the starting point

=== "Claude Code"

    ```text
    /analyse inputs/ for the field-service replacement. Describe the decision boundary, stakeholders, evidence gaps and competing objectives.
    ```

=== "Codex CLI"

    ```text
    $workflow-analyse inputs/ for the field-service replacement. Describe the decision boundary, stakeholders, evidence gaps and competing objectives.
    ```

Inspect whether the summary expresses a decision rather than an already
selected product. If the sponsor's preferred option is a constraint,
record who established it and why. Keep that distinct from a comparative
conclusion.

### 2. Assess governance and draft the decision

=== "Claude Code"

    ```text
    /govern inputs/ — assess decision ownership and governing conditions for replacing field service. Identify the evidence and decision rights needed for a separate decision brief.
    ```

=== "Codex CLI"

    ```text
    $workflow-govern inputs/ — assess decision ownership and governing conditions for replacing field service. Identify the evidence and decision rights needed for a separate decision brief.
    ```

Use the governance assessment in a separate decision brief in `working/`.
Compare alternatives against the outage requirement and other constraints,
including supporting evidence and any conflict that requires an owner decision.

### 3. Inspect justifiability independently

Use `/review` or `$workflow-review` with the exact proposal, evidence register
and agreed criteria. Ask which conclusions are supported and which gaps block
a decision. For an existing historical Layered engagement, use `/fabric-report`
or `$workflow-fabric-report` with the exact engagement and scope. The historical
report reads an existing record and independently explains its evidence and
permissions.

### 4. Handle the escalation

=== "Claude Code"

    ```text
    /govern inputs/ — revisit the outage constraint against the current proposal. Identify who can resolve the conflict and which evidence supports the available options.
    ```

=== "Codex CLI"

    ```text
    $workflow-govern inputs/ — revisit the outage constraint against the current proposal. Identify who can resolve the conflict and which evidence supports the available options.
    ```

The illustrative reply from Alice is: "Keep the outage requirement;
compare a phased transition and an interim operating procedure before a
decision." That reply directs further work. Record any later formal decision through the
project’s actual authority process.

### 5. Prepare the decision for its audience

Publication requires an approved, stable semantic snapshot and a
registered publication profile. Use the actual approved snapshot returned
by the workflow, then follow its manifest and rendering steps. If those
prerequisites are absent, stop before rendering. Approval for publication
does not itself approve the business, deployment or risk decision.

=== "Claude Code"

    ```text
    /publish Prepare a publication from the reviewed semantic decision artefact in working/ for output/. Preserve source references, alternatives, uncertainty and actual authority state.
    ```

=== "Codex CLI"

    ```text
    $workflow-publish Prepare a publication from the reviewed semantic decision artefact in working/ for output/. Preserve source references, alternatives, uncertainty and actual authority state.
    ```

If new cost or service evidence changes the recommendation, return to
the affected engagement work and independent review. Do not patch only
the executive summary. Inspect the publication against its semantic
source, especially qualifications omitted by a shorter presentation.

## Finish and hand off

The handoff contains the decision package, evidence and assumption
register, independent review findings, unresolved conflicts and genuine
authority record where available. A pending decision is an honest
outcome. Neither an AI review nor a polished publication substitutes for
the accountable human decision.

For the wider role chain, required handoffs and blocking decisions, see
the [workflow catalogue](../reference/workflows.md). For handling an
actual authority request, follow [human
authority](../operations/human-authority.md).
