# System architecture

AI IT House {{ JAI_VERSION }} separates **normative semantic architecture**, **domain profiles**, **runtime enforcement** and **provider-specific rendering**.

The architecture chapters follow three lines of inquiry.

1. [Execution and context assembly](../overview/execution-context-algorithm.md)
   follows a request into the role catalogue, selected instructions and the
   active provider. [Hierarchical role discovery](../architecture/hierarchical-role-discovery.md)
   explains how the catalogue scales.
2. The [delivery model](../overview/delivery-model.md) introduces the flow of
   professional work. The [SABSA layer model](../architecture/sabsa-layer-model.md)
   and [layer-local workflow](../architecture/governed-layer-workflow.md)
   explain how responsibilities, review and handoffs fit together.
3. [Versioned inputs and applicability](../architecture/governed-runtime-cutover.md)
   explains what happens as inputs change. The [dispatch boundary](../architecture/governed-dispatch-boundary.md)
   describes how the runtime enforces the assignment's authority and effects.

For choosing how much assurance a specific task needs, see
[Methodical workflows](../using/methodical-workflows.md).

## JAI as the normative top-level architecture

Governed SABSA uses a six-layer SABSA matrix. Ad-hoc specialist work
and selected workflows reuse the same catalogue without requiring the whole
matrix. Human Authority is the external L0 boundary in every mode.

```mermaid
flowchart TD
    accTitle: JAI normative architecture
    Human["L0 Human Authority"] --> Core["Justifiable AI core"]
    Core --> Layers
    subgraph Layers["Six SABSA perspectives"]
        direction LR
        L1["L1 Contextual"] --> L2["L2 Conceptual"] --> L3["L3 Logical"]
        L3 --> L4["L4 Physical"] --> L5["L5 Component"] --> L6["L6 Management"]
    end
    Layers --> Artifact["Artifact profile"]
    Layers --> SABSA["SABSA and EA profiles"]
    Layers --> Publication["Publication profile"]
    SABSA --> Runtime["Runtime profile"]
    Publication --> Runtime
    Runtime --> Fabric["Fabric assurance ledger"]
    Fabric --> Host["Provider and host enforcement and evidence"]
```

Artifact, SABSA, EA, Publication and Runtime are profiles or enforcement mechanisms of that core. They do not become parallel global sources of truth.

## Scoped authority

Examples:

- JAI owns canonical semantic identity;
- SABSA owns its methodology coordinates/semantics within the SABSA profile;
- the EA repository is authoritative for the **EA-domain projection**;
- ProjectionManifest is authoritative for the audience-specific publication projection it describes;
- ExecutionRecord is evidence of what the runtime recorded, not proof that an external system behaved correctly beyond that evidence.

This scope discipline prevents the phrase “source of truth” from being used without saying **for what**.

## Provider-neutral package structure

- `.ai/runtime/` — provider-neutral JAI core, roles, workflows, schemas, publication, policies, EA/SABSA tooling and Fabric runtime;
- `.ai/agents/` — canonical agent definitions and authority/tool boundaries;
- `.ai/skills/` — knowledge and procedure skills;
- `.ai/commands/` — user-facing workflow commands;
- `.ai/adapters/` — provider-specific rendering/compatibility logic;
- `.ai/setup/` — installation, removal, portable package generation and connected service implementation;
- `.ai/setup/web/` — canonical build inventory, routing projections, assurance profiles, transport authentication, persistent service and governed execution carriers.

## Common runtime services

The common runtime includes:

- JAI core registries and profiles;
- role/workflow catalogue;
- Artifact Contract v3 registry;
- provider-neutral model/workload routing;
- SABSA semantic tooling;
- scoped EA repository and ArchiMate/Open Exchange tooling;
- publication projection, rendering and visual QA;
- policy/agent enforcement and content-hashed Execution Records (not immutable custody);
- output validation and tag-driven product release checks;
- Justifiable Fabric supervision runtime.

## Native, portable and connected execution

All published distributions use the canonical professional catalogue, workflow
and policy sources. Native installations render the provider-specific commands
and skills for Codex and Claude Code. Portable Lite packages provide selected
references to eligible chat clients for professional advice and draft guidance.
The 26.12.5 SABSA Draft preview adds a portable structured checkpoint and
evidence transfer. The updated source exports the same professional draft
workflow in ChatGPT private plugin and Claude custom skill formats. Its review,
conflict decisions and architecture content are advisory. The packaged helper
checks checkpoint structure and integrity deterministically when executed.
Native assignment, independent review, formal validation and human decisions
remain necessary for governed promotion.

Connected products use Model Context Protocol (MCP), a standard interface
between an AI client and a tool service on the operator's host. Read-only
access and Persistent Workflow Management use the same common operation
registry and assurance evaluator with separately admitted deployments,
scoped principals and capability ceilings. Local state and native engagement
records stay on the operator's host. The client's AI provider processes tool
arguments and results. The ChatGPT Work connection uses a
private single-operator tunnel. JAI 26.12.5 adds local standard
input/output (stdio) and authenticated remote HTTP transport for compatible
clients, with separate deployment configuration and admission.

```mermaid
flowchart TD
    Client["AI client or authorized host operator"] --> Ingress["Admitted transport and authenticated principal"]
    Ingress --> Registry["Operation registry, profile and object authorization"]
    Registry --> Read["Catalogue and scoped reads"]
    Registry --> Draft["Persistent draft transactions"]
    Registry --> Job["Durable governed job and lease"]
    Job --> Context["Issued assignment and isolated context"]
    Context --> Carrier["Selected execution carrier"]
    Carrier --> Model["Authorized provider account and model"]
    Model --> Carrier
    Carrier --> Validation["Structured return and native capture validation"]
    Validation --> Fabric["Fabric evidence and lifecycle"]
    Human["Human signing authority"] --> Fabric
```

The governed service admits durable jobs using the issued native invocation,
exact assignment, approved carrier configuration and current authorization.
The execution carrier is independent of the connected AI client. Codex is the
default. JAI 26.12.5 adds Claude Code,
direct OpenAI application programming interface (API) execution and direct
Anthropic API execution. Each adapter maps provider-specific model requests,
tool interaction, structured responses and failure states into a common job
contract. The native runtime verifies results and admission. Separate author
and reviewer context boundaries apply; the reviewer receives read-only
access to the approved material. The human authority path is independent of
inference and transport credentials.

An ambiguous provider effect retains its original durable job identity until
reconciliation. The service does not automatically switch providers or fall
back to a paid API route. The selected model account and applicable provider
costs remain separately managed by the deployment operator.

[Choose a JAI setup and check qualification](../getting-started/deployment-options.md) ·
[Governed execution operations](../operations/governed-dispatch.md).

## Skills versus agents

A useful mental model is:

- **skill** = knowledge, method or procedure;
- **agent** = execution/authority boundary with tools and workload class.

Governance therefore does not depend on a “personality prompt” alone. Reviews, writes, execution and authority can be separated by tool capabilities and runtime policy.

## Fabric relationship to the semantic model

The governed runtime records immutable versions, dependencies, decisions and
scoped applicability. Product and evidence records carry exact references and
content identities so audit can explain the basis of a particular output. The
ledger does not make unrelated historical conclusions current.

## Publication path

The production publication sequence is:

```mermaid
flowchart TD
    accTitle: Publication path
    Source["Semantic source"]
    Profile["Publication profile"]
    Manifest["DCS-bound ProjectionManifest v4"]
    Model["Publication model with JAI lineage"]
    Render["Renderer"]
    Check["Render evidence and visual QA"]
    Release["Authority decision and publication"]
    Source --> Profile --> Manifest --> Model --> Render --> Check --> Release
```

A production render that bypasses the matching ProjectionManifest is not the supported current write path.

## Governed SABSA engagement path

Governed SABSA uses the supervised JAI execution cycle for security architecture.

```mermaid
flowchart TD
    accTitle: Governed SABSA and authority
    Task["Task and governing inputs"]
    Work["Local setter, author and independent reviewer at each layer"]
    Integrate["Six-question integration and adjacent-layer handoff"]
    Rework["Bounded rework, reformulation or escalation where needed"]
    Evidence["Completed output with evidence"]
    Authority["Separate human acceptance and release decisions when required"]
    Task --> Work --> Integrate --> Rework --> Evidence --> Authority
```

See [Layered runtime and assurance model](../capabilities/layered-runtime.md) for detailed enforcement semantics.

## Implementation details

[Execution and context assembly](../overview/execution-context-algorithm.md) describes context assembly and runtime boundaries.
See how the architecture maps to supported procedures and actual runtime calls.
