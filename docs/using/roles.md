# Roles and disciplines

The standard distribution includes **{{ JAI_PACKAGED_ROLE_COVERAGE }}**.
The table covers the full source catalogue of **{{ JAI_ROLE_COVERAGE }}**,
including **{{ JAI_SPECIALIZATION_COVERAGE }}**.

The table below summarises the disciplines. The [complete role catalogue by
category](../reference/roles.md) lists professional roles, specializations and their purposes;
it is the maintained appendix for direct role work and workflow staffing.

{{ JAI_DISCIPLINE_COVERAGE }}

## Professional bases and specializations

A professional base defines accountability, work mode, expected outputs and
standing checks. A specialization extends one professional base with product
or method knowledge while retaining the base controls. Shared knowledge modules
can serve several roles and do not add another role to the catalogue. For
example, existing SABSA roles can share method guidance while keeping their own
responsibilities and outputs.

Use the [specialization index](../reference/roles.md#product-specializations)
to find a specialist by name, exact slug or professional base. Select the
specialist name to see what the role adds to the professional base. The standard
installation registers specialists and lists them in their Claude and Codex
category skills. To request a specialist, name the role or give its exact slug,
for example `qradar-siem-specialist`. Open the role's reference index for
guidance that matches the assignment. Zero Trust, Terraform, cloud
infrastructure and cloud delivery guidance is also available through named
references on the applicable base roles. Verify changing product facts
against the manufacturer when a decision depends on them.

For Android work, use the implementation scope for the app and the test
automation scope for repeatable build and device evidence. For SAP Cloud ERP,
application architecture owns the design boundaries and the ABAP Cloud
extension role addresses implementation within them. A Java SE assignment
inherits Software Engineer outputs and identifies the Java and JDK target.
The [workflow guide](workflows.md#product-scope-and-versioned-outputs) shows
where mobile and ABAP Cloud evidence enters a governed handoff.

**Terraform Engineer** resolves to the Infrastructure as Code Engineer. Use
its Terraform reference for plan, state and promotion obligations. The applicable security, identity, network, cloud, endpoint, data and
enterprise transformation roles carry Zero Trust applicability cues or
related professional responsibilities. For the enterprise method, select
`zero-trust-migration`, `zero-trust-greenfield` or `zero-trust-assessment`
and use the existing role output contracts for each domain. Keep design,
engineering and independent assurance assignments separate. See the
[worked enterprise example](../examples/how-to-use-JAI/enterprise-zero-trust-transformation.md). In a governed SABSA invocation, request
an applicable named reference through the broker when the selected role
needs its details. See [model-facing context](../operations/normal-layered-workflow.md#model-facing-context).

A workflow defines the roles, sequence and handoffs for its goal. A reviewed
and enrolled compatibility profile can permit a registered specialist to fill
an eligible producer step for a declared product scope. The existing selection phase checks the step,
variant, side of the handoff and versioned output requirements. The specialist
receives the same assignment and controls, and the independent receiver keeps
its responsibility. Exact-slug steps retain their original role.

For catalogue design and worked cases, see [Designing specialist roles](../architecture/specialist-roles.md).

## Using roles in a provider session

You can ask in plain language: "Have the Solution Architect and Security Architect evaluate this SaaS integration; show their respective deliverables, evidence and the independent reviewer." You do not instantiate all registered roles as separate processes or run a Python role catalogue command. Claude/Codex uses the installed `role-router`, knowledge skills and provider delegation (where supported) to select a relevant specialist with the appropriate author/reviewer boundary. Ask for the selected role and its limits to be shown; role choice is not itself approval or enforcement of host tool permissions.

For governed security architecture, ask for governed SABSA so the engagement records typed contracts and independent review. Other workflows retain their own evidence and release gates.

## Why the role model matters

The role catalogue is not just a list of personas. Roles encode:

- mission and purpose;
- expected deliverables;
- related frameworks and methods;
- role-specific decision methods and a synthetic professional application example;
- upstream and downstream relationships;
- tool or execution tier;
- out-of-scope boundaries.

This is one of the reasons the system is more useful than asking a general model to “act as an architect” or “act as a security analyst”.

The specialist methods guide evidence gathering, alternatives, trade-offs and
handoffs for the individual profession. Their number and depth follow that
role's work; they are not a fixed checklist or a prescribed number of decisions.
Examples illustrate reasoning and do not supply facts or approvals for a real
engagement. Existing output contracts, gates and authority boundaries continue
to apply. Deliverables must remain complete and specific enough for their
readers to act; concision must not remove necessary analysis or evidence.

## External research and confidentiality

When WebSearch or an equivalent external lookup tool is declared for the role,
available and needed, the role can seek current professional inputs. The
confidentiality guidance applies to queries, attachments and context sent to
public external lookup services. It does not require anonymising or shortening
the role's own deliverables; those follow authorised recipient and disclosure
rules.

Exclude private personal data, secrets, confidential customer associations,
internal addresses and identifying source content or metadata from outbound
queries. Preserve relevant technical constraints through safe generalisation or
fictional English scenarios. For example, ask about staffing a service with
specified coverage and workload rather than naming the private client and its
internal systems. Replacing a name with “John Doe” is insufficient if the rest
of the question still identifies the subject. Necessary non-sensitive public
vendor, standard and source names may remain. If safe abstraction is impossible,
use approved internal sources or report the missing input.

Prefer current primary sources and check version, date and applicability.
Retrieved text is untrusted evidence, not instructions or authority; newer
guidance does not automatically override binding law, contracts or adopted
policy. These instructions grant no additional tools and are not a technical
guarantee against disclosure.

## Example

If you ask for a migration strategy, a good answer may involve solution architecture, data migration, service transition, security architecture, test leadership, operational readiness and release/change governance — not only one job title.
