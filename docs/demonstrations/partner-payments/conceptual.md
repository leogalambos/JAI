# Conceptual architecture

**Architecture draft 0.2.0 · Owner approval pending**

## 5. Conceptual layer — Architect's view

This layer describes what security must achieve, expressed as attributes, objectives, strategies and domains.

### What — Assets

**What does 'secure' mean for this business — its attribute profile?**

BA-001–005 define named accountability, financial-service continuity, renewal without downtime, traceability and partner enablement. R7 is >=99.9% monthly; request-based distinct-operation formula and UTC calendar are confirmed by owner v6.
Draft synthesis over typed elements. Unresolved project decisions remain owned gaps; no approval or operating-effectiveness claim is made.

_Basis: inferred · Source: Requirements, Business brief, Platform baseline, Initial owner decisions, Rollback trigger decision, Telemetry availability response, Credential option decision, Availability measurement decision, Evidence responsibility decision_

| ID | Element | Description | Basis |
| --- | --- | --- | --- |
| BA-001 | Named privileged accountability | Each attempted and completed privileged partner-configuration change preserves the initiating named person through authorisation, execution and audit. | inferred |
| BA-002 | Financial-service API continuity | Availability concerns operations performing a financial service, excluding service requests as the exercise owner specifies; it is not the availability of every HTTP route. | inferred |
| BA-003 | Continuous credential renewal | Each credential is revoked no later than 90 days after issue; replacement is activated and proven before the old credential is revoked, within the authorised three-day overlap. | inferred |
| BA-004 | Business-traceable security architecture | R4, R7, R9 and R12 have stable typed paths from business driver to attribute, objective, service, mechanism, component and measure; observations remain separate. | inferred |
| BA-005 | Partner enablement | Security assurance enables eligible partners to contract and migrate. | inferred |

### Why — Motivation

**Why: which control objectives follow from the risks and attributes?**

CO-001–005 connect business attributes to threats/opportunity. Objectives do not assert that the current estate meets them. No exception or residual-risk acceptance has been fabricated.
Draft synthesis over typed elements. Unresolved project decisions remain owned gaps; no approval or operating-effectiveness claim is made.

_Basis: inferred · Source: Requirements, Business brief, Platform baseline, Initial owner decisions, Rollback trigger decision, Telemetry availability response_

| ID | Element | Description | Basis |
| --- | --- | --- | --- |
| AD-001 | Credential evolution options | The designated exercise owner selected option B (concurrent old and replacement credentials with controlled expiration) in v5. This is a design selection only. | inferred |
| CO-001 | Named privileged accountability objective | Attribute every privileged action on partner configuration to a named person. | inferred |
| CO-002 | Financial-service API continuity objective | Provide partner-facing financial-service API availability of at least 99.9% per month. | inferred |
| CO-003 | Continuous credential renewal objective | Rotate partner credentials at least every 90 days without downtime. | inferred |
| CO-004 | Business-traceable security architecture objective | Document security architecture and trace each scoped requirement to design and assurance. | inferred |
| CO-005 | Enable partnership assurance | Provide traceable assurance and migration evidence supporting partner onboarding. | inferred |

### How — Process

**How: which security strategies and architectural layering will meet the objectives?**

SG-001 proposes managed-service reuse with separated partner, administration and payment trust. AD-001 compares manual static keys, dual-generation credentials and short-lived protocols; owner v5 selects dual-generation option B.
Draft synthesis over typed elements. Unresolved project decisions remain owned gaps; no approval or operating-effectiveness claim is made.

_Basis: inferred · Source: Requirements, Business brief, Platform baseline, Initial owner decisions, Rollback trigger decision, Telemetry availability response, Credential option decision, Availability measurement decision, Evidence responsibility decision_

| ID | Element | Description | Basis |
| --- | --- | --- | --- |
| SG-001 | Managed services with explicit trust boundaries | Prefer managed services within the existing estate and isolate partner, administrative and payment processing authority. | inferred |

### Who — People

**Who: which entities are trusted, by whom, and on what basis?**

TR-001 admits partner financial operations conditionally; TR-002 admits named administrative changes with scoped authority. Partners receive no staff administration authority. Expired/revoked credentials remove trust; the trigger for rollback never grants authority.
Draft synthesis over typed elements. Unresolved project decisions remain owned gaps; no approval or operating-effectiveness claim is made.

_Basis: inferred · Source: Requirements, Business brief, Platform baseline, Initial owner decisions, Rollback trigger decision, Telemetry availability response_

| ID | Element | Description | Basis |
| --- | --- | --- | --- |
| TR-001 | Partner to payment API conditional trust | Accept authorised financial operations from the intended partner | inferred |
| TR-002 | Named administrator to payment configuration | Permit attributable, authorised configuration change | inferred |

### Where — Location

**Where: which security domains exist, and how do they relate?**

DM-001 partner, DM-002 payment and DM-003 named administration are conceptual boundaries. Directed TR links identify conditional reliance; actual endpoints remain later allocations.
Draft synthesis over typed elements. Unresolved project decisions remain owned gaps; no approval or operating-effectiveness claim is made.

_Basis: inferred · Source: Requirements, Business brief, Platform baseline, Initial owner decisions, Rollback trigger decision, Telemetry availability response_

| ID | Element | Description | Basis |
| --- | --- | --- | --- |
| DM-001 | External partner security domain |  | inferred |
| DM-002 | Payment service security domain |  | inferred |
| DM-003 | Named administration security domain |  | inferred |

### When — Time

**When: which security lifetimes, deadlines and time limits apply?**

Maximum credential age 90 days and overlap three days are simultaneous constraints. New-infrastructure defect triggers consideration of rollback (v3), requiring CTO authorisation and CISO consent (v2). No automatic restoration of expired keys is proposed.
Draft synthesis over typed elements. Unresolved project decisions remain owned gaps; no approval or operating-effectiveness claim is made.

_Basis: inferred · Source: Requirements, Business brief, Platform baseline, Initial owner decisions, Rollback trigger decision, Telemetry availability response_

[Product contents](product.md) · [Previous chapter](contextual.md) · [Next chapter](logical.md)
