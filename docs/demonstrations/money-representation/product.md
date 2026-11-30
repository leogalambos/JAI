# Experiment and trial decision

**Disposition.** The registered experiment completed and a separate analyst reconstructed its main results. Integer cents is the preferred candidate for a possible future trial. Decimal stays available where the service needs greater precision or different currency scales. The run left the existing application default in place.

## Decision and method

The exercise compared float, Decimal and integer cents for the billing fixture’s core arithmetic. Each representation performed an equivalent invoice calculation. The input preparation step converted the same euro strings to the three native representations. Each timed kernel multiplied every unit price by its quantity, summed the line totals, applied the same discount condition and returned an integer number of cents.

The code and README describe different discount boundaries. The experiment preserved the implementation’s strict rule, applying 5 percent only when the subtotal exceeded €1,000. The operator chose half-even rounding for the experiment. At an exact halfway point, the nearest even number of cents wins. The rule made the comparison reproducible and left the application’s intended policy open.

The experiment engineer wrote the plan before the prototype and the parent recorded its digest. The plan fixed the expected values, exactness criterion, order and size of samples, runtime details to capture, and the implementation and measurement time-box. The digest matched again after the run. A separate research analyst assessed the evidence against that sealed plan.

## Exactness

The oracle parsed the original prices into exact rational values. It carried out the threshold comparison and discount with exact arithmetic and rounded the rational cent result. Its outputs matched the expected values fixed in the plan. Each representation needed ten matches out of ten.

| Registered case | Example condition | Expected cents | Float / Decimal / cents |
| --- | --- | ---: | --- |
| Empty | No lines | 0 | All matched |
| Addition | €0.10 plus €0.20 | 30 | All matched |
| Quantities | 3 × €0.19 and 2 × €1.15 | 287 | All matched |
| Below threshold | €999.99 subtotal | 99,999 | All matched |
| At threshold | €1,000 subtotal | 100,000 | All matched |
| Above threshold | €1,000.01 subtotal | 95,001 | All matched |
| Half cent with odd lower cent | €1,000.10 subtotal | 95,010 | All matched |
| Half cent with even lower cent | €1,000.30 subtotal | 95,028 | All matched |
| Multiple discounted lines | 2 × €500 and 3 × €0.05 | 95,014 | All matched |
| Larger invoice | 2 × €98,765.43 and 7 × €0.01 | 18,765,438 | All matched |

Float produced a native intermediate above the exact €0.30 subtotal by 1/22,517,998,136,852,480 euro. Decimal and integer cents had zero drift on this probe. All three returned 30 cents at the boundary the caller would observe. The anticipated observable float mismatch did not occur in either registered half-cent case. The tiny corpus therefore supports the narrower conclusion that representation drift and incorrect final-cent output can be separate observations.

The Decimal kernel parsed text directly, used a local precision context and explicitly quantized to cents. The cents kernel used integer quotient and remainder to implement the half-even discount. The float kernel used Python rounding and converted the rounded display to a cent count. Each reached the same observable cent result on this corpus. Other input scales and operation sequences still need testing.

## Timing

The run used CPython 3.14.10 on Linux x86-64 and one process. Each representation warmed up for 200 corpus passes. Each timed sample covered 1,000 passes over the nine nonempty invoices. The run rotated ordering across nine repetitions, producing 27 positive samples. Input parsing, warm-up, oracle computation and writing evidence were outside the timed region. Kernel result conversion remained inside it.

| Representation | Median nanoseconds per invoice | Sample minimum–maximum |
| --- | ---: | ---: |
| Float | 975.6 | 970.9–1,680.0 |
| Decimal | 1,068.0 | 1,062.8–1,904.7 |
| Integer cents | 285.7 | 283.2–490.0 |

Integer cents was fastest on the tested kernels. Float included conversion from its rounded display. Decimal included quantization. Integer cents included the arithmetic needed for the equivalent percentage and tie policy. The ranking is therefore for the tested end-to-end computation of cents on these inputs, with setup excluded. The run measured no API, persistence or multi-process load.

The analyst observed that the last repetition slowed all three series. Host scheduling and other ambient causes were uncontrolled. The ranges show the observed variation. A later performance assessment should use representative invoice sizes and record the costs of exchanging representations at service boundaries.

## Independent assessment and disposition

The analyst checked the sealed hash, independently reconstructed the expected outcomes from the registered prices, checked the 30 raw outcomes and confirmed all 27 samples followed the prescribed interleave. The analyst recomputed the before-rounding drift and the timing aggregates. The chosen evidence supports a feasible, bounded trial of integer cents when two-decimal inputs and rounding rules are confirmed. It leaves room for Decimal where the domain requires more scale.

The operator selected that disposition. No trial began. The application default and business contract were outside the experiment’s decision authority. A service owner must confirm the discount threshold and the rounding policy before selecting implementation work. The receiving engineer would also need realistic signed and boundary inputs, persistence and API round trips, and a workload appropriate to the service before proposing an application change.

A future trial should establish which currencies and input scales matter and document where rounding occurs. Validate all candidates against the same approved policy before comparing runtime cost. Include values immediately around the threshold and ties in both directions, then confirm that serialized values can complete a round trip without drift in the contractual cent result.

The primary language references describe [binary floating-point behavior](https://docs.python.org/3.14/tutorial/floatingpoint.html), [Decimal arithmetic](https://docs.python.org/3.14/library/decimal.html), [Python numeric types](https://docs.python.org/3.14/builtins/stdtypes.html#numeric-types-int-float-complex) and [timing measurement](https://docs.python.org/3.14/library/timeit.html). The observed results come from this experiment. See the [operator interaction](interaction.md) and [executive summary](summary.md).
