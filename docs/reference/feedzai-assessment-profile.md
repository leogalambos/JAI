# Feedzai assessment product profile

Profile revision `1.0.0`. Applicable assessment method `fraud-monitoring-platform`.

Use this profile to identify product-specific questions and obtain attributable evidence for the actual deployment.

## Qualification and scope

**Qualification** Evidence guidance only.

The profile contains no qualified product release or deployment scope.

## Vendor-described product capabilities

- The vendor describes RiskOps and Transaction Fraud as financial-crime and fraud decisioning offerings. [Official vendor overview](https://www.feedzai.com/solutions/transaction-fraud/).
- The vendor describes real-time risk assessment, transaction data ingestion, rule and model use, and integrated case-management capabilities. [Official vendor overview](https://www.feedzai.com/solutions/transaction-fraud/).
- The vendor describes integration with transaction systems, data sources and external scoring tools. [Official vendor overview](https://www.feedzai.com/solutions/transaction-fraud/).

## Version-dependent behavior

- Supported integration protocols, authentication mechanisms and administrative interfaces.
- Module availability, role and permission semantics, rule and model lifecycle capabilities, and audit event coverage.
- Recovery mechanisms, deployment topology, failure behavior and supported upgrade paths.

## Customer deployment decisions

- Enabled modules and components, actual deployment form, data boundaries and network paths.
- Integration identities, data classification and retention, assigned privileges, approvals and monitoring.
- Service ownership, supplier responsibilities, impact tolerances, recovery design and tested failure handling.

## Unknown or unavailable evidence

- Exact product version, edition and modules in the assessed deployment until the customer supplies an attributed inventory.
- Version-specific installed configuration and control semantics until the corresponding official product documentation and customer evidence are supplied.
- No version-specific collection interface, internal endpoint, default account, command or configuration layout qualified by this profile.

## Evidence request template

| Evidence area | Request |
| --- | --- |
| Version | Product name, edition, exact version/build and supported version documentation. |
| Modules | Installed and enabled modules; explicitly identify model, rule and case-management applicability. |
| Deployment | Actual deployment model, operating and supplier responsibility boundaries, environment and service criticality. |
| Architecture | Versioned component inventory, architecture, trust boundaries and data-flow diagram. |
| Integration | Interfaces, endpoint identities, protocols and authentication; scoped interface and transaction reconciliation evidence. |
| Data | Data classifications, customer and transaction flows, data stores, retention and deletion obligations. |
| Identity | Identity provider, service accounts, administrative and analyst access mapping, effective permissions and approved duties. |
| Decision logic | Rule, threshold and model change processes, exact deployment revisions and independent approvals with attributable evidence. |
| Audit | Administrative and decision audit requirements, configured coverage, observed records and protection controls. |
| Resilience | Availability and recovery objectives, dependencies, fail-mode requirements and observed backup/restore and failure scenarios. |

Request the specific missing version, module, deployment or control record. Keep the affected criteria pending and do not infer product behavior.

## Sources

- Vendor-described solution capabilities; no deployment or version-specific technical security qualification. Accessed 2026-12-18. [Official vendor source](https://www.feedzai.com/solutions/transaction-fraud/).

Maintained by the technical security evidence method maintainer. Review when official product facts, the evidence contract or qualification changes.
