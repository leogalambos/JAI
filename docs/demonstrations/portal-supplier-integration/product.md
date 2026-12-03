# Service integration pack

[Download the standalone HTML pack](service-integration-pack.html) with the decision, operating model and restoration evidence.

## Restoration decision

**To the Service Integrator.** Own the incident and convene identity, hosting and the portal team on a shared incident bridge. Keep the incident open until customer-side sign-in works through the affected route and the handoffs are acknowledged. The Service Integrator coordinates mitigation. The Service Owner accepts the integrated service after review of live evidence.

| Option | When to use it |
| --- | --- |
| Joint investigation and controlled alignment | Recommended. The exercise identifies a compatibility problem between the revision issued and the revision accepted. Both suppliers must confirm their side. |
| Refer to one supplier with boundary evidence | Use when the agreed interface identifies one specific deviation and that supplier accepts the corrective action. Keep overall ownership with the Service Integrator. |
| Hold incident closure for missing observations | Use when results disagree, the failing journey cannot be reproduced or a supplier has not acknowledged the change. |

## Dependency and handoff model

| Step | Service Integrator | Identity supplier | Hosting supplier | Portal team |
| --- | --- | --- | --- | --- |
| Detect | Open bridge and set next update | Supply issuer revision and health | Supply receiver revision and health | Supply affected journey and status |
| Isolate | Align observations and assign interface problem | Confirm what was issued | Confirm what was accepted and why a request failed | Correlate supplier rejection with user-visible failure |
| Recover | Coordinate the shared change window | Confirm compatibility for the intended version | Apply the agreed revision and retain rollback | Rerun sign-in across affected routes |
| Close | Record acknowledgements, evidence and residual issues | Confirm issuer stability | Confirm receiver stability | Provide representative results for Service Owner acceptance |

Read each row as a parallel set of handoffs owned by the Service Integrator. The dependency is **portal → identity issuance → hosting acceptance → portal result**. A healthy issuer and receiver still need a compatible interface.

## Service measures

| Boundary | Measure and fixture target | Evidence and follow-up |
| --- | --- | --- |
| Identity OLA | Token issuance success ≥ 99.9% | Identity supplier reports successes over eligible requests. The lab confirmed issuance during sign-in, while its health endpoint only indicated process health. |
| Hosting OLA | Health endpoint success ≥ 99.9% | Hosting supplier reports eligible health probes. A passing health probe did not predict acceptance at the interface. |
| Customer SLA | Completed sign-in ≥ 99.5% | Service Integrator measures completed journeys over eligible attempts and correlates failures with supplier reports. |
| Proposed shared boundary measure | Measure rejected presentations by interface revision and cause | Service Level Manager and both suppliers should agree the contract definition, denominator, timing window and release compatibility criteria. |

These fictional targets operate on different populations. The six local probe results illustrate the coverage gap and do not establish period attainment. Confirming contractual targets or amending obligations requires the relevant owners' decisions.

## Escalation and joint improvement

At detection, the Service Integrator sets the severity, opens one incident record and gives a common time basis to all suppliers. In a proposed tabletop cadence, request acknowledgement by **T+10 minutes** and boundary evidence by **T+20 minutes**. Escalate a missing acknowledgement or disputed ownership to the SIAM Manager while keeping the incident open. Record a named corrective-action owner and a next update time. The cadence is an exercise proposal.

The Problem Manager owns the cross-supplier record for incompatible revisions. The Release Manager should sequence issuer and receiver changes in a shared calendar and require a compatibility check before a joint release. The Portal Team should add a monitored sign-in journey and include it in rollback criteria. To close, attach the change reference, passing live journey evidence across affected routes and both supplier acknowledgements. Where a route remains untested, the Service Owner receives that gap as an open acceptance condition.
