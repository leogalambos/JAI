# Assignment and inputs

## Assignment

Advise the Portfolio Committee which eligible demands to fund, defer or redirect under separate limits of €100,000 and 85 staff-days. Compare feasible combinations, respect prerequisites and show when the recommendation would change.

## Inputs

| Input | What it supplies |
| --- | --- |
| `portfolio.csv` | Supplies costs, effort, benefit scores and prerequisites for the scored shortlist. D1 depends on D2. D4 requires eligibility review. |
| `constraints.json` and `decision-context.md` | Set the budget and capacity ceilings, require eligibility, ownership and reviewed estimates, and specify a 15% effort stress. |
| `demand-register.csv`, `capacity.md` and `strategy.md` | Give the older intake context, including a 25-day capacity reference. The exercise committee selects the scored register and explicit 85-day constraint for this scenario. Use the older figure as an alternative if it proves current. |

## Expected output and scope

Provide a decision and editable comparison showing spend, staff-days, remaining capacity, dependencies and next owners. Increase the largest demand in each compared portfolio by 15%, rounded up to whole staff-days. Treat the dispositions as exercise decisions. See the [product](product.md).

## Source material

The [bundled project and its START.md](https://github.com/leogalambos/JAI/tree/5d96e2cd52bdab8eaa034022f76adc507d5e7312/.ai/runtime/demo/projects/demand-funding-lab) provide the original scenario and files. The prepared baseline matched those materials.
