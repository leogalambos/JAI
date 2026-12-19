<!-- SPDX-License-Identifier: BSD-4-Clause -->
<!-- Copyright (c) 2026 Leo Galambos and the Egothor team -->

# Zero Trust transition and reversal

Build a dependency-aware transformation plan using the versioned enterprise baseline and approved target architecture. NIST SP 1800-35 (June 2025) describes illustrative integrations, laboratory demonstrations, incremental implementation and continuing observation. Patterns and demonstrations inform candidate engineering choices; an organisation must establish its own compatibility, evidence, acceptance and authority.

## Roadmap and implementation candidates

Prioritize by business service criticality, exposure and risk, control gaps, technical and organisational dependency, change capacity and reversibility. Link each improvement to a requirement, evidence-backed finding, target policy/control, prerequisite, affected population, accountable role, dependency owner, milestone and estimated resources. Make alternative paths and deferred items explicit. Resolve identity, telemetry, policy and shared infrastructure dependencies before migrating dependent services. Retain the current approved security architecture until its replacement has proven compatible and effective.

Plan across the actual estate:

- Large on-premises environments: use application and zone dependency inventories, reconcile firewall evidence and approved flows, select bounded resources and owners, account for batch cycles, clustered failover, backup, DNS, NTP, directory, certificate and administrative services.
- Hybrid and multi-cloud: reconcile account/tenant/region and on-premises route dependencies, federation, workload identity trust and failure modes, provider-specific enforcement and logging; avoid creating bypass routes through cloud peering or management endpoints.
- Shared infrastructure: identify many-to-one consumers and recovery dependencies, assign owners, test shared-service load and failure conditions, and avoid migrating a shared component before dependent services and reversal paths are ready.
- Production, test and development: preserve stage isolation, distinct roles/identities and credentials, approved build/deploy paths, data restrictions and administrative boundaries. Rehearse on production-representative systems with authorised synthetic or appropriately protected data; separately assess production-specific dependencies.
- Legacy applications: discover protocol and identity limitations. Consider gateways or application proxies, isolation/microsegmentation, constrained service accounts, compensating controls and an accountable modernization plan. Track residual classic access, including direct routes capable of bypassing resource policy.
- Suppliers and distributed workforce: inventory third-party identities and unmanaged devices, federation contracts, sponsorship and expiry, scoped resource access, posture uncertainty and evidence available from external parties. Plan revocation and support during migration.
- Operational and management planes: protect policy distribution, identity issuance, administrative and automation paths, monitoring/logging, backup and recovery. Preserve governed emergency access and independently test its observability and revocation.

## Staging and coexistence

For each wave retain the exact baseline, target policy revision, approved communications and affected resources. Define the pilot population representing normal, privileged, remote, third-party and workload access plus representative legacy and recovery dependencies as applicable. Include adverse and intermittent conditions and service owners' criteria. Observation or simulation, where supported, must be scoped, time-bounded and compared against approved policy. An observation-mode allow prediction is insufficient evidence of implemented enforcement.

Document the wave's permitted implementation scope, prerequisites, proposed policy changes, enforcement locations, coexistence boundaries and control dependencies. Bound residual classic access by exact subject, resource, action, environment and duration. Maintain an exception register with rationale, impact, accountable owner, approving authority, compensating controls, expiry, monitoring and removal criteria. Treat an unresolved dependency or unapproved flow as a finding; approval and proposed target policy remain separately attributable decisions.

Establish measurable entry and exit conditions, permitted and prohibited access tests, telemetry coverage, signal freshness and missing-signal behavior. Service continuity thresholds must include business-relevant latency, availability, error rates, transaction integrity and recovery objectives as appropriate, with measurement windows, denominators, data sources and owner-approved limits. Compare monitored enforcement to the policy mapping and approved communications. Specify halt triggers, responsible operator, rollback/reversal steps and dependencies, exact version to restore, residual impact and independently measured recovery outcomes. Rehearse reversal where authorised before requesting enforcement; scope authorization and emergency decisions to named humans under the existing change process.

## Verification and operational handoff

Independently verify positive, negative, unavailable-signal, revoked-access, bypass and recovery scenarios against actual implemented controls and versioned test populations. Keep blocked, unexecuted and inconclusive cases explicit; identify acceptance criteria still open after each wave. A successful pilot establishes evidence for its tested population and conditions. Establish further evidence before extending scope. Retain rollback ability until service continuity, control effectiveness and operating ownership are confirmed through the agreed gates.

Prepare a target operating model specifying policy lifecycle and ownership, identity/device/workload/data lifecycle, monitoring and incident management, automation change control, exception review, independent assurance cadence, support, capacity and continuous improvement. Deliver an updated architecture/dependency baseline, acceptance and reversal plan, independent control verification report, exceptions and residual risks to accountable service and operational owners. Human authority decides the next wave, production changes, exception or risk acceptance and operational handoff; the workflow may prepare recommendations and evidence under existing role permissions.

## References

- [NIST SP 800-207, Zero Trust Architecture](https://doi.org/10.6028/NIST.SP.800-207), section 7 (migration).
- [NIST SP 1800-35, Implementing a Zero Trust Architecture](https://doi.org/10.6028/NIST.SP.1800-35), sections 6 and 8 (demonstrations and implementation journey takeaways).
- [CISA Zero Trust Maturity Model 2.0](https://www.cisa.gov/resources-tools/resources/zero-trust-maturity-model), section 5 (maturity progression and dependencies).
