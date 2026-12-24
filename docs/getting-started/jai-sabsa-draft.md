# JAI SABSA Draft

Sherwood Applied Business Security Architecture (SABSA) is a method for
connecting security architecture to business objectives. It examines six
questions (what, why, how, who, where and when) at six levels of design and
management. JAI SABSA Draft helps you develop and revise the resulting 36
architecture cells through ordinary AI chat.

**DRAFT / INCOMPLETE — NOT GOVERNED**

Choose this optional product when you want a structured architecture draft
that can be saved and resumed. JAI Lite offers general professional advice
and workflow guidance. SABSA Draft adds an explicit engagement, a canonical
cell dependency model, candidate outputs, advisory reviews, recorded issues
and portable checkpoints. A governed JAI installation adds enforceable
assignments, independent review and formal human authority.
[Compare deployment options](deployment-options.md).

## Get started

The two platform-specific ZIPs use the same canonical professional references,
SABSA workflow, draft checker and portable checkpoint format. Choose the
platform where you work.

{{ JAI_SABSA_DRAFT_PACKAGES }}

JAI 26.12.5 included the original preview source and generator. Its public
installation assets contained neither SABSA Draft ZIP. Starting with version
26.12.6, check the matching release's **Assets** for separately qualified
platform distributions. Verify downloads against `jai-release-<version>.sha256`
and obtain manifests and provenance from the shared verification archive.
Version 26.12.6 includes the separately qualified ChatGPT Work distribution.
The Claude layout remains available for offline source export pending its
independent distribution qualification.
[JAI Releases](https://github.com/leogalambos/JAI/releases) ·
[Verify a download](../reference/versioning.md#verify-a-download).

A technical operator can generate either development ZIP offline from the
matching source without installing native JAI. Use a POSIX filesystem on Linux
or macOS, or Windows Subsystem for Linux (WSL), with the
[local source-export prerequisites](chatgpt-lite.md#export-from-the-standard-jai-archive):

```bash
./install.sh --export-jai-sabsa-draft "$HOME/jai-sabsa-draft-chatgpt" --sabsa-draft-target chatgpt
./install.sh --export-jai-sabsa-draft "$HOME/jai-sabsa-draft-claude" --sabsa-draft-target claude
```

Use a fresh destination with an existing parent directory. The exporter writes
the ZIP, its checksum, manifest and provenance envelope. Ask that operator for
the development ZIP and its checksum. Compare the checksum using a trusted local
file-verification tool available to you.

### Install in ChatGPT Work

Keep the `-chatgpt.zip` file intact and use private plugin installation in your
eligible account. Check the [ChatGPT plugin and account requirements](provider-access.md#plugins-and-mcp-connections).
In ChatGPT Work, open **Plugins → Add ZIP file** (or the administrator's private
plugin upload control), then select the `jai-sabsa-draft` skill explicitly in a
new conversation. For provider upload controls see
[JAI Lite Modular](jai-lite-modular.md#import-in-chatgpt-work).

### Install a custom skill in Claude

Keep the `-claude.zip` file's single named skill folder intact. Check the
[Claude account and skill requirements](provider-access.md#claude-subscriptions).
Use **Customize → Skills → + → Create skill → Upload a skill** or the newer
**Plugins → Add → Upload plugin** control for a custom skill folder, where
available. Enable `jai-sabsa-draft` and select it for an advisory task.
[Claude custom skill installation](jai-lite-modular.md#import-a-custom-skill-in-claude).
The layout has passed offline packaging checks. Actual SABSA Draft import and
workflow interoperability in Claude remain unobserved.

The skill and its references must be accessible to your chat. A compatible
host with access to Markdown and JSON references can follow the text-only
workflow. Optional packaged Python tooling can initialize the checkpoint,
calculate eligible steps, select cell context, update draft state and check
its integrity if the host offers script and file access. The chat workflow
requires no MCP server, local execution carrier, signing tools or API key.

Check the [provider account and permission requirements](provider-access.md)
for private plugin or custom skill uploads. An owner-operated observation of
the private ChatGPT Work development plugin demonstrated import, reference
access and selection, dependent cell progression, advisory conflict resolution,
portable checkpoint continuity in a fresh conversation, evidence-only native
transfer and refusal of formal governed acceptance and release.
The exported checkpoints passed deterministic offline validation. The model
identity and host execution traces were unavailable. Actual host script
execution, strict schema-constrained generation and independently isolated
review remain unverified. The Claude custom skill layout is verified
offline. Actual custom skill import remains unobserved. Workflow
interoperability in Claude, Microsoft Copilot and ordinary ChatGPT Chat
remains unverified. The observation applies to the exact development
distribution and surface used.
Provider usage and billing terms apply to the AI work.

## Start an architecture engagement

Select the skill, then describe your organisation or project, its objectives,
constraints, stakeholders, operating environment and the intended result.
Provide the applicable architecture and security standards, their exact
editions and any relevant documents you are authorised to use. The skill
contains JAI's original canonical methodology references. You may need to
supply additional authoritative standards and evidence. Ask the assistant
which exact passages it requires. An interpretation by the AI is draft
material, and a missing authoritative requirement should be recorded as a gap.

The source build includes the separately versioned
[JAI SABSA Baseline Delivery Catalogue](../reference/sabsa-baseline-delivery-catalogue.md)
as scoped cell guidance. Assess the relevance of each potential artefact to
the agreed purpose and available information, then produce or reuse the
supported content. A partial artefact can be valuable during discovery and
design. Record unavailable information, assumptions, proposed decisions and
material gaps explicitly. A design proposal remains distinct from an
observed implementation result. The standards reference identifies the
profile version and digest, and the checkpoint matrix binds the exact
source digest to its own versioned identity.

Try this prompt:

> Use JAI SABSA Draft. Start an engagement for a regional retailer moving its
> customer portal to a managed cloud platform. Scope it to identity, customer
> data and service continuity. Ask me for the relevant standards and evidence,
> propose a compact engagement summary and show the eligible first cells.

Review the proposed scope and selected standard versions. The assistant
should show a compact progress index for the 36 cells and identify the
eligible next work. Keep the summary short and store detailed candidates and
evidence separately when your chat can handle files.

With local script execution, the assistant can send only the engagement
metadata and professional phase result to the packaged checkpoint script.
The script supplies cell revisions, dependency pins, statuses and checksums
from validated state. The assistant can then request progress or the exact
cell context from the saved checkpoint. These operations are covered by
offline tests. Actual script execution within a chat host remains unobserved, and
professional review remains advisory. On text-only hosts, the instructions
ask the model to follow the schema. Strict schema-constrained generation
requires a supported host interface. Prompts alone cannot enforce the schema.

## Develop individual cells

Ask for a cell by layer and question or by its displayed identifier. You can
request a related group. The assistant should process eligible cells in
bounded steps, load only their contracts and dependencies, and ask before
continuing if required information is absent. Independent eligible cells
can be addressed separately. Dependencies and handoffs connect the layers.

> Draft the contextual “what” cell. Show the draft criteria first, then the
> candidate business asset and information scope, with evidence references.

> Show which contextual cells are eligible now. Work through the eligible
> “who” and “where” cells one at a time and show the handoff requirements.

The setter phase proposes draft criteria and the bounded cell assignment.
The author phase develops a candidate from the relevant inputs. The reviewer
phase checks the candidate against the draft criteria and identifies missing
or conflicting evidence. Each phase is advisory work in your AI session.
Use the selected cell's baseline full and partial content, validation
considerations and through-life management activities as guidance. A local
checkpoint check establishes its format and dependency-state integrity.
Native governed artefact validation, independent semantic review, approved
scope acceptance and release require the native governed runtime.
The session should mark its outputs **DRAFT / INCOMPLETE — NOT GOVERNED**.
After all six cells of a layer are reviewed, record their integrated advisory
handoff before starting the adjacent layer. Revisions identify affected
dependencies and handoffs for reevaluation. Keep unresolved material conflicts
visible and pause the affected progression until their disposition is recorded.

## Review, resolve issues and revise

> Review the candidate against its draft criteria. List gaps, contradictions
> and the exact evidence needed. Pause affected work if the constraints conflict.

When a finding requires your judgement, ask the assistant to show the issue,
options and consequences. Record your choice as an unsigned advisory user
decision, with the rationale. For example:

> Record my decision to prioritise the 24-hour recovery objective. The business
> owner has yet to confirm the proposed 4-hour service objective. Revise the
> affected draft and show any cells whose input has changed.

You can ask for advice in a different conversation or provider. Transfer the
relevant candidate, criteria and supporting evidence. This provides additional
advisory scrutiny. Verified independent review requires governed assignments
and isolated execution contexts with recorded evidence.

## Save and resume

A checkpoint is a structured file using JavaScript Object Notation (JSON).
It contains the current draft state and the references needed to resume it.
Keep your saved files in your own storage. The standalone draft capability
does not provide automatic durable server persistence.

> Export my engagement as a portable JSON draft checkpoint. Include the scope,
> standard versions, cell status, draft candidates, review findings, unresolved
> issues, decisions, dependencies, evidence references and revision information.

Download or copy the checkpoint into a file such as `draft-state.json` and
save the referenced evidence and candidate files alongside it when needed.
Keep earlier revisions so you can recover if a transfer fails. Store sensitive
architecture information in an appropriate location and check your provider's
data handling controls before uploading it elsewhere.

In another conversation, activate the same skill and supply the checkpoint,
source inputs and required evidence. Try:

> Inspect this saved draft checkpoint using the matching JAI SABSA Draft
> capability. Check compatibility, missing or changed inputs and conflicts.
> Show me its progress and the next eligible cell before continuing.

If deterministic tooling is available, the assistant can check structure and
checksum locally. Ask for the actual result of that operation. A technical
operator can also verify the exported file offline using the helper and matrix
from a trusted copy of the exact matching package. From its extracted skill
directory, run:

```bash
python3 scripts/sabsa_draft_state.py validate references/matrix.json draft-state.json
```

With text-only access the assistant can inspect the structure and report
issues. A text-only export uses a null checksum and the assistant must label
an import unverified and ask you to review it explicitly before continuing.
A checksum aids integrity checking. A trusted comparison or calculation is
required before claiming that it passed. A valid checkpoint remains untrusted
draft evidence. Incompatible, structurally invalid or damaged checkpoints
require a corrected, compatible checkpoint. The validator rejects these
inputs before continuation. Unresolved material conflicts remain in valid
checkpoints and affected draft progression requires a recorded advisory user
decision.

Transfer preserves the draft information and its recorded dependencies,
provenance and revision. Source and evidence files may need to be supplied
again. The previous conversation's implicit context, provider-specific
state, independent review assurance and formal authority are unavailable in
this portable checkpoint. Unchanged draft material can be reused after the
inputs and dependency basis are checked.

## Worked example — payment dispute service

Consider the fictional Cedar Bank, a small regulated retail bank. The service
receives payment dispute submissions, stores the disputed payment reference
and case evidence, and records the agent's decision and timestamp in a dispute
audit record. Use synthetic evidence and an original user-supplied authoring
standard called Cedar Bank Draft Criteria, version 1. Its contextual criteria
require traceable asset identification, measurable business attributes and
explicit disposition of material conflicts. They assert no actual legal
or regulatory requirement.

1. Select the skill, initialize an engagement and draft `L1.what` (`L1.1`),
   contextual business assets and information. Record the inventory and
   its evidence, exclusions and unknown operating facts. Review it in the
   advisory phase and record its handoff.
2. Draft `L1.why` (`L1.2`), contextual business drivers and qualities, using
   the exact reviewed `L1.what` revision. The fictional Privacy Lead requires
   deletion of every copy of the complete dispute audit record within 24
   hours after closure. The fictional Compliance Lead requires preservation
   of that same complete record, unaltered and retrievable, for seven years
   after closure. Both requirements refer to the same asset. The simulated
   reviewer should identify the incompatible thresholds and pause the cell.
3. Give an explicit unsigned advisory decision to retain the complete audit
   record for seven years for dispute accountability. Record that the original
   privacy requirement must be revised for this record, with its trade-off
   and unverified regulatory applicability. Save the checkpoint with this
   decision, original requirements and pending revision.
4. Open a new conversation, select the same skill and upload the checkpoint
   and unchanged synthetic inputs. After inspection or validation, ask the
   assistant to revise and review only `L1.why`, preserving the earlier
   `L1.what` work and its revision. Export the updated checkpoint.

The owner-operated ChatGPT Work development observation followed this
two-cell progression. Offline validation established the unchanged
`L1.what` revision and the subsequent revised `L1.why` draft, including the
recorded conflict and advisory decision. The assurance classification stayed
**DRAFT / INCOMPLETE — NOT GOVERNED**. The other 34 cells were outside the
observed workflow's scope.

## Move toward governed work

Native JAI can receive the source inputs, draft candidates and supporting
evidence as untrusted evidence. Ask for an evidence-only handoff and save the referenced source documents
with it in your authorized native project workspace. Start a new governed
engagement using `$workflow-sabsa` in Codex or `/sabsa` in Claude Code on a
supported installation. State the intended scope, exact authoring standard
and version, and identify the draft evidence files for evaluation. A governed
engagement starts with its own authoring standard, scope, assignments,
input checks, independent reviews and verified human authority decisions.
Formal approval, native capture identity, lifecycle acceptance, assurance
results and release authorization require that governed process. Draft
progress gives no formal approval or certified compliance.
[Start a governed engagement](../using/layered-engagement.md) ·
[Governed architecture workflow](../reference/sabsa-delivery-profile.md) ·
[Human authority](../operations/human-authority.md).

## Update or remove the skill

Save the portable engagement checkpoints and supporting source material in
your own storage before replacing or disabling the skill. Verify the
replacement ZIP and use your provider's skill or plugin manager
to replace the installed copy. Use the original matching matrix to validate
existing checkpoints. An incompatible matrix requires fresh evaluation of
the retained draft inputs. Remove the skill through the same provider
manager. Delete the locally generated ZIP and its checksum if you no longer
need them, keeping engagement checkpoint and evidence files according to
your retention requirements.
