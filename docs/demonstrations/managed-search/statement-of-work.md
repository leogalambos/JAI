# Statement of work — ACME managed multilingual search

**Fictional procurement exercise | Conditional draft**

## Deliverables and ownership

| Gate | Supplier deliverable | Customer contribution | Decision owner |
| --- | --- | --- | --- |
| Discovery baseline | Source map, data access plan, eight-language inventory, load profile and acceptance plan | Nominate source and service owners, provide test identities and approve lawful data access | ACME product owner |
| Six-week pilot | Controlled ingestion and search demonstration, reconciliation, relevance and access-control evidence | Provide representative queries and judge sample results with relevant language reviewers | ACME product and security owners |
| Production readiness | Approved configuration, monitoring, recovery rehearsal, operational issues and wave plan | Validate change window, escalation contacts and operational dependencies | ACME service owner |
| Each rollout wave | Source migration evidence, reconciled counts and exclusions, rollback disposition and service-health status | Confirm user scope and sign off the source-specific acceptance evidence | ACME source and service owners |
| Full handover | Operating runbook, training, known issues, escalation roster and acceptance pack | Confirm operational readiness and select an agreed support tier | ACME service owner |
| Operating term and exit | Monthly service report, incident and change records, export and deletion plan | Review measures, agree transition responsibilities and accept transfer evidence | ACME service owner |

## Proposed acceptance protocol

These thresholds are proposed for validation at discovery. Approve denominators, test volumes, languages, quality judgements, observation windows and exception treatment in writing before using them as commitments.

| Measure | Proposed threshold and test | Evidence and owner |
| --- | --- | --- |
| Ingestion reconciliation | Every submitted item in the cutover batch is accounted for as indexed, excluded by agreed policy or quarantined with a disposition. Gate requires zero unexplained differences. | Counts by source, manifest of approved exceptions and reconciliation report. ACME source owner reviews. |
| Search relevance | Prepare at least ten representative queries per language. Proposed threshold is at least 80% of queries in each language returning an approved relevant item in the top five. | Freeze query set, expected labels and scoring instructions before running. ACME product owner and language reviewers adjudicate. |
| Source permissions | Zero unauthorised returns or excerpts in the agreed allow/deny and role change test matrix. | Execute using agreed representative identities and role transitions. ACME security owner reviews. |
| Index freshness | Proposed 95th-percentile source-to-search lag of at most 60 minutes in the agreed pilot load window. Record planned exclusions and data arrivals with timestamps. | Publish time and arrival traces, representative throughput and query mix. ACME service owner reviews. |
| Rollback and recovery | Rehearse restore to last accepted configuration, reconcile indexed records and demonstrate recovery inside the agreed wave window. | Record observations and elapsed time from the rehearsal. Delivery and service owners accept the runbook. |
| Managed availability | Proposed 99.5% search endpoint availability during agreed measurement hours per month. Agree eligible minutes, maintenance exclusions and reporting source before any service-level commitment. | Service monitoring reports and incident register. ACME service owner accepts the basis before handover. |

## Wave boundaries and commercial controls

Option A has one post-pilot production cutover for catalogue, manuals and support. Option B releases catalogue first, followed by manuals and support together. Option C releases the three sources in that order over separate cutovers. At each gate, unresolved discrepancies are recorded with an owner, materiality and recovery action. A critical access-control or recovery failure holds rollout pending correction and a repeated demonstration. The service owner confirms the precise version, accepted scope and handover disposition before RTB begins.

The [proposal](proposal.md) ties the three CTB invoices to acceptance of the discovery baseline, the six-week pilot and full production handover. RTB billing starts at full handover. The proposed payment term is 30 days from invoice, subject to contract. The supplier Bid Sponsor decides which option to advance to commercial assurance. ACME Procurement makes any later buying choice and the ACME Service Owner selects the support tier.

Scope and price assume the stated connectors, document envelope, eight languages and mutually agreed load and hours. Agree data retention, region, operational access and any applicable third-party contract before production. Changes require a documented impact assessment, updated acceptance and pricing schedules, and approval by the accountable parties. Exit includes an agreed export of in-scope search configuration and relevant operating data, credential revocation and evidence of deletion or retained data disposition. Agree transfer volumes, commercial terms and any additional exit assistance before commitment.

## RFP response matrix

| Brief requirement | Response and evidence | Disposition |
| --- | --- | --- |
| Fixed-price proposal | Proposal price matrix with one-time CTB and twelve-month RTB for each option, with proposed acceptance-linked CTB payment milestones | Conditional on confirmed scope and contract |
| Catalogue integration and three sources | REST catalogue, file manuals and CSV support ingestion with source-specific reconciliation | Connector permissions and versions to confirm |
| Eight search languages | Approved inventory and per-language pilot relevance protocol | Exact languages and query population to confirm |
| Time-boxed pilot | Six weeks with explicit discovery and continuation gates | ACME to nominate reviewers and agree protocol |
| Delivery and phased acceptance | Wave plan, dependency gates, rollback and production handover | ACME to select rollout and reserve change windows |
| Managed service levels and support | S1 and S2 priced separately, monthly reporting and service measurement protocol | Coverage and final service levels open |
| Operations and exit | Receiving checklist, operating reports, transition and deletion or retention evidence | Scope and charge treatment to finalise |
