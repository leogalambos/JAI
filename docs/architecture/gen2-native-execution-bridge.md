# Native provider execution

JAI uses the active Claude Code or Codex session's native delegation facilities.
The native parent coordinates professional entities and the shared runtime;
users do not launch nested provider clients or construct worker transport files.
For chat-connected governed execution, the managed JAI service on an
operator-controlled host instead coordinates issued specialist invocations
through the configured execution carrier. The authenticated Model Context
Protocol (MCP) chat
client, execution carrier, account and model routing are independently bound.
The service selects Codex by default and supports an explicitly configured
Claude Code carrier and direct OpenAI or Anthropic application programming
interface (API) carriers in the development implementation. Direct API execution calls the
provider's inference service from the JAI backend without a native AI client.

## Shared professional contract

The parent obtains an issued task-specific context, delegates it with the
selected professional instructions and captures the actual returned result.
The runtime binds that capture to the issued assignment and context before
admitting its semantic effects.

Managed carriers use their supported structured-return interfaces. In the scoped
author and reviewer content contracts, trusted host code generates technical
identity and lineage fields and compiles the canonical result using the exact
issued assignment, context and recorded provider response. All four managed
carriers use scoped content returns for selection and other specialist work.
For new scoped selections, the host binds the observed preparation receipt
to the chosen roles and verifies the exact instruction reads. Previously
prepared and captured work retains its original pinned contract. All phases
retain their issued semantic contracts beneath these projections. For typed
workflow material,
the host supplies technical provenance only for a declared contract or the
exact assigned semantic review subject. Professional values remain the
worker's actual content. The existing native
validation and admission enforce exact candidate binding, independent review
and human authority. Provider responses and capture provenance are retained
in private records.

Selection of specialties and model resources is separate from the work result.
A plan can be reused while its governing inputs and assignments remain unchanged.
Do not repeat a completed professional selection solely to advance a mechanical
continuation step.

## Structured return boundaries

| Execution interface | Machine-consumed return mechanism |
| --- | --- |
| Codex App Server | The pinned `turn/start.outputSchema` field supplies the provider-facing schema. The carrier retains the actual terminal message and validates it against the issued return contract. |
| Claude Code CLI | `--json-schema` requests validated structured output in the JSON envelope's `structured_output` field. The documented SDK can re-prompt on invalid structured tool input. Direct native delegation requires an observed compatible per-call interface. |
| OpenAI Responses API | The response text format uses JSON Schema with strict enforcement. Background response identities support retrieval of recorded requests. |
| Anthropic Messages API | `output_config.format` supplies the provider-compatible JSON Schema. Client tool continuations keep a task-local conversation. |
| Ordinary chat, Lite and SABSA Draft | Instructions guide the model's response. Availability of a provider-enforced schema depends on the active host interface. External professional independence remains advisory. |

Provider schema enforcement addresses return structure. The shared runtime
also checks the original professional values, exact issued references,
dependencies, authorization, scope and current applicability of the result.
It retains the original response and deterministically constructs the
technical envelope from the prepared assignment. Software supplies identity,
hashes, timestamps and technical lineage where the contract determines them.
Evidence choices, conclusions, findings and judgments belong to the assigned
professional. Human-facing prose and documents retain their natural formats.

Tool arguments have their own bounded request contracts and are checked
against the member's current broker authorization. The host resolves exact
resource handles and delivers the captured bytes. Structured tool syntax
alone confers no permission to read or change resources.

Provider subsets vary. The shared projections preserve closed objects and
supported exact choices, while local validators enforce additional canonical
constraints. The runtime can detect an unsupported projection during local
preparation. Provider grammar compilation and model availability remain specific
to the configured interface and model.

## Compact contexts

Each task receives relevant input sections and immutable attachment references.
Author and reviewer use isolated contexts. The full engagement history and every
catalogue definition are not embedded into every prompt. Missing information is
requested explicitly instead of guessed from an unrelated conversation.

Ordinary selection can navigate the complete catalogue. Scoped workflow
selection presents eligible candidates, and the work context receives the
selected instructions. See [hierarchical role discovery and context scalability](hierarchical-role-discovery.md).

## Durable continuation

Issued identities, actual captures and admitted results are recorded. On restart,
reconcile the existing prepared intent or bound handle and retain uncertain work
as uncertain until observed. Do not respawn completed work or fabricate that an
interrupted provider call terminated successfully.

The managed service uses one durable job store and service-wide capacity
boundary for all carriers. Codex App Server exposes thread and turn
identities. Claude Code uses a locally invoked schema-validating CLI process
and its observed result envelope. Local process termination can leave remote
execution uncertain. Direct OpenAI API execution uses the Responses API and
its response identity for bounded retrieval and cancellation of known
background requests. A lost create response without a recoverable identity
can leave remote execution unresolved. Anthropic API uses the synchronous
Messages API and a task-local message history for client tool continuations.
The original response can be recovered when it was durably recorded; a lost
response retains its uncertain disposition without replay. Recovery preserves the original claim and exact invocation
binding. Accepted native results remain authoritative after service restart.
An expired direct API invocation with an exact terminal response and recorded
pre-request claim can reconcile its capacity without creating a retrospective
start or admitting expired work. The original response remains private evidence.

Provider capabilities and effective sandbox permissions remain deployment
dependencies. A shipped projection or readable instruction is not proof that a
particular provider session has loaded it or executed professional work.

The Claude Code, OpenAI API and Anthropic API carriers' development verification uses offline
provider test doubles. Actual model execution, effective isolation and structured
captures require separate authorized qualification for each carrier in its
supported environment.
See [governed dispatch and qualification](../operations/governed-dispatch.md).

See [execution boundaries](governed-dispatch-boundary.md) and
[the operating guide](../using/layered-engagement.md).
