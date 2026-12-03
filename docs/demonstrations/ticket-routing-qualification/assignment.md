# Assignment and inputs

## Assignment

Advise the Service Operations Owner whether an offline ticket classifier can enter a supervised pilot and which classes may be assisted. Compare it with keyword rules on the same qualification rows and keep manual control of routing.

## Inputs

| Input | What it supplies |
| --- | --- |
| `tickets.csv` | Contains six labelled training rows and six smoke-test rows for billing, access and performance. An isolated model author receives only the training subset. |
| `qualification-tickets.csv` | Contains 36 synthetic evaluation rows with 12 truth labels per class. Score them after the candidate, keyword baseline and abstention rule have been frozen. |
| `criteria.json` and `decision-context.md` | Require 80% precision, 65% recall and 12 truth rows per enabled class. Ties and zero scores are handled by the frozen abstention rule. |

## Expected output and scope

Publish class-level counts, precision, recall and coverage, then specify fallback, oversight and stop conditions. A class that misses a threshold remains human-routed. Synthetic evaluation supports an exercise disposition without proving live performance. See the [product](product.md).

## Source material

The [bundled project and its START.md](https://github.com/leogalambos/JAI/tree/5d96e2cd52bdab8eaa034022f76adc507d5e7312/.ai/runtime/demo/projects/ticket-triage-ai-lab) provide the original scenario and files. The prepared baseline matched those materials.
