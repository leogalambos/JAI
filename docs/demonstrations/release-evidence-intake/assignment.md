# Assignment and inputs

## Assignment

Qualify an offline intake gate for security reports bound to one exact release candidate. Give the Release Control Owner an admissibility decision and a distinct reason for every held report.

## Inputs

| Input | What it supplies |
| --- | --- |
| `candidate.json` and `policy.json` | Identify the candidate and the inclusive 24-hour age window, exact candidate binding and required integrity status. |
| `reports.csv` and added cases | Supply eligible, stale, wrong-candidate and failed-integrity reports. The exercise adds a 24-hour boundary case and a missing report, evaluated against a fixed UTC clock. |
| `decision-context.md` | Defines the evidence decision and separates report intake from candidate promotion. |

## Expected output and scope

Record candidate, policy, age, integrity and the admit-or-hold reason per case. Hand any missing or invalid report back to its owner. Integrity is a supplied fixture value. The exercise does not execute a scanner, establish detector coverage or promote a release. See the [product](product.md).

## Source material

Use the fictional release candidate, intake policy and supplied report cases. [Bundled baseline and START.md](https://github.com/leogalambos/JAI/tree/5d96e2cd52bdab8eaa034022f76adc507d5e7312/.ai/runtime/demo/projects/dast-evidence-pipeline-lab). The prepared project matched the baseline.

The exercise adds a fixed clock, a report at the inclusive policy boundary and a missing-report case. The supplied integrity status is an input. General software release practice is described in the [NIST Secure Software Development Framework](https://csrc.nist.gov/pubs/sp/800/218/final).
