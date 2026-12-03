# Restoration evidence

## Observed local probes

| Phase | Identity health | Hosting health | Portal sign-in | Hosting interface result |
| --- | ---: | ---: | ---: | ---: |
| Identity v2 and hosting v1 | 200 | 200 | 502 | 422 |
| Identity v2 and hosting v2 | 200 | 200 | 200 | 200 |

Each row groups three sequential requests on one monotonic clock. The synthetic portal asked identity to issue a revision and forwarded it to hosting. Hosting rejected v2 when configured for v1. The portal reported that rejection as a failed sign-in. Only the receiver's expected revision changed between phases. The three historical fixture observations independently describe the same symptom pattern at 08:05 and 08:10. They are illustrative input.

The installed JAI demo command prepared the sources. A local Python rehearsal ran the probes and an independent reviewer repeated the exercise. Elapsed times vary between runs. This exercise covers the cross-supplier disruption path. It leaves live service acceptance, contractual reporting, actual credential validation and production changes open.
