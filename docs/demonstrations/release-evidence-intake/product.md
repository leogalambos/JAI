# Candidate evidence gate decision

## Decision for the Release Control Owner

Admit a report into the local evidence record when its candidate identifier matches exactly, its supplied integrity result is intact, and its age is within the inclusive 24-hour window. A report admissible to this gate can be considered by a later release decision. A report bound to a different candidate belongs in neither this candidate's assurance record nor its release decision. Missing or invalid inputs require a hold and a replacement from the evidence owner.

## Protected workflow and evidence contract

`Exact candidate and policy → report binding → supplied integrity → age at assessment → admit to evidence or hold → scoped release decision`

The four checks answer separate questions. Record the candidate identifier, policy revision, assessment time, issue-time basis, integrity result, decision and reason for each evaluation. The exercise derives example issue times from supplied ages and a fixed UTC clock. A later real integration needs trusted issue timestamps, a binding to the immutable artifact digest and independent verification of report provenance. The synthetic CSV only supplies an integrity status.

| Submitted case | Age (h) | Exact match | Supplied integrity | Observed result and next owner |
| --- | ---: | --- | --- | --- |
| Eligible example | 1 | Yes | Intact | Admit. Release Control records the receipt. |
| Age boundary | 24 | Yes | Intact | Admit. Release Control preserves inclusive rule in qualification cases. |
| Stale | 99 | Yes | Intact | Hold. Evidence Owner supplies a new report. |
| Wrong candidate | 1 | No | Intact | Hold. Evidence Owner submits one bound to the exact candidate. |
| Failed integrity | 1 | Yes | Failed | Hold. Supply-chain assurance investigates and validates a replacement. |
| Missing | — | — | — | Hold. Release Control checks the required evidence item is present. |

## Qualification and owner handoff

The Release Control Owner adopts the replayable offline decision cases as qualification evidence for the intake design. The Delivery Engineer establishes the immutable binding and verifies the protected stage cannot promote while any required evidence gate is held. The Security Evidence Owner obtains attributable scanner evidence from the approved collection process and separately assesses the detector scope and findings. The Change Authority can then make an explicit promoted-or-held decision against the complete release record. There was no scanner execution or promotion in this run.

[Standalone HTML decision pack](decision-pack.html)
