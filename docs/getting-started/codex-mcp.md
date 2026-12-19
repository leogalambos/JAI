# Connect JAI to Codex through MCP

**JAI {{ JAI_VERSION }}.** Codex can connect to an existing JAI runtime over
Model Context Protocol (MCP). The JAI local standard input/output (stdio)
service is implemented and locally verified on Linux x86-64. Actual Codex
MCP client activation and tool invocation remain unobserved.

## Choose how Codex works with JAI

| Use of Codex | What runs where |
| --- | --- |
| Native JAI installation | Install the JAI command and skill projections for Codex from the universal archive using `./install.sh --codex-only` on Linux. Codex works with the native JAI runtime and authorized project files in its local environment. [Install JAI for Codex](install.md). |
| Codex as an MCP client | Configure a local JAI subprocess for read-only access or Persistent Workflow Management. The subprocess serves authorized tools and keeps records on the Linux host. The Codex client sends and receives MCP messages and uses tool results in its model conversation. |
| Codex App Server as a managed execution carrier | A separately admitted JAI Governed Workflow Execution service starts and controls Codex App Server to execute issued specialist assignments. The service validates structured results, records job state and enforces independent review and human authority. An authorized MCP client of another provider can request work through that service. [Managed execution](../operations/governed-dispatch.md#jai-governed-workflow-execution). |

Choose the local MCP client route when you need connected access to authorized
catalogues, evidence or durable workflow drafts. The MCP preparation uses the
extracted universal source directly. Native installation is independent and
gives the Codex operator access to JAI's native workflow and tool interfaces.

See the [MCP deployment overview](mcp.md) for all products, client
combinations and authorization boundaries. OpenAI documents MCP support in
the Codex command-line interface (CLI), integrated development environment
(IDE) extension and ChatGPT Desktop on the same Codex host. Local server
setup requires a client that can launch the approved process under the
authorized Linux account. Cloud executors and other operating systems need
separate compatibility evidence. Check your [OpenAI account and workspace
permissions](provider-access.md#openai) for access to Codex and MCP tools.

## Prepare and approve a local JAI connection

Obtain `ai-it-house-universal-{{ JAI_VERSION }}.zip` and its matching checksum
from [JAI Releases](https://github.com/leogalambos/JAI/releases),
[verify the download](../reference/versioning.md#verify-a-download) and extract
it on the Linux host. A matching verified complete source checkout is an
alternative. Keep the approved source at a stable absolute path.

Follow the [shared local runtime preparation](mcp.md#prepare-the-local-runtime-and-client-configuration)
for the selected product and dependencies. Keep a separate private
preparation and state directory for each capability. The local adapter
requires no network listener, tunnel or Open Authorization (OAuth) sign-in.
The provider account and connection permission for using the Codex model are
separate from this local operating-system authorization.

Complete the [local configuration and admission procedure](mcp.md#configure-and-approve-the-local-deployment)
with the machine administrator, including independent product qualification.
Keep the approved `listener.json`, generated `client-config.json`, protected
receipt and state directory. The client can launch the service only with
current approval of the actual user, configuration, runtime and capability.
Run the local `doctor` check before starting the connection.

## Register the connection with Codex

The generated `client-config.json` contains an entry with an absolute Python
command and argument list. Codex stores MCP servers in TOML configuration,
normally `~/.codex/config.toml`. A trusted project can also define its servers
in `.codex/config.toml`. Review the effective configuration for conflicting
names before adding JAI. Preserve existing settings and back up the applicable
configuration file privately before editing it. If the intended name is
already in use, choose a distinct name for this connection.

Use the [OpenAI MCP CLI registration procedure](https://learn.chatgpt.com/docs/extend/mcp?surface=cli)
with the exact executable and arguments from the generated entry to add the
user configuration. For project-scoped configuration, use the manual TOML
procedure below. In the
terminal where you prepared and approved the read-only local deployment, run
the following commands. `JAI_PYTHON`, `JAI_ROOT` and `JAI_LOCAL` are the
absolute paths used during preparation, and `JAI_CONFIG` must identify the
approved file at `$JAI_LOCAL/listener.json`.

```sh
codex mcp list
JAI_LOCAL_SERVER="$JAI_ROOT/.ai/setup/web/local_mcp.py"
JAI_CONFIG="$JAI_LOCAL/listener.json"
codex mcp add jai-read-only -- \
  "$JAI_PYTHON" -I -B "$JAI_LOCAL_SERVER" --config "$JAI_CONFIG"
codex mcp get jai-read-only
```

For Persistent Workflow Management, use the paths from its independently
approved preparation and the generated persistent server name.

```sh
codex mcp list
JAI_LOCAL_SERVER="$JAI_ROOT/.ai/setup/web/local_mcp.py"
JAI_CONFIG="$JAI_LOCAL/listener.json"
codex mcp add jai-persistent-workflow-management -- \
  "$JAI_PYTHON" -I -B "$JAI_LOCAL_SERVER" --config "$JAI_CONFIG"
codex mcp get jai-persistent-workflow-management
```

The `--` separates the client registration from the executable and its
arguments. Preserve `-I` (isolated Python), `-B` (disable bytecode writes)
and the approved configuration path. Adjust the registration name in the
subsequent commands if you selected a different one. `codex mcp get` and
`codex mcp list` show the saved configuration and are independent of a
successful MCP tool connection.

### Alternative TOML configuration

For manual configuration, add a new server table to the existing
`config.toml` file. The following illustrates an absolute read-only
configuration. Replace all three paths with the actual values in your
generated `client-config.json`.

```toml
[mcp_servers.jai-read-only]
command = "/home/operator/jai-venv/bin/python"
args = ["-I", "-B", "/home/operator/jai/.ai/setup/web/local_mcp.py",
        "--config", "/home/operator/jai-local-read/listener.json"]
```

For persistent access, use `[mcp_servers.jai-persistent-workflow-management]`
and its approved executable and argument list. Keep the original contents of
the configuration and merge only the new table. Codex IDE users may instead
use the extension's MCP server settings and enter the same command and
arguments. See the [provider configuration guide](https://learn.chatgpt.com/docs/extend/mcp?surface=cli).

## Start, discover and stop the service

Start a new Codex CLI session on the approved host or restart the IDE
extension after saving the configuration. Codex starts the JAI subprocess
when it needs the connection. In the Codex terminal interface, use `/mcp`
to inspect active MCP servers. The IDE has a corresponding MCP server list.
A client may defer startup until the first tool call. Use a permitted
synthetic lookup when a separately authorized observation is needed, and
check that the discovered tools match `connection.json`. The read-only
capability exposes seven reads. Persistent access adds authorized draft
operations and requires native enrollment to relay a signed lifecycle receipt.

Close the Codex session to close the subprocess connection. JAI exits when
its standard input closes. Codex-specific shutdown behavior remains
unobserved by JAI. On restart, the approved state directory retains committed
drafts. Uncertain write responses require recovery using the original
arguments and idempotency key. See the [draft recovery and backup procedure](../operations/persistent-workflow-management.md#back-up-and-recover-drafts).

## Troubleshoot, update and remove

- If a configured server is absent from the session, inspect `codex mcp list`,
  check the effective configuration and project trust, and start a fresh
  session. The account or organization may restrict MCP servers.
- If the subprocess fails to start, compare the effective executable and
  arguments with `client-config.json`. Run the local `doctor` command with
  the approved Python and listener configuration. Check private file
  permissions, runtime dependencies, operating-system identity, qualification
  pins and the administrator's expiry window. Diagnostics go to standard
  error. Keep private information out of shared logs.
- If discovery exceeds the product's authorized tools or a client reports an
  authorization failure, have the machine administrator review the deployment
  and its current grants. Client configuration cannot enlarge JAI's tool
  permissions or grant native human authority.

For updates, follow the [shared connection maintenance procedure](mcp.md#update-and-remove).
Review configuration and approval again when the runtime or admitted inputs
change. To disconnect the client, close the session and remove the applicable
server entry. For the default names, use the applicable command below.

```sh
codex mcp remove jai-read-only
codex mcp remove jai-persistent-workflow-management
codex mcp list
```

For a manually configured trusted project entry, remove its own table from
that project's configuration file. JAI's private state and machine approval
need separate administration. Ask the administrator to withdraw unused
approval and retain or dispose of private records according to the agreed
retention policy.

## Remote MCP and governed execution

OpenAI documents Codex Streamable HTTP servers with bearer token or OAuth
authentication, including `codex mcp add NAME --url URL` and
`codex mcp login NAME`. JAI currently provisions authenticated remote
connections for registered Claude surfaces, and separately supports the
private ChatGPT Work tunnel. There is no registered Codex remote provisioning
target or observed JAI Codex HTTP interoperability in this release. Use the
local stdio route described above for Codex. Ordinary bearer-token support
in Codex does not establish compatibility with JAI's exact opaque-token
introspection and identity enrollment requirements.

Local stdio supports read-only access and Persistent Workflow Management.
Governed Workflow Execution uses the separate admitted listener and worker
carrier configuration. Codex App Server's managed specialist execution has
accepted actual native author and independent reviewer evidence. That
evidence covers the observed native worker environment. Codex MCP client
interoperability and remote governed deployments require their own applicable
evidence. Consult [governed service qualification and admission](../operations/governed-dispatch.md#qualification-status).

## Provider access and costs

Preparing a local JAI configuration is an offline operation. Conversation
and model use require an eligible authorized Codex account. Your model
provider receives the tool data used in the conversation, with applicable
provider data-handling settings. The local JAI MCP service makes no model
API calls. Governed worker execution uses its separately configured carrier
and account. The user or administrator is responsible for subscriptions,
usage allowances, billing, provider costs and approved data disclosure.
See [account and cost requirements](provider-access.md#costs-and-administration).

OpenAI configuration capabilities checked 19 December 2026 against the
[official MCP guide for Codex](https://learn.chatgpt.com/docs/extend/mcp?surface=cli).
Local Codex CLI 0.179.0 command help confirms the registration, inspection
and removal syntax. JAI's generated command and arguments come from the
shared local adapter. Actual Codex CLI and IDE MCP activation, invocation
and ChatGPT Desktop interoperability still require separate observations.
