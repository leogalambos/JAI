# Component architecture

**Architecture draft 0.2.0 · Owner approval pending**

## 8. Component layer — Tradesman's view

This layer describes the products, standards, identities and protocols that make up the mechanisms.

### What — Assets

**What detailed data structures and formats are used?**

Proposed component data includes operation ID, partner ID, credential generation reference, state version and RFC3339 timestamps. Secret values never belong in logs. Concrete schema versions, payload classification and retention settings remain to be selected.
Draft synthesis over typed elements. Unresolved project decisions remain owned gaps; no approval or operating-effectiveness claim is made.

_Basis: inferred · Source: Requirements, Business brief, Platform baseline, Initial owner decisions, Rollback trigger decision, Telemetry availability response_

### Why — Motivation

**Why: which security standards apply to the components?**

ST-001–004 translate requirements into project rules; they are proposed standards. Provider documentation is qualification input rather than proof that product features meet this project. No external certification or framework conformance is asserted.
Draft synthesis over typed elements. Unresolved project decisions remain owned gaps; no approval or operating-effectiveness claim is made.

_Basis: inferred · Source: Requirements, Business brief, Platform baseline, Initial owner decisions, Rollback trigger decision, Telemetry availability response_

| ID | Element | Description | Basis |
| --- | --- | --- | --- |
| ST-001 | Named privileged accountability implementation rule | Deny privileged configuration changes without an authenticated named person and scoped authority; automation records the initiating person separately from its runtime role. | inferred |
| ST-002 | Financial-service API continuity implementation rule | Report eligible financial-service operations and service-request exclusions separately; do not silently drop failed, timed-out or unobserved cohorts. | inferred |
| ST-003 | Continuous credential renewal implementation rule | Allow exactly the authorised overlap; a new-infrastructure defect triggers consideration of rollback. Only CTO authorises rollback with CISO consent. Never restore an expired or revoked credential automatically. | inferred |
| ST-004 | Business-traceable security architecture implementation rule | Keep sourced claims, assumptions, design intent, implementation and observed evidence distinct; do not claim approval from a document status. | inferred |

### How — Process

**How: which security products and tools are used?**

SC-001–004 allocate federation/audit, eligible-outcome instrumentation, credential workflow and library tooling. SC-005 records the supplied manual/shared baseline. Exact versions, managed-service limits and deployment evidence remain pending.
Draft synthesis over typed elements. Unresolved project decisions remain owned gaps; no approval or operating-effectiveness claim is made.

_Basis: inferred · Source: Requirements, Business brief, Platform baseline, Initial owner decisions, Rollback trigger decision, Telemetry availability response_

| ID | Element | Description | Basis |
| --- | --- | --- | --- |
| SC-001 | Named privileged accountability components | Proposed AWS federation and IAM roles, CloudTrail and controlled configuration-change handler; versions and implementation pending | inferred |
| SC-002 | Financial-service API continuity components | Target eligible-operation classification, correlation and completeness checks over the existing AWS platform separately modelled as SC-006 | inferred |
| SC-003 | Continuous credential renewal components | Proposed managed secret store, KMS-protected credential state and Lambda validation workflow; product/configuration qualification pending | inferred |
| SC-004 | Business-traceable security architecture components | Installed SABSA library tooling and Markdown/JSON source records; selected authoring standard 5.0 | inferred |
| SC-005 | Current manual keys and shared administration | Manually issued static partner API keys; one shared administrator account used by three engineers | stated |
| SC-006 | Current R7 AWS component baseline | Existing API Gateway, Lambda, DynamoDB, KMS and CloudWatch; exact versions/configuration not supplied | stated |

### Who — People

**Who: which identities, functions and access rights are configured?**

Configure separate named human roles and runtime roles; constrain partner credential to its partner and permitted operations. Deny shared administration, wrong-partner generation use and unauthorised audit erasure. Exact identity configuration awaits implementation.
Draft synthesis over typed elements. Unresolved project decisions remain owned gaps; no approval or operating-effectiveness claim is made.

_Basis: inferred · Source: Requirements, Business brief, Platform baseline, Initial owner decisions, Rollback trigger decision, Telemetry availability response_

### Where — Location

**Where: which nodes, addresses, ports and protocols are involved?**

API Gateway/Lambda/DynamoDB/KMS/CloudWatch are known products; exact node addresses and protocol configurations are unavailable. Release qualification must verify authentication channel, TLS setup and actual permitted crossings against IF/TR definitions.
Draft synthesis over typed elements. Unresolved project decisions remain owned gaps; no approval or operating-effectiveness claim is made.

_Basis: inferred · Source: Requirements, Business brief, Platform baseline, Initial owner decisions, Rollback trigger decision, Telemetry availability response_

### When — Time

**When: what is the timing and sequencing of each security step?**

Acceptance tests use controlled clocks for issue/90-day expiry and three-day overlap boundaries. Test repeated activation, concurrent revocation, unknown outcomes, late acknowledgements, expired-key rollback denial and zero downtime. Product-specific consistency/timing is unqualified until configuration is fixed.
Draft synthesis over typed elements. Unresolved project decisions remain owned gaps; no approval or operating-effectiveness claim is made.

_Basis: inferred · Source: Requirements, Business brief, Platform baseline, Initial owner decisions, Rollback trigger decision, Telemetry availability response_

[Product contents](product.md) · [Previous chapter](physical.md) · [Next chapter](service-management.md)
