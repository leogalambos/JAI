# Staging replay handout

**Receiver.** Performance Engineering Lead. Run only a staging replay after the Search Service Owner confirms the representative workload and its authorised use. The exercise allows up to six engineering hours for this option.

| Sequence | Operator action | Evidence to return |
| --- | --- | --- |
| 1. Prepare | Record the sample scope, baseline and candidate configurations, observation period and reproducible instrumentation. | A traceable input identity and the comparable baseline and candidate setups. |
| 2. Run | Replay the same approved workload under the same observation conditions for both configurations. | Per-arm counts, median and p95 latency, error rate and result relevance for the same population. |
| 3. Reconcile | Compare results and document differences in traffic, instrumentation or configuration. | A comparison with uncertainty and any exclusions. |
| 4. Report | Return the comparison to the Search Service Owner. Hold a canary request until thresholds, live monitoring and rollback ownership are confirmed. | An evidence-backed recommendation and accountable next action. |

The supplied synthetic cohort medians moved from 83 to 65 ms and from 92 to 75 ms. Use these as descriptive context. They supply no production baseline, p95, error rate or relevance evidence. See [the decision paper](product.md).
