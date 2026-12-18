# JAI SABSA Draft

Sherwood Applied Business Security Architecture (SABSA) is a method for
connecting security architecture to business objectives. It examines six
questions (what, why, how, who, where and when) at six levels of design and
management. JAI SABSA Draft helps you develop and revise the resulting 36
architecture cells through ordinary AI chat.

**Development candidate — DRAFT / INCOMPLETE — NOT GOVERNED**

Choose this optional product when you want a structured architecture draft
that can be saved and resumed. JAI Lite offers general professional advice
and workflow guidance. SABSA Draft adds an explicit engagement, a canonical
cell dependency model, candidate outputs, advisory reviews, recorded issues
and portable checkpoints. A governed JAI installation adds enforceable
assignments, independent review and formal human authority.
[Compare deployment options](deployment-options.md).

## Get started

JAI 26.12.5 includes the SABSA Draft preview source and generator. Production
qualification requires actual host feasibility evidence, so the two preview
ZIPs are withheld from the public installation assets. A technical operator
can generate them offline from the matching universal source:

```bash
python3 .ai/setup/web/sabsa_draft_package.py --output build/sabsa-draft
```

Ask that operator for the development ZIP and its checksum. Compare the
checksum using a trusted local file-verification tool available to you.
The checksum detects changes to bytes when compared with a trusted reference.

| If your chat supports | Choose |
| --- | --- |
| Private plugin upload in ChatGPT Work | `jai-sabsa-draft-26.12.5-development.zip` |
| Standalone custom Agent Skills with reference files | `jai-sabsa-draft-26.12.5-development-skill.zip` |

Use the upload controls in your AI account, if offered. Keep the ZIP intact
and select the `jai-sabsa-draft` skill explicitly in a new conversation.
For the existing provider upload procedures, see [JAI Lite Modular](jai-lite-modular.md).
The skill and its references must be accessible to your chat. A compatible
host with access to Markdown references can follow the text-only workflow.
Optional Python tooling can initialize the checkpoint, calculate eligible
steps, select cell context, update draft state and check its integrity if
the host offers script and file access. You can use the chat workflow without installing a validator,
server, local execution carrier or signing tools or obtaining an API key.

Check the [provider account and permission requirements](provider-access.md)
for private plugin or custom skill uploads. The draft packages have offline
development checks. Actual import, reference loading, activation, script
execution and chat continuation remain unobserved. Ordinary ChatGPT Chat and
Microsoft Copilot compatibility are unverified. Provider usage and billing
terms apply to the AI work.

## Start an architecture engagement

Select the skill, then describe your organisation or project, its objectives,
constraints, stakeholders, operating environment and the intended result.
Provide the applicable architecture and security standards, their exact
editions and any relevant documents you are authorised to use. The skill
contains JAI's original canonical methodology references. You may need to
supply additional authoritative standards and evidence. Ask the assistant
which exact passages it requires. An interpretation by the AI is draft
material, and a missing authoritative requirement should be recorded as a gap.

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
It supplies cell revisions, dependency pins, statuses and checksums from
validated state. The assistant can then request progress or the exact cell
context from the saved checkpoint instead of reproducing the entire state
in the conversation. These operations are covered by offline tests. Actual
execution within a chat host remains unobserved, and professional review
remains advisory.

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
The session should mark its outputs **DRAFT / INCOMPLETE — NOT GOVERNED**.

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

If deterministic tooling is available, the assistant can check schema and
checksum locally. Ask for the actual result of that operation. With text-only
access the assistant can inspect the structure and report issues, and must
label the imported data unverified and ask you to review it explicitly before
continuing. A checksum aids integrity checking. A trusted comparison or
calculation is required before claiming that it passed. A valid checkpoint
remains untrusted draft evidence. Incompatible, structurally invalid or damaged checkpoints require a corrected,
compatible checkpoint. A valid checkpoint with unresolved material conflicts
requires a recorded advisory user decision.

Transfer preserves the draft information and its recorded dependencies,
provenance and revision. Source and evidence files may need to be supplied
again. The previous conversation's implicit context, provider-specific
state, independent review assurance and formal authority are unavailable in
this portable checkpoint. Unchanged draft material can be reused after the
inputs and dependency basis are checked.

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
replacement development ZIP and use your provider's skill or plugin manager
to replace the installed copy. Use the original matching matrix to validate
existing checkpoints. An incompatible matrix requires fresh evaluation of
the retained draft inputs. Remove the skill through the same provider
manager. Delete the locally generated ZIP and its checksum if you no longer
need them, keeping engagement checkpoint and evidence files according to
your retention requirements.
