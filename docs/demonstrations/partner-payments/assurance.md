# Traceability, matrix and open issues

**Architecture draft 0.2.0 · Owner approval pending**

## 10. Business attribute profile {#business-attribute-profile}

| ID | Attribute | Definition | Metric | Measurement | Target | Owner | Drivers |
| --- | --- | --- | --- | --- | --- | --- | --- |
| BA-001 | Named privileged accountability | Each attempted and completed privileged partner-configuration change preserves the initiating named person through authorisation, execution and audit. | 100 * attributable privileged actions / all privileged actions | Reconcile configuration mutations, denied requests and attributable audit events daily; investigate unmatched records. | 100% attributable privileged actions; zero shared human administration | CTO (proposed attribute owner) | BD-001 |
| BA-002 | Financial-service API continuity | Availability concerns operations performing a financial service, excluding service requests as the exercise owner specifies; it is not the availability of every HTTP route. | 100 * successful eligible operations / all eligible operations in the month | Owner v6: count each financial operation once by ID; combine retries by operation ID; successful completions divided by all eligible operations in a UTC calendar month; incomplete operations including timeouts are failures; suppress the result when data are missing. Exclude service requests per v2. | >=99.9% per month for the agreed eligible population | CTO (proposed attribute owner) | BD-002 |
| BA-003 | Continuous credential renewal | Each credential is revoked no later than 90 days after issue; replacement is activated and proven before the old credential is revoked, within the authorised three-day overlap. | Maximum credential age in days; rotation-attributable failed financial-service operations; overlap duration | Reconcile issue, activation, partner verification and revocation timestamps per partner and credential generation; test stale credentials after revocation; correlate failures during every rotation. | Age <=90 days; overlap <=3 days; zero rotation-attributable downtime | CTO (proposed attribute owner) | BD-003 |
| BA-004 | Business-traceable security architecture | R4, R7, R9 and R12 have stable typed paths from business driver to attribute, objective, service, mechanism, component and measure; observations remain separate. | 100 * scoped requirements with complete typed design and measurement paths / 4 | Inspect generated realisation and assurance views and require independent semantic review after any relevant source or architecture change. | 4 of 4 requirements traced; zero unresolved broken design links | CTO (proposed attribute owner) | BD-004 |
| BA-005 | Partner enablement | Security assurance enables eligible partners to contract and migrate. | Partner revenue in 2027 / baseline partner revenue; partner migration elapsed time | Business finance comparison and partner migration acceptance register; baseline revenue not supplied | Revenue ratio 2; partner migration one month | Head of Partnerships (proposed) | BD-005 |

## 11. Traceability — from component to business driver {#component-to-driver-trace}

| Component | Mechanism | Service | Control objective | Attribute | Driver |
| --- | --- | --- | --- | --- | --- |
| SC-001 | SM-001 | SS-001 | CO-001 | BA-001 | BD-001 |
| SC-002 | SM-002 | SS-002 | CO-002 | BA-002 | BD-002 |
| SC-003 | SM-003 | SS-003 | CO-003 | BA-003 | BD-003 |
| SC-004 | SM-004 | SS-004 | CO-004 | BA-004 | BD-004 |
| SC-004 | SM-004 | SS-004 | CO-005 | BA-005 | BD-005 |
| SC-004 | SM-004 | SS-004 | CO-005 | BA-004 | BD-004 |
| SC-005 | SM-005 | SS-005 | CO-001 | BA-001 | BD-001 |
| SC-005 | SM-005 | SS-005 | CO-003 | BA-003 | BD-003 |
| SC-006 | SM-006 | SS-006 | CO-002 | BA-002 | BD-002 |

## 12. The SABSA matrix at a glance

✓ answered · n/a not applicable · · open — the number is how many elements sit in the cell.

| Layer | What | Why | How | Who | Where | When |
| --- | --- | --- | --- | --- | --- | --- |
| Contextual | ✓ 5 | ✓ 5 | ✓ | ✓ | ✓ | ✓ |
| Conceptual | ✓ 5 | ✓ 6 | ✓ 1 | ✓ 2 | ✓ 3 | ✓ |
| Logical | ✓ 2 | ✓ 4 | ✓ 6 | ✓ 4 | ✓ | ✓ |
| Physical | ✓ | ✓ | ✓ 6 | ✓ | ✓ | ✓ |
| Component | ✓ | ✓ 4 | ✓ 6 | ✓ | ✓ | ✓ |
| Service Management | ✓ | ✓ | ✓ 9 | ✓ | ✓ | ✓ 3 |

## 13. Open assumptions, decisions and evidence gaps {#open-issues-and-evidence}

239 authored open gap records are indexed across 36 actual cell envelopes. These are field, dependency, product and implementation records, not 239 independent owner decisions. They remain open and unaccepted by the author. The architecture team recorded the owner, impact, blocking gates and next action for each gap. Counts describe authored content, not a claim of independent verification.

Owner decisions v5–v7 resolve credential option selection, the exact R7 method and CTO/CISO evidence responsibility. They do not resolve missing configurations, policy effective/review dates, individual duty implementation, classification/retention, risk appetite, exact rollout dates or actual operating evidence.

| Cell / actual record | Open authored gap records | Record type |
| --- | ---: | --- |
| L1.1 / L1.1 draft | 4 | Draft cell gap register |
| L1.2 / L1.2 draft | 4 | Draft cell gap register |
| L1.3 / L1.3 draft | 5 | Draft cell gap register |
| L1.4 / L1.4 draft | 6 | Draft cell gap register |
| L1.5 / L1.5 draft | 5 | Draft cell gap register |
| L1.6 / L1.6 draft | 5 | Draft cell gap register |
| L2.1 / L2.1 draft | 5 | Draft cell gap register |
| L2.2 / L2.2 draft | 4 | Draft cell gap register |
| L2.3 / L2.3 draft | 7 | Draft cell gap register |
| L2.4 / L2.4 draft | 4 | Draft cell gap register |
| L2.5 / L2.5 draft | 5 | Draft cell gap register |
| L2.6 / L2.6 draft | 5 | Draft cell gap register |
| L3.1 / L3.1 draft | 8 | Draft cell gap register |
| L3.2 / L3.2 draft | 7 | Draft cell gap register |
| L3.3 / L3.3 draft | 10 | Draft cell gap register |
| L3.4 / L3.4 draft | 7 | Draft cell gap register |
| L3.5 / L3.5 draft | 7 | Draft cell gap register |
| L3.6 / L3.6 draft | 4 | Draft cell gap register |
| L4.1 / L4.1 draft | 8 | Draft cell gap register |
| L4.2 / L4.2 draft | 8 | Draft cell gap register |
| L4.3 / L4.3 draft | 9 | Draft cell gap register |
| L4.4 / L4.4 draft | 8 | Draft cell gap register |
| L4.5 / L4.5 draft | 7 | Draft cell gap register |
| L4.6 / L4.6 draft | 4 | Draft cell gap register |
| L5.1 / L5.1 draft | 9 | Draft cell gap register |
| L5.2 / L5.2 draft | 7 | Draft cell gap register |
| L5.3 / L5.3 draft | 8 | Draft cell gap register |
| L5.4 / L5.4 draft | 10 | Draft cell gap register |
| L5.5 / L5.5 draft | 8 | Draft cell gap register |
| L5.6 / L5.6 draft | 5 | Draft cell gap register |
| L6.1 / L6.1 draft | 8 | Draft cell gap register |
| L6.2 / L6.2 draft | 7 | Draft cell gap register |
| L6.3 / L6.3 draft | 7 | Draft cell gap register |
| L6.4 / L6.4 draft | 9 | Draft cell gap register |
| L6.5 / L6.5 draft | 8 | Draft cell gap register |
| L6.6 / L6.6 draft | 7 | Draft cell gap register |

Every actual target R7 observation remains unwritten because target telemetry is unavailable. New cells are supported partial draft records; creation of a cell envelope is not complete selected-standard deliverable coverage. No authorised non-applicability disposition, accepted residual risk or gate waiver is invented.


### Additional provenance questions

No additional basis=assumed questions are emitted by the legacy provenance selector. The open gap records above remain; this sentence is not a no-gaps conclusion.

[Product contents](product.md) · [Previous chapter](service-management.md) · [Next chapter](registers.md)
