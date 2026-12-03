# Exit rehearsal and receiving checks

Continuity and Identity leads use this record to see what the team should repeat before relying on a supplier exit. The exercise used two bundled fictional identifiers and a two-column CSV. It sent no messages and contacted no supplier.

| Check | Input and operation | Observed result |
| --- | --- | --- |
| Partial file | Only S01 supplied, with the expected header | Reconciliation returned missing S02. The receiving store remained empty. |
| Portable export | Read the bundled file, export in reverse order, compare by identity and state and write the receiver copy after reconciliation | Exact coverage of S01 active and S02 closed. Two rows preserved. |
| Current access | Reopen the persisted receiver CSV through the local application as the exit reader | Two rows returned. |
| Revocation | Remove the exit reader from the active grant set and try the same read | Read denied. |
| Continuity | Reopen the same persisted CSV through a separate application grant | Two unchanged rows returned. |

The portable interchange format and order-independent import were demonstrated on the fixture. The sample lacks timestamps, delivery payloads and large-volume history. The exercise does not validate field completeness, real supplier export or restoration, supplier access revocation, retention or deletion. The revocation is at the local application boundary and does not change filesystem permissions.

## Receiving checklist for a real exit

1. **Contract Manager:** Confirm the exact portable fields, deadline, fees, business continuity, secure transfer, retention schedule and subprocessor treatment before relying on any exit clause.
2. **Service Owner and records owner:** Freeze an attributable reference inventory. Check schema/version, counts, duplicates, identifiers, states and expiry. Reject an incomplete delivery and retain the prior readable copy.
3. **Continuity Lead:** Import in an isolated receiver, reconcile against the frozen inventory and observe actual recovery/readability and replacement coverage. Include representative volumes and a recorded acceptance decision.
4. **Identity Lead:** Revoke real supplier-facing identities, tokens and applicable sessions after continuity access is confirmed. Capture an allowed read before revocation and rejected access afterward. Verify independently with the affected identity boundary.
5. **Privacy Owner:** Obtain and review required retention or deletion evidence, backups and subprocessor disposal. Retain the authorised evidence while limiting the rest to the agreed schedule.

The exit evidence supports further assurance. The Supplier Service Owner controls the remaining onboarding decision.

The [continuation and completion record](completion.md) shows how the missing documentary items were assessed in the synthetic exercise.
