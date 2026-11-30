# Money representation experiment

Float, Decimal and integer cents each matched an independent exact oracle on all ten registered invoice cases, including both half-cent probes. Float showed internal representation drift on the addition probe. The reported result still agreed at 30 cents.

The local single-process benchmark measured 27 interleaved samples. Median time per invoice was 975.6 ns for float, 1,068.0 ns for Decimal and 285.7 ns for integer cents. These measurements include each kernel's result-conversion costs. They exclude input preparation and provide no production throughput claim.

The independent analyst checked the plan seal, reconstructed all expected results, and verified the timing order and aggregates. The operator selected integer cents as the preferred future trial candidate and retained Decimal for a possible greater scale. The fixture default remains in place. The service owner still needs to resolve the discount boundary and rounding policy before an application trial.

- **Verified.** All 30 representation results matched the oracle. The independent assessment reconstructed all 27 timing samples’ aggregates and schedule.
- **Observed.** Float drift was detectable before cent rounding. Neither half-cent probe yielded a float mismatch in this run.
- **Selected.** Integer cents is the preferred trial candidate. Decimal remains available for greater scale.
- **Open.** Resolve the discount boundary and rounding policy and verify the realistic workload before changing the application.

[Experiment and trial decision](product.md)
