# Access Review training project

These fixed inputs are fictional training data. Open Codex in this directory
and provide the matching exercise runbook. Preserve the supplied baseline.
Use a local disposable copy for changes and put observations and products
under the run's output directory. Source records describe the initial
exercise and do not establish observed results or authority.

## Supplied inputs

- `inputs/grants.csv` — authoritative initial grant export
- `inputs/policy.json`
- `inputs/requests.csv`
- `inputs/review-scope.md`
- `inputs/role-rules.md`
- `inputs/subjects.csv`

## Local tenant baseline

Use SQLite 3 or Python's standard-library SQLite interface. From this project,
create a disposable database wherever the runbook assigns the run work
directory. With the SQLite CLI, use
`sqlite3 <run>/work/tenant.sqlite < identity-baseline.sql`
once against a fresh database. The schema includes subjects, active grants,
exercise decisions and audit events. The supplied requests and policy are
the inputs for operator decisions. SQLite stores the exercise records.
It is not an identity provider or privileged access management platform.

Use a fixed exercise clock such as 2026-10-01T09:00:00Z. Reconcile the
three initial grants against grants.csv. In the ordinary path, review the
conflicting AR1 and the read-only AR4, record actual exercise decisions and
advance the clock explicitly to test expiry where applicable. When a grant
or revocation is authorised, write the change and audit event atomically.
Capture before/after queries, rejected-request evidence and independent
certification. Use AR3 in a separate leaver exercise. Reserve AR2 and any
vaulting or session monitoring for an approved PAM lab with actual evidence.

Read [the decision context](inputs/decision-context.md) before commissioning the deliverable.
