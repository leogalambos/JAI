# Search latency decision paper

[Download the standalone HTML](decision-pack.html) or the [PDF decision paper](decision-paper.pdf). The [operations handout](operations.md) is also available as [standalone HTML](operations-handout.html).

## Requested decision

The Search Service Owner should choose a **production-representative replay in staging**, conditional on a representative approved traffic sample and reproducible instrumentation. The Performance Engineering Lead can use up to six of the ten available engineering hours. The Change Coordinator preserves the 45-minute window for later decisions. The recommendation grants no live traffic exposure.

| Option | Cost and constraints | Disposition |
| --- | --- | --- |
| Keep baseline and defer | No allocation this cycle | Use if the approved traffic sample or instrumentation is unavailable |
| Staging replay | Up to six engineering hours | Recommend to measure median, p95, error rate and relevance on one traffic population |
| Request reversible canary | Up to ten hours, ≤ 5% traffic, named rollback owner and live monitoring | Hold until the owner sets thresholds against current SLOs and the change authority approves |

## Claim and evidence register

| Cohort | Observations per arm | Baseline median ms | Candidate median ms | Difference ms | Relative reduction |
| --- | ---: | ---: | ---: | ---: | ---: |
| E1 | 20 | 83 | 65 | −18 | 21.69% |
| E2 | 20 | 92 | 75 | −17 | 18.48% |

Claim C1 is a descriptive comparison of supplied cohort medians. Each reduction divides the difference by its own baseline. The medians are from a synthetic source table. No raw latency, uncertainty interval, p95, traffic relevance, errors or production-effect estimate is established.

## Reader handoff and publication controls

The Performance Engineering Lead collects representative traces and reports median, p95, error rate and relevance for the same population. The Search Service Owner calibrates acceptance and stop thresholds before any canary request. The Change Coordinator escalates missing monitoring or rollback ownership.

The decision paper is the sponsor view. The operations handout gives the engineering lead the test sequence and receiving evidence. The Markdown is the candidate semantic master for this exercise. Published HTML and PDF are editorial lab renderings. The installed file QA accepted the PDF. The editorial HTML lacks the native semantic-lineage marker and failed that installed check. Formal profile approval and the native registered snapshot remain open.
