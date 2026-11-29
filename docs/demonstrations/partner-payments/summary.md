# Partner payments API executive summary

**Fictional exercise · Architecture draft 0.2.0 · Owner approval pending**

## Business objective and design decision

The payments provider wants to grow partner revenue by opening its payments API to more partners. The proposed architecture supports named attribution for privileged configuration changes, 99.9% monthly availability for financial-service operations, and credential rotation within 90 days without downtime. It traces these commitments from business requirements to operating measures and escalation actions. [Decision and operating pack](operating-pack.md)

The exercise owner selected concurrent old and replacement credentials with controlled expiration. All partners follow the same 90-day maximum. The owner permitted a three-day overlap and a one-month migration window. A defect in the new infrastructure triggers consideration of rollback. Only the CTO may authorize it with CISO consent. The CTO owns collection and review of operating evidence, with the CISO deputizing as needed. [Operator decisions and rationale](interaction.md)

The owner confirmed that availability is measured over each UTC calendar month. Each eligible financial operation counts once by ID, retries are combined, incomplete operations count as failures, and service requests are excluded. Missing data suppresses the result. [Measurement contract](operating-pack.md)

## Evidence and readiness

The independent review verified eight corrections and left five findings open. The final library passed structural checks with 71 typed records and 36 populated matrix cells. All 36 draft cell records passed the selected SABSA 5.0 schema check. [Final review findings](#eight-independently-verified-corrections)

An isolated mock recorded successful requests at sampled points before, during and after rotation, rejection of the revoked key, and two named synthetic administrative events. The exercise has no target monthly telemetry. Production availability, attribution and rollback behavior therefore remain unverified. [Observed lab results](interaction.md#observe-a-local-rotation)

## Eight independently verified corrections

| Finding | Verified correction |
| --- | --- |
| F-0001 | Recorded the owner's selection of two concurrent credentials with controlled expiration. |
| F-0002 | Recorded the owner-confirmed R7 calculation, UTC reporting period, retry handling and missing-data rule. |
| F-0006 | Separated the current AWS continuity baseline from proposed R7 instrumentation and linked them through the roadmap. |
| F-0007 | Distinguished source-provenance counts from unresolved issues and indexed those issues in the generated architecture. |
| F-0008 | Corrected work-item identifiers and trace references. All 18 repaired records passed schema validation and all 106 trace targets resolved. |
| F-0010 | Recorded the actual status of each deliverable. Available registers have exact locators and outstanding products are marked planned. |
| F-0011 | Added three sourced, captioned diagrams to the architecture and verified the embedded DOCX images. |
| F-0012 | Defined explicit trust assurance requirements, owners, tests and failure or revocation conditions. |

## Five open questions

| Finding | Question for closure |
| --- | --- |
| F-0003 | Who will perform each evidence task, with what access and individual coverage? The CTO is accountable and the CISO is the deputy. |
| F-0004 | What target-environment evidence will demonstrate that the controls operate as designed, including a complete month of eligible operations for R7? |
| F-0005 | When do the draft policies take effect, and when must they be reviewed? |
| F-0009 | What evidence and deliverables will close the remaining substantive SABSA 5.0 gaps across the 36 schema-valid draft cell records? |
| F-0013 | Can the exact DOCX pass native page review with a populated dynamic table of contents? |

## Conditions for approval

Keep the architecture in draft while the operating team qualifies evidence access and individual coverage, collects target-environment evidence, confirms policy effective and review dates, and closes the remaining substantive SABSA 5.0 gaps. DOCX publication also requires a native page review and a populated table of contents. The final snapshot has no recorded owner approval or release clearance. [Approval and open findings](#five-open-questions)
