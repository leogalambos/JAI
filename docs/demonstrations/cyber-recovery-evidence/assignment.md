# Assignment and inputs

## Assignment

Advise the fictional Incident Commander whether a booking service can resume after suspicious sign-in and export reports. Separate the supplied timeline from verified recovery observations and assign unresolved evidence and notification decisions.

## Inputs

| Input | What it supplies |
| --- | --- |
| `incident-brief.md`, `incident-events.csv` and `timeline.csv` | Provide staged sign-in, export initiation and isolation reports. Some timestamps lack a stated zone. Export initiation does not establish a completed transfer. |
| `custody.csv` and `response-authority.md` | Give the custody declaration and receiving roles for incident classification, recovery acceptance and notification. |
| `backup.csv` and adverse copy | Supply the three expected recovery values. The exercise adds an incomplete copy lacking queue depth and a disposable SQLite target. |

## Expected output and scope

Compare restored values with the supplied backup and reject the incomplete copy. A matching stored health value is not a service health probe. Keep real service access, incident classification and any notification decision with their respective owners. See the [product](product.md).

## Source material

Act for the fictional Incident Commander. Use the synthetic supplier sign-in, export and isolation records, the custody declaration and the backup values. [Bundled baseline and START.md](https://github.com/leogalambos/JAI/tree/5d96e2cd52bdab8eaa034022f76adc507d5e7312/.ai/runtime/demo/projects/cyber-incident-lab). The prepared project matched the baseline.

The scenario adds only an incomplete backup case and a disposable SQLite target. For general incident-response context, see [NIST SP 800-61 Rev. 3](https://csrc.nist.gov/pubs/sp/800/61/r3/final).
