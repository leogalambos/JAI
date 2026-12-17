# Choose your JAI setup

Do you want help drafting a plan in an ordinary AI chat, or do you need a
process that your team can resume, review and approve? JAI gives your AI
professional guidance for technology and security work. A specialist role
gives it guidance for a particular job. A workflow brings several jobs
together in a defined order.

Already set up? [Choose how to work](../using/usage-modes.md) to decide
whether your task needs a specialist, a workflow or a governed process.

For JAI **{{ JAI_VERSION }}**, use the matching universal archive for a
local installation, or check the release assets for JAI Lite and JAI with
read-only access. JAI Persistent Workflow Management is available as an
offline export from the matching source on Linux x86-64. Its standalone
publication requires separate approval. [JAI Releases](https://github.com/leogalambos/JAI/releases)

## Find the right setup

| Ask yourself | Setup guide |
| --- | --- |
| Do I want to type a request into an ordinary AI chat? | Use **JAI Lite Complete** for the full library or **JAI Lite Modular** to install only the professional areas you need. [Set up Complete](chatgpt-lite.md) · [Set up Modular](jai-lite-modular.md). |
| Am I comfortable installing additional software? | Choose **JAI for Codex or Claude Code** if you already use either tool or can install it with help. [Install JAI on your computer](install.md). |
| Do I need the AI to look up information in my own JAI instance? | Choose **JAI with read-only access** if an administrator can connect ChatGPT Work to your private JAI installation. [Check requirements and set up read-only access](chatgpt-mcp-read-only.md). |
| Do I need work that can continue after I close the conversation? | Use **JAI for Codex or Claude Code** for native workflows, or evaluate **JAI Persistent Workflow Management** for connected drafts. [Set up persistent workflow management](../operations/persistent-workflow-management.md). |
| Do I need someone else to review the work, a human to approve it, or a record I can audit? | Use **JAI for Codex or Claude Code** with the appropriate review and approval process. [Install JAI](install.md) and [set up human approval](../operations/human-authority.md). |

## JAI Lite

**Choose it for advice and drafts in a familiar chat.** Ask for a
supplier comparison, a security checklist, or a first draft of a migration
plan. Lite can suggest a specialist and guide you through the steps of a
predefined workflow. Your AI provider runs the model and makes the uploaded
package available in chat. Your chats and any saved drafts follow the
provider's settings and your own file-saving choices. A separate JAI server
is unnecessary.

**JAI Lite Complete** supplies the full role and workflow library in one
private plugin ZIP. ChatGPT Work is the supported target, starting with
JAI 26.12.1. The owner has also observed the Complete ZIP working with
Anthropic products. The exact products and versions are unrecorded.
Check your account's upload and use controls before paying for a plan.
[Install JAI Lite Complete](chatgpt-lite.md).

**JAI Lite Modular** starts with JAI 26.12.3. Install one module for a
specific area or several for work that spans areas. For example, use the
sourcing module to draft a supplier onboarding checklist and the defensive
security module to outline a separate access review. Choose either Complete
or the modules you need for everyday use, and install modules from the same
JAI release. The catalogue shows each module's published description, its
owned workflows and the cross-area references those workflows use.
[Choose and install modules](jai-lite-modular.md) · [Browse the module catalogue](jai-lite-modular-catalogue.md)

Where your provider supports automatic activation, it can select a relevant
enabled module based on your request. Selection depends on the provider,
account and settings, and may vary between similar requests. You can also
select the module yourself. Choose the ChatGPT Work plugin ZIP or the
standalone skill ZIP for Claude. Microsoft 365 Copilot Chat has separate
requirements for a personal skill trial. Both ZIP layouts have offline
verification. Live Modular import and multi-module selection remain
unverified across all three providers.
[Provider controls and example prompts](jai-lite-modular.md#use-update-or-remove-modules)

Both distributions give draft advice using the material you supply. Private
JAI records, independent reviews, an auditable workflow history and formal
approval verification require a different setup.

## JAI for Codex and Claude Code

**Choose it to work with local project files or to carry work across
sessions.** For example, scope a system migration, arrange specialist work,
and save the result and review evidence so a colleague can continue later.
JAI runs its tools and keeps the workflow history on the computer or
workspace storage you operate. OpenAI Codex or Anthropic Claude Code sends
model requests to its configured AI provider. Local installation alone
does not keep model inputs on your machine.

| Choose the tool you use | What you need | Installation |
| --- | --- | --- |
| **OpenAI Codex** | The Codex command-line tool, eligible ChatGPT access with local Codex enabled, or separately billed OpenAI developer access. A managed workspace can control local Codex access. | [Install JAI for Codex](install.md#install-and-start-your-first-session). Choose the Codex option if you only use Codex. [OpenAI Codex access](https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan). |
| **Anthropic Claude Code** | The Claude Code command-line tool and an eligible Claude Pro, Max, Ultra, Team, Enterprise or Console account, or an approved alternate model provider. Claude Free does not include Claude Code. Check your organisation's controls and billing arrangement. | [Install JAI for Claude Code](install.md#install-and-start-your-first-session). Choose the Claude option if you only use Claude Code. [Anthropic setup and authentication](https://code.claude.com/docs/en/setup). |

**Setup needs a terminal** (an application for typing commands), Python and
access to the project files. Use the shell installer on Linux or macOS and the
command installer on Windows. Both integrations are available in the earliest
maintained release in this repository, **26.10.4**. The layered delivery tools
begin with **26.11.0**. Start with the current release for maintained
instructions and fixes.

JAI can assign work and review to separate working environments in a
supported setup, with each specialist receiving the material needed for the
assignment. The runtime can check recorded steps and evidence and require
a human to sign an approval. A signature lets the software check who was
authorised to approve a particular record and whether it changed after
signing. A chat request cannot grant that authority, and simply installing
JAI does not activate these controls. [Deployment and recovery](../operations/gen2-deployment-recovery.md)
· [Human approval](../operations/human-authority.md).

**Architecture work.** You can use JAI for draft security architecture with
any option that offers advice. Fully governed delivery using Sherwood
Applied Business Security Architecture (SABSA), a method for designing
security around business needs, adds recorded handoffs across all six
design layers, independent review and formal human decisions. Use the
native workflow and follow its setup and approval requirements. The Codex
route has live validation. Claude Code has a maintained integration and
local contract checks, with live governed execution still to be verified
for the release. [Governed security architecture workflow](../reference/sabsa-delivery-profile.md).

## JAI with read-only access

**Choose it to look up information from your own JAI installation.** For
example, ask which workflows are available or what a deliverable must
contain. The documented workstation setup can also check project status
and evidence reads with approved synthetic data. Writes, specialist
assignments and approvals are outside this connection's scope.

**Setup needs a technical operator.** Model Context Protocol (MCP) is a
standard way for a chat product to ask another program for information or
actions. This deployment connects ChatGPT Work to your own JAI through a private OpenAI service
called Secure MCP Tunnel. You need an eligible ChatGPT workspace, permission
to use the tunnel through the separate OpenAI Platform, and a private Linux
computer or server. The JAI software and saved records stay on that host. ChatGPT does the
AI work, and information returned to it enters the provider conversation.
A private connection controls who can reach the service. It does not keep
returned information out of ChatGPT.

**Standalone download from version 26.12.2.** JAI has verified this private
ChatGPT Work deployment for one operator. The package appears under release
assets once the release is published. The setup guide explains which
workspace controls you need.
[Check ChatGPT eligibility, costs and setup](chatgpt-mcp-read-only.md).

## JAI Persistent Workflow Management

The separate persistent workflow listener can start a draft engagement,
save and recover draft text on the operator's host, and run repeatable
integrity checks. A protected native signer can authorize a lifecycle
update for an enrolled engagement. Independent specialist execution,
formal acceptance and release are outside the listener's authority.

JAI verified these operations locally, including recovery after a restart
and application of a native signed lifecycle update. The qualification
route combines those results with the previously live-tested private
read-only connection in the eligible, single-operator ChatGPT Work context.
The source checkout can export an unbound distribution on Linux x86-64
without provider access. Activating the write connection requires a ChatGPT
Work workspace with the required permissions, a dedicated private tunnel
and approval of the specific operator and local service. ChatGPT write
discovery and calls, its approval interface for writes, remote lifecycle
updates, and live import and attachment of the exact distribution remain
unobserved. Workspace eligibility for writes has not been verified by
subscription tier.
[Persistent workflow management](../operations/persistent-workflow-management.md).

### What independent review requires

A connection lets chat call another service. Independent work also needs
separate assignments and working environments, with checks on who did
what and which material they received. Asking one conversation to act as
the architect and then as the reviewer leaves the same conversation with
the author's context and assumptions. It can help you critique a draft.
A genuinely independent review needs a separate reviewer and controlled
inputs. Formal acceptance also needs a human decision through the
configured approval process.

## Compare what each option can do

The native column covers both Codex and Claude Code. Its review and approval
controls require the supported setup above. Live governed execution has
been validated with Codex. The Claude Code integration has local contract
checks. Planned entries describe intent.

| What matters to you | JAI Lite | JAI for Codex and Claude Code | JAI with read-only access | JAI Persistent Workflow Management | Governed execution from chat (planned) |
| --- | --- | --- | --- | --- | --- |
| Setup and everyday use | Upload the Complete ZIP or the modules you need, then ask in chat. | Install tools locally, then use your provider session. | Administrator sets up a private Linux service and connection, then you ask in ChatGPT Work. | Export the unbound ZIP offline. An administrator configures and approves a separate listener and private state directory. | Intended chat access with additional execution and approval setup. |
| Professional knowledge and roles | Consult packaged guidance and ask for specialist advice. | Use the installed role and knowledge library. | Look up role routing, workflows and deliverable requirements. | Look up catalogue and workflow guidance. | Planned specialist assignments. |
| Predefined workflows | Follow steps with chat guidance. | Run supported workflows and record handoffs. | Read definitions and check status lookups with test data. | Start and resume drafts. | Planned execution and handoffs. |
| Context selection and separation | Chat can pick relevant guidance. The conversation remains shared. | A supported workflow can give each worker selected inputs in its own session. | The service limits which records it returns. Chat retains its own context. | Recover the operator's own drafts. | Planned selection and separate worker contexts. |
| Independent specialist execution | Chat drafts the work. | Dispatch distinct assignments through a supported native setup. | Reads only. | Draft management only. | Planned separate assignments. |
| Read structured project information | Supply the relevant information yourself. | Read project files and recorded engagement state where authorised. | Check permitted status, evidence and artifact lookup with test data. | Read draft text and status. | Planned reads within each assignment's permissions. |
| Save or change structured project information | Save drafts yourself or through the chat product. | Record and update workflow state locally. | Reads only. | Store drafts across restarts. | Planned controlled updates and recorded handoffs. |
| Repeatable software checks and evidence tracking | Chat can suggest checks. | Runtime rules check inputs, results and evidence. | Check integrity of test records. The service writes no new evidence. | Validate draft bytes against their recorded catalogue basis. | Planned checks and evidence across the workflow. |
| Independent review | Chat can help with a self-check. | Supported workflows separate the author and reviewer and record their work. | Inspect available review records in an approved test snapshot. | Independent execution and review are outside draft scope. | Planned separate review with recorded evidence. |
| Formal human approval and signature verification | Human decisions happen outside Lite. | Configured tools verify signatures on authorised human decisions. | Inspect available approval records in an approved test snapshot. | Verify and relay a native signed lifecycle update for an enrolled engagement. | Planned scoped human approval and signature checks. |
| Fully governed SABSA delivery | Advice and drafts. | Supported workflow with a configured execution, review and approval setup. | Look up existing evidence only. | Draft work only. | Planned, subject to independent qualification. |

## Check access and costs before choosing

A subscription gives you access under your provider's plan. An account or
workspace setting can still restrict private uploads, local tools or
connections. A developer account may be needed for separate permissions,
such as managing the OpenAI tunnel. Usage through a developer application
programming interface (API) can be billed separately from chat. The
read-only JAI connection does not make model API calls itself. Your chat
usage, any optional API usage and any server, storage or administrator time
you provide have separate costs.

Provider requirements checked **16 December 2026**. For plan and permission
details, see [JAI Lite Complete](chatgpt-lite.md), [JAI Lite Modular](jai-lite-modular.md)
and the [read-only deployment guide](chatgpt-mcp-read-only.md). [OpenAI plans](https://chatgpt.com/pricing/)
· [OpenAI chat and API billing](https://help.openai.com/en/articles/9039756-managing-billing-for-chatgpt-and-the-api-platform)
· [Anthropic plans](https://claude.com/pricing/).

## Planned governed execution from chat

The planned connection would let you request specialist work from chat and
follow it through separate execution, independent review and recorded human
decisions. Use the [native installation](install.md) for governed execution
today.
