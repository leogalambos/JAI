# Interaction patterns


AI IT House exposes several working modes because not every task needs the same assurance intensity.

Start with [Choosing and running a methodical workflow](methodical-workflows.md).
The [worked security, Android and proposal cases](../examples/how-to-use-JAI/index.md#2-work-through-a-complete-case)
show how to prepare inputs, read findings and identify decisions reserved for the human.

## First: choose the interface, not a Python script

**Operator in Claude Code:** type a native command such as `/sabsa <action>`, `/review <target>` or ask in natural language. **Operator in Codex CLI:** invoke the corresponding skill, for example `$workflow-sabsa <action>`, `$workflow-review <target>`, or ask in natural language and explicitly request the workflow. The `$workflow-*` prefix is a Codex skill name, **not** a shell variable or Python program. In either provider, work from the relevant project directory and provide the files, constraints and decision owner.

| Responsibility | What you do in the provider conversation | What is carried out behind the scenes |
| --- | --- | --- |
| Start | State purpose, intended outcome, scope, constraints and acceptance conditions and name the workflow you want to use. | Provider command/skill invokes the orchestrator, routes specialist agents and uses approved runtime tools. |
| Observe | Ask for current status, blocked gates, findings and required evidence; examine actual artefacts. | Agent obtains tool results, performs allowed checks and records contract, review and evidence references. |
| Decide | Clarify intent and make real organisational decisions; do not approve an exception by accepting a plausible narrative. | Fabric/approval controls distinguish proposed decisions from authorised ones; both providers require an external signed exact-state receipt. |
| Verify | Ask `/fabric-report` (Claude) or `$workflow-fabric-report` (Codex), and request exact unresolved record IDs. | Audit agent queries/verifies the local hash-chained fabric (not immutable custody); reporting is not an approval or release operation. |

**Important limit:** provider commands guide model-driven orchestration; they do not constitute a wholly deterministic workflow engine. Agent tool calls must actually execute and succeed. If delegation, tools, permissions or evidence are unavailable, the assistant must report the gap rather than claim a completed gate. The direct Python API is documented in [runtime tools](../reference/runtime-tools-detailed.md) for developers and recovery, **not** as a prerequisite for a normal operator session. Human L0 decisions remain outside agent authority; see [Human authority](../operations/human-authority.md).

## 1. Ask for an outcome

This is often the best starting point for ordinary multi-role work.

> We are replacing an on-prem ERP with SaaS. Define the architecture work, the security and privacy assessments, the migration and cutover deliverables, the operational-readiness gates and the decision owners.

The role/workflow router can choose the relevant specialist capabilities.

## 2. Invoke a named workflow command

Example:

=== "Claude Code"

    ```text
    /review path/to/repository
    ```

=== "Codex CLI"

    ```text
    $workflow-review path/to/repository
    ```

Use this when you want the canonical procedure rather than a free-form answer.

## 3. Work directly with a specialist capability

Examples include SABSA, publication and the scoped EA repository.

This is appropriate when the user already knows which controlled subsystem owns the task.

## 4. Preserve evidence for consequential work

For governed security architecture, ask for [governed SABSA](layered-engagement.md).
For a consequential decision in another workflow, provide an exact candidate,
criteria, evidence and decision owner. Ask the reviewer to identify blockers
and record the accountable owner’s disposition.

## Choosing the control intensity

| Situation | Recommended path |
| --- | --- |
| Typo, rename, low-risk quick question | direct answer/tool path |
| Clear single-discipline analysis or authoring | role-router → specialist operator |
| Standard repeatable enterprise process | named workflow |
| Security-architecture creation needs a governed record | governed SABSA |
| Existing domain model needs a justified readiness/risk decision | review the exact snapshot against decision criteria |
| Need to inspect the justification for a recorded output | `/fabric-report` or `$workflow-fabric-report`; `fabric.py` is a maintainer-level API |

## Important runtime boundary

The host, the domain workflows and the human decision owner enforce their
respective controls. Provider routing must execute and observe each step it
reports. Deployment policy determines which workflow and evidence a task requires.

## Implementation details

[Execution and context assembly](../overview/execution-context-algorithm.md) describes the inspected implementation.
Follow the complete operating flow, including where automatic enforcement ends.

## Current operator boundary

Use the [operator walkthrough](../operations/operator-walkthrough.md) for its
explicit human-only procedures and the
[layered delivery](layered-engagement.md) for ordinary startup.
Native provider approval is not Fabric L0; external Ed25519 receipts require
protected trust and matching state. Actual Office QA uses route A when a working native Office renderer is available
within the permitted environment, or route C through the operator when required;
WeasyPrint HTML/PDF does not inspect Office bytes. Privileged worker/API
deployment is separate from the native Gen2 workflow; unobserved physical
confinement remains unverified rather than being inferred from tool declarations.

## Local QA and human intervention

Use A / AUTO for role-authorized local work inside the actual sandbox. B is
an observed native permission request; C is an exact operator host task. Neither
is Fabric L0. D is a separately signed consequential decision; it may precede C.
Every B/C/D request must include the complete action and reason inline before
linking details. See [execution routes and boundaries](../security/product-operations.md)
and the [full operator guide](../operations/operator-walkthrough.md).
