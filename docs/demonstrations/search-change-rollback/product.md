# Change authority and rollback pack

[Download the standalone HTML](decision-pack.html).

## Change authority brief

The Exercise Change Manager should keep **search-v1** active following the observed rollback. The faulty **search-v2** candidate is held for repair and separate requalification. A command returning successfully is insufficient to confirm recovery. Read the active revision and check expected result count.

| Checkpoint | Expected primary | Observed revision | Records | Disposition |
| --- | --- | --- | ---: | --- |
| 1 Baseline | search-v1 | search-v1 | 3 | Pass |
| 2 Healthy candidate profile | search-v2 | search-v2 | 3 | Pass |
| 3 First degraded probe | search-v2 | search-v2 | 2 | Hold traffic at exercise stage |
| 4 Second consecutive failure | search-v2 | search-v2 | 2 | Roll back |
| 5 Verification after rollback | search-v1 | search-v1 | 3 | Lab service recovered |

The local adapter responded on both endpoints for every checkpoint. The failed acceptance measure was result count. The revision check eliminated wrong routing as the explanation at the sampled checkpoints. Probe order was recorded using one monotonic clock.

## Operator checklist

1. Confirm baseline and candidate revisions, lab scope and the accountable owner.
2. Before switching, query reachability, active revision and the three expected results. Hold if baseline acceptance fails.
3. Switch the copied route to the candidate. A single failure calls for staged hold and immediate second observation under the fixture policy. Two consecutive failures trigger rollback.
4. Restore the exact baseline primary. Confirm reachability, revision and all three records. If recovery fails, escalate and keep the change open.
5. Capture the trigger and final observed version. Hold candidate promotion until the corrected profile has separate acceptance and a change decision.

Continuing staged observation was suitable before the second failure. Holding while investigating would leave the faulty route active after the trigger. Rolling back restored the lab baseline. Production traffic, progressive exposure and actual promotion remain outside the case.
