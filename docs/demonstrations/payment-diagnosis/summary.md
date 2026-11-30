# Payment authorization diagnosis

The local invoice-service fixture reported a decline in 10 of 30 repeated calls to its always-approving demo gateway. This sample concerns the fixture and does not establish a customer failure rate. Controlled ordering reproduced a late approval being reported as a decline at the 100 ms deadline. A genuine decline also returned declined. The direct demo gateway returned approved for the comparable delay.

The earliest seeded payment implementation reproduced the same result. Its parent had no payment wrapper. The analyst found no historical working payment implementation in the supplied history. The diagnosis passed the installed analysis validator and the root-cause finding remains open.

The operator retained the timeout and asked to keep behavioral correction blocked. The two-outcome interface lacks an uncertainty state. A correction requires a contract decision or an evidenced reconciliation design. No payment code was changed and customer impact remains unknown.

- **High severity, open.** The timeout handler returns the same decline value as a business decision.
- **Evidence limit.** No earlier payment wrapper exists in the seeded history, and customer impact is unknown.
- **Open.** The contract owner must decide how to represent uncertainty or establish provider-backed reconciliation.
- **Correction.** No patch or post-fix verification exists. The operator chose to keep the deadline.

[Diagnosis and correction gate](product.md)
