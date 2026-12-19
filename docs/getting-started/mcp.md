# Connect JAI to MCP clients

**JAI {{ JAI_VERSION }}.** Model Context Protocol (MCP) is a standard that lets
an AI assistant call tools supplied by a service. JAI runs on your Linux
computer or service host. It checks each request and keeps workflow state
and authorized records on storage you operate. The AI client sends tool
arguments and receives results, which may enter the conversation on the
model provider's infrastructure.

## Choose the capability

Choose one capability for each independently approved connection.

| JAI product | Available operations |
| --- | --- |
| Read-only Access | Seven read operations expose the role and workflow catalogue, status, evidence and artifact metadata within the enrolled operator's grants. |
| Persistent Workflow Management | Create, save, recover and validate workflow drafts, and relay an authorized native lifecycle decision if separately enrolled. |
| Governed Workflow Execution | Control host-enrolled native jobs, run bounded specialist assignments, preserve independent review and relay separately authorized native lifecycle, acceptance and release decisions. See [governed execution](../operations/governed-dispatch.md#jai-governed-workflow-execution). |

Persistent Workflow Management cannot dispatch governed specialist work,
sign a human decision or formally accept or release an artifact. Governed
Workflow Execution requires a separately approved service and execution
carrier. Each service grants only its configured operations and permissions.

## Choose a client and connection

Read your client's guide for provider-specific registration, account and
permission requirements.

- [ChatGPT](chatgpt-mcp.md) covers all three products and the private OpenAI tunnel.
- [Claude](claude-mcp.md) covers local Claude Desktop and Claude Code, authenticated remote connectors and Enterprise private tunnels.
- [Codex](codex-mcp.md) covers the optional local MCP connection, native JAI installation and managed worker execution.

| Client / surface | Transport and authentication | JAI implementation and observation |
| --- | --- | --- |
| ChatGPT Work | Private OpenAI Secure MCP Tunnel over Streamable Hypertext Transfer Protocol (HTTP), with a restricted tunnel credential, a reviewed exclusive single-operator boundary and local mutual Transport Layer Security (mTLS). | All three products have an unbound ChatGPT distribution qualified by applicable verified composition. Previously observed private read-only connection. Persistent and governed client-side write invocation and exact current artifact attachment remain unobserved. |
| ChatGPT web / Desktop remote custom MCP | Provider-documented remote MCP apps, with eligibility and administrator controls. | Use the documented JAI private Work route. Generic ChatGPT remote OAuth client registration and web or Desktop activation remain unqualified. |
| ChatGPT Desktop local MCP | Provider-documented local servers on supported Desktop clients. | Local JAI read-only and persistent standard input/output service exists. JAI Desktop integration remains unobserved. |
| Claude Desktop or eligible locally running Cowork, Claude Code | Standard input/output (stdio), local Linux account and administrator approval. | Read-only and persistent service are locally verified through an offline protocol client. Claude activation remains unobserved. |
| Claude web, Desktop, Cowork and Claude Code remote connections | Streamable HTTP over an approved HTTPS boundary, Open Authorization (OAuth) with an external identity provider. Claude Code may also use loopback HTTPS with OAuth. | All three product connections are implemented and locally verified with scripted clients. Claude discovery, sign-in and invocation remain unobserved. |
| Claude Enterprise private tunnel | Provider-documented outbound network route, still requiring OAuth identity and exact deployment approval. | Specific JAI tunnel interoperability remains unobserved. |
| Codex command-line interface (CLI), IDE extension and compatible local clients | Provider-documented stdio, local Linux account and administrator approval. | Read-only and persistent service are locally verified. Codex MCP discovery and invocation remain unobserved. |
| Codex remote MCP | Provider-documented Streamable HTTP with supported bearer or OAuth authentication. | Current JAI remote preparation has registered Claude surfaces only. No registered or qualified Codex remote connection exists. |

Local MCP uses the same server operations as network access. The local adapter
has no listening port and supports Read-only Access and Persistent Workflow
Management. Governed Workflow Execution uses the protected network listener.
The current JAI listener uses Streamable HTTP, with no legacy HTTP plus
Server-Sent Events (SSE) transport. No public anonymous service is supported.
The private single-operator tunnel is an explicitly scoped access-boundary
exception to per-user OAuth, with its own deployment qualification.

The local service is verified on Linux x86-64. An eligible client on another
operating system can use a separately approved remote Linux JAI deployment.
Check [provider account and access requirements](provider-access.md) for
your particular client, account, administrator permissions and plan.

## MCP clients and execution carriers

A [native JAI installation](install.md) gives Codex or Claude Code integrated
roles, workflows and runtime tools. An MCP client calls the operations of an
already approved JAI service. It may run independently of the native JAI
installation. A managed execution carrier runs a specific specialist assignment
issued by the native workflow on the service host. The administrator chooses
the carrier and account independently of which assistant connects over MCP.

The governed service implements Codex App Server, Claude Code CLI, the OpenAI
Responses API and the Anthropic Messages API carriers. Codex App Server is the
native Codex worker-control interface. An actual isolated Codex author and
independent reviewer handoff has been accepted in its recorded environment.
The other carriers have offline verification and require their own live
qualification before an applicable production deployment. API carriers
require a separately authorized developer project or workspace, protected API
credential and model. See [host and worker boundaries](../operations/governed-dispatch.md#host-and-worker-boundaries).

A successful local protocol test establishes JAI service behavior. Provider
documentation establishes advertised client capability. An actual client
connection, eligible tenant, exact imported artifact, signed native authority
and approved deployment each need evidence appropriate to that claim. The
published distributions are unbound and may use verified component evidence.
Their installation alone grants no permission to operate a service or invoke
an execution carrier.

## Install the shared runtime

Download the version-matched `ai-it-house-universal-{{ JAI_VERSION }}.zip` from
[JAI Releases](https://github.com/leogalambos/JAI/releases) and
[verify its checksum](../reference/versioning.md#verify-a-download), then extract
it on the Linux host. You can also use the matching verified source checkout.
Keep the source at a stable absolute path, since the connection configuration
references its server. The universal archive contains the common MCP server,
local adapter, authenticated listeners and canonical catalogue. No separate
server package is required for Codex or Claude. ChatGPT's plugin ZIPs contain
client connection and tool declarations, with installation instructions in the
[ChatGPT guide](chatgpt-mcp.md).

Open a terminal as the intended unprivileged service user in the extracted
directory or source root. The following example uses Python 3.15 with virtual
environments and pip. Use an approved OpenSSL installation for native signature
verification and an accurate system clock. Use local storage with SQLite 3.37
or later and Python serialization support. Prepare the separate Python
runtime from approved sources.

```sh
umask 077
JAI_ROOT="$(pwd -P)"
JAI_RUNTIME="$(mktemp -d "$HOME/jai-mcp-runtime.XXXXXXXX")"
python3.15 -m venv "$JAI_RUNTIME/python"
JAI_PYTHON="$JAI_RUNTIME/python/bin/python"
"$JAI_PYTHON" -m pip install -r "$JAI_ROOT/.ai/setup/web/requirements-read-only.txt"
"$JAI_PYTHON" -m pip check
```

For an offline installation, follow the [approved wheel installation procedure](../operations/read-only-chatgpt-setup.md#offline-dependency-installation).
Provider credentials and model execution are unnecessary for offline preparation.
Native JAI installation and optional Lite exports have their own
[installation instructions](install.md).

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

Use the [shared runtime](#install-the-shared-runtime) prepared above,
including its approved Python executable and stable source path. Choose a new private preparation directory with an existing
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
particular client still needs a separate observation.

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

Register the connection using the command and arguments exactly as generated
in `client-config.json`. That file is a configuration snippet. Use your
client's supported registration command or configuration syntax, preserving
its other settings. Choose a distinct name if an existing entry conflicts.
The client starts JAI itself. See [Claude local registration](claude-mcp.md#connect-the-authorized-client)
or [Codex registration](codex-mcp.md).

Initially use authorized synthetic data. Confirm the client discovers exactly
the permitted subset of the tools declared in `connection.json` for the
configured capability and native enrollment. A read-only connection exposes
seven operations for catalogues, status, evidence and artifact metadata.
Persistent Workflow Management also exposes the authorized draft operations.
The receipt relay tool requires native lifecycle enrollment. Check a permitted
read, and for persistent access create and recover a synthetic draft and run
its deterministic validation. Withdraw the deployment if any additional
unauthorized tool appears. Record the client, version, operating system,
negotiated MCP protocol revision, configuration and actual discovery outcome
privately. These client-side observations remain unverified until separately
performed.

JAI exits when the client closes its input stream. Clients may also terminate
their local subprocesses, and exact client-specific shutdown behavior remains
unobserved by JAI. The service keeps committed draft state in the approved state directory, and reopening
the connection after a restart recovers the saved state. Retry an uncertain
mutation with its original arguments and idempotency key (the identifier
used to recognize a repeat request). See the [persistent workflow procedure](../operations/persistent-workflow-management.md)
for draft recovery, verification and backup.

[MCP standard input/output transport](https://modelcontextprotocol.io/specification/latest/basic/transports/stdio)
· [Configure a local MCP server](https://modelcontextprotocol.io/docs/develop/connect-local-servers).

## Remote access with authentication

The JAI server uses Streamable HTTP over an approved HTTPS boundary. For a
cloud-hosted client, provide an HTTPS endpoint reachable by the provider
through the approved network boundary. Use a dedicated approved edge with
traffic restricted to the required routes and provider source addresses where
applicable. Keep the actual listener on loopback and its private database on
your host. Use certificate-verified TLS between the edge and listener.
A public network address never grants tool access by itself.

For the standard authenticated remote listener, JAI implements the resource
server. The external identity provider (IdP) supplies the authorization,
consent, client registration, token issuance and token refresh machinery.

Use a separate registered OAuth client per JAI connection and grant the exact
resource Uniform Resource Locator (URL), enrolled operator identity and scopes.
The local JAI enrollment and operation policy apply additional restrictions to
every token.

The IdP must support authorization code exchange with Proof Key for Code
Exchange (PKCE) using the 256-bit Secure Hash Algorithm (SHA-256) challenge
method, and opaque bearer access tokens with HTTPS token introspection.
JavaScript Object Notation (JSON) Web Token (JWT) wire formats are outside
the current JAI token contract. Configure the introspection endpoint
on the exact issuer origin and ensure it returns the active status, issuer,
client identifier, subject, resource audience, expiry and scope of each token.
The response must include a bearer `token_type` and only permitted JAI
scopes. Configure the IdP to omit additional, unrelated scopes.
Use an independently enrolled introspection credential kept on the JAI host.

Use a canonical MCP URL with a lowercase scheme and host, no trailing slash,
fragment or default port. The edge must preserve the resource URL and its path. JAI responds to an
unauthenticated protected call with HTTP status 401 and the OAuth
protected-resource metadata pointer. That metadata advertises only the
configured resource and scopes and one authorization server. The IdP's
metadata, registration and token URLs must be reachable by the connecting client,
with the browser sign-in endpoint reachable by the operator. Plan for access
token refresh and revocation. Never place tokens in a URL, package, chat
message or log. JAI requires its separately enrolled user identity and
authorization scopes for standard remote access. The dedicated private OpenAI tunnel follows
its [own single-operator approval procedure](../operations/read-only-chatgpt-setup.md).

For currently registered remote client surfaces, follow the
[Claude preparation procedure](claude-mcp.md#prepare-jai-offline).
The governed remote variant uses its own
[deployment approval and job-handling procedure](../operations/governed-dispatch.md#connection-admission-and-job-handling).

## Configure and approve the listener

For the standard authenticated remote Read-only Access or Persistent
Workflow Management listener, the next steps require an operator and a
machine administrator. The independent product qualification receipt must
cover the exact runtime and capability you
intend to deploy. A prepared connection declaration or a verified release
archive does not grant deployment approval. The existing live ChatGPT receipt
is specific to its approved provider and cannot establish another client's
connectivity.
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
   For an eligible personal account, use a stable owner-reviewed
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
and an actual client invocation.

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

The `--approved-edge` option selects an independently approved external network
boundary. Configure the edge separately. For a reviewed loopback-only HTTPS
route, omit the option. The administrator retains the review evidence and
approval separately from the service's writable files.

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

## Update and remove

Before updating, stop the connection, withdraw its approval and back up your
private data. The [persistent backup procedure](../operations/persistent-workflow-management.md#back-up-and-recover-drafts)
covers workflow state and any independently managed native engagement journals.
Prepare the new version in a new private directory with the matching release
sources and dependencies. Recheck the product evidence, configuration and
approved deployment pins. Use the new approved client configuration or URL.
Retain the previous verified sources and state backups for rollback, subject
to the agreed data retention policy.

For local removal, close the client to stop the JAI subprocess, then remove
only its registered JAI server entry using the client's documented procedure.
The generated `client-config.json` is a snippet. Removing the snippet alone
leaves a previously registered entry in the client. The machine administrator
withdraws the corresponding local admission approval. Keep or delete the
private preparation directory and state according to the agreed retention policy.

For a remote deployment, disable the connection in the client and stop the
foreground listener through its supervisor (or interrupt it in its terminal).
Withdraw JAI machine approval and IdP grants or the private tunnel access,
close the external route and retain the state and credential materials according
to your retention and credential policies. Follow the relevant operational
guide to stop and remove the private OpenAI tunnel. Connection state and
registration are independent of the installed native runtime and Lite exports.
See [update and uninstall](update-uninstall.md).

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Local process fails to start or immediately exits | Run the local `doctor` as the same unprivileged account the client uses. Confirm the absolute interpreter, source and configuration paths, installed dependencies, approval validity and matching configuration pins. Check client diagnostic logs, including standard error. |
| Remote connection cannot reach JAI | Confirm the listener is running, the exact approved resource URL is reachable, TLS certificate validation succeeds, and the edge preserves the host and path. Use the provider's connector diagnostics. |
| Remote OAuth sign-in or tool requests return an error | Review issuer, registered client and callback, enrolled account, permitted scopes, opaque token introspection, resource audience and expiry. A 401 challenge on an anonymous request is expected for OAuth. |
| Capability or expected tool is missing | Compare the discovered inventory to the permitted operations in `connection.json`, the approved capability, current token scopes and native enrollment. The lifecycle receipt relay requires its own enrollment. Governed execution is available only through the dedicated governed listener. |
| Request or draft state is uncertain after interruption | Restore the intended connection using the approved state directory. For persistent mutations reuse the original arguments and idempotency key. For governed jobs use the [reconciliation procedure](../operations/governed-dispatch.md#connection-admission-and-job-handling). |

## Costs and data

Users and administrators are responsible for provider subscriptions, usage
allowances, billing, account permissions, infrastructure and storage. A client
may consume the provider's allowance for a tool-using conversation. Read-only
and persistent MCP services make no direct commercial model API calls.
Governed carriers may incur separately billed model usage. Verify costs and
account eligibility before choosing a carrier. Returned tool data may enter
the conversation and become subject to the provider's data and retention
settings. Use only material authorized for that disclosure. See
[provider accounts and costs](provider-access.md#costs-and-administration).
