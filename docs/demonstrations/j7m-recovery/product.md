# Resilience exercise dossier

## Decision for the Service Continuity Owner

**Accept the measured single-queue restoration path and keep production recovery qualification open.** Use a complete, verified checkpoint. Refuse recovery closure on an older restorable checkpoint when accepted records are absent.

| Course | Evidence and consequence |
| --- | --- |
| Declare the local exercise target met | Supported for the corrected copy. Service was accessible within 120 seconds and the full accepted population reconciled. |
| Continue with bounded remediation | Recommended for operational adoption. Add inventory-backed checkpoint selection and record received-but-unsettled consumer work. |
| Re-run the drill for production scope | Required before claiming provider, network, clustered or concurrent-write recovery. |

## Scenario model

A closed primary directory contains a two-partition J7M queue. A file durable log backs it. The lab moved that directory aside, retained a stale and a complete checkpoint, and restored into separate storage locations. Restoration used the same module version and queue options. A worker leased every available message from the verification copy and checked exact external ID, payload, partition and priority.

## Recovery timeline

Times are elapsed seconds on one monotonic clock, measured from the confirmed unavailable primary path. They describe a single local run and include the first restore failure.

| Observed event | Elapsed seconds | State |
| --- | ---: | --- |
| Primary path unavailable | 0.000 | File-backed service cannot use the original path. |
| Stale restore reconciled | 0.120 | 18 of 20 accepted records. The last two accepted IDs are missing. |
| Complete copy opened | 0.127 | 20 available according to queue status. |
| Complete copy reconciled | 0.253 | All 20 exact records and zero duplicate deliveries. |
| Target | 120.000 | Complete verified recovery must precede the deadline. |

**Access recovery** ended when the queue reopened and returned the expected availability. **Verified RTO** ended after comparison and acknowledgement in a disposable copy. The first accessible copy lost two accepted records and missed the state target. The latest known accepted point is covered by the complete checkpoint, which gave a measured loss of zero records. The exercise clock did not establish a clock-based data-loss window.

## Corrective handoff

The queue owner owns checkpoint verification. Compare the last authoritative accepted-ID manifest to the backup and hold release on any missing or changed record. The continuity coordinator owns a timed repeat on representative storage and concurrent-write conditions. The service owner must accept residual risk before using the lab timing as an operational objective. The service owner still needs evidence on interference from active leases, the writer freeze and an independent restore environment.

Context for recovery objectives and exercised restoration comes from [NIST SP 800-34 Rev. 1](https://csrc.nist.gov/pubs/sp/800/34/r1/upd1/final). The 120-second and zero-loss criteria are fictional exercise inputs.

[Download the standalone decision pack as HTML](resilience-decision.html).
