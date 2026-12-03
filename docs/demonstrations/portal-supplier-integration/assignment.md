# Assignment and inputs

## Assignment

Determine who coordinates recovery when employee sign-in fails across identity and hosting. Reconcile conflicting supplier signals and specify the evidence the Service Integrator needs before closing the incident.

## Inputs

| Input | What it supplies |
| --- | --- |
| `observations.csv` and `handoff-records.csv` | Provide fictional historical sign-in and component health signals plus the unresolved cross-supplier handoff. |
| `service-map.md`, `supplier-obligations.md`, `obligations.csv` and `escalation.json` | Identify the portal dependency, component targets, separate end-to-end sign-in target and incident ownership. |
| Three local endpoints | Exercise identity issuance, hosting acceptance and a portal probe. Run all measurements on one clock while the revisions differ, then align the receiver and repeat. |

## Expected output and scope

Explain why passing component health does not prove a successful journey. Recommend one restoration owner, specify supplier handoffs and name the evidence needed for live acceptance. The lab uses synthetic interface revisions and does not establish period SLA attainment. See the [product](product.md).

## Source material

The [bundled SIAM training project](https://github.com/leogalambos/JAI/tree/5d96e2cd52bdab8eaa034022f76adc507d5e7312/.ai/runtime/demo/projects/siam-multi-supplier-lab) supplies `START.md`, the decision context, timestamped example observations, proposed supplier targets and handoff records. The seven input files were used unchanged. The local rehearsal adds three disposable endpoints and a synthetic interface revision. The supplied observations are fictional incident history.
