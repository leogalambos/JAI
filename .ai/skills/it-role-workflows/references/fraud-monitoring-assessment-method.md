# Fraud monitoring platform security assessment method

Apply this companion within `fraud-monitoring-platform-security-assessment`,
using the common technical security evidence assessment intake, examination,
assessment report, independent review and accountable disposition. This method
assesses cybersecurity of a financial-crime or fraud monitoring deployment,
including transaction, decision and privileged change integrity. Fraud detection
accuracy, false-positive rates, financial loss reduction and commercial
performance require a separately commissioned assessment.

## Intake and product applicability

Identify the legal and operational owner, intended use, exact assessment scope,
evidence custody and authority, classification, approved policy revision and
receiving duties. Establish deployed product/edition/version/build, enabled
modules, deployment arrangement, scoped components and interfaces, trust
boundaries and data flows. Record the applicable client, regulatory, industry
and vendor criterion sources separately. Use the `banking-ict-assessment-applicability.md`
companion for European banking and related applicability decisions.

The method registry `technical-security-evidence-methods.v1.json` declares the
`fraud-monitoring-platform` method and twenty criterion groups. It is selected
by explicit specialist workflow intake. The method is product-independent. Its
product scope requires supplied evidence; exact vendor product qualifications
in the common registry remain separate.

## Feedzai product-specific guidance

The versioned [Feedzai product profile](feedzai-assessment-profile.md) is
projected from `feedzai-assessment-profile.v1.json`. Its profile revision
identifies JAI's evidence guidance, independently of the installed product
version. The profile separates vendor-described capabilities, version-specific
questions, customer deployment choices and unavailable information. It includes a
practical product intake template and source citation. The profile's
`qualified_product_scopes` list is empty; it supplies evidence guidance for a
candidate deployment. Establish the exact installed version and official
version-specific documentation before relying on any product configuration
behavior. The generic criterion groups remain applicable to other products
when their actual scope and evidence support them.

## Prepare a reviewable assessment

For the assessment sponsor, agree the outcome and the permitted use of the
report. For the Application Architect, Security Architect, Application Security
Engineer and Security Engineer, retain the exact deployment and interface
revisions with attributed evidence. For risk and assurance duties, define the
assessment criterion sources and applicable independent review before the
assessment. Assign the actual accountable platform, integration, data, identity,
change, resilience and supplier duties. The accountable owner receives the
independently reviewed report and permitted actions.

| Prepare | Ask for |
| --- | --- |
| Authorized assessment record | Intended use, exact systems, environments, deployment revision, owner, evidence access and disclosure limits, source handling conditions and policy revision. |
| Architecture inventory | As-deployed component and interface inventory, trust boundaries, dependencies, data flows, operating model, supported version and module information. |
| Integration evidence | Endpoint contracts and identities, protocol scope, purpose, transaction reconciliation, authentication, failure impact and actual observed behavior. |
| Privileged change and access evidence | Effective roles and permissions, exact rule/threshold/model revision, actor, independent approval and administrative audit evidence. |
| Operational evidence | Backup design and operation, completed restore records, impact tolerances, tested dependency failure and recovery behavior. |
| Additional evidence where applicable | Model use, third-party responsibility, case-management access, retention/deletion, actual security observation and vulnerability treatment. |

Use a new private local directory for normalized intake and the report, with
access appropriate to the classification and an approved place to retain raw
sources. The maintained runtime requires Python with `jsonschema`, the current
method registry, its companion product profile and the versioned schema. Check
that these are available together before invoking the local tool. Review each
source record against its criterion, exact scope and permitted method before
writing a normalized observation. Record pending evidence, including absent
version and contradictory inventory facts, and preserve the original evidence
and revision for the accountable receiving duty.

## Assessment coverage and evidence conditions

The registry defines each criterion's applicability, evidence roles, permitted
methods, expected observation, evaluation conditions, limitations, accountable
receiving role and behavior when evidence is unavailable. Use actual selected
assessment criteria and the applicable policy, not a vendor feature list.
Identify the specific interface or deployment revision for every question.
Record whether each interface actually transports ingestion records and whether
its failure can affect transaction decision handling. These two criteria require
attributable applicability assertions. Administrative and case-management interfaces
may have evidenced inapplicability; unknown purpose or impact remains pending.

| Criterion group | Required evidence focus |
| --- | --- |
| Deployment and trust boundaries | Installed version/component inventory and reconciled architecture, data flows and boundaries |
| Transaction integrity | Matched source and consumer populations for an agreed interval, recorded transformations and reconciliation of unexplained differences |
| API and messaging security | Paired endpoint contracts, deployed security settings and evidence of actual controls in the applicable protocol |
| Service identity and authentication | Scoped endpoint identity binding and authentication evidence |
| Administrative and analyst access | Access path inventory, identity controls and attributable access verification |
| Least privilege and separation of duties | Approved roles and duties, effective permissions and conflict review |
| Encryption and key management | Approved requirements, deployed protection and key lifecycle evidence without key material |
| Customer and transaction data protection | Data classification, actual flows and scoped protection evidence |
| Retention and deletion | Approved retention schedule, lifecycle configuration and observed deletion where applicable |
| Fraud rule and threshold change governance | Approved policy, exact change, independent approval review and attributable administrative audit |
| Decision and scoring integrity | Versioned decision lineage, approved logic deployment and reconciliation observations |
| Model governance | Evidenced applicability, model inventory, approved deployment and change audit |
| Case-management access | Evidenced applicability, scoped role policy, effective case permissions and observed access |
| Audit trails and evidence integrity | Required events, configuration, observed coverage, protection and time provenance |
| Security monitoring | Monitoring plan, actual source/alert coverage and response evidence |
| Vulnerability management | Exact component inventory, scoped vulnerability evidence and remediation review |
| Backup and recovery | Approved objectives, actual backup evidence and attributable restore-test observations |
| Availability and operational resilience | Impact tolerances, scoped dependency analysis and observed recovery or failure scenarios |
| Fail-open or fail-closed behavior | Approved failure treatment, documented implementation and observed behavior under scoped failure |
| Third-party responsibilities | Evidenced applicability, mapped service duties, supplier obligations and assurance evidence |

Use examination of attributable supplied records and reviewed observations from
previously authorized tests or relevant operational incidents. An interview can
identify an evidence lead; it cannot establish a configuration, access behavior
or recovery result by itself. The local tool resolves evidence sufficiency and
contradiction across evidence roles. Professionals interpret the actual evidence
and record the bounded observation as `conforming`, `deviation` or `pending`
against the exact criterion, policy, subject and evidence revision. A normalized
observation may establish that an unexplained transaction mismatch was observed,
or that a sampled deployed rule change lacked required approval. The absence of
approval evidence alone remains pending. Similarly, a designed fail mode or
supplier recovery assertion requires actual relevant observations for an
operational effectiveness conclusion.

Where actual deployment includes supported JBoss EAP or IBM MQ configurations,
select `application-server`, `messaging` and `shared-interface-identity` through
the common technical security evidence method registry and exact product scope.
Use their existing authorized local collection and normalization lifecycle as
applicable. Bind the reviewed result to the corresponding fraud criterion
footprint via a source reference and revision. A generic product label cannot
establish applicability. Keep any unsupported interface, version or mechanism
pending with the exact evidence request. This specialist method has no Feedzai
collector or product-specific configuration parser.

## Versioned local intake and assessment

On a local execution environment with Python and the JAI JSON Schema validator
(`jsonschema`), provide the explicit normalized intake matching
`schema/contracts/fraud-monitoring-assessment-v1.schema.json`. The input contains
only reviewed observation roles and source references. Retain the original bank
data in the approved local evidence custody environment. The intake schema
rejects unrecognized fields; never enter credentials, raw transactions or
configuration text. The following is a synthetic abbreviated example of the
normalized shape. Digests represent local source revisions and are illustrative.

```json
{
  "schema_version": "jai.fraud-monitoring-assessment/1",
  "scope": {
    "id": "synthetic-assessment", "revision": "scope-1",
    "authorization_ref": "synthetic-authority-1",
    "policy_revision": "policy-1", "receiving_duty": "platform-owner"
  },
  "deployment": {
    "id": "platform-1", "revision": "deployment-1",
    "assertions": [{
      "product": "Feedzai", "version": null,
      "deployment_model": "synthetic-private-cloud", "installed_modules": null,
      "source": {
        "ref": "inventory-1", "revision": "1",
        "sha256": "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"
      }
    }]
  },
  "interfaces": [{
    "id": "interface-1", "revision": "1", "kind": "api",
    "sender": "source-1", "receiver": "consumer-1",
    "source": {
      "ref": "interface-baseline", "revision": "1",
      "sha256": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
    }
  }],
  "interface_inventory_complete": false,
  "interface_inventory_source": {
    "ref": "interface-baseline", "revision": "1",
    "sha256": "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb"
  },
  "applicability": [],
  "observations": [{
    "criterion": "fraud-service-identity-authentication", "criterion_revision": "1",
    "subject": "interface-1", "subject_revision": "1", "policy_revision": "policy-1",
    "format": "fraud-reviewed-evidence", "format_revision": "1",
    "evidence_role": "identity-binding", "method": "examine", "status": "conforming",
    "source": {
      "ref": "synthetic-identity-review", "revision": "1",
      "sha256": "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"
    }
  }],
  "source_applicability": []
}
```

Run the local assessment with the installed runtime tool and registry reference:

```text
python3 FRAUD_MONITORING_ASSESSMENT_PY METHOD_MANIFEST INTAKE_JSON --local-report PRIVATE_REPORT_JSON
```

The tool creates an owner-only private report at a fresh filename, without
replacing an existing file. Establish and verify the evidence custody and
collection authorization before invocation. It does not interpret source data or
issue access permission. The result above remains pending for interface
authentication, deployment scope and product version; no configuration behavior
is inferred. Add `authentication-evidence` from independently reviewed scoped
interface evidence to complete that evidence route. Record exact deployment and
interface inventory completeness through reviewed source records.

An optional deployment criterion requires a scoped `applicability` record with
its criterion and subject revisions, approved policy revision, decision and
attributable source. Unverified applicability remains pending; a documented
negative determination yields `not-applicable` only when consistent with the
supplied observations. Source applicability records additionally bind each
client, regulatory, industry or vendor reference to its competent determination,
policy revision, attributable authority and source. Pending regulatory
applicability limits any regulatory use of the assessment.

Every result carries its criterion, exact scope and source bindings, evidence
roles, receiving duty and evaluation limits. A `conforming` result is bounded
to the supplied reviewed observations. Conflicting deployment, applicability,
source digest or role evidence leaves affected results pending. Missing or stale
observations cannot resolve a current criterion. A reviewed discrepancy may
support a scoped deviation when the required roles are evidenced. Report any
observed deviations alongside incomplete coverage. The tool calculates
coverage over every applicable criterion and supplied interface. A limited
review disposition is subject to independent review and current human authority
for the precise intended use. The tool supplies inputs for review; it cannot
accept risk or approve the report.

## Normalize the reviewed observations

The intake record is local and versioned. Populate its arrays with exact
registered criterion identifiers and evidence references. A source reference
identifies the attributable record and revision with the SHA-256 digest of its
exact reviewed bytes. An observation contains the actual review outcome and
method; it names the subject and policy revisions to which it applies. Use
`examine` for evidence examination and `test-record` for a permitted review of
previously authorized test evidence where the registry allows it.

| Intake section | Interpretation and preparation |
| --- | --- |
| `scope` | Scope identity, revision, approved authorization reference, policy revision, intended receiving duty. The reference identifies the existing authority record. |
| `deployment` | A synthetic or actual subject identifier and versioned attributed assertions of product, version, deployment model and installed modules. Use `null` for unknown facts. Retain conflicting assertions for reconciliation. |
| `interfaces` | Exact subject identity, revision, endpoint identifiers, interface kind (`api`, `messaging`, `batch`, `other` or `unknown`) and source. |
| `interface_inventory_complete`, `interface_inventory_source` | Attributed determination of inventory completeness. Unknown populations limit reported coverage. |
| `applicability` | Scoped, source-bound applicability assertions for conditional criteria, including actual ingestion purpose and decision-critical failure impact. Universal controls remain in scope. |
| `observations` | Criterion ID/revision, subject ID/revision, policy revision, format/revision, registered evidence role, permitted method, status and source. |
| `source_applicability` | Competent determination of a particular client, regulatory, industry or vendor reference with the actual policy revision, authority and source. |

For instance, an identified service identity plus authentication evidence may
support a scoped conforming interface-authentication result. For a transaction
mismatch, examine same-period source and consumer populations, explain
transformations, and record the actual reconciliation outcome. When all three
required evidence roles are available and the scoped review identifies an
unexplained discrepancy, the local tool can report `deviation`. A privileged
rule change with its policy, change record and audit evidence still needs the
required independent approval review. With that record absent the result remains
`pending`; use a reviewed `deviation` observation only when the examination
actually demonstrates a breach of the approval requirement. An observed
component restoration supports its applicable backup/recovery question.
Service resilience and fail-mode conclusions require separate scoped observed
failure and recovery evidence.

## Troubleshoot pending or rejected inputs

| Condition | Next action |
| --- | --- |
| Unknown product version, conflicting deployment records or modules | Request the attributed current inventory and official guidance for that scope. Resolve inconsistent assertions at the source. |
| Missing evidence role or stale subject/policy revision | Locate the exact required evidence role in the method registry, review the correctly scoped record and supply its reference in a new intake revision. |
| Unverified conditional applicability | Obtain the documented determination for the exact subject. For example, establish whether a specific interface ingests transactions or affects transaction decisions on failure. |
| Local validation failure | Check the versioned schema and registered criterion, evidence role, format and method. Inspect rejected records only within approved local custody. |
| Existing report filename | Retain the prior report and choose a fresh private destination for changed inputs. |
| Projection permission held | Return to the entitled owner with the exact selected findings, report scope, recipient and purpose. Resume the transfer after current authority is verified. |

The local report identifies coverage across all assessed deployment and
interface criteria. Prepare technical and executive findings that distinguish
supported observation, professional interpretation, pending evidence, accountable
action and required disposition. Report each evidenced inapplicability and
coverage limitation. Avoid finalizing a compliance claim when applicability or
mandatory criteria remain unresolved.

## Confidentiality, projection and assessment handoff

Keep the original evidence, normalized intake and source-linked report in the
approved operator-only storage. Record local attribution and exact digests;
use non-secret stable references rather than customer or transaction values.
Do not send raw exports, customer data, source digests or unapproved report
content into any model context. The CLI creates only the private assessment
report. For authorized model use, the host may call `project_findings` on the
verified exact report. Pass the trusted method manifest path for the exact report
manifest digest and method revision. It requires explicitly selected `finding_id` values,
current permission records already verified by the governing authority
mechanism for the report's `report_sha256`, `scope_ref`, exact recipient and
`security-assessment` purpose, a timezone-aware comparison instant, and an
engagement-local secret of at least 32 bytes. It uses the common referral
precondition and strict projection allowlist for registered criterion, revision,
reason, evidence and receiving-role codes. It returns compact selected
criterion outcomes and evidence-role states with stable scoped keyed
pseudonyms. Projection does not issue or verify the originating authority
grant, and the receiving workflow checks actual disclosure authorization at
transfer. Preserve the private report and the local pseudonym key separately.

Use a qualified independent reviewer to reconcile the exact source revisions,
professional interpretations, scoped findings and coverage. Refer remediation
or owned evidence gaps to accountable duties, recording acknowledgment or held
transfer. Only the entitled owner can dispose of the reviewed report for the
exact intended use. Supported findings can be referred to the existing
vulnerability-to-remediation workflow where applicable.

JAI Lite can guide intake, criterion selection, evidence requests, role routing
and review. Deterministic contract validation, scoped evidence disposition and
pseudonymous projection require the installed local execution component and its
available Python environment. No live product assessment or provider invocation
is performed by this method.
