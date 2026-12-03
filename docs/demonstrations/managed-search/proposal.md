# ACME managed multilingual search

**Fictional procurement exercise | Conditional proposal**

## Executive summary

We recommend **Option B, the standard staged rollout**, for commercial assurance. It gives ACME a catalogue-first release and a separate acceptance point before manuals and support content go live. That separation limits the scope of any first-wave rollback while bringing the largest source into use earlier than waiting for all three sources. We ask the supplier Bid Sponsor to advance the staged option to commercial assurance with both support tiers priced. ACME Procurement makes the subsequent buying choice. The ACME Service Owner selects the operating coverage and agrees service acceptance conditions.

The offer covers an initial 503,000 source documents across catalogue, manuals and support records, search in eight agreed languages, a common six-week pilot and twelve months of managed operations measured from full production handover. The delivery options differ in cutover sequence, staffing and elapsed time. Each priced version remains conditional on customer access, agreed acceptance thresholds and a viable support roster.

Option B reaches full handover in five planning months with 199 estimated person-days and 2.20 peak FTE. Its one-time charge is EUR 196,074.67. Including twelve months of operations, the evaluation price is EUR 254,314.75 with business-hours support or EUR 309,354.67 with extended-hours support. Prices exclude tax. The rollout option and support tier are separate decisions.

## Solution and scope

Approved source connectors read the catalogue over REST, the manuals through a file import and support records through CSV exchange. Ingestion validates schemas, removes duplicates and quarantines unreadable or unauthorised records. The index maintains source identifiers, language and access-control attributes. A search API serves authorised applications. Pipeline telemetry captures freshness, reconciliation and failed imports. Search-result permissions are enforced before content is returned, including excerpts.

ACME supplies nominated source owners, representative content, identity and access mappings, approved connectivity and reviewers for each language. The supplier supplies connector configuration, indexing, search and relevance setup, security and operations designs, test evidence, a service runbook and handover. Scope covers the three listed sources and eight languages agreed for the pilot. Source repair, new connectors, additional languages and expanded support are subject to change control. The parties will agree deployment region, retention, data protection terms, named support hours, service levels and incident handling before commitment.

## Delivery alternatives

| Option | Delivery periods | Estimated person-days | Peak delivery FTE | Key trade-off |
| --- | ---: | ---: | ---: | --- |
| A – Accelerated single wave | 4 | 185 | 2.80 | Earliest full coverage. Highest concurrent staffing and one combined cutover. |
| B – Standard staged rollout | 5 | 199 | 2.20 | Catalogue first. Independent gate ahead of manuals and support. |
| C – Sequential rollout | 6 | 203 | 1.95 | Three cutovers. Lowest peak staffing and latest full coverage. |

One period is one planning month from agreed start. One FTE represents 20 planned person-days in a month for comparison. Staffing and dates remain subject to the capacity and gate conditions below.

![Timeline of the three delivery options, from the common pilot to rollout and handover](timeline.png)

*The schedule marks pilot acceptance, intermediate wave gates and the full handover for each option.*

### Option A — Accelerated single wave

Run production connector work in parallel after the pilot and release all three sources in a single controlled cutover. This is the fastest route to complete coverage. It requires the strongest concurrent participation from source owners and supplier engineers. Move forward only after all connector tests, access checks and the end-to-end rollback rehearsal meet their gates. Confirm the planned engineering allocation before choosing A. Months 3 and 4 use all modeled engineering capacity. Losing two engineering days in month 3 would require rescheduling, securing replacement capacity or selecting another feasible option. If the same reduction applies to option B in month 3, B also requires one day of mitigation.

### Option B — Standard staged rollout

After the pilot, ready the connectors and bring the catalogue into service first. Reconcile catalogue counts and permissions and review operational evidence before bringing manuals and support records into service together. The catalogue-first gate offers an earlier checkpoint for real users and separates readiness of the largest source from the remaining cutover.

### Option C — Sequential rollout

Deploy catalogue, manuals and support in separate waves. The narrower scope of each change gives ACME the strongest isolation between sources and more time for source-owner acceptance. A longer delivery period defers full coverage and extends the pre-production service period. This route suits an ACME team that cannot support concurrent remediation or review.

### Staffing and acceptance gates

| Package | Delivery activity and acceptance | Senior days | Mid-level days | Planned FTE |
| --- | --- | ---: | ---: | ---: |
| A-M01 | Discovery and pilot start. Confirm scope, source access, languages and pilot criteria. | 15 | 20 | 1.75 |
| A-M02 | Complete six-week pilot. Obtain continuation disposition after the week-six pilot. | 14 | 25 | 1.95 |
| A-M03 | Parallel connectors and launch readiness. Check connector reconciliation, access rules and rollback. | 21 | 34 | 2.75 |
| A-M04 | Single-wave rollout and hypercare. Record wave reconciliation, service-owner decision and rollback readiness. Verify all source and language coverage, exit and handover readiness. | 18 | 38 | 2.80 |
| B-M01 | Discovery and pilot start. Confirm scope, source access, languages and pilot criteria. | 15 | 20 | 1.75 |
| B-M02 | Complete six-week pilot. Obtain continuation disposition after the week-six pilot. | 14 | 25 | 1.95 |
| B-M03 | Production connectors and integration. Check connector reconciliation, access rules and rollback. | 16 | 28 | 2.20 |
| B-M04 | Catalogue wave and reconciliation. Record wave reconciliation, service-owner decision and rollback readiness. | 13 | 27 | 2.00 |
| B-M05 | Manuals and support wave, then hypercare. Record wave reconciliation, service-owner decision and rollback readiness. Verify all source and language coverage, exit and handover readiness. | 12 | 29 | 2.05 |
| C-M01 | Discovery and pilot start. Confirm scope, source access, languages and pilot criteria. | 15 | 20 | 1.75 |
| C-M02 | Complete six-week pilot. Obtain continuation disposition after the week-six pilot. | 14 | 25 | 1.95 |
| C-M03 | Production connectors and integration. Check connector reconciliation, access rules and rollback. | 14 | 23 | 1.85 |
| C-M04 | Catalogue wave. Record wave reconciliation, service-owner decision and rollback readiness. | 11 | 21 | 1.60 |
| C-M05 | Manuals wave. Record wave reconciliation, service-owner decision and rollback readiness. | 8 | 19 | 1.35 |
| C-M06 | Support wave and hypercare. Record wave reconciliation, service-owner decision and rollback readiness. Verify all source and language coverage, exit and handover readiness. | 9 | 24 | 1.65 |

Package IDs identify the delivery option and elapsed planning month. Senior days combine architectural and delivery leadership effort. Mid-level days combine engineering, QA and operations.

The delivery lead owns the integrated plan. Architects and delivery leads provide senior design and approval preparation. Engineers build and integrate. QA specialists prepare and execute the agreed acceptance suite. Operators contribute monitoring, cutover, hypercare and the receiving service procedures.

![Planned staffing by option, period and seniority tier](staffing.png)

*The staffing profile converts 20 planned person-days in a month to one FTE.*

The six-week pilot runs across the first two delivery planning periods. Its evidence informs the continuation decision for all three options. Full operational handover follows acceptance of the last wave and its hypercare obligations. The companion [statement of work](statement-of-work.md) defines the proposed measurements and owners for each gate.

## Customer pricing and support

All figures are in EUR excluding tax. **CTB** is the one-time setup, delivery and transition price. **RTB** is the managed operating charge. The comparable total is CTB plus twelve months of the selected RTB service. Twelve-month totals start at full production handover for each option. The rollout schedule and operating period are therefore distinct.

| Delivery | Support | One-time CTB (EUR) | Monthly RTB (EUR) | 12-month RTB (EUR) | CTB + 12-month RTB (EUR) |
| --- | --- | ---: | ---: | ---: | ---: |
| A | S1 | 182,022.40 | 4,853.34 | 58,240.08 | 240,262.48 |
| A | S2 | 182,022.40 | 9,440.00 | 113,280.00 | 295,302.40 |
| B | S1 | 196,074.67 | 4,853.34 | 58,240.08 | 254,314.75 |
| B | S2 | 196,074.67 | 9,440.00 | 113,280.00 | 309,354.67 |
| C | S1 | 201,868.80 | 4,853.34 | 58,240.08 | 260,108.88 |
| C | S2 | 201,868.80 | 9,440.00 | 113,280.00 | 315,148.80 |

![One-time change charges and twelve-month managed-service charges by delivery and support option](price-comparison.png)

*The price stacks use the same twelve operating months and separate one-time from recurring charges.*

- **S1 — Business hours.** Regular service desk and operational support during agreed business hours. Outside-window incidents are logged and handled when the agreed window reopens unless an additional arrangement applies.
- **S2 — Extended hours by arrangement.** Adds coverage in named out-of-hours windows through a partner-supported roster. Agree hours, priority coverage, escalation and exclusions before accepting S2. Continuous 24/7 response is outside both prices.
- **Invoicing.** Use the proposed acceptance-linked CTB schedule below. RTB is invoiced monthly from full production handover. Payment is due 30 days from invoice under the proposed terms, subject to contract. Agree and price any additional usage allowance, scope change or exit work in writing before commitment.
- **Validity.** The draft modeled a limited offer validity period. Confirm scope, capacity, acceptance criteria and support hours before agreeing any actual validity date or terms.

### Proposed CTB payment milestones

All milestone amounts are in EUR excluding tax. M1 and M2 refer to planning periods from the agreed start. The final instalment is the remaining balance after rounding the first two instalments to cents.

| Option | M1 acceptance of discovery baseline (20%) | M2 acceptance of six-week pilot (30%) | Acceptance of full production handover (balance) | Total CTB |
| --- | ---: | ---: | ---: | ---: |
| A | 36,404.48 | 54,606.72 | 91,011.20 | 182,022.40 |
| B | 39,214.93 | 58,822.40 | 98,037.34 | 196,074.67 |
| C | 40,373.76 | 60,560.64 | 100,934.40 | 201,868.80 |

## Decision and next steps

The supplier Bid Sponsor decides which option to advance to commercial assurance. After any authorised tender issue, ACME Procurement makes the buying choice through its procurement process. The ACME Service Owner selects the coverage tier and specifies the service window, language list, acceptance roles and availability for the first rollout gate. Supplier delivery and service leads confirm forecast capacity and propose dated delivery and invoice schedules. Successful pilot acceptance triggers a separate continuation decision. Supplier issue and customer contract acceptance follow the parties' respective approval processes.
