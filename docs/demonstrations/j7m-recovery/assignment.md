# Assignment and inputs

## Assignment

Measure recovery of a disposable queue from a dated checkpoint. Require verified restoration within 120 seconds and preserve every accepted synthetic message. Keep restored accessibility separate from completed reconciliation.

## Inputs

Use the pinned [J7M source](https://github.com/Egothor/J7M/tree/f294306f3d4d2fe73fc7528ea78ed292d9effc54) and its README. This exercise compiled the unmodified API, file durable log and messaging modules with Java 25. A separate local harness created disposable queues using the public queue API. The exercise creates 20 distinct accepted records, one checkpoint at 18 and one at 20, and uses a monotonic clock. Moving the closed primary storage aside simulates path unavailability.

See [J7M messaging recovery tests](https://github.com/Egothor/J7M/tree/f294306f3d4d2fe73fc7528ea78ed292d9effc54/j7m-messaging/src/test/java/org/j7m/middleware/messaging). [NIST contingency planning guidance](https://csrc.nist.gov/pubs/sp/800/34/r1/upd1/final) informs the distinction between time and data recovery objectives.

## Expected output and scope

Deliver a resilience dossier with checkpoint selection, timing and inventory observations. Reject the stale checkpoint even if the queue can be reopened. Accept the lab restoration only after reconciling all 20 accepted records within the time objective. Record recovery limitations for in-flight consumer work and production infrastructure. See the [product](product.md).
