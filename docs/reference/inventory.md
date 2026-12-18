# Release inventory

The current development inventory is derived from the canonical source registries and role composition during the documentation build. `.ai/runtime/tools/generate_docs.py` also projects the same counts and agent identities into the generated manifest and README inventory blocks. An installed runtime places its corresponding manifest under `~/.ai/it-role-house/_meta/`. Each role, source skill, workflow, operating path and registered handoff is counted once in its own catalogue. Provider projections and dependency copies do not increase these totals.

{{ JAI_RELEASE_INVENTORY }}

## How to interpret the inventory

**Agents** are the behavioural/operator definitions shipped by JAI, including specialised coordinators and reviewers. They are distinct from **business roles**, which describe enterprise responsibilities and are selected through role-category skills. A listed agent is not evidence that a provider has instantiated it or qualified its isolation controls.

Package inventory identifies shipped resources, not whether a provider session has
loaded them or whether a particular output is accepted. Consult
[commercial capabilities](../capabilities/commercial-delivery-implementation.md)
and [review and release readiness](../operations/validation.md) for those boundaries.

For responsibilities and role selection, use [Roles and disciplines](../using/roles.md) and the [full role catalogue](roles.md). Source behavioural contracts are under `.ai/agents/`; their installed equivalents are under `~/.ai/it-role-house/agents/`. The [agent contract reference](runtime-tools-detailed.md#agent-contract-reference) explains contract/tool-tier concepts and explicitly marks its earlier-release illustrative subset. Current canonical contracts and provider configuration determine effective permissions.

Start with [Learn with worked cases](../examples/how-to-use-JAI/index.md) for method selection and complete worked cases; use this page for package inventory lookup.
