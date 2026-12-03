# Search quality data product

## Decision for the Data Steward

Allow the clean benchmark slice and the six valid synthetic observations as **lab preview**, with separate metric namespaces. Hold the operational observation feed. Two of eight input rows breached the acceptance rule, so a daily consumer could otherwise interpret incomplete telemetry as a complete refresh.

## Data contract and dictionary

| SQL object | Grain and key | Fields and meaning |
| --- | --- | --- |
| `query_observation` | One accepted observation, keyed by observation ID | Query ID labels the request. Duration is a non-negative integer in ms. Result count is a non-negative integer and zero counts as an observed empty result. |
| `rejected_row` | One rejected source row, keyed by physical input row | Observation ID and machine-readable rejection reason, used for reconciliation. |
| `benchmark_count` | One score per candidate and metric | Correct or evaluated token count from the pinned Java benchmark. |
| `benchmark_quality` | One metric row per candidate | Joined exact-root counts and percentage at three decimals. Only positive denominators and numerators within the denominator are accepted. |
| `synthetic_stem` | One Unicode test token per language | Expected and observed stem for a newly executed local Java fixture. |

```mermaid
flowchart LR
 J[Published Java benchmark counters] --> Q[SQL candidate quality view]
 M[Synthetic query observations] --> V[Validate required values and unique IDs]
 V --> P[Clean preview]
 V --> R[Rejection register and refresh hold]
 S[Local Java Unicode probe] --> T[Synthetic stem check]
```

The three branches use different populations. The quality view measures exact reference-root agreement, the observation preview measures query behavior, and the synthetic probe only establishes Unicode round-trip and expected stemming for three cases.

## Consumer quality report

| Published benchmark candidate | Exact matches | Evaluated tokens | Exact agreement |
| --- | ---: | ---: | ---: |
| Czech Radixor | 56,309 | 56,612 | 99.465% |
| English Radixor | 979,039 | 1,002,414 | 97.668% |
| German Radixor | 308,807 | 333,036 | 92.725% |

Czech independently reconstructs as 56,309 divided by 56,612 times 100. Counts refer to evaluation tokens, not distinct users or queries, and they originate in the pinned [Java benchmark CSV](https://github.com/leogalambos/Radixor/blob/433f2c24a8dde5cb839d178ffcf1e5e9b32566ff/docs/benchmarks/data/java-stemmer-accuracy-2026-09-11.csv). The exercise transformed those records and did not rerun the published benchmark. The local Java probe matched “running → run”, “häuser → haus” and “knihy → kniha” for three deliberately authored dictionary examples.

The six accepted query rows total **357 ms**, or **59.5 ms** mean, with one observed empty result out of six valid requests. One row lacked duration and the second occurrence of an existing observation duplicated its values. Both were rejected. A rejected row does not contribute to any numerator or denominator.

## Steward refresh runbook

1. Confirm the input version, source counts, candidate identifiers and proposed daily refresh cutoff. The Data Engineer owns ingestion. The Data Steward owns the release decision.
2. Run the Java Unicode probe with the pinned core and load the candidate counters, synthetic check and query observations through the versioned SQLite transformation.
3. Reconcile input rows to accepted plus rejected, confirm every published metric has the expected denominator, and emit the rejection register and status. Quarantine the operational feed if any rejection appears.
4. Ask the source owner for a corrected duration and a unique-observation replay. Rerun against the corrected immutable input and hand the preview plus quality status to the consumer only with its scope metadata.
5. The product owner ratifies the daily freshness commitment with the consumer. Repeated missed cutoffs, changed benchmark populations or revised metric definitions require an explicit steward decision. The exercise establishes no production refresh service level.

[Download the standalone decision pack as HTML](quality-product.html).

[Download the benchmark quality view as CSV](radixor-benchmark-quality.csv). The export contains the three public benchmark aggregates.
