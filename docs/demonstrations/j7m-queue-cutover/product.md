# Cutover decision and operator checklist

## Decision for the Cutover Lead and receiving queue owner

**Accept the corrected 20-message lab transfer with the source preserved as a restore point.** The rejected target was short one accepted message despite successful queue initialization. Before moving a live queue, require independently witnessed identity and payload reconciliation, an agreed producer and consumer freeze, and exact change authorization.

| Option | Disposition |
| --- | --- |
| Proceed with bounded corrected cutover | Supported within this lab's data and frozen writer scope. |
| Reduce batch size | Useful if the ten-minute gate cannot be met. Size does not waive reconciliation. |
| Return or retain source ownership | Required on any mismatch, late write, unexpected lease or missed stop point. |

## Sequence and owner

The time column defines the exercise plan, in minutes relative to the write freeze. Observed timings are reported separately.

| Minute | Cutover command | Owner | Checkpoint |
| ---: | --- | --- | --- |
| −2 | Confirm producer and consumer inventory and record accepted IDs | Cutover Lead | Both endpoint owners identify their queues and the sole verification consumer. |
| −1 | Prepare target and verify that source authority is active | Queue owners | Target is fenced from producers. |
| 0 | Freeze writers, close source cleanly and take a restore point | Source queue owner | 20 available records and source route retained. |
| +1 | Import by stable external ID and preserve payload, priority and partition | Target operator | Record the manifest before leasing in a verification copy. |
| +2 | Compare every row and delivery ID | Receiving queue owner | Zero missing, altered and duplicate records. |
| +3 | If the gate fails, retain source route and verify reopened source | Cutover Lead | All 20 source records still available. |
| +4 | Re-stage a corrected target and independently reconcile | Target operator and Test Analyst | Receipt permits the next decision. |
| +5 | Switch the lab route only after acceptance | Receiving queue owner | Confirm the accepted target before releasing writes. |
| +10 | Stop if reconciliation is still incomplete | Cutover Lead | Retain source authority and hand evidence to the change owner. |

The route change is the rollback boundary. Before target writes, the verified source restore point supports immediate fallback. Once target writes are admitted, reconcile target-originated work and choose a new approved recovery path before making source authoritative again.

## Conservation and semantic checks

| Partition | Priority | Source available | Rejected candidate | Source on fallback | Corrected target |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 1 | 3 | 3 | 3 | 3 |
| 0 | 2 | 4 | 3 | 4 | 4 |
| 0 | 3 | 3 | 3 | 3 | 3 |
| 1 | 1 | 4 | 4 | 4 | 4 |
| 1 | 2 | 3 | 3 | 3 | 3 |
| 1 | 3 | 3 | 3 | 3 | 3 |
| **Total** | | **20** | **19** | **20** | **20** |

Each count describes messages available before the verification lease. The harness compared exact payload and metadata and acknowledged only in verification copies. Within each partition it observed descending priority, then FIFO by enqueue sequence. It used the fixture submission ID as the business key across independent queue instances. J7M's local message identifiers are distinct from that business identity. The two duplicate submission attempts reused their idempotency keys. Zero duplicates were delivered in the corrected verification pass. This does not establish end-to-end exactly-once behavior under consumer crashes.

The corrected route was selected after about 0.643 seconds from the local source freeze, including the failed attempt and source verification. The local route was a disposable file and no external producer was switched. Source remained untouched after its initial close. Before live handoff, the receiving owner must confirm downstream settlement, the real routing mechanism, and rollback after target writes.

[Download the standalone decision pack as HTML](cutover-decision.html).

[Download the editable reconciliation table](queue-reconciliation.csv).
