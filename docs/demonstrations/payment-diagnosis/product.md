# Diagnosis and correction gate

**Disposition.** The independent analyst confirmed a cause in the demonstration fixture. The installed analysis validator accepted the evidence record and the defect ledger contains an open finding. The operator preserved the existing 100 ms deadline and left the behavioral correction blocked.

## Symptoms and evidence boundary

Invoice-service includes a demo payment gateway that approves a charge after a variable delay. The payment wrapper submits the call to a worker pool and waits for the result. The tracked test expects the wrapper to approve the demo charge. The exercise investigated why that expectation sometimes fails. It used a local fixture, a seeded history and a direct gateway call as a comparison. No payment provider, customer records or transaction logs were used.

The analyst ran the short reproduction command 30 times. In 10 runs the wrapper returned a decline even though the gateway always approves. The repeated-command elapsed times ranged from 56 to 180 ms, with a median of 101 ms. Those times include the local command's overhead. They are separate from the controlled check of the 100 ms wait. The observed 10 of 30 applies to this sample of fixture runs. Customer impact is unknown.

## Three comparisons

### Seeded history

The first payment implementation introduced the gateway, wrapper and test together. Its parent contained neither the payment source nor the payment test. The analyst checked the payment source and found it unchanged from that first introduction to the current prepared fixture. A disposable checkout of the first payment version produced the same observed outcomes under controlled ordering.

This establishes the earliest available implementation exhibiting the defect. The fixture offers no earlier working payment implementation to use as a good endpoint for a behavioral bisect. The operator explicitly asked to preserve that gap. The automated validator accepted the analyst's submitted historical comparison with that limitation intact.

### Working analogue

The direct demo gateway returns approval when called on its own. The analyst controlled its selected delay so the same synthetic approval completed at 120 ms. The direct gateway still returned approval. The wrapper, with its existing deadline, returned a decline for an approval scheduled at the same time. The comparison separates the gateway result from the wrapper’s deadline classification. It establishes behavior for the demo gateway only.

### Controlled order

The deterministic harness substituted controlled completion order and captured the time supplied to the future. It exercised the existing wrapper with three cases on both current fixture and earliest payment implementation.

| Case | Completion | Wrapper observation | Gateway outcome |
| --- | --- | --- | --- |
| Early approval | 80 ms | Approval | Approved |
| Late approval | 120 ms | Decline at the 100 ms deadline | Approved after the deadline |
| Early genuine decline | 80 ms | Decline | Declined |

The synthetic timing runs remove the variability in the real fixture’s delay sampling. They show which response the wrapper produces for the given event order. The earlier repeated-command series establishes the observable intermittency without establishing a production failure rate. Together the two methods distinguish the cause from the exact fraction observed in one sample.

## Confirmed high-severity finding

The timeout handler in `app/payments.py`, line 36 at the reviewed baseline, maps the future timeout to the ordinary `declined` value. The deadline says that an answer is unavailable at the time the caller stops waiting. A completed gateway decline is an explicit business result. The wrapper reports the same value in both cases.

The analyst evaluated the gateway itself and the wrapper’s handling of the future. The direct gateway comparison and the controlled late-approval case support the deadline-classification cause. The early genuine decline shows that the decline path remains meaningful and gives a separate case for future correction testing.

JAI validated the diagnosis using the installed JAI tool and entered the located defect through the supported findings command. The validator checks that the analysis includes comparative evidence, a confirmed cause and a proposed fix and regression. Its success refers to the submitted diagnosis. The exercise did not apply a behavior change or run a post-fix regression.

## Correction decision

The wrapper’s documented interface offers approval and decline. At the existing deadline a late result can still be unknown. Returning an accurate distinct outcome would require a contract decision because callers would receive a new status or exception. Reconciliation would require provider outcomes, request identity and duplicate-charge protections that the local fixture cannot establish.

The operator chose to preserve the deadline, retain the deterministic reproduction, and leave the correction blocked. A separate characterization-only change was offered and remained unselected. The controlled reproduction stays available as exercise evidence. No patch was made, so there was no development review or verification of a changed implementation.

| Evidence or decision still needed | Accountable role | Consequence |
| --- | --- | --- |
| Meaning and interface for deadline expiry | Payment contract owner | Determines whether callers can represent an unknown result while preserving the deadline. |
| Provider result and duplicate-charge evidence | Payment integration owner | Required to assess a reconciliation design and safe recovery behavior. |
| Customer impact | Incident or service owner | Needed to estimate prevalence and impact outside the local fixture. |
| Regression and independent review of an authorized correction | Receiving engineer and independent reviewer | Required to verify early approval, genuine decline and late completion after a scoped change. |

A future regression should control the future’s completion in relation to the deadline. Specify which result the caller receives at 80 ms and how the interface reports the state at 100 ms if the gateway has yet to respond. Keep the genuine decline as a separate control. Run the same cases against the baseline and the corrected implementation before seeking independent verification.

The artifact is a validated local diagnosis and a record of the gate, with the timeout unchanged. [Read the operator's choice](interaction.md) or [return to the executive summary](summary.md).
