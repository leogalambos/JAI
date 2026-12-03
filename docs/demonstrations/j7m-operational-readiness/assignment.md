# Assignment and inputs

## Assignment

Assess operational readiness of a single J7M queue pilot. Exercise recovery and alert escalation with a receiving role, identify what conditions remain open and hand over a procedure the receiver can use.

## Inputs

Use the pinned [J7M source](https://github.com/Egothor/J7M/tree/f294306f3d4d2fe73fc7528ea78ed292d9effc54) and its README. This exercise compiled the unmodified API, file durable log and messaging modules with Java 25. A separate local harness created disposable queues using the public queue API. The exercise supplies a fictional operator, observer and 45-minute drill window. A local file sink represents monitor routing and acknowledgement. It is an added exercise dependency, not a feature attributed to J7M.

The [J7M queue builder](https://github.com/Egothor/J7M/tree/f294306f3d4d2fe73fc7528ea78ed292d9effc54/j7m-messaging/src/main/java/org/j7m/middleware/messaging/DurableQueueBuilder.java) describes ownership of the file-backed durable log used in the exercise.

### Exercise conditions

- Supply a complete 20-record checkpoint and a stale checkpoint with only 18 records.
- Exercise a missing notification route, then a configured local sink and fictional receiver acknowledgement.
- Record recovery time against the 45-minute drill window and verify message reconciliation separately.

## Expected output and scope

Deliver an operational acceptance decision, dependency register and on-call playbook. Identify who handles the alert when it arrives and how to stop escalation when restoration is incomplete. Keep production alert delivery, persistent storage and receiving readiness open. See the [product](product.md).
