# Takeover assessment

Conflux was reviewed as a pinned Java component in a fictional takeover exercise. The independent reviewer lodged four open findings. The separate governance assessment lodged three open gaps, one of which overlaps the recovery finding. No local repair was commissioned.

- **R1 · High, open.** Supplier recovery ownership, procedure and an authorized rehearsal remain open. The outgoing supplier must identify all three. Receiving operations should witness the rehearsal before recommending takeover. Governance finding G1 covers the same prerequisite.
- **R2 · Medium, open.** The weak-listener test contains an assertion that cannot establish cleanup. Receiving engineering owns the proposed next check.
- **R3 · Medium, open.** Context removal and name enumeration have no direct calls in tracked tests. Receiving engineering should review the operation contracts before proposing coverage changes.
- **R4 · Medium, open.** The build pins dependency versions and Gradle but lacks tracked dependency locks, verification metadata and a wrapper distribution checksum. Release engineering should establish the reproducibility evidence before relying on the component build.
- A Java 25 compiler targeting Java 21 compiled the production sources. The full Gradle check remains unexecuted because the required distribution was absent and acquiring it would exceed scope.
- **G2 · Medium, open.** Receiving ownership and independent change approval remain open. The governance assessor rated this gap medium. The proposal assigns engineering, release, operations and documentation roles with deputies and escalation to the service owner.
- **G3 · Medium, open.** Registry availability and rollback evidence remain open. The governance assessor rated this gap medium and assigned the proposed next check to release engineering.

The exercise operator authorized continuation of local review with recovery open. The assessment and proposed roles remain advisory and takeover acceptance remains pending.

[Takeover assessment and ownership proposal](product.md)
