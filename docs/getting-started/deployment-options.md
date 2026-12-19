# Choose your JAI setup

Do you want help drafting a plan in an artificial intelligence (AI) chat,
or do you need a process that your team can resume, review and approve?
JAI gives your assistant professional guidance for technology and security
work. A specialist role gives it guidance for a particular job. A workflow
brings several jobs together in a defined order.

Already set up? [Choose how to work](../using/usage-modes.md) to decide
whether your task needs a specialist, a workflow or a governed process.

**JAI {{ JAI_VERSION }}** supplies the universal archive for native
installation, Lite Complete, Modular advisory packages, read-only access,
Persistent Workflow Management and Governed Workflow Execution. It implements
local Model Context Protocol (MCP) access using standard input/output (stdio),
Claude remote MCP access and the Claude Code, OpenAI application programming
interface (API) and Anthropic API governed execution carriers. The universal
source also includes the SABSA Draft exporter, which produces ChatGPT and
Claude formats with platform-specific filenames.
Provider-specific interoperability and distribution qualification of SABSA
Draft are assessed separately.
Each actual connected deployment requires separate approval.
[JAI Releases](https://github.com/leogalambos/JAI/releases) ·
[Check your account and provider permissions](provider-access.md).

Current portable chat installation ZIPs use a final platform suffix such as
`-chatgpt.zip`, `-claude.zip` or `-copilot.zip`. The suffix identifies the
intended installation format. For a connected governed service, select the
execution carrier separately. The matching published release determines the
actual download filename.
[Current and historical package names](../reference/versioning.md#platform-specific-distribution-filenames).

## Find the right setup

| Ask yourself | Setup guide |
| --- | --- |
| Do I have only ordinary AI chat? | Open the [public role and workflow guidance](../using/usage-modes.md). Provide the relevant instructions and sources in your chat where allowed, for example to plan a supplier comparison. There are no installed JAI tools or durable JAI records in this setup. |
| Can I upload a plugin or custom skill? | Use **JAI Lite Complete** for the full advisory library or **JAI Lite Modular** for selected professional areas. [Set up Complete](chatgpt-lite.md) · [Set up Modular](jai-lite-modular.md). |
| Do I want to draft a structured Sherwood Applied Business Security Architecture (SABSA) engagement in chat and transfer it as a file? | Evaluate **JAI SABSA Draft** (ChatGPT Work development qualification passed, Claude packaging verified offline). [Use SABSA Draft](jai-sabsa-draft.md). |
| Am I comfortable installing additional software? | Choose **JAI for Codex or Claude Code** if you already use either tool or can install it with help. [Install JAI on your computer](install.md). |
| Do I need the AI to look up information in my own JAI instance? | Choose **JAI with read-only access**. If your client supports launching an approved local Model Context Protocol (MCP) server on Linux, this is the simplest connection. For cloud chat, use the appropriate authenticated remote route. [Choose a connection](claude-mcp.md) · [ChatGPT Work setup](chatgpt-mcp-read-only.md). |
| Do I need work that can continue after I close the conversation? | Save a **JAI SABSA Draft** checkpoint in JavaScript Object Notation (JSON) and re-upload it later for advisory architecture work. Use **JAI for Codex or Claude Code** for native workflows or **JAI Persistent Workflow Management** for connected drafts. [Set up persistent workflow management](../operations/persistent-workflow-management.md). |
| Do I need someone else to review the work, a human to approve it, or a record I can audit? | Use **JAI for Codex or Claude Code** with the appropriate review and approval process. [Install JAI](install.md) and [set up human approval](../operations/human-authority.md). |
| Can I request governed specialist work from chat? | **JAI Governed Workflow Execution** provides an unbound Linux distribution. An actual connection requires independent deployment admission. [Check setup and activation requirements](install.md#jai-governed-workflow-execution). |
| Do I have a separate developer API account and need unattended specialist execution? | Evaluate the explicit OpenAI API or Anthropic API carrier in the governed service. [Configure a carrier](../operations/governed-dispatch.md#managed-service-and-job-enrollment). |
| Does my organization need to operate a managed service? | Select the required capability and connection first. Assign the deployment, model account, storage and human approval responsibilities. [Plan the rollout](deployment-notes.md). |

For network segmentation and fraud monitoring security assessments, compare the
[assessment-specific deployment options](../using/workflows.md#run-specialist-assessments-in-your-jai-setup)
before deciding where to process confidential evidence.

## JAI Lite

**Choose it for advice and drafts in a familiar chat.** Ask for a
supplier comparison, a security checklist, or a first draft of a migration
plan. Lite can suggest a specialist and guide you through the steps of a
predefined workflow. Your AI provider runs the model and makes the uploaded
package available in chat. Your chats and any saved drafts follow the
provider's settings and your own file-saving choices. A separate JAI server
is unnecessary.

**JAI Lite Complete** supplies the full role and workflow library in one
private plugin ZIP, currently named `jai-lite-complete-<version>-chatgpt.zip`.
ChatGPT Work is the supported target, starting with JAI 26.12.1. The owner has
also observed the Complete ZIP working with Anthropic products. The exact
products and versions are unrecorded. The new filename preserves that earlier
observed scope.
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

Choose the ChatGPT Work, Claude or Microsoft Copilot ZIP. Copilot supports
personal skill upload where eligible, manual declarative agent setup in Agent Builder
using the prepared configuration documents, or complete preconfigured agent app
packages through an authorized custom agent installation route. Account settings and availability
determine automatic module activation. All three ZIP layouts have offline verification.
Live Modular import and multi-module selection remain unverified across all three
providers. Published versions 26.12.3 through 26.12.5 supplied the original
ChatGPT and Claude layouts. The three-platform layout and complete Copilot
agents are introduced in version 26.12.6.
[Provider controls and example prompts](jai-lite-modular.md#use-update-or-remove-modules)

Both distributions give draft advice using the material you supply. Private
JAI records, independent reviews, an auditable workflow history and formal
approval verification require a different setup.

## JAI SABSA Draft

**Choose it for structured architecture drafting in chat.** Explicitly select
the skill to work through the canonical 36 SABSA cells with draft criteria,
consistent dependencies, advisory review, conflict decisions and portable
JSON checkpoints. The product needs only a compatible chat with access to the
packaged references. Keep portable checkpoint files in your own storage and
re-upload them in a new conversation to continue advisory work. Automatic
server persistence belongs to the separate connected workflow products. The
draft and checkpoint always carry the assurance label **DRAFT / INCOMPLETE —
NOT GOVERNED**. An advisory peer-style review and a structurally valid
checkpoint convey draft evidence only. Independent review, formal human
authority and governed acceptance require native JAI. Offline development
packages use the same canonical source in private ChatGPT plugin (`-chatgpt.zip`)
and Claude custom skill (`-claude.zip`) formats. The owner observed the private
ChatGPT Work development plugin completing a dependent two-cell draft with
conflict resolution, checkpoint continuation and evidence export. The Claude
package has offline verification. Neither ZIP was a published installation
asset of release 26.12.5. Version 26.12.6 includes the separately qualified
ChatGPT ZIP, and Claude remains available for offline source export pending
its independent distribution qualification.
[Use JAI SABSA Draft](jai-sabsa-draft.md).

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
| **OpenAI Codex** | Codex command-line tool and authorized ChatGPT or developer access. See [OpenAI account requirements](provider-access.md#chatgpt-and-codex). | [Install JAI for Codex](install.md#install-and-start-your-first-session). Choose the Codex option if you only use Codex. |
| **Anthropic Claude Code** | Claude Code command-line tool and eligible account. See [Anthropic client requirements](provider-access.md#claude-clients-and-private-tunnels). | [Install JAI for Claude Code](install.md#install-and-start-your-first-session). Choose the Claude option if you only use Claude Code. |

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
| Claude web, Desktop and Cowork remote connectors | Authenticated HTTPS (HTTP protected by Transport Layer Security), through an approved network edge. Anthropic also documents private tunnels for eligible Enterprise organisations. A JAI tunnel deployment needs separate interoperability and access-boundary verification. | See the [Claude account requirements](provider-access.md#anthropic). JAI's Claude-compatible runtime is locally tested and the actual Claude connection remains unobserved. [Check requirements and set up Claude](claude-mcp.md). |
| Claude Code with a local HTTP client | Loopback HTTPS with OAuth. | Same-host use with no public endpoint. The JAI connection has local implementation verification. Actual Claude Code client activation remains unobserved. [Connection guide](claude-mcp.md#start-and-connect-claude). |

Choose stdio in the matching source for a supported same-machine client.
Cloud sessions need a reachable authenticated endpoint, and networked service
operation needs separate access-boundary approval. The [connection guide](claude-mcp.md)
describes operating-system requirements, provider eligibility and removal.

The current ChatGPT Work download `jai-read-only-<version>-chatgpt.zip`
contains the importable `jai-read-only-mcp-<version>-chatgpt.zip`. Use the
original names for published releases through 26.12.5 and the universal JAI
runtime for separately approved local and remote MCP clients.
[Read-only installation and historical filenames](chatgpt-mcp-read-only.md#2-get-the-read-only-package).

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

Current private plugin exports use
`jai-persistent-workflow-management-<version>-chatgpt.zip`. Published releases
through 26.12.5 retain the filename without the platform suffix.

In the {{ JAI_VERSION }} universal source, prepare the canonical workflow runtime
and client configuration offline for compatible local MCP clients. Use an
approved Linux account and local stdio connection. For a hosted Claude
connector, prepare the separate authenticated remote configuration instead.
Both forms enforce the approved operator, capability and runtime. Local
protocol verification includes durable draft operation and recovery.
The Claude development connection reuses applicable common component evidence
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
Codex is the default carrier. JAI 26.12.5 also supports
Claude Code, direct OpenAI application programming interface (API) execution
and direct Anthropic API execution as separately configured carriers within
the same governed service.

| Chat connection | Execution carrier choices |
| --- | --- |
| ChatGPT Work through its private single-operator connection | Codex (default), Claude Code, OpenAI API or Anthropic API |
| Claude through a separately authorized remote MCP connection | Codex (default), Claude Code, OpenAI API or Anthropic API |
| Authorized host operator enrolling and managing governed jobs | The same configured carrier |

Each combination requires its own applicable connection and deployment
approval. The Claude Code, OpenAI API and Anthropic API carriers still require live
worker qualification. Native execution uses an eligible ChatGPT Codex sign-in
or a Claude subscription sign-in with Claude Code enabled by the account or
organization. Direct API execution requires an explicitly enabled route with an authorized
OpenAI API project or Anthropic API workspace, a protected API key and a
supported model accessible to that account. It is suitable for unattended jobs on a
service host that has no native AI client installed or signed in. API inference
uses the configured developer account's billing arrangements. The chat
account, connection authorization and model account are independent.

| Execution carrier | Required model access | Host configuration |
| --- | --- | --- |
| Codex | Eligible ChatGPT sign-in with Codex access. | Pinned Codex App Server, authorized native account, workspace and model registry. |
| Claude Code | Authorized Claude subscription sign-in with Claude Code enabled. | Pinned Claude Code executable and backend, isolated native login and workspace, model registry. |
| OpenAI API | API project, permitted model and separate API billing. | `openai-api` with explicit enablement, configured project, protected key, model registry and API limits. |
| Anthropic API | API workspace, permitted model and separate API billing. | `anthropic-api` with explicit enablement, configured workspace ID, protected key, model registry and API limits. |

Select the native or API option in the [governed execution configuration guide](../operations/governed-dispatch.md#managed-service-and-job-enrollment).

The host runs the JAI backend and selected execution carrier and keeps the
durable workflow record. The author and reviewer receive their own assignments
and isolated working contexts. The reviewer receives the candidate and
authorized evidence with read-only access. The execution provider receives
the necessary assignment inputs. The chat provider receives the data exchanged
through the authorized MCP connection. A human with the proper authority
decides whether to accept the result and, separately, whether to authorize
publication.

JAI uses configurable limits to bound work. For direct API execution these
include request, tool and token limits. The optional local accounting
controls use administrator-supplied policy and estimates alongside observed
token usage. If the provider interrupts a
workflow, JAI retains accepted results and the in-flight job binding for
reconciliation. Work whose dispatch remains uncertain requires resolution
before a new attempt.

The local components include the governed MCP service interface, durable job
state and controls for individual specialist workers. The managed Linux
listener verifies the approved deployment and matches authorized tool requests
to durable server-issued job references. On Linux, you can download the matching unbound governed
distribution from GitHub Releases or export a matching source candidate
locally for packaging and connection verification. The current ChatGPT
installation ZIP is `jai-governed-workflow-execution-<version>-chatgpt.zip`.
Published releases through 26.12.5 keep the original versioned filename. It carries the governed tool contracts and has no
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
locally verified implementation, as are both API carriers. Actual worker
execution and account compatibility have yet to be observed for Claude Code
and either direct API carrier. Live connection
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

The comparison covers **{{ JAI_DEPLOYMENT_VARIANT_COUNT }} deployment variants**.
Governed Workflow Execution has **{{ JAI_EXECUTION_CARRIER_COUNT }} registered execution carriers**.

These product comparisons describe professional advisory capabilities,
connection requirements and the governed controls each product can provide.
Qualification identifies the scope actually verified. Earliest versions indicate the first maintained
product implementation. Provider-specific options can arrive later.

### Audience, setup and local requirements

| Product | Typical user and work | Setup and runtime |
| --- | --- | --- |
| JAI Lite Complete | General chat users seeking professional guidance across domains. | Low. Upload one plugin. No local runtime. |
| JAI Lite Modular | Chat users selecting particular professional areas. | Low. Upload selected modules. No local runtime. |
| JAI with read-only access (MCP) | Operators and analysts consulting existing catalogue or engagement evidence. | Moderate locally, high remotely. Approved Linux service, client configuration and remote authentication where applicable. |
| JAI Persistent Workflow Management | Teams saving and resuming connected drafts. | High. Approved Linux service, private storage and connection. Native human signer for applicable lifecycle decisions. |
| JAI SABSA Draft | Architects and business users developing structured architecture drafts in chat. | Low. Explicitly select the optional skill. No local runtime required. |
| JAI Governed Workflow Execution | Teams requesting controlled specialist execution from chat. | High. Approved managed Linux service, selected execution carrier and authorized model account, isolated worker context and configured human signer. |
| Native JAI for Codex and Claude Code | Technical users working on local project files and running controlled workflows. | Moderate to high. Terminal, Python, selected native AI tool and project storage. Governed controls need their supported environment and authority setup. |

### Providers and earliest version

| Product | AI provider or client | Earliest JAI version |
| --- | --- | --- |
| JAI Lite Complete | ChatGPT Work. Owner also observed Anthropic products with unspecified product versions. | 26.12.1 |
| JAI Lite Modular | ChatGPT Work plugin, Claude custom skill, Microsoft Copilot skill or complete preconfigured declarative agent where eligible. | 26.12.3 (ChatGPT and Claude); 26.12.6 (Copilot) |
| JAI with read-only access (MCP) | ChatGPT Work, compatible local MCP clients and eligible Claude connectors. | 26.12.2 (ChatGPT Work), 26.12.5 (local/Claude routes) |
| JAI Persistent Workflow Management | ChatGPT Work, eligible Claude connectors and compatible local MCP clients. | 26.12.3 (ChatGPT Work), 26.12.5 (local/Claude routes) |
| JAI SABSA Draft | Owner-observed private ChatGPT Work development plugin. Claude custom skill format verified offline. | 26.12.5 development candidate |
| JAI Governed Workflow Execution | ChatGPT Work, approved Claude connection or authorized host operator. Codex carrier (default), Claude Code, OpenAI API and Anthropic API carriers. | 26.12.4 (Codex route), 26.12.5 (Claude and API routes) |
| Native JAI for Codex and Claude Code | OpenAI Codex or Anthropic Claude Code. Governed worker qualification differs by carrier. | 26.10.4 (native), 26.11.0 (layered), 26.12.0 (dedicated governed SABSA) |

### Account and connection requirements

| Product | What your account and environment must permit |
| --- | --- |
| JAI Lite Complete | Eligible private plugin upload and usage in the chat client. |
| JAI Lite Modular | Eligible private plugin or custom skill upload. Copilot also offers complete agent app packages where tenant policy permits custom app installation. |
| JAI with read-only access (MCP) | Eligible local process or remote connector and approved service. ChatGPT private tunnel also requires separate Platform tunnel access. |
| JAI Persistent Workflow Management | The separate authorized write-capable MCP service and applicable client entitlement. Human signer for native lifecycle decisions. |
| JAI SABSA Draft | Private ChatGPT plugin or Claude custom skill upload where eligible, explicit selection and reference access. Optional script/file access for deterministic checkpoint operations. No MCP connection needed. |
| JAI Governed Workflow Execution | Separately approved managed service and supported client or host operator, authorized selected carrier account/model, and human authority configuration. |
| Native JAI for Codex and Claude Code | The selected local CLI and authorized model account when running AI work. Offline installation needs only the supported local environment. |

See [provider eligibility, accounts and costs](provider-access.md).

{{ JAI_DEPLOYMENT_CONTROLS }}

### Qualification and current limitations

| Product | Observed qualification and limitations |
| --- | --- |
| JAI Lite Complete | ChatGPT Work supported target with actual import evidence. Exact Anthropic product/version unrecorded. Chat advice only. |
| JAI Lite Modular | All three skill ZIP layouts and complete Copilot agent packages verified offline. Live import, activation and multi-module selection remain unverified across providers. |
| JAI with read-only access (MCP) | Live ChatGPT Work private single-operator read-only connection. Local and Claude-compatible protocol and permission checks offline. Client-specific activation and Claude remote use unobserved. |
| JAI Persistent Workflow Management | Local recovery and native signed lifecycle update verified. ChatGPT product qualification reuses live private read-only connection evidence. Actual write calls, exact archive attachment and Claude operation remain unobserved. |
| JAI SABSA Draft | Owner-observed ChatGPT Work development plugin import, reference selection, dependent cell progression, conflict resolution, fresh-conversation checkpoint continuity, evidence export and refusal of formal governed acceptance and release. Checkpoints validated offline. Actual host script execution, strict generation, isolated review and interoperability on other surfaces remain unverified. Claude custom skill packaging verified offline. |
| JAI Governed Workflow Execution | Accepted isolated Codex author/reviewer handoff and local managed integration evidence. Unbound product qualification separate from deployment admission. Actual chat invocation and Claude Code, OpenAI API and Anthropic API worker execution remain unobserved. |
| Native JAI for Codex and Claude Code | Native Codex governed execution has live validation. Claude Code integration and carrier have local checks with live governed execution pending. Setup, authority enrolment and workflow scope determine applicable controls. |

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
tunnel and makes no model API calls. Direct OpenAI or Anthropic API execution is an explicitly enabled alternative
for governed work. Its model requests are billed to the
configured developer account, project or API workspace. JAI does not automatically change
from native to API execution when a provider is unavailable. Budget separately for any server,
storage or administrator time you provide.

See [AI provider accounts and access requirements](provider-access.md) for
the checked provider plan and permission information, including direct source
references and the verification date.
