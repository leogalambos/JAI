# Relay a native public authority receipt

JAI prepares an unsigned native package for a lifecycle decision, acceptance
or release. The human reviews and signs the exact request in the existing
protected terminal. Return only the public receipt. JAI verifies and binds it
before the separate Fabric application step.

The MCP tool `jai_submit_receipt` can carry the actual public receipt in place
of a Codex interaction. It accepts the enrolled web engagement ID and a
payload with the following fields.

| Field | Value |
|---|---|
| `handle` | Native package UUID, equal to the unsigned message's request ID |
| `expected_head` | Original Fabric head carried by the unsigned message |
| `receipt_json` | Exact text of the public native receipt file returned by the host signer |

Use the package UUID supplied by JAI. The receipt contains a different request
ID that binds the native operator confirmation. Pass the file text directly
to preserve signed numeric values through the MCP client. The tool returns
the native head of the recorded decision and `applied`, `already_applied`
or `denied`. An applied status identifies a recorded Fabric effect. Query
current Fabric applicability before relying on an earlier acceptance or release
after a later change.

## Protected service configuration

The trusted service supervisor supplies an existing local daemon `NativeBridge` and
`ReceiptRelay` with `ReceiptGrant` entries for the exact bindings and purposes.
Each grant pins the existing public keyring for its purpose. New packages
prepared in the protected native root use the existing binding. authentication enrollment
must explicitly allow `jai_submit_receipt` and each call must also carry
`receipt:submit`. assurance evaluates the transport and then the purpose-specific
effect using the verified native receipt. An OAuth identity identifies the
relay caller. Authority to approve comes from the signed receipt and its
purpose-specific enrolled key.

B-read cannot submit a receipt. B0 can relay an eligible lifecycle decision.
Acceptance and release require B1 qualification and their existing independent
endorsements in addition to the native signature. The narrowly scoped B1
receipt tool exposes no native carrier or dispatch operations.

Keep the signer and private key outside ordinary MCP clients and model
execution. Protect the native runtime, authoritative journal and package
root, trust pins, keyrings and service configuration from untrusted read or
write access. The protected verifier needs public keyrings only. Keep the
relay and other native writers quiescent during host trust administration.
The host signer, receipt bytes, verifier, binder, Fabric writer and their
existing policy remain the authority workflow.

If Fabric reports that an append requires reconciliation, the relay returns
`JOB_PENDING`. In the protected native console, resubmit the exact already
bound `message.json` and `proof.json` with the package's original Fabric submit
command. The Fabric writer reconciles its durable append before applying the
normal receipt and state checks. Then repeat the original receipt relay to
observe the recorded result.

[Native signer, enrollment and terminal workflow](../../../../docs/operations/human-authority.md)
