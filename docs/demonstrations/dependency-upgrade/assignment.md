# Assignment and inputs

## Assignment

Advise the Application Owner whether to advance the local parser upgrade, defer it or investigate a replacement. Reconcile the application and backup image separately so an upgraded candidate does not obscure residual exposure.

## Inputs

| Input | What it supplies |
| --- | --- |
| `advisory.json` and `inventory.csv` | Map the synthetic advisory to two assets that list parser version 1.2, a Java service and its backup image. |
| `compatibility.csv` and the lab JARs | Define ordinary single and delimited input cases. Two harmless local builds represent versions 1.2 and 1.3. Intentionally load the old artifact once to verify stale-version rejection. |
| `decision-context.md` | Defines the Application Owner’s disposition and the need for a separate backup and restore plan. |

## Expected output and scope

Show the exact version loaded, compatibility results and the remaining component exposure by asset. Record what the Image Owner needs to verify before restoring the old backup. The exercise uses synthetic advisory data and tests ordinary compatibility without reproducing a vulnerability. See the [product](product.md).

## Source material

Use the synthetic advisory, two inventory rows and ordinary compatibility examples. [Bundled baseline and START.md](https://github.com/leogalambos/JAI/tree/5d96e2cd52bdab8eaa034022f76adc507d5e7312/.ai/runtime/demo/projects/dependency-remediation-lab). The prepared project matched the baseline.

This exercise adds two harmless Java parser builds with the same public token-count contract. The [CycloneDX SBOM guidance](https://cyclonedx.org/capabilities/sbom/) supplies context for keeping component inventory separate from runtime evidence.
