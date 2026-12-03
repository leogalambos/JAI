# Assignment and inputs

## Assignment

Give the Exercise Change Manager a staged change decision and rollback checklist. Confirm the baseline, switch to the exact candidate, exercise two consecutive failed checks and verify recovery on the original revision.

## Inputs

| Input | What it supplies |
| --- | --- |
| `routing.csv` and `routing-map.md` | Identify `search-v1` and `search-v2` and their intended primary and secondary routes. Modify only a copied lab route. |
| `policy.json`, `change-request.md` and `rollback-plan.md` | Set local scope, named ownership and the rule that two consecutive failed probes trigger rollback. |
| `probes.csv` and the local adapter | Check reachability, exact version and three expected result records. Exercise a healthy candidate followed by a deliberately degraded profile returning only two records. |

## Expected output and scope

Record the ordered probe results and show that restoration returned both the expected revision and all three records. Production traffic and promotion authority are outside the rehearsal. See the [product](product.md).

## Source material

The [bundled project and its START.md](https://github.com/leogalambos/JAI/tree/5d96e2cd52bdab8eaa034022f76adc507d5e7312/.ai/runtime/demo/projects/production-change-lab) provide the original scenario and files. The prepared baseline matched those materials.
