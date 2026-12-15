# JAI product overview

JAI — AI IT House combines a catalogue of enterprise IS/IT specialists, maintained
workflows and a governed SABSA workflow for security architecture. It operates
through the active Claude Code or Codex session and retains accountable human
decisions outside the AI's professional work. JAI Lite offers advisory roles
and workflow drafting through a private Markdown plugin. [JAI Lite for ChatGPT Work](../getting-started/chatgpt-lite.md)

## Find your route through the guide

| If you want to… | Start with… |
| --- | --- |
| Install JAI and try a first task | [Installation](../getting-started/install.md), then the [quick start](../getting-started/quick-start.md) |
| Understand how the system works | [System architecture](../configuration/system-architecture.md), then [execution and context assembly](execution-context-algorithm.md) |
| Choose and carry out professional work | [Usage modes](../using/usage-modes.md), then [methodical workflows](../using/methodical-workflows.md) |
| Run a managed engagement or recover a session | [Operator walkthrough](../operations/operator-walkthrough.md) and [lifecycle recovery](../operations/lifecycle-recovery.md) |
| Look up a role, command or output | [Role catalogue](../reference/roles.md), [command reference](../reference/commands.md) or [output contracts](../reference/output-contracts/index.md) |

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

Start with [choosing a mode](../using/usage-modes.md). The
[full role catalogue](../reference/roles.md) groups all available specialists by
discipline. The [workflow catalogue](../reference/workflows.md) lists the
maintained enterprise chains; the [command reference](../reference/commands.md)
lists the provider-facing entry points.

## Governed SABSA delivery

The six content perspectives are contextual, conceptual, logical, physical,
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

L0 is the human decision boundary, not another autonomous layer. JAI prepares
exact requests and verifies returned signatures; it cannot approve its own
reserved decisions. See [human authority](../operations/human-authority.md).

Structured records and independent review improve accountability; they do not
prove that every natural-language claim is true. Provider behaviour, available
sources and the host's effective sandbox remain dependencies. JAI does not
embed Prolog, provide enterprise identity management or guarantee arbitrary
professional correctness. See [boundaries and limitations](../reference/limitations.md).

## Gen2 and the 26.11 release family

**Gen2 denotes JAI 26.11.xx; Gen1 denotes the preceding 26.10.xx family.**
Gen2 replaces the previous engagement evaluator with content-oriented SABSA
perspectives, local setter–author–reviewer work and explicit version-scoped
justification. It also exposes concrete [output content contracts](../reference/output-contracts/index.md)
through the role and workflow catalogues.

The useful roles, skills, professional workflows, domains and native Claude/Codex
entry points remain available. What changes is how consequential work is
coordinated, reviewed and justified as inputs evolve. Prior engagement journals
remain historical archives: a fresh Gen2 engagement does not inherit their PASS
results, acceptance or release permissions. See [compatibility](../reference/compatibility.md)
and [startup and recovery](../operations/lifecycle-recovery.md).
