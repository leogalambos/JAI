# Assignment and inputs

## Assignment

Prepare an access dossier for the purchasing Service Owner. Compare each request with the requester’s entitlements, then exercise the temporary read-only grant and refer the leaver’s unresolved approval entitlement.

## Inputs

| Input | What it supplies |
| --- | --- |
| `subjects.csv`, `grants.csv` and `identity-baseline.sql` | Identify active users and the leaver, provide the starting grants and initialise the disposable SQLite tenant. Reconcile the SQL state with the export first. |
| `requests.csv` and `policy.json` | Supply the incompatible purchase approval request, emergency administrator request, leaver removal request and eight-hour purchase-status read request, along with role conflict and approval policy. |
| `role-rules.md`, `review-scope.md` and `decision-context.md` | Separate service-owner decisions, IAM execution and independent certification. Privileged access is outside the ordinary path. |

## Expected output and scope

Show why the combined purchasing role is refused, distinguish expiry from observed grant removal and report the last observation of leaver access. The temporary grant and removal are exercised on a disposable database. Actual leaver revocation and live access decisions require their accountable owners. See the [product](product.md).

## Source material

The [bundled project and its START.md](https://github.com/leogalambos/JAI/tree/5d96e2cd52bdab8eaa034022f76adc507d5e7312/.ai/runtime/demo/projects/access-review-lab) provide the original scenario and files. The prepared baseline matched those materials.
