# Enterprise SCA engineering and evidence

Use this method when introducing, extending or qualifying dependency and
component security controls. The Application Security Engineer contract covers
pipeline configuration, triage and remediation guidance. The security architect
sets technical requirements, the control owner maintains qualification criteria,
independent assurance reviews the evidence and human authorities decide risk,
exceptions and promotion. Software supply-chain assurance also requires
provenance, integrity and access controls beyond SCA.

## Intake and target controls

- Inventory application builds, package ecosystems and registries, lockfiles,
  dependency resolution and repository/artifact ownership. Identify direct and
  transitive libraries, build-time and runtime scopes, optional or platform-
  specific dependencies, vendored code, nested archives and container image
  layers. Compare declared dependencies with resolved graph and packaged output.
  Record unsupported ecosystems or binary formats, unresolved and ambiguous
  component identity, custom packages and missing build evidence.
- Determine supported analysis routes for source/manifest, resolved dependency
  graph, build metadata, binary and image analysis. Pin tool and vulnerability/
  licence data context. Check analyzer prerequisites, actual data freshness,
  architecture/configuration coverage and emerging ecosystem limitations.
- Produce or reconcile a versioned SBOM with component identifiers, versions,
  dependency relationships and known limitations using the organization's
  approved format (for example SPDX or CycloneDX). Link component inventory and
  evidence to the exact build identifier and immutable artifact digest. Record
  provenance, source revision, base-image lineage, repository location and
  signatures/attestations where required. An SBOM alone does not establish
  authenticity, completeness or runtime composition.
- Design policy evaluation at approved CI and artifact repository boundaries,
  including treatment of vulnerability severity, fix availability, unknown
  component or licence information and permitted licence use. Legal/licensing
  and security owners interpret obligations and exceptions within mandate.
  Record versioned policy, target scope, exceptions with expiry, protected
  credentials and gate behavior if evidence, analysis or intelligence is missing.

## Qualification, remediation and operating review

- Test exact artifact matching, a prohibited direct and transitive dependency,
  an unsupported or unidentified component, stale intelligence, unavailable
  scanner, a licence-policy violation and an expired exception. Demonstrate
  policy enforcement by the receiving release process; detection alone is
  insufficient. Keep the approved analysis route and candidate identity intact
  during promotion.
- For every finding, identify component, version, dependency path or artifact
  location, vulnerability or licence source, analysis version and evidence
  uncertainty. A detected component indicates presence in the observed scope.
  Establish actual deployment, runtime loading, reachable vulnerable behavior,
  configuration and exploit prerequisites separately. Missing contextual
  analysis leaves exploitability unresolved; severity alone cannot prove it.
- Remediate through dependency update or replacement, build or base image
  changes and any necessary application compatibility tests. Rescan the rebuilt
  artifact and compare its SBOM/provenance and issue dispositions. Follow the
  existing `vulnerability-to-remediation` workflow for tracking and closure.
  Retained or already deployed artifacts require a separate exposure decision.
- Deliver the inherited pipeline security testing configuration, coverage and
  artifact reconciliation, SBOM/provenance evidence, policy and exception
  validation, finding triage and remediation guidance. Maintain support,
  vulnerability/licence feed freshness, coverage, failed evaluations, rebuild
  verification, exceptions, drift and periodic rescan responsibilities.

## Synthetic enterprise example

A fictional retail service is distributed as a container with a Java application
and Linux base layers. A source scan finds a transitive package, but only the
built image analysis finds an outdated OS component. The specialist requires
both dependency graph and image SBOM, reconciles the image digest with the
release candidate, and supplies the respective policy violations. Runtime
reachability of the application package remains uncertain pending application
owner evidence. The developers update the dependency and base image and rebuild.
The specialist verifies the new digest and updated SBOM against the policy, tests
that the old digest remains blocked, and sends evidence for independent review.
The owner retains responsibility for already deployed image instances and
exceptions. The same control applies to subsequent builds with fresh findings.
