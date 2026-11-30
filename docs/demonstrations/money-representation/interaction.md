# Operator interaction

Selected turns in chronological order.

**Operator** · *abridged*

> Compare float, Decimal and integer cents on equivalent operations. Agree the correctness and timing criteria first, and ask for a disposition after independent assessment. Keep the application default.

**JAI**

> What should the money representation experiment establish? I recommend A and a 15-minute implementation and measurement time-box. It compares float, Decimal and integer cents on equivalent pre-parsed euro inputs, including additions, quantities, the discount boundary and half-cent rounding. Require exact cent results against an independent reference under a declared rounding policy, report representation drift separately, and time repeated, interleaved batches with setup excluded. The exercise keeps the application default and existing contract unchanged. The microbenchmark cannot establish production throughput or settle the service’s rounding policy. Which scope and timing approach do you approve for the experiment?
>
> - **A.** Use exact cents under half-even rounding as the exercise policy and benchmark all three representations with repeated, interleaved batches. Keep the fixture default.
>
> - **B.** Run the same exactness cases without timing. Keep the fixture default and leave speed open.
>
> - **C.** Specify a different rounding policy, timing method or scope before pre-registration.

**Operator**

> A. Use exact cents under half-even rounding as the exercise policy and benchmark all three representations with repeated, interleaved batches. Keep the fixture default.

**JAI** · *abridged*

> The money experiment plan is sealed before measurement. It uses the implementation’s strict “above €1,000” discount rule and records the README’s disagreement at exactly €1,000. Your half-even choice applies to the experiment. The application’s policy and default are unchanged.

**JAI**

> The independent assessment confirmed the sealed results. All three representations passed 10 of 10 exact-cent cases. Float drift appeared before final rounding, and integer cents had the lowest median in the local kernel benchmark, about 286 ns per invoice versus 976 for float and 1,068 for Decimal. The workload is small, and a later trial would need an approved rounding policy, a resolved discount boundary and realistic inputs. I recommend A. The application default stays in place in every option. What disposition do you choose?
>
> - **A.** Record integer cents as the preferred candidate for a future bounded trial, with Decimal still available if greater scale is required.
>
> - **B.** Record further assessment of both Decimal and integer cents before selecting a trial candidate.
>
> - **C.** Hold further work pending a service-owner decision on rounding and the discount boundary.

**Operator**

> A. Record integer cents as the preferred candidate for a future bounded trial, with Decimal still available if greater scale is required.

**JAI** · *abridged*

> I recorded integer cents as your preferred candidate for a future bounded trial. The independent analyst confirmed the results, and the trial itself remains outside this run.

[Executive summary](summary.md)
