# Configuration data quality and service mapping

Define the scoped population, CI classes, allowed relationships and lifecycle
states with configuration and service owners. A CI is tracked for configuration
management; an asset has its own ownership, financial or entitlement lifecycle.
A shared identifier may link records without collapsing the two identities.
Represent business applications, business and technical services, their owners,
components and supplier dependencies with typed, directional relationships.

Maintain a source matrix per class and attribute. Record stable identifiers,
source keys, ownership, collection time, environment, approval history and
reconciliation precedence. Discovery observes deployed infrastructure.
Approved configuration expresses an authorized baseline. Telemetry may suggest
a dependency; record its observation interval, method, confidence and source.
A formally maintained service relationship requires the applicable owner
confirmation and controlled lifecycle. Conflicts and inferences remain visible
until reconciled. Use the approved relationship baseline for authoritative
impact analysis and explicitly qualify any supplemental observed links.

Before importing or changing data, define identity rules, duplicate candidates,
authoritative attribute sources, manual override rules, deletion/retirement
policy and reconciliation tests. Reject ambiguous identities into a steward
queue rather than merging by display name. Compare change and release records
with discovery and service definitions. Check relationship endpoint existence,
direction, permitted types, lifecycle consistency, ownership and unknown
coverage. Unobserved CIs require investigation before retirement.

Measure completeness (mandatory applicable attributes present / expected),
duplicate candidates (records flagged / assessed), freshness (within class
threshold / assessed), orphan CIs (CIs requiring a relationship but with none / assessed CIs
requiring relationships), invalid or dangling relationships (affected
relationships / assessed relationships), and owner-confirmed service map coverage (approved relationships /
expected scoped relationships where denominator is established). Publish
unknown values and excluded populations with reasons. Validate accuracy with
independent source comparisons and risk-based samples; completeness alone
cannot demonstrate truth.

Deliver configuration model and policy, accuracy assessment, relationship
and service map, and prioritized data improvement plan under the inherited
contracts. Name stewards, evidence gaps, consequence for change impact,
remediation actions and review cadence. Reassess after significant service
changes or source changes. The Configuration Manager coordinates corrections
through authorized operators. Independent reviewers evaluate the assessment
and evidence on its exact scope.
