# Enterprise DAST specialist evidence

Use this assignment with the existing `dast-control-assurance` workflow and
`dast-methodology` professional reference. The following intake and evidence
checklist complements that method and its existing lifecycle. Live testing is
performed only by the separately authorized external assessment operation under
its approved rules of engagement. The specialist prepares the defensive control,
interprets supplied observations and commissions complementary assessment where
coverage is insufficient. Independent penetration testing remains a separate duty.

## Coverage and readiness evidence

- Reconcile UI routes and API specifications against application, service,
  gateway and environment inventory. Record protocols, privileged operations,
  tenant/role perspectives, client-side navigation, asynchronous interfaces and
  internal versus external access paths. Document each uncovered interface and
  the complementary method or accepted limitation.
- Select unauthenticated and authenticated perspectives by risk. Coordinate with
  IAM and service owners for isolated test identities, least privilege, approved
  MFA enrollment, client certificates, secret delivery, renewal and revocation.
  Do not disable identity controls to simplify testing. Verify identity and
  session validity throughout the scan using attributable observations of
  successful access, expiry, logout and failed or denied requests. A login page
  reached or credentials configured is insufficient evidence of authentication.
- Verify exact target deployment identity, routes, DNS, TLS trust, proxy and
  scanner-to-target reachability, relevant gateway protections and isolation.
  Pin scanner engine, profile, environment and candidate revision. Reconcile
  readiness, controlled test-data lifecycle, concurrent scans, cleanup plans,
  quotas and monitoring. Approval establishes target allowlist, permitted test
  classes, rate and window, contacts, impact stops and emergency escalation.
- Evaluate effective discovery and completed test coverage against the intended
  interface and identity matrix. Distinguish expired session, login failure,
  environmental failure, timeout, scanner limitation and intentionally excluded
  operation. Scope results to tested paths, roles, data and configuration.
  An incomplete or invalid run cannot establish a passing release condition.
- Triage findings with redacted request/response evidence, affected operation,
  candidate and identity context, impact and reproduction limits. Reconcile
  duplicates without losing distinct affected targets. The remediation owner
  supplies a new exact deployment and the authorized assessment operation
  verifies the original issue and relevant alternate perspectives. Reuse
  `vulnerability-to-remediation` for tracking and closure.

## Synthetic enterprise example

A fictional claims service includes a browser portal and a JSON API. A qualified
assessment operation returns reports for anonymous, claimant and agent personas.
The specialist finds the agent session expired halfway through and that the
report omits one contracted API operation. The control evidence marks agent
coverage incomplete, requests an authorized rerun with confirmed identity and
session observations, and routes the omitted scenario to a complementary test.
The run cannot satisfy the protected release gate until exact candidate coverage
and independent review support the intended threshold. The operations handoff
includes profile version, validity conditions, coverage matrix, support owner,
retention, failure escalation, identity lifecycle and periodic requalification.
