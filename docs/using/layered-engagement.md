# Governed SABSA

JAI 26.12.0 removed the general-purpose `layered` command because repeated
runs did not complete efficiently enough for practical use. The processing
costs remain under analysis. For security architecture, use `sabsa`; the
recorded Layered engagements remain available for independent audit.

For the meaning of compaction, main-chat reset and fresh workers, see the
[context operations and handoff boundaries](../configuration/execution-profiles.md#context-boundaries).
One policy is captured for each future run; it does not clear the main chat at
every internal handoff.

## Operator journey: describe, inspect and decide

For governed security architecture, invoke `/sabsa` in Claude Code or
`$workflow-sabsa` in Codex. Ask for governed SABSA and describe:

- the outcome and deliverables you need;
- the source files and other available evidence;
- constraints, exclusions and requirements reserved to the human;
- the workspace and any relevant operational restrictions.

JAI captures the task and criteria, selects relevant professional resources and
advances through the normal runtime. You do not write bootstrap JSON, invent
worker IDs or supply transport envelopes.

The SABSA runtime normally records the engagement under the project's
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

New native SABSA engagements use the versioned **JAI SABSA Baseline Delivery
Profile** automatically. Describe the agreed boundary, intended use, lifecycle
stage, explicit mandatory deliverables and available authoritative information.
Every cell receives a scoped applicability assessment. Relevant artefacts are
produced or reused when a legitimate design or evidence basis exists. The
[complete catalogue](../reference/sabsa-baseline-delivery-catalogue.md) defines
potential outputs, full and minimum useful partial content and management duties.

If the engagement requires an additional cell authoring standard, name the
standard and its version. The native parent compiles the selected extension and
supplies it using `--authoring-contract FILE`. Enrollment captures the exact
combined guidance, baseline version and digest. An extension cannot remove the
baseline assessment. Resume uses the original captured contract.

When the operator has explicitly identified the scope and mandatory
deliverables, the native parent can capture their structured interpretation
with `--delivery-scope FILE`. This optional JSON input uses
`format: jai.sabsa-engagement-scope/1`, `scope`, `purpose`, `stage`,
`required_types` (a mapping of named coordinates such as `L2.what` to mandatory
catalogue type IDs), and `subjects` (coordinates mapped to identified subject
IDs and lists of their relevant type IDs). Mandatory artefact types default to complete delivery. A contract
explicitly permitting a useful partial result can include `minimum_delivery`,
a mapping of coordinates to required type IDs and their minimum `partial` or
`complete` delivery. The matching answer envelope records those exact minimum
obligations. A partial minimum still requires substantive minimum content,
explicit gaps, independent review and existing authorization. Unsupported or
undetermined required artefacts remain blocking. The stage is one of `exploration`, `conceptual`, `detailed-design`,
`implementation-readiness`, `implementation-verification`, or
`operational-assurance`. The parent may include `observed_inputs` naming actual
enrolled `project-input:` sources containing observed evidence. Such source
attribution still requires independent credibility and interpretation review.
The operator supplies the actual agreement in ordinary language and may inspect
the captured interpretation. The runtime validates these explicit obligations
alongside the exact current request binding. Without the structured scope file,
the task's scope and contractual interpretation remain part of professional
review; exact enrolled stage, mandatory type and subject enforcement relies on
the captured structured input.

For example, the following scope file captures an explicitly agreed partial
Business Attributes Profile for a fictional payroll service. The other cells
still receive their scoped assessments.

```json
{
  "format": "jai.sabsa-engagement-scope/1",
  "scope": "Payroll service",
  "purpose": "Conceptual security design for employee records",
  "stage": "conceptual",
  "required_types": {"L2.what": ["business-attributes-profile"]},
  "subjects": {"L2.what": {"payroll": ["business-attributes-profile"]}},
  "minimum_delivery": {"L2.what": {"business-attributes-profile": "partial"}}
}
```

The setter, author and independent reviewer each receive their question's
matching cell. An answer includes one structured delivery envelope alongside its
supporting materials. The Store validates its shape, actual source references,
subject assessments, content fields, dispositions and typed links before admission.
Partial or absent artefacts have explicit gaps. Existing complete library record
schemas retain their required properties. The assigned independent reviewer
assesses the exact candidate and evidence for methodology, business relevance,
accuracy, applicability and fitness for the requested purpose.

The private output status reports the assessed cells, artefacts, limitations and
relationship closure separately from qualified review, human acceptance and release.
For acceptance, the existing signed L0 decision binds the reviewed exact output
closure. Blocking gaps prevent acceptance. Include each reported material limitation
identifier (`coordinate/gap-id`) as a standalone whitespace-separated token in
the signed decision reason to acknowledge its
consequences and any restrictions described in the gap. A material limitation
remains part of the accepted scope and evidence record.

For example, a conceptual design for a known service can propose a measurable
business attribute target and identify its missing current baseline. A scoped
organizational engagement can justify the exclusion of network endpoint
specifications without creating dummy components. An operational assurance
claim requires evidence of the actual observation.

An ordinary SABSA input-gap review can supply context when you explicitly
identify its current evidence and affected outputs in the engagement request.
Governed obligations, review, acceptance and release continue to follow the
rules of the current engagement.
[SABSA input-gap review](../reference/command-walkthroughs.md#review-inputs-before-creating-artefacts)

### Inspect or adopt the baseline

The installed `tools/sabsa_baseline.py profile L2.1` command retrieves one
cell's machine-readable authoring contract. Use `check L2.1 RECORD.json` for
an isolated structural check. Source entitlement and observed evidence must be
assessed in the actual native engagement; the isolated check reports those
dimensions as unchecked.

Historical engagements retain their originally enrolled authoring contract and
approval evidence. For an explicit adoption, use the existing result export and
`tools/governed_layered.py baseline-adoption --session FILE --subject REF.json`.
The read-only adoption plan records the previous exact product, closure and
permission history, and identifies the new profile's potential obligations for
reassessment. Start a new governed engagement under a new ID with the previous
result and adoption plan as explicit `--input` material. Previously accepted
records retain their history and provenance. The new engagement evaluates its
own scope, sources, changes and review requirements; new acceptance requires
the usual independent review and signed L0 decision.

### Example deliveries

The following illustrative examples use fictional requirements and proposed
values to show the delivery distinction.

| Concern | Information-rich design engagement | Limited-input conceptual engagement |
| --- | --- | --- |
| Business context | A scoped service charter identifies payroll processing, the service owner, confidentiality requirements and a contractual recovery window. | A brief identifies payroll processing and a request to protect employee records. Ownership, current business tolerances and detailed dependencies remain unresolved. |
| Business attributes | Confidentiality and recoverability attributes have objective assessment methods, scoped targets and source-backed acceptance criteria. | A partial attributes profile proposes access-review coverage and recoverability measurement. Target approval and current baseline are identified as missing information. |
| Realization | Logical services, policies, physical controls and component specifications cite the relevant requirements and design decisions. | Proposed identity governance and recovery capabilities cite the brief. Network and product selection concerns receive applicability or scope dispositions. |
| Management | Owners, scheduled review activities, evidence collection, thresholds and escalation methods are specified. | Proposed ownership and review activities identify the accountable roles still to be assigned and the source information needed. |
| Verification | Tests are specified for the detailed design. Actual execution records are collected when implementation verification is in scope. | The scoped conceptual deliverable can undergo independent review with its remaining limitations. A later operational effectiveness claim requires actual observation. |

An assessed cell records potential artefact applicability and information
sufficiency. A produced artefact contains useful architecture content. Complete
content satisfies the applicable full-content contract within its assessed
subject scope. An independently reviewed artefact has a current assessment by
the assigned reviewer. An accepted scoped deliverable has applicable independent
review and the exact signed L0 acceptance decision. Verified implementation or
operational effectiveness additionally requires appropriate actual evidence for
the implemented subject, measurement or claim. The output report exposes these
dimensions so that a reader can determine the approved intended use.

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
answer. Historical generic engagements may record a different prerequisite graph. Candidate sources, traceability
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
The default is up to three ready turns at a time. An ambiguous dispatch is reconciled using
the recorded thread and turn before any further dispatch for that invocation.

JAI qualifies the Codex App Server's per-turn output schema before dispatch.
The schema binds each result to its issued member and responsibility. Each
new review finding names one exact assigned criterion in `criterion_id`.
Use separate findings when an observation concerns several criteria. Gen2
checks the exact candidate, criteria version and assignment during admission.

On the Claude path, JAI checks the selected interface for per-turn structured
output before dispatch. Native delegation is the default. Operators may
explicitly select the confined CLI with `--claude-route print` on start and
resume. That route requires an explicit model, inherited Claude API
credentials, a qualified Linux isolation backend and a single prepared member.
If the selected interface cannot be verified, JAI reports the interface,
available version, model and cause and pauses before dispatch. A lost start
or completion observation requires reconciliation of the exact invocation.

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
