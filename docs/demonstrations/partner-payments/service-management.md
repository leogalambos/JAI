# Service management architecture

**Architecture draft 0.2.0 · Owner approval pending**

## 9. Service Management layer — Service manager's view

This layer describes how security is operated, measured, supported and kept current.

### What — Assets

**What assures operational continuity of security?**

ME-001–004 and SO-001–004 specify collection and response; they provide design intent, not successful observations. No R7 EV or actual target-month observation is written because owner v4 confirms telemetry is unavailable.
Draft synthesis over typed elements. Unresolved project decisions remain owned gaps; no approval or operating-effectiveness claim is made.

_Basis: inferred · Source: Requirements, Business brief, Platform baseline, Initial owner decisions, Rollback trigger decision, Telemetry availability response_

### Why — Motivation

**Why: how is operational security risk managed?**

Missing or contradictory evidence yields inability to conclude, not a pass. Breaches are preserved and sent exclusively to CTO; binding response requires CISO consent. No EX record is manufactured to waive risk.
Draft synthesis over typed elements. Unresolved project decisions remain owned gaps; no approval or operating-effectiveness claim is made.

_Basis: inferred · Source: Requirements, Business brief, Platform baseline, Initial owner decisions, Rollback trigger decision, Telemetry availability response_

### How — Process

**How are security services managed and supported?**

Platform engineers execute procedures and reconciliation; CTO alone handles escalation. ME/SO contracts state threshold actions. RM-001–003 sequence capability, migration and observation. Actual runbook execution is not asserted.
Draft synthesis over typed elements. Unresolved project decisions remain owned gaps; no approval or operating-effectiveness claim is made.

_Basis: inferred · Source: Requirements, Business brief, Platform baseline, Initial owner decisions, Rollback trigger decision, Telemetry availability response_

| ID | Element | Description | Basis |
| --- | --- | --- | --- |
| ME-001 | Named privileged accountability measure | 100 * attributable privileged actions / all privileged actions | inferred |
| ME-002 | Financial-service API continuity measure | 100 * successful eligible operations / all eligible operations in the month | inferred |
| ME-003 | Continuous credential renewal measure | Maximum credential age in days; rotation-attributable failed financial-service operations; overlap duration | inferred |
| ME-004 | Business-traceable security architecture measure | 100 * scoped requirements with complete typed design and measurement paths / 4 | inferred |
| ME-005 | Partner enablement outcome | Partner revenue ratio in 2027 versus owner-approved baseline; elapsed partner migration duration | inferred |
| SO-001 | Named privileged accountability operating procedure | 100 * attributable privileged actions / all privileged actions | inferred |
| SO-002 | Financial-service API continuity operating procedure | 100 * successful eligible operations / all eligible operations in the month | inferred |
| SO-003 | Continuous credential renewal operating procedure | Maximum credential age in days; rotation-attributable failed financial-service operations; overlap duration | inferred |
| SO-004 | Business-traceable security architecture operating procedure | 100 * scoped requirements with complete typed design and measurement paths / 4 | inferred |

### Who — People

**Who is managed and supported, and how?**

CTO decision rights are stated (v2); owner v7 assigns evidence collection/review to CTO with CISO deputy; individual schedules, access and contact implementation remain open. A three-person team and shared alert channel do not establish independent assurance.
Draft synthesis over typed elements. Unresolved project decisions remain owned gaps; no approval or operating-effectiveness claim is made.

_Basis: inferred · Source: Requirements, Business brief, Platform baseline, Initial owner decisions, Rollback trigger decision, Telemetry availability response, Credential option decision, Availability measurement decision, Evidence responsibility decision_

### Where — Location

**Where: how are sites, networks and platforms kept secure in operation?**

Operational verification must compare actual configuration, credential acceptance and audit coverage to DM/TR/IF boundaries. Supplier/outage, regional dependencies and shared validator blast radius need qualification before release; there is no drift evidence yet.
Draft synthesis over typed elements. Unresolved project decisions remain owned gaps; no approval or operating-effectiveness claim is made.

_Basis: inferred · Source: Requirements, Business brief, Platform baseline, Initial owner decisions, Rollback trigger decision, Telemetry availability response_

### When — Time

**When: what is the security operations schedule?**

Calculate the owner-confirmed R7 monthly ratio only with complete eligible population/coverage, retain exclusions, numerator/denominator and calendar version. Zero denominator or missing coverage means no conclusion. Rotation measures run per generation and daily age checks. RM-003 schedules the first complete target month after deployment.
Draft synthesis over typed elements. Unresolved project decisions remain owned gaps; no approval or operating-effectiveness claim is made.

_Basis: inferred · Source: Requirements, Business brief, Platform baseline, Initial owner decisions, Rollback trigger decision, Telemetry availability response, Credential option decision, Availability measurement decision, Evidence responsibility decision_

| ID | Element | Description | Basis |
| --- | --- | --- | --- |
| RM-001 | Establish accountable administration and measurement | Named privileged access, reconciled audit and agreed R7 measurement contract before release | inferred |
| RM-002 | Migrate partners within one month | Partners migrate in an owner-authorised one-month period using no more than three days overlap per credential | inferred |
| RM-003 | Demonstrate target operating effectiveness | Complete target-month availability and credential/control evidence collected and independently assessed | inferred |

[Product contents](product.md) · [Previous chapter](component.md) · [Next chapter](assurance.md)
