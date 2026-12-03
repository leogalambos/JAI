# Assignment and inputs

## Assignment

Rehearse the transfer of a disposable queue to a receiving owner. Require exact agreement on accepted business IDs, payloads, priorities and partitions, and retain a demonstrable fallback when an accepted item is missing.

## Inputs

Use the pinned [J7M source](https://github.com/Egothor/J7M/tree/f294306f3d4d2fe73fc7528ea78ed292d9effc54) and its README. This exercise compiled the unmodified API, file durable log and messaging modules with Java 25. A separate local harness created disposable queues using the public queue API. The fictional fixture submits 20 distinct IDs and repeats two submissions. It assigns records across two partitions and three priorities. Before execution, the cutover criteria set zero missing items, zero duplicate deliveries and a 10-minute stop point.

See [enqueue and lease contracts](https://github.com/Egothor/J7M/tree/f294306f3d4d2fe73fc7528ea78ed292d9effc54/j7m-api/src/main/java/org/j7m/middleware/api/messaging) and [priority and idempotency tests](https://github.com/Egothor/J7M/tree/f294306f3d4d2fe73fc7528ea78ed292d9effc54/j7m-messaging/src/test/java/org/j7m/middleware/messaging).

## Expected output and scope

Deliver a cutover command pack and reconciliation table. Exercise a 19-record target as a negative case. Verify that a failed reconciliation preserves source ownership and that the corrected target accepts exactly 20 distinct messages with matching payloads, priorities and partitions. The test uses disposable local queues. See the [product](product.md).
