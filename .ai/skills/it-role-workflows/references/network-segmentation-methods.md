# Network segmentation evidence methods

## Scope and evidence contract

Select the network security segmentation specialist workflow when the owner
requires a zoning baseline, normalized enforcement evidence, an approved,
configured and observed communication comparison and reviewed segmentation
findings. Reuse the technical security assessment scope, evidence custody,
method selection, independent review, disposition and referral lifecycle.

Establish the exact intended use, bank policy and approved matrix revision,
network and enforcement inventory, applicable environments, source revisions,
assessment time and accountable duties. Record the approved zone and stage
taxonomy supplied by the bank. Document whether the approved communication
matrix is complete for the assessed scope and whether cross-stage
communication requires an explicit exception. Record the policy decision as
evidence. The method has no fixed number of zones, stages or firewall rules.

Use the versioned contracts in the shared runtime:

- `schema/contracts/network-segmentation-evidence-v1.schema.json` for separate
  inventories of networks, address objects, zones, stages, approved
  assignments, candidate assignments, enforcement points, policies,
  ordered rules, approved requirements, observations and path evidence.
- `schema/contracts/network-segmentation-findings-v1.schema.json` for a local
  report with source-bound findings, comparison rows, method and criterion
  revisions, unmapped networks, check counts and coverage.
- Method `network-segmentation`, revision 1, evidence format
  `network-segmentation-finding`, revision 1, in
  `technical-security-evidence-methods.v1.json`. This is an explicit specialist
  selection; product version strings alone confer no qualification.

All source records carry a local reference, revision, SHA-256 and locator.
Reconcile contradictory digests for a source revision, overlapping networks
and conflicting approved assignments. Approved records require an approval
reference; candidate and unresolved assignments remain distinct. The assessor
must resolve an approval reference against the bank's custody and authority
records. An inferred candidate does not become an approved assignment.


## Prepare the assessment intake

The assessment owner and Solution Architect agree the question the reviewed
report must answer. The Network Architect establishes the approved network
baseline and scope with the Firewall and Perimeter Engineer, while the
control and risk owners identify the applicable criteria, exceptions and
required independent assurance. An assessment of a live banking estate
starts from attributable deployed-state evidence, an approved policy
baseline and a dated inventory of the assessed enforcement points.

| Information | Main source | Required handling |
| --- | --- | --- |
| Mandate, intended use and accepted exclusions | Accountable assessment owner and the relevant authority record | Record exact scope, allowed handling, receiving duty and independent reviewer before interpreting evidence. |
| Approved zone and stage definitions | Bank's current approved zoning and stage guidelines | Keep the client-specific taxonomy and source revision; regulatory and industry references remain separate. |
| Zone/stage communication requirements | Approved matrix, service definitions and exception register | Record the source, destination, services, allow/deny decision, approval and applicable exception. Reconcile conflicting approvals. |
| Networks and address objects | Reviewed IPAM, CMDB, network design and platform inventory | Use canonical network CIDRs, unique IDs and provenance. Record an approved assignment only when its authority can be established. |
| Enforcement points and paths | Network architecture, gateway inventory, cloud network and policy inventory | Identify product/version, exact deployed scope, applicable policies, routes, NAT, endpoint placement and additional controls; record missing items. |
| Firewall configuration | Authorized, versioned exports from each enforcement point or management plane | Preserve vendor identities, hierarchy, order and exact export/installation context. Select a supported adapter or reviewed normalized intake. |
| Observed communication | Traffic log extracts or equivalent scoped records | Establish source/destination, enforcement point, action, protocol/service, observation window and count; retain logging coverage and source revision. |
| Rule governance and control operation | Approval and change records, management access, logging, anti-spoofing and periodic review evidence | Record attributable reviewed observations and references. Absence of evidence holds the affected assertion. |
| Business impact and treatment | Business/service owners, Security Architect and IT Risk Manager | Relate technical deviations to affected services and risks, then propose accountable treatment and verification. |

A minimal scope can proceed with the approved matrix, approved and unresolved
assignments, inventory, and scoped static policy evidence. Unknown control
or path evidence remains indeterminate. An approved policy scope does not
grant authority to read a firewall, acquire traffic logs or transfer a
configuration. The authorized evidence owner supplies the copies within the
agreed custody boundary. Document the permitted files, evidence revisions,
collection method, handling restrictions and accountable recipient.

For every intake ask whether the matrix is complete for the assessed scope
(`complete`, `partial` or `unknown`) and whether the client explicitly
requires cross-stage exceptions (`explicit-exception-required` or
`unknown`). Never set these fields solely because a stage name contains
PROD, TEST or DEV. The local analyzer uses the declared client policy;
the role interprets its applicability and authority.

### Structure the baseline

Create a JSON document conforming to
`jai.network-segmentation-evidence/v1`. Its top-level fields identify
the assessment and its current versioned policy context.

| Record group | What the operator supplies |
| --- | --- |
| `assessment_id`, `scope_ref`, `as_of`, `matrix_revision`, `matrix_coverage`, `cross_stage_policy` | Exact intake identity, comparison time (ISO 8601 with timezone), approved policy revision and applicability decisions. |
| `networks`, `address_objects` | Separate CIDR inventory and firewall address object records. A static IP object or group can contain multiple CIDRs. |
| `zones`, `stages` | Client-defined taxonomy with attributable source references. |
| `approved_assignments` | Network, zone, stage, approval reference and provenance. These alone establish an approved mapping. |
| `candidate_assignments` | Proposed or unresolved records, including nullable zone/stage. These can guide evidence requests. |
| `enforcement_points` | Vendor, deployment platform, source and optionally reviewed control observations. |
| `policies`, `rules` | Existing reviewed canonical policy evidence or output from the adapters. Keep these arrays empty when the adapter outputs will populate them. |
| `communication_requirements` | Directional source and destination zone/stage, approved service intervals, decision, approval, applicable exception and provenance. |
| `observed_traffic` | Optional scoped observations with source and destination network IDs, service, start/end, enforcement point, action, count and source. |
| `paths` | Optional endpoint/network identities, enforcement point sequence, route, NAT, endpoint and cloud-control references, declared coverage and source. |

Empty arrays show which record categories have no supplied entries.
Retain uncertainty about the underlying evidence unless its absence has
been established in scope. Do not copy a vendor zone into an approved
client zone assignment without authority. Do not infer stage from an
address, object name or virtual network name. A rule's original approval,
exception, expiry or hit counter evidence can be supplied as separate
authoritative references in the rule record after normalization. The
canonical rule ID and source binding let the operator attach those records
deterministically. Treat a narrative name or ticket number as an evidence lead until
the corresponding record is reviewed.

### Understand the local and reviewed outputs

The normalization output `jai.network-policy-normalization/v1` contains
`scope_ref`, canonical `address_objects`, `policies`, `rules` and
`coverage`. Inspect the count, `complete` flag and limitations for each
source before merging. The assembly step creates one canonical assessment
input; it retains the client baseline and source-linked normalized records.

The analysis output `jai.network-segmentation-findings/v1` contains
the exact input digest, registered method binding and criterion revisions,
`findings`, `communications`, `unmapped_networks` and `coverage`.
Findings identify a check, scoped subject, status, reason and related
references. Communication rows retain the symbolic address/service
fragment and exact rule or traffic/requirement references.

| Status | Meaning |
| --- | --- |
| `conforming` | The scoped technical comparison supports the applicable declared criterion. |
| `deviation` | The scoped technical result directly conflicts with the applicable criterion. |
| `indeterminate` | Missing, contradictory or unsupported evidence prevents a conclusion. |
| `observation` | A technical fact or potential issue needs professional interpretation and applicable supporting criteria. |

Distinguish these from the report disposition. An indeterminate mandatory outcome holds the corresponding intended use.
The independently reviewed report requires its own accountable usable,
limited, deferred or cancelled disposition.

## Local execution and confidentiality

The maintained Python components require a local Python execution environment
with the repository's `jsonschema` dependency and the installed runtime,
schemas and method manifest. JAI Lite provides the advisory workflow and
evidence reasoning guidance. Deterministic analysis runs only where those
local execution capabilities are available.

Use an approved evidence copy in private operator-controlled storage. The
workflow establishes scope and custody using the same evidence authorization
and referral boundary as technical security evidence assessment. These
components perform no remote inquiry, administrative operation or automatic
collection. They read an explicitly supplied file and create a fresh
owner-only output file. Use a protected directory appropriate to the
classification. Keep the native export, normalized evidence and full
findings report outside model context.

```text
python3 NETWORK_POLICY_ADAPTERS_PY normalize SUPPLIED_EXPORT_JSON PRIVATE_NORMALIZED_JSON
python3 NETWORK_POLICY_ADAPTERS_PY assemble APPROVED_BASELINE_JSON PRIVATE_EVIDENCE_JSON PRIVATE_NORMALIZED_JSON ...
python3 NETWORK_SEGMENTATION_PY PRIVATE_EVIDENCE_JSON PRIVATE_REPORT_JSON --manifest METHOD_MANIFEST_JSON
```


For a matching installed native runtime, the standard shared house contains
the tools under `~/.ai/it-role-house/tools/`, the schemas under
`~/.ai/it-role-house/schema/contracts/` and the manifest under
`~/.ai/it-role-house/skills/it-role-workflows/references/`. In a repository
checkout the corresponding locations are `.ai/runtime/tools/`,
`.ai/runtime/schema/contracts/` and
`.ai/skills/it-role-workflows/references/`. Use the actual installed
locations and version for the selected engagement. For example, from a
matching source checkout with approved local files:

```bash
runtime=.ai/runtime/tools
manifest=.ai/skills/it-role-workflows/references/technical-security-evidence-methods.v1.json
python3 "$runtime/network_policy_adapters.py" normalize "$export_json" "$normalized_json"
python3 "$runtime/network_policy_adapters.py" assemble "$baseline_json" "$assessment_input_json" "$normalized_json"
python3 "$runtime/network_segmentation.py" "$assessment_input_json" "$private_report_json" --manifest "$manifest"
```

Set the five file variables to approved absolute paths on a protected local
filesystem before execution. Repeat normalization for each distinct export
and pass all the resulting output paths to the same assembly command.
Each output path must be fresh. For a fully reviewed canonical input,
execute the analyzer directly. The repository fixtures in
`tests/fixtures/network-segmentation/` are synthetic and can be used
offline to practice the commands.

The operator may also supply directly reviewed canonical evidence meeting
the v1 contract. The assembly helper checks exact assessment scope,
enforcement inventory, rule-policy bindings and collision-free record
identities. It retains original source references and adds normalized
policy and address information without modifying the approved assignments.
Reconcile actual product version, edition, installed policy and evidence
freshness independently before employing the selected semantics.

The local analyzer emits precise finding identifiers and the exact report
input digest. To share findings, the host selects exact finding IDs, obtains
verified permission records for the exact report digest, recipient, scope
and security-assessment purpose, and invokes `project_findings`. This uses
the existing referral precondition check with the current clock. A locally
retained secret creates stable HMAC-SHA-256 pseudonyms for the report,
subjects, findings and related references. The projection permits only
registered check, criterion, status and reason values. It includes no raw
addresses, rule descriptions, source locations, native rule contents or
secret material. Keep the private mapping and original evidence attributable
locally. An absent, expired, ambiguous or out-of-scope permission holds the
transfer. This function evaluates previously verified permission records;
the host's governing authority provides and verifies them.

## Supported adapter formats

The normalization wrapper `jai.network-policy-export/v1` contains exactly
`schema`, `format`, `assessment_scope_ref`, `policy_id`,
`enforcement_point`, `scope`, `source_ref`, `source_revision`,
`semantic_review_ref`, `default_action`, `nat_status` and `payload`.
`scope` identifies the evaluated policy boundary and
`assessment_scope_ref` the approved assessment context. The source reference
must uniquely identify the supplied export bytes and revision. The host
computes the source digest from those bytes. The review reference identifies
the accountable professional's review of completeness and semantics of
this exact source, and is nullable when that review is unavailable.

The adapters preserve rule identity, order, hierarchy, scope, selectors,
action, enabled state, logging, applicable NAT references and local
provenance. Approval, exception, expiry and hit-observation evidence can be
joined separately from authoritative records. The adapter does not invent
those values. Every adapter returns explicit partial or complete evidence
coverage and unresolved features. Complete means complete for the declared
supported, reviewed static policy scope.

### Check Point Management API

Format `check-point-management-ranges/v2.2.1` uses saved Management API
`show-access-rulebase` JSON responses with `show-as-ranges=true`.
The vendor documents this form with a maximum of 20 rules per response
and supplies examples of `source-ranges`, `destination-ranges`,
`service-ranges`, `objects-dictionary`, and the ordered rulebase.

The Check Point policy owner exports the applicable installed policy
package/layer and records the gateway target, management/API version,
deployed revisions and assessment window. Ask that owner for the
read-only Management API result pages corresponding to the actual scope.
The following illustrates the documented request parameters for a
fictional layer; it is an evidence request description for the authorized
operator.

```json
{
  "name": "Example layer",
  "offset": 0,
  "limit": 20,
  "show-as-ranges": "true"
}
```

The operator collects successive pages until the reported total is covered,
preserves each original result and the object dictionaries, and verifies
all pages describe the same layer and version. Include a separate review
of applied targets, implied rules, ordered and inline layers and any
relevant NAT relationships. The JAI adapter consumes the saved JSON
responses; authentication material, management session identifiers and
credentials stay with the approved operator. Assemble the response pages
inside the versioned normalization wrapper. The fixture
`check-point-ranges.json` illustrates a two-page response in reverse
input page order and the actual normalized order will follow rule numbers.

The operator provides all pages for one identified layer in the wrapper
`payload.pages`. Each page retains `uid`, `from`, `to`, `total`,
`rulebase`, and `objects-dictionary`. Supply `package_uid`, `layer_uid`,
`applicable_target_uids` and boolean review conditions
`single_ordered_layer`, `implied_rules_resolved`, and
`target_scope_verified`. A true condition requires attributable review
that the scope is one ordered terminating layer, applicable implied rules
are absent from the evaluated flow scope or fully represented in the
reviewed effective evidence, and every evaluated target relationship is
established. Do not mark the conditions true simply because a page parsed.

Static IPv4/IPv6 ranges are symbolically normalized. TCP/UDP ranges and
the documented Any object, access-rule UIDs, section UIDs, rule numbers,
Accept/Drop/Reject actions and recognized logging objects are preserved.
The supplied object dictionary resolves referenced actions, targets,
conditions and logging objects. Page gaps, unresolved dynamic objects,
exclusions, negation, inline layers, identity/captive portal, non-Any VPN,
content or time constraints, unreviewed fields and unresolved target
relationships hold exact-policy conclusions. Multiple ordered layers,
actual implied-rule placement and NAT require separately reviewed
normalized evidence when their native semantics cannot be represented.

[Check Point Management API official documentation and examples](https://sc1.checkpoint.com/documents/latest/APIs/#web/show-access-rulebase~v2.2.1)

### Azure Firewall Policy

Format `azure-firewall-arm-policy/v1` wraps saved ARM policy and
rule-collection-group JSON resources. Put the complete root-to-child
`payload.policy_chain` in order, where each entry holds one native `policy`
resource object and a `rule_collection_groups` array. Preserve resource IDs,
`properties.basePolicy`, group priority, rule collection types and
priorities, collection actions and native rules. Static ARM IP Groups
may be supplied in `payload.ip_groups` with the resource ID and
`properties.ipAddresses`. The adapter resolves these references locally.

Ask the Azure network owner to export the approved resource JSON for the
selected deployed Firewall Policy and every parent policy, together with
the complete rule collection groups for each policy. An ARM resource
representation with `id` and `properties` is suitable; the expected
group has `properties.priority` and `properties.ruleCollections`.
An inventory list without full group/rule properties cannot establish
the policy. Save each referenced static IP Group with its resource ID and
`properties.ipAddresses`. Reconcile the actual subscription, resource
group, firewall-to-policy association and policy revision with the
assessment scope before constructing the root-to-child chain. Ask the
owner for evidence of applicable infrastructure filters, DNAT, application
collections, threat intelligence, routing, firewall diagnostic settings
and other controls even where the analyzer cannot evaluate them. The
fixture `azure-arm-policy.json` demonstrates parent precedence over
a numerically higher-priority child group.


The adapter follows the documented precedence of DNAT, network and
application rule types, parent before child policy within a type, then
ascending group and collection priority. It retains collection and rule
identity and local order. Static IPv4 network rules with IP selectors,
resolved IP Groups, TCP, UDP, ICMP and documented Any behavior are
supported. Azure Firewall's documented default-deny behavior applies to
the scoped supported policy only where platform infrastructure and other
filters have been reconciled. The required review flags
`hierarchy_complete`, `platform_filters_resolved`, and
`ip_only_scope_verified` require evidence from the exact policy and scope.
An explicitly allowed fallback contradicts the documented Azure behavior
and is rejected.

DNAT and application rule collections are retained as unsupported
features, and hold effective conclusions. FQDN selectors, service tags
without supplied static expansion, geo/Kubernetes selectors, IDPS,
threat intelligence, infrastructure FQDN defaults, NAT and IPv6
behavior require separate evidence and scope. Logging diagnostics are
reviewed at the enforcement point, rather than fabricated per rule.
The adapter does not model stateful return traffic or inspection features.

[Azure Firewall rule processing and priority](https://learn.microsoft.com/en-us/azure/firewall/rule-processing)
[Azure ARM Firewall Policy rule collection group resource](https://learn.microsoft.com/en-us/azure/templates/microsoft.network/firewallpolicies/rulecollectiongroups)

### Palo Alto Networks NGFW

Format `pan-os-reviewed-policy/v1` is JAI's reviewed normalized intake
for PAN-OS 11.1 security policy and Panorama-managed deployments. It is
derived from the documented policy evaluation hierarchy. The available
public documentation establishes order and matching, but does not
qualify an arbitrary native full merged-export structure; this adapter
therefore requires an operator-reviewed extraction instead of claiming
a generic native XML parser.

The PAN-OS or Panorama owner supplies attributable active/effective
configuration and the applied shared, ancestor and local rulebases for
the exact device or vsys. Record the PAN-OS version, device group chain,
security zones, inheritance/override context, and whether the source is
active or candidate configuration. The documented XML API distinguishes
active configuration retrieval (action `show`) from candidate retrieval
(action `get`); a candidate record must not be passed off as installed
policy. The approved operator can use their established read-only export
procedure and retain the original sources locally. A qualified operator
then constructs the reviewed extract below, expanding supported static
address/service objects according to the actual applicable hierarchy and
preserving conditional features. Ask for explicit missing or unresolved
objects instead of approximating their match semantics. The fixture
`pan-os-reviewed-policy.json` demonstrates independent shared/device,
local and post-rule ordering.


Supply `payload.device_group_chain` beginning with `shared`, followed by
the actual ancestor-to-child device group chain. `payload.address_objects`
contains named reviewed CIDR lists. `payload.blocks` contains a record for
every context and phase, including explicit empty blocks with
`context`, `kind` and ordered `rules`. Kinds are `pre` and `post`
for shared and device groups, and `local` and `default` for the selected
vsys policy identity. The adapter orders shared and ancestor pre-rules,
child pre-rules, local rules, child post-rules, ancestor post-rules,
shared post-rules and defaults. Missing blocks hold exact conclusions.

Each normalized rule supplies `name`, `source`, `destination`,
`from_zones`, `to_zones`, explicit numeric-protocol `services`,
`applications`, `users`, `conditional_features`, `negate_source`,
`negate_destination`, `action`, `enabled`, `log_start` and `log_end`.
Use `any` for documented universal address, zone, user and application
selectors. Address references resolve to the separately supplied static
CIDR objects. Services are already resolved protocol and port intervals.
Preserve actual device group and inherited object choice in the reviewed
extract. This adapter does not infer inherited object overrides.

The review conditions `hierarchy_complete`, `zone_scope_resolved`,
`defaults_resolved`, and `conditional_controls_resolved` must hold for
the exact evaluated scope. Vendor zone-constrained rules, App-ID, User-ID,
negation, dynamic address groups, service application-default, schedules,
wildcard URL categories, authorization policy and conditional controls
require supported static resolution or remain unsupported. The adapter
retains vendor zone selectors, even when their effect remains unresolved.
PAN-OS defaults differ between intrazone allowance and interzone denial.
A scalar fallback action is valid only for a separately established
scope where it represents the actual applicable reviewed behavior.
Record both defaults and any overrides through normalized evidence or
leave the policy partial.

[PAN-OS security policy matching and defaults](https://docs.paloaltonetworks.com/pan-os/11-1/pan-os-admin/policy/security-policy)
[Panorama device groups and evaluation order](https://docs.paloaltonetworks.com/panorama/11-1/panorama-admin/panorama-overview/centralized-firewall-configuration-and-update-management/device-groups/device-group-policies)
[PAN-OS XML API active and candidate configuration retrieval reference](https://docs.paloaltonetworks.com/pan-os/11-1/pan-os-panorama-api/pan-os-xml-api-request-types/configuration-api)

## Deterministic analysis and interpretation

The supported normalized policy model is
`ordered-first-match-ip-service/v1`. Its exact scope is a reviewed total
ordering of terminating static IP and service matches, on identified
enforcement points, for initiation of new traffic. The policy must be
complete for that scope with no unresolved applicable semantics or NAT.
For each address family the analyzer operates on symbolic integer ranges;
for services the protocol number and destination port interval establish
the matching dimensions. TCP and UDP have explicit port intervals;
other protocols use 0–65535 as a non-port placeholder. Any protocol is
represented by `any` and the full interval. No individual IP addresses
are enumerated. Prefix and service indexes choose selective candidate
matches and ordered symbolic subtraction establishes covered portions.
Fragment and candidate bounds produce scoped indeterminate records.
A partial policy may still yield rule observations and potential overlaps.
Competing policy models with the same enforcement point and policy scope
hold exact conclusions until the responsible duty supplies a single reviewed
effective model, preserving applicable hierarchy and ordering.

The runtime evaluates the registered checks for:

- Missing and conflicting zone or stage assignments, overlapping network
  inventory and unmapped selectors.
- Configured permit fragments compared with approved zone/stage service
  matrix fragments, explicit prohibitions and cross-stage exceptions.
  Missing matrix coverage, conflicting matrix requirements and contradictory
  source evidence remain unresolved. Explicit cross-stage exception
  requirements apply only when evidenced by the bank policy.
- Reviewed default-deny fallback or a demonstrated unmatched space in
  a complete default-allow policy. An explicit catch-all deny must retain
  effective unmatched traffic after preceding rules. A fully shadowed
  catch-all or bounded unresolved residual remains indeterminate. A
  configured denial fallback is scoped to unmatched traffic; broader
  configured permits require separate rule and policy assessment.
- Unrestricted address and service selectors, duplicate match/action,
  fully or partially shadowed ordered rules and opposite-action overlaps.
  Breadth, actual business need, narrower broad ranges, and severity depend
  on the bank's policy and intended communication.
- Disabled and expired rules, missing approval and missing or disabled
  rule logging. An expiry is a recorded governance deviation for an
  enabled rule. Logging and rule approval evidence require independent
  review of the governing requirement.
- Zero hit counters with a source-bound observation window, reset,
  unchanged-rule and logging coverage evidence. A zero count establishes
  only the count in an evidenced period and never establishes that a
  rule is unused.
- Attributable control observations on management access, anti-spoofing,
  periodic rule review and logging coverage. These are professional
  observations and absence or contradiction remains indeterminate.
- Configured within-zone traffic as a lateral movement assessment lead,
  and missing policy and topology evidence on inventoried enforcement
  points and paths.

Communication rows distinguish approved or prohibited policy requirements,
configured permit or denial at the evaluated enforcement point, observed
traffic and its recorded action, and reachability. Independent baseline
requirement and traffic observations remain visible, even where an
evaluated configured fragment references them. A network-granular
observation supports occurrence in that network/service scope; a narrower
selector needs narrower observation evidence. Denied traffic records
document attempts at an enforcement point. An observed permitted flow
that the current supplied matrix prohibits is a comparator discrepancy
for professional review. Historical nonconformance requires evidence that
the matrix requirement was applicable during the observation interval.
End-to-end reachability
remains indeterminate: the local implementation does not solve routing,
NAT, endpoint placement, stateful return paths, cloud security groups,
network ACLs or additional enforcement semantics. Supply Azure and AWS
route, endpoint, NAT and cloud-control evidence in the versioned path
records for independent examination. No configured permit is proof of
effective end-to-end reachability.


## Troubleshoot a held or partial result

| Symptom | Check or next evidence request |
| --- | --- |
| Normalization stops with `Normalization held: invalid evidence or unavailable private output.` | Check the wrapper version, format, required payload fields, unique native identities and the output path. Use a fresh private destination. Verify the source locally; the CLI diagnostic omits raw configuration values. |
| Check Point coverage is partial | Check page totals and rule numbers, the same package/layer, object dictionaries, target scope and unresolved conditional/implied rules. Obtain the missing review or use an attributable normalized record for unsupported semantics. |
| Azure coverage is partial | Check the complete parent hierarchy, collection types and priority, referenced IP Groups, source/destination selectors and the platform/IP-only review conditions. Hold native DNAT/application or dynamic-selector conclusions. |
| PAN-OS coverage is partial | Check every pre/local/post/default block, inherited object selection, actual vendor zones, application and user restrictions, conditional features and both default policies. A true review flag without evidence cannot complete coverage. |
| Assembly stops | Check exact assessment scope references, policy/enforcement identities, vendor, source revisions and collision-free record IDs. |
| Analysis reports competing policy models for one point and scope | Obtain one reviewed effective model of the applicable policy hierarchy. The assembly can retain competing evidence; exact policy, default behavior and configured flow conclusions stay indeterminate until it is reconciled. |
| Analysis stops with `Network assessment held: invalid evidence or unavailable private output.` | Validate canonical schema, unique assignment/network IDs and source digests, selected manifest and freshness of the output path. Reconcile contradictory input rather than editing out an evidence gap. |
| A rule has configured traffic but its assignment, approval or reachability is indeterminate | Identify the affected network, rule, approval or path evidence. Ask the responsible owner for exact revisions; keep the related scope pending. |
| A zero counter, disabled rule or overlap has an observation | Check the interval, counter resets, policy stability, actual control intent and owner record. Interpret the observation in context before assigning risk or requesting deletion. |
| Transfer is held | Verify current permission for the exact report digest, finding and recipient through the existing authority mechanism. Use the approved projection on the local host after the authority record is verified. |

For a new evidence version, retain the previous local report and source
binding, update only the affected scope, produce a fresh report and ask
the independent reviewer to review the changed conclusions.

## From technical findings to accountable remediation

A configured permit in a prohibited matrix fragment is a bounded
technical deviation. It becomes a business risk analysis when the risk
owner establishes affected services, data sensitivity, plausible threat
and demonstrated exposure. Scope and residual uncertainty remain visible.
Prioritize consideration of unauthorized cross-stage access, critical
service boundary deviations, unconstrained management access and
enforcement coverage gaps using the bank's actual impact criteria.

| Finding type | Example proposed treatment and acceptance evidence |
| --- | --- |
| Explicit matrix prohibition with a configured permit | Network control owner validates the requirement and dependencies, proposes narrowing or blocking the identified match, and obtains separate change approval and post-change comparison evidence. |
| Missing approved network assignment | Network/IPAM owner obtains and records the authoritative assignment. The next local comparison uses the approved new version. |
| Duplicate, shadowed or broad selector | Rule owner reviews business intent, approved exceptions, recent changes and actual traffic scope. A removal or narrowing proposal needs independent impact review and controlled change evidence. |
| Rule approval, periodic review, logging or anti-spoofing evidence missing | Responsible owner returns the requested records or a documented gap; the reviewer assesses the actual evidence against applicable criteria. |
| Unsupported semantics or unavailable route/NAT/endpoint evidence | Relevant platform/network owner supplies an attributable supported extract or additional evidence; the reviewer limits any effective-policy or reachability conclusion until resolved. |

The IT Risk Manager records the technical status, justification,
business impact, priority, proposed action, accountable owner, dependencies,
required acceptance evidence and authority for each recommended treatment.
Do not equate an observation with a material vulnerability or use a
remediation recommendation as a change authorization. Confirm the
implementation and subsequent control effectiveness in the appropriate
separate change and assurance workflow.

## Assessment disposition

The private structured evidence remains in approved local custody. Network,
security and risk duties receive only an authorized compact finding projection
or explicitly approved local access to the relevant evidence. The assessment report records coverage, source and criterion
revisions, assessment limitations, client-policy deviations, exceptions,
risk significance and prioritized remediation. The independent reviewer
assesses the exact report, method scope, evidence attribution and missing
questions. The accountable owner records the usable, limited, deferred
or cancelled disposition and the approved referrals where applicable.
A technical finding does not authorize implementation or waive
independence or human authority.

The common banking ICT applicability guidance separates the bank's
approved policy, applicable regulation, industry practice and vendor
guidance. ATT&CK T1021 (Remote Services), T1078 (Valid Accounts) and
T1046 (Network Service Scanning) can contextualize the management-plane
and lateral-movement questions. They do not establish technical evidence
or regulatory conformity.
[MITRE ATT&CK Enterprise](https://attack.mitre.org/matrices/enterprise/)
