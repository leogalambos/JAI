# Dependency exposure and remediation dossier

## Decision for the Application Owner

Advance version 1.3 as the local candidate for the service. Baseline 1.2 and candidate 1.3 each passed both ordinary delimiter-count tests. Loading the old artifact in the candidate check failed with its dedicated version error. Keep production rollout and image closure subject to evidence from their respective owners.

A temporary deferral would keep the application and image exposure open until the approved review point. Replacing the parser is a fallback if representative compatibility later fails. Today the lab evidence supports the bounded upgrade rather than a replacement project. The training advisory is synthetic and provides the exercise mapping only.

## Inventory and runtime delta

| Asset | Starting inventory | Candidate or retained state | Evidence and owner |
| --- | --- | --- | --- |
| Java service | lab-parser 1.2 | Lab candidate resolved and loaded 1.3 | The compiled consumer read the actual loaded JAR manifest. Application Owner records the promoted artifact digest if and when approved. |
| Backup image | lab-parser 1.2 | Inventory still lists 1.2 | Image Owner rebuilds and verifies restore against the intended new component inventory. |

The two rows are the scope of the supplied component inventory. The arithmetic is **2 initially affected**, **1 locally upgraded**, **1 unresolved**. It is an inventory delta for two training assets. The release team should register a complete SBOM from the exact artifacts if adopting this design outside the lab.

## Compatibility and stale-artifact check

| Case | Expected | 1.2 observation | 1.3 observation |
| --- | --- | --- | --- |
| Delimited input | 2 tokens | 2 | 2 |
| Single input | 1 token | 1 | 1 |
| Intentionally stale classpath | 1.3 required | 1.2 identified and rejected | 1.3 identified in the candidate run |

The build produced two versioned local JARs. The consumer compiled against each, used the location of the loaded parser to read its manifest, and checked each ordinary fixture row. That verifies ordinary compatibility and version selection. No vulnerability reproduction or protection claim follows from these observations.

## Residual risk and handoff

The Image Owner keeps the old backup segregated from the normal recovery route until the replacement image passes a restore drill and the independently generated component inventory shows 1.3. Review the open image debt before the next approved release or restore window, whichever comes first. The Application Owner reviews candidate compatibility against representative inputs before promotion and records any approved exception with a named expiry. If representative compatibility fails, hold the upgrade and assign a replacement review.

[Standalone HTML decision pack](decision-pack.html)
