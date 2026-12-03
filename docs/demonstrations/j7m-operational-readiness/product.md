# Operational acceptance and on-call playbook

## Decision for the Operations Receiver

**Conditionally accept the bounded queue pilot procedure and keep production readiness on hold.** The drill verified a local path, alert readback and state reconciliation. Confirm the actual alert destination, an acknowledged on-call rota and target restoration constraints before go-live.

| Option | Disposition |
| --- | --- |
| Ready for general operation | Hold until alerting, owned escalation and environment-specific recovery pass. |
| Accept one disposable pilot | Recommended. Use the bounded fixture, nominated operator and observer. |
| Hold all use | Apply if the receiving role or safe restoration workspace is unavailable, or if state and delivery cannot be reconciled. |

## Dependency register

| Dependency | Evidence | Owner |
| --- | --- | --- |
| Java 25 and J7M messaging runtime | Exact modules compiled and local queue opened | Runtime maintainer |
| File durable log and checkpoint storage | Reopen exercised with stale and complete copies | Queue operator |
| Consumer acknowledgement | Verification lease and acknowledgements ran in a separate copy | Operations receiver |
| External alert route and recipient | Lab file route initially missing, then delivered and read back | Monitoring owner |
| Restore integrity and escalation | Stale checkpoint rejected and 20 records reconciled | Continuity coordinator |

The source dependency chain is **queue operator → J7M messaging → durable log → file storage**. The exercise adds an observation path **fault observed → alert route → receiver acknowledgement → continuity escalation**. The second path is evidence of the lab procedure and must be retested with the real monitoring system.

## Receiver drill

1. Identify the affected queue and expected external IDs. Freeze local writes, stop the disposable runtime and preserve both the current and previous checkpoint.
2. Verify whether the primary path is available. If absent or failing, open an incident and confirm who received it. If the receiver cannot acknowledge, escalate to the duty lead and keep the original incident open.
3. Restore a checkpoint into separate storage and query available depth. A healthy response only establishes accessibility.
4. In a verification copy, lease and acknowledge all records. Compare IDs, exact payload, partition and priority against the last accepted manifest. On any discrepancy, hold release and coordinate a corrected restore.
5. Confirm the corrected queue and record source state, observed results and residual gaps. The receiving operator accepts the next lab step, while the actual Service Owner owns a production go-live decision.

## Readiness evidence and conditions

| Observation | Result | Closure at live readiness |
| --- | --- | --- |
| Primary unavailable and alert route absent | No delivery at first lookup | Monitoring owner proves routing to the on-call receiver with timed acknowledgement. |
| Lab receiver route configured | Local file alert acknowledged about 0.001 s into the run | Operations receiver rehearses the no-acknowledgement escalation. |
| Stale restore available | 18 of 20, release held | Queue owner identifies and labels the authoritative checkpoint. |
| Complete restore accessible | 20 available about 0.131 s into the run | Continuity coordinator measures representative restore. |
| Complete restore verified | 20 exact records and zero duplicate deliveries about 0.260 s into the run | Service owner reviews live conditions and consumer impact. |

The reported times share a local monotonic clock. They are drill observations, not pager-service or recovery SLOs. The file acknowledgement was emitted by the harness for the fictional receiver. No human on-call response, distributed availability, real backup provider or production security control was exercised.

[Download the standalone decision pack as HTML](operational-acceptance.html).
