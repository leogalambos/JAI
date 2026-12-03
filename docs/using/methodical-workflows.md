# Choosing and running a methodical workflow

Choose the JAI workflow that produces the result you need. Use `sabsa` for
security architecture, `commercial` for supplier-side proposals and `develop`
for scoped implementation. Use `review` when there is a specific candidate and
criteria to assess. Each path needs its own evidence, owners and authority.

## 1. Choose what the engagement must establish

| Scope | Suitable workflow | Evidence to retain |
| --- | --- | --- |
| Build or assess a security architecture | SABSA | Model, source traceability, independent findings and applicable approval. |
| Prepare and assess a proposal | Commercial | Exact proposal, cost and delivery assumptions, review findings and commercial owner's decision. |
| Assess release readiness | Review | Exact candidate, acceptance criteria, test and operational evidence, and unresolved blockers. |
| Inspect a recorded Gen2 engagement | Fabric report | Current justification for the exact recorded versions, including gaps and authority limits. |

A readiness decision should cite the exact candidate and its evidence. A review
of a finished candidate establishes the grounds for the decision within its
scope. See the [worked cases](../examples/how-to-use-JAI/index.md) and the
[recorded Partner Payments demonstration](../demonstrations/partner-payments/index.md).

## 2. Use the correct provider interface

| Purpose | Claude Code conversation | Codex conversation |
| --- | --- | --- |
| Commercial domain work | `/commercial <scope>` | `$workflow-commercial <scope>` |
| SABSA domain work | `/sabsa <action> <library>` | `$workflow-sabsa <action> <library>` |
| Controlled implementation | `/develop <scope>` | `$workflow-develop <scope>` |
| Independent Fabric report | `/fabric-report <engagement>` | `$workflow-fabric-report <engagement>` |
| Findings rework | `/rework <ledger>` | `$workflow-rework <ledger>` |

Enter these in the provider conversation, not a shell. The Codex skills are generated from command definitions during installation. A source checkout containing a command does not establish that an older installation exposes it. Report missing installation capabilities rather than silently omitting the procedure.

Commands and skills are behavioural contracts interpreted by the provider. They are not a deterministic interceptor for every request. The orchestrator must actually delegate work and call the runtime; a command name or a fluent completion message is not execution evidence. [Interaction patterns](interaction-model.md) explains the operator/runtime boundary.

## 3. Give the orchestrator a usable starting contract

Identify the workspace, source material, expected outputs, exclusions, decision owner and constraints. For commercial work include the internal/client disclosure boundary and permitted commitment level. For architecture work identify system boundaries, business drivers and evidence-access restrictions.

Before substantial production begins, require the orchestrator to report:

- the selected mode and domain workflow;
- the existing or new engagement ID and canonical model/library location;
- the producer, independent checker and human decision owner;
- the source snapshot, unknowns, output gates and escalation conditions;
- unavailable tools or unqualified controls that block the requested assurance level.

Preserve the original intent; clarifications supplement it. Do not initialise or edit `.fabric/` yourself. The orchestrator uses the supported runtime interfaces.

## 4. Example: prepare an enterprise proposal

See the [ACME Managed Search demonstration](../demonstrations/managed-search/index.md) for the reviewed conditional offer, browser bid workbook and sponsor decision pack.

Follow the [worked proposal](../capabilities/commercial-delivery.md#worked-proposal-from-discovery-to-bid-decision) for commands, checkpoints, uncertainty treatments and outputs. It places the commercial method and its example together rather than requiring a separate tutorial and capability manual.

Review the exact proposal against the issue criteria. Retain the findings and
present unresolved commitments to the commercial owner.

## 5. Example: build and maintain a security architecture

Follow [the security assessment](../examples/how-to-use-JAI/security-assessment.md) for direct SABSA work. Follow [Android development](../examples/how-to-use-JAI/android-development.md) to see architecture, implementation and a subsequent release-readiness review joined into one sequence.

The current [JAI content layers](../architecture/sabsa-layer-model.md) follow SABSA architectural perspectives, each addressing six questions. Professional responsibilities are local to each layer, rather than fixed professions assigned to L1–L6. Completing 36 matrix cells does not prove governed execution; a journal trace does not alone prove each substantive answer correct.

## 6. Handle unsuccessful work without losing the reason

| Situation | Required response | Ownership |
| --- | --- | --- |
| The product fails an unchanged requirement | Rework it and obtain independent verification. | Producer repairs; checker verifies. |
| The requirement is ambiguous, inadequate or infeasible | Return it to its issuer for explicit reformulation; preserve the prior obligation and rationale. | Requirement owner, within its authority. |
| Resolution needs scope change, risk acceptance or higher authority | Escalate through adjacent layers, retaining the conflict and options. | Higher layer, ultimately the human where required. |
| Evidence, permissions or execution controls are unavailable | Block the affected gate and report the limitation. | Orchestrator reports; it cannot authorise its own exception. |

Use each workflow’s findings and rework procedure. The [governed SABSA cycle](layered-engagement.md) documents the additional bounded transitions in a governed architecture engagement.

## 7. Check what was actually achieved

Require exact object and snapshot identifiers, source/evidence references, actual check results, reviewer records, open findings, constraints and pending human acts. Distinguish produced, structurally valid, evidenced, independently reviewed, owner-approved and authorised-for-use states.

A later decision must identify the exact earlier snapshot it uses. Source changes, new discovery answers or revised implementation can invalidate dependent claims and reviews. Continue against the recorded engagement and version the affected material; do not silently replace history or create a second semantic master.

`Continue engagement <ID>` is natural-language guidance, not an implemented `resume` subcommand. Ask the orchestrator to resolve and report existing state before proceeding.

## 8. What the methodology promises—and what the deployment must prove

JAI provides procedural contracts and runtime checks. Actual provider identity, fresh context, tool restrictions, mounts and evidence custody require host controls. Different role names or a matching context digest do not prove isolation. Report tested, unverified and unavailable controls separately.

Human scope changes, risk acceptance and release remain external authority acts; see [Human authority and escalation](../operations/human-authority.md).

Continue to [Interaction patterns](interaction-model.md), then [Running a layered engagement](layered-engagement.md) or the [worked cases](../examples/how-to-use-JAI/index.md#2-work-through-a-complete-case).
