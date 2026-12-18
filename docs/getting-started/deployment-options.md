# Choose your JAI setup

Do you want help drafting a plan in an artificial intelligence (AI) chat,
or do you need a process that your team can resume, review and approve?
JAI gives your assistant professional guidance for technology and security
work. A specialist role gives it guidance for a particular job. A workflow
brings several jobs together in a defined order.

Already set up? [Choose how to work](../using/usage-modes.md) to decide
whether your task needs a specialist, a workflow or a governed process.

For JAI **{{ JAI_VERSION }}**, use the matching universal archive for a
local installation, or choose a download for JAI Lite, read-only access,
Persistent Workflow Management or Governed Workflow Execution. The two
workflow distributions can also be exported offline from the matching
source on Linux x86-64. Connecting them to a live workspace requires
approval of the actual deployment. [JAI Releases](https://github.com/leogalambos/JAI/releases)

## Find the right setup

| Ask yourself | Setup guide |
| --- | --- |
| Do I want to type a request into an ordinary AI chat? | Use **JAI Lite Complete** for the full library or **JAI Lite Modular** to install only the professional areas you need. [Set up Complete](chatgpt-lite.md) · [Set up Modular](jai-lite-modular.md). |
| Am I comfortable installing additional software? | Choose **JAI for Codex or Claude Code** if you already use either tool or can install it with help. [Install JAI on your computer](install.md). |
| Do I need the AI to look up information in my own JAI instance? | Choose **JAI with read-only access**. If your client supports launching an approved local Model Context Protocol (MCP) server on Linux, this is the simplest connection. For cloud chat, use the appropriate authenticated remote route. [Choose a connection](claude-mcp.md) · [ChatGPT Work setup](chatgpt-mcp-read-only.md). |
| Do I need work that can continue after I close the conversation? | Use **JAI for Codex or Claude Code** for native workflows, or evaluate **JAI Persistent Workflow Management** for connected drafts. [Set up persistent workflow management](../operations/persistent-workflow-management.md). |
| Do I need someone else to review the work, a human to approve it, or a record I can audit? | Use **JAI for Codex or Claude Code** with the appropriate review and approval process. [Install JAI](install.md) and [set up human approval](../operations/human-authority.md). |
| Can I request governed specialist work from chat? | **JAI Governed Workflow Execution** provides an unbound Linux distribution. An actual connection requires independent deployment admission. [Check setup and activation requirements](install.md#jai-governed-workflow-execution). |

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
actions. The JAI server and its saved records run on a Linux host you operate.
ChatGPT or Claude does the AI work and receives information returned to the
conversation. The connection controls access to the service.

| Chat product | Connection | Eligibility and verification |
| --- | --- | --- |
| Claude Desktop, eligible local Cowork, Claude Code or another compatible local MCP client | Standard input/output (stdio). The client launches JAI on the same Linux machine and uses its process's input and output streams. No public network endpoint, Open Authorization (OAuth) sign-in or tunnel. | Machine administrator approves the exact account, configuration, runtime and capability. JAI's local protocol and authorization are verified offline. Claude Desktop and Claude Code document local servers, and Cowork needs an eligible locally running session. Actual client-specific activation remains unobserved. [Local setup](claude-mcp.md#local-stdio-connection). |
| ChatGPT Work | Private OpenAI Secure MCP Tunnel. | Eligible workspace and separate OpenAI Platform tunnel permissions. JAI has live evidence for a private single-operator deployment. [Set up read-only access in ChatGPT Work](chatgpt-mcp-read-only.md). |
| Claude web, Desktop and Cowork remote connectors | Authenticated HTTPS (HTTP protected by Transport Layer Security), through an approved network edge. Anthropic also documents private tunnels for eligible Enterprise organisations. A JAI tunnel deployment needs separate interoperability and access-boundary verification. | Anthropic documents custom connectors on Free (one connector), Pro, Max, Ultra, Team and Enterprise. Cowork itself requires a paid plan. JAI's Claude-compatible runtime is locally tested; the actual Claude connection remains unobserved. [Check requirements and set up Claude](claude-mcp.md). |
| Claude Code with a local HTTP client | Loopback HTTPS with OAuth. | Same-host use with no public endpoint. The JAI connection has local implementation verification. Actual Claude Code client activation remains unobserved. [Connection guide](claude-mcp.md#start-and-connect-claude). |

Choose stdio for a supported same-machine client. Cloud sessions need a
reachable authenticated endpoint, and networked service operation needs a
separate access-boundary approval. The [connection guide](claude-mcp.md)
describes operating-system requirements, provider eligibility and removal.

## JAI Persistent Workflow Management

The separate persistent workflow listener can start a draft engagement,
save and recover draft text on the operator's host, and run repeatable
integrity checks. A protected native signer can authorize a lifecycle
update for an enrolled engagement. Independent specialist execution,
formal acceptance and release are outside the listener's authority.

JAI verified these operations locally, including recovery after a restart
and application of a native signed lifecycle update. For ChatGPT Work,
product qualification also reuses its previously live-tested private
read-only connection.

For ChatGPT Work, use the unbound ZIP from the matching release or export it
from source on Linux x86-64 without provider access. Activation needs an
eligible workspace, dedicated private tunnel and separate approval of the
operator and service. ChatGPT write discovery and calls, its approval
interface, remote lifecycle updates, and live import and attachment of the
exact distribution remain unobserved.

For compatible local MCP clients, prepare the canonical workflow runtime and
client configuration offline from the universal source distribution. Use an
approved Linux account and local stdio connection. For a hosted Claude
connector, prepare the separate authenticated remote configuration instead.
Both forms enforce the approved operator, capability and runtime. Local
protocol verification includes durable draft operation and recovery.
Claude product qualification reuses applicable common component evidence
and locally verified integration changes. Actual Claude discovery, calls
and write approval behavior remain unobserved.
[Persistent workflow management](../operations/persistent-workflow-management.md)
· [Choose an MCP connection](claude-mcp.md).

## JAI Governed Workflow Execution

This deployment is designed to let an authorized operator request specialist
work from chat. Chat advice helps you draft. Persistent Workflow Management
keeps drafts and their history on your host so you can resume them.
Governed execution issues assignments, checks the recorded results and
routes work through independent review and formal human decisions.

The AI chat client requests the work. The execution carrier is the software
on the operator's Linux host that runs each specialist assignment. The
administrator selects the carrier independently of the chat connection.
Codex is the original carrier. The development implementation also supports
Claude Code as a separately configured carrier.

| Chat connection | Execution carrier choices |
| --- | --- |
| ChatGPT Work through its private single-operator connection | Codex (default), or Claude Code |
| Claude through a separately authorized remote MCP connection | Codex, or Claude Code |

Each combination requires its own applicable connection and deployment
approval. The Claude Code carrier still requires live worker qualification.
The operator needs an eligible native account for the selected execution
carrier and access to its configured model, regardless of the chat account.
Ordinary native authentication uses an eligible ChatGPT Codex sign-in or a
Claude subscription sign-in with Claude Code enabled by the account or
organization.

The host runs the JAI backend and specialist worker processes and keeps the
durable workflow record. The author and reviewer receive their own assignments
and isolated working contexts. The reviewer receives the candidate and
authorized evidence with read-only access. The execution provider receives
the necessary assignment inputs. The chat provider receives the data exchanged
through the authorized MCP connection. A human with the proper authority
decides whether to accept the result and, separately, whether to authorize
publication.

JAI uses configurable limits to bound work. If the provider interrupts a
workflow, JAI retains accepted results and the in-flight job binding for
reconciliation. Work whose dispatch remains uncertain requires resolution
before a new attempt.

The local components include the governed MCP service interface, durable job
state and controls for individual native workers. The managed Linux
listener verifies the approved deployment and matches authorized tool requests
to durable server-issued job references. On Linux, you can
download the unbound distribution from GitHub Releases or export it locally
for packaging and connection verification. It carries the governed tool contracts and has no
customer connections or credentials. The matching release checksum and verification archive provide distribution
integrity and provenance. A separate engineering
preview supports source inspection.
[Export the unbound candidate](install.md#export-the-unbound-candidate).

An actual isolated native Codex author and independent read-only reviewer
have completed an accepted handoff. The private read-only connection has
separate live evidence. The integrated managed service has been locally
tested with an isolated connection fixture. Shared component evidence can
support qualification of an unbound governed product and distribution.
A specific deployment requires independent authorization for its exact
connection, access boundary and runtime. The Claude Code carrier is a
development implementation with offline verification. Its actual worker
execution and account compatibility have yet to be observed. Live connection
and invocation through each chat product also require separate evidence.
The native setup remains usable independently.
[Setup and activation](install.md#jai-governed-workflow-execution)
· [Operator requirements and qualification status](../operations/governed-dispatch.md#jai-governed-workflow-execution).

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

| What matters to you | JAI Lite | JAI for Codex and Claude Code | JAI with read-only access | JAI Persistent Workflow Management | JAI Governed Workflow Execution |
| --- | --- | --- | --- | --- | --- |
| Setup and everyday use | Upload the Complete ZIP or the modules you need, then ask in chat. | Install tools locally, then use your provider session. | Prepare local stdio for a compatible Linux client or configure the relevant private or remote service. Administrator approves the actual connection. | Export the unbound ZIP for ChatGPT Work or prepare local or remote runtime inputs from the universal archive. Administrator approves a separate connection and private state directory. | Offline export and managed Linux startup verified locally. Chat activation requires independent admission of the actual deployment. |
| Professional knowledge and roles | Consult packaged guidance and ask for specialist advice. | Use the installed role and knowledge library. | Look up role routing, workflows and deliverable requirements. | Look up catalogue and workflow guidance. | Native selected professional instructions for issued assignments. |
| Predefined workflows | Follow steps with chat guidance. | Run supported workflows and record handoffs. | Read definitions and check status lookups with test data. | Start and resume drafts. | Native workflow issuance, durable job dispatch and verified handoff. |
| Context selection and separation | Chat can pick relevant guidance. The conversation remains shared. | A supported workflow can give each worker selected inputs in its own session. | The service limits which records it returns. Chat retains its own context. | Recover the operator's own drafts. | Assignment-specific context and separate native worker sessions. |
| Independent specialist execution | Chat drafts the work. | Dispatch distinct assignments through a supported native setup. | Reads only. | Draft management only. | Dispatch an already enrolled native assignment through its authorized job. |
| Read structured project information | Supply the relevant information yourself. | Read project files and recorded engagement state where authorised. | Check permitted status, evidence and artifact lookup with test data. | Read draft text and status. | Native workers read exactly entitled inputs; the connection reads authorized job state. |
| Save or change structured project information | Save drafts yourself or through the chat product. | Record and update workflow state locally. | Reads only. | Store drafts across restarts. | Governed native result admission and durable job projection. |
| Repeatable software checks and evidence tracking | Chat can suggest checks. | Runtime rules check inputs, results and evidence. | Check integrity of test records. The service writes no new evidence. | Validate draft bytes against their recorded catalogue basis. | Native result and evidence validation with locally verified managed integration. |
| Independent review | Chat can help with a self-check. | Supported workflows separate the author and reviewer and record their work. | Inspect available review records in an approved test snapshot. | Independent execution and review are outside draft scope. | Actual isolated Codex author and reviewer handoff accepted. Claude Code development carrier has offline verification pending live qualification. |
| Formal human approval and signature verification | Human decisions happen outside Lite. | Configured tools verify signatures on authorised human decisions. | Inspect available approval records in an approved test snapshot. | Verify and relay a native signed lifecycle update for an enrolled engagement. | Separate human lifecycle, acceptance and release receipt purposes. |
| Fully governed SABSA delivery | Advice and drafts. | Supported workflow with a configured execution, review and approval setup. | Look up existing evidence only. | Draft work only. | Native dependency enforcement and locally verified governed job integration. Actual remote operation requires deployment admission. |

## Check access and costs before choosing

Running JAI may consume AI provider usage allowances or incur charges. You
or your administrator manage provider subscriptions, credits, billing
settings and spending limits, and monitor actual expenses. JAI's
configurable operational limits bound governed work and do not guarantee
a specific financial cost.

An account or workspace setting can restrict private uploads, local tools
or connections. A developer account may be needed for separate permissions,
such as managing the OpenAI tunnel. Usage through a developer application
programming interface (API) can be billed separately from chat. The
ChatGPT Work private read-only connection uses the developer platform to authenticate its
tunnel and makes no model API calls. Budget separately for any server,
storage or administrator time you provide.

Provider requirements checked **16 December 2026** for OpenAI and **18 December 2026** for Anthropic connectivity. For plan and permission
details, see [JAI Lite Complete](chatgpt-lite.md), [JAI Lite Modular](jai-lite-modular.md)
and the [ChatGPT Work setup](chatgpt-mcp-read-only.md) or [Claude integration guide](claude-mcp.md).
[OpenAI Codex plan usage](https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan)
· [OpenAI credits and usage](https://help.openai.com/en/articles/12642688-chatgpt-rate-card-for-plus-pro-and-business)
· [OpenAI chat and API billing](https://help.openai.com/en/articles/9039756-managing-billing-for-chatgpt-and-the-api-platform)
· [Anthropic Claude Code costs and spend controls](https://code.claude.com/docs/en/costs)
· [Anthropic Claude usage credits](https://support.claude.com/en/articles/12429409-manage-usage-credits-for-paid-claude-plans).
