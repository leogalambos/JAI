---
name: sabsa-library
description: "Prepares, creates, updates, reviews and improves a SABSA security architecture library: business drivers, measurable business attributes, risks and opportunities, control objectives, domains, logical services, physical mechanisms, components and service-management operations, every element traced to the business. sabsa-architect writes entries, sabsa-reviewer checks traceability and measurability and judges quality, and suggestions come ranked with the next concrete step. Use for 'build a SABSA architecture for…', 'update our SABSA library', 'review our security architecture against SABSA', 'what is missing from our attribute profile', or traceability and coverage questions."
allowed-tools: Read, Grep, Glob, Bash, Task, Agent
---

# SABSA library

> **Agents named here** are subagents: delegate them through the active provider's operator/delegation mechanism — `research-analyst`, `sabsa-architect`, `sabsa-reviewer`.

`tool-tier: orchestrate` (`Read, Grep, Glob, Bash, Task, Agent`) · `version: 1.2.0`

You orchestrate work on a SABSA library — a folder of one-file-per-element entries, laid out by SABSA layer.
`references/structure.md` defines every element and field. The tool:

```bash
# `sabsa` below means:   python3 ~/.ai/it-role-house/tools/sabsa.py   (write it out in full; never store it in a shell variable)
sabsa init <lib> --name … --organisation … --scope … --owner …      # creates 00-sources/ for client material
sabsa metamodel                                                   # active declarative element contract
sabsa authoring-contract <manifest> <cell-id> [--section NAME]      # scoped normative guidance
sabsa compile-authoring-contract <manifest>                       # private governed SABSA enrollment input
sabsa check-authoring-record <manifest> <cell-id> <record.json>      # actual envelope schema check
sabsa input-gaps <lib> [--assessment FILE] [--record] [--continue-without ID] [--json]
sabsa new <lib> <type> --title "…" [--set f=v]                     # type list comes from the metamodel
sabsa check <lib>      sabsa suggest <lib>      sabsa trace <lib> <ID>      sabsa report <lib>
sabsa view <lib> <realisation|assurance|policy|trust|roadmap>       # typed relation views
sabsa lifecycle <lib> [ID]     sabsa lifecycle-set <lib> ID ...         # current/transition/target + lifecycle
sabsa overlays <lib>           sabsa overlay-init <lib> --id ...       # external framework mappings
sabsa reuse <lib>              sabsa reuse-add <lib> ALIAS PATH        # cross-library reusable architecture
sabsa documents <lib>                                                   # specialised generated document views
sabsa matrix <lib>     sabsa sources <lib>      sabsa questions <lib>    sabsa migrate <lib>
sabsa approve <lib> --by "<owner/person>" [--note "decision reference"]    sabsa approval <lib>
sabsa document <lib> --out <lib>/ARCHITECTURE.md      (or .docx, .html; see references/templates.md)
sabsa template <lib> [--init | --fields | --check FILE]
```

## Selected authoring standard

When the operator selects an authoring standard, run
`sabsa authoring-contract <manifest> <cell-id>` for each affected cell before
assignment. Repeat `--section` to retrieve only the sections needed for the
current responsibility. Keep the exact selected contract sections with the
private working evidence and reuse them for authorship, review and rework.
Record the selected version and resolve any change before applying the new
standard. Select only affected coordinates. Follow the ordinary library
procedure when no authoring standard was selected.

New governed engagements automatically enroll the versioned JAI SABSA Baseline
Delivery Profile. It assesses all 36 cells and supports applicable full and partial
artefacts, justified exclusions and explicit gaps using exact source references.
For an additional selected standard, the parent runs
`sabsa compile-authoring-contract <manifest>` and captures the JSON to private
scratch with the same confidentiality scope as the standard. Pass that file to
dedicated SABSA start using `--authoring-contract`. Resume uses the already captured
contract in its existing engagement. The operator supplies the selected
standard locator and the task. The parent handles the compilation and capture.

For prepare, establish actual scope, authority, applicable obligations and
baseline using the engagement guidance. For create or update, turn the
selected cell's assignment into a project-specific question and require the
applicable named artefacts, field coverage, source trace, applicability
dispositions, owned gaps and evidence. Identify the actual version of each
relevant input. Treat candidate sources as discovery routes and schedule using
confirmed prerequisites. Keep the existing typed library elements and links.

For a selected standalone library authoring standard, run
`sabsa check-authoring-record <manifest> <cell-id> <record.json>` against
the actual standard-specific record. The check resolves the selected common
schema locally and reports structural conformance. For the dedicated governed
baseline, `sabsa_baseline.py check CELL RECORD` provides an isolated structural
check; the native Store validates the actual baseline answer envelope and any
selected extension against its enrolled contract. Assess the exact candidate
during review. Have the independent reviewer inspect the
actual baseline, cross-cell reference closure, provenance, gate coverage and
the substance of applicability, evidence and verification claims. Include
any structural or semantic findings in the existing review procedure.
The ordinary owner approval covers the library snapshot under its existing
procedure. A standard-specific approval claim requires separately verified
scope and exact evidence. Report the contract assessment and the library
approval status separately.

## Input readiness and partial delivery

For `/sabsa input-gaps <library>`, use the operation's actual project scope and
requested outcomes. Inspect the authorized intake and available record evidence,
using `sabsa sources` to locate library material. For affected cells, read the
selected standard's inputs, deliverables, templates and schema sections. If no
standard is selected, use the ordinary library matrix and metamodel. Compare
each actionable input requirement against actual evidence and its authority.
Mark it `missing` when the reviewed evidence establishes an absence, `unknown`
when availability or applicability remains unresolved, `available` when the
evidence satisfies the requirement, and `not-applicable` only when scoped
evidence supports exclusion. Typical source suggestions guide discovery.
Only confirmed creation prerequisites become output graph edges.

Keep a private assessment with top-level `format: jai.sabsa-input-gaps/1`,
`scope`, `inputs` and `outputs`. Each input has `id`, `needed`, `owner`,
`acceptable_source`, `state`, `basis` and `consumers`. Identify the exact
evidence inspected, its version or observed coverage, and why it does or does
not meet the need in `basis`. For a consumer, supply `output` and an `effect`
of `creation` or `approval`. Each output has `id`, `cell` (L1.1 through L6.6),
`artifact`, `field` (null for a whole artefact), `prerequisites` (output IDs)
and `required_for_approval` (boolean). For a missing required field that cannot
be represented under the applicable schema and dispositions, declare the whole
artefact as creation-blocked. Use field-level omission only where a valid
partial artefact and truthful disposition are possible.

Run `sabsa input-gaps <library> --assessment FILE --json` and present the missing or
uncertain inputs with owners, acceptable evidence, dependent cells and artefacts,
including transitive creation effects and approval blockers. Report independent
work separately. The inspection is read-only. The parent prepares the structured
assessment for this command. Keep the exact assessment and the report's
`source_basis` in private working evidence while waiting for the decision.

On the operator's instruction to continue without selected inputs, add
`--continue-without ID` once per chosen input to record the decision. Review
the current local and external evidence again if it changed since presentation.
A fresh assessment can be recorded with `--assessment FILE --record`, including
when it resolves all earlier gaps. Add only the operator's current continuation
choices when replacing the assessment. Repeating decisions for the same current
assessment retains previous choices. The report remains private project work. Pass the preview token as
`--expect-source-basis SHA256` for each action based on a displayed report,
including a refreshed assessment. If the local basis changed, review again
before presenting or recording a decision.

Before create or update, read any recorded plan using
`sabsa input-gaps <library> --json`. Give the architect the current output
dispositions and proceed with independently ready work. An omitted artefact is
left unwritten and listed as deferred. An omitted field is absent with its
supported schema disposition. If other gaps still block an output, leave that
output pending and return its concrete blockers. If new material gaps appear,
review them and record updated decisions for the affected scope. Preserve
prior artefacts and their exact version history. Report any incomplete matrix
coverage and gate effects. The ordinary approval command still checks recorded
approval blockers and the existing library checks. Continued authoring grants
no gate waiver.

## The five activities

| Activity | Steps |
| --- | --- |
| **Prepare** | See *From client material to an architecture* below. |
| **Create** | Build in **dependency order**, not a misleading strict layer sequence: drivers → attributes → risks/opportunities → objectives → strategies/domains/trust/decisions → policies/entities/information flows/services → mechanisms → standards/components → measures/evidence/operations/exceptions/roadmap. The 3.2 metamodel is declarative; validate each dependency stage and then review/render by SABSA layer. Scaffold entries with `sabsa new`. |
| **Update** | `sabsa trace <lib> <ID>` first: it lists every element that depends on the one changing. For architectural evolution also inspect `sabsa lifecycle <lib>` so current/transition/target relationships remain explicit. Dispatch `sabsa-architect` with the change and the impact list; each dependent is updated or explicitly confirmed unaffected. Then review. |
| **Review** | Dispatch `sabsa-reviewer` with the library and a ledger name. It runs `check`, `suggest` and `report`, judges whether elements are right and not just present, and records findings. Rework with `sabsa-architect`, verification by `sabsa-reviewer`, until `findings.py status` is COMPLETE — the same bounded loop as `library-lifecycle`. |
| **Suggest** | `sabsa suggest <lib>` gives the structural gaps, ranked: integrity, measurability, coverage, the assurance loop, matrix cells. Dispatch `sabsa-reviewer` to add judgement: which gaps matter for this organisation, and what to do about each. |

## From client material to an architecture

This is the usual way in: a project, some information about the client or the environment, and a SABSA
architecture to produce.

1. **Initialise** the library inside the project: `sabsa init <project>/sabsa --name … --organisation … --scope … --owner …`.
2. **Intake.** Everything known goes into `<lib>/00-sources/` as text files: the brief or RFP, meeting notes,
   the client's website or annual report, organisation chart, regulatory context, existing architecture and
   policies, incidents. Convert PDF and Word files to text first. Ask the user what exists; do not invent material.
3. **Public context.** Dispatch `research-analyst` for what the material implies but does not say — the
   regulations that apply to this sector and country, the threats typical of it — with citations. Have
   `sabsa-architect` save the result as `00-sources/research-<topic>.md`, so it can be cited like the rest.
4. **Drivers.** Dispatch `sabsa-architect` with the sources to propose business drivers. Each cites the file and
   section it comes from and states its basis: `stated` (the client said it), `inferred` (follows from what
   they said, the reasoning in the entry), or `assumed` (needed, but not supported by the material).
   `sabsa check` makes a `stated` or `inferred` driver without a source an error.
5. **Build element dependencies, then complete each layer's six questions.** Create elements in the dependency order above; then for every SABSA layer, Contextual through Service Management:
   - the layer's elements, as in *Create* — for the Contextual layer drivers and risks; Conceptual, the
     attribute profile (each attribute with metric, measurement and target), control objectives and domains;
     Logical, policies, entities, privilege profiles, information flows and services; Physical, mechanisms; Component, standards and components; Service Management, measures, evidence, operations, exceptions and roadmap;
   - **its six matrix cells**: `matrix/<layer>-what|why|how|who|where|when.md`. Each states its question; the
     architect writes the answer for this client, citing `source` and `basis`, or sets `status: not-applicable`
     with a `reason`. Narrative cells remain for client-specific synthesis, and typed artefacts promote the most assurance-critical concepts to first-class typed artefacts. Use prose only for context that genuinely has no reusable typed representation; the matrix is a view, not the primary system of record.

   `sabsa check` clean and `sabsa matrix` reviewed after each layer. When the work distinguishes baseline, interim and target architecture, classify typed elements with `horizon: current|transition|target|reference`, record lifecycle state, connect target elements to same-type `predecessors`, and cite RM roadmap items in `transition_items`.
6. **Review** with `sabsa-reviewer` against the SABSA criteria (`criteria.py show <lib>`).
7. **Deliver:**
   - `sabsa document <lib> --out <lib>/ARCHITECTURE.md` — the complete architecture document, generated from
     the library, so the document and the library cannot disagree: every layer, every one of its six questions
     with its answer and the elements in it, the attribute profile, traceability, the matrix and the open
     questions. It carries a DRAFT banner until `check` has no errors or warnings, all 36 questions are settled, and the current snapshot has a valid owner approval. After review, the owner runs `sabsa approve <lib> --by ...`; `sabsa approval <lib>` proves whether later edits have invalidated it.
   - **In the client's structure or style:** `sabsa template <lib> --init` copies the default into
     `<lib>/templates/` to edit; a client's own template (Markdown, HTML, any text format) goes there too; their
     Word design goes in as `<lib>/templates/reference.docx` and styles `--out …docx`. See `references/templates.md`.
   - `sabsa questions <lib>` — every assumption written as a question for the client. With a potential client,
     this list is often the most valuable output: it is the agenda for the next meeting.
   - `sabsa sources <lib>` — which material was used, and which was not.
   - `sabsa documents <lib>` — the available specialist views. Use policy/trust/information/service/component/current/target/transition/framework/reuse views instead of creating independent hand-maintained deliverables.
   - `sabsa overlays <lib>` — mappings to external frameworks. Store identifiers and mappings; never silently reproduce licensed framework text.
   - `sabsa reuse <lib>` — shared/reference libraries and their approval state. References are namespaced (`enterprise:PL-001`); reused source snapshot changes deliberately invalidate downstream approvals.
8. **Iterate.** When the client answers, add their answers to `00-sources/`, change each answered element's
   basis to `stated` with the new source, and run `sabsa trace` before changing anything that others depend on.

## Rules

- Never present an assumption as a fact. Every driver and attribute says what it rests on; the document shows
  the basis of every element, and the open assumptions are listed as questions.
- Every element traces upward to a driver through **typed business-parent relations** declared in the metamodel; lateral relationships never substitute for justification. An attribute without a metric, measurement and target is an error. Prefer first-class `ME` measures and `EV` evidence to close the operational assurance loop; legacy `SO` operations remain supported for 3.0 libraries.
- Treat current/transition/target as an explicit architecture axis, not prose. `lifecycle_state` describes maturity/operation; `horizon` describes architectural time. Do not conflate the two.
- External frameworks are overlays on the SABSA model, not a second architecture database. Map requirement identifiers to typed elements/evidence/roadmap/exceptions and keep authoritative framework content at its licensed source.
- Prefer cross-library reuse for enterprise/reference policies, standards, strategies and other stable architecture instead of copying them. Reuse is namespaced, source-approval-aware and snapshot-bound.
- The architect writes, the reviewer checks, the owner approves. A text `status: approved` is not release authority: final approval is the hash-bound `.sabsa/approval.json` created by `sabsa approve` after a clean review. Any architecture-input edit invalidates it.
- SABSA is the SABSA Institute's framework. Its attribute taxonomy is not reproduced here; use the
  organisation's own definitions or its licensed material.
- For architecture decisions requiring governed justification, retain the exact
  library snapshot, report, criteria, findings and unresolved assumptions as
  evidence. Use the canonical `governed-sabsa` skill and its
  `references/domain-handoff.md` native Gen2 handoff. Standalone library commands
  and owner approvals remain available; they do not substitute for current Gen2
  justification, human acceptance or release. The parent handles runtime details;
  the user does not author bootstrap JSON.


## Required model prerequisite before ordinary native delegation

The retained SABSA different-model requirement applies to ordinary bounded work
as well as governed delivery. Do not force ordinary work into six layers to run
this check. Before dispatching a native SABSA author/reviewer pair, the parent must
know and pin the actual explicit author and reviewer provider/model/effort controls.
Use the shared read-only helper internally:

```text
python3 ~/.ai/it-role-house/tools/professional_review.py --project PROJECT --profile PROFILE --author-provider PROVIDER --author-model AUTHOR_MODEL --author-effort AUTHOR_EFFORT --reviewer-provider PROVIDER --reviewer-model REVIEWER_MODEL --reviewer-effort REVIEWER_EFFORT
```

Use the actual project and declared class/profile mappings. These placeholders
are filled by the native parent, not by the user. Keep the authored candidate and
actual requested author controls, then recheck the pair before each review if the
planned controls changed. A different effort on the same model does not qualify.
`inherit`, unknown controls or an unavailable compatible model are blocking
prerequisites: show the helper's inline facts, registry-declared alternatives and
ordinary native-model reselection step. Do not invent a governed assignment,
select_execution decision or journal for this ordinary route. Run the check again
with the actual alternate model before dispatching the pending review.

A model profile expresses preferences and cannot waive this requirement. If a
compatible alternative differs from the preference, report the actual choice.
The helper checks supplied explicit controls; the parent must actually use them.
If the host cannot expose or pin those controls, stop and explain that concrete
capability barrier. Neither this contract nor the helper is an OS interception of
arbitrary provider calls or proof of the served backend model. Human-authored or
explicitly model-free inputs must not be assigned an invented AI producer model.
