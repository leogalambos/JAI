# Assignment and inputs

## Assignment

Prepare an investment paper comparing continued manual dispatch, a limited priority-queue pilot and outsourcing. Give the sponsor a three-year comparison, a switching threshold and a plan to measure realised benefits.

## Inputs

| Input | What it supplies |
| --- | --- |
| `options.csv`, `options.md` and `current-costs.md` | Provide setup and annual cost assumptions for each option and an illustrative coordination workload. Keep investment and operating costs separate. |
| `workload.csv` | Defines four task IDs, their complexity and synthetic reference durations. Run the same tasks in input order and in priority order with acknowledgement. |
| `benefits.csv`, `benefit-measures.md` and `decision-context.md` | Identify benefit owners and proposed measures. Resolve the distinction between an acceptance ratio and a rework rate before relying on either in a pilot. |

## Expected output and scope

Reconcile all four IDs in both modes and show how extra queue costs affect the ranking. The lab records local dispatch and acknowledgement events. Modelled savings, human time and actual financial benefit still need representative measurement. See the [product](product.md).

## Source material

The [bundled project and its START.md](https://github.com/leogalambos/JAI/tree/5d96e2cd52bdab8eaa034022f76adc507d5e7312/.ai/runtime/demo/projects/business-case-benefits-lab) provide the original scenario and files. The prepared baseline matched those materials.
