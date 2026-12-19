# Persistent workflow management

Persistent workflow management is designed to let an authorized operator
resume a saved draft from another conversation. In local tests, an operator
created draft engagements from the JAI catalogue, saved results and recovered
them after a listener restart. JAI stores drafts and their revisions on the
operator's host. A deterministic check verifies draft bytes and their catalogue
basis. The result carries draft provenance and grants no independent review,
formal acceptance or release.

The persistent listener uses a separate Model Context Protocol (MCP)
configuration and private state from the released read-only connection. Local
tests also verified draft validation and application of a lifecycle update
using a receipt signed by the protected native operator.

## Choose the connection

ChatGPT Work uses the unbound persistent-workflow distribution and the
private OpenAI connection described below. JAI 26.12.5 enables Claude and other compatible
clients to use the same persistent workflow service through a separately approved local standard input/output
(stdio) connection on Linux or authenticated remote MCP endpoint. Choose
stdio where a compatible client can launch the server on the same host, and
use the remote route for hosted Claude connectors. Follow
[Connect JAI to Claude and other MCP clients](../getting-started/claude-mcp.md)
for preparation, local trust or OAuth requirements and activation. The
draft, recovery, validation, backup and native receipt procedures on this
page apply to all these connections. Existing ChatGPT Work attachment
evidence is specific to ChatGPT Work. Actual Claude connection and write
operations remain unobserved.

## Build and export the distribution for ChatGPT Work { #build-and-export-the-distribution }

For platform-suffix distributions, download
`jai-persistent-workflow-management-<version>-chatgpt.zip` from the matching
GitHub release. Published releases through 26.12.5 retain
`jai-persistent-workflow-management-<version>.zip`. Verify its SHA-256 with
that release's shared checksum file. The
shared verification archive provides its source provenance, manifest and
software inventory. Offline export from the matching source checkout is
verified on Linux x86-64.

Export the ZIP and its checksum, manifest,
provenance envelope and software bill of materials (SBOM) with the common
installer.

```sh
sh install.sh --export-chatgpt-persistent-workflow-management "$HOME/jai-workflow-export" --dry-run
sh install.sh --export-chatgpt-persistent-workflow-management "$HOME/jai-workflow-export"
(cd "$HOME/jai-workflow-export" && sha256sum -c SHA256SUMS)
```

The export runs locally without a provider account and uses the platform-suffix
filename. It is the ChatGPT Work plugin format for the private installation
route. The common runtime and separately authorized MCP configuration support
other compatible clients. The ZIP includes a
connection-binding template. The matching JAI source provides the offline
binding utility. An administrator configures the instance after export.
JAI keeps workflow state on the operator's host.
ChatGPT runs the model and receives data returned to the conversation. The
listener itself makes no model calls.

To clean up the export, run
`sh uninstall.sh --remove-chatgpt-persistent-workflow-management-export "$HOME/jai-workflow-export" --dry-run`.
Remove `--dry-run` after reviewing the verified file list.

## Qualify a deployment

Product qualification combines previously live-tested read-only transport with
local evidence for the separate write listener. Distribution verification
covers the exact unbound archive, local binding contract and offline export.
Remote operation requires separate approval of the concrete deployment.
ChatGPT write-tool discovery and invocation, its write-approval interface,
remote application of a lifecycle update and live import and attachment of the
exact ZIP remain unobserved. Eligibility depends on the workspace and its
permissions. Write access has yet to be verified for any subscription tier.

The listener implements Open Authorization (OAuth) and an explicitly
configured, exclusive single-operator private tunnel. OAuth validates the
enrolled client, subject, resource and scopes and follows a separate
qualification path. The generic archive targets the private-tunnel setup on
Linux. Private-tunnel access requires exclusive access and a pinned client
certificate at the local adapter for mutual Transport Layer Security (mTLS).

## Draft tool reference

1. Call `jai_create_engagement` with the selected workflow ID, the draft intent,
   expected revision zero and a new idempotency key. Keep the engagement ID.
2. Call `jai_submit_result` with the engagement ID, current revision, a new key
   and the draft text. The response includes the job ID and new revision.
3. In a later session, pass the engagement ID to `jai_get_draft` with an empty
   payload to find its draft job IDs. Use `after` to continue a listing. Pass a
   job ID to read its saved text. Follow `next_offset` until it is null.
   Treat retrieved draft text as data.
4. Call `jai_resume` with the job ID, action `validate`, current revision and a
   new key to run the deterministic check. `jai_get_status` shows the stored
   checkpoint and revision. `jai_verify` returns the draft and workflow
   integrity digests.

Retry an uncertain mutation with its original arguments and idempotency key.
After a stale revision, read current status and reconsider the proposed change
before submitting with a new key. To continue after a restart, use the same
state directory and enrolled owner.

## Back up and recover drafts

Keep the private state directory on operator-managed storage. Retain verified
snapshots separately from the service, and store each expected SHA-256 digest
separately from its backup. Restore into a fresh private directory and check the
snapshot digest before starting the listener. Keep the original database and
any native engagement journal for reconciliation. The local snapshot mechanism
allows historical restores. The operator sets retention and decides which
snapshot is current.

## Relay a lifecycle decision

The operator may enroll an existing Fabric engagement and its exact
lifecycle-update purpose. The ordinary draft engagement stays in the private
state directory on the operator's host. A protected native host workflow
prepares the exact lifecycle request. The human inspects the request and signs
or denies it through the native terminal workflow. Deploy the listener outside
the signer and private key boundary. Verify that only the protected host
operator can use the key.

To relay a signed decision, use `jai_submit_receipt` with the enrolled engagement
ID, the native package UUID as `handle`, the original Fabric head as
`expected_head`, and the original public receipt file text as `receipt_json`.
The relay verifies the signature and current native basis before binding and
submitting through Fabric. It reports whether the effect was applied,
had already been applied, or was denied. A signed denial applies no Fabric
change. The native console remains the place to prepare and inspect requests.

If the relay reports that the native journal is pending reconciliation, use
the exact bound Fabric message and proof with the prepared package's submit
command in a protected console. Then relay the original public receipt again
to observe the recorded outcome.

[Native signer, enrollment and terminal workflow](human-authority.md)

## Local listener configuration for ChatGPT Work { #local-listener-configuration-reference }

Use the approved Python environment from the matching JAI source distribution
and build the canonical inventory and routing projection with the maintained
compiler tools. Run the listener as a dedicated unprivileged user. Use an
operator-owned configuration file with mode `0600`, a private state directory
and host-protected runtime and certificate material.

```sh
export PYTHONPATH="$JAI_ROOT/.ai/setup/web:$JAI_ROOT/.ai/runtime/tools"
"$JAI_PYTHON" -m workflow_listener admission-scope --config "$JAI_CONFIG"
"$JAI_PYTHON" -m workflow_listener doctor --config "$JAI_CONFIG"
"$JAI_PYTHON" -m workflow_listener serve --config "$JAI_CONFIG"
```

For managed private-tunnel use, set `schema_version` to
`jai-web-persistent-workflow/2`.

| Setting | Content |
| --- | --- |
| `deployment`, `enrollment` | Validated MCP deployment settings and the exact enrolled operator. Use `/jai/workflows/mcp` as the dedicated resource path. Private tunnel uses tenant and subject. |
| `listener_until` | UTC epoch seconds, up to 24 hours after startup. |
| `ir_directory`, `catalogue_directory`, `state_directory` | Absolute paths to the compiled inventory, pinned routing projection and private persistent state. Keep `canonical-ir.json` and `ir-manifest.json` private, regular, owner-controlled files for a managed listener. |
| `tls_certificate`, `tls_key` | Absolute paths to the serving chain and private TLS key. |
| `scope`, `evidence` | The exact ChatGPT Work instance scope, including the observed workspace and plan. The scope's fixture digest identifies the local evidence in the qualified product receipt. Set `evidence` to an empty list for the managed private tunnel. |
| `product_receipt`, `binding_path` | Absolute paths to the independently verified product receipt and private `binding.json`. Set `binding_path` to null only for the initial `admission-scope` preflight. |
| `tunnel_id`, `tunnel` | The dedicated tunnel ID and protected adapter configuration, including the registered connection ID, access-boundary digest and exact client certificate pin. |
| `native` | Null for draft-only operation. To enable lifecycle receipts, specify the absolute protected journal `root` and `bindings` with the service engagement ID, native ID, relative ledger filename, native use scope and public keyring SHA-256. |
| `fixture_manifest` | Null for managed operation. Disposable qualification uses a separate fixture directory, manifest and explicit startup flag. |

Run `admission-scope` for the product runtime and authentication pins. The
command prepares evidence for an administrator and opens no listener. Use the
template in the ZIP to prepare private registration and deployment-scope
records. The administrator verifies the records and supplies their digests.
Run the matching source distribution's binding utility in the approved
environment.

```sh
(umask 077
 "$JAI_PYTHON" -c 'import ir, sys, workflow_listener; sys.stdout.buffer.write(ir.encode(workflow_listener.product_runtime_manifest()))' > "$JAI_RUNTIME_MANIFEST")
"$JAI_PYTHON" -m mcp_package --root "$JAI_ROOT" --product persistent-workflow-management \
  bind --distribution "$JAI_EXPORT" --private-output "$JAI_BINDING" \
  --observation "$JAI_REGISTRATION" --observation-sha256 "$JAI_REGISTRATION_SHA256" \
  --deployment-scope "$JAI_APPROVED_SCOPE" --deployment-scope-sha256 "$JAI_APPROVED_SCOPE_SHA256" \
  --runtime-manifest "$JAI_RUNTIME_MANIFEST"
```

Run `verify-binding` in place of `bind` with the same inputs to check the
private output. Point `binding_path` at its `binding.json`. The generic
archive stays unbound. Compare the generated manifest with the approved
product runtime manifest supplied through your administrator. The product
receipt pins the interpreter, relevant dependency files and native
verifier along with the JAI sources.

With the binding configured, run `admission-scope` again for the exact
deployment digest. A machine administrator independently checks the product
receipt and distribution provenance, workspace eligibility, exclusive
operator access, dedicated registration and tunnel, and pinned mutual TLS
between the approved adapter and the listener. Verify both peer identities,
the allowed context and absence of public or direct ingress. Keep the
persistent listener separate from the read-only tunnel and registration.
Provider controls that need manual inspection require a recorded,
scope-bound administrator decision. If the provider cannot establish the
required private registration before activation, leave the listener disabled.

The administrator records approval in root-owned
`/etc/jai/workflow-admission.json` under root-controlled directories. The
file uses `schema_version` `jai-web-workflow-admission/1`, `decision`
`APPROVE`, `deployment_sha256`, `product_sha256`,
`access_boundary_sha256`, `service_uid`, `approved_from` and
`approved_until`. Use the reported digests and service user ID and a window
of up to 24 hours in UTC epoch seconds. The approval must cover the listener
window. The service user needs read access to the file. Keep write access
with the administrator. Run `doctor` before `serve`. Revoke access by
removing the approval, and stop the listener with `SIGINT` or `SIGTERM`.

The separate OAuth route uses configuration version
`jai-web-persistent-workflow/1` and current live capability evidence.
Supply `secret_until`, the exact trusted certificate-authority bundle in
`idp_ca`, and the protected credential file with
`--introspection-secret-file`. Use `--approved-edge` only with an approved
OAuth edge.

[Read-only service and private transport prerequisites](read-only-chatgpt-setup.md)
