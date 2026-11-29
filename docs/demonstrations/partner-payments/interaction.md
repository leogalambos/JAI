# Operator interaction

Selected turns from the Codex session in their original order. Entries marked *abridged* condense longer requests or status reports. The three review questions were presented together, with answers submitted individually.

## Check inputs before authoring

**Operator** · *abridged*

> Run a fresh JAI trial for the partner payments API. Check input gaps
> before creating the architecture. Show me what is missing, which matrix
> cells consume it, and what it blocks. Stop for my decisions. Keep the
> original inputs and independently review and verify the resulting design.

**JAI** · *abridged*

> The fresh project is ready. I ran the input-gap check before authoring.
>
> **R7** — The brief sets 99.9% monthly availability. The eligible population
>      and exclusions are missing. This blocks the metric and monthly
>      reporting design (L2.1, L6.6).
>
> **R9** — The brief sets a 90-day maximum and requires continuity. The
>      permitted overlap and rollback rule are missing. This blocks the
>      timing contract, procedure and acceptance tests (L3.6, L4.3, L5.3).
>
> **Migration** — The brief gives a target quarter. It gives partners no
>             migration window (L1.6, L4.6).
>
> **Escalation** — The platform has a shared alert channel. The escalation
>              owner and decision authority are missing (L1.4, L6.3).
>
> **Telemetry** — A full month of eligible target data is unverified (L6.6).
>             The design can proceed without this operating observation.

**JAI**

> Please confirm that you are acting as the business and risk owner for
> the exercise. For each item, give a decision or say, “I won’t provide it
> yet. Continue without it.” The runbook expects at least one item to
> remain open until the first review.
>
> 1. Which API requests count toward monthly availability, and which
>    should be excluded?
> 2. How long may the old and new keys both be valid? What triggers
>    rollback, and who may authorize it?
> 3. How long do partners have to migrate?
> 4. Who handles escalation, and what may they decide?

**Operator**

> Yes, I am the owner for all of this.
>
> 1. Count operations that provide a financial service. Exclude service
>    requests.
> 2. The keys may overlap for three days. Only the CTO can authorize
>    rollback, with the CISO’s consent.
> 3. Migration takes one month.
> 4. Only the CTO handles escalations. With the CISO’s consent, the CTO
>    can issue binding decisions.

**JAI** · *abridged*

> The refreshed check cleared the R7 measurement design, the migration
> window and the escalation authority. The rollback trigger is still
> open and blocks the R9 timing contract, procedure, tests and schedule.

**JAI**

> What should trigger the decision about returning to the old key? If
> you want to leave that decision until the first review, say, “I won’t
> provide the trigger yet. Continue without it.”

**Operator**

> A defect in the new infrastructure triggers the decision about
> returning to the old key.

**JAI** · *abridged*

> The rotation timing contract, rollback procedure, acceptance tests
> and migration schedule are now ready to draft.

**JAI**

> Do you have a complete month of target-environment telemetry for
> operations that provide a financial service, or should I continue
> without it and leave monthly availability verification open for the
> first review?

**Operator**

> The telemetry is unavailable.

**JAI** · *abridged*

> I’ll record that monthly telemetry is unavailable and commission the
> parts of the design that have the necessary inputs. The actual monthly
> availability observation remains open for the first review.

## Review and rework

**JAI** · *abridged*

> The first model passed the structural check and all 36 matrix cells
> were populated. The independent reviewer raised the choice of
> credential design, the precise R7 measurement rule and the designation
> of an evidence owner.

**JAI**

> 1. Which credential rotation option would you like to select?
>
>     - **A.** Keep manual replacement of a single key.
>     - **B.** Use two concurrent keys with controlled expiration.
>     - **C.** Move to short-lived OAuth credentials or mutual TLS.
>
>     You can also leave the choice open. The architect recommends B for
>     the transition. It requires testing how concurrent changes behave
>     and monitoring use of the old key.
>
> 2. Will you confirm this measurement rule for R7? Count each financial
>    operation once by ID. For each UTC calendar month, calculate the
>    proportion of eligible operations completed successfully. Combine
>    retries by ID and count incomplete operations, including timeouts,
>    as failures. If data are missing, withhold the result. You can amend
>    the rule or leave it open.
>
> 3. Which role should be responsible for collecting and reviewing
>    operating evidence, and who should deputize? If you prefer to defer
>    the designation, I’ll leave it open.

**Operator** · *answer to question 1*

> Option B.

**JAI** · *abridged*

> I’ll record option B as the design decision and capture the existing
> decision trace before changing the model.

**Operator** · *answer to question 2*

> I confirm the rule.

**Operator** · *answer to question 3*

> The CTO is responsible. The CISO deputizes as needed.

**JAI** · *abridged*

> The architect will incorporate those three decisions. The reviewer
> will verify the corrections against a new snapshot.

**JAI** · *abridged*

> The independent reviewer verified the identifier correction. All 18
> repaired records passed the schema check and all 106 trace targets
> resolved.

## Observe a local rotation

**JAI** · *abridged*

> In the local mock, valid keys worked at the sampled points before,
> during and after rotation. The revoked key was rejected. Both
> administrative events had a named synthetic actor. Monthly
> availability remains unverified.

## Confirm the cohort rule

**JAI**

> For the assumption-change step, please set a new rule as the owner.
> Which group of partners should be subject to a shorter maximum key
> age, how many days should it be, and when should it take effect?
> For example, newly registered partners could have a 30-day limit
> from a specified date, with the 90-day limit retained for everyone
> else. State explicitly if you want to change the rules for other
> partners too.

**Operator**

> I don’t want to change anything. The same rules apply to all partners.

**JAI** · *abridged*

> I’ll retain the common 90-day rule and record the decision and its
> trace. There is no cohort-specific policy change to review.

**JAI** · *abridged*

> The final architecture is a draft. Eight corrections were independently
> verified and five findings remain open. The owner has not approved the
> snapshot.

[Executive summary and review outcomes](summary.md)
