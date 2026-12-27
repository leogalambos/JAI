# SABSA content and governed views

The [delivery profile](../reference/sabsa-delivery-profile.md) defines required
content for JAI's SABSA-related work. The matrix organises questions; it does not
substitute for the quality or business relevance of their answers.

## Traceable content

Contextual needs lead to conceptual principles and control objectives, logical
services, physical mechanisms and component detail. Management obligations cover
operation, measurement, support and improvement. Every material requirement,
assumption, decision and claim retains a relationship to the inputs that justify it.

Cross-question relationships matter: who operates a control, where it applies and
when it must act must agree with what the control does and why it is required.
A complete set of headings alone does not satisfy those obligations.

## Explicit completeness

Content can be supported, incomplete, contradicted or excluded only where the
applicable profile permits an explicit justified exclusion. A missing required
element is not silently replaced by a plausible-looking paragraph.

Changed inputs require owner-led revisions and fresh affected review.
Completeness and use permission are assessed for the particular output and its
current basis, not inferred from an old report or document title.

## Publication

Governed views reference the accepted semantic records and preserve their
traceability. Audience-specific formatting, rendering and visual quality checks
are separate from professional content review. A valid projection cannot turn
an incorrect source claim into a fact.

The target system's management architecture is also distinct from JAI's own
scheduler. Describing an operational activity does not prove it was executed or
authorise JAI to perform external effects.

## JAI SABSA Baseline Delivery Profile

New dedicated native SABSA engagements enroll the versioned baseline described
in the [delivery catalogue](../reference/sabsa-baseline-delivery-catalogue.md).
The current baseline uses the existing 36 question owners. It binds the
canonical specification digest and exact compiled projection to the immutable
routing policy, and validates actual structured answer material at Store
admission. The baseline envelope supports assessed scope, applicability,
information sufficiency, complete or partial content, gaps, property-level
provenance and typed relationships. The historical semantic content profile
and its strict metamodel retain their original interpretation.

An entitled, currently qualified baseline artefact can be reused by its exact
product version, artefact ID and revision. The referenced artefact must match the
scope, purpose, coordinate, type, subject coverage and claim. Its existing
provenance, observed evidence and material limitations remain visible in the
new assessment. Legacy typed library records use their existing strict
validation and can support baseline content as exact source evidence after
independent review. Automated conversion of legacy library records into
validated baseline equivalents is a separate capability.

At output assessment the runtime uses admitted cell assessments in the selected
causal closure. It checks exact cross-product endpoint identity, compatible
coordinates, business justification cycles and traceability dispositions.
Subject-level forward checks apply to explicitly mandatory type obligations
whose downstream assessments identify relevant common subjects. Independent
review judges whether actual relationships realize business requirements and
whether the assessed subject universe is credible. Semantic judgment remains
essential for recognizing omitted facts, source credibility, cross-subject
relationships, domain and policy implications and the fitness of a proposed
architecture.

The baseline report records current review and acceptance facts through the
existing governed lifecycle and leaves release to the existing signed L0
authority. Blocking deficiencies and unacknowledged material limitations
prevent scoped acceptance; implementation verification and operational assurance
claims require actual observed evidence for the stated purpose. Design-stage
proposals can be assessed without invented implementation observations.

## Optional methodology enrollment

Owner — JAI maintainers. Review by 31 March 2027 or on a change to the
enrollment or assessment contract.

The [Framework Registry](../using/framework-registry.md) extends the baseline
when the operator supplies a selection at the dedicated native SABSA start.
The [coverage matrix](../reference/framework-risk-matrix.md) is a projection
of the same selection logic used by the runtime. The 36 question owners,
their baseline artefacts and the existing scheduling prerequisites govern
the delivery. Methodological trace links can carry feedback to an earlier
business objective without creating a scheduler prerequisite.

### Source and contract ownership

The runtime owns the editable module catalogue in
`.ai/runtime/frameworks/modules.json`. Its adjacent `registry.schema.json`
defines descriptors, selections and locks. The risk domain owns the criteria
and report schemas in `criteria.schema.json` and `risk.schema.json`. The
canonical SABSA element types and relation directions come from
`.ai/runtime/sabsa/schema/elements.json`. The maintained baseline profile
defines cell purpose, artefacts and relationships.

`framework_registry.py` validates the local catalogue and explicit capability
bindings. It rejects duplicate JSON keys, unsupported fields, invalid
references, competing providers and dependency cycles. Registry input uses
bounded UTF-8 JSON with lifecycle canonicalisation and integer numbers.
Modules supply data only. The runtime selects a built-in validator by its
enrolled identifier and checks the corresponding schema identities.

`governed_framework.py` projects the lock into the authoring contract.
`governed_routing.py` binds the complete projection to the immutable
policy. Enrollment verifies the installed definitions. Replay uses captured
contract bytes and validator schemas under the supported versioned reader.
Historical engagements without this extension continue through the ordinary
baseline or their original content profile.

### Scoped delivery and review

The native provider gives the setter, author and independent reviewer the
same scoped cell projection. A direct cell receives typed mappings, relevant
content units, a contribution schema and a criterion. The setter preserves
that criterion exactly. The author supplies the ordinary baseline answer
and one `jai.sabsa-risk-cell/1` material with the enrolled digest, coordinate
and concept contributions. The reviewer receives the actual product and
structured checks. A dependent cell uses relevant linked inputs. A cell
without an additional obligation retains its ordinary baseline work.

A supported contribution identifies a baseline artefact, typed references,
entitled evidence and a rationale. A pending contribution blocks positive
review. A justified exclusion needs a matching scoped baseline disposition
and attributable authority input. The final reassessment at `L6.why` uses
one shared `jai.risk/1` report. The integration check reconciles current
cell references with the report and rejects stale or inconsistent traces.
For the residual risk contribution, `upstream_product` identifies the
current entitled `L1.why` product version. Its `artefact` identifies the
`risk-opportunity-register` in that product. The scenario references
must agree across the register, contribution and shared report.

### Risk and opportunity traceability

The shared assessment relates a business driver (`BD`) to a Business
Attribute (`BA`) and a scenario (`RO`). A scenario describes an uncertain
event, its cause, consequences, scope and evidence. Separate assessments
identify the same scenario and carry the selected method, criteria, basis
and date. Follow the control objective (`CO`) through applicable policy,
service, mechanism and component records (`PL`, `SS`, `SM`, `SC`). Use the
recorded links to trace measures and evidence (`ME`, `EV`) back to the
scenario and affected outcome. The report references existing semantic
identities and supplies assessment detail within the product.

| Basis | Required interpretation |
| --- | --- |
| Inherent | Exposure before control assumptions |
| Current | Exposure under evidenced controls at the assessment date |
| Projected | Expected change under proposed treatment |
| Observed residual | Reassessment with operating measurements for the relevant controls |

Each observed residual threshold dimension names its `measurement` from
the assessment's measurement list. The measurement must match the dimension's
unit, value and evidence and the selected criterion's threshold. When
monitoring is selected, every treatment needs an observed reassessment.
A `deferred_monitoring` entry requires a documented rationale and source
evidence for a future-due treatment with exclusively proposed controls.
An observed scenario or existing residual assessment rules out deferral.

Treatment records identify alternatives, ownership, timing and verification
conditions. A proposal to retain exposure references a specific observed
residual assessment, criteria, authority basis, expiry and reassessment
triggers. It stays a proposal. A target organisation's business decision
and human authority to publish a JAI product serve separate purposes.

`framework_risk.py` recomputes qualitative bands and checks thresholds,
dates, references and evidence consistency. Store admission checks source
versions and material identities. Professional review judges the sufficiency
of the evidence, the plausibility of the scenario and the authority behind
the decision. A complete structural result leaves review and acceptance
to the existing governed procedure.

The offline native session fixture in `tests/test_framework_native.py`
uses simulated role responses and disposable owner keys. It exercises
assignments, reviews, handoffs and output gates for all 36 cells. The
integrated assessment checks the current `L1.why` register in `L6.why`.
The Store evaluates the exact closure before accepting a signed action.
That closure includes the governing routing source whose immutable material
binds the projection, methodology, criteria, schemas and selected sources.
Separate owner actions govern acceptance and release eligibility.

The initial profile still binds the original projection. A proposed
methodology revision changes only the authoring contract and adds explicit
ancestry and impact to the replacement routing descriptor. Admission
reconstructs the permitted delta from the current source, checks the new
selection and records its exact bytes. Historical replay uses the captured
material. The signed source continuation selects the replacement and
cancels the affected dependency closure in one journal transaction.
Because all cell mandates inherit the routing source, all 36 cells require
renewed delivery. The original inputs and historical records remain
available. See the [operator procedure](../using/framework-registry.md).

The compact legacy `RO` reader preserves the recorded identity and available
text. Missing assessment information stays unknown. The existing SABSA
requirement overlay remains a coverage and evidence mapping. Its coverage
status alone establishes neither method execution nor conformance.
