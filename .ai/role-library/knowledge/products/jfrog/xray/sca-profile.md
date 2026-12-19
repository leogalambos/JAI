# JFrog Xray SCA product profile

Select `jfrog-xray` within the Software Composition Analysis Specialist assignment
for JFrog Xray. Public rolling JFrog documentation was consulted on 2026-12-19.
No fixed server release or subscription is qualified. Confirm the exact Xray,
Artifactory, CLI and integration versions and entitlement before applying any
product guidance.

## Documented capabilities and limits

- JFrog distinguishes source scanning using manifests and dependency resolution
  from platform scanning of artifacts in indexed Artifactory resources. Its
  supported technologies matrix differentiates each ecosystem and scan method.
  Examples include Maven/Gradle, npm, PyPI, NuGet and container images; consult
  actual coverage, files, prerequisites and limitations by ecosystem. For remote
  repositories scanning covers cached artifacts, and virtual repositories depend
  on their underlying indexed local or remote repositories.
- Xray indexes applicable repositories, builds and Release Bundles and applies
  policies through Watches. JFrog documents vulnerability/security, license and
  operational risk policy categories. A Watch's scope, assigned policy and action
  determine a violation's effect. Establish actual index and scan status and
  coverage of pre-existing content. Creating a Watch does not immediately
  evaluate all existing content without a triggering event or applicable manual
  action.
- JFrog documents CLI scanning of published builds integrating Xray and
  Artifactory, and distinct source and binary scan paths. The published-build
  scan documentation states that policy-based meaningful results require a
  Watch covering the build with a Policy containing the Fail Build action;
  vulnerability-only reporting is a distinct option. Confirm the actual
  integration behavior and how the CI gate interprets the returned status.
  A vulnerability list without policy evaluation does not establish enforcement.
- Xray supports SPDX and CycloneDX SBOM exports from scan results in the current
  documentation. Confirm export format/version and applicable fields on the
  deployed release and reconcile the SBOM to the exact resource and artifact
  digest. The documented Transitive SBOM feature depends on the SBOM Service and
  self-managed enablement/migration. It covers bundled artifacts or input SBOMs
  with already-resolved graphs; artifacts merely referencing unbundled external
  dependencies are excluded. Keep provenance and signing evidence separately
  attributable.
- Contextual Analysis belongs to the documented Advanced Security capability.
  It supplies evidence for supported CVEs and technologies, which may depend on
  source usage, binary, configuration and runtime assumptions. Confirm licensing
  and exact coverage. A component detection or unavailable contextual result
  leaves runtime exposure and exploitability to separate evidence and assessment.

## Deployment confirmation and evidence

Request the application-to-build-to-artifact mapping, resolved dependencies,
indexed repository/build/resource inventory, scan paths and coverage by
technology, vulnerability database status, scanning and monitoring configuration,
Watch and Policy revisions, actual policy actions, Ignore Rules and expiry
records, SBOM export evidence, and artifact/build/digest identities. Check
whether security, licence and operational risk findings are applicable under the
organization's respective policies. Validate a known violation, stale or absent
analysis, failed indexing and an expired exception against the protected
receiving decision. Require a rebuild and reanalysis linked to the exact new
released artifact before remediation closure. Record all unsupported formats and
actual enforcement gaps, plus the owner's subsequent decisions.

## Official sources

JFrog Security documentation and vendor-maintained integration documentation,
accessed 2026-12-19. These rolling sources are subject to product change.

- [Xray overview](https://docs.jfrog.com/security/docs/xray)
- [Xray supported technologies](https://docs.jfrog.com/security/docs/supported-technologies-xray)
- [Configure indexing](https://docs.jfrog.com/security/docs/configure-indexing-in-jfrog-xray)
- [Watches in Xray](https://docs.jfrog.com/security/docs/watches-in-jfrog-xray)
- [Scan published builds](https://docs.jfrog.com/security/docs/scan-published-builds)
- [SBOM export](https://docs.jfrog.com/security/docs/sbom-export)
- [Transitive SBOM](https://docs.jfrog.com/security/docs/transitive-sbom)
- [Contextual Analysis of CVEs](https://docs.jfrog.com/security/docs/contextual-analysis-of-cves)
- [JFrog CLI GitHub Actions integration](https://github.com/jfrog/setup-jfrog-cli#published-sections)
