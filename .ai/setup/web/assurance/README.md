# Web profiles and assurance contracts

This package defines build-time design metadata and a pure reference
evaluator. It uses the existing JSON Schema runtime dependency and an
offline schema registry. There is no provider SDK or service adapter
dependency. The native installer, command bodies and runtime remain
the source for native behavior.

## Interfaces

| Interface | Consumer and boundary |
| --- | --- |
| `profiles.profile_matrix()` | Build and service code can inspect the stable operation IDs, profile ceilings, capability IDs, effect and scope mapping. |
| `profiles.command_matrix(validated_ir, bindings, disposition=...)` | Router and packager project exact canonical command IDs from the existing typed IR. Host alias declarations are explicit and unverified by default. The profile entry gives the bounded operation, scope, capabilities and draft-only, unavailable or deferred status. |
| `contracts.contract_manifest()` and `verify_contract_manifest()` | Packager can hash design outputs separately and bind them to trusted source, policy and actual-artifact digests. The envelope is separate from the design inputs and confers no authority. |
| `contracts.validate(kind, value)` | Admission points enforce closed versioned contracts and reject conflicting evidence, undeclared states and unknown critical fields. |
| `contracts.capability_report(context, now=...)` | Provider or service reports each capability's support, configuration, availability and scope-bound production evidence. This does not authorize an operation. |
| `contracts.evaluate(request, context, now=..., commands=...)` | Service reference decision for one typed request. Call only with context assembled by the server, not from model-provided claims. The return is declarative. |
| `contracts.release_gate(candidate, now=..., active_surfaces=...)` | Evaluate verified evidence. Release input version 1 retains the combined release qualification check. Version 2 uses one profile with individually profile-bound witnesses and a trusted active-surface list. |
| `release_readiness.qualify_profile(dag, candidate, completions, active_surfaces=..., now=...)` | Join version 2 release qualification evidence with accepted installer and backend prerequisites for the selected profile and exact target. Publication and human authority remain separate. |

Add `.ai/setup/web` to the build or test import path to import `assurance`.
Use `ir.load` from the existing build inventory for command input. The
ChatGPT adapter declaration records Work as the current design target
and Chat as deferred. Plans, workspace class, host version, configured
profiles and licensed deployments require separate evidence and
authorization. The declaration contains no assertion about account
eligibility or command syntax.

The evaluator distinguishes requested profile, design coverage,
configuration, qualified evidence and authorization. A blocked decision
may report verified capabilities. Its effective capabilities remain empty.
A design allow is `preview-only`, with no effective capability or
authorization. Live evidence must match the complete target identity.
The caller supplies an explicit UTC epoch-seconds clock. Evidence is
eligible only during its recorded half-open observation interval.
The maximum acceptable evidence life is an owner policy input to
trusted evidence construction. A version, plan, workspace, source,
artifact, fixture, runtime, carrier or policy change invalidates an
earlier match. Correct output, documentation and local fixtures are
valid evidence classes for their stated purposes. Script execution,
selective loading and governed boundaries require trace evidence.

For release input version 2, the caller verifies each witness's provenance
and passes it as a `profile` and `evidence` pair. Pass the approved
`(host, surface)` tuples as `active_surfaces`. Join installer,
qualification and publication completions using `scope_sha256`, the SHA-256
of `ir.encode(target["scope"])`. An A target declares `lite_mode`.
Markdown-only qualification uses actual production behavior, including the
applicable archive/reference and fallback checks. A bundled-script claim
also requires an attributable production execution witness. The evaluator
reports out-of-scope gates as inapplicable.

For a v2 Markdown-only ChatGPT Work target, retain unavailable plan,
workspace and host version values as `unknown` or `unobserved`. Use
`scope.work_observation_sha256` for the SHA-256 of the verified record
identifying the tested Work environment. Pass the observation digest and
its complete verified scope in `verified_work_observations`. The caller
establishes that each witness concerns that same observed environment.
The evaluator checks exact scope equality and evidence freshness. The
observation digest participates in the installer and release scope hash,
so evidence for another Work environment, artifact or profile does not
carry over. A subscription label records metadata. The capability
witnesses establish technical eligibility. The original host checks
continue to apply to targets without this observation binding.

JSON schema IDs and field shapes are versioned. Incompatible
changes require a new version and explicit migration outside this
module. Domain-separated digest inputs are sorted compact UTF-8 JSON
with finite numbers, prefixed with the named domain and a NUL byte.
Source and package artifact digests cover their original bytes rather
than this serialization. Evidence records are separately hashed in
decision provenance. Actual authority receipts retain the existing
native request-byte and keyring contract.

## Service enforcement

The request carries an opaque target and a digest of its separately
validated payload. The service must derive actor, tenant, engagement,
object rights and current revision independently. The trusted context
also carries the current JAI policy and any applicable authorization
guard outcome. Web requests and model output cannot populate these
facts. Recheck mutable policy, object revision, receipt freshness,
replay and reservation state at the actual transaction boundary.
This evaluator adds no permission, native capture, receipt binding,
budget reservation, state mutation or publication.

Operation effects are server-owned. A read annotation or tool alias
does not alter the allowlist. B-read exposes engagement-state
side-effect-free reads under object authorization. B0 admits draft
governance and qualified lifecycle-change receipts. B1 requires a
qualified carrier, with actual delegation, plan-specific binding,
isolated context, capture and reviewer boundary evidence. Within B1,
formal acceptance and release further require exact native receipts
and independent gates for the same request. Reviewer write denials
apply even when a caller has an apparent write grant.

C requires explicit opt-in and separate feasibility and production
qualification for the 36-cell SABSA draft and checkpoint workflow.
Setter, author and reviewer activity is simulated. A checkpoint is
draft data. Any subsequent B1 import
is untrusted input and requires reissued assignments. The evaluator
never switches the requested profile. Suggested alternatives require
a separate explicit request and scope-matched qualification.

The runtime composition layer owns state and revision checks. The
authentication layer owns identity validation, narrow scopes and
confused-deputy protection. The carrier layer owns capability
negotiation, independent assessment, request binding and reservation
facts. The authority bridge owns binding and application of native
purpose-separated receipts. The release integrator owns actual Work
package, MCP binding, native carrier and mandatory release evidence
for each supported combination. The separate threat and decision
record documents open deployment and authority choices.
