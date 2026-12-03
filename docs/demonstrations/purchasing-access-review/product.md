# Access review dossier

[Download the standalone HTML](decision-pack.html).

## Service owner decision sheet

The purchasing service owner should refer the leaver entitlement to the independent leaver-transfer procedure. Close the temporary grant as removed in the lab. Keep privileged access outside this exercise.

| Request | Existing access and request | Exercise decision | Observed disposition |
| --- | --- | --- | --- |
| AR1 | Active purchasing requester asks to approve purchases for shift cover | Deny because requester and approver are incompatible | No approver entitlement added |
| AR2 | IAM operator asks for emergency administrator access | Refer to the separately governed PAM variant | No privileged mutation |
| AR3 | Departed user has purchase approval and a removal request exists | Refer to leaver-transfer owner | Same approval entitlement present at both observations |
| AR4 | Active requester asks to read purchase status for outstanding orders | Fictional owner approves exactly eight hours of read-only access | Grant recorded, expiry distinguished from removal, and removal observed |

## Entitlement and evidence reconciliation

The initial state came from the bundled SQLite schema and seed. All three initial subject-entitlement pairs matched the CSV. The candidate read entitlement was usable at the synthetic start time and was no longer effective at the eight-hour expiry boundary. The row still existed at expiry. The lab IAM operator then removed it and recorded the removal in the database audit table. The three original entitlement pairs reconciled after that removal.

Two observations of the leaver's unchanged purchasing approval grant were made at exercise times 09:00 and 11:00. Two hours is the evidenced observation interval. It provides no bound before the first observation or after the second. IAM must bring an authorised revocation receipt and a fresh effective-entitlement query. Independent Governance certifies that result separately. Until then, leave the finding open and refer it on the next review.

The work used fictional decisions and a disposable database. It supplies no signed human authority for changes to a live tenant.
