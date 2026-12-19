# AI provider accounts and access requirements

Provider documentation checked **18 December 2026**. Start with
[choosing a JAI setup](deployment-options.md), then check the account and
client you intend to use against the requirements below. Subscription names,
regional availability, account eligibility, new-feature rollout and workspace
settings can change. A provider entitlement describes a possible configuration.
JAI's observed product compatibility is recorded in its deployment comparison
and individual installation guides.

An ordinary chat account lets you converse with a model. Installing a skill
or plugin adds reference material and instructions to a compatible client.
A Model Context Protocol (MCP) connection lets the client call tools in a
JAI service. Native command-line interface (CLI) access lets you work with
local project files. Application programming interface (API) access lets an
application submit model requests to a separately authorized developer account.
Check each entitlement you actually need before choosing a subscription.
For connected JAI products, see the [MCP overview](mcp.md) and the separate
client setup guides for [ChatGPT](chatgpt-mcp.md), [Claude](claude-mcp.md) and
[Codex](codex-mcp.md).

## OpenAI

### ChatGPT and Codex

| ChatGPT plans | Chat, Work and Codex access |
| --- | --- |
| Free, Go | Ordinary chat. Codex is included subject to account limits and local Codex availability. Codex Cloud is excluded. |
| Plus | Ordinary chat, eligible Codex Cloud and local Codex. ChatGPT Work is subject to rollout. |
| Pro 100, Pro 200, Pro 500 | Ordinary chat and ChatGPT Work. Codex Cloud and local Codex access, subject to eligibility and usage allowances that differ by tier. |
| Business | Ordinary chat, eligible self-serve Work, Codex Cloud and local Codex. Workspace policy determines available tools and access. |
| Enterprise, Edu | Managed chat, eligible Codex Cloud and local Codex, and separately controlled Work access. Enterprise Work is available to eligible opt-in beta workspaces. |

OpenAI also documents eligible Healthcare and Education accounts for Codex
Cloud. Its CLI access controls and usage limits are separate from cloud
availability. Native JAI uses the local Codex tool. Confirm that your account
permits local Codex before relying on this setup.

[ChatGPT plans](https://chatgpt.com/pricing/) · [Pro tiers](https://help.openai.com/en/articles/9793128-about-chatgpt-pro-tiers) · [Codex access by plan](https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan).

### Plugins and MCP connections

| Plans or client | Plugin and connection access |
| --- | --- |
| Free, Go, Plus, all Pro tiers | Plugin directory visibility is documented. Private ZIP import depends on the account and surface. The custom remote MCP guide establishes no general personal-plan entitlement. |
| Business | Private plugin upload depends on workspace permission. Owners and administrators can create or publish eligible custom MCP apps on the web. |
| Enterprise, Edu | Managed uploads and custom MCP creation depend on workspace policy. Role-based access control can delegate creation and testing to selected members. Administrators or owners publish to the workspace. |
| ChatGPT Desktop | OpenAI documents local MCP apps on supported Desktop clients. Local apps are specific to the computer and are unavailable on the web or mobile. JAI Desktop interoperability remains unobserved. |
| OpenAI Codex | The CLI documents local standard input/output (stdio) and remote Streamable HTTP MCP. Bearer authentication and Open Authorization (OAuth) depend on the selected server. JAI's local stdio path supports read-only and persistent access with offline protocol verification. Codex remote registration and actual client activation remain unqualified. [Codex MCP setup](codex-mcp.md). |

Workspace controls for **Use plugins**, **Upload plugins** and **Create
plugins with MCPs** are separate. Check the exact surface and administrator
permissions. Provider-supported remote endpoints may use HTTPS or a supported
private tunnel. JAI's observed ChatGPT Work read-only connection used its
private, single-operator route. The governed and persistent write paths have
local or compositional qualification, with actual chat invocation unobserved.

[Plugins in ChatGPT](https://help.openai.com/en/articles/20001256-plugins-in-chatgpt) · [Custom MCP servers in ChatGPT](https://help.openai.com/en/articles/12584461-connecting-custom-mcp-servers-in-chatgpt) · [Codex MCP client](https://learn.chatgpt.com/docs/extend/mcp?surface=cli).

### Secure MCP Tunnel and model API

OpenAI Secure MCP Tunnel uses an outbound connection from an operator-owned
host. It requires a separate OpenAI Platform organization with tunnel access,
an authorized workspace association and restricted runtime credentials. The
organization-level **Tunnels Read + Manage** grant allows provisioning and
**Tunnels Read + Use** allows use. OpenAI publishes no blanket entitlement
for a particular ChatGPT subscription. JAI's private configuration also
requires access limited to one authorized operator. A tunnel control-plane API
key is distinct from a model inference API key.

Direct OpenAI model API usage requires an authorized Platform project, a
protected API key and a model available to that project. ChatGPT and the API
use distinct billing systems. API credits, including any promotional credits,
are administered separately in the Platform organization. The direct governed
carrier is an explicit 26.12.5 option. Its protocol behavior is
locally verified and live inference remains unobserved.

[Secure MCP Tunnel](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels) · [ChatGPT and Platform billing](https://help.openai.com/en/articles/9039756-managing-billing-for-chatgpt-and-the-api-platform) · [OpenAI API pricing](https://openai.com/api/pricing/).

## Anthropic

### Claude subscriptions

| Claude plans | Chat, skills and client access |
| --- | --- |
| Free | Ordinary chat and custom skills when code execution and file creation are enabled. One custom remote connector. Claude Code and Cowork require eligible paid access. |
| Pro, Max, Ultra | Ordinary chat, custom skills and remote connectors, subject to server availability and account settings. Includes Cowork and Claude Code, with usage limits varying by plan. |
| Team, Enterprise | Managed chat, skills, remote connectors, Cowork and Claude Code. Organization settings and administrative permissions govern availability. |

On Team and Enterprise, organization owners and administrators manage skill
permissions. Team Owner or Primary Owner adds custom remote connectors to the
organization. Enterprise also allows specified roles with **Manage access to
Libraries**. Users connect and sign in individually as required. Availability
may depend on region and organization policy. JAI Lite Complete has an
owner-recorded observation in unspecified Anthropic products. Live Modular
and SABSA Draft import remain unobserved.

[Claude plans](https://claude.com/pricing/) · [Custom skills](https://support.claude.com/en/articles/12512180-use-skills-in-claude) · [Skill package structure](https://support.claude.com/en/articles/12512198-creating-custom-skills) · [Remote connectors](https://support.claude.com/en/articles/11175166-getting-started-with-custom-connectors-using-remote-mcp).

### Claude clients and private tunnels

| Client | Local and remote MCP access |
| --- | --- |
| Claude on the web | Provider-brokered remote custom connectors. Cannot directly launch a local process on your computer. |
| Claude Desktop | Remote connectors and locally configured MCP servers, subject to account, desktop support and policy. JAI's local service is verified on Linux x86-64. |
| Claude Cowork | Paid plans only, subject to organization settings and client availability. Remote connectors are available; local stdio requires a session that can actually launch the process. New Pro, Max and Ultra sessions run in the cloud on all surfaces since 6 October 2026. Existing local sessions can continue. |
| Claude Code | Supports local stdio and remote HTTP. Requires Pro, Max, Ultra, Team, Enterprise or Console access, or a supported alternative provider configuration. JAI's documented native worker route currently uses the authorized Claude subscription login. |

Anthropic brokers remote custom connectors from its cloud infrastructure,
including those in Claude Desktop and Cowork. Local servers configured in
Claude Desktop have a separate mechanism. Anthropic documents Desktop-mediated
local connectors for some cloud Cowork tasks with Desktop running. Actual JAI
cloud-bridge interoperability is unobserved.

Anthropic documents private MCP tunnels for eligible Claude Enterprise
organizations after account-team enablement. HIPAA-ready organizations are
excluded. OAuth, a protected access boundary and separate JAI qualification are
required for the JAI deployment. JAI local and remote MCP routes
have offline evidence. Actual Claude client activation remains unobserved.

[Local Desktop servers](https://support.claude.com/en/articles/10949351-getting-started-with-local-mcp-servers-on-claude-desktop) · [Cowork eligibility](https://support.claude.com/en/articles/13345190-get-started-with-claude-cowork) · [Cowork clients](https://support.claude.com/en/articles/15520349-use-claude-cowork-on-web-desktop-and-mobile) · [Claude Code setup](https://code.claude.com/docs/en/setup) · [Claude Code MCP](https://code.claude.com/docs/en/mcp) · [Enterprise private tunnels](https://platform.claude.com/docs/en/agents-and-tools/mcp-tunnels/claude-enterprise/overview).

### Anthropic Console and API

Direct Anthropic model requests require a separately authorized API workspace,
protected key and accessible model. Claude chat subscriptions and API access
have separate billing and entitlement arrangements. A Console account can
also provide Claude Code access under its billing arrangements. Anthropic
documents monthly API credits for eligible active Max, Ultra and Team
subscriptions, subject to rollout, a seven-day eligibility period and
linking an authorized Console organization. Free, Pro and Enterprise plans
are excluded from that credit benefit. The API credit pool, expiration and
API billing remain separate from interactive Claude or CLI allowances. Check
your plan's current credit eligibility before budgeting for model inference.
JAI's direct Anthropic carrier is an explicit 26.12.5 route with offline
Messages protocol verification and unobserved live inference. Native Claude
Code execution requires its own compatible account and qualified setup.

[Anthropic API overview](https://platform.claude.com/docs/en/api/overview) ·
[Separate Claude and API billing](https://support.claude.com/en/articles/9876003-why-is-claude-api-usage-billed-separately-from-my-paid-claude-plan) ·
[Monthly API credit eligibility](https://support.claude.com/en/articles/17154008-monthly-api-credits-for-max-ultra-and-team-plans) ·
[Claude Code costs](https://code.claude.com/docs/en/costs) ·
[API pricing](https://platform.claude.com/docs/en/about-claude/pricing).

## Microsoft 365 Copilot Chat

Microsoft offers ordinary chat through Copilot Chat (Basic) and premium
access with Microsoft Copilot. Personal skill uploads are documented for
**Microsoft Copilot (Premium)** users where tenant policy permits them.
Copilot Chat (Basic) and tenants with Microsoft Purview Information Barriers
are ineligible for this
personal-skill feature. Declarative agents in Agent Builder have distinct
eligibility and file-layout limits. Use the verified platform-specific Copilot
ZIP for personal upload or the Agent Builder route with the prepared setup
configuration. Complete Copilot agent app packages require a supported custom
agent installation route. An authorized Microsoft 365 administrator can
upload them through Agent Registry. Personal custom app upload in Teams depends
on the user's app setup policy, cloud environment and agent access settings.
[Modular installation guide](jai-lite-modular.md#install-in-microsoft-copilot).
Import and activation remain unobserved. JAI documents no Microsoft native
execution, MCP or direct API integration.

[Microsoft personal skills](https://learn.microsoft.com/en-us/plugins/build-copilot-chat-skills) · [Create and edit Copilot skills](https://support.microsoft.com/en-us/microsoft-365-copilot/create-edit-skills-copilot) · [Agent Builder skill requirements](https://learn.microsoft.com/en-us/plugins/agent-builder-add-skills) · [Agent Registry](https://learn.microsoft.com/en-us/microsoft-365/admin/manage/agent-registry) · [Custom app policies](https://learn.microsoft.com/en-us/microsoftteams/teams-custom-app-policies-and-settings).

## Costs and administration

Check your actual account's current subscription, model usage limits,
additional-credit settings and region before using AI. Provider and server
costs remain the responsibility of users and administrators. JAI's governed
operational limits bound requests and resource use. They do not determine the
provider's invoice. There is no automatic paid API fallback or automatic
switching between execution carriers.

[Choose the JAI product](deployment-options.md) · [Configure governed execution](../operations/governed-dispatch.md#managed-service-and-job-enrollment).
