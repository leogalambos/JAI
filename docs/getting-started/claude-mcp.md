# Connect JAI to Claude { #connect-jai-to-claude-and-other-mcp-clients }

**JAI {{ JAI_VERSION }}.** JAI's local standard input/output (stdio) service and
Claude remote Model Context Protocol (MCP) connection are implemented and
locally verified. Actual Claude client interoperability remains unobserved.
Start with the [MCP overview](mcp.md) for the shared service, authentication,
products and other client guides.

JAI runs on your Linux computer or service host. Anthropic runs the model and
receives tool arguments and results used in the conversation, including when
JAI runs on your computer. Each connection is configured and approved for one
product.

## Choose the simplest connection for your needs

| Product | Claude connection and setup |
| --- | --- |
| Read-only Access | [Local stdio](#local-stdio-connection) or [remote OAuth](#remote-access-with-authentication). Seven canonical read operations. |
| Persistent Workflow Management | [Local stdio](#local-stdio-connection) or [remote OAuth](#remote-access-with-authentication), with separate state and enrollment. [Draft operations and recovery](../operations/persistent-workflow-management.md). |
| Governed Workflow Execution | [Remote OAuth](#remote-access-with-authentication) on the separately approved governed listener. [Configure the governed service, carrier and job controls](../operations/governed-dispatch.md#jai-governed-workflow-execution). |

For a same-host local client, stdio is the simplest connection. Claude web
and other cloud-hosted sessions use the authenticated remote route. Claude
Code can also use loopback HTTPS. [Enterprise private tunnels](#enterprise-private-tunnels)
are provider-documented, with JAI interoperability still unobserved.

[Native JAI for Claude Code](install.md) is a separate installation. The
Claude Code managed worker is one of the execution carriers chosen by the
administrator. An external Claude MCP client can also use a governed service
with a different approved execution carrier. See the [client and carrier
roles](mcp.md#mcp-clients-and-execution-carriers).

## Check Claude eligibility and choose a connection

See [Claude subscriptions and client requirements](provider-access.md#anthropic)
for checked plan entitlements, administrator controls and local versus remote
availability. Verify your actual account and client settings before selecting a
connection. JAI has offline local protocol evidence, with live Claude client
activation still unobserved.

Anthropic brokers remote custom connectors through its cloud infrastructure,
including those configured in Claude Desktop or Cowork. Local MCP servers
configured in the Desktop application's JSON configuration use a separate
mechanism. Anthropic also describes Desktop-mediated local connectors for
some cloud Cowork tasks with the Desktop application running. Its remote
connector guidance excludes raw Desktop JSON servers from cloud Cowork
sessions. Use the local JAI connection where the client actually supports
launching it, and use the remote connector for cloud sessions. JAI's local
configuration has no observed Cowork cloud-bridge compatibility.

Anthropic offers Claude Desktop for macOS 13 or later, Windows 10 or later,
and Linux (beta) on Ubuntu 22.04 LTS or later or Debian 12 or later, on x64
or arm64. JAI's local MCP service is verified on Linux x86-64. For macOS and
Windows clients, use an approved remote Linux JAI deployment where the
provider supports it. Native JAI installation for Codex or Claude Code is
covered separately in the [installation guide](install.md).

The provider's administrative and Free-plan connector limits are described in
the [account requirements](provider-access.md#claude-subscriptions).
[Install Claude Desktop and check supported operating systems](https://support.claude.com/en/articles/10065433-installing-claude-desktop).

## Local stdio connection

On Linux, Claude Desktop or Claude Code starts the JAI process under the
approved local account. Follow the [shared local trust and runtime instructions](mcp.md#local-stdio-connection).

### Prepare the local runtime and client configuration

[Prepare the shared local runtime and client configuration](mcp.md#prepare-the-local-runtime-and-client-configuration).

### Configure and approve the local deployment

[Configure and approve the local deployment](mcp.md#configure-and-approve-the-local-deployment)
with the machine administrator for each required capability.

### Connect the authorized client

[Run the local doctor](mcp.md#connect-the-authorized-client) and retain the
same approved variables for the commands below.

For Claude Desktop on Linux, open the client settings. Use its local server
configuration editor (Developer → Edit Config where available) to locate
`~/.config/Claude/claude_desktop_config.json`.
The [MCP guide for local servers](https://modelcontextprotocol.io/docs/develop/connect-local-servers)
describes the configuration format. Close the client before editing. Back up
the existing JSON, then merge only the entry from `client-config.json` into
its `mcpServers` object. Preserve every unrelated entry and setting. If the
prepared name already exists, review the conflict and choose a distinct
name for the new entry. Use the generated absolute command and argument
values. Restart Claude Desktop and check its local MCP server status. An
eligible locally running Cowork session can use the same local server
configuration where its Desktop client exposes the tools.

For Claude Code, use the generated entry's name, command and arguments to
register it through the documented local MCP client command. For example,
register the independently approved read-only connection as follows.

```sh
claude mcp add --transport stdio jai-read-only -- \
  "$JAI_PYTHON" -I -B "$JAI_LOCAL_SERVER" --config "$JAI_CONFIG"
```

For Persistent Workflow Management, use the paths from its separate approved
deployment and the generated server name.

```sh
claude mcp add --transport stdio jai-persistent-workflow-management -- \
  "$JAI_PYTHON" -I -B "$JAI_LOCAL_SERVER" --config "$JAI_CONFIG"
```

Choose a distinct name for each capability. Claude Code's default local
scope keeps the configuration private to the current project. Consult the
[Claude Code MCP scopes and CLI guide](https://code.claude.com/docs/en/mcp)
if an authorized administrator needs to configure a broader scope. The
client starts JAI itself when it connects. The transport requires no
separate background server or listening port.

After registration, check the client tools and observe only permitted
synthetic operations under the [shared connection verification procedure](mcp.md#connect-the-authorized-client).
For supported clients, exiting the session or closing the client stops its
local process. Committed workflow state remains in the approved state directory.

## Remote access with authentication

Anthropic recommends Streamable HTTP and also documents older Server-Sent
Events. JAI uses its existing stateless Streamable HTTP listener. No Anthropic
software development kit (SDK) or model application programming interface
(API) is required on the JAI host for this connection.

Follow the [shared remote authentication requirements](mcp.md#remote-access-with-authentication),
including external identity provider registration and token introspection.
For remote access without a private tunnel, Anthropic must be able to reach
your connector over the internet on HTTPS port 443. Restrict the approved
edge to the necessary routes and Anthropic's published outbound IP address
ranges.

For Claude web, Desktop and Cowork remote connectors, register the
exact callback URL `https://claude.ai/api/mcp/auth_callback`. Use a client
identity you can establish before granting live access. Claude supports
Dynamic Client Registration (DCR), a Client ID Metadata Document (CIMD) or a
client registered by your administrator. If a client identity changes,
review and re-enroll it before making the service available. Claude Code
uses loopback callback URLs on ephemeral ports, so its client registration
needs the separate native callback rules in Anthropic's documentation.
Claude mobile has no separately registered JAI remote preparation target.

[Build an MCP server for Claude](https://claude.com/docs/connectors/building)
· [Claude connector OAuth and callback requirements](https://claude.com/docs/connectors/building/authentication)
· [Anthropic outbound IP addresses](https://platform.claude.com/docs/en/api/ip-addresses).

## Enterprise private tunnels

An Anthropic MCP tunnel provides an outbound connection from your private
network and avoids opening inbound ports. It is a provider-documented
network route for OAuth-protected services. A JAI deployment through it
requires separate verification of the exact route, TLS peer and access
boundary. Use the approved HTTPS edge route for the current JAI setup. Anthropic enables it only for eligible Enterprise
organisations that request access from their account team. Some configurations,
including organisations using the Health Insurance Portability and
Accountability Act (HIPAA) configuration, are excluded. Individual Free, Pro,
Max and Ultra subscriptions and Team plans do not include this Enterprise
tunnel. The separate Claude Platform tunnel preview serves developer API
products.

An owner creates the tunnel and its connect and setup tokens. Your
infrastructure team runs Anthropic's tunnel client, routing proxy and
certificate setup components with the corresponding managed certificates.
The owner registers a connector URL derived from the route name and
`tunnel.anthropic.com` domain. OpenAI tunnel identifiers, credentials and
configuration cannot be used with this service.

The tunnel restricts access to the owning organisation but does not
establish the identity of the calling member. Anthropic requires OAuth on
each MCP server even through the tunnel. A route exposes every path on its
internal host and port, and processes able to reach the proxy can also use
the route. Isolate that host and port, allow only the MCP resource and its
necessary OAuth metadata, and keep health, administrative and signing
interfaces on separate private routes. Use authenticated, certificate-verified
TLS on the proxy-to-JAI hop. If the IdP is private, arrange its browser and
cloud endpoint routing according to Anthropic's OAuth tunnel instructions.
JAI requires independent approval of the concrete OAuth deployment and its
access boundary before activation. Anthropic tunnel interoperability has
not been live-tested by JAI.

[Enterprise tunnel availability and architecture](https://platform.claude.com/docs/en/agents-and-tools/mcp-tunnels/claude-enterprise/overview)
· [Tunnel security and authentication](https://platform.claude.com/docs/en/agents-and-tools/mcp-tunnels/claude-enterprise/security)
· [Tunnel OAuth configuration](https://platform.claude.com/docs/en/agents-and-tools/mcp-tunnels/claude-enterprise/oauth).

## Prepare the remote JAI connection offline { #prepare-jai-offline }

Use the [shared Linux runtime](mcp.md#install-the-shared-runtime) and matching JAI
{{ JAI_VERSION }} universal archive or source checkout. The common installer and
existing Lite Complete and Modular exports remain independent of provider accounts. A Claude remote custom connector uses its URL and sign-in settings
instead of an additional Claude-specific JAI ZIP.

Open a terminal in the source root using the approved Python environment.
Choose an unused directory with an existing parent outside the source tree
for the private runtime preparation output. For example, prepare read-only access for Claude web.

```sh
"$JAI_PYTHON" -B .ai/setup/web/mcp_package.py --root . --product read-only \
  prepare-runtime --provider anthropic --surface claude-web \
  --output "$HOME/jai-claude-read"
```

For Persistent Workflow Management, prepare a separate directory.

```sh
"$JAI_PYTHON" -B .ai/setup/web/mcp_package.py --root . --product persistent-workflow-management \
  prepare-runtime --provider anthropic --surface claude-web \
  --output "$HOME/jai-claude-workflows"
```

Preparation uses the canonical inventory and routing projection and writes
private unbound connection metadata (`connection.json`), a listener
configuration template (`listener.template.json`), and compiled inventory,
catalogue and state directories. The command prints the SHA-256 digest of
the connection declaration. It
requires no provider session, endpoint, credentials or subscription. The
permitted operations derive from the same registry used by ChatGPT Work.
The prepared information is for review and configuration. It grants no
access and starts no listener. For the other documented clients, substitute
`claude-desktop`, `claude-cowork` or `claude-code` for `claude-web`. Choose the
actual surface of the reviewed connection.

For governed execution use the separately prepared and enrolled
[governed service](../operations/governed-dispatch.md#connection-admission-and-job-handling).

## Configure and approve the listener

[Configure the standard authenticated listener](mcp.md#configure-and-approve-the-listener)
for read-only or persistent access. Use the provider-specific surface
and enrolled identity selected in the previous step. The governed listener
has [its own configuration and approval procedures](../operations/governed-dispatch.md#connection-admission-and-job-handling).

### Prepare the product qualification record

[Prepare the product qualification record](mcp.md#prepare-the-product-qualification-record)
for the exact reviewed runtime and capability, with applicable provider evidence.

### Obtain separate deployment approval

[Obtain separate deployment approval](mcp.md#obtain-separate-deployment-approval)
for the actual configuration. For the Claude Code loopback connection, omit
`--approved-edge` from the admission command and use the exact approved
loopback resource URL.

## Start and connect Claude

After the exact deployment is approved, run the local doctor and start the
listener under an appropriate foreground supervisor. Configure the approved
edge separately to route only the MCP endpoint and its OAuth discovery path.
Confirm the listener is available locally and anonymous tool requests receive
401 with the metadata challenge. With the approved route, an authorized
operator can then observe an actual Claude connection.

```sh
"$JAI_PYTHON" -B -P -m workflow_listener doctor --config "$JAI_CONFIG" \
  --introspection-secret-file "$JAI_OAUTH_SECRET_FILE" --approved-edge
"$JAI_PYTHON" -B -P -m workflow_listener serve --config "$JAI_CONFIG" \
  --introspection-secret-file "$JAI_OAUTH_SECRET_FILE" --approved-edge
```

1. On a personal Claude account, open the connectors page and select
   **Add custom connector** from **Add**. On a managed account, ask the
   authorized owner to add the connector under **Organization settings →
   Connectors** and choose the Web connector type. Check the exact current
   provider controls.
2. Enter the reviewed HTTPS resource URL and name. Select **OAuth** as the
   sign-in method and the client registration method approved for that IdP
   and connection. Use only the enrolled operator and permitted scopes.
3. Enable the connector for the individual conversation. Confirm the
   discovered tool inventory is the exact permitted subset of the prepared
   declaration for the actual token scopes and native lifecycle enrollment.
   The receipt relay tool `jai_submit_receipt` must be absent when native
   lifecycle enrollment is missing. Withdraw the deployment if any
   unauthorized tool is advertised. Perform an authorized synthetic lookup.
   For a persistent connection,
   exercise draft creation, retrieval and deterministic validation with test
   content. The [draft tool procedure](../operations/persistent-workflow-management.md#draft-tool-reference)
   explains the operations and restart recovery.
4. Record the observed product, client version, account plan, negotiated
   MCP protocol, tool inventory and outcome in the private deployment evidence.
   Anthropic documents a version discovery request with fallback to the
   older initialization exchange. Record whether Claude negotiated a revision
   supported by the JAI listener. Stop and
   withdraw the connection if authentication, discovery or the expected
   operation fails. Tool approval controls in Claude provide a user
   interface for decisions. JAI still enforces the granted operations,
   input contracts, object ownership and signed native authority.

For a separately approved Claude Code HTTP connection using loopback TLS,
set `deployment.exposure` to `loopback`. Use a resource URL whose host
matches the loopback binding (or `localhost`) and whose port matches the
listener. Use a TLS certificate that the client trusts, and omit
`--approved-edge` from the admission-scope, doctor and serve commands.
Set `JAI_MCP_URL` to the exact approved resource URL and register
the connection with the Claude Code command-line client. Use a distinct name
for each independently approved capability.

```sh
claude mcp add --transport http jai-read "$JAI_MCP_URL"
```

In the Claude Code session, use `/mcp` to complete the approved OAuth
sign-in, then follow the same discovery and synthetic operation checks.
[Claude Code remote MCP registration](https://code.claude.com/docs/en/mcp).

[Add a remote custom connector](https://support.claude.com/en/articles/11175166-getting-started-with-custom-connectors-using-remote-mcp)
· [Test your connector](https://claude.com/docs/connectors/building/testing)
· [MCP protocol version selection](https://claude.com/docs/connectors/building/elicitation)
· [Troubleshoot connector sign-in and connection failures](https://claude.com/docs/connectors/building/troubleshooting).

## Update and remove

Follow the [common update and removal procedure](mcp.md#update-and-remove)
for stopping the listener, backup, withdrawal of approval and recovery.
For a local connection, use the new approved client entry when updating.
To remove it from Claude Desktop, close the client, back up the client
configuration and remove only the JAI entry from `mcpServers`. For Claude Code,
remove the registered JAI server in its configured scope, for example
`claude mcp remove jai-read-only --scope local`.

For remote access, reconnect using the new reviewed URL and client enrollment
if those change. When removing a connection, disable and remove it from the
Claude connector settings. For an organization connector, the authorized owner
removes it for all members. For Claude Code, remove the HTTP server in its
configured scope (for example `claude mcp remove jai-read --scope local`).
Follow the common procedure to withdraw approval,
OAuth grants and the private route, and stop the listener.

## Verification status

The common MCP operations, canonical schemas, durable draft storage, native
signature verification and Fabric integration build on the existing JAI
qualification. The provider-independent local stdio transport, operation
inventory, local deployment authorization and state recovery are verified
using an offline MCP protocol client. The Claude-compatible remote metadata,
OAuth connection binding and capability enforcement have local tests as
well. Actual activation in Claude Desktop, local Cowork or the Claude Code
client remains unobserved, including client-specific discovery and tool
approval behavior. Claude custom connector OAuth sign-in, provider-side
discovery and remote tool invocation also remain unobserved. These provider
observations require separate owner authorization for the actual deployment.
The provider-documented cloud bridge and Enterprise tunnel have no live JAI
qualification.

## Costs and data

See the [shared costs and data responsibilities](mcp.md#costs-and-data).
Claude subscriptions, included allowances, additional usage and hosting costs
are managed by the user or organization's administrator. A Claude MCP
connection does not require an Anthropic developer API key. A separately
selected direct Anthropic API carrier requires its own authorized account and
credential, and its usage is billed separately.

[Anthropic pricing](https://claude.com/pricing/)
· [Usage credits for paid Claude plans](https://support.claude.com/en/articles/12429409-manage-usage-credits-for-paid-claude-plans).
