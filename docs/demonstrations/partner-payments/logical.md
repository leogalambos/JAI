# Logical architecture

**Architecture draft 0.2.0 · Owner approval pending**

## 6. Logical layer — Designer's view

This layer describes the security services, policies, information and entities that deliver the concept.

### What — Assets

**What information needs protecting, and how is it classified?**

IF-001 financial operations and IF-002 configuration changes identify protected information and correlation. Raw credentials are excluded from logs. Classification, detailed payload inventory and retention policy need owner confirmation.
Draft synthesis over typed elements. Unresolved project decisions remain owned gaps; no approval or operating-effectiveness claim is made.

_Basis: inferred · Source: Requirements, Business brief, Platform baseline, Initial owner decisions, Rollback trigger decision, Telemetry availability response_

| ID | Element | Description | Basis |
| --- | --- | --- | --- |
| IF-001 | Partner financial-service request | Partner identity claim, credential reference and financial-operation payload | inferred |
| IF-002 | Privileged configuration change | Named actor, intended partner configuration, authority decision and audit correlation | inferred |

### Why — Motivation

**Why: which security policies govern the information and services?**

PL-001–004 propose accountability, honest measurement, bounded rotation and traceability rules. CTO escalation and CISO-consent authority are preserved. Proposed policy is distinct from adopted policy.
Draft synthesis over typed elements. Unresolved project decisions remain owned gaps; no approval or operating-effectiveness claim is made.

_Basis: inferred · Source: Requirements, Business brief, Platform baseline, Initial owner decisions, Rollback trigger decision, Telemetry availability response_

| ID | Element | Description | Basis |
| --- | --- | --- | --- |
| PL-001 | Named privileged accountability policy | Deny privileged configuration changes without an authenticated named person and scoped authority; automation records the initiating person separately from its runtime role. | inferred |
| PL-002 | Financial-service API continuity policy | Report eligible financial-service operations and service-request exclusions separately; do not silently drop failed, timed-out or unobserved cohorts. | inferred |
| PL-003 | Continuous credential renewal policy | Allow exactly the authorised overlap; a new-infrastructure defect triggers consideration of rollback. Only CTO authorises rollback with CISO consent. Never restore an expired or revoked credential automatically. | inferred |
| PL-004 | Business-traceable security architecture policy | Keep sourced claims, assumptions, design intent, implementation and observed evidence distinct; do not claim approval from a document status. | inferred |

### How — Process

**How: which logical security services deliver the objectives?**

SS-001–004 deliver named change control, outcome measurement, credential lifecycle and architecture evidence. AD-001 records alternatives; owner v5 selects concurrent old/replacement credentials; this is design selection, not snapshot approval.
Draft synthesis over typed elements. Unresolved project decisions remain owned gaps; no approval or operating-effectiveness claim is made.

_Basis: inferred · Source: Requirements, Business brief, Platform baseline, Initial owner decisions, Rollback trigger decision, Telemetry availability response, Credential option decision, Availability measurement decision, Evidence responsibility decision_

| ID | Element | Description | Basis |
| --- | --- | --- | --- |
| SS-001 | Named privileged change authorisation and immutable audit correlation | Each attempted and completed privileged partner-configuration change preserves the initiating named person through authorisation, execution and audit. | inferred |
| SS-002 | Financial-service outcome measurement and continuity management | Availability concerns operations performing a financial service, excluding service requests as the exercise owner specifies; it is not the availability of every HTTP route. | inferred |
| SS-003 | Versioned partner credential lifecycle and controlled rollback | Each credential is revoked no later than 90 days after issue; replacement is activated and proven before the old credential is revoked, within the authorised three-day overlap. | inferred |
| SS-004 | Versioned architecture trace and evidence management | R4, R7, R9 and R12 have stable typed paths from business driver to attribute, objective, service, mechanism, component and measure; observations remain separate. | inferred |
| SS-005 | Current partner key and shared administration service | Current manual static-key issuance and shared human administrator access; gaps against R4 and R9 remain unresolved. | stated |
| SS-006 | Current financial-service platform | Current partner API payment processing on supplied AWS estate; target measurement method and instrumentation are separate. | stated |

### Who — People

**Who: which entities, roles and privilege profiles exist?**

ET-001 partner clients, ET-002 named engineers and ET-003 runtime distinguish subjects. PV-001 permits scoped configuration work without audit erasure; initiating human and runtime identity must both survive attribution.
Draft synthesis over typed elements. Unresolved project decisions remain owned gaps; no approval or operating-effectiveness claim is made.

_Basis: inferred · Source: Requirements, Business brief, Platform baseline, Initial owner decisions, Rollback trigger decision, Telemetry availability response_

| ID | Element | Description | Basis |
| --- | --- | --- | --- |
| ET-001 | Partner service clients |  | inferred |
| ET-002 | Named platform administrators |  | inferred |
| ET-003 | Payment API runtime |  | inferred |
| PV-001 | Scoped configuration administrator |  | inferred |

### Where — Location

**Where: how are the security domains defined and associated with each other?**

IF-001 crosses partner-to-payment; IF-002 crosses administration-to-payment. TR-001 and TR-002 constrain them. No partner-to-administration crossing is permitted in the proposed design.
Draft synthesis over typed elements. Unresolved project decisions remain owned gaps; no approval or operating-effectiveness claim is made.

_Basis: inferred · Source: Requirements, Business brief, Platform baseline, Initial owner decisions, Rollback trigger decision, Telemetry availability response_

### When — Time

**When: what is the security processing cycle?**

Rotation contract: pending -> issued -> dual-valid -> new-confirmed -> old-revoked, or defect -> frozen -> CTO decision with CISO consent. Three-day overlap starts on dual acceptance; issue replacements early enough to revoke old credentials by age 90 days. Commands are idempotent and generation-bound; unknown outcomes are reconciled before advancement.
Draft synthesis over typed elements. Unresolved project decisions remain owned gaps; no approval or operating-effectiveness claim is made.

_Basis: inferred · Source: Requirements, Business brief, Platform baseline, Initial owner decisions, Rollback trigger decision, Telemetry availability response_

[Product contents](product.md) · [Previous chapter](conceptual.md) · [Next chapter](physical.md)
