# Assurance threat model and decisions

The reference evaluator treats chat, the model, imported evidence
and draft checkpoints as untrusted. A build artifact and its
metadata require independent provenance checks. Remote MCP crosses
into a separately authenticated service whose policy, state and
artifact store own access decisions. A carrier receives an issued
assignment and isolated context under a narrow tool policy.
The external L0 signer and protected trust store are outside model
access. The release owner retains the publication decision.

| Threat | Control and implementing boundary |
| --- | --- |
| Prompt injection, broad context reads or assumed script execution | Router and packager validate selections and constrain references to the registered inventory. Evidence must distinguish returned content from an actual execution or selective-loading trace. |
| Confused deputy, spoofed actor or unauthorized cross-engagement access | Authentication verifies issuer, audience, expiry and scope. The service resolves the caller and target from trusted state, uses narrow object grants and returns a generic authorization failure across engagement boundaries. |
| Read-to-write bypass or excessive scopes | The operation registry owns effects. The service enforces the same policy for tool calls and command invocations. B-read tools have no business-state effects. Telemetry supplies no authority. |
| Malicious paths, traversal, mutable files or spoofed manifests | Archive admission validates containment and exact digests. Artifact transfer uses authorized opaque references and bounded downloads or quarantine imports. Paths and caller-supplied signatures cannot substitute for provenance. |
| Replay, stale evidence, mutable state and revision conflicts | State bridge and authority apply path verify the latest revision, evidence scope and expiry, idempotency and replay within the relevant atomic transition. Checkpoint recovery reconciles existing effects. |
| False capture, reviewer mutation or forged acceptance | Carrier owns actual isolated assignments and attributable capture. Independent review and exact handoff are distinct obligations. A valid signature still requires the other governing facts. |
| Secret or private-key disclosure | Build excludes account data, keys and credentials. Use the user's approved deployment and secret store. Keep private signing materials outside model, MCP and carrier access. |
| Silent downgrade, release spoofing and provider drift | Require an explicit profile request and exact host, surface, plan, version, workspace and digest bindings. Requalify changed material. The release integrator requires actual production gates and the owner retains final approval. |
| Unbounded inference or premium fallback | API carrier is disabled by default. The carrier controller enforces explicit configuration, pricing identity, a bound reservation, limits and usage reconciliation before dispatch. |

## Architecture decisions

| ID | Status | Decision |
| --- | --- | --- |
| ADR-01 | Implemented contract | Use the canonical build inventory and typed IDs. Keep professional definitions in their existing authoritative sources. |
| ADR-02 | Implemented contract | Separate profile ceilings, provider availability, evidence and authorization. Keep B-read separate from write-capable profiles and separate capture from deterministic B0 governance. |
| ADR-03 | Implemented contract | Keep MCP transport, identity, authorization and model carrier separate. A host permission dialog and tool annotations supply no JAI authority. |
| ADR-04 | Open deployment choice | Preserve user-funded deployment. Endpoint, tunnel, account and workspace selection require approval and scoped live qualification. |
| ADR-05 | Implemented contract | Keep generic artifacts and test fixtures free of account identifiers and secret values. Store evidence and credentials outside generic packages. |
| ADR-06 | Existing compatible baseline and open browser option | Retain terminal signing with the existing `governed-keyring/1` authority model. Keep browser signing disabled pending owner decision and native byte-parity and isolation qualification. |
| ADR-07 | Implemented contract, feature disabled pending qualification | C is explicit opt-in, draft-only and independently qualified. A C checkpoint conveys untrusted inputs and cannot yield a governed capture or receipt. |
| ADR-08 | Owner-approved surface scope | Work is the current design target. Chat and Claude require separate qualification. Production artifacts and actual invocation syntax still need evidence. |
| ADR-09 | Preserved native behavior | Preserve the existing governed entry, lifecycle and author/reviewer boundaries. Native provider behavior and commands remain under their existing definitions. |
| ADR-10 | Open and disabled | Qualify native carriage separately from the optional API branch. API provider, model, limits and budget are unconfigured. No implicit spending or fallback. |

L0 keeps the native `delivery-change`, `delivery-accept` and
`delivery-release` purposes separate. Existing verification checks
exact signed request bytes, policy, keyring, engagement and scope,
current revision, expiry, revocation and replay. Receipt binding
and application are separate. A successful reference decision
leaves signing, native verification and transaction application
to their existing boundaries. The bridge owns real signer parity.

The installer owns the remaining flag and export-location choices.
Those choices, eligible accounts, deployment, browser signing and
optional API use remain unconfigured here. Each requires explicit
authority and evidence before that functionality can become active.
