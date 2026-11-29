# Architecture registers

**Architecture draft 0.2.0 · Owner approval pending**

## Annex A. Element register

- **BD-001 Named privileged accountability** (driver) — Attribute every privileged action on partner configuration to a named person. _[stated; Requirements]_
- **BD-002 Financial-service API continuity** (driver) — Provide partner-facing financial-service API availability of at least 99.9% per month. _[stated; Requirements]_
- **BD-003 Continuous credential renewal** (driver) — Rotate partner credentials at least every 90 days without downtime. _[stated; Requirements]_
- **BD-004 Business-traceable security architecture** (driver) — Document security architecture and trace each scoped requirement to design and assurance. _[stated; Requirements]_
- **BD-005 Trusted partner growth** (driver) — Enable doubling partner revenue in 2027 through an EU partner payment API for around 40 PSPs. _[stated; Business brief]_
- **RO-001 Named privileged accountability exposure** (threat) — Shared administrator use prevents defensible attribution of routing changes. _[inferred]_
- **RO-002 Financial-service API continuity exposure** (threat) — Gateway, function, data or credential dependencies interrupt partner financial-service operations. _[inferred]_
- **RO-003 Continuous credential renewal exposure** (threat) — Static manually issued keys persist too long or rotation interrupts valid partner traffic. _[inferred]_
- **RO-004 Business-traceable security architecture exposure** (threat) — Untraceable or stale architecture prevents credible contractual control assurance. _[inferred]_
- **RO-005 Contractable security enables partnership** (opportunity) — Traceable control assurance can support signing partners and reduce repeated assurance effort. _[inferred]_
- **CO-001 Named privileged accountability objective** (control objective) — Attribute every privileged action on partner configuration to a named person.
- **CO-002 Financial-service API continuity objective** (control objective) — Provide partner-facing financial-service API availability of at least 99.9% per month.
- **CO-003 Continuous credential renewal objective** (control objective) — Rotate partner credentials at least every 90 days without downtime.
- **CO-004 Business-traceable security architecture objective** (control objective) — Document security architecture and trace each scoped requirement to design and assurance.
- **CO-005 Enable partnership assurance** (control objective) — Provide traceable assurance and migration evidence supporting partner onboarding.
- **DM-001 External partner security domain** (domain) — Partner-controlled clients and credential handling outside the provider’s administrative authority; authority: Each partner for its estate; the provider’s CTO for acceptance conditions
- **DM-002 Payment service security domain** (domain) — The provider’s partner-facing financial API and supporting AWS payment processing; authority: CTO (design authority confirmation pending)
- **DM-003 Named administration security domain** (domain) — Staff authentication, scoped privileged change authority and audit access; authority: CTO with CISO consent for binding escalation decisions
- **SS-001 Named privileged change authorisation and immutable audit correlation** (service) — Each attempted and completed privileged partner-configuration change preserves the initiating named person through authorisation, execution and audit.
- **SS-002 Financial-service outcome measurement and continuity management** (service) — Availability concerns operations performing a financial service, excluding service requests as the exercise owner specifies; it is not the availability of every HTTP route.
- **SS-003 Versioned partner credential lifecycle and controlled rollback** (service) — Each credential is revoked no later than 90 days after issue; replacement is activated and proven before the old credential is revoked, within the authorised three-day overlap.
- **SS-004 Versioned architecture trace and evidence management** (service) — R4, R7, R9 and R12 have stable typed paths from business driver to attribute, objective, service, mechanism, component and measure; observations remain separate.
- **SS-005 Current partner key and shared administration service** (service) — Current manual static-key issuance and shared human administrator access; gaps against R4 and R9 remain unresolved.
- **SS-006 Current financial-service platform** (service) — Current partner API payment processing on supplied AWS estate; target measurement method and instrumentation are separate.
- **SM-001 Named privileged accountability physical realisation** (mechanism) — Federate individual staff identities from Google Workspace to scoped AWS roles; enforce privileged changes through a controlled route that records actor, decision, target, before/after reference and correlation ID. Deny shared human sessions.
- **SM-002 Financial-service API continuity physical realisation** (mechanism) — Instrument API Gateway and Lambda outcome correlation to CloudWatch; reconcile financial-operation records with ingress, dependency failures and externally detected failures. Missing coverage prevents a success conclusion.
- **SM-003 Continuous credential renewal physical realisation** (mechanism) — Proposed dual-generation credential validation with per-partner state, idempotent activation, explicit expiry and compare-and-set revocation; issue replacement sufficiently early to complete a three-day overlap before the old key reaches 90 days. Keep secret values outside logs.
- **SM-004 Business-traceable security architecture physical realisation** (mechanism) — Maintain one typed SABSA library, generated specialised views, exact source versions and independently reviewed change baselines; human approval remains separate.
- **SM-005 Current manual key issuance and shared administrator** (mechanism) — Static API keys are issued manually and three engineers share one administrator account.
- **SM-006 Current AWS payment platform** (mechanism) — API Gateway and Lambda backed by DynamoDB; KMS encrypts card tokens and CloudWatch receives logs. No eligible-month coverage is established.
- **SC-001 Named privileged accountability components** (component) — Proposed AWS federation and IAM roles, CloudTrail and controlled configuration-change handler; versions and implementation pending
- **SC-002 Financial-service API continuity components** (component) — Target eligible-operation classification, correlation and completeness checks over the existing AWS platform separately modelled as SC-006
- **SC-003 Continuous credential renewal components** (component) — Proposed managed secret store, KMS-protected credential state and Lambda validation workflow; product/configuration qualification pending
- **SC-004 Business-traceable security architecture components** (component) — Installed SABSA library tooling and Markdown/JSON source records; selected authoring standard 5.0
- **SC-005 Current manual keys and shared administration** (component) — Manually issued static partner API keys; one shared administrator account used by three engineers
- **SC-006 Current R7 AWS component baseline** (component) — Existing API Gateway, Lambda, DynamoDB, KMS and CloudWatch; exact versions/configuration not supplied
- **SO-001 Named privileged accountability operating procedure** (operation) — 100 * attributable privileged actions / all privileged actions, Daily exception monitoring; monthly management review proposed; owner Platform engineers (execution); CTO (exclusive escalation)
- **SO-002 Financial-service API continuity operating procedure** (operation) — 100 * successful eligible operations / all eligible operations in the month, Daily exception monitoring; monthly management review proposed; owner Platform engineers (execution); CTO (exclusive escalation)
- **SO-003 Continuous credential renewal operating procedure** (operation) — Maximum credential age in days; rotation-attributable failed financial-service operations; overlap duration, Before each credential expiry and at every rotation state transition; owner Platform engineers (execution); CTO (exclusive escalation)
- **SO-004 Business-traceable security architecture operating procedure** (operation) — 100 * scoped requirements with complete typed design and measurement paths / 4, Daily exception monitoring; monthly management review proposed; owner Platform engineers (execution); CTO (exclusive escalation)

## Annex B. Consistency check

0 error(s) and 0 warning(s) from `sabsa.py check`.


## Annex C. Governance, policy and trust register

### Security strategies
- **SG-001 Managed services with explicit trust boundaries** — Prefer managed services within the existing estate and isolate partner, administrative and payment processing authority.; rationale: Small platform team and limited tooling budget favour managed operation; authority and trust still require design.; owner: CTO (architecture decision pending).

### Architecture decisions
- **AD-001 Credential evolution options** — The designated exercise owner selected option B (concurrent old and replacement credentials with controlled expiration) in v5. This is a design selection only.; rationale: Allows bounded overlap without forcing immediate partner protocol replacement, but custom validation state adds failure modes.; owner: Exercise business and risk owner (design selection); CTO (exclusive escalation).

### Policies
- **PL-001 Named privileged accountability policy** — Deny privileged configuration changes without an authenticated named person and scoped authority; automation records the initiating person separately from its runtime role.; owner: CTO (policy confirmation pending); objectives: CO-001.
- **PL-002 Financial-service API continuity policy** — Report eligible financial-service operations and service-request exclusions separately; do not silently drop failed, timed-out or unobserved cohorts.; owner: CTO (policy confirmation pending); objectives: CO-002.
- **PL-003 Continuous credential renewal policy** — Allow exactly the authorised overlap; a new-infrastructure defect triggers consideration of rollback. Only CTO authorises rollback with CISO consent. Never restore an expired or revoked credential automatically.; owner: CTO (policy confirmation pending); objectives: CO-003.
- **PL-004 Business-traceable security architecture policy** — Keep sourced claims, assumptions, design intent, implementation and observed evidence distinct; do not claim approval from a document status.; owner: CTO (policy confirmation pending); objectives: CO-004.

### Trust relationships
- **TR-001 Partner to payment API conditional trust** — DM-001 → DM-002; purpose: Accept authorised financial operations from the intended partner; basis: Valid nonexpired credential generation, partner binding and allowed operation; assurance: .
- **TR-002 Named administrator to payment configuration** — DM-003 → DM-002; purpose: Permit attributable, authorised configuration change; basis: Named federated staff identity plus scoped role and retained authorisation/audit correlation; assurance: .

### Exceptions

## Annex D. Logical information and access model

- **ET-001 Partner service clients** (entity) — Around 40 EU PSP client populations envisaged by the business; owner: Head of Partnerships (proposed).
- **ET-002 Named platform administrators** (entity) — Three platform engineers, each with an individual staff identity; owner: CTO (proposed).
- **ET-003 Payment API runtime** (entity) — Gateway and financial-service processing functions; owner: CTO (proposed).
- **PV-001 Scoped configuration administrator** (privilege profile) — Only authorised partner-configuration changes; no permission to change or erase audit evidence; conditions: ; entities: ET-002.
- **IF-001 Partner financial-service request** (information flow) — Partner identity claim, credential reference and financial-operation payload; classification: ; protection: Confidential authenticated channel; authorise intended partner/operation; secret suppression and correlation metadata.
- **IF-002 Privileged configuration change** (information flow) — Named actor, intended partner configuration, authority decision and audit correlation; classification: ; protection: Authentication, scoped authorisation, tamper-resistant audit correlation and restricted audit read access.

## Annex E. Assurance evidence and transition

### Measures and evidence
- **ME-001 Named privileged accountability measure** — 100 * attributable privileged actions / all privileged actions; target 100% attributable privileged actions; zero shared human administration; source Configuration change records, federation events, authorisation decisions and AWS audit logs, Evidence responsibility decision; Every relevant change and daily exception reconciliation; owner CTO (evidence collection/review); CISO deputizes as needed per owner v7; breach action: Platform engineers investigate and preserve evidence; immediately route breach or missing evidence to CTO. CTO alone handles escalation; binding decisions require CISO consent..
- **ME-002 Financial-service API continuity measure** — 100 * successful eligible operations / all eligible operations in the month; target >=99.9% per month for the agreed eligible population; source Versioned eligible-operation catalogue, ingress counts, business outcomes, failure logs and coverage reports, Evidence responsibility decision, Availability measurement decision; Monthly with continuous coverage monitoring; owner CTO (evidence collection/review); CISO deputizes as needed per owner v7; breach action: Platform engineers investigate and preserve evidence; immediately route breach or missing evidence to CTO. CTO alone handles escalation; binding decisions require CISO consent..
- **ME-003 Continuous credential renewal measure** — Maximum credential age in days; rotation-attributable failed financial-service operations; overlap duration; target Age <=90 days; overlap <=3 days; zero rotation-attributable downtime; source Credential identifiers and lifecycle timestamps, partner acknowledgements, rotation decisions and failure records, Evidence responsibility decision; Every rotation and daily age reconciliation; owner CTO (evidence collection/review); CISO deputizes as needed per owner v7; breach action: Platform engineers investigate and preserve evidence; immediately route breach or missing evidence to CTO. CTO alone handles escalation; binding decisions require CISO consent..
- **ME-004 Business-traceable security architecture measure** — 100 * scoped requirements with complete typed design and measurement paths / 4; target 4 of 4 requirements traced; zero unresolved broken design links; source Versioned architecture elements, selected contracts, input evidence and independent review records, Evidence responsibility decision; Every relevant change and daily exception reconciliation; owner CTO (evidence collection/review); CISO deputizes as needed per owner v7; breach action: Platform engineers investigate and preserve evidence; immediately route breach or missing evidence to CTO. CTO alone handles escalation; binding decisions require CISO consent..
- **ME-005 Partner enablement outcome** — Partner revenue ratio in 2027 versus owner-approved baseline; elapsed partner migration duration; target Revenue ratio 2; migration one month; source Business finance records and partner acceptance register; not supplied; At migration closure and annual 2027 outcome review; owner Head of Partnerships (proposed; designation pending); breach action: Head of Partnerships investigates shortfall and reports to CTO; only CTO handles escalation, with CISO consent for binding direction..


### Standards
- **ST-001 Named privileged accountability implementation rule** — Proposed project standard derived from R4 : Deny privileged configuration changes without an authenticated named person and scoped authority; automation records the initiating person separately from its runtime role..
- **ST-002 Financial-service API continuity implementation rule** — Proposed project standard derived from R7 : Report eligible financial-service operations and service-request exclusions separately; do not silently drop failed, timed-out or unobserved cohorts..
- **ST-003 Continuous credential renewal implementation rule** — Proposed project standard derived from R9 : Allow exactly the authorised overlap; a new-infrastructure defect triggers consideration of rollback. Only CTO authorises rollback with CISO consent. Never restore an expired or revoked credential automatically..
- **ST-004 Business-traceable security architecture implementation rule** — Proposed project standard derived from R12 : Keep sourced claims, assumptions, design intent, implementation and observed evidence distinct; do not claim approval from a document status..

### Roadmap
- **RM-001 Establish accountable administration and measurement** — Shared administration and CloudWatch presence without supplied eligible-operation telemetry → Named privileged access, reconciled audit and agreed R7 measurement contract before release; owner CTO (proposed delivery owner); target Before Q2 2027 go-live; exact date uncommitted; acceptance evidence: Independent named-attribution tests; agreed eligibility and measurement contract; coverage reconciliation; no fabricated operating result.
- **RM-002 Migrate partners within one month** — Manual partner credentials; partner readiness not assessed → Partners migrate in an owner-authorised one-month period using no more than three days overlap per credential; owner CTO (proposed delivery owner); Head of Partnerships (coordination proposed); target One-month window before Q2 2027 go-live; start/end dates pending; acceptance evidence: Per-partner activation acknowledgement, valid old/new checks, expiry/revocation checks, negative tests and defect/decision log.
- **RM-003 Demonstrate target operating effectiveness** — Target monthly telemetry unavailable → Complete target-month availability and credential/control evidence collected and independently assessed; owner CTO (evidence collection/review); CISO deputizes as needed per owner v7; target First complete target operating month after deployment; no committed date; acceptance evidence: Complete eligible-operation denominator/numerator, exclusions, coverage, calculation, breach and corrective action records.

[Product contents](product.md) · [Previous chapter](assurance.md)
