# SonarQube Server SAST product profile

Select `sonarqube` within the Static Application Security Testing Specialist
assignment when the declared scanner is SonarQube Server. This profile covers
public SonarQube Server 2026.6 documentation consulted on 2026-12-19. SonarQube
Cloud and other deployment forms require their corresponding documentation.

## Documented capabilities and limits

- SonarQube Server analysis uses SonarScanner. Vendor-documented scanner choices
  include Maven, Gradle, .NET, NPM, Python and CLI. Match the scanner, analyzer,
  language and build/SCM prerequisites to the actual project. The setup guide
  requires a full Git clone and explains that a shallow clone skips blame
  retrieval and may cause analysis to fail. Check the versioned language/framework and security-rule support.
- Quality profiles define analysis rules and quality gates define evaluated
  conditions. The 2026.6 documentation distinguishes Standard Experience and
  Multi-Quality Rule (MQR) Mode and states that Security Hotspots are being
  phased out. Previously hotspot-producing rules now raise vulnerabilities in
  Standard Experience or security issues in MQR Mode. Existing hotspots require
  review and migration to new issue types. Preserve historical status context
  and use the exact installed version's finding taxonomy when triaging.
- Project scope and analysis parameters are configurable. Incremental analysis
  mechanisms are analyzer-dependent, including unchanged-file skipping and
  analysis caches. Cache controls differ by scanner. Confirm actual analyzer
  scope, baseline and behavior after a rule or dependency change.
- The 2026.6 monorepo guide states that its monorepo feature begins with
  Enterprise Edition, uses a supported DevOps platform integration, and does
  not support blocking pull request merge when the quality gate fails for
  monorepos. Map each buildable project to its unique SonarQube project key,
  configure separate analysis, and qualify actual external enforcement where
  required. Pull request decoration reports a result; it is evidence of
  promotion enforcement only when the receiving controls are verified.

## Deployment confirmation and evidence

Request exact server edition/version, scanner and analyzer versions, installed
language capabilities, project binding and project keys, pipeline/build
revisions, effective source scope and exclusions, quality profile/rule change
history, finding mode and quality gate conditions. Confirm applicable branch and
pull request support, new-code definition, third-party integration and
entitlements (including optional security capabilities). Require evidence that
analysis completed successfully for all scoped projects and the candidate
revision and that the protected receiving gate evaluates the intended security
criteria. Obtain policy-governed finding review or exception records, rescan and
independent-review evidence. This guidance does not establish a particular
customer configuration or license or authorize source access or pipeline changes.

## Official sources

SonarSource, SonarQube Server 2026.6 documentation, accessed 2026-12-19.
Recheck against the deployed version before any implementation decision.

- [Project analysis setup](https://docs.sonarsource.com/sonarqube-server/analyzing-source-code/overview)
- [Languages](https://docs.sonarsource.com/sonarqube-server/analyzing-source-code/languages)
- [Analysis scope](https://docs.sonarsource.com/sonarqube-server/project-administration/adjusting-analysis/setting-analysis-scope)
- [Managing incremental analysis mechanisms](https://docs.sonarsource.com/sonarqube-server/analyzing-source-code/managing-incremental-analysis)
- [Quality profiles](https://docs.sonarsource.com/sonarqube-server/quality-standards-administration/managing-quality-profiles)
- [Quality gates](https://docs.sonarsource.com/sonarqube-server/quality-standards-administration/managing-quality-gates)
- [Security Hotspots](https://docs.sonarsource.com/sonarqube-server/user-guide/security-hotspots)
- [Monorepo projects](https://docs.sonarsource.com/sonarqube-server/project-administration/monorepos)
- [Pull request analysis](https://docs.sonarsource.com/sonarqube-server/analyzing-source-code/setting-up-the-pull-request-analysis)
