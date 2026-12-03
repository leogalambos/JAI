# Completed synthetic supplier lifecycle

**Outcome: closed in the synthetic exercise.** The fictional Supplier Service Owner accepted a bounded service term, recorded a corrective decision after a service target miss, declined renewal and closed the simulated supplier record after exit. Real onboarding, contracting and data transfer remain outside the exercise.

The [initial rehearsal](exit-rehearsal.md) checked return of two records and removal of a local reader. The [assurance continuation](completion.md) supplied the fictional retention schedule and subprocessor register. This stage uses those terms to follow the service through onboarding, monitoring, non-renewal and exit.

## Terms and acceptance

The appointment-messaging supplier remained a critical dependency in this scenario. The exercise terms cover synthetic appointment notifications, the declared processor and record-class restrictions, retention and buyer-controlled return. The Contract Manager owns the obligations. The Vendor Manager is designated to receive a report each modeled month and takes target misses to the Supplier Service Owner.

| Obligation | Threshold or action | Receiving owner |
| --- | --- | --- |
| Supplier delivery | At least 98% of due notifications delivered by the supplier within 15 minutes | Service Level Manager |
| End-to-end service | 100% within 60 minutes including fallback. Unresolved notifications route to internal dispatch at minute 15. | Service Level Manager and Continuity Lead |
| Duplicate handling | One accepted delivery per notification identity. Suppress a late supplier attempt after fallback. | Continuity Lead |
| Data return and access | Reconcile every expected record before withdrawing the temporary exit grant. Keep a separate continuity grant. | Continuity Lead and Security Reviewer |
| Disposal | Remove the supplier active copy after the fictional disposal instruction. Isolate recovery copies, prevent their restoration and expire them by day 30. | Privacy Owner |

## Monitoring and renewal decision

The model used two synthetic monthly cohorts of 100 notifications. Its inputs specify timely supplier dispatches. Fallback completed 25 minutes after the routing threshold, at minute 40. The supplier rate and overall service rate have the same denominator and different time limits.

| Modeled month | Supplier within 15 minutes | Combined within 60 minutes | Fallback deliveries |
| --- | ---: | ---: | ---: |
| M1 | 97/100 · target missed | 100/100 | 3 |
| M2 | 99/100 · target met | 100/100 | 1 |

The delivery ledger suppressed four late supplier attempts after fallback. The M2 input differs from M1. These figures demonstrate how the scorecard and exception rule respond to the supplied cases. They provide no evidence that a corrective action improved a real service.

| Decision | Fictional Supplier Service Owner disposition | Outcome and accountability |
| --- | --- | --- |
| D1 · Enter service | Accept the synthetic terms and permit synthetic processing only after applicable scope and retention checks. | The exercise uses the reviewed document scope and begins the two modeled monitoring periods. |
| D2 · Respond to the miss | Keep the synthetic term in place and keep fallback enabled. | The fictional owner assigned review of exceptions to the Vendor Manager. The combined service remained within its limit in the modeled month. |
| D3 · End the term | Decline renewal at the end of M2 and instruct synthetic exit. Exercise internal dispatch before switching. | The Continuity Lead exercised one fresh notification using only the internal route in a separate fixture ledger. It completed at modeled minute 25. |
| D4 · Close | Close the synthetic supplier record once inventory return, revocation, disposal and fallback pass their recorded criteria. | The exit checks below met the scenario criteria. |

The non-renewal is a fictional decision to exercise the internal route and exit. It was taken even though M2 met its delivery target.

## Exit and closure evidence

| Check | Result | Boundary |
| --- | --- | --- |
| Return of the term inventory | The model exported 200 rows in reverse order. The receiver reconciled 200 of 200 identities, delivery channels and timings. | Exact local CSV equality for the synthetic inventory. |
| Revocation and continuity | The prior temporary account was denied through the local application. The continuity account reopened the persisted return and could read all 200 rows. | Application grant checks in the exercise. |
| Active and isolated copies | At exit, active supplier rows fell to zero. The isolated copy retained 200 rows through day 29 and reached zero on day 30. No row was eligible for restoration. The buyer's returned copy remained readable. | Controlled clock and in-memory model of disposal and isolation. |
| Replacement delivery | One new notification passed through internal dispatch without a supplier route. | A single route trial. A real cutover needs volume, resilience and performance evidence. |

The fictional owner closed the exercise after these results. The actual controls for any future implementation still require evidence and a separately authorised decision. No notifications were sent and no actual contract, account or data was changed.

[Demonstration overview](index.md) · [Initial decision](supplier-assurance-decision.md) · [Assurance continuation](completion.md)
