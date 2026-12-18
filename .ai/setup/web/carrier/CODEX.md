# Scoped native Codex carrier

`carrier.codex.CodexCarrier` implements the carrier interface for one
existing Codex singleton. It uses the installed App Server client, native
invocation preparation, member broker and completion validator. The host
supplies a local daemon job snapshot and the exact native invocation.

## Host configuration

Supply an explicit `CodexLaunchContext` with the canonical executable and
binary digest, exact initialized App Server interface string, existing
operator-owned home and Codex home, and a separate empty, private worker
directory. Supply a private digest of the selected ChatGPT workspace account
ID. The client starts in a minimal local environment with ChatGPT
login and the built-in OpenAI subscription route pinned. It excludes inherited
developer API credentials. The model and workload class are pinned by the
issued invocation.

The carrier uses `account/read` with `refreshToken: false` to verify the
ChatGPT authentication type and exact route. It validates
`workspaceRouting.chatgptAccountId` and `workspaceRouting.backendOrigin`.
The separate `userId` identifies the user and cannot substitute for the
routed account ID. The user or administrator manages the provider
subscription, usage allowances and billing.

Production consumers supply their current assurance request and `IssuedLaunch`
resolver. Evidence must cover the exact governed execution scope and
capability declaration.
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
additional observed-token and rework ceilings. The host's
`NativeExecutionLimits` sets finite limits for invocations, attempts, and
concurrent work in the engagement. Supply `job_handle(launch)`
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

Launch intent is durable before the model turn can be sent. The journal's canonical
carrier directory owns the intent, exact thread and turn, scoped receipt and
local admission fence. A missing or staged receipt after an existing intent
is indeterminate unless the native carrier recorded confirmed non-dispatch.
An identical launch observes existing state. If the account check cannot reach
App Server, the host receives `NATIVE_PROVIDER_UNAVAILABLE` before launch intent
and may request execution again after recovery. If worker preparation loses
the App Server connection before sending the model turn, the carrier records
a native stop for the exact invocation and reports the same code. A later
attempt needs a fresh issued invocation and current authority. Established
terminal failures such as provider rate limits or service outages retain the
exact native observation. Reconciliation may read or interrupt the exact turn. The
reviewer or author cannot change the approved cutoffs or signed authority
records through its response.

An authorized host can abandon a pinned, unstarted launch. The daemon first
fences the exact lease. The carrier then checks for existing intent, receipt
or sent state under the journal's canonical driver lock. It writes a local
stop intent before committing the no-dispatch receipt and corresponding Fabric
stop. The local stop intent allows recovery after a crash between those writes.
An ordinary launch intent with unconfirmed effects keeps its capacity slot.
The daemon releases the slot after verifying the exact no-dispatch receipt
against the Fabric stop, or projecting a verified terminal provider result.

The daemon transaction, private carrier receipt and native journal commit at
different boundaries. Losing the local daemon lease or an explicit cancellation
fences admission. Terminal results received after a fence stay in private
native receipts for investigation. Local daemon consumers must use the current
revision and lease for their own compare-and-swap before applying any
carrier result. The host must preserve the journal and its carrier directory
together during recovery. Missing, mismatched or corrupt evidence fails
closed. Keep both stores under trusted local control.

Native elapsed time and observed tokens are operational limits. Native CLI
token events are cumulative and may arrive after the provider has produced
more tokens. Crossing the observed ceiling interrupts the turn and fences its
result. Carrier usage retains the available counters and leaves finality
unasserted when the protocol cannot establish it. Provider usage can consume
the account's allowances or incur charges. These controls provide operational
limits and carry no guarantee about financial cost. The Claude Code adapter
uses the same common contract, native job boundary and canonical result
validation with its own native transport and separate qualification.
See [governed dispatch](../../../../docs/operations/governed-dispatch.md).
