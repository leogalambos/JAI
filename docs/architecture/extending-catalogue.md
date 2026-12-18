# Extending the JAI catalogue

This guide is for maintainers and coding agents introducing a professional
resource into the current JAI architecture. Start with the requested outcome,
professional duty, evidence and receiving gate. Keep the effective catalogue
consistent across native installation, advisory packaging and the public manual.
The catalogue maintainer owns this guidance. Review it when composition,
professional contracts, provider projections or generation commands change.

## Decide what needs to change

| Proposed resource | Use it when | Authoritative source |
| --- | --- | --- |
| Base role | A materially distinct professional accountability or deliverable cannot be represented by an existing role. | `.ai/runtime/roles.json`, its matching `.ai/skills/it-roles-*/references/<slug>.md`, domain skill and canonical role output contract. |
| Specialized role | A recurring bounded remit inherits an existing professional base's accountability and uses additional knowledge or scope. | `.ai/role-library/roles/` YAML with exactly one `extends` relationship, included `.ai/role-library/knowledge/` modules and scope vocabulary. |
| Skill | Reusable procedural guidance needs an independently discoverable entry point, activation and tool tier. | `.ai/skills/<skill-id>/SKILL.md`, its references and applicable source agent/command definitions. |
| Specialized skill guidance | Existing activation and duties suffice but evidence, technology or procedures vary. | Reference or included knowledge module under the existing skill with a discovery link from its entry point. Register a separate skill only if it warrants its own activation and scope. |
| Base workflow | A recurring value stream needs its own ordered stages, outcomes and accountable handoffs. | `.ai/runtime/workflows.json`, `tools/workflow_professional_definitions.py`, exact handoff selection in `.ai/runtime/tools/content_workflow.py` and source-owned obligations in `tools/generate_content_workflows.py` where applicable. |
| Specialist workflow | A distinct work product or receiving contract requires a dedicated chain. | Same workflow sources and canonical specialist grouping. Reuse shared handoff obligations and existing role boundaries. |
| Alternative path | The same outcome needs different applicable stages, mandatory transitions or producing/receiving roles. | Authored workflow profile, variants, mechanism, path steps and variant handoff requirements. |
| Technology-specific assessment method | The subject or evidence changes while the receiving assessment lifecycle remains reusable. | The applicable method registry, versioned criteria, evidence format and maintained method reference. For technical security evidence, use `technical-security-evidence-methods.v1.json` in `it-role-workflows/references`. |
| Product evidence adapter | Documented format, safe collection or supported semantics require different local interpretation. | Scoped adapter in the shared runtime, exact supported input and output contracts, method or profile declaration, and synthetic regression inputs. |

Use [Designing specialist roles](specialist-roles.md) and
[Designing specialist workflows](specialist-workflows.md) to record the
alternatives before creating a new identity. Decide whether the result warrants
new professional accountability or merely different evidence. Record the
trigger, stable identifier, applicability, input/output contract, responsible
producer, independent receiver, authority boundary, stop/continuation rules,
maintenance owner and affected projections. Use existing identifiers for
compatible extensions. A role compatibility profile concerns eligibility for a
particular governed receiving contract and is a separate enrollment decision.

## Author and project roles and skills

The existing base catalogue and exact base instruction files are the retained
native sources. Use the established role-reference sections and stable slug,
category, skill, operator binding, tool tier, aliases, neighboring roles and
numbered deliverables. Preserve the source fingerprint of existing outputs.
A new deliverable needs its own authoritative professional contract in
`.ai/runtime/artifacts/contracts/role-deliverables.v3.json` and the authored
family, acceptance and source mapping used by `generate_content_catalog.py`
and `generate_role_output_guidance.py`. Review the contract before exposing it
as a receiving obligation. Do not copy a generated effective contract into a
second writable catalogue.

The role-library composer compiles additive specialist YAML against the exact
base registry and instructions. It requires a professional parent for a new
specialist and uses the existing scope vocabulary and included modules. Inspect
an actual declaration such as the PAN-OS NGFW Specialist, which extends the
Firewall and Perimeter Engineer, before selecting a comparable base. Reuse the
inherited output and tool contract. A new compatibility enrollment requires
its own evidence and authority. The composer produces a staged projection;
installation consumes the compiled inventory. Keep core source anchors and
composed projections distinct.

A skill entry uses the existing `SKILL.md` front matter and canonical reference
paths. Domain skills enumerate maintained roles, and the workflow skill
contains the generated workflow discovery grouping. For an independently
selectable workflow-command or agent procedure, follow the existing
`.ai/commands/`, `.ai/agents/` and runtime agent-contract definitions and
provider installer mappings. A reference under an existing skill needs a
reachable link, activation conditions and exact interpretation limits. The
provider projections supply the approved instructions and applicable tool
tier. They neither expand host permissions nor substitute for authority.

From the source checkout, use the maintained role composition and generators
as required for the affected sources. A role composition stage must be a new
directory; this command creates a private temporary location for the check.

```sh
ROLE_CHECK_DIR=$(mktemp -d)
python3 tools/compose_role_library.py --root . --stage "$ROLE_CHECK_DIR/compiled"
python3 tools/compose_role_library.py --root . --check "$ROLE_CHECK_DIR/compiled"
python3 tools/validate_role_library.py --root .
python3 tools/generate_content_catalog.py
python3 tools/generate_role_output_guidance.py --root .
python3 tools/generate_output_contract_docs.py --root .
python3 tools/generate_reference_completion.py --root . --role-examples
```

Run only generators whose inputs changed. Role composition, contract and
reference checks are independent of release preparation. For published base
role profiles and specialist listings, the public manual's hooks and the
composition inventory render the catalogue at build time. Provider projection
checks should establish exact role/skill identity, inherited contract,
references, selected role scope, and rejection of an incompatible assignment.

## Author and project workflows and methods

Register the stable workflow title, trigger, outcome, producer duties and
ordered receiving gates in the canonical workflow registry. Add exact authored
handoff requirements, operating profiles and mechanism applicability. Make
contract selection explicit in `content_workflow.py`, and declare source-owned
obligations where a role-owned deliverable does not already represent the work.
Preserve human and independent review gates. For an alternative path, record
applicable steps, terminal stage and variant-specific evidence; an unknown
context leaves the selection pending. For a specialist chain, add its ID to
the specialist-workflow grouping and its actual method reference if needed.

Create the skill reference and the public workflow page with the existing
trigger, outcome, workflow steps/gates and applicability convention. Use
`workflow-operator-guidance` paired Markdown markers to share authored
operator instructions from the skill reference into the public page. The
workflow generator projects the content, resolving named workflow and method
links to public reference paths. Public-only links and learning context can
live outside the shared block. Keep generated table, applicability and diagram
sections owned by their generators. Authored method companions are projected
from skill references into the public reference library. Registered product
profile JSON declarations project their versioned facts, applicability and
evidence requests into readable installed and public pages.

For technical evidence, select the exact common method, criterion and
format revision. Declare new method and profile applicability in the existing
manifest instead of embedding product assumptions into the workflow. Use
appropriate versioned schemas in `.ai/runtime/schema/contracts/` and register
them where the schema registry consumes them. Local adapters should validate
inputs, preserve original provenance, document unsupported semantics, reject
ambiguous evidence and yield structured output. Distinguish genuine capability
facts from deployment assertions. Protect source evidence and use explicit
field allowlists and current authorization before model-facing projection.

The network segmentation specialization adds a distinct network baseline,
communication comparison and enforcement coverage report. Check Point and Azure
native formats and the reviewed PAN-OS format are adapter choices within the
same route. The fraud monitoring specialization adds a deployment/interface
baseline, transaction/decision security and resilience assessment. Feedzai is a
versioned evidence-guidance profile of the fraud method. Both compose the
common technical security assessment scope, plan, report and response and use
an independent auditor and the accountable receiving duty. They illustrate
adding methods and specialist outcomes without adding product-specific roles.

```sh
python3 tools/generate_content_workflows.py
python3 tools/generate_output_contract_docs.py --root .
python3 tools/generate_workflow_diagrams.py --root .
python3 tools/generate_content_workflows.py --check
python3 tools/generate_output_contract_docs.py --root . --check
python3 tools/generate_workflow_diagrams.py --root . --check
```

For Lite Modular, classify the workflow in `.ai/setup/web/lite-modular-policy.json`
under its existing thematic area using the stable ownership and dependency
closure policy. Verify both applicable packaging layouts and the existing
90-member budget. Move an intact workflow or coherent role branch using the
stable partition when required. An advisory distribution can carry references
and draft guidance even when a native local executable is unavailable.

## Verify the extension

1. Run the new or directly affected deterministic tests using the repository
   [test selection guidance](../operations/testing.md). Add maintained test
   catalogue impact entries for new dependencies. Include unsupported,
   contradictory and missing-evidence cases, and preserve established behavior
   outside the specialization.
2. Verify registry integrity, exact role/skill discovery and the generated
   reference, navigation and output contract pages. For a workflow, test its
   actual handoffs, variant applicability, blocked path, independent receiving
   review and exact final disposition. For an adapter, exercise real documented
   format structure using synthetic inputs, check source binding and projection
   rejection, and record actual coverage and relevant performance.
3. Run the affected generator `--check` commands and
   `python3 .ai/runtime/tools/docs_contract.py --root .`. Build the public
   manual with `python3 -m mkdocs build --strict`. Check the example commands
   against the actual installed or checkout entry points and resolve links.
4. Obtain an independent review of the exact source changes, tested inputs,
   scope and findings. Keep unverified product, provider or operational scope
   explicit. Record exact reviewed file digests and evidence privately, and
   recheck affected changes at their meaningful boundary.

Release inventory and version-mirror regeneration belong to the separate
release workflow after the owner authorizes that activity. Developing and
reviewing a catalogue change does not perform it.
