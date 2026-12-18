# Carrier contracts and cost controls

The carrier boundary prepares and observes one issued invocation at a time.
The synthetic adapter runs entirely offline and emits synthetic evidence.
Managed native execution selects Codex or Claude Code using explicit trusted
deployment configuration, with Codex as the default. Authentication of the
MCP client is independent of the selected execution carrier. The common
package uses the web assurance contract and canonical build inventory and
requires no provider SDK or account for offline verification.

## Trust and provenance

- The consuming service authenticates the caller, resolves the exact object
  and obtains current authorization facts through its existing policy
  boundary. Supply those facts from trusted server code. Keep bearer headers,
  provider credentials, signer keys and raw conversation history outside
  carrier requests and accounting records.
- Supply the exact issued assignment, isolated context, invocation, worker
  tool ceiling and deadline. Verify inventory source pins against the
  host's currently admitted projection. Assignment, context and capture
  references retain their native protocol meaning. Context isolation and
  reviewer read-only enforcement remain obligations of the carrier adapter.
- A capability declaration describes the implementation. Dispatch requires
  explicit B1 opt-in and a current assurance decision over the exact operation,
  object, carrier, assignment and scope. Signing, acceptance and release
  use their existing human and Fabric boundaries.
- A synthetic capture carries its own provenance. Use it to test the
  preparation, accounting and recovery interfaces. Production capture
  admission requires authentic provider observations and the native verifier.

## Allowances and metered accounting

Native subscription execution uses the existing local assignment, time,
token and rework controls. The optional metered path has its own enablement,
price and budget policy. It defaults to off. Hosting is a separate cost.
Provider credit balances and actual charges require provider evidence.

Reserve a conservative upper bound for the selected provider, project,
model and workload, then commit a durable launch intent before calling the
carrier. The price snapshot is fixed for the attempt. Estimates, reserved
amounts, cumulative provider usage, calculated usage cost and reported
billing have distinct meanings. Keep the original values and the observation
history when a newer price becomes available.

`BudgetPolicy.from_dict` admits a closed `jai-carrier-budget-policy/1`
document. A policy explicitly enables one tenant, provider and project
and sets expiry, per-job, engagement and UTC-day caps, concurrent slots,
maximum tokens, elapsed seconds, attempts and retry backoff. A
`jai-carrier-pricing/1` document admitted by `Pricing.from_dict` pins the
provider, model, workload, source digest and validity interval. Its rates
are integer USD micros per million units. Ordinary input, cached input
and other counters must be disjoint where present. Every quoted unit
requires an explicit count, including zero. The estimate sums exact
count-times-rate products and rounds up once to an integer micro. For
example, 3 input units at 100,000 and 2 output units at 600,000 synthetic
micros per million yield an estimated 2 micros.

Local writers serialize admission and state changes on one operator-owned
SQLite database. All consumers of the configured provider project must use
that same database on a local filesystem with working SQLite locks. Copies
and distributed deployments need a shared transaction and recovery boundary.
A carrier effect and its recorded observation can commit independently. When a
process loses its lease or response after intent, retain the reservation and
reconcile the original invocation. Release a hold only after a local
pre-intent cancellation, verified proof of zero effect or reconciled final
usage. A timeout alone supplies no such proof. Record full known usage even
when it exceeds the reserve or cap. Keep the account blocked when
reconciliation requires owner action. Provider credit exhaustion and rate
limits preserve state and confer no fallback, automatic retry or recharge.
The reserve can bound only the prices and usage units it models. External
billing overhead and any charge the provider has yet to confirm remain
outside the local accounting limit.

| Ledger field | Meaning |
|---|---|
| `state` | `reserved` holds capacity before intent. `pending` keeps the hold while the provider effect or its final usage is unresolved. `settled` records final usage. `released` records proof of zero effect. |
| `reserved_micros` | Original conservative estimate. The record retains it after settlement. |
| `usage` | Last trusted cumulative quantities, or null until quantities are known. |
| `estimated_micros` | Cost calculated from those quantities using the original price snapshot. |
| `billed_micros` | Provider-reported billed cost, or null when billing is unknown. |
| `charged_for_admission_micros` | Amount counted against local caps. It uses the greater of calculated and billed cost and retains at least the reserved amount while the hold is open. |
| `condition`, `next_action`, `breach` | Latest accounting condition, the action implied by the local state and lease, and whether the attempt crossed a bound. |

## Host integration

The [carrier schema](contract.schema.json) defines the declaration, launch,
observation and capture envelopes. Use `contracts.document_digest("launch",
launch)` for the assurance payload pin. `contracts.protocol_pins(inventory)`
looks up the exact native schemas in the validated canonical inventory.
`contracts.job_handle(launch)` gives a stable lookup key for the same
envelope. A key carries no caller permissions.

An offline consumer can compose `SyntheticCarrier` from its explicit
declaration, `Ledger` in a private directory, and `LocalCarrierService`.
Pass an explicit clock, validated inventory and a trusted resolver returning
`IssuedLaunch` for the requested object. The service accepts the exact
assurance `jai_dispatch` request, the issued launch envelope and the isolated
worker bytes. Status, cancellation, capture and reconciliation use their
corresponding assurance status or cancellation requests for the same launch.
The [offline tests](../../../../tests/test_web_carrier.py) construct this
fixture end to end from the canonical compiler and exercise lost responses
without using a provider account.

The local ledger owns only reservation, intent and usage records. The
daemon can consume the accounting boundary from a trusted service handler
and continue using its existing engagement revision and job lease. Bind the
resolved attempt and lease to the same issued invocation before the carrier
effect. Changes across the daemon and ledger databases have separate commit
boundaries and require reconciliation by exact identity.

The authentication service continues to own transport identity and scopes.
Its restricted MCP facts cannot supply native proof, API project ownership or
budget approval. A future carrier must obtain those inputs through the
appropriate trusted boundary and recheck volatile facts at dispatch.

A trusted accounting consumer uses `Ledger.reserve` and the winning
`Ledger.intent` claim before an effect, then `Ledger.observe` for verified
usage and outcome evidence. `Ledger.status` addresses the exact scoped
attempt and input digest. `Ledger.cancel_before_intent` proves that the
pending transition could not win. `Ledger.reconcile_account` requires a
trusted verifier and a single-use evidence digest before it can clear an
account block. Historical usage and caps continue to apply. Unresolved
reservations count against new-day admission, and finalized usage is
attributed to the original UTC launch day.

The same physical invocation digest cannot be assigned a second job key
within an engagement. An explicit retry uses a newly issued invocation,
a sequential attempt, proof that the previous attempt had no effect and
the configured backoff. After intent, the service rechecks live policy
and account admission before passing the cutoff to the adapter for its
effect-boundary check. A stop recorded after the final local admission
read can race with a provider send. The durable intent remains available
for reconciliation. A cancellation or failure with partial usage records
the known quantities and retains the hold until final usage arrives.

The native Codex and Claude Code adapters use the same invocation and
observation interfaces and retain their host-specific transport, model
mapping and capture admission rules. Use the already
issued assignment and work context from native invocation preparation.
Pass the captured model registry and `model_router.resolve_snapshot`
to `contracts.native_model_snapshot` to pin the exact primary mapping.
Enforce the existing native local allowance at the native adapter.
The native adapters share the durable job enrollment, lease and capacity
management, scoped admission, structured return compilation and Fabric
validation. Each author and reviewer is independently issued and bound to
its own context. A locally confirmed process start is a different observation
from an accepted structured result. The Claude Code CLI has a durable claim
and captured terminal envelope. After possible dispatch with a missing
terminal envelope, retain uncertainty and the original reservation. Local
process termination alone cannot prove that the provider never ran the turn.
The Claude Code development carrier has offline fixtures. Actual native
subscription and capture qualification remains NOT_OBSERVED. See
[governed dispatch](../../../../docs/operations/governed-dispatch.md).

A metered adapter
must establish the actual project and model, usage units, price source,
worst-case overhead, cancellation proof and account recovery policy before
enablement. The developer fixtures use synthetic prices for arithmetic and
recovery tests. Operator pricing, spend caps, permitted accounts and
provider authorization remain unconfigured.
