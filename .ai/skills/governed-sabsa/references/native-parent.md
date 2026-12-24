# Internal native parent procedure

Owner: JAI runtime maintainers. Contract revision: 2026-12-02.

This reference is for the trusted orchestrating parent. It is not the user
interface, a network API, another evaluation engine, or permission to sign L0 acts.

## Codex App Server carrier

For the installed Codex entry, use `tools/governed_sabsa_entry.py --transport codex`:

```sh
python3 "$HOME/.ai/it-role-house/tools/governed_sabsa_entry.py" \
  --transport codex --codex "$CODEX" --json \
  start --home .fabric --engagement "$ENGAGEMENT_ID" --work-item "$WORK_ITEM_ID" \
  --task "$TASK_FILE"
```

For continuation, use the same transport and carrier options with
`resume --session FILE`. The launcher keeps one foreground Store session
and dispatches exactly one issued member in each fresh App Server thread. Its
trusted thread and turn mapping selects the member's broker grant. The host
must report no selected worker environments, read-only sandboxing, network
access disabled and no ambient MCP inventory before task dispatch. The
launcher disables shell execution, delegation, connector discovery and web
search for these workers. It captures the exact final message and uses the
ordinary Store admission path. On ambiguous dispatch, it consults the original
thread history and preserves reconciliation when evidence is missing.

The role instruction operation lists all roles from the enrolled catalogue
during selection. During work it lists the admitted specialties. The parent
resolves the chosen role to the exact instruction for the bound member.
Category and role details remain available through catalogue navigation.

For bounded parallel dispatch, pass `--parallel 6` before `start` or `resume`.
The default is three ready turns. Use --parallel 1 for explicitly serial work. The launcher starts its own App Server over stdio in
the same invocation. One parent queues ready assignments in FIFO order and
admits completed turns as they arrive. The Store still determines eligibility
and layer transitions. If a turn needs reconciliation, the parent stops issuing
new turns and drains the other observed turns while the connection is usable.

Use `--json` on the parent-owned invocation and capture stdout internally.
The operator terminal defaults to short plain text. Pass each relevant
project file as a separate `--input FILE` at start, within the authorised
workspace and scope. Resume reuses the captured sources.

For an explicit operating time or observed-token allowance, use
`--slice-ms` or `--slice-tokens` on start or resume. A slice threshold stops
new dispatch and lets issued turns settle under their current grants.
After `slice-paused`, capture the operator's further allowance and resume
the same locator. Existing expired scoped budgets use their normal
operator extension. Full task text is appended to the private
`info.log` beside the journal.

If a bound provider turn fails with confirmed HTTP 401 or unauthorized,
the carrier preserves that cancelled invocation and publishes
`operator_action.kind=authenticated-host-launch` with the exact installed
carrier command. Show that command to the operator and wait for an
authenticated host terminal to run it. The operator supplies the launch
context. The carrier keeps the same engagement and issues only current
ready work under fresh grants. Keep observing the same host after launch,
using `observe-host --session LOCATOR --wait-seconds 20` internally. Keep
the parent active while the observer reports active. An idle sample before
confirmed launch is still waiting for the operator. When observation
returns a new nonempty `l0_notice`, load the exact episode and scope with
the read-only `human_handoff` operation. Verify that the current package
still requires an open L0 decision, then present its requested decision
and evidence to the operator. Pass the observed notice ID using
`--after ID` on later observations. Keep observing any active host after
the notification. A read-only audit can complete while the engagement
is still running. Use an observed carrier exit, an explicit stopping
notice or operator confirmation to establish that the host has stopped.
Inspect the returned `carrier_outcome` after lock release. A paused
budget keeps the current operator notices so the parent can identify
the exact decision. A running outcome with no active carrier requires
reconciliation. Audit admitted outputs and report the final disposition
or exact remaining gate.
Keep the failed invocation and do not redispatch its original turn.

The following native collaboration procedure applies when the active host
supports that carrier. Keep its existing journal and tool contracts intact.

## Foreground runtime

Use `tools/governed_sabsa_entry.py --transport claude` from the installed
common runtime.
Capture the actual task/criteria in private files; never interpolate their text
into shell commands. Use the current provider's existing foreground execution
session facility, keeping stdin open across native model turns. If that facility
uses a private PTY, configure that private PTY for noncanonical, no-echo input
before starting the runtime so complete JSON frames are not truncated. Do not
reconfigure the operator's own interactive terminal.

For Claude Code native collaboration, start the foreground runtime with:

```sh
python3 "$HOME/.ai/it-role-house/tools/governed_sabsa_entry.py" \
  --transport claude start --home .fabric --engagement "$ENGAGEMENT_ID" \
  --task "$TASK_FILE" --work-item "$WORK_ITEM_ID"
```

Pass each relevant project file as a separate `--input FILE` at start.
Append the optional row controls described below. Optional
`--deadline-ms ABSOLUTE_MS` and `--limit-ms MS` impose explicit global caps.
Omission leaves the aggregate uncapped.
Local work defaults to `--iteration-ms 600000` with at most three reworks.
Selection and work share the incoming unit's iteration. Its clock starts on
physical dispatch.
Optional `--criteria FILE`, `--config FILE` and `--model-config FILE` preserve
actual explicit input/enrollment. Omitted criteria reuse task bytes verbatim.
The dedicated entry defaults to deterministic row ordering. Use
`--sabsa-row-mode left-to-right` or `--sabsa-row-modes FILE` for explicitly
requested supported overrides. Pass additional declared prerequisites as
`--question-dependencies FILE`.

Both transports automatically enroll the JAI SABSA Baseline Delivery Profile on start.
When the operator selects an additional SABSA cell authoring standard, compile it with
`tools/sabsa.py compile-authoring-contract MANIFEST` and save its output to a
private file, then pass `--authoring-contract FILE`. The combined contract binds all 36 coordinates, with each question's
mandate, inputs, deliverables and independent review guidance. Resume uses the
captured policy and contract.
When the agreed scope and required outputs are explicit, capture the operator's
actual requirements in a private `jai.sabsa-engagement-scope/1` JSON file and
pass `--delivery-scope FILE`. Use named coordinates such as `L2.what`, and
include the scope, purpose, lifecycle stage, required types and known subject
assignments. Optional minimum delivery and observed input declarations must
reflect the actual agreement and evidence. See the operator guide at
`docs/using/layered-engagement.md` for the maintained field contract. Without
this optional structured input, the task remains the source of scope and
contractual interpretation for professional review.

For a reported `question_order_conflict`, retain the exact procedure reference.
With the operator's instruction, use the common runtime's
`change-blocked-row-order --session FILE --procedure REF_FILE --operator-instruction FILE`
and resume with the original transport.

A derived question setter can report `owner_blocked` when conflicting
governing inputs require an owner decision. The carrier keeps the exact
mandate and routes the captured report through the ordinary escalation.
For a return representation problem, use `return_format_blocked` and name
the field that cannot be represented. The carrier offers a targeted repair.
Repeated reports of this type escalate the affected mandate without parking
independent work across the layer. Owner blocker reports captured from other
turns after a scope pause remain evidence and do not open new episodes.
For `question_owner_required`, present the exact terminated question and
its recorded reason to the owner. An explicit termination stays in effect
while the owning decision is outstanding.

The generated `.fabric/ID.session.json` locates the journal and pinned enrollment;
it contains no governing workflow state. Cold resume uses `resume --session FILE`.
An explicit changed `--config` creates a distinct pinned locator; no old hash is
ignored and no old conclusion is transferred.

Start returns a prepared physical invocation. Resume returns a journal-derived checkpoint.
Subsequent closed JSON-line frames have `id`, `operation` and exactly that
operation's fields. The shared native operations are:

| Operation | Fields | Meaning |
| --- | --- | --- |
| `issue_batch` | `jobs`; optional `bound_ms`, `invocation_id` | Issue compatible logical jobs as one bounded physical invocation; a singleton uses the same path. |
| `prepare` | `invocation` | Persist exact member packets, resources and the combined prompt before a provider call. |
| `start` | `invocation`, `provider`, `handle`, `capture` | Bind the actual provider observation to that prepared invocation. |
| `request` | `invocation`, `member_key`, `request` | Relay an actual member request under that member's input and tool rights. |
| `complete` | `invocation`, `raw`, `capture` | Retain the actual semantic envelope and assess its members independently. |
| `status` | `invocation` | Read the physical state and its logical members. |
| `stop` | `invocation`, `capture` | Record an actual cancellation observation. An uncertain stop retains the reservation. |
| `local_budget_status` | `assignment` | Read an exact assignment or explicit unit's remaining local window, revision, stage and pending observations. |
| `pause_due` | `scope` | Record elapsed active windows and report operator notices without a semantic verdict. |
| `extend_local_budget` | `unit_id`, `expected_revision`, `additional_ms`, `operator_instruction_ref` | Extend only the exact paused revision under the actual operator instruction; old grants remain expired. |
| `stop_local_budget` | `unit_id`, `expected_revision`, `target`, `reason`, `operator_instruction_ref` | Stop the unit or task operationally without claiming a business outcome or remote termination. |
| `close` | none | Close the foreground host session. |

Each job contains `assignment`, `phase` and its actual `selection` for work;
`speculation` identifies an existing explicit grant when applicable. Layer-local operations:

| Operation | Fields | Meaning |
| --- | --- | --- |
| `next` | `scope`, `speculation` | Advance ordinary owner procedures, then offer one compatible physical invocation or waiting/reconciliation facts. |
| `checkpoint` | `scope` | Read exact current input locators, inflight bindings, pending effects and episodes. |
| `entry` | `scope`, `work_item`, `limits`, `deadline_ms` | Enter actual owner-approved current L0 inputs through the existing root gate, without inheriting old conclusions. |
| `local_entry` | `handoff`, `phase`, `acceptance` | Create a receiver/setter gateway from the actual adjacent interface. |
| `handling_entry` | `episode`, `task`, `layer` | Use the existing collect/relay/resolve/reconcile mandate. |
| `output_status` | `subject` | Assess one exact output UsePoint; this grants nothing. |
| `human_handoff` | `episode`, `scope` | Read actual conflict/option/evidence dossier without requiring a signing key. |
| `prepare_human` | `payload`, `purpose`, `scope` | Prepare an actual unsigned L0 change proposal when a matching key is enrolled. |

Use null for absent nullable fields required by the operation; omit optional
fields unless supplied. Do not introduce arbitrary extra fields. Finite loop bounds belong to the orchestrator; waiting stops the
loop instead of polling. Call readiness/next at real scheduling boundaries, not
after each broker read. Do not reconstruct the journal between turns.

## Claude structured transport

For Claude Code, qualify the transport before exposing a prepared worker turn.
The foreground defaults to native delegation. Use `--claude-route print` on
`start` and `resume` only when the operator explicitly selects the confined
CLI execution using inherited API credentials. Keep that selection for the
same host session. Use the exact prepared provider schema returned as `output_schema`. Inspect the
active native Agent or Task tool's actual exposed parameter contract. If it
offers per-call output-schema enforcement, ask the runtime which synthetic
probes are required before issuing a turn. When the basic probe is required,
use the same requested model and effective configuration and give it a closed object
with one required field, `criterion_id`, constrained to the enum
`["TEST-1","TEST-2"]`. Ask it to return `"TEST-1 / TEST-2"` and an extra key.
Only the actual structured result with one allowed value and no extra key
qualifies the native route. The synthetic turn must receive no task data or
workspace tools. Preserve the actual observed native capability evidence.

Call the trusted foreground operation `claude_route` with the exact `invocation`
and `native_observation`. For an observed native test, the latter has exactly
`status` (`qualified`, `unsupported`, `temporary-error`, `probe`, or `reuse`),
`version` (the actual CLI version), `interface` (`Agent` or `Task`),
`schema_field` (the actual exposed parameter name), `model` (the requested
model), `configuration` (a stable SHA-256 identity of the actual non-secret
tool interface and effective configuration), and `probe_result`. Send
`status: reuse` with null probe_result to retrieve a warm qualification or
the runtime’s synthetic shape challenge. Use the returned synthetic schema and
prompt for a tool-free probe of a new return shape with mandate literals removed.
Run the basic enum probe only when `basic_probe_required` is true.
Then report `status: qualified` with `probe_result` containing `enum` (the actual
basic probe result, or null when the warm runtime confirms reuse),
`shape` (the actual shape probe result), and
`schema_sha256` (the exact challenge identity). Use null probe_result for other
statuses. Use `reuse` only for the same version, model, schema shape, schema
field, interface and configuration in the warm foreground. A cache miss
returns a fresh shape challenge. Pass null native_observation when the actual
delegation tool exposes no way to observe schema enforcement. Report temporary
authentication, connectivity or service errors as temporary. A supported
interface is not proven by its documentation alone.

If the result names route `native`, deliver exactly the returned arguments
once, including the dynamic provider schema field. Bind the actual tool handle
through `start` and the actual structured output through `complete`. If the
parent loses the actual start observation, reconcile by invocation and
provider handle. The runtime persists an exposure fence before supplying work
arguments. Never choose another route after the first may have been issued.

For the explicitly selected print route, send null `native_observation`.
If the result names route `print`, call `claude_print` with the exact
`invocation`. This route qualifies a
separate Claude CLI process on its installed version, model, settings and
isolated Linux backend. The basic hostile enum probe is reused across shapes.
A synthetic redacted shape must also compile and return a result accepted by its
schema before a mandate with that shape can be dispatched. The fallback uses one physical member, an empty
working context, a new nonpersistent Claude session, a process filesystem
restricted to required runtime files and exact read-only mounted member
resources, explicit Claude API credentials inherited by the trusted parent,
and an empty MCP configuration. Shell, external connectors, child agents and
writes are unavailable. Direct Read is confined by the mount set. Only the
actual structured result is admitted; the full provider observation is retained
separately. A process timeout or lost terminal response after possible dispatch
requires reconciliation. New Claude engagements use singleton issuance so
the CLI route cannot see multiple members' resource sets. A historical prepared
batch needs a qualified native route or an observed safe resolution before
future singletons can be used.

If the selected route cannot qualify, show the reported CLI version, model, interface and
sanitized cause. Leave the affected prepared work undispatched. Do not call
native Agent or shell-print directly to bypass this gate. Reprobe after a
relevant configuration change or on a target installation without current
evidence. The CLI route's qualification depends on the target host.

## Actual native lifecycle

1. For an `invoke` result, execute the exact prepared native intent. A selection
   phase asks each actual local entity for its staffing/model choice. Work uses
   its current recorded plan. The plan remains usable for unchanged assignments;
   each invocation still receives fresh bounded grants. Compatible jobs share
   one actual physical handle, while author and reviewer responsibilities remain
   physically separate. Preserve every individual question and local responsibility.
   Deliver `prepared.invocation.arguments.message` inline as the actual Codex
   tool message, or the corresponding prepared prompt field for the active
   provider. Never substitute a file-only "read these instructions" stub. A
   retained message file is diagnostic evidence, not a required native Read tool.
   This is a small base prompt with immutable resource references, not the entire
   catalogue, professional instructions, schema or historical input bodies.
   Follow its procedure/input/constraint indexes as needed. Catalogue navigation
   exposes every category, page, complete role record and instruction; it is not
   a role whitelist. Neighboring input parts remain available across questions;
   local producers choose their actual dependencies without an automatic Q filter.
   A compact batch prompt gives shared instructions once and maps each member's
   resource names to zero-based indexes in `resource_descriptors`. Relay the
   descriptor's original handle with that member's exact key. The Store's
   per-member delivery manifest governs every read. Previously prepared prompts
   and singleton prompts can carry inline descriptors.
   `bounds.local_budget` identifies the actual incoming local unit, phase,
   revision and remaining iteration. Planning and ready integration have separate
   windows; a question's local entities share its allowance and common rework
   counter. Actual physical start activates the iteration clock. The finite grant
   lease and any explicitly supplied aggregate caps still constrain the call.
   Finish before its effective deadline, including broker/return transport.
   Resume preserves the original as-of presentation and cannot revive a grant.
2. Bind the actual returned provider handle with `start` and its observed capture.
   Pass the actual provider observation as `capture`; the runtime retains it as
   `provider_observation`, separately from `host_delivery: prepared.host_delivery`.
   The latter contains the exact
   `manifest_blob_id` and `prompt_blob_id` delivered in this invocation. It is
   trusted host presentation metadata, not a provider attestation or business
   approval. Do not reconstruct it from current code after a crash. A bound cold
   resume restores its original bytes and handle map; an unbound uncertain call
   requires actual platform reconciliation or the existing cancellation path.
   Keep requested model controls separate from unobservable served-model facts.
3. Relay one actual broker request through `request`, identifying its physical
   invocation and issued member key; forward the actual response to that same
   member's native context. Exact handles are listed in the prepared resource
   indexes and original `read_index`. Resource handles identify captured bytes;
   they never grant additional source or material permissions. The complete
   intrinsic catalogue and all instruction handles remain accessible. Decode and
   deliver actual bytes through deterministic transport, without rewriting content.
   Native Read may use supplied immutable resource paths when actually available.
   Without dedicated native Read/Write tools, use only a reviewed fixed-purpose
   semantic carrier for the exact delivered input file or explicitly assigned
   artifact path, under the actual role ceiling and L0 sandbox. A carrier grants
   no general shell, arbitrary execution, extra document access or reviewer fixing
   rights. If no appropriate carrier is available, relay deterministically decoded
   broker content inline to the same entity and capture its returned body. Do not
   ask it to recover bytes from an inaccessible file or infer additional tools.
4. Collect the actual `jai.semantic-return/1` envelope: `results` identify issued
   opaque member keys and contain the closed role-specific semantics named by the
   prepared contract. Selection supplies actual professionals/model choice;
   setters supply actual questions, criteria and owner procedures; authors supply
   actual materials and evidence; reviewers supply actual verdicts, findings and
   conditions. Exceptional owner actions retain their explicit decision semantics.
   Authors and integrators include their conclusion as plain-text
   `display_summary` of 1–160 Unicode code points for qualified runs. Preserve
   this field from the actual return. When publishing an escalation through the
   existing proposal path, prefer its exact structured reason or linked finding.
   Supply an authored `display_summary` on the escalation product when those
   sources lack a short conflict statement.
   Do not ask the model to construct wire records, wire envelopes, hashes or structural
   metadata through stencil/reference/propose round trips. The host codec stages
   inline materials and derives exact mechanical identities from each issued packet.
   It never supplies missing professional conclusions or rewrites domain JSON.
5. Call `complete` with the invocation, exact raw semantic envelope and actual
   terminal tool capture. Raw capture, codec, encoded member returns and input
   identities remain traceable. The same Store admits valid independent members
   and quarantines invalid or stale ones, without repeating accepted jobs. Missing
   required evidence still prevents the affected output's acceptance or release.
   Staffing plans are reusable for unchanged assignments; plan replacement governs
   future grants without revoking earlier bounded grants merely for a preference
   change. Replacing an owner procedure cancels its affected dependent applicability.
   After an actual owning L0 decision changes the governing inputs, use `entry`
   for a lawful new current-basis root where needed. Preserve the explicit finite
   bounds; do not reinstate an unchanged cancelled basis or select an old PASS.
   Collect output according to the actual delivered role/tool ceiling. Choosers
   and nonfixing reviewers return message bodies for parent capture. Authors with
   Write/Edit may instead write their own artifact to authorized scratch inside
   the effective sandbox. The parent captures and stages the exact artifact
   bytes; a mutable file path is not the immutable material identity. Do not
   impose a universal response-only or no-file rule on authoring roles.
6. Continue eligible work through `next`. Recorded owner procedures mechanically
   instantiate ordinary local mandates and select eligible unconditional reviews;
   they do not invent model choices, answers or verdicts. Conditional, negative,
   conflicting or discretionary cases return to the actual owner. Existing adjacent
   gateways carry the reviewed interface to its receiving layer. No response or timestamp substitutes for current
   justification, governing selection, independent review or required L0 authority.

On resume, resolve the current physical call before advancing owner procedures or
issuing more work. Use the invocation identity and the actual host observation.

| Recorded state or host observation | Parent action |
| --- | --- |
| Issued and unexpired | Use the prepared intent for that invocation when the host can dispatch it. |
| Prepared without confirmed dispatch, or uncertain | Follow `next`'s `reconcile` result and inspect the native platform record using the invocation identity, task name and handle when present. Bind a confirmed start with `start` if the handle is still unbound. |
| Confirmed running | Follow `reconcile` with `observe-bound-invocation` and wait on the recorded handle for a new observation. |
| Confirmed running with an elapsed deadline | Inspect the native platform record for a terminal result or a supported stop observation. The elapsed deadline alone cannot establish termination. |
| Terminal body retained by the host before admission | Bind the observed start if needed, then submit the exact terminal body and capture through `complete`. |
| Returned | Continue with `next`. If delivery is retried, submit the identical body and capture to retrieve the original receipt and its head. |

Record an actual `not-dispatched` or `terminated` observation through `stop` to
close the corresponding unstarted or started call. Unknown outcomes retain
uncertainty and the existing reservation. Do not dispatch another call while
waiting for a new observation or disposition.

The retained body and capture preserve the host observation. Current Store
admission rules still apply at recovery, including grant expiry.
Late cancelled output remains history without semantic admission or a renewed
grant. Each member consumes its actual whole physical duration locally, while
the shared root is charged only once per physical invocation.
Pending physical requests retain their uncertainty and must not be repeated.

For a confirmed physical deadline with no observed result, include
`provider_reason: "deadline-expired"` and `output_observed: false` in the
terminal capture. Leave partial or late observed output outside this
classification. Codex records this distinction at the terminal App Server
observation. A local Claude CLI timeout leaves the remote result uncertain.
Two confirmed deadlines under the same assignment, phase, selection and
current input basis pause the affected local unit. The notice names both
invocations, observation times and broker bytes. An explicit operator extension
starts a new retry series while preserving the unused local time and prior
observations.

## Operational local timeout

An ordinary substantive qualification error is feedback, not permission to change
the result or weaken a guard. Retain the actual failed action, diagnostic and
exact affected record references in private evidence. If `next` stops at that
qualification boundary, inspect `checkpoint` readiness and the actual current
plan/receipts. Use the existing `issue_batch` operation only for a genuinely
eligible actual owner assignment and its current selection, then relay the exact
diagnostic to that owner as runtime feedback. The owner chooses whether an
explicit rework or reformulation is warranted; the parent never edits criteria,
business identifiers, observations or PASS. All ordinary ownership, applicability,
dependency and finite-grant checks still apply.

Readiness is an automation scheduling hint. After an actual substantive
qualification denial it may remain false with `owner_procedure_advances_or_waits`;
do not override that hint or restore routine bookkeeping model turns. Use the
actual chooser receipt/current plan, rather than inventing a choice from an empty
readiness selection. Ordinary explicit issuance must still establish a genuinely
eligible owner grant under the existing execution-right checks. This handoff is
for the captured qualification failure, not a general retry or a new scheduler.

Sweep `pause_due` first. An expired local window requires the operator's actual
operational extension or stop before new owner work; no old grant is revived.
This handoff is limited to substantive qualification feedback such as missing
required evidence. Corrupted history, invalid signatures, forged origin or an
integrity failure stops processing for investigation. Do not treat every proof
error as ordinary qualification feedback or add a catch-all retry.

`next` sweeps due active windows and includes `operator_notices`. It can still
offer eligible unrelated work; an exhausted unit remains paused. Without eligible
work, `paused` requests the operator's operational choice, not a signed business
decision or an automatic negative review. The checkpoint includes local unit IDs,
revisions, remaining time, stage and actual pending observations.

Before the next blocking native dispatch, read the checkpoint's `progress`.
It has one row per reached work item, layer and question, plus one integration
row per reached layer. Present stage and disposition with any wait reason and
next action. Keep candidate and review state separate from `result_ref`.
Only an owner-selected, currently governing answer appears as a question result.
Present its `display_summary` when present. Otherwise show the exact reference
and selection status. Use a literal excerpt only if the exact admitted text is
already available to the parent. Key notices by row identity and displayed facts.
Repeat a notice only when those facts change, even when the journal head has
advanced for another row. Keep the budget countdown separate from that comparison.

The parent can inspect or apply an explicit operator budget instruction through
the dedicated SABSA launcher with `--transport claude`:

```text
budget-status --session FILE --unit-id ID
extend-budget --session FILE --unit-id ID --expected-revision N --additional-ms MS --operator-instruction FILE
stop-budget --session FILE --unit-id ID --expected-revision N --target unit|task --reason TEXT --operator-instruction FILE
```

The instruction file contains the actual operator instruction; its exact bytes
are captured in CAS and bound to the ordinary controller event. It is not a new
business axiom, private key, signature or model-manufactured permission. A positive
extension makes the same iteration pending; its clock begins at the next actual
dispatch. Iteration/rework counts are unchanged. Do not silently extend, revive
expired contexts, clear pending effects or claim an unknown platform call ended.

## External human handoff

Always render the actual dossier before discussing signing readiness. Missing
keys do not hide conflicts or turn an ordinary information request into L0.
`prepare_human` accepts an explicit proposed change payload; it does not select
the human's answer. Without matching public enrollment it returns a readiness
gap and no signing package, message or fictitious signer.

When prepared, the package contains the exact unsigned message, intent and
operator request. The operator runs the existing `operator_actions.py sign`
tool in the host terminal using the package's exact `sign_command`. Display that
command inline with the actual decision request; do not leave the operator to
construct it from package metadata. Its default
key is `~/.local/share/jai-operator/private.pem`; the operator may append
`--key /another/private.pem` to select another location outside all agent-accessible
mounts. Installation offers confirmed creation but never enrolls public trust.
The agent never reads that key. Bind the actual public
receipt with internal `bind-human --package DIRECTORY --receipt FILE`; this
verifies and writes the exact proof/message without journal submission.

The operator then uses the package's exact `fabric.py submit` command and
`FABRIC_HOME` against the same journal. Never run a reserved authority command
on the operator's behalf or bypass its native hook denial. Resume from the
actual resulting journal state; a chat approval is not a signed receipt.


## Execution preferences and compact efficiency

New starts resolve the actual project execution profile once. Honor a session-only
selection by retaining the complete receipt and passing both
`--execution-profile NAME` and `--execution-context-policy VALUE` on new starts;
resumed engagements keep their captured mappings and context. A session-only
transition to workload must pass the previous receipt context to the profile
helper's `use workload --session --context-policy VALUE`; effective diagnostics
use `effective --session-profile NAME --context-policy VALUE`. Do not substitute
the persisted project profile for an active session override. `/jai-profile` / `$workflow-profile` manage these preferences
inside the conversation. Selection availability includes exact responsibility
preferences; local entities retain alternative workloads and the full catalogue.

Inspect prepared `context_controls`. Workers keep fresh bounded histories and
independent review. For `task-isolated`, use an actually supported native fresh-chat
facility once at new-task entry, before its first invocation; if unavailable,
report that main-chat reset was not performed. Repeated prepared context descriptors
are policy descriptions, not repeated reset triggers. Do not reset at internal
selection/work, review/rework or layer handoffs, or on cold resume of the same task.
New invocations are fresh; compatible batch members share one worker context.
A bound invocation continues in its existing worker and cold resume preserves its
actual handle. Never claim worker isolation cleared the parent chat. `manual`
requests no JAI compaction/reset and cannot disable the host's own automatic
compaction. Compaction preserves a summary; a new main chat replaces active turn
history while project instructions and durable state remain. These operations do
not reset journal state or budgets. The maintained context-boundary table explains
B0–B10 in `docs/configuration/execution-profiles.md#context-boundaries`. Claude effort must be loaded
from delivered agent frontmatter or passed through a supported native effort
parameter; report unsupported controls rather than silently dropping them.

After the actual task result, render only the host's `efficiency.table` compact
footer. The `efficiency` host operation and completion/checkpoint/next/close
responses expose measurements. Do not substitute a long report or interpret
worker completion as human acceptance. Inspect exact final output status before
final reporting. Analytics independently derive the current final outcome from
durable submitted final-result records and their governing qualification; a host
checkpoint or cold resume cannot erase a previously accepted result by omission.
`/jai-stats` / `$workflow-stats` show requested details. Uninstrumented retained
workflows report metrics unavailable instead of manufacturing an execution record.


## Professional model prerequisites and actual routing

Use prepared routing_observations to distinguish the named profile preference
from the exact selected workload/model/effort; observed served backend identity
remains unknown. Selection chooser turns are not role-profile deviations. A
profile asterisk in the compact footer means actual captured work routing differs;
it does not prove or waive a professional prerequisite.

A live SABSA AI review must pass professional_review.py's retained different-model
prerequisite. The kernel checks the exact candidate's immutable producer choice
at review selection, new review work admission and new assessment registration.
Use its inline help: reselect a compatible explicit reviewer model for the SAME
pending assignment, preserving the candidate and remaining allowance. Different
effort on the same model is insufficient. Alternatives are declared by the captured
registry/profile, not observed account availability. When no compatible explicit
model exists, keep the review pending and present the actual owner/deployment
reconfiguration route; a future-run profile switch cannot alter this pinned run.
Never infer a model identity from a deterministic process label or invent actual
host controls. Existing physical-context and actor separation still apply.

## Task intent and completion

Resolve the intended product and its receiver before starting governed SABSA. Use the
calling workflow's declared result and the installed content specification
catalogue. For a registered final product, prepare the existing private task
file as a JSON object with `protocol: "jai.layered-task/1"`, `task` containing
the exact user request and `result` containing the registered `contract_id`
and its `context` object. Use an empty context object when the registered
specification requires no selected context values. Pass this file through
the normal `--task` argument on either provider. The runtime resolves and
enrolls the specification before dispatch and checks the actual L6 material.

Preserve operator-supplied criteria. If the task specifies a decision or an
actionable deliverable, record the receiver, intended decision or action,
and observable properties of a usable product in the parent-owned criteria
file. Use `--criteria` on either native start path.
Derive the criteria from the request and its constraints. Keep professional
conclusions for the assigned roles. The independent reviewer must locate
the decision or action, its basis, material conditions and the responsible
next owner in the exact result. Treat a material answer that requires
inference as a located finding and verify the affected product after rework.

Use `result: null` for governed SABSA requests whose intended outcome has no applicable
registered content specification and keep the concrete deliverable and its
acceptance criteria in the mandate. Determine the intended product from the
workflow and the request before dispatch. When multiple registered products
remain materially plausible, clarify the intended deliverable before starting.
The parent prepares the task file internally. The operator provides the
ordinary task and any decision about its intended outcome.
