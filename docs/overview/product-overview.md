# What JAI does

JAI helps people use AI for professional technology and security work. It
provides specialist guidance for tasks such as reviewing requirements,
comparing suppliers or planning a migration. It also provides workflows
that connect several responsibilities and define what each person or
specialist should hand over.

For work that needs formal review and approval, JAI can help maintain the
records that explain how a result was reached and who decided to accept
it. The controls available depend on your setup.

## Find your next step

| What you want to do | Where to go |
| --- | --- |
| Decide how to access JAI | [Choose your JAI setup](../getting-started/deployment-options.md) to compare a chat plugin, local tools and read-only access. |
| Try a first task after installing JAI for Codex or Claude Code | [Try a first task](../getting-started/quick-start.md) using fictional project files. |
| Decide how to carry out a task | [Choose how to work](../using/usage-modes.md) to pick a specialist, a workflow or governed security architecture. |
| Learn from a complete example | [Learn with worked cases](../examples/how-to-use-JAI/index.md) or browse [recorded demonstrations](../demonstrations/index.md). |
| Find out what the distribution includes | See [Catalogue and runtime coverage](coverage-matrix.md). |
| Understand how JAI is built | Start with [System architecture](../configuration/system-architecture.md). |

## Start with a task and its sources

For example, provide a requirements document and ask JAI to identify ambiguity,
missing acceptance criteria and conflicting obligations. The requested output
is a set of findings tied to locations in the document, with evidence and
recommendations. You inspect the findings before deciding whether to request
changes.

Other tasks may call for an architecture, an implementation or a publication.
State the intended result, supply the relevant sources and constraints, and
choose the coordination and review needed for that task. JAI's outputs still
require substantive review; a structured answer is not proof of correctness.

## Three ways to work

1. **Use a specialist role** for a bounded analysis, question or deliverable.
2. **Use a workflow** to coordinate a recognised process and its handoffs.
3. **Use governed SABSA** when the security architecture needs explicit traceability,
   independent review, controlled revisions and an auditable current basis.

Start with [choosing how to work](../using/usage-modes.md). The
[full role catalogue](../reference/roles.md) groups all available specialists by
discipline. The [workflow catalogue](../reference/workflows.md) lists the
maintained enterprise chains; the [command reference](../reference/commands.md)
lists the provider-facing entry points.

## Governed SABSA delivery

Sherwood Applied Business Security Architecture (SABSA) is a method for
designing security around business needs. The six content perspectives are contextual, conceptual, logical, physical,
component and management architecture. Each addresses What, Why, How, Who, Where
and When at its own level. Management concerns also apply across the other
perspectives. The [layer model](../architecture/sabsa-layer-model.md) explains
their responsibilities and boundaries.

Within a layer, the setter establishes criteria, the author proposes an answer
and a separate reviewer assesses it. Cross-question integration and receiving
handoff acceptance are additional obligations. A neighbour supplies requirements
and interfaces; it does not choose another layer's internal staff or method.

## Justification that survives change

Inputs, claims, evidence, reviews and decisions refer to explicit versions.
When an input legitimately changes, the earlier record remains a truthful account
of its original use. Explicit replacement decisions cancel affected applicability
and dependent permissions without rewriting history. New work receives fresh
relevant verification; it cannot inherit an old positive result automatically.

JAI can explain which inputs, evidence and decisions currently justify a specific
output. Continuing work, accepting that output and releasing it are separate acts.

## Human authority and practical limits

Humans make the decisions reserved for them. JAI prepares the decision
request and checks the returned signature. See [human authority](../operations/human-authority.md).

Structured records and independent review improve accountability; they do not
prove that every natural-language claim is true. Provider behaviour, available
sources and the host's effective sandbox remain dependencies. JAI does not
embed Prolog, provide enterprise identity management or guarantee arbitrary
professional correctness. See [boundaries and limitations](../reference/limitations.md).

## Gen2 and the 26.11 release family

The layered delivery runtime (Gen2) was introduced in JAI 26.11.0.
It replaces the previous engagement evaluator with content-oriented SABSA
perspectives, local setter–author–reviewer work and explicit version-scoped
justification. It also exposes concrete [output content contracts](../reference/output-contracts/index.md)
through the role and workflow catalogues.

The useful roles, skills, professional workflows, domains and native Claude/Codex
entry points remain available. What changes is how consequential work is
coordinated, reviewed and justified as inputs evolve. Prior engagement journals
remain historical archives: a fresh Gen2 engagement does not inherit their PASS
results, acceptance or release permissions. See [compatibility](../reference/compatibility.md)
and [startup and recovery](../operations/lifecycle-recovery.md).
