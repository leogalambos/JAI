# Local MCP B0 tool service

The versioned `jai-web-mcp/1` callbacks provide an offline service for B-read
and B0. They require the canonical inventory, the assurance policy, the
portable routing projection, OAuth authentication and the local daemon store.
They use no model API. The optional Streamable HTTP adapter binds the same
callbacks to the Python MCP SDK. The offline callbacks load independently
of the SDK.

Use the [B-read feasibility runbook](B-READ.md) to start the single-user
fixture listener and prepare a scoped OAuth attachment.

## Bootstrap

Use the repository Python environment with the existing requirements. For the
checkout layout, put `.ai/setup/web` and `.ai/runtime/tools` on
`PYTHONPATH`. Import `ToolService` from `mcp_b0.service`. Construct it
with the daemon's private `LocalState`, current canonical inventory and manifest
bytes and an independently known source SHA-256. Supply a catalogue `Catalogue`
loaded with a trusted manifest SHA-256. The service binds it to the exact IR,
policy and source. Build both inputs using the inventory and portable routing
runbooks. [Inventory](../README.md) · [Routing](../routing/README.md)

Use authentication's `Authenticator` and run its local preflight before accepting
requests. The host resolves the profile for the authenticated subject and
client from current host permission and local configuration. Resolve B0
only for a write-eligible host with exact assurance evidence. Return no profile
when these facts are unavailable. B-read requires its own configuration and
evidence. The policy resolver receives the local daemon `AuthorizationTarget` and
returns current assurance context. Discovery asks about tool-level authorization
in the catalog namespace. Each object call subsequently checks the exact
owner, engagement, revision and policy. An optional `NativeBridge` exposes
the existing operator-enrolled Fabric reads. [Authentication](../authentication/README.md) · [Local daemon](../daemon/README.md) · [Native read bridge](../daemon/NATIVE.md)

## Callback contract

`list_tools(authorization)` returns a service envelope with
`data.tools`. `call_tool(authorization, name, arguments)` returns the
redacted structured envelope. Supply the bearer in the separate argument
at every request. The schema version goes in `arguments.api_version`.
Tenant, subject, effective profile, runtime capability claims and stamps
come from trusted server code. The adapter may pass a redacted correlation
ID and stable code to private telemetry. Avoid credentials, request and
response bodies, diagnostics and tracebacks in request logs.

`mcp_b0.registry.tool_matrix()` returns all tool and reserved entries,
operation scopes and JSON Schema 2020-12 descriptors. Discovery returns only
the descriptors that pass both the implementation and current policy checks.
An example catalog page request uses the following arguments.

```json
{"api_version":"jai-web-mcp/1","payload":{"limit":5}}
```

Reads are scoped and the complete tool response is bounded at 49,152 UTF-8
bytes. Use `after` with the last workflow ID for the next page. Use the
returned exact contract revision for a version-pinned lookup. Role and
workflow reads return the selected catalogue projection after the exact local daemon
lookup. A workflow lookup can specify an ordered `step` and an exact
`variant` for that step. Guarded and privileged references retain their catalogue
handoff views. Command lookups return the selected canonical inventory contract. The route
tool returns up to five advisory candidates with their guards and the
projection's identity. Treat navigation values as catalogue references.

B0 creation uses `expected_revision: 0` and an idempotency key. A draft can
then be submitted using its server-issued engagement ID, the current
revision, a new idempotency key and `payload.draft`. Use `jai_get_draft` with
the engagement ID to recover job IDs and read saved draft pages. Pass the
job ID to status, verify or resume. The `validate` action on resume checks
the stored draft and atomically records the validated checkpoint.
The stored draft is untrusted text. B0 submission issues no native
assignment or provider capture. Retrying an uncertain call uses the original
key and unchanged arguments. local daemon rechecks grants and ownership, then returns
the original authorized effect after restart. A changed input under a
reused key conflicts. A new key requires the current revision. Trusted
worker leases stay inside local daemon.

A trusted local daemon operator-local path can stage bytes for quarantine. MCP
import, delivery, expiry, scan approval and promotion require a qualified
transfer boundary with scoped upload references. `jai_get_artifact`
verifies an exact opaque reference and digest in the caller's owned
engagement and returns metadata with an external handoff marker.
Quarantined bytes stay in local daemon. Assignment issuance, escalation projections
and authority preparation remain native. A protected service can opt in to
`jai_submit_receipt` to relay an existing public native receipt. B0 is limited
to lifecycle effects, while acceptance and release require the purpose-specific
B1 decision and independent endorsements. Native dispatch and review remain
outside this tool service. [Public receipt relay](../authority/README.md)

## Transport prerequisite and qualification

Check the Python environment and local Inspector executable without fetching
anything.

```sh
python3 -c 'from importlib.metadata import version; print(version("mcp"))'
command -v mcp-inspector
```

Qualification requires the owner-approved official Python `mcp` SDK and
`@modelcontextprotocol/inspector`, exact versions, supported protocol
revisions, and locally available hash-pinned dependency closures. Record
both lockfiles, runtime versions, package origins, licenses and transitive
pins. A version detected locally does not establish approval. Provision the
approved artifacts into a disposable isolated environment and use the exact
locked Inspector command. No unpinned package runner is required.

Build the ASGI application with
`mcp_b0.http.create_app(deployment, authenticator, service)` and the approved
Python `mcp==2.3.0` closure. Use the same authenticator for the application
and service and run its preflight. Run the ASGI lifespan with state support.
Use a loopback TLS listener by default under the authentication secure deployment model.
Use trusted direct socket and HTTPS metadata. Disable proxy header rewriting
and access logs, and enforce listener limits on header reads and connection
lifetime. The adapter holds authentication admission while checking authentication,
reading a bounded request and handing it to the SDK. If an HTTP deadline
expires after dispatch, the in-progress operation keeps its admission slot
until it finishes. Retry an uncertain write with the original idempotency
key and payload.

The adapter admits authenticated POST requests on the exact authentication path and
host with the configured HTTPS origin policy. It rejects session headers
and uses stateless JSON responses with operation-level introspection. The
supported revisions are 2025-03-26, 2025-06-18 and 2025-11-25 for the SDK
initialize handshake and 2026-07-28 for the SDK's per-request protocol.
The low-level SDK tool handlers preserve discovery schemas and annotations.
Tool calls return the service envelope as structured content with the
SDK error flag set for denied calls.

Use an isolated HTTPS loopback fixture with a disposable authentication
source, controlled clock and temporary local daemon state. Record initialization
and the negotiated protocol, descriptors returned to B-read and B0, and
positive route, contract, status, draft and recovery calls. Test unauthorized
direct calls, expiry and scope changes, wrong peer/host/origin, session
headers, unsupported protocol versions, malformed and oversized inputs and
exact retry across disconnect/restart. Compare durable state before and
after denied mutations. Record exact commands, versions and redacted
results. The repository's HTTPS acceptance module runs against the locally
provisioned Inspector. Set `JAI_MCP_INSPECTOR` to its absolute executable path.
Inspector checks discovery before sending a named call. The same test suite
sends direct calls to the SDK listener to verify that hidden names also fail
on the server. Remote Work attachment requires its own qualification.
