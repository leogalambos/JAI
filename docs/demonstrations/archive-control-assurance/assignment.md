# Assignment and inputs

## Assignment

Decide which archive controls can be closed on observed evidence, which need corrective work and which depend on a qualified interpretation. Give the Control Owner a requirement-to-control-to-evidence map with named owners.

## Inputs

| Input | What it supplies |
| --- | --- |
| `scope.json`, `obligation-text.md` and `legal-interpretation.md` | Define the fictional request archive and record the unresolved applicability question. Compare storage limitation and control evaluation with [GDPR Articles 5 and 32](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/). |
| `control-map.csv` and `current-controls.csv` | Identify the retention schedule, access audit and verification evidence expected from the Records Owner, Platform Owner and Assurance Lead. Planned or pending work cannot close a control. |
| Added SQLite test records | Use three records aged 29, 30 and 45 days, with the oldest on hold. The 30-day threshold is a fictional policy setting. |

## Expected output and scope

Verify that the selection finds the record at the threshold and preserves the younger and held records. The query selects candidates without deleting them. Keep legal applicability, the approved retention schedule and operational control effectiveness open. See the [product](product.md).

## Source material

The [bundled project and its START.md](https://github.com/leogalambos/JAI/tree/5d96e2cd52bdab8eaa034022f76adc507d5e7312/.ai/runtime/demo/projects/regulatory-change-lab) provide the original scenario and files. The prepared baseline matched those materials.
