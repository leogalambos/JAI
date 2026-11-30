# Running a layered justifiable engagement

Use a layered engagement when the solution needs explicit connections between
business intent, requirements, design, implementation and management, with
independent review and traceable decisions. For smaller tasks,
[choose a specialist or workflow](usage-modes.md).

For the meaning of compaction, main-chat reset and fresh workers, see the
[context operations and handoff boundaries](../configuration/execution-profiles.md#context-boundaries).
One policy is captured for each future run; it does not clear the main chat at
every internal handoff.

## Operator journey: describe, inspect and decide

Invoke `/layered` in Claude Code or `$workflow-layered` in Codex and describe:

- the outcome and deliverables you need;
- the source files and other available evidence;
- constraints, exclusions and requirements reserved to the human;
- the workspace and any relevant operational restrictions.

JAI captures the task and criteria, selects relevant professional resources and
advances through the normal runtime. You do not write bootstrap JSON, invent
worker IDs or supply transport envelopes.

The layered runtime normally records the engagement under the project's
`.fabric/`, including the journal and its referenced immutable materials. This
is not an automatic side effect of every JAI role or workflow. To inspect the
records graphically, follow the
[Fabric Explorer data prerequisites](../fabric-explorer/importing.md#before-you-open-a-project-are-there-records-to-display);
findings can also be viewed independently of a Fabric engagement.

Ask JAI to show its current checkpoint, outstanding questions, review findings
and escalation dossier. Work can pause at a durable boundary and resume using
the same session locator. A partially completed stage remains partial; it does
not imply acceptance of the whole matrix.

The default local iteration window is ten minutes. After the permitted reworks,
unresolved disagreement escalates rather than becoming a positive verdict.
When a window expires, JAI reports the stage, completed work and reworks used;
the operator can permit more time or stop. These local controls are distinct
from a mandatory time limit on the entire task.

Two confirmed native deadlines without a result for the same assignment,
phase and governing basis pause that work for an operator decision. JAI
retains the attempt records and any remaining time. If provider termination
is uncertain, JAI reconciles the physical invocation before offering fresh work.

If JAI requests a reserved L0 decision, inspect its proposed effects and use the
supplied [host signing command](../operations/human-authority.md). Chat approval,
installation confirmation and provider tool permission are not signed authority.

## Select an authoring contract

Optional authoring contracts specify the scope questions, expected artefacts,
input discovery and review criteria for each of the 36 layer and question
coordinates. At the start of an engagement, name the standard and its version
in your request. For SABSA, identify the selected standard and request the
SABSA domain method. For another domain, identify the authoring contract that
applies to that work. JAI prepares the private contract for the native start
and captures the exact version in the engagement. To continue, resume the
existing session and use its captured contract.

The setter, author and independent reviewer each receive their question's
matching cell. In LLM-assisted scheduling, the coordinating setter receives
the available short summaries for its layer. The assigned reviewer applies
the contract to the exact candidate and evidence. The runtime uses the
contract as scoped role guidance and records the resulting review.
Individual JSON schema checks are available separately through the SABSA
library tool.

An ordinary SABSA input-gap review can supply context when you explicitly
identify its current evidence and affected outputs in the engagement request.
Governed obligations, review, acceptance and release continue to follow the
rules of the current engagement.
[SABSA input-gap review](../reference/command-walkthroughs.md#review-inputs-before-creating-artefacts)

## Behind the scenes: local work and exact handoffs

Each of the six layers addresses What, Why, How, Who, Where and When. The
[content layer model](../architecture/sabsa-layer-model.md) defines what these
perspectives own. Each question has a setter, author and independent reviewer.
The entities select suitable specialties from the
[complete role catalogue](../reference/roles.md), without a neighbour imposing
their internal staffing or method.

Within a layer, a declared hard prerequisite is bound to the exact current
selected answer. Ready independent questions can progress concurrently within
the carrier's capacity. A revised predecessor can invalidate dependent work
and require rebinding. A dependent question cannot proceed on a withdrawn
answer. Explicit hard prerequisites for a generic contract can form their own
graph when a SABSA row mode is not selected. Candidate sources, traceability
and feedback links remain available for assessment. Only confirmed hard
prerequisites govern dispatch.
[SABSA row scheduling](../reference/sabsa-delivery-profile.md#row-scheduling)

Reviewed answers form a versioned layer bundle. Integration review checks their
interactions before the receiving neighbour accepts the exact handoff for use.
That receiving decision is not a substitute for the producing layer's professional
review. Required dependencies govern progress; an arbitrary layer cannot be
declared complete by skipping its obligations.

If the receiver reports the missing integration review as its sole finding,
JAI checks the captured inputs for the omission and verifies that the selected
review is still current. It can then issue one reassessment of the same handoff.
The bundle, its review and its underlying answers remain in use while their
governing inputs and criteria apply. The receiving owner still decides whether
to accept the handoff.

The native parent assembles compact task-specific contexts. An author and
reviewer use separate contexts; each receives relevant input sections and
references to supporting material rather than the entire conversational history.
Missing information is requested through the declared interface.

On the Codex path, JAI starts and manages a local App Server as a child
process. Each physical turn uses a fresh worker thread and one assigned
member. A bounded broker serves that member's authorised resources. The
launcher can schedule up to six ready turns concurrently when configured.
The default is one turn at a time. An ambiguous dispatch is reconciled using
the recorded thread and turn before any further dispatch for that invocation.

JAI qualifies the Codex App Server's per-turn output schema before dispatch.
The schema binds each result to its issued member and responsibility. Each
new review finding names one exact assigned criterion in `criterion_id`.
Use separate findings when an observation concerns several criteria. Gen2
checks the exact candidate, criteria version and assignment during admission.

On the Claude path, JAI checks the target installation for per-turn structured
output before dispatch. It prefers a verified native delegation interface.
The confined CLI fallback requires an explicit model, a qualified Linux
isolation backend and a single prepared member. If neither interface can be
verified, JAI reports the interface, version, model and cause and pauses before
dispatch. A lost start or completion observation requires reconciliation of
the exact invocation before another route can be used.

## Revisions and escalation

A rejected structured return is retained with its admission diagnostic. JAI
offers one targeted repair on the same mandate. A new Codex selection turn
binds the selected roles to the broker receipt for the exact instruction reads.
The diagnostic distinguishes an ineligible catalogue role from a missing or
mismatched receipt.

If the repair also fails, JAI records an operational escalation with the exact
assignment, criteria, subject where applicable and both rejected return
references. It routes the case to the adjacent owner or to L0 when an L0
decision is required. The affected work waits for the owner decision and
reconciliation. Reopening an already paused engagement uses its recorded
rejections to open or recover the same case. Reconciliation that retains the
mandate permits a new bounded attempt while keeping the rejected history.
An admitted review that calls for substantive rework goes to the owning procedure.
Native repair turns put the prior candidate, located findings and current
criteria first. Other entitled inputs remain available through discovery.
The replacement still requires its own independent assessment.

A lower layer cannot silently edit the meaning supplied by its neighbour.
It requests clarification or an owner-led revision. The owner publishes a new
version and explicitly cancels the affected uses; dependent reviews and
permissions lose applicability together. Unrelated evidence can remain usable
where its declared dependencies are unchanged.

Escalation is aggregated so related conflicts can be resolved together. The
affected layer pauses by default because shared assumptions may change.
Speculative continuation requires an explicit operator decision about its scope
and budget; it does not make speculative results accepted evidence.

## Completion and release

To inspect timing for an existing engagement, run the local read-only report:

```bash
python3 "$HOME/.ai/it-role-house/tools/governed_telemetry_report.py" \
  "$ENGAGEMENT_ID" --home "$FABRIC_HOME" --scope default
```

The report combines verified Fabric records with the private metadata timeline
beside the journal, when available. It lists the 36 questions, the five
handoff boundaries, scoped attempts, accepted handoff times and the observed
causal path. Durations are in nanoseconds. Keep wall-clock observations
separate from monotonic durations, and treat unavailable intervals as unknown.
Broker transfer totals and provider token snapshots are cumulative within
their indicated scope. A physical batch can share one provider measurement.

A completed question is not a completed layer; a completed layer is not a
released product. Acceptance assesses an exact output and its relevant current
justification. Release requires its own applicable permission. An obsolete record
outside that justification does not block every output, and missing required
current evidence still blocks the affected result.

Use the independent audit workflow to inspect current justification. Keep the
newest journal, referenced material and session/enrollment files together for
[recovery](../operations/gen2-deployment-recovery.md).

## Staffing a scoped workflow assignment

A layered question can carry an admitted workflow scope. When an enrolled
profile permits a substitution there, JAI evaluates the applicable specialist
options in the existing selection phase. The selected specialist receives the
same inputs, mandate and permitted operations. The independent reviewer and
the receiving entity retain their separate duties. Completing a selection
requires no additional approval for the role transfer. Existing controls
still apply when work reaches the effect they govern.
