# Connect JAI to ChatGPT

Use this guide to select and connect one of the three JAI products that use
Model Context Protocol (MCP). The JAI service and durable records run on a
Linux computer or server you operate. ChatGPT runs the conversation and
receives tool arguments and results. An imported plugin supplies instructions
and tool contracts for the connection.
[Compare MCP clients and deployment boundaries](mcp.md).

## Choose a JAI product

| Product | What ChatGPT can do | Qualification |
| --- | --- | --- |
| Read-only Access | Use seven operations to look up the catalogue, workflow requirements, status, evidence and artifact metadata within the operator's grants. | Actual historical private, single-operator ChatGPT Work connection observed. The matching current distribution is qualified by verified composition. |
| Persistent Workflow Management | Create, save, recover and validate draft engagements and relay an independently authorized native lifecycle decision. | Local draft recovery and receipt verification tested. Distribution qualified by composition. Live writes, approvals and remote lifecycle updates remain unobserved. |
| Governed Workflow Execution | Request, monitor and cancel enrolled specialist jobs in a governed workflow. The service validates structured results, preserves independent review and requires human authority for applicable decisions. | Actual isolated Codex author and reviewer captures and local service evidence support the generic distribution. Actual remote governed execution remains unobserved. |

Each product uses its own approved capability, configuration and access
boundary. Persistent drafts and governed jobs also need private durable
state. Actual attachment and invocation of the exact current plugin packages
remain unobserved. A verified download grants no deployment permission.

## Accounts, permissions and transport

Check your actual ChatGPT workspace and surface for private ZIP import,
custom MCP creation, connection attachment and use. These are separate
permissions. Provider plan names alone cannot establish eligibility.
See [provider access](provider-access.md#plugins-and-mcp-connections) and the
[workspace eligibility checklist](chatgpt-mcp-read-only.md#check-chatgpt-compatibility).

The established ChatGPT Work deployment uses OpenAI Secure MCP Tunnel.
The tunnel client runs beside your protected JAI service and opens outbound
HTTPS to OpenAI. Local mutual Transport Layer Security (mTLS) authenticates
both ends of the hop between the tunnel client or approved adapter and JAI.
The private route requires exclusive access for the enrolled operator,
including every associated workspace and Platform organization. Its approved
app-level **No authentication** setting relies on that reviewed exclusive
boundary and the local certificate checks. It is unsuitable for shared or
anonymous access.

A separate OpenAI Platform organization and tunnel permissions are needed.
The [Platform eligibility checklist](chatgpt-mcp-read-only.md#check-platform-eligibility-separately)
explains the required grants, restricted runtime key and workspace
association. Direct model inference is a separate permission and billing
relationship. The read-only and draft services make no direct model calls.

OpenAI also documents publicly reachable HTTPS MCP servers with appropriate
authentication, and local MCP apps for supported desktop clients. JAI has
an authenticated remote OAuth listener and a local subprocess adapter, but
admission and interoperability for these alternate ChatGPT routes have not
been established. The local adapter supports read-only and persistent
capabilities. ChatGPT Desktop local activation, ordinary ChatGPT Chat and
mobile compatibility remain unobserved. Use the documented private Work
route when its exact boundary can be independently approved.
[OpenAI connection guide](https://developers.openai.com/plugins/deploy/connect-chatgpt)
· [Secure MCP Tunnel](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels).

## Install and configure

Obtain the matching universal archive
`ai-it-house-universal-{{ JAI_VERSION }}.zip` and relevant ChatGPT distribution
from [JAI Releases](https://github.com/leogalambos/JAI/releases). Verify their
[release checksums](../reference/versioning.md#verify-a-download) before
extracting or importing. Equivalent offline exports are maintained in the
linked guides. Use the universal archive or matching source checkout on your
Linux service host to prepare and run the runtime. No account is needed for
offline export or configuration preparation.

| Product | Current download | Setup and operating instructions |
| --- | --- | --- |
| Read-only Access | `jai-read-only-{{ JAI_VERSION }}-chatgpt.zip`, containing `jai-read-only-mcp-{{ JAI_VERSION }}-chatgpt.zip` for import | [Install dependencies and obtain the plugin](chatgpt-mcp-read-only.md#prepare-the-deployment) · [Run, import and connect the private service](../operations/read-only-chatgpt-setup.md) |
| Persistent Workflow Management | `jai-persistent-workflow-management-{{ JAI_VERSION }}-chatgpt.zip` | [Download or export, bind, configure and run the listener](../operations/persistent-workflow-management.md) |
| Governed Workflow Execution | `jai-governed-workflow-execution-{{ JAI_VERSION }}-chatgpt.zip` | [Download or export](install.md#export-the-unbound-candidate) · [Configure the managed service, carrier and job enrollment](../operations/governed-dispatch.md#managed-service-and-job-enrollment) |

The setup commands, pinned Python dependencies, supported Linux environment,
configuration fields, deployment qualification and binding procedures are
maintained in these guides. The read-only procedure includes the private
service and tunnel-client lifecycle. Use a distinct reviewed tunnel and
registration for each separately deployed product. Persistent and governed
connections also require the corresponding product receipt, exact binding
and administrator-approved listener configuration.

## Connect and check the tools

The read-only runbook supplies the maintained `read-only-chatgpt.sh` helper
for preparing, checking, starting and stopping its seven-operation service
and tunnel. For Persistent Workflow Management and Governed Workflow Execution,
use the respective runbook's listener commands and binding procedures. The
administrator separately configures and starts the dedicated approved tunnel
client or adapter following [OpenAI's tunnel guidance](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels),
with the exact service resource, trusted certificate chain and pinned client
certificate required by JAI. Verify the approved access boundary, local mutual
TLS and absence of direct ingress. These write-capable connections have no
qualified end-to-end tunnel startup procedure. Use the actual deployment
approval and provider registration requirements in the product runbook before
serving tools.

In eligible ChatGPT web workspaces, open **Plugins → + → Add custom MCP server**, select
**Tunnel**, choose the reviewed tunnel and authentication setting, and
inspect the tools discovered by ChatGPT. Review the risk acknowledgement
before creating the private connection. Import the verified plugin and
attach its matching connection according to the product runbook. Start a new
conversation with the plugin enabled.

For a separately authorized deployment check, begin with synthetic inputs.
Compare the discovered tools with the exact capability in the distribution.
For read-only access use permitted catalogue queries. For persistent drafts
check a saved draft and its validation after reconnecting. Governed work
additionally requires a host-issued and enrolled job, an admitted execution
carrier and the applicable independent human decisions. Avoid ambiguous retries
of write or dispatch requests. Follow the product recovery procedure.

If discovery or attachment fails, check the exact workspace association,
permissions, tunnel health, service configuration and approval expiry before
retrying. Restart or refresh the client connection after an approved
metadata change. Missing capabilities may reflect provider eligibility or
compatibility limits. Consult the corresponding product runbook before
changing authentication, network routing or permissions.

## Execution carriers and costs

The MCP connection lets ChatGPT request operations from the JAI service.
Governed specialist assignments use a separately configured execution
carrier on the service host. The administrator chooses Codex App Server,
Claude Code, the OpenAI Responses API or the Anthropic Messages API with the
appropriate account, model and limits. Actual managed Claude Code, OpenAI
API and Anthropic API execution still require their own qualification.
The chat provider and worker provider can differ. The native signer retains
formal human authority. [Governed execution requirements](../operations/governed-dispatch.md#jai-governed-workflow-execution).

You or your administrator are responsible for provider subscriptions, usage
allowances, API charges, tunnel commercial terms and host operating costs.
Finite execution limits bound work; they provide no guarantee of monetary
cost. [Provider costs and administration](provider-access.md#costs-and-administration).

## Stop, back up, update or remove

Stop the listener using the matching runbook and stop its associated tunnel
client or adapter through the approved supervisor. Withdraw expired or obsolete
deployment approval. Preserve private state and authorization
records as required for recovery. Back up persistent drafts and retain native
journals and pending governed job bindings until reconciliation. Remove only
the intended private plugin and custom MCP connection. Preserve other
workspace settings and plugins. Use the matching verified release for updates
and obtain approval for the changed deployment.
[Read-only troubleshooting and maintenance](../operations/read-only-chatgpt-setup.md#troubleshoot-and-maintain)
· [Draft backup and recovery](../operations/persistent-workflow-management.md#back-up-and-recover-drafts)
· [Governed job recovery](../operations/governed-dispatch.md#execution-limits-and-recovery)
· [Update and removal](update-uninstall.md).
