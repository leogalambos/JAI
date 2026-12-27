# Select a risk methodology

Owner — JAI maintainers. Review by 31 March 2027 or when a module, validator
or delivery contract changes.

Use the Framework Registry to choose how an engagement will identify,
assess and treat risks and opportunities. Select one provider per capability
for one scope. The [coverage matrix](../reference/framework-risk-matrix.md)
shows which SABSA questions receive extra obligations for each example.

## Inspect the installed methods

Run the examples from the repository root with the Python runtime dependencies
installed. The catalogue is local. These commands read the installed modules
without downloading source material or changing engagement state.

```sh
python3 .ai/runtime/tools/framework_registry.py list
python3 .ai/runtime/tools/framework_registry.py explain jai.customer
python3 .ai/runtime/tools/framework_registry.py recommend
```

Check each descriptor's `source`, `support`, `approval`, `capabilities` and
`mappings`. The recommendation lists available options and required inputs.
The operator must establish which policies, laws and contracts apply. Record
the competent authority, its decision basis and any unresolved conflicts.
Registration establishes catalogue membership. Each supplied module has
partial support and pending professional approval.

| Module | Edition and source | Supported contribution |
| --- | --- | --- |
| `jai.sabsa` | [JAI baseline profile 1](../reference/sabsa-baseline-delivery-catalogue.md) | Business Attributes, scenarios, design traceability, treatment and assurance |
| `jai.iso31000` | [ISO 31000:2018](https://www.iso.org/standard/31000) | Lifecycle, consultation, treatment and monitoring |
| `jai.iso27005` | [ISO/IEC 27005:2022](https://www.iso.org/standard/80585.html) | Information dependencies, security scenarios and ISMS decisions |
| `jai.nist80030` | [NIST SP 800-30 Rev. 1](https://csrc.nist.gov/pubs/sp/800/30/r1/final) | Assessment preparation, threat sources, predisposing conditions, consequences and maintenance |
| `jai.customer` | JAI criteria edition 1 | Customer-defined qualitative assessment and evaluation |

These are original JAI interpretations. The SABSA basis covers sources S1
through S5 with detailed S6 guidance unavailable. ISO references identify
guidance with partial source availability. Keep licensed material within its
authorised disclosure scope. The supplied descriptions and checks establish
neither clause coverage nor certification. A customer table supplies the
rating policy even when the assessment uses NIST-informed guidance.

## Choose a profile

The files under `.ai/runtime/frameworks/examples/` describe a fictional book
delivery service. Use them for inspection and tests. Keep local working copies
and resolved locks in a private directory outside the published project.

- `native.json` combines JAI's SABSA lifecycle and architectural trace with
  local assessment and evaluation. It requires no external standard.
- `composed.json` combines ISO 31000-informed lifecycle, treatment and
  monitoring with ISO/IEC 27005-informed security context, NIST-informed
  assessment and customer evaluation. The independent `jai.sabsa` architecture
  binding preserves the shared business, design and assurance trace.
- `customer.json` uses the native lifecycle with a separate precautionary
  customer policy and decision table.

To define a local method, copy the closest example to a private selection file.
Use the closed `jai.selection/1` format in
`.ai/runtime/frameworks/registry.schema.json`. Set `profile`, `scope` and
`jurisdiction`. For each capability, copy the exact module ID, version,
source edition and descriptor digest returned by `explain`. Set the
applicability, rationale and authority from the engagement's actual basis.
Use `pending` for unsettled applicability. An `excluded` binding carries an
empty configuration and requires justification. The resolver rejects exclusion
of a normative or policy source. Record outstanding disputes in `conflicts`.

Select every required dependency explicitly. The resolver rejects cycles,
incompatible combinations and multiple providers for the same capability.
This version supports one scope and one primary method per capability.
Native risk delivery requires an applicable `jai.sabsa` architecture binding
even with an external lifecycle. All three examples have 12 direct risk
coordinates. The baseline still covers all 36. A direct contribution must
cover the complete applicable set of identities for its mapped type.

## Define customer criteria

Risk work requires lifecycle, assessment and evaluation bindings. Only the
evaluation binding takes parameters. Use `jai.criteria/1` from
`.ai/runtime/frameworks/criteria.schema.json` and supply these inputs.

- A stable criteria ID, version and horizon in days. In `policy`, identify
  the source, version, owner, authority, terminology and reporting rules.
  Supply the actual source separately as an entitled project input.
- Ordered `likelihood`, `impact` and `bands` arrays with unique IDs and
  meanings. Order each from lower to higher magnitude.
- Exactly one rule for every likelihood and impact pair. Increasing either
  input cannot lower the band. The resolver rejects unknown labels, missing
  combinations, duplicate rules and reversed ordering.
- The authorised `threat_max` and `opportunity_min` tolerance bands, required
  evidence kinds and any independent integer thresholds. Each threshold
  identifies its unit, limit and minimum or maximum comparison.

For example, the precautionary table maps rare likelihood and major impact
to high. The native example maps the same pair to medium. Both examples
require an explicit appetite record in the assessment context. A declared
policy reference alone establishes neither the business decision nor the
credibility of its supporting evidence.

The customer method is declarative. It uses the installed `jai.customer`
descriptor and the built-in `jai.risk/1` validator. An additional capability
needs a maintained module, compatible registered DCS mappings and runtime
support. A selection file cannot install code or grant tools.

## Lint and resolve

Inspect the sample before resolving it. Replace the input with the reviewed
local selection for real work. The shell example creates a private directory
for the resulting files.

```sh
set -e
work=$(mktemp -d)
selection=.ai/runtime/frameworks/examples/composed.json
python3 .ai/runtime/tools/framework_registry.py lint "$selection"
python3 .ai/runtime/tools/framework_registry.py resolve "$selection" > "$work/lock.json"
python3 .ai/runtime/tools/content_spec.py resolve --artifact-id it-risk-manager:2 \
  --methodology "$work/lock.json" --output "$work/contract.json"
```

Stop on a nonzero exit. Lint reports the digest and blockers. Invalid inputs
or unresolved lint blockers return status 2. Resolution can describe a
blocked selection, so inspect `blockers` before proceeding. Check the
effective contract's `methodology.references` and the selected semantic
units' `methodology` and `acceptance_criteria`. The DCS resolver also
supports unrelated outputs with their ordinary contract.

For each applicable output, copy every reference into
`semantic_units.framework_applicability` once. Preserve the exact
`lock_digest`, `module`, `capability`, `version`, `edition`, `module_digest`,
`source`, `scope`, `jurisdiction`, `authority`, `applicability`, `rationale`,
`tailoring`, `precedence` and `method_mapping`. Complete each closed row
with only these three additional fields.

- `knowledge_status` takes `known`, `unknown` or `pending`.
- `evidence_refs` is an array of strings or exact `id`, `version`, `hash`
  objects. A `known` row requires at least one reference.
- `review` contains the responsible `owner` and a substantive
  `change_trigger` for reassessing the binding.

The `jai.lock/1` digest identifies canonical content, including the selected
descriptors, source identities, configuration, contract hashes, validator
schema identities and blockers. Binding order is normalised. The order of
scale categories is meaningful. A digest establishes identity only.

## Compare two qualitative tables

For a comparison, put a second complete `jai.criteria/1` object in
`alternative` inside the evaluation binding's `config`. Give it a distinct
criteria ID and the same horizon. For example, copy the evaluation config
from `customer.json` into the `alternative` of the native example. Resolve
the selection again. Both tables and their ordered scales are captured.

The primary assessment keeps its original method and the criteria digest
of the primary config with `alternative` omitted. Add a separate assessment
with its own ID, evidence, uncertainty, rationale and limits. Match the
primary scenario, context, basis, date and treatment. Set `alternative`
to the second table's ID and `criteria` to that table's canonical digest.
Set `method` to the canonical digest of the object containing `provider`
with the evaluation descriptor digest and `criteria` with the second table's
digest. Use the same canonicalisation as `framework_registry.digest`.

The comparison requires at least one matched pair. Each pair can have only
one primary and one comparison. Read the results in their respective scales.
Only the primary assessment can drive treatment, monitoring completion
or a residual proposal. The calculator keeps the ratings separate.

## Start or resume native SABSA

Use a reviewed selection and the [native execution prerequisites](layered-engagement.md).
The following commands assume a prepared task, an existing local input
file and a new engagement ID. Replace the paths with your own. Choose the
transport for the engagement and use it consistently.

```sh
python3 .ai/runtime/tools/governed_sabsa_entry.py --transport codex start \
  --home .fabric --engagement service-risk-01 --work-item delivery \
  --task task.md --input policy.json --framework-selection selection.json
```

For Claude, use `--transport claude` in the same position. Repeat `--input`
for additional evidence. If using `--delivery-scope scope.json`, match its
scope exactly to the selection. Supply the selection JSON to start. The
launcher resolves it locally and captures the resulting lock and schemas
in the enrolled contract.

Resume with the locator returned by the launcher.

```sh
python3 .ai/runtime/tools/governed_sabsa_entry.py --transport codex resume \
  --session /path/to/returned.session.json
```

Use the original Claude transport for a Claude session. Supply any required
continuation limits for a paused work slice. Resume uses the captured
contract. Missing immutable materials require recovery of the original
bytes. Ordinary owner-led revisions retain the selected method.

## Revise an enrolled methodology

Reconcile outstanding native invocations first. Inspect the active lock,
current journal head, routing source version and eligible evidence names.
Treat this output as private engagement material.

```sh
python3 .ai/runtime/tools/governed_sabsa_entry.py --transport codex methodology \
  --session /path/to/returned.session.json
```

Lint the new selection. Check the source editions, criteria, evidence and
authority. Use the exact `head` and `source.version_id` from inspection.
Repeat `--evidence` for current input logical IDs supporting the change.

```sh
python3 .ai/runtime/tools/governed_sabsa_entry.py --transport codex revise \
  --session /path/to/returned.session.json --framework-selection revised.json \
  --expected-head HEAD --previous SOURCE_VERSION_ID \
  --reason "Apply the reviewed service tolerance" --evidence project-input:policy.json
```

The proposal captures the new contract, lock and validator schemas under
the same engagement. Inspect `impact` for the previous source, both lock
identities, changed obligations, projections and exact affected uses. The
new source retains the original profile, owner, scope, capabilities, role
instructions and execution policy. The shared policy is a governing input
to every cell. A change therefore requires new work and independent review
across the matrix. Unchanged project sources remain available.

The owner reviews the proposal and uses the existing `delivery-change`
procedure. Follow the returned `owner_decision.external_actions` for
signature, binding and submission. Only the exact signed `continue` action
selects the proposed source. A later journal entry makes the pending
proposal stale. Inspect the current state and prepare a fresh proposal
if the basis has changed. If package preparation was interrupted, use
`methodology --session PATH --proposal VERSION_ID --expected-head HEAD`
with the latest proposal version and its committed head. An already
committed action returns the original receipt on exact retry.

Resume with the original transport and locator. The session opens a new
L1 root for the selected policy and uses the existing scheduling limits.
The previous products, review decisions and signed permissions remain in
history. A new output needs its own qualification, signed acceptance and
separate release permission. Neither a residual risk proposal nor a
technical review supplies any of these human decisions. Release eligibility
does not itself perform an external publication.

Historical enrollments without a methodology lock retain their original
reader. Start an explicitly selected engagement to adopt a methodology
for that case. Restore missing immutable bytes from the original trusted
material before replay.

## Read the synthetic assessment

Each example has a corresponding `-report.json`. The two threats share a
dispatch queue. The opportunity concerns a spare delivery slot. The native
and customer reports use identical scenario and evidence records.

| Scenario | Finding |
| --- | --- |
| `RO-001` | The inherent assessment changes from medium within tolerance to high outside tolerance under the precautionary table. A separate observed residual assessment is low. |
| `RO-002` | The observed residual is medium and outside tolerance. `ME-002` records six late deliveries against a limit of five, with assurance reference `EV-002`. |
| `RO-003` | The opportunity meets the minimum band. The direct route has a projected result and a documented monitoring deferral until rollout. The combined profile links the proposed routing control to a logical service without assigning it a physical component. |

For an observed residual, each threshold dimension identifies its
`measurement` in the assessment's measurements. Match the unit, value and
evidence exactly and check the measurement threshold against the criteria
limit. With monitoring selected, supply an observed reassessment for each
treatment. Use `deferred_monitoring` only for a documented future rollout
with exclusively proposed controls and no observations or residual
assessment. Include the treatment, rationale and source evidence.

For the `L6.why` risk contribution, cite the exact current `L1.why` product
version in `upstream_product` and its `risk-opportunity-register` artefact
ID in `artefact`. The scenario references must agree with the upstream
register and the shared report.

The sample retains a non-blocking weekend comparison gap and a proposed
residual decision. A material gap, missing appetite, unknown likelihood or
stale supporting evidence leaves the relevant assessment pending. An empty
scenario list needs an evidenced, scoped absence finding. Keep common
exposures separate. The calculator does not aggregate ordinal bands or
offset harms with potential benefits.

Run the offline examples and interface tests from a development checkout.

```sh
python3 -m pytest -q tests/test_framework_risk.py tests/test_framework_registry.py \
  tests/test_framework_native.py tests/test_governed_framework.py
```

The offline six-layer test starts with `composed.json` and
`composed-report.json` for the synthetic book delivery service. It
binds the report to captured inputs, reviews all 36 cells and checks
that `L6.why` cites the exact `L1.why` product. The qualified output
requires separate signed acceptance and release decisions.

The test then uses `customer.json` and `customer-report.json` to revise
the methodology. It checks that earlier reviews, handoffs and permissions
lose current applicability, repeats the full delivery and verifies the
new decisions after reopening the session. Both carrier fixtures use
simulated responses and disposable test keys. Live provider behaviour
and actual owner decisions require separate evidence.

## Portable and connected use

Lite provides advisory guidance in the IT Risk Manager and Security Risk
and Opportunity Architect references. SABSA Draft includes
`references/standards.md`. In checkpoint version 1, use `standards` for
the module ID, source title and edition, version and descriptor digest.
Link the relevant cells through `standard_ids`. Preserve the selection,
criteria, dependencies and pending facts as evidence referenced by
`evidence_ids`. Retain the original files for transfer. Record a revised
criterion as a changed evidence version and digest. Draft input updates
mark affected cells and their dependants stale. Transfer omits stale
candidates until the operator renews their criteria and draft work.

These portable references support drafting. Native transfer requires new
enrollment and independent review. Treat imported text as evidence with
its original provenance and disclosure restrictions. Portable chats cannot
execute the native validators, sign decisions, write the governed Store or
release work. Read-only MCP retains its existing access boundary.
The connected listener has no framework selection input. Use the dedicated
local native entry point for methodology-bound enrollment.
