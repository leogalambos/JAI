# Deployment and recovery

[Choose your JAI setup](../getting-started/deployment-options.md) for a
comparison of native JAI, Lite and connected chat options.


This procedure targets journal format **9**, semantic wire format
`jai.semantic-return/1` and host encoders 2 through 5. Use the actual reviewed
revision and file manifest to identify the verified runtime bytes.
[Encoder compatibility](../reference/governed-delivery-protocol.md#journal-and-encoder-compatibility)

## Prerequisites and preparation

Installation uses Python 3.10+ and its standard library. Contract processing also
requires `jsonschema>=4.18,<5` in the selected runtime interpreter. An existing
compatible environment need not be replaced. See [installation](../getting-started/install.md).
Bubblewrap/libseccomp are requirements of the retained process backend, not
universal prerequisites for native Claude/Codex delegation.
The managed Claude Code execution carrier requires Bubblewrap for its
dedicated Linux worker boundary. Its native subscription configuration,
executable and exact version must be separately authorized for that boundary.

Before replacing managed files, stop engagement writers and preserve outstanding
invocation identities. Back up software, managed provider configuration and public
trust. Retain each engagement's **newest journal, CAS directory, locator and pinned
enrollment** together. Installer backups do not replace operational data backups.
The installer offers operator-confirmed creation of a default signing key, as
described in [human authority](human-authority.md). Existing keys are preserved;
`--force-genkey` requires confirmation and keeps a private backup. Dry runs and
noninteractive installations never create keys. Generation does not enroll
public trust or grant signing authority; private keys remain outside agent access.

Freeze the exact source hashes, desired installation hashes/modes and selected
model registry. Record reviewed uncommitted delivery changes explicitly instead
of presenting a modified checkout as a clean commit. Preserve an operator's
valid existing model-registry override rather than silently selecting new models.

## Existing installer and verification

From the reviewed checkout, select an existing compatible interpreter:

```sh
JAI_RUNTIME_PYTHON=/absolute/path/to/python3
git rev-parse HEAD
"$JAI_RUNTIME_PYTHON" -c 'import sys; sys.path.insert(0,".ai/runtime/tools"); from runtime_dependencies import jsonschema_status; s=jsonschema_status(); print(s); raise SystemExit(s["status"]!="ready")'
JAI_PYTHON="$JAI_RUNTIME_PYTHON" bash ./install.sh --dry-run
```

Review the dry-run before applying the same plan:

```sh
JAI_PYTHON="$JAI_RUNTIME_PYTHON" bash ./install.sh
```

Use the same explicit `--model-config` selection on both commands when needed.
Exit status 2 means a managed-file conflict. Inspect actual local changes before
explicitly choosing the installer's existing `--force`; do not automatically retry
with force. Its backups cannot override evidence, applicability or permissions.

Equal content with different installed permissions is a mode-only delta. Normal
installation backs up the previous file and corrects its mode without rewriting
its content; dry-run reports the delta without changing it.

Verify every desired installed hash and mode against the reviewed plan.
Check the composed role inventory, expected commands and selected provider
routes, the runtime Python, and unrelated settings and public trust. A successful copy or help response
does not establish that a model executed work. The checkout GUIDE is a symlink;
installation materializes its canonical bytes without depending on checkout paths.

`JAI_PYTHON` selects the installer interpreter only. Start a new provider session
with the chosen runtime Python's directory first on `PATH`, so hooks and the
foreground runtime use that environment. A shell-profile edit is unnecessary.
Installing both projections requires no client launch or account credentials.
Projections do not prove separate operating-system confinement for each child.

## Select a SABSA row algorithm

For a new governed SABSA engagement, tell `/sabsa` in Claude Code or
`$workflow-sabsa` in Codex which row mode to use. The workflow selects
`deterministic` by default. The governed SABSA entry accepts these options on `start`:

| Option | Input |
| --- | --- |
| `--sabsa-row-mode MODE` | Default for all rows. Choose `deterministic` or `left-to-right`. |
| `--sabsa-row-modes FILE` | JSON object with layer numbers as string keys and mode names as values, for example `{"3":"left-to-right"}`. |
| `--question-dependencies FILE` | JSON object keyed by layer number, then by dependent question. For example, `{"1":{"who":["what"]}}` makes L1 Who wait for What. |

Use keys `"1"` through `"6"` and exact lowercase question names. Additional
prerequisites are merged with the maintained rules. Invalid names, self
dependencies and cycles are rejected. The runtime captures the policy at launch,
and resume reuses it. The [SABSA delivery profile](../reference/sabsa-delivery-profile.md#row-scheduling)
explains how each algorithm evaluates dependencies.

The same row policy is available through both clients. The orchestrating
parent uses the start command for its transport and supplies the local task
file, criteria and engagement identifiers. The dedicated entry enrolls the
built-in baseline automatically. Append `--authoring-contract FILE` only when
an additional selected standard has been compiled, and `--delivery-scope FILE`
when capturing the explicit agreed scope and mandatory artefacts. See the
[authoring contract and scope procedure](../using/layered-engagement.md#select-an-authoring-contract).

=== "Claude Code"

    ```sh
    "$JAI_RUNTIME_PYTHON" "$HOME/.ai/it-role-house/tools/governed_sabsa_entry.py" \
      --transport claude start --home .fabric --engagement "$ENGAGEMENT_ID" \
      --work-item "$WORK_ITEM_ID" --task "$TASK_FILE" --criteria "$CRITERIA_FILE" \
      --sabsa-row-mode deterministic
    ```

    The Claude parent keeps the foreground runtime open and handles native
    collaboration and admission through that session.

=== "Codex CLI"

    ```sh
    "$JAI_RUNTIME_PYTHON" "$HOME/.ai/it-role-house/tools/governed_sabsa_entry.py" \
      --transport codex --codex "$CODEX_EXECUTABLE" start --home .fabric \
      --engagement "$ENGAGEMENT_ID" --work-item "$WORK_ITEM_ID" --task "$TASK_FILE" \
      --criteria "$CRITERIA_FILE" \
      --sabsa-row-mode deterministic
    ```

    JAI starts the Codex App Server child process and handles dispatch and admission.

### Read the Codex carrier activity

The launching terminal prints a short UTC activity line to standard error
when the carrier starts or recovers a turn. The line gives the layer,
question or work kind and the beginning of the assigned task. In parallel mode
these lines follow the order in which turns are started or recovered.

```text
09:34:12Z start L2 what author/work Compare the current service controls
```

Each line is limited to 160 display columns, with up to 100 characters
from the assigned task. Start or resume with `--json`
when a parent needs structured stdout. The operator terminal uses plain text
by default. Three ready turns can run concurrently. In plain text mode the carrier saves an authentication handoff
in its private `operator-action.json`. An activity line records the carrier's current operation. Verify
return admission in the existing structured status.

When a turn reaches its work deadline, the carrier refuses further
tool work for its exact binding and requests interruption. It records
cancellation after observing the terminal turn. The scheduler then checks
which steps remain ready under their current grants. An unconfirmed stop
is reported for reconciliation, with no fresh dispatch of that turn.

The carrier saves the exact turn identifier from the dedicated worker thread
when App Server reports a start, including before its request acknowledgment.
A later acknowledgment must match that identifier. If both observations are
missing, reconciliation needs the original thread's exact turn history.

### Pause and resume a carrier slice

On the installed Codex route, use `--slice-ms` or `--slice-tokens` after
`start` or `resume` to set the elapsed-time or observed-token threshold
for one carrier run. Reaching the threshold stops new dispatch.
Already issued turns settle under their current grants, so measured
consumption can exceed the slice threshold. Missing token telemetry
pauses further dispatch. The operator can set a new execution slice in
the same engagement. The carrier starts a replacement App Server on resume,
retains admitted outputs and reconciles any existing turn binding.
Expired governing budgets still need their normal operator extension.
These limits control workflow execution. The user or administrator manages
provider billing and monitors actual expenses. [Provider usage and billing](../getting-started/deployment-options.md#check-access-and-costs-before-choosing).

The operator's private `info.log` beside the journal records each task's
complete text in UTF-8. Terminal activity keeps the shorter preview.

### Recover a blocked row

When the runtime reports `question_order_conflict`, retain the exact
`procedure` reference from the response as JSON. Pause the foreground carrier,
save the operator's instruction to switch that row to dependency order in a
local text file, and run:

```sh
"$JAI_RUNTIME_PYTHON" "$HOME/.ai/it-role-house/tools/governed_sabsa_entry.py" \
  --transport claude change-blocked-row-order --session "$SESSION_LOCATOR" \
  --procedure "$PROCEDURE_REF_FILE" --operator-instruction "$INSTRUCTION_FILE"
```

Use the complete reference object, including the engagement, scope, logical ID
and version ID. The runtime accepts the switch only for the reported blocked
layer procedure in the current scope. It records the instruction and switches
that procedure to deterministic dependency order with its mandatory
prerequisites intact. Resume the same engagement using its original carrier.

## Codex provider transport probe

Test the exact Codex executable in the context that will launch the carrier:

```sh
python3 .ai/runtime/tools/governed_codex_carrier.py \
  --codex /absolute/path/to/codex probe
```

The probe starts App Server, checks the worker configuration and submits one
fixed model turn. It uses a temporary working directory and creates no Gen2
engagement. It reports JSON and returns zero only when the turn completes.
A local startup error reports its phase and available errno. A failed
provider turn reports an allowlisted category and the HTTP status when
available. No provider response body or account identity is included.

For a connection failure, compare the exact binary and launch context. A
passing probe from an authenticated terminal is evidence for that context.
If a probe inside a Codex session reports no account and HTTP 401, preserve
the failure and use an authorised authenticated launch context for the
carrier. Restarting the engagement alone cannot change authentication.

A bound turn that ends with confirmed HTTP 401 or unauthorized leaves its
cancelled invocation in the journal. The installed carrier publishes an
`authenticated-host-launch` operator action containing the exact command.
The Codex parent asks the operator to run it in an authenticated host
terminal and waits for that result. The authenticated carrier opens the same
engagement and uses current Store readiness for any fresh work. The parent
uses the carrier's read-only `observe-host` command to wait in bounded
intervals, then audits the same engagement after the host stops.
An open L0 escalation carries its exact episode and package references to
the parent through the same observer, including when the carrier is still
active. The parent presents the actual decision request from the existing
read-only handoff dossier.

## Provider launch boundaries

Codex needs a launch context that can authenticate the App Server and
enforce the configured worker restrictions. A host-side dispatcher can
receive a scoped request and return the recorded result while keeping
provider authentication on the host. A missing or expired dispatcher
should be reported before dispatch, with the operator action needed to
start it. Transport success establishes neither workflow completion nor
human authority.

Claude Code uses the foreground runtime and the active client's native
delegation for local parent-driven workflows. Chat-connected governed
execution additionally supports a separately configured Claude Code CLI
carrier using structured output and a scoped resource broker. The JAI
backend and its configured execution carrier run on the operator's host.
MCP client identity and native account authorization are independently
checked. See [managed governed dispatch](governed-dispatch.md).
Keep the actual provider route and its availability distinct when
reporting a blocked run.

Direct OpenAI and Anthropic application programming interface (API) execution
are explicitly enabled carriers of the same chat-connected governed
service. They use the managed host's protected API credentials, authorized
API project or workspace and model. Neither route requires a native client
process or native client sign-in. See [API configuration and qualification](governed-dispatch.md#direct-openai-api-worker-prerequisites).

## Restart and recovery

The parent resumes governed SABSA work through its original transport and
session locator. Use the independent Fabric report for historical generic
Layered engagements.

If the provider rate-limits work, reports exhausted usage or becomes
unavailable, preserve the engagement journal and its execution records.
When service is available again, resume the original session under current
authority and operational limits. Reconciliation checks any interrupted
invocation against its saved binding and retains work already admitted to
the engagement.

For the chat-connected service, preserve its private state database with the
native journal and carrier receipts. Use the existing managed listener's
`reconcile` command for the original enrolled job and exact invocation.
Claude Code CLI records a local durable dispatch claim before starting the
worker. The host can recover a recorded terminal observation or confirmed
non-dispatch without launching another worker. A local process that timed
out, was killed or lost its response can have initiated provider work. Such
uncertainty retains its reservation and requires reconciliation of the
original invocation. Claude Code provider-level resumption has not been
established for this carrier. Accepted results, independent review state
and outstanding human authority requests stay in the native journal.

The direct API carrier records the intent of each generation before sending
the request. When OpenAI returns a response identifier, the service can
retrieve or cancel the corresponding background response using that
identifier within the operation's limits. A lost initial response may leave
the request without a recoverable identity. In that case the job remains
unresolved with its original reservation. A request correlation identifier
helps investigate a lost response but does not confer request deduplication.
Anthropic Messages returns synchronous responses. The service can recover a
complete response recorded in the original durable observation. No documented
retrieve or cancel operation for a synchronous message is used. Local
cancellation fences further requests; incomplete or lost responses may retain
the original reservation because the remote effect remains unknown.
Reconcile the original job before asking for another assignment. The
service retains existing accepted results and does not automatically route
work through another provider.

=== "Claude Code"

    ```sh
    "$JAI_RUNTIME_PYTHON" "$HOME/.ai/it-role-house/tools/governed_sabsa_entry.py" \
      --transport claude resume --session "$SESSION_LOCATOR"
    ```

=== "Codex CLI"

    ```sh
    "$JAI_RUNTIME_PYTHON" "$HOME/.ai/it-role-house/tools/governed_sabsa_entry.py" \
      --transport codex --codex "$CODEX_EXECUTABLE" resume --session "$SESSION_LOCATOR"
    ```

    Use the absolute path of the Codex executable used at launch. The optional
    `--parallel N` goes before `start` or `resume` and accepts 1 through 6.

Reconcile the exact prepared intent or bound handle before continuing. Do not
repeat completed/uncertain work, reset local budgets, or replay the whole prefix
at every step. Initialization establishes the Store once; ordinary processing
keeps it warm. Continuation is separate from output acceptance and release.

For changed derived inputs, their owner records a new criterion and explicit
replacement effects. Obtain fresh affected verification; do not inherit an old
PASS. The installed independent audit explains the exact current basis.

For software recovery, stop writers and preserve the current data tail first.
Restore reviewed software/configuration or use the existing installer from the
known reviewed package. **Never restore an old journal over current decisions.**
If the restored reader does not support the data format or pinned enrollment,
retain the complete immutable archive and start a distinct engagement from
actual authorized inputs. No migration or acceptance continuity is assumed.
Missing/corrupt required CAS files fail explicitly; working paths are not substitutes.
