# Investment paper and benefits workbook

[Download the standalone HTML](decision-pack.html) or the [editable comparison](comparison.csv).

## Investment recommendation

The Investment Sponsor should commission a limited priority-dispatch pilot with a named Operations Lead. Preserve manual dispatch as the fallback. Decide on broader rollout at the fictional day-30 benefits review after checking representative volume, coordination time, rework and any extra operating cost.

| Option | Setup EUR | Annual EUR | Three-year undiscounted EUR |
| --- | ---: | ---: | ---: |
| Manual status quo | 0 | 18,000 | 54,000 |
| Priority queue | 6,000 | 11,000 | 39,000 |
| Outsourced | 4,000 | 15,000 | 49,000 |

The cumulative model uses setup plus three times annual cost. The queue advantage over outsourcing is €10,000. It disappears at extra annual queue cost of €3,333.33 approximately, and reverses above that threshold. The modeled status-quo crossover is €5,000 additional annual queue cost. These are scenario costs and exclude tax, discounting and transition uncertainty. The switching-value method is described in the [HM Treasury Green Book](https://www.gov.uk/government/publications/the-green-book--2/the-green-book-2026).

## Workload and benefits workbook

| Mode | Acknowledgement order | Reconciled IDs |
| --- | --- | ---: |
| Manual | B01 → B02 → B03 → B04 | 4/4 |
| Priority | B03 → B02 → B04 → B01 | 4/4 |

The run recorded opening and acknowledgement timestamps per task on a monotonic clock. The lab confirms order and conservation. Its near-instant acknowledgements measure the dispatcher and cannot support an estimate of human processing time. The 51 baseline minutes are synthetic source values. At illustrative 80 hours per month and €40 per hour, gross coordination capacity is valued at €3,200 per month. A scenario that frees 10% yields eight hours or €320 per month of capacity, with cash savings contingent on a separate staffing or procurement change.

On days 1–30, the Operations Lead records repeated paired coordination minutes at representative workload. The proposed rework metric is reworked records divided by all processed records. The fixture labels its accepted-record ratio “rework rate”. The Quality Lead must resolve that definition before the pilot and retain acceptance rate as a separate measure. The sponsor should hold expansion if reconciliation fails or rework worsens. The pilot decision uses exercise assumptions and commits no budget.
