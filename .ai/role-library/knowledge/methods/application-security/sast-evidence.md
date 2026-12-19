# Enterprise SAST engineering and evidence

Use this method when introducing, changing or qualifying source-level security
analysis across development teams. Work within the approved application security
control design, delivery permissions and inherited Application Security Engineer
contract. The control owner sets acceptance criteria, and an independent reviewer
assesses the resulting evidence. Send remediation through
`vulnerability-to-remediation`.

## Intake and control design

- Reconcile the application and repository inventory with service owners and the
  released application inventory. List repository, branch or source revision,
  module, technology and framework, build system, generated and vendored code,
  deployable outputs and criticality. Identify shared libraries and services in
  monorepos and multi-module builds. Every deployable component needs an explicit
  analysis disposition and an owner.
- Obtain the approved source-access boundary, security policy, supported scanner
  and analyzer matrix, build/toolchain versions, dependency resolution and source
  prerequisites. Determine which rules actually analyze the language and
  framework and whether compiled classes or build information are required.
  Record unsupported constructs and validate them by another approved method.
- Design scanning per buildable component, reconciling analyzer inputs to the
  actual build and deployment inventory. Define inclusions, exclusions and the
  reason and owner of each exception. Track excluded code, generated security
  paths and build failures as coverage gaps until evidence justifies disposition.
- Define rule and severity policy, new-code baseline, full-scope cadence, treatment
  of incremental/cached analyses and triggers for requalification, including
  analyzer and rule changes. Check whether a change-only result gives adequate
  evidence for the relevant control. Require complete analysis where the policy
  or changed context warrants it.

## Integration, qualification and operation

- Place timely feedback at commit or review and protected enforcement at the
  approved promotion boundary. Version scanner, rules, configuration, policy and
  analysis mode separately. Protect source and credentials from untrusted builds.
  Bind analysis job, source revision, module and artifact build record. Check
  asynchronous analysis completion before interpreting results.
- Distinguish security findings from reliability and maintainability findings and
  evidence requiring human review. Keep policy mapping and thresholds explicit,
  including whether the quality gate evaluates new or overall code and which
  actual conditions implement security requirements. Test missing report, stale
  result, wrong revision/project, scanner failure, security-policy violation and
  permitted/expired exception cases. A generic quality gate pass establishes only
  its configured conditions.
- Route findings to responsible teams with the affected code path, rule, severity,
  source revision, reproduction or dataflow evidence, impact and uncertainty.
  Distinguish false positive (rule or evidence error), mitigated exposure, risk
  acceptance and remediated finding. Require a traceable rationale and authorized
  time-bounded exception where applicable. Recheck original rule and invariant on
  the fixed revision, using complementary tests where static analysis is limited.
- Deliver the inherited pipeline security testing configuration with inventory and
  coverage matrix, prerequisites and rule baseline, gate and exception tests,
  finding triage and remediation guidance, operating ownership, metrics and
  residual limitations. Review analysis coverage and valid result rate as well as
  remediation status, exclusions, drift and exception expiry at an agreed cadence.

## Synthetic enterprise example

A fictional payments application has a Java service and a TypeScript portal in a
single repository, and a shared library built separately. Intake maps all three
builds to service and artifact owners. The pilot finds that the backend analyzer
requires build outputs and that generated authorization code was excluded. The
specialist restores the generated source to the applicable analysis scope or
requires a reviewed complementary control. The protected gate expects the exact
commit and all three component results. A branch report with no result for the
shared library is incomplete even if other projects pass. An independent reviewer
examines a seeded non-production dataflow finding, its fix and rescan evidence,
failed and stale-result handling, and rule baseline before the control owner
seeks acceptance. Routine metrics include analyzed components against inventory,
valid analyses, exception age and recurrence of verified findings.
