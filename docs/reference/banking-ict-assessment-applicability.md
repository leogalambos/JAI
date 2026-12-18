# European banking ICT assessment applicability

Use this companion with the network security segmentation and fraud monitoring
platform security assessments. The accountable regulatory and control owners
determine applicability for the legal entity, service, classification, customer
jurisdiction, critical or important functions and assessment date. Record the
source revision and relevant provision, why it applies, the scoped control and
required evidence, and the receiving duty. An unresolved applicability question
remains pending.

## Criterion sources

Keep these source classes distinct in the assessment plan and report.

| Source class | Examples | Evidence boundary |
| --- | --- | --- |
| Client policy | Approved zoning, stage assignments, communication matrix, retention, access and decision-change policies | Exact approved revision, owner, scope, validity and exceptions |
| Regulatory requirement | Regulation (EU) 2022/2554 (DORA), delegated regulations and applicable national or Union requirements | Applicable provision, entity and function classification, competent interpretation and supporting observations |
| Industry practice | NIST SP 800-53A Rev. 5, MITRE ATT&CK Enterprise, applicable payment-security standards | Applicable assessment question and method, with demonstrated coverage |
| Vendor guidance | Product documentation for the exact release and deployed configuration | Documented capabilities and constraints, reconciled with supplied installation evidence |

A client can define eight zones, three stages or a different risk-based model.
The assessment evaluates the approved client baseline and separately records the
applicable regulatory obligations. A technical finding cannot establish the
bank's comprehensive regulatory compliance.

## DORA and ICT risk management technical standards

DORA's ICT risk-management, incident management, resilience testing and ICT
third-party risk-management pillars are relevant to both assessments. Establish
whether the full ICT risk-management framework or a simplified framework
applies before selecting detailed criteria. Credit institutions are in scope
under DORA Article 2(1)(a). Article 16 defines the excluded categories for
the simplified framework. Use the legal text in force for the engagement
date. The following is a planning map for the full framework.

| Provision to confirm | Network assessment evidence | Fraud platform assessment evidence |
| --- | --- | --- |
| DORA Articles 5–9, governance, framework, identification, protection and prevention | Asset and data-flow inventory, criticality and classification, approved zoning and enforcement policy, scoped exceptions | Deployment and data-flow inventory, ownership, interface security, transaction and decision integrity, access and change controls |
| Articles 10–14, detection, response, recovery, backup, learning and communication | Logging coverage, monitoring, isolation procedures, configuration restoration and incident responsibilities | Audit integrity, alert monitoring, backup and restoration, failover, reconciliation and incident response evidence |
| Articles 24–27, resilience testing | Applicable authorized testing programme and scope, network resilience evidence and gaps | Business impact, recovery tests, dependency failures, fail-open or fail-closed decisions and test coverage |
| Articles 28–30, ICT third-party risk | Responsibility boundary for outsourced connectivity and cloud enforcement | Service responsibilities, supplier dependencies, security and resilience obligations, access to evidence and exit arrangements |
| Delegated Regulation (EU) 2024/1774, Articles 12–14, logging, network security and information in transit | Log integrity, data flows, risk-based segmentation, separate administrative network, connected endpoint controls, encryption, firewall rule governance, review records, isolation and hardening | Logs and their integrity, interface protection, authenticated and encrypted transfers and trust boundaries |
| Articles 15–17, ICT project, acquisition/development/maintenance and change management | Reviewed configuration changes and traceable approvals | Privileged rule, threshold, model and platform changes, segregation of duties, independent review and deployment traceability |
| Articles 20–21, identity and access control | Management access, privilege scope, authentication and reviews | Service and user identity, privileged and analyst access, least privilege and dual control where required |
| Articles 22–26, incident and continuity arrangements | Monitoring and isolation, recovery dependencies and tested network recovery | Anomaly detection, documented response, recovery plans and actual recovery results |

Article 13 of the adopted Delegated Regulation (EU) 2024/1774 requires
risk-based network segmentation, a dedicated administrative network,
documentation of network connections and data flows, and firewall rule
governance and regular reviews. For systems supporting critical or important
functions, its concluding paragraph requires verification of firewall rule and
connection filter adequacy at least every six months. Assess this using the
actual scope, classification and dated review evidence. Rule expiry, observed
traffic, policy conformance and effective reachability are separate evidence
questions. An absence of traffic alone cannot establish compliance.

Official sources for the planning map:

- [Regulation (EU) 2022/2554](https://eur-lex.europa.eu/eli/reg/2022/2554/oj).
- [Commission Delegated Regulation (EU) 2024/1774](https://eur-lex.europa.eu/eli/reg_del/2024/1774/oj).
- Official Journal PDFs retrieved through the Publications Office CELEX resolver
  for [DORA](https://publications.europa.eu/resource/celex/32022R2554) and
  [Delegated Regulation 2024/1774](https://publications.europa.eu/resource/celex/32024R1774),
  requesting the English PDF representation.
- [EIOPA DORA overview and regulatory instruments](https://www.eiopa.europa.eu/digital-operational-resilience-act-dora_en).
- [EBA RTS on ICT risk management, with the ESAs' final draft report and Official Journal link](https://www.eba.europa.eu/activities/single-rulebook/regulatory-activities/operational-resilience/regulatory-technical-standards-ict-risk-management-framework-and-simplified-ict-risk-management).

The supervisory overview and final draft report are explanatory sources.
The binding consolidated legal provisions and competent applicability review
are required when the assessment is used for regulatory assurance.

## Additional applicability questions

- If customer or transaction evidence contains personal data, establish GDPR
  processing authority, purpose and minimization, retention, security and
  processor responsibilities with the accountable privacy duty. Articles 5,
  25, 28 and 32 are relevant entry points. [Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj).
- If payment services are in scope, establish the applicable payment-security
  obligations and whether the relevant transaction flows and authentication
  controls warrant examining the payment-services security requirements.
  [Directive (EU) 2015/2366](https://eur-lex.europa.eu/eli/dir/2015/2366/oj) and
  [Delegated Regulation (EU) 2018/389](https://eur-lex.europa.eu/eli/reg_del/2018/389/oj).
- If cardholder data or systems affecting its security are in scope, determine
  the applicable PCI DSS version and scope with the responsible payment-security
  duty. [PCI Security Standards Council document library](https://www.pcisecuritystandards.org/document_library/).
- For a model-driven fraud platform, establish model applicability and the
  actual governance obligations with the model-risk and legal owners. The
  platform's cybersecurity assessment covers decision integrity and change
  controls. Fraud detection effectiveness requires a separately commissioned
  assessment.

## Assessment aids

Use NIST examination, interview and testing methods according to evidence and
authority. In the supplied-evidence workflow, examination uses the provided
records; interview statements require corroboration where the criterion calls
for observable behavior. Refer active tests to the authorized testing duty.
[NIST SP 800-53A Rev. 5](https://doi.org/10.6028/NIST.SP.800-53Ar5).

ATT&CK Enterprise tactics and techniques can inform hypotheses about lateral
movement (for example T1021), valid accounts (T1078) and data manipulation
(T1565). They do not prove compromise, control effectiveness or regulatory
conformance. Include applicable mandatory controls independently of mappings.
[MITRE ATT&CK Enterprise](https://attack.mitre.org/matrices/enterprise/).
