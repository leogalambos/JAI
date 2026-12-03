# Assignment and inputs

## Assignment

Prepare a decision paper for the Search Service Owner and a staging replay handout for Performance Engineering. Compare deferral, representative replay and a reversible canary using the same evidence and planning constraints.

## Inputs

| Input | What it supplies |
| --- | --- |
| `article.md` and `claims.csv` | Supply the fictional article and the traceable claim that both cohorts report lower candidate medians. |
| `measurements.csv` | Supplies cohort identifiers, per-arm sample counts and median latency in milliseconds. Use within-cohort comparisons. Raw observations, p95, error rate and relevance are absent. |
| `brief.json` | Defines the audience, decision options, ten available engineering hours, a 45-minute change window and the conditions for a live canary. |

## Expected output and scope

Give each option a disposition and state what would change it. Name who must collect representative replay data and who owns live stop and rollback conditions. The products are local drafts. Governed publication requires a valid semantic snapshot and separate authority. See the [product](product.md).

## Source material

The [bundled project and its START.md](https://github.com/leogalambos/JAI/tree/5d96e2cd52bdab8eaa034022f76adc507d5e7312/.ai/runtime/demo/projects/research-publication-lab) provide the original scenario and files. The prepared baseline matched those materials.
