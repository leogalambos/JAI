# Search product and release decision

## Decision for the Product Sponsor

**Recommend an isolated pilot of title search with task refinement and actionable empty results.** Three controlled tasks pass their proposed acceptance checks on 20 synthetic records. Publish the release candidate scope for lab use under the Delivery Lead. Retain the plain substring lookup as a lab rollback and validate user comprehension before expanding deployment.

| Option | Scope and trade-off | Decision |
| --- | --- | --- |
| Plain substring lookup | Known exact titles work. Refinement and empty-result recovery remain weak. | Keep available for rollback. |
| Stem-aware refinement and empty guidance | Takes the three requested tasks through the same service and supports targeted refinement. Uses a tiny versioned synthetic model. | Advance to an isolated pilot, subject to routine technical and user review. |
| Broader search release | Requires representative content, accessibility review and production telemetry. | Defer pending owner and evidence. |

## Requirements and observed acceptance

The task briefs stand in for fictional user research. The workflow recorded a baseline on the same corpus and clear outcomes before comparing modes. No actual user study was conducted.

| Need and query | Acceptance criterion | Baseline | Observed pilot |
| --- | --- | --- | --- |
| Find a known title, “Service restore checklist” | S04 first | S04 | S04 |
| Refine a broad result, “checklist”, then “restoring” | Reduce the list to S04 | Six hits, including S04 | One hit, S04 |
| Recover from “quartz taxonomy” | No false matches and actionable reset guidance | Empty response | Clear the query or try a shorter term |

```mermaid
flowchart LR
 Q[Enter title or topic] --> B[Inspect matches]
 B -->|Too many| R[Refine with another term]
 B -->|Empty| E[Clear query or try a shorter term]
 R --> K[Confirm known record]
 E --> Q
```

The Java 21-compatible application was compiled and run on OpenJDK 25. The application uses a locally built jar from the pinned Radixor source for token normalization in the pilot. With the fixture dictionary, “restoring” maps to “restore” before matching. The application leaves unlisted tokens intact. The exercise deliberately used an isolated plain-text HTTP interface. The search baseline used substring matching and did not implement refinement.

## Build, telemetry and operator handoff

The isolated package consists of the Java search class, exact Radixor core, 20-record versioned corpus and three-line dictionary. Health and inventory endpoints expose service readiness. The local harness records query scenario, mode, response code, observed result and monotonic elapsed milliseconds. The first request includes local startup effects. Six requests are insufficient to establish throughput, a latency percentile or user effort.

The Release Engineer starts the isolated candidate with the exact artifacts and first verifies the inventory. Then run the three acceptance requests, checking exact results in the table. Stop after any unexpected hit, missing reset guidance, incomplete inventory or health failure. Return to baseline mode, repeat the known-title query, and keep the wider rollout held. The Product Manager owns pilot scope and collects feedback on whether people understand refinement and recovery. Accessibility, usage among real users, language coverage and live release authority remain open.

The two-day exercise allowance was a planning constraint. This result preserves the full corpus and demonstrates one bounded product increment without claiming a deployed production service or a measured user benefit.

[Download the standalone decision pack as HTML](product-release-decision.html).
