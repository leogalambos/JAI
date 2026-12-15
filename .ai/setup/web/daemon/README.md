# Local web daemon core

The daemon exposes an in-process Python service over a validated canonical
inventory and a private local state directory. It supports authorized
catalog and status reads in B-read and B0, and draft changes in B0.
Production capability decisions come from the web assurance evaluator
and its current scope-specific evidence. The offline fixtures use mock
sessions and evidence.

## Host contract

Use `LocalState(absolute_private_directory)` and
`Service(state, ir_bytes, manifest_bytes, source_sha256=source_pin,
authenticate=authenticate, assurance_context=assurance_context)`. The host
compiles or verifies its current inputs with the [inventory compiler](../README.md)
before pinning their source digest. The service validates the IR and manifest
and checks the source and policy pins on authorization.

`authenticate(session)` returns a current `Principal(tenant, subject, kind,
scopes, operations)` or `None`. `assurance_context(principal, target)` returns
the current trusted assurance context, including object policy, capability state and
matching evidence. The service constructs the assurance actor and request after
resolving the target. Reauthentication after acquiring the database transaction
checks for session changes and refreshes grants. Keep callbacks bounded and local.
An application using this service must keep its state handle and policy callbacks
within trusted server code. See the [assurance contract](../assurance/README.md).

`execute(session, request)` accepts a JSON-compatible dictionary shaped by
[service.schema.json](service.schema.json). A transport adapter must apply the byte
bound before parsing, reject duplicate JSON members, authenticate the session
and keep its handle separate from the decoded request. The core accepts a
365,000-byte canonical request. Its status and errors include a correlation ID
and keep raw diagnostics and caller input out of the error message.

An example B-read request using an explicitly enrolled B-read session:

```json
{
  "api_version": "jai-web-daemon/1",
  "operation": "jai_list_workflows",
  "assurance_profile": "B-read",
  "payload": {"limit": 10}
}
```

| Operation | Input and resulting data |
|---|---|
| `jai_capabilities` | Empty payload. Returns local implementation flags, implemented handlers and assurance readiness. Authorization still applies to each handler. |
| `jai_list_workflows` | Optional `after` exact-ID cursor and `limit` up to 100. Returns source digest and ordered rows with ID, title, semantic digest and lookup revision. |
| `jai_get_contract` | Exact `kind` and `id`, optionally pinned by `revision`. Returns the canonical inventory record and exact resource, source digest and lookup revision. The lookup revision hashes the typed ID and pair of record and resource; their component digests retain the canonical inventory definitions. |
| `jai_create_engagement` | `intent` and exact inventory `workflow_id`. Use expected revision zero. Returns an opaque draft engagement ID at revision one. |
| `jai_get_status` | Engagement ID and optional local `job_id`. Returns draft metadata, a job count or exact job state. Enrolled native views return native identity, scope, head and scoped counts. |
| `jai_submit_result` | Engagement ID and bounded draft text. Atomically records the draft and queues a local deterministic check at READY. |
| `jai_resume` | Engagement ID, `job_id` and optional action. `recover` is the default. Worker actions `start`, `heartbeat`, `finish` and `abort` use a trusted service principal with the corresponding engagement grant. |
| `jai_verify` | Engagement ID with exact `job_id` for draft integrity checks. An enrolled native target yields the native assessment projection. |
| `jai_import_evidence` | Engagement ID, canonical Base64 content, media type, classification and SHA-256. Returns a staged-untrusted artifact reference. |
| `jai_get_artifact` | Engagement ID, `artifact_id` and exact SHA-256. Returns its checked Base64 bytes and scoped reference. |

The success envelope carries `data`, optional numeric `revision`, profile,
evidence references and correlation ID. Errors carry `code`, `reason`,
a static message and a retryable flag. Native reads return their verified head
in `data.native_head`. See [the native operation mapping](NATIVE.md) for all
unavailable transitions.

## Local state, crash recovery and jobs

Use one private, operator-owned POSIX directory on a local filesystem with
SQLite locking. Parent directories and database sidecars require trusted host
control. The database uses schema version 1 and verifies its application ID,
schema, database integrity and foreign keys at open. Version 1 initializes a
fresh database. A different schema needs an explicit compatibility migration.
SQLite 3.37 or newer is required for strict tables. Operator snapshot and restore
also require Python SQLite builds that provide serialize and deserialize.

B0 mutations require an idempotency key and the expected engagement revision.
Each committed mutation increments that revision once. Writer transactions
acquire the lock before loading the current revision. After authentication,
object authorization and a assurance decision, an exact retry returns the saved
response ahead of the CAS check. Idempotency keys are unique per tenant and
subject. Their fingerprints include operation, target, request contents, actor
kind and exact trusted assurance scope. A changed fingerprint collides. A different
key with a stale revision is rejected. Creation replay also checks authorization
against the resulting engagement. Reads use a SQLite query-only transaction and
make no business-state writes.

SQLite commits draft changes, job transitions, staged bytes, the idempotency
receipt and a minimal audit row together. A process exit before commit rolls
back all of them. A process exit after commit allows the receipt to be replayed.
Audit rows contain the operation, opaque engagement and correlation IDs,
revision and timestamp. Error or denial records are returned through the API.
Keep transport logging free of request bodies, replay data and lease tokens.

A deterministic draft job moves from CREATED to READY, then through an internal
assignment to RUNNING. Start returns a new 30-second lease. Heartbeat and finish
require the live lease token, as does a worker abort. Recovery of an expired
lease returns a repeatable local check to READY. The new lease fences previous
workers. Successful finish verifies draft bytes and workflow provenance and marks
the result RESULT_VALIDATED. Abort makes the job terminal. The job transition
model also handles explicit review or handoff, denial, and authority or
reconciliation blocks. An already blocked or uncertain job cannot resume
automatically. These branches are exercised with mock envelope state. Provider
dispatch, native capture, receipt application and release are unavailable at
this service boundary.

## Staging and operator recovery

Artifact imports are limited to 256 KiB of UTF-8 text, JSON or ZIP. The ZIP
checks cover up to 64 regular files, 1 MiB expanded content and a 100:1
per-member compression ratio, with bounded decompression and integrity and
portable path checks. ZIP members are inspected as bytes. Quarantined payloads
stay in SQLite under authenticated engagement ownership, with immutable
digest, size, type and provenance metadata. Malware analysis, unpacking,
native evidence admission and download links are adapter work.

Operators can use `state.snapshot()` and `LocalState.restore(new_directory,
snapshot_bytes, expected_sha256)` for a 64 MiB maximum verified copy. Keep the
digest separately from the sensitive backup bytes. Restore verifies the exact
bytes and v1 database before placing a fresh file in a private directory.
Exercise restore offline and retain the original database and native history.
These APIs copy local envelope state and allow historical snapshots. They
provide no rollback resistance. Backup retention is operator-managed, including
the lifetime of idempotency receipts and quarantined content. Stopping use of
the service leaves the original Fabric files and operator-managed state intact.

## Adapter handoff

Deploy remote interfaces only through the scoped authentication and authorization
boundaries. Native enrolment, receipt verification, and evidence admission are
owned by the corresponding lifecycle services.
