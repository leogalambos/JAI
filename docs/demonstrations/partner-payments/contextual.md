# Contextual architecture

**Architecture draft 0.2.0 · Owner approval pending**

## 4. Contextual layer — Business view

This layer describes the business itself: what it does, why it needs security, and the constraints it works within.

### What — Assets

**Which business assets, goals and decisions does security protect or enable?**

Partner revenue growth, payment operations, routing decisions and contractual confidence are protected (BD-001–005). R4/R7/R9/R12 define the design boundary.
Draft synthesis over typed elements. Unresolved project decisions remain owned gaps; no approval or operating-effectiveness claim is made.

_Basis: inferred · Source: Requirements, Business brief, Platform baseline, Initial owner decisions, Rollback trigger decision, Telemetry availability response_

| ID | Element | Description | Basis |
| --- | --- | --- | --- |
| BD-001 | Named privileged accountability | Attribute every privileged action on partner configuration to a named person. | stated |
| BD-002 | Financial-service API continuity | Provide partner-facing financial-service API availability of at least 99.9% per month. | stated |
| BD-003 | Continuous credential renewal | Rotate partner credentials at least every 90 days without downtime. | stated |
| BD-004 | Business-traceable security architecture | Document security architecture and trace each scoped requirement to design and assurance. | stated |
| BD-005 | Trusted partner growth | Enable doubling partner revenue in 2027 through an EU partner payment API for around 40 PSPs. | stated |

### Why — Motivation

**Which business risks — threats and opportunities — matter, and why?**

Shared human administration, partner credential exposure, continuity failures and stale assurance are threat scenarios (RO-001–004). Traceable assurance is also a partnership opportunity (RO-005); no exposure or benefit figure is invented.
Draft synthesis over typed elements. Unresolved project decisions remain owned gaps; no approval or operating-effectiveness claim is made.

_Basis: inferred · Source: Requirements, Business brief, Platform baseline, Initial owner decisions, Rollback trigger decision, Telemetry availability response_

| ID | Element | Description | Basis |
| --- | --- | --- | --- |
| RO-001 | Named privileged accountability exposure | Shared administrator use prevents defensible attribution of routing changes. | inferred |
| RO-002 | Financial-service API continuity exposure | Gateway, function, data or credential dependencies interrupt partner financial-service operations. | inferred |
| RO-003 | Continuous credential renewal exposure | Static manually issued keys persist too long or rotation interrupts valid partner traffic. | inferred |
| RO-004 | Business-traceable security architecture exposure | Untraceable or stale architecture prevents credible contractual control assurance. | inferred |
| RO-005 | Contractable security enables partnership | Traceable control assurance can support signing partners and reduce repeated assurance effort. | inferred |

### How — Process

**Which business processes depend on security, and how?**

Partners perform financial-service operations; engineers manage routing and credentials. Service requests are outside the R7 count by owner v2. Business process detail beyond this intake remains a draft gap.
Draft synthesis over typed elements. Unresolved project decisions remain owned gaps; no approval or operating-effectiveness claim is made.

_Basis: inferred · Source: Requirements, Business brief, Platform baseline, Initial owner decisions, Rollback trigger decision, Telemetry availability response_

### Who — People

**Who is involved: the organisation, its governance, customers, partners and suppliers?**

Exercise owner holds business/risk scope. CTO alone handles escalation and may issue binding decisions with CISO consent (v2). Platform engineers execute; no SOC exists in supplied landscape. Owner v7 appoints CTO for evidence collection/review with CISO deputy coverage.
Draft synthesis over typed elements. Unresolved project decisions remain owned gaps; no approval or operating-effectiveness claim is made.

_Basis: inferred · Source: Requirements, Business brief, Platform baseline, Initial owner decisions, Rollback trigger decision, Telemetry availability response, Credential option decision, Availability measurement decision, Evidence responsibility decision_

### Where — Location

**Where does the business operate: locations, jurisdictions, markets?**

EU PSP partners and the stated AWS in an EU region estate define the known footprint. Partner estates, actual data routes and legal entity/obligation assessments remain unverified; no EU regulatory compliance claim follows.
Draft synthesis over typed elements. Unresolved project decisions remain owned gaps; no approval or operating-effectiveness claim is made.

_Basis: inferred · Source: Requirements, Business brief, Platform baseline, Initial owner decisions, Rollback trigger decision, Telemetry availability response_

### When — Time

**When: which business cycles, deadlines and time dependencies constrain security?**

Q2 2027 go-live is a target. Partner migration duration is one month (v2), not a scheduled commitment. R9 is at least every 90 days with three-day overlap; exact start dates and calendar interpretation require confirmation.
Draft synthesis over typed elements. Unresolved project decisions remain owned gaps; no approval or operating-effectiveness claim is made.

_Basis: inferred · Source: Requirements, Business brief, Platform baseline, Initial owner decisions, Rollback trigger decision, Telemetry availability response_

[Product contents](product.md) · [Previous chapter](architecture-overview.md) · [Next chapter](conceptual.md)
