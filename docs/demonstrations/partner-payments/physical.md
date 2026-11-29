# Physical architecture

**Architecture draft 0.2.0 · Owner approval pending**

## 7. Physical layer — Builder's view

This layer describes the mechanisms, rules, infrastructure and data structures that implement the design.

### What — Assets

**What data structures and stores hold the information?**

Existing DynamoDB and KMS support payment token handling; proposed separate credential lifecycle metadata stores generation, issue/expiry, acknowledgement and revocation without raw secrets in audit records. Schema/configuration are release design gaps.
Draft synthesis over typed elements. Unresolved project decisions remain owned gaps; no approval or operating-effectiveness claim is made.

_Basis: inferred · Source: Requirements, Business brief, Platform baseline, Initial owner decisions, Rollback trigger decision, Telemetry availability response_

### Why — Motivation

**Why: which security rules, practices and procedures apply?**

SM-001–004 realise the policies using authorisation, correlation, lifecycle state and versioned trace management. State uncertainty, missing telemetry and authorisation failure block claims/unsafe advancement rather than being treated as success.
Draft synthesis over typed elements. Unresolved project decisions remain owned gaps; no approval or operating-effectiveness claim is made.

_Basis: inferred · Source: Requirements, Business brief, Platform baseline, Initial owner decisions, Rollback trigger decision, Telemetry availability response_

### How — Process

**How: which security mechanisms implement the services?**

SM-003 proposes prepare/issue, activate new generation, observe partner proof, revoke old generation and independently test rejection. A new-infrastructure defect freezes advancement; CTO may authorise a safe return only with CISO consent and within remaining credential validity.
Draft synthesis over typed elements. Unresolved project decisions remain owned gaps; no approval or operating-effectiveness claim is made.

_Basis: inferred · Source: Requirements, Business brief, Platform baseline, Initial owner decisions, Rollback trigger decision, Telemetry availability response_

| ID | Element | Description | Basis |
| --- | --- | --- | --- |
| SM-001 | Named privileged accountability physical realisation | Federate individual staff identities from Google Workspace to scoped AWS roles; enforce privileged changes through a controlled route that records actor, decision, target, before/after reference and correlation ID. Deny shared human sessions. | inferred |
| SM-002 | Financial-service API continuity physical realisation | Instrument API Gateway and Lambda outcome correlation to CloudWatch; reconcile financial-operation records with ingress, dependency failures and externally detected failures. Missing coverage prevents a success conclusion. | inferred |
| SM-003 | Continuous credential renewal physical realisation | Proposed dual-generation credential validation with per-partner state, idempotent activation, explicit expiry and compare-and-set revocation; issue replacement sufficiently early to complete a three-day overlap before the old key reaches 90 days. Keep secret values outside logs. | inferred |
| SM-004 | Business-traceable security architecture physical realisation | Maintain one typed SABSA library, generated specialised views, exact source versions and independently reviewed change baselines; human approval remains separate. | inferred |
| SM-005 | Current manual key issuance and shared administrator | Static API keys are issued manually and three engineers share one administrator account. | stated |
| SM-006 | Current AWS payment platform | API Gateway and Lambda backed by DynamoDB; KMS encrypts card tokens and CloudWatch receives logs. No eligible-month coverage is established. | stated |

### Who — People

**Who: which users, applications and interfaces interact with the system?**

Staff federation to scoped AWS roles and separate runtime roles is proposed. CTO is the exclusive escalation owner; ordinary engineer execution does not acquire binding decision authority. Shared-channel alerting is current, individual on-call assignment is pending.
Draft synthesis over typed elements. Unresolved project decisions remain owned gaps; no approval or operating-effectiveness claim is made.

_Basis: inferred · Source: Requirements, Business brief, Platform baseline, Initial owner decisions, Rollback trigger decision, Telemetry availability response_

### Where — Location

**Where: which platforms and network infrastructure carry the system?**

The supplied physical estate is API Gateway, Lambda, DynamoDB, KMS and CloudWatch in AWS in an EU region. Exact accounts, zones, addresses, network paths and configurations are not supplied; proposed boundaries are not deployed topology proof.
Draft synthesis over typed elements. Unresolved project decisions remain owned gaps; no approval or operating-effectiveness claim is made.

_Basis: inferred · Source: Requirements, Business brief, Platform baseline, Initial owner decisions, Rollback trigger decision, Telemetry availability response_

### When — Time

**When: in what order and at what times do the controls execute?**

RM-001 precedes RM-002: settle measurement/identity prerequisites, qualify workflow, pilot and then stage partners within the agreed one-month migration. Each partner overlap is at most three days and bounded by original credential age. Q2 2027 dates and capacity remain uncommitted.
Draft synthesis over typed elements. Unresolved project decisions remain owned gaps; no approval or operating-effectiveness claim is made.

_Basis: inferred · Source: Requirements, Business brief, Platform baseline, Initial owner decisions, Rollback trigger decision, Telemetry availability response_

[Product contents](product.md) · [Previous chapter](logical.md) · [Next chapter](component.md)
