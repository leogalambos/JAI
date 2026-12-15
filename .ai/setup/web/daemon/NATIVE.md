# Local Fabric read bridge

The daemon binds an opaque service engagement to one exact existing Fabric
journal and use scope through operator configuration. The authenticated
tenant and subject must match that binding. The daemon evaluates assurance,
object authorization and current scopes before accessing the bridge. Native
identity, revision and references in a response come from the verified mapping
and journal. Daemon draft state and its revision belong to the service store.

## Operation mapping

| Operation | Local implementation and native boundary |
|---|---|
| `jai_capabilities` | Service operation. Uses the assurance evaluator for the selected profile and caller. |
| `jai_route` | Unavailable here. Routing belongs to the portable selector and its transport integration. |
| `jai_get_contract`, `jai_list_workflows` | Service reads from the validated inventory. Typed contract reads use `ir.lookup`. |
| `jai_create_engagement` | Service creates a B0 draft. Native initialization would require an explicit `bootstrap` message through `lifecycle.Store.submit` with its exact profile, controller, L0 inputs and scopes. That write is unavailable here. |
| `jai_get_status` | The service returns a draft view or uses `Store.read()` and `State.readiness(scope)` for enrolled Fabric state. Native results contain the verified head, native identity and scoped counts. |
| `jai_get_assignment` | Native assignment issuance is unavailable here. `governed_workflow.Workflow.issue` checks the stored mandate, phase and current ready basis and records an exact native context. |
| `jai_submit_result` | Service-level draft validation only. Native admission requires the issued context and validated provider capture through the native controller and `Store.submit_invocation_completion`. Direct assignment messages fail the native origin gate. |
| `jai_dispatch` | Unavailable here. `governed_dispatch.Dispatcher.dispatch` operates on a native issued context and enrolled execution policy. B1 requires a qualified carrier and its budget contract. |
| `jai_job_status`, `jai_cancel_job` | B1 operations unavailable here. The B0 draft-check envelope uses `jai_get_status` and trusted worker controls through `jai_resume`. Native cancellation and usage require an issued context and corresponding controller observation. |
| `jai_list_escalations`, `jai_get_dossier` | Unavailable here. Native episode and escalation facts belong to the replayed state and its exact owned versions. Serving them requires an independently authorized, bounded projection of the native records. |
| `jai_prepare_authority`, `jai_authority_status` | Unavailable here. Authority requests require a purpose-specific exact action descriptor and current native basis. Status must distinguish a request, a verified receipt and the actual native applied decision. |
| Receipt submission and authority application | Unavailable here. The native proof pipeline uses `operator_actions.verify_receipt` and the governed wire and lifecycle checks for purpose, signature, request bytes, policy, scope, expiry and replay. Native application uses a validated decision through `Store.submit`. Signing stays with the independent human route. |
| `accept`, `release` | Unavailable here. These are separate native decisions with separate acceptance or release purpose keys, exact subject/basis and distinct lifecycle gates. |
| `jai_resume` | Daemon recovery can advance its own envelope. Native workflow progress needs a validated current native action, such as `Workflow.advance` on an exact procedure reference or `Workflow.submit_decision` for its supported controls. Native resume is unavailable here. |
| `jai_verify` | With an enrolled exact target, `Store.read()` and `State.evaluate(reference, scope)` provide the same native assessment used by `Store.current_basis`. The bridge projects the subject, verified head and eligibility booleans. |
| `jai_get_artifact`, `jai_import_evidence` | Service artifact reference and quarantine staging. Native `Store.put_blob` provides immutable local bytes for later native validation. Governed evidence admission, native blob exposure and downloadable links are unavailable here. |

## Enrollment and failure handling

`NativeBridge(root, bindings)` expects an absolute operator-owned POSIX
directory, with group and other write disabled, and an explicit set of
`NativeBinding(tenant, subject, engagement, native_id, relative_ledger, scope,
verification_target)` values. Keep the directory, its ancestors and its
contents under trusted host control. Each ledger name is a direct child in
that directory, with a `.jsonl` suffix. The bridge opens no caller-supplied
paths. It checks the journal and uses the native non-following descriptor
reader for journal and material files. The same daemon locator or journal
filename may occur only once in an enrollment.

The controller enrolls a target for `jai_verify` as an exact
`(logical_id, version_id)` tuple in the binding's existing scope. Enrollment
and authentication belong to the host. A local fixture can enroll a disposable
unsigned test journal explicitly. The bridge uses the packaged native runtime
and preserves its existing verification of any historical public proofs.
There is no ambient Fabric working directory, new trust path or signer
enrollment step. The service must keep its spool separate from the native
journal directory.

The bridge retains each native Store so unchanged reads reuse its verified
checkpoint and a newly committed suffix is checked by the existing verifier.
It acquires Fabric's shared lock with a nonblocking attempt, then releases it
after taking the stable verified projection. A held writer lock or existing
durable append intent yields `JOB_PENDING` without attempting recovery. Only
the native writer can reconcile the native append intent under the existing
exclusive lock. For unknown bindings use `NOT_FOUND`, for an unenrolled
verification target use `UNSUPPORTED_CAPABILITY`, and for invalid native state
use `INTEGRITY_FAILURE`. Error text and response data omit host paths, native
diagnostic details, source bytes, receipt bodies and private evidence.

The daemon offers no cross-store native mutation transaction. Disabling an
enrollment or stopping the local service leaves the native journal and its
audit history intact. Copy, restore or rollback of native history remain
outside the daemon. A native history or material mismatch fails closed.

## Adapter boundaries

- The MCP adapter must supply authenticated caller context and may expose
  only supported operations. The B-read surface uses read operations.
- The authority adapter must preserve the native purpose-bound receipt and
  current-basis checks and apply the exact accepted native decision through
  the native writer.
- The carrier adapter must return native capture keyed to the exact issued
  assignment and context. A future dispatch adapter must prove safe retry and
  reconcile durable intent against an actual native outcome.
- The governed service adapter must keep capture, independent review,
  acceptance and release gates distinct. Job completion grants no release.
  Future Claude CLI or API carriers use these same boundaries after their
  separate qualification.
