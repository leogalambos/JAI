# Assignment and inputs

## Assignment

Prepare a retirement decision for the Service Owner. Reconcile consumers, retained records and access grants. Show what blocks retirement, how to reverse the route change and what evidence the owner needs for closure. Use fictional training data and disposable services.

## Inputs

Start with [the bundled Service Retirement project](https://github.com/leogalambos/JAI/tree/5d96e2cd52bdab8eaa034022f76adc507d5e7312/.ai/runtime/demo/projects/service-retirement-lab). Read the shipped `START.md`, `inputs/decision-context.md` and the accompanying files in `inputs/`. The rehearsal used the seven input files unchanged. They describe two consumers, two record categories and a replacement whose readiness still needs confirmation.

The two report endpoints, their fixed responses, the events in the archive and the access register are synthetic additions. The requests, listener stop, restart and route checks were observed in the local rehearsal.

### Rehearsal inputs

- `consumers.csv` identifies the two report consumers and their starting routes. C2 still depends on the legacy endpoint.
- `records.csv` distinguishes the retained operational log from the ephemeral cache. `data-obligations.md` records unresolved retention and export conditions.
- `service-state.json` supplies the starting service state and the rollback intent. The exercise adds fixed report responses and a synthetic access register.

## Expected output and scope

Deliver a retirement recommendation, closure pack and acceptance record. Prove that both consumers receive the expected report from the replacement during the temporary stop, then show that restoring C2’s original route works. Track records and remaining grants separately. Permanent shutdown and data disposition require separate authority. See the [product](product.md).
