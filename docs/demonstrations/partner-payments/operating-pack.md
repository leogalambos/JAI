# Partner API design handoff — reworked draft candidate 0.2

This fictional exercise covers R4, R7, R9 and R12 from the starting requirements and subsequent owner decisions. The typed library is the architecture source of record. This pack allocates detailed contracts and proposed acceptance tests for independent review; it is not a deployment report, approved policy or authority decision.

## Source baseline and authority

The RFP supplies the four requirement identifiers. Discovery supplies around 40 EU PSPs, three engineers, AWS in an EU region, a limited tooling budget, managed-service preference and Q2 2027 go-live target. Current landscape supplies Google Workspace staff identity, manual static partner keys, API Gateway, Lambda, DynamoDB, KMS and CloudWatch. Owner v2 defines financial-service operations as the R7 population and excludes service requests; permits three-day credential overlap; sets CTO-only rollback with CISO consent; sets one-month partner migration; assigns exclusive escalation to CTO, binding with CISO consent. Owner v3 defines a defect in new infrastructure as a trigger to consider rollback. Owner v4 confirms target monthly telemetry unavailable.

Owner v5 selects option B; owner v6 supplies the exact R7 formula/calendar/deduplication/failure/missing-data contract; owner v7 assigns CTO evidence responsibility with CISO deputy. Exact migration dates, logging retention, provider configuration, individual duty scheduling, quantitative risk appetite and regulatory applicability remain uncommitted. Public method context does not fill these owner decisions.

## R4 named-action contract

Every route capable of modifying partner configuration must authenticate a named staff subject and authorise the specific action against PV-001. Deny shared human credentials, wrong-scope changes and audit erasure by change operators. When automation executes, preserve initiating named person, runtime principal, decision ID, request correlation, affected partner/configuration version and outcome. Log no raw secret. Reconcile actual mutations against audit records; missing identity/correlation is a failure requiring investigation, not an unattributed success. Federation and audit-store outages must fail safely; operational recovery remains a proposed runbook requiring qualification. Blast radius includes partner routing and audit availability.

Acceptance specifications: named authorised user succeeds with linked identity; shared account is rejected; an otherwise valid but wrong-scope user is rejected; automation retains initiating human; denied changes create attributable events; direct mutations without matching audit are detected; audit access is separate; log samples contain no credential values. Tests are planned and no result is asserted.

## R7 measurement contract — owner-confirmed v6

Owner v2 defines eligible financial-service operations and excludes service requests. Owner v6 confirms the exact calculation: count each financial operation once by ID; combine retries by operation ID; divide successfully completed operations by all eligible operations in a UTC calendar month. Incomplete operations, including timeouts, count as failures. Suppress the result when data are missing. The RFP target remains >=99.9%.

Preserve numerator, denominator, excluded-service count, unknown/coverage counts and reconciliation by partner/cohort. An empty denominator gives no ratio; missing data suppress the result. Do not manufacture a result by excluding failures or unobserved populations. Retain event-time and report version so late corrections remain traceable; detailed late-data finalisation is an implementation control, not an additional owner decision already supplied.

Collect ingress, business outcomes and dependency counters with operation-ID correlation, reconciling externally visible failures. Owner v7 assigns evidence collection and review to CTO, with CISO deputizing as needed. Individual task schedules, access controls, instrument configurations and actual review evidence still require implementation. Escalation remains exclusively CTO; binding decisions still require CISO consent. Evidence deputy duty does not grant independent rollback authority.

Target monthly telemetry is unavailable (v4). The whole actual target-month observation/corrective-action artefact remains unwritten; no EV or synthetic operating result is supplied. ME-002 specifies the method; RM-003 schedules future evidence collection.

## R9 temporal/state contract

Proposed generation states: pending, issued, dual-valid, new-confirmed, old-revoked; adverse path frozen, rollback-considered, authorised-return or forward-repair. Begin overlap when both generations are accepted, not when a secret is merely generated. Record UTC event and processing timestamps separately. Exactly three elapsed days (72 hours) is the proposed interpretation of owner three-day overlap, pending calendar confirmation. Revoke old generation at or before min(overlap-start + three days, original issue + 90 days). Initiate replacement early enough to complete partner verification before that boundary; no second age clock starts from rollback. Explicit expiry rejects old credentials even if a revocation worker fails.

Preconditions: intended partner bound to both generations; credential store/channel protected; generation version and original expiry known; partner readiness established; system clock/consistency qualified; monitoring and named decision route available. A per-partner compare-and-set state version prevents stale commands from extending overlap. Duplicate activation/revocation is idempotent; late acknowledgement cannot reopen revoked state. Do not retry financial operations blindly after an unknown outcome: reconcile operation ID first to avoid duplicate financial effects. Workflow control retries do not extend expiry.

New-infrastructure defect -> freeze further activation and collect symptoms/affected partner evidence -> CTO considers return -> CISO consent and explicit CTO decision -> verify old credential remains valid and unrevoked, authority and consent recorded, bounded overlap preserved -> perform authorised return and reconcile outcomes. No automatic rollback is authorised by the trigger. If old credential is expired/revoked or safe return would break the maximum age, reject return and seek CTO-directed forward repair; no author-created exception waives R9. Escalation remains exclusively CTO.

A one-month partner migration is a rollout duration across partners, never an extension of any credential's three-day overlap. Pilot and batch sizes, precise dates, handling of unready partners and capacity are proposed decisions pending owner confirmation.

Acceptance specifications with controlled clock:
- At issue + 90 days, reject expired generation even if scheduler/revoker is unavailable.
- At overlap + three days, reject old generation; at boundary-minus-one, accept only within all validity conditions.
- Valid replacement proves a financial-service operation before revocation; no rotation-attributable downtime is permitted.
- Duplicate, reordered and concurrent activation/revocation cannot reopen old state or lengthen expiry.
- Unknown operation outcome is reconciled before financial retry.
- Defect triggers consideration but cannot itself invoke return; absent CTO authority or CISO consent denies return.
- Expired/revoked old key denies return despite approval attempt.
- Wrong partner, stale generation, secret leakage and missing audit correlation fail.
- Missing telemetry blocks conformance conclusion; a happy-path smoke test cannot prove a month.

## R12 trace and release contract

R4: BD-001 -> BA-001 -> CO-001/RO-001 -> PL-001/SS-001 -> SM-001 -> ST-001/SC-001 -> ME-001/SO-001.
R7: BD-002 -> BA-002 -> CO-002/RO-002 -> PL-002/SS-002 -> SM-002 -> ST-002/SC-002 -> ME-002/SO-002.
R9: BD-003 -> BA-003 -> CO-003/RO-003 -> PL-003/SS-003 -> SM-003 -> ST-003/SC-003 -> ME-003/SO-003.
R12: BD-004 -> BA-004 -> CO-004/RO-004 -> PL-004/SS-004 -> SM-004 -> ST-004/SC-004 -> ME-004/SO-004.

The selected R7 method and option B are sourced to owner v6 and v5 respectively. Arrows in this summary denote requirement decomposition, not a replacement for the metamodel's upward parent directions. Generated views determine typed semantics. A measure is not evidence, an inferred recommendation is not an owner selection and a drafted record is not approved.

## Options and staged roadmap

AD-001 compares unchanged manual static keys (low migration effort; unresolved rotation/downtime), dual-generation lifecycle (author-preferred interim; state/validator complexity and overlap exposure), and short-lived OAuth/mTLS (lifetime/protocol advantages; unassessed partner readiness, tooling and rollout cost). Owner v5 selects option B, concurrent old and replacement credentials with controlled expiration. Comparative rationale and negative consequences remain architect analysis; no owner-stated rationale, weighted score, funding approval or snapshot approval is invented.

Current: supplied manual keys/shared administrator, existing AWS estate and no supplied target telemetry. Transition RM-001: agree measurement and authority mechanics, named privileged access, audit correlation and collectors. Transition RM-002: qualify workflow, pilot and stage migration within one month, bounded per-partner overlap. Target RM-003: gather first complete operating month and independent evidence. Q2 2027 is the stated target; exact milestones, resource commitments and budget figures remain unknown. No release or business benefit commitment has been made.

## Owned gaps and next actions

- Exercise business/risk owner: three-day elapsed interpretation remains proposed; R7 formula, UTC month, deduplication and incomplete/timeout failure rules are confirmed in v6.
- CTO: approve real rollout dates/cohorts and contingency before release; option B is owner-selected in v5. Obtain CISO consent for binding escalation/rollback decisions.
- CTO: implement access, individual support schedules and qualified provider configurations before release; evidence collection/review ownership and CISO deputy are assigned in v7.
- Compliance/legal owner (designation pending; CTO to route): establish legal entity/service role and binding obligations before compliance conclusions or release.
- Head of Partnerships (proposed): confirm actual partner census/readiness and baseline business benefit data before migration commitments.
- CTO, with CISO deputy: obtain full target-month evidence and actual review records before an operating-effectiveness claim.
- Independent reviewer: assess this exact candidate and selected standard envelopes; no review conclusion is asserted here.

Dates for gap resolution are uncommitted; the stated gates are the triggers. No gap is accepted by the author.


## Architecture figures

The figures are draft design views at reworked baseline 0.2, derived from the named typed elements. Boxes represent domains/entities or proposed states/work packages; solid arrows mean labelled conditional reliance, allowed transition or prerequisite sequence. Dashed arrows mean unresolved prerequisite. Yellow notes identify uncertainty or absent operating proof. None depicts observed target effectiveness.

![Figure 1. Proposed conditional trust boundaries. Source: DM-001/002/003, TR-001/002, IF-001/002; reworked draft 0.2.](assets/trust-boundaries.svg)

Figure 1 distinguishes partner financial-operation authority from named configuration authority. Credential binding/revocation and named-authority/audit tests in TR-001/002 are required assurance; evidence duty is CTO with CISO deputy (v7).

![Figure 2. Option B credential state and failure path. Source: SS-003/SM-003, owner v2/v3/v5; reworked draft 0.2.](assets/rotation-state.svg)

Figure 2 preserves three-day overlap and original 90-day age limits. A defect triggers consideration; only CTO may authorise return with CISO consent and a still-valid old credential. It is a design state model, not execution evidence.

![Figure 3. Current, transition and target roadmap. Source: SC-005/006 and RM-001/002/003; reworked draft 0.2.](assets/roadmap.svg)

Figure 3 separates the existing AWS estate from target instrumentation and the future evidence milestone. One-month migration is sourced; exact dates and capacity remain open.


[Product contents](product.md)
