# Delivery model

AI IT House separates work into clearly different concerns.

For the practical reading order—method, provider interaction and a complete case—start with [Learn with worked cases](../examples/how-to-use-JAI/index.md). This page explains the delivery model; it is not a command sequence.

Read this page to understand responsibilities and hand-offs. Next, use
[Methodical workflows](../using/methodical-workflows.md) to choose the assurance
method, or [Governed SABSA](../using/layered-engagement.md) for governed
security architecture. For the implementation mechanism, see the
[execution and context algorithm](execution-context-algorithm.md).

<div class="ai-diagram ai-diagram-inline" role="img" aria-label="Architecture and delivery diagram">
<svg class="ai-inline-diagram-svg" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 919 756" role="img" aria-labelledby="t d">
<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#0e3859"/><stop offset="1" stop-color="#0b6b9a"/></linearGradient><marker id="a" markerWidth="10" markerHeight="10" refX="8" refY="5" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="#3ba9d6"/></marker></defs>
<title id="t">AI IT House delivery model</title>
<desc id="d">AI IT House delivery model</desc>
<rect width="100%" height="100%" rx="24" fill="#f6fafc" stroke="#d6e6ee"/>
<text x="42" y="38" font-family="Inter,Arial,sans-serif" font-size="23" font-weight="700" fill="#0b1f33">AI IT House delivery model</text>
<path d="M 277 116.0 L 334 116.0" fill="none" stroke="#3ba9d6" stroke-width="3" marker-end="url(#a)"/>
<path d="M 577 116.0 L 634 116.0" fill="none" stroke="#3ba9d6" stroke-width="3" marker-end="url(#a)"/>
<path d="M 759.5 162 L 759.5 192 L 759.5 192 L 759.5 236" fill="none" stroke="#3ba9d6" stroke-width="3" marker-end="url(#a)"/>
<path d="M 642 290.0 L 585 290.0" fill="none" stroke="#3ba9d6" stroke-width="3" marker-end="url(#a)"/>
<path d="M 342 290.0 L 285 290.0" fill="none" stroke="#3ba9d6" stroke-width="3" marker-end="url(#a)"/>
<path d="M 159.5 336 L 159.5 366 L 159.5 366 L 159.5 410" fill="none" stroke="#3ba9d6" stroke-width="3" marker-end="url(#a)"/>
<path d="M 277 464.0 L 334 464.0" fill="none" stroke="#3ba9d6" stroke-width="3" marker-end="url(#a)"/>
<path d="M 577 464.0 L 634 464.0" fill="none" stroke="#3ba9d6" stroke-width="3" marker-end="url(#a)"/>
<path d="M 759.5 510 L 759.5 540 L 159.5 540 L 159.5 584" fill="none" stroke="#3ba9d6" stroke-width="3" marker-end="url(#a)"/>
<rect x="42" y="70" width="235" height="92" rx="16" fill="url(#g)"/>
<text x="159.5" y="116.0" text-anchor="middle" dominant-baseline="middle" font-family="Inter,Arial,sans-serif" font-size="15" font-weight="650" fill="#fff">User / accountable owner</text>
<rect x="342" y="70" width="235" height="92" rx="16" fill="url(#g)"/>
<text x="459.5" y="105.0" text-anchor="middle" dominant-baseline="middle" font-family="Inter,Arial,sans-serif" font-size="15" font-weight="650" fill="#fff">Question, objective or</text>
<text x="459.5" y="127.0" text-anchor="middle" dominant-baseline="middle" font-family="Inter,Arial,sans-serif" font-size="15" font-weight="650" fill="#fff">trigger</text>
<rect x="642" y="70" width="235" height="92" rx="16" fill="url(#g)"/>
<text x="759.5" y="105.0" text-anchor="middle" dominant-baseline="middle" font-family="Inter,Arial,sans-serif" font-size="15" font-weight="650" fill="#fff">Role router / workflow</text>
<text x="759.5" y="127.0" text-anchor="middle" dominant-baseline="middle" font-family="Inter,Arial,sans-serif" font-size="15" font-weight="650" fill="#fff">selector</text>
<rect x="642" y="244" width="235" height="92" rx="16" fill="url(#g)"/>
<text x="759.5" y="290.0" text-anchor="middle" dominant-baseline="middle" font-family="Inter,Arial,sans-serif" font-size="15" font-weight="650" fill="#fff">Specialist knowledge</text>
<rect x="342" y="244" width="235" height="92" rx="16" fill="url(#g)"/>
<text x="459.5" y="290.0" text-anchor="middle" dominant-baseline="middle" font-family="Inter,Arial,sans-serif" font-size="15" font-weight="650" fill="#fff">Artifact / task contract</text>
<rect x="42" y="244" width="235" height="92" rx="16" fill="url(#g)"/>
<text x="159.5" y="279.0" text-anchor="middle" dominant-baseline="middle" font-family="Inter,Arial,sans-serif" font-size="15" font-weight="650" fill="#fff">Provider execution</text>
<text x="159.5" y="301.0" text-anchor="middle" dominant-baseline="middle" font-family="Inter,Arial,sans-serif" font-size="15" font-weight="650" fill="#fff">boundary</text>
<rect x="42" y="418" width="235" height="92" rx="16" fill="url(#g)"/>
<text x="159.5" y="453.0" text-anchor="middle" dominant-baseline="middle" font-family="Inter,Arial,sans-serif" font-size="15" font-weight="650" fill="#fff">Evidence &amp; semantic</text>
<text x="159.5" y="475.0" text-anchor="middle" dominant-baseline="middle" font-family="Inter,Arial,sans-serif" font-size="15" font-weight="650" fill="#fff">outputs</text>
<rect x="342" y="418" width="235" height="92" rx="16" fill="url(#g)"/>
<text x="459.5" y="464.0" text-anchor="middle" dominant-baseline="middle" font-family="Inter,Arial,sans-serif" font-size="15" font-weight="650" fill="#fff">Independent review</text>
<rect x="642" y="418" width="235" height="92" rx="16" fill="url(#g)"/>
<text x="759.5" y="453.0" text-anchor="middle" dominant-baseline="middle" font-family="Inter,Arial,sans-serif" font-size="15" font-weight="650" fill="#fff">Publication / decision</text>
<text x="759.5" y="475.0" text-anchor="middle" dominant-baseline="middle" font-family="Inter,Arial,sans-serif" font-size="15" font-weight="650" fill="#fff">packet</text>
<rect x="42" y="592" width="235" height="92" rx="16" fill="url(#g)"/>
<text x="159.5" y="638.0" text-anchor="middle" dominant-baseline="middle" font-family="Inter,Arial,sans-serif" font-size="15" font-weight="650" fill="#fff">Human authority action</text>
</svg>

</div>

## Why this matters

A common failure mode in AI-assisted work is to blur authorship, review, approval and publication into one model conversation. AI IT House intentionally avoids that pattern.

- **Authors** produce or analyse.
- **Reviewers** inspect, challenge and record findings.
- **Publication editors** improve audience fit without changing semantic truth.
- **Approvers** remain human.

This is one of the reasons the outputs are more suitable for enterprise environments.

## Semantic truth vs publication

The platform's publication chain ensures that the final presentation can be polished without severing traceability to approved semantic content.

## Consequential delivery

The Justifiable Fabric preserves the recorded justification chain for governed SABSA and historical Layered engagements.

## Three ways to use the same professional resources

Use a specialist role, an enterprise workflow or governed SABSA. The
[mode selection guide](../using/usage-modes.md) explains the differences and
links to the complete role and workflow catalogues.

### Standard specialist path

```mermaid
flowchart TD
    accTitle: Direct specialist delivery
    Request["Request"]
    Role["Role selection"]
    Work["Specialist execution"]
    Gates["Artefact, review and publication gates"]
    Request --> Role --> Work --> Gates
```

Use this for normal enterprise work where the full Fabric episode is not required.

### Enterprise workflow path

```mermaid
flowchart TD
    accTitle: Selected workflow delivery
    Intent["Business outcome"]
    Workflow["Workflow selection"]
    Handoffs["Specialist handoffs and gates"]
    Outcome["Reviewed outcome"]
    Intent --> Workflow --> Handoffs --> Outcome
```

Use a [maintained workflow](../reference/workflows.md) when the process spans
several professional responsibilities. A workflow uses its own review and authority gates.

### Governed SABSA path

```mermaid
flowchart TD
    accTitle: Governed SABSA delivery
    Intent["Operator intent"]
    Layers["L1–L6 typed contracts"]
    Review["Evidence, same-layer independent review and exact neighbouring handoffs"]
    Rework["Bounded rework, reformulation or escalation"]
    Authority["L0 authority when required"]
    Release["Strict release"]
    Intent --> Layers --> Review --> Rework --> Authority --> Release
```

Use this for security architecture that requires traceability across the SABSA perspectives.

The SABSA workflow preserves the requirement, evidence and authority state across
review, change and resumed work; its value is not merely using more agents.

## Important routing boundary

Direct role invocations and ordinary workflows follow their applicable domain controls. Use the dedicated SABSA entry for a governed security architecture engagement.

See [Governed SABSA](../using/layered-engagement.md) for the concrete operator cycle.
