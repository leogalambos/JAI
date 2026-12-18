# Assess a fraud monitoring platform with supplied evidence

A fictional EU bank, ACME, needs a cybersecurity assessment of its fraud
monitoring platform. Alice, the assessment sponsor, needs an evidence-based
view of transaction ingestion, administrative control and operational resilience.
Bob, the platform owner, holds the architecture, operational evidence and change
records. The inventory names Feedzai, but the installed version and enabled
modules are unavailable. This is a synthetic teaching exercise with no real
bank, Feedzai deployment, customer transaction or security assessment result.

The exercise follows the [fraud monitoring platform security assessment](../../workflow-library/fraud-monitoring-platform-security-assessment.md)
workflow. Its technical method evaluates reviewed evidence against scoped
criteria. It also distinguishes a cybersecurity finding from a study of fraud
detection accuracy or business effectiveness.

## Prepare the workspace

Create a private working directory for original evidence, normalized intake and
local reports. For a real engagement, the evidence custodian must determine the
permitted sources, processing location, classification, access and disclosure
scope before the first examination. Identify the accountable platform owner,
assessment author, independent reviewer and intended decision. Keep source
records and private reports inside that boundary.

For this exercise, use a new directory containing fictional evidence only. A
local Python 3 environment with the installed JAI runtime or development
checkout and its `jsonschema` dependency is needed for the deterministic step.
Use [fraud monitoring assessment methods](../../reference/fraud-monitoring-assessment-method.md)
for the canonical intake contract and method limitations. Native CLI users
may operate the workflow through their installed JAI skills. Lite users can
practise the evidence requests, role handoffs and interpretation, and need an
authorized local execution environment for the deterministic step.

| Required input | Purpose |
| --- | --- |
| Approved assessment scope, authority, policy revision and receiving duty | Bound the cybersecurity decision and evidence use. |
| Product/version/module inventory and deployment map | Establish actual components, trust boundaries and applicability. Record unknowns when evidence is unavailable. |
| Interface inventory, endpoint identities and evidence of transaction ingestion/failure impact | Bind applicable questions to each exact interface revision. |
| Source and consumer reconciliation evidence | Establish transaction integrity over an aligned interval and understood transformation. |
| Rule and threshold change policy, exact change and audit records | Establish privileged change control and request separate approval evidence. |
| Recovery objectives, dependencies, backup and test records | Distinguish designed recovery from observed service resilience. |

Additional evidence may include model governance, case access, audit coverage,
retention and deletion, security monitoring, vulnerability management, encryption,
and third-party responsibilities. Include relevant evidence according to actual
deployment and criterion applicability. In this example several of these records
are deliberately unavailable; the result must keep the resulting questions open.
The [European banking applicability guidance](../../reference/banking-ict-assessment-applicability.md)
explains how to record regulatory applicability and ask the competent owner for
current applicable requirements.

## Run this scenario in the provider CLI

Use the following short prompt in a JAI-enabled Claude Code or Codex CLI session
operating on your authorized assessment workspace. The workflow key selects a
registered enterprise recipe through the existing `it-role-workflows` skill.

```text
Use fraud-monitoring-platform-security-assessment to assess the supplied
fictional platform deployment against the recorded policy. Plan the evidence,
identify pending questions, and prepare the reviewed findings for its owner.
```

A more detailed request makes the expected evidence and boundaries explicit.

```text
Use JAI's fraud-monitoring-platform-security-assessment, supplied-evidence path.
Assess the synthetic transaction ingestion interface, privileged fraud-rule
change governance, backup and operational resilience. Treat the Feedzai version
and installed modules as unknown. Use existing technical-security evidence
methods only where actual applicability is documented. Retain the source
references and original evidence inside the approved local directory. Interpret
only the compact, authorized evidence projection in this conversation.

Map each criterion to its versioned policy, evidence role, current subject
revision and applicability decision. Report reviewed deviations separately
from missing evidence and limitations. Produce the deployment/interface
baseline, assessment plan, technical and executive findings, prioritized owner
recommendations and evidence requests. Ask an independent reviewer to check the
exact dossier. Hold intended use where mandatory evidence or authority is
missing and record the next receiving duty. Commercial fraud detection
effectiveness remains outside this scope.
```

These prompts request professional assessment work in the provider session.
The deterministic example below can also be run in an ordinary local terminal,
without provider requests. It exercises intake validation and evidence
sufficiency from explicit synthetic reviewed observations.

## 1. Create the synthetic reviewed intake

The fixture contains one transaction interface, a fictional observation of a
reconciliation discrepancy, a privileged rule change with absent approval
evidence, and an observed backup restoration. Service identity authentication
is evidenced for that exact interface. Full service recovery and fail-mode
behavior remain unverified. The deliberately missing installed version means
no product/version-qualified Feedzai control conclusion is possible.

Run the following from the development checkout root to create a fresh temporary
workspace. For an installed runtime, set `JAI_RUNTIME` to the installed common
runtime and `JAI_METHODS` to its workflow reference directory; the files named
below must come from the same applicable source revision.

```bash
export JAI_RUNTIME="$PWD/.ai/runtime"
export JAI_METHODS="$PWD/.ai/skills/it-role-workflows/references"
export FRAUD_DEMO_DIR="$(mktemp -d)/fraud-assessment"
umask 077
mkdir "$FRAUD_DEMO_DIR"
python3 -c 'import jsonschema'
```

Create attributable fictional source files and the normalized intake in that
workspace. The following program explicitly records synthetic professional
observations. Its digest function binds the resulting source bytes to the
fixture, leaving the actual source record under local control. These statuses
are supplied reviewed observations for the exercise; the program performs no
real authentication test, transaction reconciliation, approval check or
recovery test.

```bash
python3 - <<'PY'
import hashlib
import json
import os
from pathlib import Path

work = Path(os.environ['FRAUD_DEMO_DIR'])
sources = work / 'sources'
sources.mkdir()


def source(name, content):
    path = sources / f'{name}.json'
    raw = (json.dumps(content, indent=2, sort_keys=True) + '\n').encode()
    with path.open('xb') as output:
        output.write(raw)
    return {'ref': f'sources/{path.name}', 'revision': '1',
            'sha256': hashlib.sha256(raw).hexdigest()}


policy = 'synthetic-policy-1'
product_record = source('deployment-inventory', {
    'product': 'Feedzai', 'version': None, 'installed_modules': None,
    'deployment_model': 'synthetic-private-cloud',
    'limit': 'Installed version and module inventory are not available.'})
interface_record = source('interface-inventory', {
    'interface': 'synthetic-ingestion', 'kind': 'api',
    'sender': 'synthetic-payment-source', 'receiver': 'synthetic-fraud-consumer',
    'transports_transactions': True, 'failure_affects_decisions': True})
intake = {
    'schema_version': 'jai.fraud-monitoring-assessment/1',
    'scope': {'id': 'synthetic-acme-assessment', 'revision': 's1',
              'authorization_ref': 'synthetic-exercise-authority',
              'policy_revision': policy, 'receiving_duty': 'synthetic-platform-owner'},
    'deployment': {'id': 'synthetic-platform', 'revision': 'd1', 'assertions': [{
        'product': 'Feedzai', 'version': None, 'installed_modules': None,
        'deployment_model': 'synthetic-private-cloud', 'source': product_record}]},
    'interfaces': [{'id': 'synthetic-ingestion', 'revision': 'i1', 'kind': 'api',
                    'sender': 'synthetic-payment-source', 'receiver': 'synthetic-fraud-consumer',
                    'source': interface_record}],
    'interface_inventory_complete': True,
    'interface_inventory_source': interface_record,
    'applicability': [], 'observations': [], 'source_applicability': [],
}


def applicability(criterion, scope, evidence):
    intake['applicability'].append({
        'criterion': f'fraud-{criterion}', 'criterion_revision': '1',
        'subject': scope['id'], 'subject_revision': scope['revision'],
        'policy_revision': policy, 'applicable': True, 'source': evidence})


def reviewed(criterion, scope, role, status, content, method='examine'):
    record = source(f'{criterion}-{role}', content)
    intake['observations'].append({
        'criterion': f'fraud-{criterion}', 'criterion_revision': '1',
        'subject': scope['id'], 'subject_revision': scope['revision'],
        'policy_revision': policy, 'format': 'fraud-reviewed-evidence',
        'format_revision': '1', 'evidence_role': role, 'method': method,
        'status': status, 'source': record})
    return record


platform, interface = intake['deployment'], intake['interfaces'][0]
applicability('transaction-integrity', interface, interface_record)
applicability('fail-mode', interface, interface_record)
rules = source('rule-management-applicability', {'rule_management_observed': True})
applicability('rule-change-governance', platform, rules)

reviewed('service-identity-authentication', interface, 'identity-binding', 'conforming',
         {'bound_identity': 'synthetic-service-identity', 'endpoint_pair_reviewed': True})
reviewed('service-identity-authentication', interface, 'authentication-evidence', 'conforming',
         {'authenticated_verification': 'synthetic-observation-of-accepted-peer',
          'scope': interface['id']}, method='test-record')
reviewed('transaction-integrity', interface, 'source-records', 'conforming',
         {'interval': 'synthetic-window-1', 'ids': ['SYN-T1', 'SYN-T2', 'SYN-T3']})
reviewed('transaction-integrity', interface, 'consumer-records', 'conforming',
         {'interval': 'synthetic-window-1', 'ids': ['SYN-T1', 'SYN-T3']})
reviewed('transaction-integrity', interface, 'reconciliation', 'deviation',
         {'interval': 'synthetic-window-1', 'unexplained_missing_ids': ['SYN-T2'],
          'transformation': 'identity-preserving', 'reviewed_source_and_consumer': True})
reviewed('rule-change-governance', platform, 'change-policy', 'conforming',
         {'requires_independent_approval': True})
reviewed('rule-change-governance', platform, 'change-record', 'conforming',
         {'change': 'synthetic-rule-r2', 'implementer': 'synthetic-admin'})
reviewed('rule-change-governance', platform, 'change-audit', 'conforming',
         {'change': 'synthetic-rule-r2', 'actor': 'synthetic-admin',
          'event': 'synthetic-change-recorded'})
reviewed('backup-recovery', platform, 'recovery-objectives', 'conforming',
         {'restore_time_target_minutes': 60, 'scope': 'synthetic-backup-component'})
reviewed('backup-recovery', platform, 'backup-evidence', 'conforming',
         {'backup_protection_reviewed': True, 'scope': 'synthetic-backup-component'})
reviewed('backup-recovery', platform, 'restore-test', 'conforming',
         {'restore_minutes': 42, 'scope': 'synthetic-backup-component',
          'integrity_check_reviewed': True}, method='test-record')
reviewed('operational-resilience', platform, 'resilience-objectives', 'conforming',
         {'service_impact_tolerance_minutes': 120})
reviewed('operational-resilience', platform, 'dependency-analysis', 'conforming',
         {'critical_dependencies': ['synthetic-payment-source', 'synthetic-decision-consumer']})
reviewed('fail-mode', interface, 'failure-policy', 'conforming',
         {'required_failure_treatment': 'synthetic hold transactions for controlled recovery'})
reviewed('fail-mode', interface, 'failure-design', 'conforming',
         {'documented_design': 'synthetic transaction hold on dependency error'})

with (work / 'intake.json').open('x') as output:
    json.dump(intake, output, indent=2)
    output.write('\n')
print('Created synthetic intake and', len(list(sources.iterdir())), 'source records')
PY
```

In this fixture the change policy, change identity and administrative audit are
reviewed. Whether a separate approver authorized the change remains unresolved.
There is no synthetic `approval-review` observation. Source and consumer
population records cover the same synthetic interval, and the explicit
reconciliation observation records a missing transaction. The backup restore is
scoped to one component. The exercise supplies no end-to-end recovery result,
no fail-mode observation and no model-governance applicability decision.

## 2. Run the local evidence assessment

```bash
python3 "$JAI_RUNTIME/tools/fraud_monitoring_assessment.py" \
  "$JAI_METHODS/technical-security-evidence-methods.v1.json" \
  "$FRAUD_DEMO_DIR/intake.json" \
  --local-report "$FRAUD_DEMO_DIR/report.json"
```

The host validates the versioned intake, loads the method and Feedzai profile
from the same manifest directory and writes a private report to a fresh
filename. The report includes host-generated stable finding IDs, source
bindings, exact input/manifest/profile digests, per-criterion status and
missing evidence roles. The output has no automatic disclosure permission.

Review a concise summary locally using only the synthetic report:

```bash
python3 - <<'PY'
import json
import os
from pathlib import Path

report = json.loads((Path(os.environ['FRAUD_DEMO_DIR']) / 'report.json').read_text())
print('Coverage:', report['coverage'])
print('Product profile:', report['product_profile']['status'])
print('Disposition:', report['disposition'])
checks = ['service-identity-authentication', 'transaction-integrity',
          'rule-change-governance', 'backup-recovery', 'operational-resilience',
          'fail-mode', 'model-governance', 'deployment-trust-boundaries']
for check in checks:
    row = next(item for item in report['results'] if item['criterion'] == f'fraud-{check}')
    print(check, row['status'], row['reason'], row['missing_evidence_roles'])
PY
```

The local run produces the following representative synthetic output. Review it
before the professional interpretation step; private source bindings are retained
in `report.json`.

```text
Coverage: {'conforming': 2, 'deviation': 1, 'pending': 17, 'not-applicable': 0}
Product profile: pending-version
Disposition: hold-required-use
service-identity-authentication conforming reviewed-evidence-conforming []
transaction-integrity deviation reviewed-evidence-deviation []
rule-change-governance pending evidence-role-incomplete ['approval-review']
backup-recovery conforming reviewed-evidence-conforming []
operational-resilience pending evidence-role-incomplete ['resilience-test']
fail-mode pending evidence-role-incomplete ['failure-observation']
model-governance pending applicability-unknown-or-conflicting ['model-inventory', 'model-approval', 'model-change-audit']
deployment-trust-boundaries pending deployment-baseline-incomplete ['inventory', 'architecture']
```

## 3. Interpret, prioritize and independently review

| Evidence outcome | Draft accountable recommendation |
| --- | --- |
| Interface service identity authentication conforms | Identity and Access Management Engineer retains the exact endpoint and authentication evidence. Limit the conclusion to this interface revision. |
| Transaction integrity deviation | Data Governance Lead reconciles the unmatched synthetic record, investigates ingestion, transformation or rejection handling, and obtains independent verification before accepting transaction integrity. Escalate promptly because the missing record can affect the decision population. |
| Rule change governance pending | IT Risk Manager and platform change owner obtain the independent approval and exact change binding. Hold conclusions about dual control until the required evidence is received. |
| Component backup recovery conforms | Chaos and Resilience Engineer preserves the scoped 42-minute restore observation against the fictional 60-minute objective. |
| Operational resilience and fail-mode pending | Chaos and Resilience Engineer and IT Risk Manager request attributable service recovery and dependency-failure evidence, including actual implemented behavior and the approved treatment when decisions cannot be evaluated. |
| Deployment version and model applicability pending | Application Architect and platform owner establish the version, modules and supported deployment documentation, and determine whether models are in scope. |

The recommendations are professional interpretations of the fictional evidence.
The assessor should preserve the exact report version and evidence limitations in
both technical and executive outputs. The independent Internal IT Auditor
examines the exact source revisions, scope, participant independence, criterion
applicability, findings and proposed impact. The owner can then decide the exact
permitted intended use according to the existing authority mechanism. This
exercise records a proposed held disposition because required evidence remains
pending, including actual deployment scope and service resilience. Human
acceptance and delivery acknowledgment are absent in this synthetic run.

## Troubleshooting and follow-up

- If the Python import or tool path fails, check the installed runtime path and
  its approved local `jsonschema` dependency. The method manifest and its
  companion profile must share a directory.
- If validation fails, inspect the normalized contract and exact criterion,
  scope, policy and evidence-role revisions locally. The CLI intentionally
  reports a bounded diagnostic without reproducing rejected source values.
- If the report path already exists, preserve it and select a fresh filename for
  the next intake revision. Unavailable evidence stays pending while its owner
  supplies a scoped reviewed source.
- If evidence changes, rerun the affected local intake and submit the new report
  revision for independent review. An explanation for the missing transaction,
  a documented change approval or an observed dependency-failure test affects
  different criteria.

This exercise qualifies the local evidence processing on explicitly synthetic
reviewed observations. It gives no evidence about the security of an actual
Feedzai deployment, banking regulatory compliance or commercial fraud detection
effectiveness. Real model-context projections require exact current permission,
selected findings and the installed host projection API. Keep the synthetic
example separate from all real assessment source material.
