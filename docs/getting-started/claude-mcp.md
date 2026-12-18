# Connect JAI to Claude and other MCP clients

Use this guide to let a compatible assistant look up authorized JAI
information or manage durable workflow drafts. Model Context Protocol (MCP)
is a standard for calling tools supplied by a service you operate. JAI runs
on your Linux computer or service host, stores your records there and checks
every call against the configured permissions. With Claude, Anthropic runs
the model and receives the tool arguments and results used in the
conversation, including when JAI itself runs on your computer.

Choose one capability for each connection.

| Capability | What the connected assistant can do |
| --- | --- |
| Read-only access | Look up the catalogue, professional role and workflow contracts, status, evidence and artifact metadata within the enrolled operator's grants. The service exposes seven read-only operations. |
| Persistent Workflow Management | Create draft engagements, store and recover drafts, validate their integrity, progress a draft and relay an authorized native lifecycle decision. The listener and its state are separately configured and authorized. |

Persistent Workflow Management cannot accept or release an artifact, sign a
human decision or dispatch governed specialist work. Native JAI workflows in
Claude Code and Codex are available separately. The chat provider and the
software that runs a specialist assignment are independent choices. The
governed execution development implementation supports Codex, Claude Code
and direct OpenAI and Anthropic API worker carriers selected through trusted service
configuration. Direct API execution uses an authorized developer project or API workspace and
API key, independently of Claude's connection and account. Governed work
requires its own deployment and authorization. The Claude Code, OpenAI API and Anthropic API
carriers and the live Claude governed connection still require separate
observations.
[Governed execution requirements](../operations/governed-dispatch.md#jai-governed-workflow-execution).

## Choose the simplest connection for your needs

| Connection | Where JAI runs | Public endpoint and authorization |
| --- | --- | --- |
| [Local standard input/output (stdio)](#local-stdio-connection) | The client starts a JAI subprocess on the same Linux computer and exchanges messages over its input and output streams. | No network listener, public endpoint, OAuth registration or tunnel. A machine administrator approves the local operating-system account, actual configuration, runtime and capability. Choose this when your client can start a local MCP server. |
| [Remote Streamable HTTP](#remote-access-with-authentication) | A JAI listener on a Linux host serves the network client, including Claude custom connectors, over Hypertext Transfer Protocol (HTTP). | Hosted Claude connectors need a reachable encrypted HTTP (HTTPS) endpoint through an approved network boundary. Open Authorization (OAuth) authenticates the user and tool grants, together with independent JAI deployment approval. |
| [Claude Code loopback HTTP](#start-and-connect-claude) | A JAI listener and Claude Code run on the same Linux host. | A loopback-only encrypted HTTP endpoint needs OAuth and JAI deployment approval. Use local stdio for a simpler same-host setup. |
| [ChatGPT Work private connection](chatgpt-mcp-read-only.md) | Your Linux host runs the JAI service behind OpenAI Secure MCP Tunnel. | Eligible workspace and OpenAI Platform tunnel permissions, single-operator access boundary and approved deployment. The existing private route has its own provider-specific authorization. |
| [Anthropic Enterprise tunnels](#enterprise-private-tunnels) | A protected Linux service behind a private outbound network route. | Eligible Enterprise organization, tunnel permissions, OAuth and separate JAI route qualification. Provider-documented, with actual JAI interoperability still unobserved. |

The provider-independent local adapter supports read-only access and
Persistent Workflow Management. The matching universal distribution contains
both transports, the server and its canonical operation catalogue. Provider
subscriptions and account settings still govern use of the client.

## Check Claude eligibility and choose a connection

Anthropic's public documentation checked 18 December 2026 describes the
following options. Confirm the controls in your account before purchasing
a plan. These provider entitlements do not establish live JAI connectivity.

| Product | Remote custom connector | Local connection |
| --- | --- | --- |
| Claude on the web | Free (one custom connector), Pro, Max, Ultra, Team and Enterprise. | A local process on your computer cannot be reached directly by the web client. |
| Claude Desktop | Same remote connector entitlement as Claude web. | Desktop chat is available on Free and paid plans. Anthropic documents local MCP servers configured in `claude_desktop_config.json`. Use JAI's stdio adapter on Linux where the client and organization policies permit the configuration. |
| Claude Cowork | Cowork requires Pro, Max, Ultra, Team or Enterprise. Web and mobile are available on Team in beta and on Enterprise when enabled by an owner. | A Cowork session actually running on the computer can use local MCP servers. On Pro, Max and Ultra, new Cowork sessions run in the cloud on all surfaces since 6 October 2026. Older local sessions can continue. |
| Claude Code | Its command-line client supports remote HTTP and other MCP transports. An eligible paid Claude plan, Console account or approved alternate provider is needed for Claude Code. | Standard input/output (stdio) can connect a local MCP subprocess. Organisation controls and project trust apply. |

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

Team plans require an Owner or Primary Owner to add a custom connector to
the organisation. Enterprise additionally permits a custom role with
**Manage access to Libraries**. Each user connects and signs in individually.
The Free plan's single remote custom connector limit means you must choose
one remote capability at a time if you only have that entitlement. Cowork
itself is a paid feature.

[Custom connectors and plan eligibility](https://support.claude.com/en/articles/11175166-getting-started-with-custom-connectors-using-remote-mcp)
· [Local MCP servers in Claude Desktop](https://support.claude.com/en/articles/10949351-getting-started-with-local-mcp-servers-on-claude-desktop)
· [Install Claude Desktop and check supported operating systems](https://support.claude.com/en/articles/10065433-installing-claude-desktop)
· [Cowork on web, desktop and mobile](https://support.claude.com/en/articles/15520349-use-claude-cowork-on-web-desktop-and-mobile)
· [Claude Code MCP client](https://code.claude.com/docs/en/mcp)
· [Claude Code account setup](https://code.claude.com/docs/en/setup).

## Local stdio connection

This is the simplest JAI connection when a compatible client can start a
local subprocess on Linux. The client sends MCP requests over the process's
standard input, and JAI returns MCP messages over standard output. Diagnostic
messages use standard error. The process opens no network listener. OAuth,
Transport Layer Security (TLS) certificates, network routes and tunnel identifiers are unnecessary for
this transport. A cloud model still exchanges conversation and tool data
through the client.

The machine administrator authorizes a particular unprivileged Linux user,
runtime, capability and private configuration before use. The operator's
real and effective operating-system user IDs must match that approval. The
connection trusts the local account and the process controlling its input
and output streams. Use a protected account and trusted client, and keep
untrusted programs and clients from launching the approved configuration
or accessing its files. Other programs under the same account share its
operating-system privileges. Client software name or a message claiming a
particular operator does not grant access. JAI still checks tool capability,
operator enrollment, object ownership and native human authority for each
operation.

### Prepare the local runtime and client configuration

Download and verify the matching universal JAI source archive from
[GitHub Releases](https://github.com/leogalambos/JAI/releases) or use the
matching source checkout. Keep the source tree available at a stable
absolute path. Use the approved Python executable with the pinned runtime
dependencies from `.ai/setup/web/requirements-read-only.txt` already
installed, and an approved OpenSSL installation for the native verification
runtime pin. Choose a new private preparation directory with an existing
parent outside the source tree. No provider account is required to prepare
the connection.

Open a terminal as the unprivileged user who will run the local MCP client,
in the verified JAI source directory. Set `JAI_PYTHON` to the absolute path
of the approved Python executable and `JAI_ROOT` to the absolute source
directory. Set `JAI_LOCAL` to the private preparation directory. For read-only
access, prepare the directory as follows.

```sh
JAI_ROOT="$(pwd -P)"
JAI_LOCAL="$HOME/jai-local-read"
"$JAI_PYTHON" -B .ai/setup/web/mcp_package.py --root "$JAI_ROOT" \
  --product read-only prepare-local --output "$JAI_LOCAL"
```

For Persistent Workflow Management, use the following command and a
separate preparation directory. Keep read-only and persistent configurations
and state separate.

```sh
JAI_LOCAL="$HOME/jai-local-workflows"
"$JAI_PYTHON" -B .ai/setup/web/mcp_package.py --root "$JAI_ROOT" \
  --product persistent-workflow-management prepare-local --output "$JAI_LOCAL"
```

Preparation writes the canonical inventory and catalogue, a private state
directory, `connection.json` containing the unbound capability declaration,
`listener.template.json` for the private listener configuration, and
`client-config.json` containing the local client configuration snippet. The
snippet uses the absolute path of the Python executable running preparation.
To prepare with a different approved executable, use `--python` with its
absolute path and set `JAI_PYTHON` to that same executable for the subsequent
runtime, approval and client commands. Preparation writes only the selected directory. Client
configuration and machine approval are separate steps.

### Configure and approve the local deployment

Copy the freshly prepared listener template to `listener.json` in the same
directory, keeping mode `0600` (read and write for its owner). Preserve the
generated catalogue and capability fields and the private directory's
permissions. Use canonical absolute paths for the source, catalogue, state,
configuration and approval inputs. Use separate directories for independently
approved connections.

```sh
JAI_CONFIG="$JAI_LOCAL/listener.json"
install -m 0600 "$JAI_LOCAL/listener.template.json" "$JAI_CONFIG"
```

Review the local settings with the machine administrator.

1. Assign an operator-reviewed, stable connection label in `connection.id`
   and put the 256-bit Secure Hash Algorithm (SHA-256) digest of the local access-boundary review in
   `connection.access_boundary_sha256`. That review identifies the trusted
   operating-system account, client/launch path, private files and permitted
   capability. Record the approved `enrollment.tenant`, `enrollment.subject`
   and `enrollment.client_id` as stable local identity labels. They are
   administrator-reviewed identifiers, with no external OAuth registration.
   Use identifiers without spaces, such as `local-operator` or
   `workstation-connection`.
2. Keep the generated local scope and transport identity. Enter an
   operator-reviewed workspace label in `scope.workspace` and retain
   `unobserved` in `scope.host_version`. Set `listener_until` as an integer
   UTC epoch time (seconds since 1 January 1970), at most 24 hours ahead.
   UTC means Coordinated Universal Time.
3. If the persistent listener may relay a signed lifecycle decision,
   independently enroll that native engagement and decision purpose using
   the [receipt procedure](../operations/persistent-workflow-management.md#relay-a-lifecycle-decision).
   Set `native.root` to the absolute protected journal directory and
   `native.bindings` to the verified records containing `engagement`,
   `native_id`, `ledger`, `scope` and `trust_sha256`. Retain the generated
   `native: null` for read-only access or a persistent connection without
   an approved native enrollment.
4. Compute the runtime manifest and product scope with the approved Python
   executable. These local commands do not start a listener or contact a
   provider.

```sh
JAI_LOCAL_SERVER="$JAI_ROOT/.ai/setup/web/local_mcp.py"
"$JAI_PYTHON" -I -B "$JAI_LOCAL_SERVER" runtime-manifest --config "$JAI_CONFIG"
"$JAI_PYTHON" -I -B "$JAI_LOCAL_SERVER" product-scope --config "$JAI_CONFIG"
```

The product qualification and machine approval have separate purposes. The
independent qualification review and owner acceptance establish that the
returned product scope matches the reviewed runtime, source, catalogue,
capability and policy. After genuine acceptance, the authorized operator
prepares the private local qualification receipt using these fields.

| Field | Accepted record content |
| --- | --- |
| `schema_version` | `jai-web-local-mcp-product/1` |
| `status` | `PASS`, after independent verification and owner acceptance |
| `acceptance_route` | `COMPOSITIONAL` |
| `local_protocol` | `VERIFIED` |
| `provider_observation` | `NOT_OBSERVED` |
| `scope` | Complete JSON object returned by `product-scope`, unchanged |
| `witnesses` | JSON object with exact SHA-256 digests of the accepted evidence |

Include `local_delta`, `reused_common` and `owner_decision` witness keys
for the locally verified changes, applicable accepted common evidence and
the owner's actual acceptance decision. Persistent Workflow Management also
requires the `native_authority` witness for the applicable native signature
and verification evidence. Keep the referenced evidence privately available
for review. Save the receipt as a private service-owned file with mode
`0600`. Enter its absolute path in `product_receipt` and its `local_delta`
witness digest in `scope.fixture` in the listener file. A local protocol
test establishes behavior of the JAI service, while activation through any
particular Claude product still needs a separate observation.

After the configuration and receipt are in place, compute the deployment
pins for machine-administrator review.

```sh
"$JAI_PYTHON" -I -B "$JAI_LOCAL_SERVER" admission-scope --config "$JAI_CONFIG"
```

The administrator uses the reported pins in the protected approval record.
Read-only approval is stored at `/etc/jai/local-mcp-read-admission.json`.
Persistent Workflow Management uses
`/etc/jai/local-mcp-workflow-admission.json`. Use `schema_version`
`jai-web-local-mcp-admission/1`, `decision` `APPROVE`, `profile` copied
verbatim from the reviewed private configuration, `deployment_sha256`,
`product_sha256`, `access_boundary_sha256`, `service_uid`, `approved_from`
and `approved_until`. Both approval times are integer UTC epoch seconds.
The approved window must satisfy
`approved_from <= now < listener_until <= approved_until <= approved_from + 86400`.
The root-owned approval file and its protected ancestor directories must
have no group or other write access. The service user needs read access.
The administrator verifies the exact account, configuration, runtime,
capability and access-boundary evidence before approving. Withdraw or renew
the approval when any of these inputs changes or the approval expires.
Each fixed approval file identifies one reviewed deployment. Replacing it
withdraws approval for the previous connection of that capability.

### Connect the authorized client

Once the machine administrator has approved the actual connection, verify
the local configuration as the service user.

```sh
"$JAI_PYTHON" -I -B "$JAI_LOCAL_SERVER" doctor --config "$JAI_CONFIG"
```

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

Choose a distinct name for each capability. Claude Code's default local
scope keeps the configuration private to the current project. Consult the
[Claude Code MCP scopes and CLI guide](https://code.claude.com/docs/en/mcp)
if an authorized administrator needs to configure a broader scope. The
client starts JAI itself when it connects. The transport requires no
separate background server or listening port.

Initially use authorized synthetic data. Confirm the client discovers exactly
the allowed tools from `connection.json`. A read-only connection exposes
seven operations for catalogues, status, evidence and artifact metadata.
Persistent Workflow Management also exposes the authorized draft operations.
The receipt relay tool requires native lifecycle enrollment. Check a permitted
read, and for persistent access create and recover a synthetic draft and run
its deterministic validation. Withdraw the deployment if any additional
unauthorized tool appears. Record the client, version, operating system,
negotiated MCP protocol revision, configuration and actual discovery outcome
privately. These client-side
observations remain unverified until separately performed.

JAI exits when the client closes its input stream. Clients may also terminate
their local subprocesses, and exact client-specific shutdown behavior remains
unobserved by JAI. The service keeps committed draft state in the approved state directory, and reopening
the connection after a restart recovers the saved state. Retry an uncertain
mutation with its original arguments and idempotency key (the identifier
used to recognize a repeat request). See the [persistent workflow procedure](../operations/persistent-workflow-management.md)
for draft recovery, verification and backup.

[MCP standard input/output transport](https://modelcontextprotocol.io/specification/latest/basic/transports/stdio)
· [Configure a local MCP server](https://modelcontextprotocol.io/docs/develop/connect-local-servers)
· [Claude Code local MCP registration and shutdown](https://code.claude.com/docs/en/mcp).

## Remote access with authentication

The JAI server uses Streamable HTTP, the MCP transport over Hypertext
Transfer Protocol (HTTP). Anthropic recommends this transport and also
supports the older HTTP plus Server-Sent Events (SSE) protocol. JAI uses its
existing stateless Streamable HTTP listener. No Anthropic software development
kit (SDK) or model application programming interface (API) is required on
the JAI host.

For remote access without a private tunnel, Anthropic must be able to reach
your connector over the internet on HTTPS port 443 (HTTP protected by
Transport Layer Security, TLS). Use a dedicated approved HTTPS edge that
restricts inbound traffic to the necessary routes and Anthropic's published
outbound Internet Protocol (IP) address ranges. Keep the JAI listener and
its private database on your host behind the edge. Restrict its network
access and use TLS certificate verification between the edge and listener.
A public network address never grants tool access by itself.

The connection requires Open Authorization (OAuth) 2.0. JAI implements the
resource server and checks access tokens through a configured external
identity provider (IdP). The IdP must supply the authorization, consent,
client registration, token issuance and token refresh machinery. Use a
separate registered OAuth client per JAI connection and grant the exact
resource Uniform Resource Locator (URL), enrolled operator identity and scopes. The local JAI enrollment
and operation policy apply additional restrictions to every token.

The IdP must support authorization code exchange with Proof Key for Code
Exchange (PKCE) using the 256-bit Secure Hash Algorithm (SHA-256) challenge
method, and opaque bearer access
tokens with HTTPS token introspection. JavaScript Object Notation (JSON) Web Token (JWT) wire formats are
outside the current JAI token contract. Configure the introspection endpoint
on the exact issuer origin and ensure it returns the active status, issuer,
client identifier, subject, resource audience, expiry and scope of each token.
The response must include a bearer `token_type` and only permitted JAI
scopes. Configure the IdP to omit additional, unrelated scopes.
Use an independently enrolled introspection credential kept on the JAI host.

For Claude web, Desktop, mobile and Cowork remote connectors, register the
exact callback URL `https://claude.ai/api/mcp/auth_callback`. Use a client
identity you can establish before granting live access. Claude supports
Dynamic Client Registration (DCR), a Client ID Metadata Document (CIMD) or a
client registered by your administrator. If a client identity changes,
review and re-enroll it before making the service available. Claude Code
uses loopback callback URLs on ephemeral ports, so its client registration
needs the separate native callback rules in Anthropic's documentation.

Use a canonical MCP URL with a lowercase scheme and host, no trailing slash,
fragment or default port. The edge must preserve the resource URL and its path. JAI responds to an
unauthenticated protected call with HTTP status 401 and the OAuth
protected-resource metadata pointer. That metadata advertises only the
configured resource and scopes and one authorization server. The IdP's
metadata, registration and token URLs must be reachable by Claude, with
the browser sign-in endpoint reachable by the operator. Plan for access
token refresh and revocation. Never place tokens in a URL, package, chat
message or log. Anthropic supports fixed shared credentials and unauthenticated
connectors in some circumstances. JAI requires its separately enrolled user
identity and authorization scopes for remote access.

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

Use the matching universal JAI source archive from
[GitHub Releases](https://github.com/leogalambos/JAI/releases) or its matching
source checkout and verify it before use. The common installer and the
existing Lite Complete and Modular exports remain independent of provider
accounts. A Claude remote custom connector uses its URL and sign-in settings
instead of an additional Claude-specific JAI ZIP.

On Linux, use the matching Python environment with source-build and MCP
runtime dependencies already installed. Use the versions declared in
`.ai/setup/web/requirements-read-only.txt` and provision the dependencies
from your approved sources before offline preparation. Open a terminal in the source root.
Choose an unused directory with an existing parent outside the source tree
for the private runtime preparation output. For example, prepare read-only access for Claude web.

```sh
python3 -B .ai/setup/web/mcp_package.py --root . --product read-only \
  prepare-runtime --provider anthropic --surface claude-web \
  --output "$HOME/jai-claude-read"
```

For Persistent Workflow Management, prepare a separate directory.

```sh
python3 -B .ai/setup/web/mcp_package.py --root . --product persistent-workflow-management \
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

## Configure and approve the listener

The next steps require an operator and a machine administrator. The independent
product qualification receipt must cover the exact runtime and capability you
intend to deploy. A prepared connection declaration or a verified release
archive does not grant deployment approval. The existing live ChatGPT receipt
is specific to its approved provider and cannot establish Claude connectivity.
If the required qualification or authority is unavailable, keep the service
disabled. Start with a synthetic dataset for any independently authorized
connection observation.

1. Run the server as a dedicated unprivileged user on your JAI host. Copy
   the generated `listener.template.json` to a private configuration file
   with mode `0600`, retaining its generated catalogue and capability
   fields. Keep its parent directory and state private. Prepare the separate
   TLS certificate chain and key, external IdP registration and the
   introspection secret file, with ownership restricted to the service user.
2. Fill in the template. Use the exact canonical resource URL of the
   approved HTTPS edge, with the read-only path `/jai/read/mcp` or workflow
   path `/jai/workflows/mcp`. Keep the actual listener on loopback. Assign
   distinct listener ports and private locations if both services run at once.
3. Assign a stable private label to `connection.id` for the reviewed
   registration. Record the access-boundary review digest, operator subject,
   tenant, OAuth client ID, workspace, surface and actual subscription plan.
   For a personal account, including Free, use a stable owner-reviewed
   personal account or workspace label. Enter the observed client version
   in `scope.host_version`, or the literal `unobserved` when unavailable.
   The OAuth client, issuer, subject, exact resource
   audience and local tenant enrollment establish access. The deployment label
   identifies the reviewed registration. Keep the prepared catalogue and
   policy pins. Set `listener_until` and `secret_until` as integer UTC epoch
   seconds (seconds since 1 January 1970). Keep the listener window within
   24 hours and the introspection credential valid through its end
   (`secret_until >= listener_until`). UTC means Coordinated Universal Time.
4. Review the capability scopes with the IdP administrator. Grant only the
   scopes advertised by the selected listener, with the read-only
   permissions limited to `catalog:read`, `engagement:read` and
   `artifact:read`. If the persistent listener may relay a signed lifecycle
   decision, independently enroll that native engagement and purpose as in
   the [receipt procedure](../operations/persistent-workflow-management.md#relay-a-lifecycle-decision).
   Set `native.root` to the absolute protected journal directory and
   `native.bindings` to the verified records containing `engagement`,
   `native_id`, `ledger`, `scope` and `trust_sha256`.
5. Compute the exact runtime and product scope, complete product
   qualification, then prepare the separate deployment pins and obtain the
   machine administrator's approval as described below.

### Prepare the product qualification record

Set `JAI_ROOT` to the absolute path of the matching source tree, `JAI_PYTHON`
to the approved Python executable, `JAI_CONFIG` to the private listener file
and `JAI_OAUTH_SECRET_FILE` to the protected introspection credential file.
Compute the runtime manifest and product scope. These commands do not open
a service port or require a provider account.

```sh
export PYTHONPATH="$JAI_ROOT/.ai/setup/web:$JAI_ROOT/.ai/runtime/tools"
"$JAI_PYTHON" -B -P -m workflow_listener runtime-manifest --config "$JAI_CONFIG"
"$JAI_PYTHON" -B -P -m workflow_listener product-scope --config "$JAI_CONFIG"
```

The independent qualification review and owner acceptance must establish
that the output of `product-scope` matches the actually verified source,
runtime, tool schemas, policy and provider compatibility. Only after these
steps, the authorized operator prepares a private JSON qualification receipt
with the following fields. Record the actual reviewed evidence and owner
decision. A locally generated declaration alone is insufficient.

| Field | Accepted record content |
| --- | --- |
| `schema_version` | `jai-web-remote-mcp-product/1` |
| `status` | `PASS`, only after independent verification and owner acceptance. |
| `acceptance_route` | `COMPOSITIONAL` |
| `provider_compatibility` | `DOCUMENTED` |
| `provider_observation` | `NOT_OBSERVED` |
| `scope` | The complete JSON object returned by `product-scope`, unchanged. |
| `witnesses` | A JSON object containing the exact SHA-256 digests of the accepted evidence below. |

Supply the `provider_documentation`, `local_delta`, `reused_common` and
`owner_decision` witness keys. They identify the official provider
compatibility evidence, locally verified implementation changes, applicable
accepted common evidence and the owner's actual acceptance decision,
respectively. Persistent Workflow Management also requires the
`native_authority` witness identifying the applicable native lifecycle
signature and verification evidence. Keep the evidence records privately
available for independent review. The declared provider compatibility and
observation fields preserve the distinction between local product testing
and an actual Claude invocation.

Store the receipt as a private service-owned file with mode `0600`. Set
`product_receipt` in the listener file to its absolute path and copy the
receipt's `witnesses.local_delta` digest into `scope.fixture`.

### Obtain separate deployment approval

The machine administrator reviews the qualification and the exact connection,
operator, resources, access controls, transport and payload limits, private
state, runtime and expiry before provisioning the machine approval. The
approved edge must strip forwarding headers, preserve the external Host and
raw path, enforce transport limits and prevent direct access to the private
listener. Protect tool data and tokens from access and body logging at every
hop.

After the receipt and all configuration values are in place, compute the
deployment digest without starting a service.

```sh
"$JAI_PYTHON" -B -P -m workflow_listener admission-scope --config "$JAI_CONFIG" \
  --introspection-secret-file "$JAI_OAUTH_SECRET_FILE" --approved-edge
```

The `--approved-edge` option selects an independently approved network
boundary. It does not configure or publish one. Supply it only for that
reviewed external route. The administrator retains the review evidence
and approval separately from the service's writable files.

The machine administrator uses the output of `admission-scope` for the
root-owned approval record. The separate files are
`/etc/jai/remote-mcp-read-admission.json` for read-only access and
`/etc/jai/remote-mcp-workflow-admission.json` for Persistent Workflow
Management. The record uses `schema_version` `jai-web-remote-mcp-admission/1`,
`decision` `APPROVE`, `profile` copied verbatim from the reviewed private
configuration, `deployment_sha256`, `product_sha256`, `access_boundary_sha256`,
`service_uid`, `approved_from` and `approved_until`. Use the reported pins,
the listener's user ID and integer UTC epoch seconds for both approval times.
At activation the window must satisfy
`approved_from <= now < listener_until <= approved_until <= approved_from + 86400`.
The approval record and its ancestor directories must be root-owned,
without group or other write access. The service user needs read access.
Write access belongs to the machine administrator. An approval for one
capability cannot activate the other.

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

Before updating, stop the connection, withdraw its approval and back up your
private data. Persistent workflow recovery requires its state directory and
any independently managed native engagement journals. Prepare the new version
in a new private directory with the matching release sources and dependencies.
Recheck the product evidence, configuration and approved deployment pins.
For a local connection, use the newly approved client entry and keep the
other client entries intact. For a remote connection, reconnect the Claude
connector with the new reviewed URL and client enrollment if those change.
Retain the previous verified sources and state backups for rollback, subject
to your data retention policy.

For local removal, close the client to stop the JAI subprocess. In Claude
Desktop, back up and edit the client configuration and remove only the
JAI entry from `mcpServers`. For Claude Code, remove the JAI server in its
configured scope (for example `claude mcp remove jai-read-only --scope local`).
Other compatible clients have their own removal procedures. The machine
administrator withdraws the corresponding `/etc/jai/local-mcp-…-admission.json`
approval. Keep or delete the private preparation directory and state based
on the operator's agreed retention policy. The generated `client-config.json`
is a snippet, so removing that file alone leaves a registered client entry
in place.

For removal, disable and remove the connector from the Claude connectors
settings. For an organisation connector, the authorized owner removes it
for all members. Withdraw the JAI machine approval and IdP grants and tokens,
close the external route and stop the listener. Keep or delete the private
runtime, certificate materials and state according to the operator's agreed
retention and credential policies. These directories are private deployment
state, independent of the universal installation and the managed Lite
exports. [Update and remove the installed runtime](update-uninstall.md).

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

The user or the organisation's administrator manages Claude subscription
fees, included allowances, extra usage, account permissions and any
hosting and network costs. A connector call can consume Claude usage
allowance. This JAI server makes no commercial model API calls. Data
returned through tools can enter the conversation and is subject to the
provider's data and retention settings. Use only material authorized for
that disclosure.

[Anthropic pricing](https://claude.com/pricing/)
· [Usage credits for paid Claude plans](https://support.claude.com/en/articles/12429409-manage-usage-credits-for-paid-claude-plans).
