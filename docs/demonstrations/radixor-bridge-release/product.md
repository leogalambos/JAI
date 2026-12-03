# Integrated release command pack

## Decision for the integrated release coordinator

**Hold the integrated candidate. Preserve the verified pair for the disposable consumer.** The pinned Bridge builds successfully against its declared dependency, Radixor 1.0.0. When the same Bridge is started with the newer pinned Radixor source build, the consumer fails before its analysis pipeline runs. A switch of either component must preserve an exact verified combination. Do not select the newest candidate by dependency order alone.

## Candidate manifest and compatibility

| Role | Identity | Verification |
| --- | --- | --- |
| Bridge | [Pinned Bridge source](https://github.com/leogalambos/Radixor-Bridge/tree/0e038c2258203f1e57a5b46efa34ef5c0bf07e9b) | Compiled against declared Radixor 1.0.0 and Lucene 10.4.0 |
| Declared core | `org.egothor:radixor:1.0.0` | Downloaded exact Maven coordinate, used as baseline and restored candidate |
| Proposed core | [Pinned Radixor source](https://github.com/leogalambos/Radixor/tree/433f2c24a8dde5cb839d178ffcf1e5e9b32566ff) | Compiled from the exact clean source revision |
| Consumer runtime | Lucene core and analysis-common 10.4.0, OpenJDK 25 | Explicit classpath, one core selected per process |

Each of the four fresh consumer processes loaded the same Bridge and Lucene artifacts. The synthetic input was “running houses” and the token contract required “run, house”. The Bridge uses Lucene's SPI to load a tiny text dictionary. Digests of the resolved jar files were recorded in the run manifest.

| Core selected | Exit | Consumer observation | Gate |
| --- | ---: | --- | --- |
| Declared 1.0.0 | 0 | `[run, house]` | Baseline verified |
| Pinned source build | 1 | `NoSuchFieldError` on `US_UK_PROFI` | Hold |
| Missing core | 1 | `NoClassDefFoundError` | Hold incomplete package |
| Restored declared 1.0.0 | 0 | `[run, house]` | Lab rollback verified |

The [Bridge version catalogue](https://github.com/leogalambos/Radixor-Bridge/blob/0e038c2258203f1e57a5b46efa34ef5c0bf07e9b/gradle/libs.versions.toml) identifies its declared dependencies. The pinned core loader no longer exports the language enum field that this Bridge binary links at initialization. A text dictionary still traverses this initialization path.

## Release and rollback sequence

```mermaid
flowchart LR
 A[Freeze candidate and recovery manifests] --> B[Start isolated Lucene consumer]
 B --> C{Required token result?}
 C -->|Yes| D[Advance to representative consumer qualification]
 C -->|No| E[Restore declared pair and restart]
 E --> F[Verify exact baseline tokens]
```

The proposed 45-minute window reserves minutes 0–10 to verify candidate digests and stage the recoverable pair, minutes 10–20 for a canary, minutes 20–30 for restore if needed, and minutes 30–45 for validation and recording. These allocations are planning inputs. Local subprocess checks establish functionality only.

Shipping the newer core first breaks this pinned consumer. Keeping Bridge on the verified dependency avoids that observed failure. An updated Bridge could move first only after passing with the current core and the proposed core. A jointly updated pair requires coordinated qualification and an atomic switch or independently verified intermediate pairs. At the first startup or token mismatch, stop promotion, restore the previous jar set, restart the consumer and demand exact baseline tokens before closing the rollback.

## Handoff

The Core Owner documents the stable replacement for the missing enum member or compatibility bridge. The Bridge Owner updates the integration and tests both target pairings. The coordinator locks artifact digests and checks candidate and recovery manifests. The receiving operator verifies the canary, stop and recovery commands. Production go/no-go remains open until the intended model artifacts, index compatibility and representative customer queries pass in the target environment.

[Download the standalone decision pack as HTML](release-decision.html).
