# Scoped native Codex carrier

`carrier.codex.CodexCarrier` implements the carrier interface for one
existing Codex singleton. It uses the installed App Server client, native
invocation preparation, member broker and completion validator. The host
supplies a local daemon job snapshot and the exact native invocation. The carrier
does not expose a dispatch route through the web daemon.

## Host configuration

Supply an explicit `CodexLaunchContext` with the canonical executable and
binary digest, exact initialized App Server interface string, existing
operator-owned home and Codex home, and a separate empty, private worker
directory. Supply the expected subscription plan classification, a private
digest of the selected account ID and the operator's included-only
confirmation. The owner must establish that their account has no automatic
paid fallback for this route. The client inherits a minimal local environment
and uses the native OpenAI ChatGPT subscription route. It reads non-refreshing
account state and checks the current included allowance before launching.
Missing or ambiguous route evidence prevents launch.

Production consumers supply their current assurance request and `IssuedLaunch`
resolver. Evidence must cover the exact B1 scope and capability declaration.
The isolated qualification constructor takes a separate human approval
reference, exact launch digest, expiry and disposable root. The root must
contain both the synthetic journal and its separate worker directory.
Qualification receipts stay in that journal's private carrier storage.
The qualification adapter does not publish a carrier capture reference.

Use the native prepared prompt bytes and copy native assignment and context
references into plain JSON objects. The adapter verifies canonical inventory protocol pins,
the native invocation, model/workload mapping, deadline and finite native
allowance. `invocation_sha256()` pins the physical invocation controls.
`allowance_sha256()` pins its existing elapsed-time bounds and the host's
additional observed-token and rework ceilings. Supply `job_handle(launch)`
as the lookup key. Preserving author output through a structured native
return requires no workspace write permission.

The host passes `read_job` for current local daemon facts and `hold_job` for the
final short local daemon transaction. Both provide the same `JobLease` projection.
The context manager must keep the actual local daemon job and revision stable while
native admission commits. The assurance resolver used inside that boundary must
avoid opening a conflicting local daemon write transaction. The native validator
also checks the current candidate and context in the Fabric transaction.
Author and reviewer use fresh environment-free, network-denied threads.
Only scoped reads and selection catalogue operations reach the broker.
Model-facing shell, MCP, signing and approval tools are unavailable.

## Recovery

Launch intent is durable before the App Server effect. The journal's canonical
carrier directory owns the intent, exact thread and turn, scoped receipt and
local admission fence. A missing or staged receipt after an existing intent
is indeterminate unless the native carrier recorded confirmed non-dispatch.
An identical launch observes existing state. Reconciliation may read or
interrupt the exact boundary, but never sends a replacement turn. The
reviewer or author cannot change the approved cutoffs or signed authority
records through its response.

The daemon transaction, private carrier receipt and native journal commit at
different boundaries. Losing the local daemon lease or an explicit cancellation
fences admission. Terminal results received after a fence stay in private
native receipts for investigation. local daemon consumers must use the current
revision and lease for their own compare-and-swap before applying any
carrier result. The host must preserve the journal and its carrier directory
together during recovery. Missing, mismatched or corrupt evidence fails
closed. Keep both stores under trusted local control.

Native elapsed time and observed tokens are operational limits. Native CLI
token events are cumulative and may arrive after the provider has produced
more tokens. Crossing the observed ceiling interrupts the turn and fences its
result. carrier usage retains the available counters and leaves finality
unasserted when the protocol cannot establish it. The bridge never invokes
the metered ledger, assigns an estimated monetary cost or treats a provider
completion as release authority. Claude CLI can use the same common contract
with its own native transport and separate qualification.
