# Search service acceptance and support pack

## Decision for the Receiving Service Owner

**Recommend conditional transfer for the isolated lab.** The health probe detected a missing active corpus, and an exact backup restored all 20 record identifiers and bytes. The Delivery Lead retains responsibility for validating persistent storage, external alert delivery, credential and network restrictions, and another operator's recovery drill before wider transfer.

| Catalogue field | Definition |
| --- | --- |
| Service and purpose | Search Lab, internal title discovery over a deliberately small synthetic catalogue |
| Owning and receiving teams | Delivery Lead packages artifacts and rehearses recovery. Search Operations receives the service after the acceptance conditions are logged. |
| Technical dependencies | Java 21-compatible application tested on OpenJDK 25, pinned Radixor core, versioned synthetic dictionary, active corpus and separately staged backup |
| Interfaces | Search request, health response and read-only inventory. The rehearsal listened only on loopback. |
| Proposed objective | 99% of scheduled health probes per seven-day pilot must return HTTP 200 and report the full expected record count. An engineer has 45 minutes for a verified lab restore. The probe objective and drill limit are proposed conditions. |

```mermaid
flowchart LR
 Operator[Receiving operator] --> Probe[Health and inventory probes]
 Probe --> Java[Loopback Java search service]
 Java --> Core[Pinned Radixor and synthetic dictionary]
 Java --> Active[Active corpus]
 Backup[Separate staged corpus copy] --> Active
```

The backup arrow represents the exercised recovery action. The service reads the active corpus per request, so replacing it restores service without a process restart.

## Support drill and observed signals

| Gate | Expected | Observed |
| --- | --- | --- |
| Preflight health | HTTP 200 with 20 records | 200, 20 |
| Remove test active copy | HTTP 503 with corpus-unavailable reason | 503, corpus unavailable |
| Restore exact staged copy | HTTP 200 again | 200, 20 |
| Reconcile inventory | Exact set of 20 synthetic fixture IDs and matching corpus bytes | 20 of 20, no extra or absent IDs, byte-identical |

The paired failure and recovery signals were actual local requests. The harness measured approximately 3 ms from removal through inventory reconciliation. That figure excludes human response, packaging and persistent storage. The drill establishes the restore mechanism under a synthetic workload and does not establish a production RTO.

## Operator instructions and escalation

Start with the exact packaged core, Java search class, dictionary, expected manifest and backup. Confirm that the health interface reports 20 and record the process identity and start time. If health returns corpus unavailable, confirm the active location and page the Delivery Lead through the Search Operations incident queue. Preserve the failing copy when present. Restore from the separately verified backup to the expected active location. Repeat health and compare the inventory's identifier set with the backup manifest. Require byte equivalence and one known-title smoke query before concluding service recovery.

If the restore exceeds the 45-minute exercise allowance or the ID inventory remains incomplete, keep service acceptance pending and ask the Delivery Lead to stage a fresh valid copy. Record the impact, expected and actual inventories, elapsed time and responder. A clean health response without an exact inventory comparison is insufficient for this transfer.

## Hosting variants and open conditions

The local Java service demonstrates a VM-style isolated process with a filesystem copy. An alternative container deployment needs a persistent volume outside the writable image, verified start and restart semantics, and a health route wired to the receiving platform. A managed platform needs replacement-instance retrieval, retention evidence and a tested route to platform support. In both alternatives, the same health and data reconciliation criteria apply.

The Receiving Service Owner should ask an operator who did not author the runbook to repeat the recovery before operational transfer. The Platform Owner owns persistent backup and alert delivery. The receiving team owns escalation rehearsal and future objective measurement. The synthetic health check exercised a detectable failure signal. External paging and production readiness remain open.

[Download the standalone decision pack as HTML](service-acceptance.html).
