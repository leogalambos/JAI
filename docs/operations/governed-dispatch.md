# Governed process dispatch

## JAI Governed Workflow Execution

The chat-connected capability is designed to give an authorized operator a
way to request, monitor and resume governed specialist work through Model
Context Protocol (MCP), the connection between chat and the JAI service.
It is a separate deployment that requires explicit selection and authorization.
JAI 26.12.5 includes the qualified Codex route and locally verified Claude
Code, OpenAI API, Anthropic API and provider-neutral remote OAuth routes.
Actual additional carrier execution and client interoperability remain unobserved.
The [deployment overview](../getting-started/deployment-options.md) compares it
with chat advice, read-only access and persistent draft management. The
[MCP overview](../getting-started/mcp.md) distinguishes the client connection,
service and execution carrier. For client setup see [ChatGPT](../getting-started/chatgpt-mcp.md)
and [Claude](../getting-started/claude-mcp.md). Codex provides the managed
App Server carrier and can act separately as a local MCP client for
read-only access or persistent drafts. The governed capability requires the
managed listener. [Codex setup](../getting-started/codex-mcp.md).

The current unbound plugin export for private ChatGPT Work installation is
`jai-governed-workflow-execution-<version>-chatgpt.zip`. Published releases
through 26.12.5 retain `jai-governed-workflow-execution-<version>.zip`. Its
filename identifies the client installation format. The backend and authorized
execution carrier remain separately configured, and the universal runtime
supports the separately admitted remote MCP route for Claude. Get the matching
package and verification files through the
[installation and export guide](../getting-started/install.md#export-the-unbound-candidate).

### Host and worker boundaries

The JAI backend and configured execution carrier operate under an
unprivileged account on a Linux host the operator manages. Keep the
compiled `canonical-ir.json` and `ir-manifest.json` private, regular,
owner-controlled files. The backend keeps the workflow history and checks the
operator's identity and permissions for each request. The authenticated AI
chat client requests jobs through MCP. The execution carrier on the host
submits specialist assignments to the execution provider's model service.
The administrator selects the execution carrier independently of the MCP
client's provider. Necessary worker inputs enter the execution provider's
service, and information returned to chat enters the conversation.

The native workflow issues distinct author and reviewer assignments. Each
worker receives the inputs authorized for its assignment in a fresh working
context.
The reviewer reads the candidate and supporting evidence without permission
to modify them. The native runtime ties the structured result to the issued
assignment using digests, which are fingerprints of the exact context and
invocation bytes. Managed carriers supply a schema to their supported
structured-return interface. The scoped
author and reviewer content contracts let the worker return substantive work
while trusted host code supplies the technical identities and compiles the
canonical result envelope. All {{ JAI_EXECUTION_CARRIER_COUNT }} registered managed carriers use the content-return
approach for selection and other work phases. The host binds the actual
selection preparation proof and other unambiguous technical identities,
preserving the underlying issued semantic contracts and validation. Existing
prepared work retains its original projection. JAI retains original provider
responses and exact capture lineage in the private engagement record. An ordinary chat message remains
draft material. The
recorded execution intent and current job state are designed to let the
backend reconcile interrupted or cancelled work without starting it twice
or admitting the same result twice.

Managed workers return professional content within the issued
structured contract and use the read-only member resource broker. Work
requiring a direct workspace write or another effect beyond that boundary
needs its applicable separately authorized native workflow or a domain-level
blocker. The connected service cannot expand a worker's tool grant.

Workflow gates control when the next assignment can begin. For Sherwood
Applied Business Security Architecture (SABSA), each layer must satisfy its
required handoff before dependent work can proceed. When the workflow
requires an escalation decision, work waits for a verified, purpose-bound
human signature. The protected native signing workflow lets the authorized
person inspect the exact request and decide whether to approve or deny it.
Acceptance and publication each require their own decision. [Human authority and signing](human-authority.md)

### Subscription and usage

The default execution carrier uses an existing Codex sign-in through an
eligible ChatGPT subscription. JAI 26.12.5 also supports
Claude Code using an operator-authorized native Claude subscription sign-in.
Configure the authorized native account, worker executable, isolated local
directories and model routing for the selected carrier. Use the existing
model registry and workload mapping for the issued native assignment. JAI
keeps the authorized execution provider, sign-in route, account and model
bound to that assignment and the trusted deployment. Native worker execution
uses the explicitly configured route without automatic provider or metered
API fallback.

Direct application programming interface (API) execution is an
alternative for service-hosted execution. OpenAI API uses the Responses API
with an authorized project and model. Anthropic API uses the Messages API
with an authorized workspace and model. Neither route needs an installed
native AI client or an interactive native sign-in. The same governed service
handles issuing work, job management, professional validation, review and
human decisions across all registered carriers. Choose direct API
execution when a centrally configured developer project and explicit model
request and token limits suit the workload. API usage is billed separately
from ordinary ChatGPT or Claude subscription usage, subject to the actual API
account's billing arrangements. The carrier requires explicit enablement and
its own qualification.

Using JAI may consume provider usage allowances or incur charges. The user
or administrator manages the provider subscription, credits, automatic
replenishment, billing settings and spending limits, and monitors actual
expenses. Native launch checks the authenticated account and workspace
and uses available service status to identify an operational block.
[OpenAI Codex plan usage](https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan)
· [OpenAI credits and usage](https://help.openai.com/en/articles/12642688-chatgpt-rate-card-for-plus-pro-and-business)
· [OpenAI chat and API billing](https://help.openai.com/en/articles/9039756-managing-billing-for-chatgpt-and-the-api-platform)
· [Claude Code authentication](https://code.claude.com/docs/en/authentication).

### Execution limits and recovery

The host sets finite limits for elapsed execution time, workflow steps,
attempts, rework and concurrent work across the service and within an engagement. Workers operate
under those limits for their issued assignments. Where the execution route reports token
usage, the host can use those observations as an operational ceiling.
Provider reports can arrive after a turn has used more tokens than the
ceiling. Operational limits do not guarantee a specific financial cost.

The direct API route adds bounded HTTP request counts, resource-broker call
counts, input token counts and provider output token limits. The host checks
input token counts before generation and observes provider usage after
generation. The output ceiling is sent to the provider as a request limit.
Polling, token-count and retry requests also use the request allowance.
An observed usage count is telemetry. The optional local budget policy
reserves a conservative estimated amount using an administrator-configured
price snapshot and execution bounds. The reservation and observed usage
cannot establish the provider's final bill.

When the provider rate-limits work, reports exhausted usage or becomes
unavailable, JAI keeps the saved workflow state and accepted results.
Retain the original job, its workflow state and its recorded execution
intent. Reconcile any interrupted invocation before resuming the same job
under its current authorization and remaining execution limits. Confirmed
non-dispatch, observed terminal failure and uncertain execution have different
dispositions. Codex App Server has an exact thread and turn binding for
provider reconciliation. Claude Code CLI has a durable invocation claim and
the observed result envelope. A local timeout or cancellation can leave
remote execution uncertain, retaining its original job reservation until
the disposition can be verified. Recovery retains accepted results and
outstanding human decisions across service restarts.
Direct OpenAI API execution records the durable intent before sending a
generation request. The Responses API background response ID permits
retrieval and cancellation when the host has recorded that ID. A lost
request response without a known ID remains unresolved. Anthropic Messages returns a message identifier and request identifier for
a synchronous exchange. A local timeout or interrupted response can leave the
remote outcome uncertain. The host can retry an explicitly rejected rate-limited
request within its finite retry and backoff limits. An ambiguous generation
request is never resent automatically by either API carrier.
Provider output that exceeds the host capture bound produces a recorded
size-limit failure. If its execution outcome cannot be established, the
invocation remains uncertain pending reconciliation.
[Deployment and recovery](gen2-deployment-recovery.md#restart-and-recovery).

An invalid professional return stays in the recorded capture and follows its
applicable validation and correction path. A correction uses the exact
rejected mandate and available attributable material. Accepted candidates
remain available to separately issued reviewers when a review fails or is
interrupted. A recorded human decision remains necessary whenever the
workflow reaches an authority gate.

The direct native Claude transport reuses its verified basic capability
probe in the warm foreground while the exact model, interface, schema field,
effort and configuration remain applicable. Each new return shape still
requires its shape-specific observation. A changed configuration requires
new capability evidence. This reduces planned qualification calls on hosts
that expose the necessary interface. Claude Code native delegation remains
unobserved on this development host.

The foreground native Claude route and its confined CLI route are explicit
operator choices. Both start and resume use native delegation by default.
The confined CLI requires explicit selection and inherited API credentials.
After qualification, the host rechecks the exact cached configuration before
dispatch. A changed executable or configuration pauses the prepared work
before any further inference probe.

A managed job whose reservation expired before a durable dispatch intent
can release its original capacity when the host verifies local non-dispatch
and has the applicable cancellation authorization. A possible provider effect
continues to require reconciliation. A local App Server process exit or killed
CLI process can leave the exact job's terminal state unresolved. Late observed
answer bytes remain available privately for diagnosis and follow the original
admission deadline.

For a direct API job with an expired start window, reconciliation can settle
an exact recorded terminal provider response against the original durable
claim. The runtime verifies the response identity and authorization, records
the terminal disposition and releases capacity without admitting the late
professional return. Current job-status authorization permits settlement of
the observed terminal response. An actual remote cancellation still requires
cancellation permission. Optional accounting can settle observed final usage.
Unknown usage remains unresolved for accounting. A missing, pending or
ambiguous response retains the original capacity reservation.

### Managed service and job enrollment

The Linux workflow listener supports the dedicated governed endpoint
`/jai/governed/mcp`. The original configuration uses
`jai-web-governed-workflow/1` and the established private single-user
connection with pinned mutual TLS for ChatGPT Work. The development
implementation also supports a separately admitted OAuth remote connection
for registered Claude clients. The administrator must verify the exact
applicable qualification records, connection binding, eligible workspace,
operator identity and current access controls. Governed execution admission
is specific to this service. The existing read-only and Persistent Workflow
Management connections retain their own capability limits.

The protected configuration identifies the native journal and session
locator for each enrolled engagement, including the locator's SHA-256
digest and the three distinct public authority keyring digests. It identifies
the selected carrier and its authorized account, isolated working context
and the finite job, token, attempt and rework limits. Native carriers pin the
worker executable and observable native account boundary. Direct API
execution identifies the authorized project and model and obtains credentials
from protected runtime configuration. The deployment admission is separate
from the unbound distribution and expires at its approved deadline.

The accepted isolated native author and reviewer captures used Codex App
Server 0.177.4 on Fedora Linux x86-64. The managed listener requires the
configured executable, its exact initialized interface and structured output
support to match the admitted runtime. A different Codex build or runtime
requires verification of the affected compatibility boundary. Use the
matching JAI runtime dependencies, including MCP SDK 2.3.0, installed from
`.ai/setup/web/requirements-read-only.txt`.

Use the existing listener with the matching installed Python environment
and an operator-owned configuration file. From the matching checkout,
`PYTHONPATH=.ai/setup/web:.ai/runtime/tools` makes the runtime modules
available to the listener.

Use the common [listener configuration reference](persistent-workflow-management.md#local-listener-configuration-reference)
for the deployment, enrollment, private tunnel, canonical inventory,
catalogue, TLS, listener window and protected state paths. Use a separate
state directory and the governed resource path. The governed configuration
has the following additional requirements.

| Setting | Content |
| --- | --- |
| `qualification` | Absolute private path to the exact verified qualification bundle, including the current release-gate evidence. |
| `binding_path` | Private `binding.json` generated by the common binding utility. Use null for the initial scope preflight. |
| `scope` | Actual eligible workspace and plan, source and policy pins, catalogue pin, local qualification evidence digest, and the configured execution carrier capability digest. |
| `native` | Protected journal root and enrolled bindings. Each binding identifies the native session and ledger, service engagement, use scope, `session_sha256` and a `trust_sha256` map for `delivery-change`, `delivery-accept` and `delivery-release`. |
| `carrier` | Trusted execution provider, account and model binding, workspace and operational ceilings. Native settings additionally identify the executable. |

The native `carrier` configurations supply these settings.

| Setting | Content |
| --- | --- |
| `provider` | `codex` or `claude` for native execution. Omission retains the original Codex default. |
| `binary`, `binary_sha256`, `interface_version` | Absolute installed executable path, SHA-256 digest and exact supported interface version. |
| `account_sha256` | Digest of the authorized, provider-observed native account boundary. |
| `home`, `workspace` | Private host directories as required by the carrier. Use a separate empty workspace. |
| `max_tokens`, `max_reworks`, `max_concurrent`, `max_turn_seconds` | Observed per-turn token ceiling, rework ceiling, service-wide concurrency and execution time limit in seconds. |
| `limits` | Finite `max_invocations`, `max_attempts` and `max_concurrent` (per-engagement concurrency) settings. |

For `codex`, also supply the absolute `codex_home` path. The account pin
identifies the routed ChatGPT workspace account ID, verified through App Server.
For `claude`, also supply the absolute Linux Bubblewrap executable path (`backend`)
and its `backend_sha256` digest. Use the existing dedicated, private Claude
configuration directory as `home`. Each native invocation is bound to the
model selected from its captured canonical registry and workload mapping.
The service's admitted carrier declaration must cover that selection.
Use the existing provider model-registry override to configure exact concrete
Claude model identifiers (beginning `claude-`) for the authorized workloads.
The managed Claude carrier requires a concrete primary model. Aliases such
as provider defaults or inherited models cannot establish that exact binding.
For each issued selection, the managed carrier admits the authorized primary
provider and its concrete workload model and effort mapping. A role-specific
override that differs from every eligible primary mapping needs separate
managed-route support and approval.
The foreground native workflows retain their existing model selection rules.

#### Claude Code worker prerequisites

The Claude Code carrier targets the documented native command-line interface
with the following facilities. It requires Claude Code version 2.1.285 or
later, with the exact installed version and executable pinned by the operator.

- The administrator or authorized operator establishes a native Claude sign-in
  using the dedicated configuration directory and Claude Code's supported
  authentication workflow. Select an eligible Claude subscription and access
  to the configured model. Ordinary worker dispatch uses that sign-in without
  inherited developer credentials. Keep this directory dedicated to the service.
  Perform account changes with the governed service stopped and obtain the
  applicable admission for the new account before further dispatch.
  The worker mounts that directory at its isolated configuration location and
  uses a separate empty home directory. Keep the configured native login
  directory outside the engagement journal, receipts and worker workspace.
  Claude Code's `--bare` mode omits
  support for native subscription credentials, so the managed carrier uses
  its restricted native mode (`--restricted`) and explicit managed settings.
  Claude Code's `--safe-mode` disables the explicit MCP resource connection
  needed by the scoped broker.
- JAI verifies the `claude auth status` observation for the isolated
  configuration directory, requiring `authMethod` equal to `claude.ai` and
  an observable email and organization ID. The `subscription_account_pin`
  helper in `governed_claude_transport.py` computes the account SHA-256 pin
  from those canonicalized observed fields. Keep account data private.
- Structured content is returned by `claude -p` using `--json-schema` and
  JSON output. The CLI's documented interface validates a structured return,
  and its SDK describes bounded internal correction on structured tool input.
  The provider-facing CLI schema uses JSON Schema draft-07. The host checks
  the original canonical contract after receipt, including semantic constraints.
  Restricted mode, explicitly disabled built-in tools, disabled
  slash commands, empty settings sources, strict MCP configuration and a
  private filesystem boundary restrict model access. The single scoped JAI
  read-only broker supplies eligible catalogue and authorized input resources.
  The managed settings pin the model, native login method and observed
  organization and prohibit hooks.
  Session persistence is disabled. Neither worker can change the candidate,
  journal or protected signing records through its tools. The trusted CLI
  process retains host networking to contact its provider. Model-facing
  shell, web and arbitrary network tools are disabled. The implementation
  does not impose a separate destination allowlist on the trusted executable's
  network traffic.
- The CLI receives an explicit model and effort where supported, a maximum
  of 32 CLI turns and an invocation-specific session ID. JAI records the
  pinned executable and interface, account digest, requested model, local
  invocation identity and the actual response and observed session identity.
  The evidence records the provider's observations as supplied, including
  any absence of an observed serving-model identity.
- The host enforces lease, deadline, concurrency, invocation, attempt,
  rework and tool-scope limits, including a maximum of 128 broker calls
  per CLI invocation (calls denied by the broker count). The CLI enforces
  its configured turn limit.
  The host bounds each captured output stream to 16 MiB.
  Token consumption reported in the buffered terminal envelope is an
  observation. The host rejects a result that exceeds the observed-token
  ceiling or lacks the usable usage counters required to verify that ceiling.
  Provider consumption that has already occurred remains part of account
  usage regardless of admission.

The Linux isolation backend and installed Claude Code interface must be
available and must satisfy the deployment's native qualification before
production execution. The host also needs a mountable trusted CPython base
runtime for the private MCP relay. The carrier checks that the relay's
minimal standard-library process can start inside the worker boundary before
model dispatch. The actual provider sign-in and model execution have
yet to be observed for this carrier in a separately authorized environment.
Local verification includes the broker protocol over connected sockets and
a non-model startup probe of the Python relay inside Bubblewrap. The production
pathname socket mount and effective Claude CLI isolation also require
observation in the qualification environment.

[Claude Code CLI reference](https://code.claude.com/docs/en/cli-reference)
· [Headless operation and structured output](https://code.claude.com/docs/en/headless)
· [Authentication](https://code.claude.com/docs/en/authentication)
· [Managed settings](https://code.claude.com/docs/en/managed-settings).

#### Direct OpenAI API worker prerequisites

The direct API carrier uses OpenAI's Responses API over HTTPS (encrypted
Hypertext Transfer Protocol) with structured JSON Schema output and
host-controlled function calls. It runs in the JAI service process on the
operator's host. OpenAI runs inference on its model service. The carrier
requires no installed or authenticated native AI client.

The operator provisions a project-specific API key with permission for the
selected supported model, using OpenAI's supported API project and key
management. The administrator owns the choice of project, organization,
credentials, model, access permissions and billing settings. Choose a model
from the provider's current API catalogue that supports structured output,
function calling, background responses and input token counting.
Confirm access and compatibility in a separately authorized qualification.
Use the exact model identifier in both the carrier configuration and its
captured model-registry mapping. See the [API model registry setup](../configuration/models.md#direct-openai-api-model-routing).

The protected listener configuration supplies these API-specific `carrier`
fields in place of the native executable and account settings above.

| Setting | Content |
| --- | --- |
| `provider`, `enabled` | Select `openai-api` or `anthropic-api` and explicitly set `enabled: true`. Codex is the default when no execution provider is selected. |
| `project_id`, `organization_id` (OpenAI only) | Exact authorized OpenAI project ID and optional organization ID (null when omitted). |
| `workspace_id` (Anthropic only) | Exact authorized Anthropic API workspace ID. |
| `model` | Exact model identifier for every workload, or an object mapping all four workload classes (`light`, `standard`, `heavy`, `research`) to specific authorized models. Each mapping must match the captured registry. |
| `workspace` | Absolute private local workspace directory. |
| `secret_until` | Exclusive UTC epoch-second expiry of the injected API credential. |
| `max_requests`, `max_tool_calls` | Host-enforced request and scoped resource call ceilings per invocation. |
| `max_input_tokens`, `max_output_tokens` | Aggregate input and output token allowances per invocation. The host checks input counts and sends the remaining output limit to the selected API. |
| `max_rate_retries`, `retry_backoff_seconds` | Finite explicit retry allowance and backoff for known rate-limit rejection. |
| `max_tokens`, `max_reworks`, `max_concurrent`, `max_turn_seconds`, `limits` | Existing observed-token, rework, service-wide concurrency, elapsed time, invocation and attempt ceilings. |
| `accounting` | Required setting. Null selects operational limits without monetary reservations. An object contains the budget `policy` and an array of `prices` for explicitly enabled accounting. |

Use the protected `--provider-api-secret-file PATH` listener option to supply
the API key. Keep the key file outside the engagement storage, worker
workspace, configuration and source tree. Give the service user read access
while restricting all other access. Put the key in the file using a secure
secret-provisioning process and keep its contents out of shell arguments,
command history, manifests and qualification records. The API key remains
separate from any private tunnel credential, OAuth introspection secret or
human signing key. The host sets supported API authentication and account headers for the fixed
endpoint of the selected provider. Workers receive only their authorized
context and resource-call interface.

##### OpenAI Responses request and recovery behavior

For each assignment the OpenAI carrier starts a fresh Responses sequence. Function
calls are checked by the existing scoped host broker for the exact invocation.
Every author and reviewer has a distinct sequence and independently entitled
resources. Continuations for tool outputs use only the current assignment's
response chain. No unrestricted shell, filesystem, network or general MCP
tools are presented to the model. The response schema constrains returned
professional content; the host compiles and validates the canonical result.
A provider success response may still be quarantined by the existing JAI
validators for missing, incompatible or unauthorized content.

The carrier uses Responses API background mode with `store: true` so the
host can retrieve and cancel a response by ID and pass the current assignment's
response identity to a tool continuation. OpenAI documents temporary retention
for background polling and a default application-state retention period of at
least 30 days when response storage is enabled. Verify the selected API
project's applicable data handling settings and the assignment's information
classification before qualification. Retain the response and request identities
in private execution evidence. [OpenAI API data controls](https://developers.openai.com/api/docs/guides/your-data#v1responses). Request correlation identifiers help investigate
interrupted dispatch and do not provide documented generation deduplication.

OpenAI prompt caching uses model-dependent minimum prefix lengths and
provider-side cache routing and retention. JAI preserves supported cache
read and write counters, including the 30-minute and 12-hour write counts
when the provider reports a consistent breakdown. Aggregate input usage
already includes those counters. A new assignment starts its own response
sequence and JAI supplies no shared application cache key or extended
retention request. Cache reuse and billing depend on the provider model,
account and actual operation. [OpenAI prompt caching](https://developers.openai.com/api/docs/guides/prompt-caching).

##### Optional accounting for either API carrier

Optional local monetary accounting uses explicitly supplied, time-bounded
pricing and budget documents with the authorized tenant, project, provider
and model. For Anthropic, use the authorized API workspace ID as the
accounting policy's `project`. The policy sets financial reservations and related execution
ceilings. Local reservation costs depend on the administrator's supplied
rates and configured execution bounds. Actual usage observations are
retained independently. Check the real provider's account billing and
usage dashboard for spending, credits and automatic replenishment. The
carrier needs no access to a billing dashboard to run.

With accounting enabled, use the following closed documents inside
`carrier.accounting`. Monetary amounts are integer US dollar (USD)
micros (one million micros equal one US dollar). Quote rates are micros
per million units. All expiry and effective timestamps are UTC epoch seconds.

| Document | Required fields |
| --- | --- |
| `policy`, schema version `jai-carrier-budget-policy/1` | `schema_version`, `enabled`, `tenant`, `project`, `provider` (`openai-api` or `anthropic-api`), `currency` (`USD`), `expires_at`, `max_job_micros`, `max_engagement_micros`, `max_day_micros`, `max_slots`, `max_tokens`, `max_seconds`, `max_attempts`, `backoff_seconds`. |
| Each `prices` entry, schema version `jai-carrier-pricing/1` | `schema_version`, `provider` (`openai-api` or `anthropic-api`), `model`, `workload` (the registered workload class), `currency` (`USD`), `source`, `source_sha256`, `effective_at`, `expires_at`, `rates_micros_per_million`. |

Supply a current conservative price quote for every admitted model and
workload combination. Provide `input_tokens` and `output_tokens` rates and,
optionally, a `request` rate in `rates_micros_per_million` for local attempted
HTTP exchanges, including token counts, polling and explicit rejections.
Cache reads, cache writes and reasoning usage are retained where reported.
Use the highest applicable per-token rate for aggregate input or output
quotes so the reservation remains conservative when the provider charges
different rates for cached input. The local estimate uses the aggregate
quantity and does not model exact cache-tier pricing.
Unknown usage keeps a reservation unresolved where the service cannot settle
it safely. The local ledger applies the approved caps and reservations; its
estimate is independent of the actual provider bill. JAI has no built-in
automatically updated provider prices.

[OpenAI API quickstart](https://developers.openai.com/api/docs/quickstart)
· [Models](https://developers.openai.com/api/docs/models)
· [Structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs)
· [Function calling](https://developers.openai.com/api/docs/guides/function-calling)
· [Background mode and cancellation](https://developers.openai.com/api/docs/guides/background)
· [API usage dashboard](https://platform.openai.com/usage)
· [Billing settings](https://platform.openai.com/settings/organization/billing/overview).

#### Direct Anthropic API worker prerequisites

Select `anthropic-api`, set `enabled: true`, and supply the common API settings
in the table above. Replace the OpenAI project and organization fields with
`workspace_id`, the authorized Anthropic Console API workspace identifier.
Provision a workspace-scoped key for the selected supported model through
Anthropic's API account controls. Use the same protected credential-file
option and maintain the key separately from chat and connection credentials.
The host uses the official Messages and token-counting API endpoints with
API-key authentication, the configured workspace identifier and explicit
API version. The Anthropic API model selection must agree with the captured
[model registry](../configuration/models.md#direct-anthropic-api-model-routing).

Choose a model supporting Messages structured outputs, token counting and
client tools. Each issued assignment receives its own Messages history.
The carrier requests JSON Schema-constrained output and exposes only the
scoped broker tool, whose arguments and entitlement are validated by the host.
A tool continuation includes the assistant tool-use message and host-provided
tool result in the current assignment's history. The reviewer receives the
exact entitled candidate and evidence in a separate context. When the
structured result is invalid or the provider reports refusal or truncation,
the host's existing capture and completion checks govern the disposition.

Messages input token usage distinguishes uncached input, cache creation and
cache reads. JAI retains these provider observations and includes the cache
creation and cache read tokens in the aggregate input token allowance. Where
reported, the original private observation and normalized usage preserve the
five-minute and one-hour cache creation categories (`cache_write_5m_tokens`
and `cache_write_1h_tokens`). Both contribute to the cache creation total;
an absent breakdown stays absent from normalized usage. The optional local
accounting can price the aggregate input ceiling
using a conservative rate that covers the most expensive applicable cache
creation tier.
Cache-related usage does not establish a saving or billed amount. Each
continuation sends the complete authorized message history for that assignment.
JAI currently requests no prompt-cache breakpoints or automatic prompt caching.
Provider-internal schema compilation caching is separate from the assignment
history. Offline fixtures establish context boundaries and usage mapping;
actual cache savings depend on provider behavior and remain unmeasured.

Anthropic documents optional ephemeral caching of exact prompt prefixes,
with organization and supported workspace boundaries, minimum input lengths
and different cache write lifetimes. JAI keeps its authorization and reviewer
isolation at the assignment boundary. [Anthropic prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching).

The provider also documents separate compiled schema retention and complexity
limits for structured outputs. Consider the service's information-handling
arrangements when selecting the applicable model and schema reference values.
Local canonical validation remains binding for properties omitted by the
provider grammar. [Anthropic structured output constraints](https://platform.claude.com/docs/en/build-with-claude/structured-outputs).

The Messages API returns synchronous results. A recorded complete response
can be reconciled from the original durable observation; an interrupted
request without a complete response can remain uncertain even when a request
identifier is available. The carrier does not attempt server-side retrieval
or cancellation of a synchronous message. Local deadlines and cancellation
fence further requests and preserve the original job until its disposition
can be safely established. Explicit rate-limit rejection can be retried under
bounded controls. The service never sends an ambiguous request again or
switches providers automatically.

[Messages API](https://platform.claude.com/docs/en/api/messages/create)
· [Structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs)
· [Token counting API](https://platform.claude.com/docs/en/api/messages/count_tokens)
· [Tool use](https://platform.claude.com/docs/en/agents-and-tools/tool-use/overview)
· [Rate limits](https://platform.claude.com/docs/en/api/rate-limits)
· [API errors](https://platform.claude.com/docs/en/api/errors)
· [Prompt caching](https://platform.claude.com/docs/en/build-with-claude/prompt-caching)
· [API pricing](https://platform.claude.com/docs/en/about-claude/pricing).

#### Connection admission and job handling

Use an empty `evidence` list and null `fixture_manifest` for managed
operation. The service runs under an unprivileged user. The existing
authenticated native route and separate protected signer remain under
operator management.

For a Claude Code carrier or a remote OAuth governed connection, the
qualification bundle also includes an independently accepted `carrier-route`
record. Its `schema_version` is `jai-web-native-carrier-route/1`, with the
selected execution `provider`, canonical `configuration_sha256` of the exact
`carrier` settings, `carrier_sha256` of the authorized capabilities and
`native_carrier_sha256` of the accepted actual capture receipt in the same
bundle. `provider_observation` records the separately qualified actual native
execution. An admitted deployment requires an actual independently verified observation,
recorded as `LIVE_VERIFIED` in the qualification record.
That condition is currently unmet for Claude Code. The original Codex
private deployment retains its existing qualification and binding contract.
The verified records must cover the selected deployment's actual runtime.
Historical qualification evidence remains applicable to verified unchanged
components, while a changed runtime requires its corresponding current records.

Each direct API carrier also requires independently accepted
provider-specific evidence of actual capture and governed integration, including
applicable operational and optional accounting limits, before production
admission. The qualification bundle's `api-carrier-route` record uses schema
`jai-web-api-carrier-route/1`, the selected provider (`openai-api` or `anthropic-api`), status `PASS`, and
provider observation `LIVE_VERIFIED` (actual verified provider execution). It
binds the exact configuration, carrier
capability, runtime, source, applicable policy and governed tool schema SHA-256
digests. Its witnesses cover the independently reviewed API carrier, governed
service, capability declaration, author and reviewer captures, bounded
execution, authority parity, local integration changes and MCP transport. The
qualification has explicit `verified_at` and `expires_at` UTC timestamps.
For a remote OAuth route, `distribution` is null. For the private tunnel route,
`distribution` binds the exact artifact and binding contract digests. The
separate machine administrator's deployment approval identifies the carrier
kind as `api`. Actual OpenAI API and Anthropic API execution remains unobserved. Configuring an API key and setting the enablement
flag alone cannot authorize production dispatch.

For remote access by a registered Claude client, select configuration schema
`jai-web-governed-remote/1` and the governed resource path. Use the existing
[remote OAuth settings](../getting-started/mcp.md#remote-access-with-authentication),
including `connection`, `secret_until` and `idp_ca`, alongside the governed
`carrier`, `native` and `qualification` settings above. The remote connection
has a `product_receipt` instead of the private tunnel and plugin binding
settings. From the matching source checkout, prepare a separate
unbound runtime with the common packaging utility, choosing an unused output
directory under an existing protected parent.

```sh
python3 -B .ai/setup/web/mcp_package.py --root . --product governed-workflow-execution \
  prepare-runtime --provider anthropic --surface claude-web \
  --output "$HOME/jai-claude-governed"
```

This example selects Claude web as the MCP client. The generated private
listener template leaves carrier and qualification settings unconfigured.
Choose the actual registered client surface when preparing another supported
connection. `product-scope --config PATH` emits the expected remote product
scope for independent review. The separate remote product receipt binds
the exact registered client and scope to the verified governed product,
selected carrier and native authority evidence. Its local integration evidence
and actual client observation are recorded independently. Native routes reuse
the applicable existing governed product and distribution qualification chain.
For the API route, the remote product receipt uses schema
`jai-web-remote-mcp-product/2` and `carrier_kind: "api"`, and binds the separately
qualified API carrier witness. Use the receipt's
accepted local integration digest in the deployment scope. A private
ChatGPT registration observation cannot authorize a Claude connection.

For the original ChatGPT Work private connection:

- Use the listener's `runtime-manifest --config PATH` command to export
  the exact installed runtime manifest into a private file. The common
  binding utility's `--product governed-workflow-execution` option selects
  this product. Supply the verified registration and deployment-scope
  records, their digests, and the exact runtime manifest as described in
  the common configuration reference.
- `python3 .ai/setup/web/workflow_listener.py admission-scope --config PATH`
  computes the exact scope for the administrator's review. Before connection
  binding, it provides the product and runtime pins needed by the binding
  utility.
- After verifying the binding and the deployment scope, the machine
  administrator records the explicit approval in
  `/etc/jai/governed-workflow-admission.json`. The current qualification,
  configuration, binding, enrolled session and access boundary must match.
  The approval uses `jai-web-governed-admission/2` and the reported
  `deployment_sha256`, `product_sha256`, `qualification_sha256`,
  `access_boundary_sha256` and `service_uid` fields, with decision
  `APPROVE` and an applicable `approved_from` and `approved_until` UTC
  window. Keep write access with the administrator.

For the separately authorized remote OAuth governed connection, pass the
  private `--introspection-secret-file PATH` to `admission-scope`, `doctor`,
`serve`, `enroll` and `reconcile`. Use `--approved-edge` for an independently
approved external HTTPS edge. The remote governed admission has its own
administrator-controlled file `/etc/jai/remote-mcp-governed-admission.json`
and schema `jai-web-remote-governed-admission/1`. It uses the same approval
pins and time window described above, together with the exact governed
profile from `product-scope`. The admission covers this specific OAuth
client, execution carrier, account and runtime.

For either direct API carrier, supply the separate protected
`--provider-api-secret-file PATH` option to `admission-scope`, `doctor`,
`serve`, `enroll` and `reconcile` in addition to connection-specific
settings. `runtime-manifest` and `product-scope` are offline scope inspection
commands and need no API credentials.

For both connections:

- `python3 .ai/setup/web/workflow_listener.py doctor --config PATH` checks
  the admitted service configuration. The `serve` command starts the
  protected listener.
- The native workflow controller issues assignments and invocations using
  its existing lifecycle. On the host, use `enroll --config PATH
  --engagement-id ID --invocation INVOCATION --deadline UTC_SECONDS` with
  the listener. It returns the opaque job identifier and revision for an
  actual issued invocation. The enrolled operator may dispatch, inspect or
  cancel that exact job from the authorized connection.
- Use `reconcile --config PATH --engagement-id ID --job-id ID` with the
  listener after an interruption. Reconciliation observes the original
  attempt and releases capacity only after a verified disposition. It
  does not send another model turn.

The same native workflow continues to enforce dependencies and hold
escalated work until the applicable human decision. The service relays
public lifecycle, acceptance and release receipts through the existing
native verifier and writer. The protected signer and approval decisions
remain with their authorized human operators.

### Context efficiency

Scoped author and reviewer turns receive a bounded assignment-specific
resource containing exact local criteria, the mandate, applicable profile
constraints, selected professional references and relevant material.
Small text is supplied directly and larger or binary inputs keep their
original resource handles. Professional instruction bytes, broker read
rights, independent reviewer restrictions and the complete canonical result
contract are preserved. Previously prepared work retains its original
immutable presentation.
The managed Claude carrier requires a new scoped content projection at each
phase. To move previously prepared legacy Claude work to this managed route,
resolve the original invocation's disposition first. A local confirmed stop
allows the native workflow to issue fresh scoped work under its normal
authorization. Retain the original preparation in the engagement history.

Offline comparisons of a minimal author/reviewer handoff and a
multi-input workflow measured two planned resource reads per work turn
where the previous presentation required between 14 and 23. The exact
professional knowledge and output schema remained available. These are
measured offline context and retrieval differences. The provider's
cumulative token savings depend on actual execution and caching and have
not yet been measured for the optimized presentation.

### Qualification status

| Status | Scope |
| --- | --- |
| Implemented | The managed Linux listener verifies the exact qualification and separately approved deployment, enrolls durable jobs for native issued assignments and resolves dispatch, status, cancellation and reconciliation. |
| Locally verified | Tests exercise governed startup, durable job controls, ownership, result projection, deployment expiry and revocation, the optimized context and distinct lifecycle, acceptance and release authorization callbacks using offline fixtures. Existing native signature and lifecycle evidence covers the unchanged native mechanisms. |
| Actually observed and accepted | An isolated Codex author and an independent read-only reviewer completed a native handoff. The native validator accepted both results. Private read-only chat access has separate live transport evidence for its documented operator configuration. |
| Compositionally accepted | The published 26.12.4 Linux distribution combines the accepted native captures, compatible transport and authority evidence, locally verified governed service and exact reproducible unbound package and binding mechanism. Software distribution publication is bound to the reviewed source commit and release tag. |
| Deployment-specific | Remote governed discovery, invocation and attachment have not been observed on an authorized customer deployment. Product and distribution qualification may use applicable verified component evidence. Operation requires separate authorization for the exact deployment. |
| Claude Code locally verified carrier | Local tests use scripted CLI responses, distinct issued author and reviewer contexts, canonical result validation, scoped broker requests and durable job recovery. Actual Claude Code subscription execution, structured author and reviewer captures, and deployed native isolation remain unobserved. Existing accepted Codex evidence applies to its observed environment. |
| Direct OpenAI API locally verified carrier | Offline protocol fixtures exercise the structured content and host-controlled resource boundary. Actual provider requests, model and account compatibility, accepted author and independent reviewer captures and provider-reported usage remain unobserved. Production admission requires separate applicable qualification. |
| Direct Anthropic API locally verified carrier | Offline Messages protocol fixtures verify scoped structured content, tool handling, limits and durable job behavior. Actual provider requests, model and account compatibility, accepted author and independent reviewer captures and provider-reported usage remain unobserved. Production admission requires separate applicable qualification. |
| Governed remote OAuth locally verified connection | Local tests cover protected listener discovery, the separate client and carrier selection, admitted job dispatch and rejected unauthorized requests with a scripted worker. Each actual Claude or ChatGPT client connection remains subject to its own compatibility and qualification evidence. |

#### Future Claude Code carrier qualification

Arrange a separately authorized native qualification on a disposable Linux
environment with the pinned executable, dedicated sign-in, scoped account,
isolated workspace and matching JAI runtime. Obtain the operator's explicit
authorization for one bounded synthetic author/reviewer handoff with the
selected model. An initial qualification can use one concurrent job,
at most four native invocations (author and reviewer selection and work),
one attempt per phase, zero reworks, a 120-second limit per turn and a
10,000-token observed ceiling per turn. The owner must approve the actual
limits and fixture before the first authenticated turn. Use the native
lifecycle to issue the assignments without changing the existing workflow
or human authority rules. Retain the actual CLI version, account and model observations,
exact invocation and assignment identities, original structured provider
responses, capture lineage and canonical validator decisions in private
evidence. The reviewer must receive the exact accepted candidate binding in
its own context. Demonstrate denial of unrelated resources and candidate
modifications, verify the signing boundary, and distinguish observed
terminal results from uncertain execution. Preserve the host records for
the same job if recovery is needed. A scripted response or successful
non-model account check alone cannot establish actual native execution.

Once this evidence is independently reviewed, use the existing bounded
deployment admission process to authorize the exact carrier and connection.
Live compatibility of each chat client must be qualified separately.

#### Future direct API carrier qualification

Obtain separate owner authorization for a bounded synthetic author and
conditional independent reviewer handoff on an explicitly configured API
project or Anthropic API workspace and model. Qualify one selected provider
at a time. Prepare the assignments using the existing workflow
controller and host-enrolled job management, with one concurrent job, a finite
pair deadline, one permitted attempt per assignment, finite request, tool and
token ceilings and zero rework. A minimal fixture can use a 120-second limit,
8 HTTP requests, 2 scoped tool calls and 10,000 aggregate input and output
tokens per invocation, with zero rate retries. The owner selects the actual limits before
the first authenticated API request. Any required separate selection assignment
must fall within the explicitly approved total invocation allowance.

Retain the actual request and response identities, scoped input and schema
bindings, tool authorization observations, provider usage when supplied,
configured operational limits and original structured response captures in
private evidence. If local monetary accounting is enabled, retain the approved
price and policy pins, conservative reservations and observed use. Use the
existing validators to establish actual acceptance of the author candidate
before issuing its independent reviewer. The reviewer must receive that
exact candidate and entitled evidence in a fresh read-only context. Verify
the actual reviewer result against the issued review contract and preserve
the human decision boundary. A missing or ambiguous response remains bound
to its original attempt and requires safe reconciliation. For the Anthropic
carrier, preserve Message and request identifiers and original usage categories
where available; exercise the documented bounded local cancellation and
interrupted-response disposition. A local fixture can establish the rejection
and recovery behavior of the host without an additional live model turn.

Independently review this evidence and the applicable locally verified
integration delta before approving an actual deployment. A successful API
request, mock response or local cost estimate cannot substitute for accepted
actual governed author and reviewer results.

Use the [native installation guide](../getting-started/install.md) for governed
work today. The local-process adapter below serves a separate host use case.

## Linux local-process adapter

The local-process adapter supports a Linux host route, `json-process/1`, around
an existing journal-format-9 Store. It is distinct from the native Claude Code
and Codex parent interface described in [governed SABSA](../using/layered-engagement.md).
Process execution alone does not establish professional review, acceptance or
release permission. Actual confinement depends on the configured host boundary.

## Host invocation

The runtime receives an actually issued leaf context and host configuration.
It is the sole journal writer and needs no signing key for dispatch, control or
recording. Only explicit L0 decisions use the external human signing companion.
See [runtime recording](../architecture/governed-runtime-recording.md) for the
workspace boundary and the distinction between evidence and authorization.

```sh
python3 .ai/runtime/tools/governed_dispatch.py \
  --store /operator/engagement.jsonl \
  --engagement engagement-id \
  --context /operator/issued-context-ref.json \
  --config /operator/dispatch-config.json
```

All paths above are placeholders for operator-owned host files. The context file
contains its exact VersionRef, not a worker-selected actor or a fabricated
assignment. The context must be issued, currently applicable, within its finite
deadline, and limited exclusively by `elapsed_ms` with unit `ms`. The dispatcher
records actual start and measured usage, captures the process return, and records
the existing Store completion under its issued context. Success reports `status: completed`, the Store
`completion` response, `usage_ms`, and `audit_blob_id`; failure returns a diagnostic
and a nonzero CLI status. Successful execution does not establish professional
PASS, acceptance, or permission to release.

## Closed host configuration

```json
{
  "protocol": "jai.host-dispatch/1",
  "workers": [{
    "provider": "json-process/1",
    "argv": ["/usr/bin/python3", "/worker/main.py"],
    "files": [{"path": "/operator/worker/main.py", "name": "main.py", "sha256": "REPLACE_WITH_EXACT_SHA256"}]
  }],
  "destinations": [],
  "tools": [],
  "limits": {"packet_bytes": 100000, "total_bytes": 1000000}
}
```

Replace the illustrative digest with the actual lowercase 64-character SHA-256.
Enroll the functional chooser and each available work implementation in
`workers`. The dispatcher selects the exact matching entry from the current
context phase and captured choice; the caller cannot substitute a different
model or worker. Only explicitly enrolled flat worker assets are mounted under `/worker`.
Destination entries are `{handle, owner, root}`: `owner` is the exact assignment
ownership object, and `root` is an existing absolute host directory. Tool entries
are `{policy, worker}`, with an exact tool-policy VersionRef and the same worker
configuration shape. Enrollment does not replace the issued effect grant.
Unknown fields/providers, unsupported metrics, unavailable native isolation,
and assets overlapping L0 signing material, Store or controller material fail closed.

## Worker transport

The worker reads one JSON line with protocol `jai.process/1`, operation `input`,
the exact `run_id`, `assignment`, `context`, `manifest`, `attachments`, and
`manifest_hash`, and `execution`. Selection executes the global functional
chooser with no domain-effect rights and returns one actual `select_execution`
decision. Work consumes that same entity's exact choice in a fresh context.
Manifest entries contain `{handle, ref, use_scope, record}`.
Attachment entries identify exact authorized bytes by handle, blob ID and size;
an attachment must belong to a readable declared input, not merely exist in the
Store. Only purpose-specific records are delivered; another entity's transcript
and the complete engagement history are not recursively included.

Every entity also receives the full captured public role catalogue read-only at
`/catalogue/catalogue.json` and `/catalogue/instructions/<slug>.md`. Reading an
unselected specialty requires no task grant or neighbor request. Selected prompt
instructions only reduce context size. Full private routing/model configuration
is not delivered as ordinary policy-material handles. The same public bytes
remain readable when separately supplied as an authorized business input.

Review packets carry the exact structural `assessment_basis`, not a supplied
verdict. A setter receives bounded direct-child `owned_returns`; same-layer
rows can include its own issued child mandate and verified published material.
Cross-layer rows expose interface outcomes, not the other layer's staff or work
in progress. `current_slots` reports raw selected references and establishing
acts; an invalid current reference is never replaced by null or an older PASS.
Entitled revision feedback is explicitly historical and is not a new governing
input. All delivery remains subject to the existing byte bounds.

A completed child can publish an existing result without creating another
record. Its terminal intent is visible through the exact result fact captured in
the parent's `ready_basis`; integration publication additionally requires a valid,
unheld bundle. A context issued before that fact cannot see the later publication.
This projection does not create a new readiness token, qualify pending evidence or
repeat the child work. The existing producer, scope and adjacent-layer filters
still apply.

Each request is one JSON line with a unique per-process string `id`, an
`operation`, and exactly its operation fields:

| Operation | Fields | Effect |
| --- | --- | --- |
| `read` | `handle` | Read an authorized exact manifest attachment. |
| `propose` | `data` | Capture base64 output bytes; host returns `blob_id` and `size`. |
| `materialize` | `subject`, `blob_id`, `destination_handle` | Create an immutable version artifact under the exact granted owner's enrolled root. |
| `measure` | `tool_policy`, `targets` | Run the enrolled exact tool in the same native boundary. |
| `return` | `value` | Return the single canonical governed RunReturn from this process. |

Responses carry the same `id`, `ok`, and `result`, or `error: {code, message}`.
A measurement executable receives a bounded JSON input packet and emits raw
stdout; its captured blob and actual exit status are evidence of execution,
not a professional verdict. Raw measurement bytes count against the invocation's
existing aggregate byte limit. Nested tool brokers are unsupported.

New result material must be bytes captured from this run or explicitly delivered
authorized inputs/published outcomes. Echoing a digest, another context, or a host path cannot establish
producer identity. A worker needing clarification returns its own typed
`information_request` in RunReturn. Supplying a response and issuing another
context belongs to the later orchestration workflow. Missing declared bytes
prevent launch; corrupted identities are integrity failures and
cannot be replaced with guessed summaries.

## Native boundary and pending artifacts

Bubblewrap namespaces, read-only mounts, cleared environment, closed inherited
descriptors, and a native libseccomp filter enforce isolation. Shells and child
processes remain usable inside private scratch; forbidden host operations fail
through the native boundary, not a command blacklist. The worker cannot access
L0 signing material, ledger, controller, global project, or host network sockets. Network
retrieval is unsupported by this backend; this is not a role/layer policy
prohibiting public knowledge.

Broker grants supplement that boundary with exact JAI ownership, input,
tool-policy and destination authorization. Each operation rechecks current Store
state. The existing expected-head checks reject conflicting writes; an unrelated
commit does not invalidate an otherwise eligible run. Interrupted or rejected
execution records actual usage and an audit of effects already performed.
Materialized bytes may therefore remain as historical pending artifacts after
cancellation. Filesystem creation and ledger commitment are not one atomic
transaction, and such artifacts grant no current applicability or permission.

Native Codex/Claude execution, external services, unmeasurable token/cost limits,
automatic scheduling and the replacement release gate remain outside this
local-process adapter's scope. It requires the configured native boundary
before launch.
