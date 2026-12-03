# Recovery decision and incident dossier

## Decision for the Incident Commander

Approve further recovery verification against the staged backup and keep real service on hold. The backup is labelled `known-good` by the scenario. It has no recorded capture time and establishes the last trustworthy exercise **state**, with no basis to assign a last trustworthy UTC timestamp. A controlled restore was verified for three fields. Resuming a restricted service would require a separately authorised service health check and evidence that staged data and identity controls are fit for the intended scope. Keep the hold if those checks or authority are missing.

## Attributed incident timeline

| Time basis | Event | Evidence and consequence |
| --- | --- | --- |
| 08:00 UTC | Gateway reports unexpected privileged sign-in | Staged event. Security Assessment should establish whether this login was authorised. |
| 08:03 UTC | Audit record reports export initiated | Staged event. Evidence Lead should confirm target, data scope and whether transfer completed. |
| 08:17 UTC | Operator reports sandbox isolation | Staged event. Incident Commander should corroborate scope before treating containment as established. |
| 09:10 / 09:15, zone unspecified | Unusual login alert and Booking Owner notification | Unverified alert and scenario assumption. Keep apart from the UTC chronology until clock and attribution are reconciled. |

The table shows why an export initiation and a suspicious login warrant investigation but do not establish compromise or disclosure. The supplied custody record lists the Evidence Lead and marks its event input unverified. The local run preserved the original inputs and checked their hashes after restoration. The restore output belongs to the local exercise evidence, separately from the staged records.

## Recovery validation

| Test read from the restored store | Expected | Observed | Disposition |
| --- | --- | --- | --- |
| Complete state | Three keys and their exact values | `known-good`, `3`, `healthy` | Matched |
| Incomplete copy | Missing queue depth triggers hold | Two keys, queue depth absent | Rejected |
| Queue scope | Exact backed-up queue-depth field | `3` | Field matched. Queue contents and replay remain open. |
| Business transaction | Verified booking transaction in approved environment | Outside this fixture | Service Owner must arrange bounded verification. |

The `healthy` value is restored metadata. The test read it from SQLite and did not verify a running booking service.

## Closure and notifications

The Evidence Lead reconciles custody and obtains attributable access and export records. Security Assessment classifies the incident and confirms containment. The Booking Service Owner defines the restricted service smoke test and records a recovery acceptance proposal. Legal and Privacy decide whether the evidence triggers a notification and record the basis and deadlines when applicable. The Incident Commander keeps one decision log and lifts the hold only after the scoped decision and evidence are recorded.

[Standalone HTML decision pack](decision-pack.html)
