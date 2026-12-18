# Assess network segmentation with supplied evidence

## Choose the assessment question

A fictional bank wants to assess whether its deployed segmentation supports
its approved security-zone communication policy and stage separation
requirements. Its approved business question is whether the assessed
enforcement boundaries support the specified allowed communications and
whether technical deviations need remediation. The accountable network
control owner owns the assessment disposition. The service and risk owners
assess business impact and treatment priorities.

This case follows the
[network security segmentation assessment workflow](../../workflow-library/network-security-segmentation-assessment.md).
It uses small synthetic examples of Check Point Management API, Azure
Firewall Policy and reviewed PAN-OS evidence, together with a normalized
policy for separate acceptance cases. A repeatable local scale fixture
uses eight zones, three stages and 14,500 rules at five enforcement points.
No production environment, real bank records or live collection are needed.

### Who should use this case

The intended readers are assessment leads, network/security architects,
firewall engineers, security engineers, risk managers and independent
reviewers. An owner who needs an advisory plan or a draft report can use
the same workflow in JAI Lite. Running the local analysis requires the
matching native runtime or repository checkout, Python 3 and the runtime
`jsonschema` dependency. See
[Choose your assessment setup](../../using/workflows.md#run-specialist-assessments-in-your-jai-setup)
and the [installation guide](../../getting-started/install.md).

## 1. Prepare the engagement scope and inputs

In a real engagement establish the exact subjects and intended use,
the bank's approved policy, accountable participants, evidence
authorization and independent review requirements before acquiring
evidence. Record this in the assessment scope; the approved handling
boundary identifies the local operator who holds the source copies and
the authorized receiving duties. The workflow and assessment tools use
supplied evidence. Actual firewall access, policy changes and evidence
transfers require their own applicable authority.

Use the following evidence checklist.

| Input | Why the assessment needs it |
| --- | --- |
| Approved zone/stage guidelines and communication matrix | Establishes the expected communication and applicable cross-stage exception rules. |
| Network inventory and current approved assignments | Connects each source and destination to the client's actual taxonomy. |
| Product/version and enforcement inventory | Determines applicable configuration format, hierarchy and rule scope. |
| Approved configuration and object exports | Supports normalized configuration conclusions within documented semantics. |
| Actual route/NAT, endpoint, additional enforcement and cloud-control evidence, where available | Supports independent examination of end-to-end coverage. |
| Traffic observations with interval, recorded action, counter/reset conditions and scope, where available | Supports observed communication and rule-usage questions. |
| Rule approvals, exceptions, management access, logging, anti-spoofing and periodic review records, where available | Supports interpretation of control and governance questions. |

For a European bank, consult the
[banking ICT applicability guidance](../../reference/banking-ict-assessment-applicability.md).
Record the applicability of the actual legal requirements, client policy,
industry practice and vendor guidance as separate criterion sources. The
number of zones and stage names belong to the bank's design.

## Run this scenario in the provider CLI

In the provider conversation, enter an ordinary request:

```text
Use network-security-segmentation-assessment for the bank's approved
segmentation scope. Establish the assessment question, applicable policy,
evidence inventory, independent review requirement and receiving duty.
Identify missing or contradictory evidence and the next allowed stage.
Work only with approved supplied evidence and return an assessment and
remediation recommendations with scoped limitations.
```

**Expected handoff.** An assessment scope with the approved matrix revision,
subjects, custody boundary, assessment time, ownership and intended use.
Confirm that the owner can identify the expected outcome and authority
before developing the normalized model.

## 2. Establish the teaching baseline

For this case, work from a JAI source checkout that contains the
`tests/fixtures/network-segmentation/` files. The fixture
`baseline.json` supplies the following fictional client taxonomy.

| Network ID | Address | Client zone | Stage | Assignment |
| --- | --- | --- | --- | --- |
| client | 192.0.2.0/28 | users | PROD | Approved |
| service | 198.51.100.0/28 | servers | PROD | Approved |
| development | 203.0.113.0/28 | developer | DEV | Approved |
| unassigned | 203.0.113.16/28 | users (proposed) | PROD (proposed) | Unresolved |

The example's approved matrix permits the users/PROD to servers/PROD
direction on TCP destination port 443 and explicitly prohibits the reverse
direction. A new approved exception in the exercise permits
developer/DEV to servers/PROD on the same service. The baseline declares
complete matrix coverage for this fictional assessment scope and a
client policy requiring explicit cross-stage exceptions. This makes an
undeclared permitted PROD-to-DEV flow a stage-separation deviation.
The same conclusion in a real engagement requires the actual approved
policy and applicability evidence.

Create a private temporary directory and generate the small worked
assessment input extension. The commands below run in a Bash terminal
from the repository root. They use fictional addresses and records and
produce fresh local paths. The original fixture source references and
approval labels represent teaching data.

```bash
umask 077
work="$(mktemp -d)"
runtime=".ai/runtime/tools"
fixtures="tests/fixtures/network-segmentation"
manifest=".ai/skills/it-role-workflows/references/technical-security-evidence-methods.v1.json"

python3 - "$fixtures/baseline.json" "$work/approved-baseline.json" <<'PY'
import hashlib
import json
import sys
from pathlib import Path

baseline = json.loads(Path(sys.argv[1]).read_bytes())
service = {"protocol": 6, "port_start": 443, "port_end": 443}

def synthetic_source(record):
    data = json.dumps(record, sort_keys=True, separators=(",", ":")).encode()
    return {
        **record,
        "source": {
            "ref": "tutorial-record-" + record["id"],
            "revision": "1",
            "sha256": hashlib.sha256(data).hexdigest(),
            "locator": "record",
        },
    }

for identity, vendor, platform in (
    ("cp-fw", "check-point", "on-premises fixture"),
    ("az-fw", "azure-firewall", "Azure fixture"),
    ("pan-fw", "palo-alto-ngfw", "AWS fixture"),
):
    baseline["enforcement_points"].append(synthetic_source({
        "id": identity, "vendor": vendor, "platform": platform,
        "control_observations": [],
    }))

baseline["communication_requirements"].append(synthetic_source({
    "id": "approved-stage-exception",
    "source_zone": "developer", "destination_zone": "servers",
    "source_stage": "DEV", "destination_stage": "PROD",
    "decision": "allow", "services": [service],
    "approval_ref": "tutorial-matrix-approval",
    "exception_ref": "tutorial-stage-exception",
}))

def rule(identity, order, source, destination, **changes):
    record = {
        "id": identity, "vendor": "normalized", "policy": "policy",
        "original_id": identity, "original_policy_id": "policy",
        "enforcement_point": "fw", "scope": "scope",
        "order": order, "priority": [order], "hierarchy": ["policy"],
        "source_selectors": [source], "destination_selectors": [destination],
        "source_zones": [], "destination_zones": [], "services": [service],
        "action": "allow", "enabled": True, "logging": "enabled",
        "nat_refs": [], "approval_ref": "tutorial-rule-approval",
        "exception_ref": None, "expires_at": None,
        "hit_observation": None, "unsupported_features": [],
    }
    record.update(changes)
    return synthetic_source(record)

zero_hits = {
    "count": 0, "start": None, "end": None, "reset_status": "unknown",
    "rule_unchanged": "unknown", "logging_coverage": "unknown",
}
zero_hits["source"] = synthetic_source({
    "id": "zero-hit-counter", **zero_hits,
})["source"]

baseline["rules"] = [
    rule("allowed", 1, "client-half", "service"),
    rule("duplicate", 2, "client-half", "service"),
    rule("shadowed", 3, "client-half", "service", action="deny"),
    rule("partial", 4, "client", "service"),
    rule("prohibited", 5, "service", "client", approval_ref=None,
         hit_observation=zero_hits),
    rule("unmapped", 6, "unassigned", "service"),
    rule("cross-stage", 7, "client", "development"),
    rule("approved-exception", 8, "development", "service",
         exception_ref="tutorial-stage-exception"),
    rule("disabled", 9, "development", "client", enabled=False),
]

baseline["observed_traffic"] = [synthetic_source({
    "id": "historical-permit",
    "source_network": "service", "destination_network": "client",
    "service": service, "start": "2026-12-17T00:00:00Z",
    "end": "2026-12-18T00:00:00Z", "enforcement_point": "fw",
    "action": "allow", "count": 2,
})]

baseline["paths"] = [synthetic_source({
    "id": "incomplete-cloud-path", "source_network": "client",
    "destination_network": "service", "enforcement_points": ["fw", "az-fw"],
    "route_refs": [], "nat_refs": [], "endpoint_refs": [],
    "cloud_control_refs": [], "coverage": "partial",
})]

Path(sys.argv[2]).write_text(json.dumps(baseline, indent=2) + "\n")
PY

printf 'Private exercise directory: %s\n' "$work"
```

The generated input contains the fixture's reviewed normalized seed policy
and additional fictional records to demonstrate expected outcomes. In
a real assessment an engineer must supply authoritative assignment,
approval, exception and source records. The tutorial labels are simulated
authority references.

**Expected handoff.** A versioned approved zoning/stage baseline, network and
enforcement inventory, explicit unmapped register and assessment plan.
The network architect asks the IPAM or network owner for the missing
assignment for `unassigned`; the proposed users/PROD record remains
separate. Proceed with unaffected scoped evidence, retaining the limitation.

## 3. Normalize the three supplied firewall evidence formats

The Firewall and Perimeter Engineer selects the applicable adapter using
the [network segmentation methods](../../reference/network-segmentation-methods.md).
Each fixture is a supported versioned wrapper carrying the source export,
review context and exact assessment scope.

| Adapter fixture | Simulated evidence source | What this exercises |
| --- | --- | --- |
| `check-point-ranges.json` | Saved Check Point Management API `show-access-rulebase` range responses | Paged rule order, static address and service ranges, object dictionary, package/layer and applicable target review. |
| `azure-arm-policy.json` | Saved ARM root/child Firewall Policy and rule collection group resource JSON | Parent precedence, rule collection priority, static IP Groups, IPv4 service selectors and actions. |
| `pan-os-reviewed-policy.json` | Reviewed PAN-OS effective policy extract | Shared and device-group pre-rules, local rules, post-rules, resolved address/service references and default-scope review. |

In a real assessment, the authorized Check Point owner retrieves all
saved result pages for the installed package/layer and verifies the
target, implied and inline-rule applicability. The Azure owner supplies
the deployed root-to-child policy chain, full group resources and
referenced static IP Groups. The PAN-OS owner supplies the reviewed
active-policy extract with applicable inheritance and default policies;
the maintained adapter accepts this documented normalized format.
Record source version and handling scope for each evidence delivery.
The local tools neither request credentials nor contact the devices.

Continue in the same terminal:

```bash
python3 "$runtime/network_policy_adapters.py" normalize \
  "$fixtures/check-point-ranges.json" "$work/cp-normalized.json"

python3 "$runtime/network_policy_adapters.py" normalize \
  "$fixtures/azure-arm-policy.json" "$work/azure-normalized.json"

python3 "$runtime/network_policy_adapters.py" normalize \
  "$fixtures/pan-os-reviewed-policy.json" "$work/pan-normalized.json"

python3 - "$work" <<'PY'
import json
import sys
from pathlib import Path

work = Path(sys.argv[1])
for filename in ("cp-normalized.json", "azure-normalized.json", "pan-normalized.json"):
    result = json.loads((work / filename).read_bytes())
    print(filename, result["coverage"])
    print("ordered actions:", [rule["action"] for rule in result["rules"]])
PY
```

For these fixtures the coverage records are complete for the declared
supported static policy scopes, with 2 Check Point, 2 Azure and 3 PAN-OS
rules. The ordered actions are allow/deny, allow/deny and allow/deny/deny
respectively. The Check Point fixture deliberately supplies its pages
out of order; the adapter reconstructs order by rule number. The Azure
parent allow precedes a child deny despite the child's smaller priority
number. The PAN-OS pre-rule allow precedes the local and post-rule denials.

The normalized output carries original and host-assigned rule IDs,
vendor, policy scope, hierarchy, numeric ordering, source and destination
selectors, services, action, enabled state, logging, NAT references and
local source digest and locator. The supplied native evidence and full
normalized output remain local.

**Checkpoint.** Read each coverage result and inspect unsupported
features before assembly. A complete adapter result is a scoped policy
normalization result. Its exact source and review prerequisites still
apply.

## 4. Assemble and analyze the assessment

The Security Engineer combines the approved baseline and the three adapter
outputs. The local assembly function refuses cross-scope output,
inconsistent policy/enforcement references and collisions. Network
assignments remain unchanged.

```bash
python3 "$runtime/network_policy_adapters.py" assemble \
  "$work/approved-baseline.json" "$work/assessment-input.json" \
  "$work/cp-normalized.json" "$work/azure-normalized.json" "$work/pan-normalized.json"

python3 "$runtime/network_segmentation.py" \
  "$work/assessment-input.json" "$work/report.json" --manifest "$manifest"

python3 - "$work/report.json" <<'PY'
import json
import sys
from pathlib import Path

report = json.loads(Path(sys.argv[1]).read_bytes())
print("Method:", report["method"]["id"], report["method"]["revision"])
print("Rule coverage:", {
    key: report["coverage"][key]
    for key in ("rules", "enabled_rules", "exact_policy_rules", "policies_evaluated")
})
print("Unmapped:", report["unmapped_networks"])
for finding in report["findings"]:
    if finding["subject"] in {
        "prohibited", "unmapped", "cross-stage", "approved-exception",
        "duplicate", "shadowed", "partial", "disabled",
        "historical-permit", "incomplete-cloud-path", "fw",
    } and finding["check"] in {
        "matrix-conformance", "stage-separation", "duplicate-rule", "shadowing",
        "rule-approval", "disabled-rule", "reachability", "hit-observation",
        "management-access",
    }:
        print(finding["subject"], finding["check"], finding["status"], finding["reason"])
PY
```

The report carries the exact SHA-256 of the supplied assessment input,
the method manifest digest, criterion ID/revision mapping and the local
findings. The analysis processes symbolic address ranges, services,
policy precedence and indexed matching locally. It uses no LLM
for deterministic rule matching or identifier generation.

The local teaching run evaluates 16 supplied rules, of which 15 are
enabled and within the supported exact static model, across four
policies. The unmapped register contains `unassigned`.

Representative local output from this teaching run:

| Scoped subject | Check | Status | Reason |
| --- | --- | --- | --- |
| prohibited | matrix-conformance | deviation | explicit-matrix-prohibition |
| prohibited | rule-approval | indeterminate | missing-rule-approval |
| prohibited | hit-observation | indeterminate | zero-hits-without-reliable-period |
| unmapped | matrix-conformance | indeterminate | unresolved-zone-or-stage |
| cross-stage | stage-separation | deviation | cross-stage-communication-without-established-exception |
| approved-exception | stage-separation | conforming | explicitly-approved-stage-exception |
| duplicate | duplicate-rule | observation | same-match-and-action |
| shadowed | shadowing | observation | fully-shadowed |
| partial | shadowing | observation | partially-shadowed |
| disabled | disabled-rule | observation | rule-disabled |
| historical-permit | matrix-conformance | observation | observed-permitted-traffic-differs-from-current-matrix |
| incomplete-cloud-path | reachability | indeterminate | path-topology-or-control-evidence-incomplete |
| fw | management-access | indeterminate | missing-or-conflicting-control-evidence |

Inspect the communication comparison independently of the findings:

```bash
python3 - "$work/report.json" <<'PY'
import json
import sys
from pathlib import Path

report = json.loads(Path(sys.argv[1]).read_bytes())
for row in report["communications"]:
    if row["rule"] in {"allowed", "prohibited", "unmapped", "cross-stage", "approved-exception"}:
        print(row["rule"], row["approved"], row["configured"],
              row["observed"], row["observed_action"], row["reachable"])
PY
```

The scoped comparison rows from the fixture include:

| Rule | Approved | Configured | Observed | Observed action | Reachable |
| --- | --- | --- | --- | --- | --- |
| allowed | approved | configured | indeterminate | unknown | indeterminate |
| prohibited | prohibited | configured | observed | allow | indeterminate |
| unmapped | indeterminate | configured | indeterminate | unknown | indeterminate |
| cross-stage | indeterminate | configured | indeterminate | unknown | indeterminate |
| approved-exception | approved | configured | indeterminate | unknown | indeterminate |

The approved direction has an approved matrix requirement and a
configured permit. The reverse direction has an explicit prohibition
and a configured permit, yielding the direct technical discrepancy. The
unmapped network has a candidate assignment only, so its approved zone
and stage remain unresolved. The cross-stage permit lacks an applicable
exception; the separate explicitly approved exception has a conforming
stage-comparison result. Traffic observation records and actions remain
separate. The historical observed permitted traffic is a discrepancy
against the currently supplied comparator. A historical violation would
require proof that the matrix requirement applied during the observed
interval.

All reachability fields remain `indeterminate`. Route/NAT, endpoint and
additional enforcement evidence is incomplete and the local analyzer
does not simulate end-to-end paths. Use the reviewed path evidence to
scope follow-up assessment.

**Expected handoff.** The normalized configuration input, communication
comparison and structured segmentation/enforcement findings with exact
input and criterion references. Maintain the private native source,
normalized evidence and full report in protected operator storage.

## 5. Exercise a partial source and examine rule quality

A missing page must not be interpreted as a complete firewall policy.
Create a synthetic copy of the Check Point fixture with one page missing,
and clear the review reference for that altered export.

```bash
python3 - "$fixtures/check-point-ranges.json" "$work/cp-incomplete.json" <<'PY'
import json
import sys
from pathlib import Path

export = json.loads(Path(sys.argv[1]).read_bytes())
export["payload"]["pages"].pop()
export["source_ref"] = "tutorial-cp-incomplete"
export["semantic_review_ref"] = None
Path(sys.argv[2]).write_text(json.dumps(export, indent=2) + "\n")
PY

python3 "$runtime/network_policy_adapters.py" normalize \
  "$work/cp-incomplete.json" "$work/cp-incomplete-normalized.json"

python3 - "$work/cp-incomplete-normalized.json" <<'PY'
import json
import sys
from pathlib import Path

result = json.loads(Path(sys.argv[1]).read_bytes())
print(result["coverage"])
PY
```

The coverage is partial, with a missing semantic review and incomplete
page coverage. Ask the configuration owner to reconcile the affected
export and its approval. Keep the incomplete exercise separate from the
earlier report; it represents a different supplied evidence version.

The Security Architect reviews the duplicate, fully and partially
shadowed, disabled and logging/approval observations. Duplicate or
shadowed rules may affect maintainability, while their actual impact
depends on ordering, permitted scope and operating intent. A rule with
zero hits requires its observation window, counter-reset, rule-change
and logging evidence before it can support a limited usage observation.
A rule with missing approval or a missing control observation remains
indeterminate. Rule deletion requires separate impact analysis and
change authority.

**Checkpoint.** Put unsupported vendor semantics, missing rule approval,
management access, logging, anti-spoofing, rule review and topology
evidence in the evidence-gap register. The
[method troubleshooting guidance](../../reference/network-segmentation-methods.md#troubleshoot-a-held-or-partial-result)
describes the local error and partial-coverage conditions.


### Exercise the authorized compact projection

The maintained local `project_findings` API evaluates exact referral
permissions previously verified by the governing authority mechanism.
For a real assessment, the authorized host supplies those records,
actual current time and a locally retained assessment pseudonym key.
The report digest in a referral is the SHA-256 of the canonical JSON
record, while `input_sha256` in the report binds the exact analyzed
input file.

The following local regression uses fictional permission records, a
fixed teaching clock and a fictional key. These values represent test
inputs exclusively. They exercise success and an expired-permission
hold without transferring evidence to any recipient.

```bash
PYTHONPATH="$runtime" python3 - "$work/report.json" <<'PY'
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from network_segmentation import project_findings

report = json.loads(Path(sys.argv[1]).read_bytes())
selected = next(
    finding for finding in report["findings"]
    if finding["subject"] == "prohibited"
    and finding["check"] == "matrix-conformance"
)
canonical = json.dumps(
    report, sort_keys=True, separators=(",", ":"), ensure_ascii=False
).encode()

now = datetime(2026, 12, 18, 18, tzinfo=timezone.utc)
permission = {
    "id": "synthetic-referral",
    "report_sha256": hashlib.sha256(canonical).hexdigest(),
    "finding": selected["id"],
    "recipient": "synthetic-review-duty",
    "scope": report["scope_ref"],
    "purpose": "security-assessment",
    "status": "active",
    "expires_at": "2026-12-18T19:00:00Z",
}
projected = project_findings(
    report, [selected["id"]], [permission],
    recipient="synthetic-review-duty", now=now, key=bytes(range(32)),
)
print(json.dumps(projected, indent=2))

try:
    project_findings(
        report, [selected["id"]],
        [{**permission, "expires_at": now.isoformat()}],
        recipient="synthetic-review-duty", now=now, key=bytes(range(32)),
    )
except ValueError:
    print("Expired synthetic referral: held")
PY
```

The projection returns a pseudonymous report reference, selected finding
and subject references, related pseudonymous references, and the
allowlisted technical check, status, reason and criterion. The selected
finding has check `matrix-conformance`, status `deviation`, reason
`explicit-matrix-prohibition`, and criterion
`network-segmentation-matrix-conformance` revision 1. The expired test
returns a held transfer. Native rule contents, IP addresses, original
source locations and original rule and network identifiers stay private. The host retains
the original mapping and sends only the permitted compact evidence
through the authorized assessment boundary.


## 6. Interpret the findings and prepare treatment recommendations

The IT Risk Manager receives the scoped technical findings and permitted
evidence after the host's authorization and projection boundary. Keep
the attribution map and original records locally. Ask the roles to
associate the findings with the actual client criteria, business
services, impact and accountable owner. The exercise supplies no actual
bank impact tolerance or service classification; proposed priorities
below illustrate the risk question each owner must resolve.

| Finding | Proposed assessment action | Example treatment acceptance evidence |
| --- | --- | --- |
| Explicitly prohibited reverse permit | Confirm the affected business dependencies and security objective; prioritize the scoped deviation with the control owner. | Approved scoped policy change and verified comparison for the exact rule and requirement. |
| Undeclared cross-stage permit | Ask the stage policy owner whether there is an applicable approved exception; if absent, propose controlled isolation treatment. | Valid exception approval and scope, or reviewed correction and post-change evidence. |
| Missing approved assignment | Refer the network ID to the network/IPAM owner for authoritative mapping. | Versioned approved zone/stage assignment and reevaluated comparison. |
| Duplicate, shadowed or broad permit | Review ordering, business intent, possible dependencies and logging/usage evidence. | Independently reviewed candidate change and successful bounded validation if change is authorized. |
| Missing rule approval, control operation or coverage evidence | Request the specific attributable governance or operational evidence from the responsible duty. | Exact evidence version reviewed against the applicable criterion. |

Use the [banking ICT applicability guidance](../../reference/banking-ict-assessment-applicability.md)
to distinguish policy deviation, operational risk and regulatory
applicability. A scoped technical report supports the reviewed decision
on its declared criteria and intended use.

The detailed provider request for this stage can be:

```text
Continue network-security-segmentation-assessment with the approved compact
findings and evidence references from the local run. Bind every conclusion
to the exact input and report revisions, criterion, policy scope and owner.
Keep approved, configured, observed and reachability outcomes separate.
Identify evidence gaps, candidate assignments and unsupported policy
semantics. Interpret business impact and prioritize proposed remediation
using the actual bank's policy and intended use. Produce technical and
executive reports and an exception and recommendation register. Return
each unresolved mandatory criterion and its accountable receiving duty.
```

**Expected handoff.** Draft technical and executive assessment reports,
the approval/exception register, scoped evidence limitations and
prioritized remediation. Recommendations require separate control and
change authority before they become implementation actions.

## 7. Independently review and record the disposition

Ask the independent Internal IT Auditor to inspect the exact report,
method and criterion revisions, source attribution, policy ordering,
comparison scopes, risk interpretation and the evidence-gap register.
They must be independent of preceding assessment authors and control
operators. Rework is returned to the relevant author; the reviewer
verifies the resulting exact revised record.

```text
Independently review the exact network segmentation assessment dossier
against its approved scope, client criteria, evidence and method revisions.
Challenge unsupported effective-policy or reachability claims, missing
assignments, exception validity, rule-quality interpretation, coverage,
business impact and proposed treatment. Record reviewer independence,
located findings, evidence limitations and verdict. Return unresolved
blocking findings to the accountable author. Request the accountable
owner's scoped disposition only when the required review gate holds.
```

This tutorial exercises local deterministic analysis, including supported
and partial evidence. An actual engagement must obtain the applicable
professional review and human authority record. The Control Owner
records the exact reviewed report and intended-use disposition, and
verified referral permission and acknowledgment or held transfer.
Mandatory indeterminate outcomes hold the affected intended use.
The available dispositions are usable, limited, deferred and cancelled,
according to the actual criteria and authority.

The exercise ends at the reviewed assessment and accountable response.
Firewall deployment, rule changes and remediation verification belong to
their separate authorized workflows.

## Optional offline scale exercise

Run the maintained synthetic benchmark from the repository root:

```bash
python3 tests/fixtures/network-segmentation/benchmark.py
```

It creates fictional exports for 4,000, 4,000 and 5,000 Check Point
rules across three enforcement points, 1,000 Azure rules and 500 PAN-OS
rules, with eight client zones and three stages. It measures local JSON
parsing and normalization, canonical assembly, analysis, indexed candidate
comparisons and check coverage. Compare the output on your own local
environment. The fixture is a scale and coverage exercise with known
static-rule semantics; its timings and findings are specific to those
synthetic inputs and the executing host.

## Related guidance

- [Network segmentation specialist workflow](../../workflow-library/network-security-segmentation-assessment.md)
- [Network segmentation evidence methods](../../reference/network-segmentation-methods.md)
- [Technical security evidence assessment](../../workflow-library/technical-security-evidence-assessment.md)
- [Banking ICT assessment applicability](../../reference/banking-ict-assessment-applicability.md)
- [Human authority and escalation](../../operations/human-authority.md)
