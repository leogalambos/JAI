# Pilot decision and model card

[Download the standalone HTML](decision-pack.html).

## Pilot decision

The Service Operations Owner should keep routing **manual**. Candidate predictions may be recorded only in isolated, non-production shadow mode. No class meets the preset minimum 80% precision and 65% recall with at least 12 truth examples. A preliminary inventory exposed labels to the evaluator. For the reported evaluation, an isolated candidate author received only the six labelled training rows and froze the candidate, rules and abstention policy before the evaluator scored the 36 qualification cases. No assisted routing was enabled.

| Candidate class | True positives | Predicted | Truth | Precision | Recall |
| --- | ---: | ---: | ---: | ---: | ---: |
| Access | 2 | 2 | 12 | 100% | 16.7% |
| Billing | 5 | 7 | 12 | 71.4% | 41.7% |
| Performance | 4 | 5 | 12 | 80.0% | 33.3% |

The candidate produced 14 unique-score predictions out of 36 and abstained on 22. The keyword comparison produced 18 predictions and abstained on 18. Its per-class precision was 80%, 63.6% and 100% in table order, with respective recall of 33.3%, 58.3% and 16.7%. Strong precision on a small number of suggestions did not meet the recall requirement. Actual routing coverage was zero because every disposition remained human-owned.

## Model card

The candidate builds per-class word sets from six training rows and removes stop words and cross-class tokens. A ticket is scored by the number of matched distinct words. Ties and zero matches abstain. The baseline uses a short manually chosen vocabulary for each class. Both were saved before execution of the qualification pass. Six separate fixture cases are smoke inputs. The 36 synthetic cases provide equal truth support per class but no evidence of real queue mix, language drift or override frequency.

Use the pilot only to inspect offline error cases. An operator owns the fallback queue. Stop shadow capture if outputs reach the live router, human queue ownership is missing or private ticket content enters the fixture. Return to manual-only intake by disabling the shadow side output. Require a new blinded assessment after any model revision, acceptable per-class precision and recall and demonstrated oversight before reconsidering assisted routing. Human oversight and deployment-context measurement are addressed in the [NIST AI RMF Core](https://airc.nist.gov/airmf-resources/airmf/5-sec-core/).
