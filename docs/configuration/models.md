# Providers, models and reasoning effort

AI IT House does not hard-code provider model names into the role knowledge. Instead, agents use workload classes that are resolved by the provider adapter.

## Workload classes

| Class | Intended workload | Typical use |
| --- | --- | --- |
| `light` | low-cost, fast bounded work | routing, inventory, simple structured tasks |
| `standard` | mainstream professional work | most authoring, normal analysis, standard reviews |
| `heavy` | high-complexity work | architecture, policy, diagnosis, consequential synthesis |
| `research` | highest-complexity exploratory work | deep investigation, novel methods, high uncertainty |

## Default mapping from the current model registry

| Workload | Claude | Codex/OpenAI | Reasoning effort (both providers) |
| --- | --- | --- | --- |
| `light` | `haiku` | `gpt-6-luna` | `low` |
| `standard` | `sonnet` | `gpt-6.2-sol` | `medium` |
| `heavy` | `opus` | `gpt-6-astra` | `high` |
| `research` | `opus` | `gpt-6-astra` | `xhigh` |

## Why reasoning effort matters

In both provider mappings, reasoning effort is part of the routing policy. This lets the organisation align cost, latency and quality expectations by workload class rather than by editing every role definition.

## Effective routing files

Package default:

```text
~/.ai/it-role-house/models/model-registry.json
```

Effective merged copy used by the installation:

```text
~/.ai/it-role-house/models/effective-model-registry.json
```

## Responsibility boundary

A normal Claude/Codex user selects the business task and, where relevant, requests a stronger or cheaper quality/cost profile in the conversation. A **deployment administrator** owns these provider mappings and installs/validates model-routing overrides; changing environment variables or JSON files is a system-configuration action, not a per-engagement user step. Codex/Claude adapters resolve the effective workload class when dispatching agents. Do not infer successful isolation or a particular live model version from the mere presence of a mapping string; verify against the actual provider invocation and policy.

## Organisation-specific override patterns

Default override path:

```text
~/.config/ai-it-house/models.json
```

Environment variable:

```bash
export AI_HOUSE_MODEL_CONFIG=/secure/config/ai-it-house-models.json
```

Installation argument:

```bash
./install.sh --model-config /secure/config/ai-it-house-models.json
```

## Example override

```json
{
  "providers": {
    "codex": {
      "classes": {
        "standard": {
          "model_selector": "gpt-5.6-sol",
          "reasoning_effort": "medium"
        }
      }
    }
  }
}
```

## Validation commands — administrator or CI

```bash
python3 ~/.ai/it-role-house/tools/model_router.py self-test
python3 ~/.ai/it-role-house/tools/provider_parity.py
```

These should be part of any controlled enterprise upgrade.

## Direct OpenAI API model routing

The managed governed service can explicitly select a direct OpenAI application
programming interface (API) execution carrier in the development implementation.
Native Codex remains the default. API execution has its own provider key in the
model registry, selected independently of the Model Context Protocol (MCP)
client and its authentication. Configure the API model through the existing
administrator-owned registry override and the protected service configuration.
The deployment admits the exact model captured in each assignment.

The following illustrative override configures the same concrete primary model
for every supported workload class. Select an actual OpenAI API model identifier
with the necessary Responses API, structured output, function calling, input
token counting and background response support. GPT-6.2 Sol is listed in the
provider catalogue as supporting the Responses API and structured outputs and
function calling. Actual account access and compatibility must be established
under separate qualification. The example grants no model execution authority.

```json
{
  "providers": {
    "openai-api": {
      "display_name": "OpenAI API",
      "adapter": "openai-api",
      "selection_strategy": "explicit-api-model",
      "strategy_scope": "project-internal",
      "classes": {
        "light": {"model_selector": "gpt-6.2-sol", "reasoning_effort": "low"},
        "standard": {"model_selector": "gpt-6.2-sol", "reasoning_effort": "medium"},
        "heavy": {"model_selector": "gpt-6.2-sol", "reasoning_effort": "high"},
        "research": {"model_selector": "gpt-6.2-sol", "reasoning_effort": "xhigh"}
      }
    }
  }
}
```

Set the listener's `carrier.model` to that same authorized identifier. To
authorize distinct models by workload, set `carrier.model` to an object
with complete `light`, `standard`, `heavy` and `research` keys mapped to
concrete model identifiers. Each mapping must agree with the captured
registry for its workload. Use only concrete primary mappings for this
carrier, with no inherited model or fallbacks. Captured role or profile
preferences remain subject to the administrator's authorized mappings.
A different API project, model mapping or route
requires an explicitly configured and independently admitted service.
The model registry contains routing information only. Store API credentials
separately in protected runtime configuration.

[OpenAI API model catalogue](https://developers.openai.com/api/docs/models)
· [GPT-6.2 Sol model details](https://developers.openai.com/api/docs/models/gpt-6.2-sol)
· [Governed service API settings](../operations/governed-dispatch.md#direct-openai-api-worker-prerequisites).

## Direct Anthropic API model routing

Choose `anthropic-api` as the dedicated execution provider and enable it in the
protected listener configuration. The MCP client, connection credentials and
human authority are selected independently. Use the same model registry override
mechanism as for OpenAI API. Configure exact Anthropic API model identifiers
supporting Messages JSON Schema structured outputs, token counting and client
tools. Select a model identifier returned unchanged by the API, rather than a
moving alias resolved by the provider. For example, replace `AUTHORIZED_MODEL`
below with the model identifier
approved for the Anthropic API workspace and available from the current provider
catalogue.

```json
{
  "providers": {
    "anthropic-api": {
      "display_name": "Anthropic API",
      "adapter": "anthropic-api",
      "selection_strategy": "explicit-api-model",
      "strategy_scope": "project-internal",
      "classes": {
        "light": {"model_selector": "AUTHORIZED_MODEL"},
        "standard": {"model_selector": "AUTHORIZED_MODEL"},
        "heavy": {"model_selector": "AUTHORIZED_MODEL"},
        "research": {"model_selector": "AUTHORIZED_MODEL"}
      }
    }
  }
}
```

Set `carrier.model` to the same model or workload mapping. Use concrete primary
mappings without inherited models or fallbacks. Omit `reasoning_effort` for the
Anthropic API route and choose the default workload profile or an approved
profile without an explicit effort setting. The Messages adapter disables
extended thinking and leaves effort unset for this structured worker route.
The exact model, API workspace
and limits require separate admission. API access and model compatibility remain
unobserved in the development implementation.

[Anthropic model catalogue](https://platform.claude.com/docs/en/about-claude/models/overview)
· [Structured outputs](https://platform.claude.com/docs/en/build-with-claude/structured-outputs)
· [Governed service API settings](../operations/governed-dispatch.md#direct-anthropic-api-worker-prerequisites).

## Operator execution profiles

Operators can select project model/effort preferences using `/jai-profile` in
Claude or `$workflow-profile` in Codex. This does not edit deployment mappings or
change authority. See [execution profiles and efficiency](execution-profiles.md)
for precedence, immutable run snapshots, context boundaries and compact statistics.

## Choosing a class and returning to workload routing

`/jai-profile workload` in Claude and `$workflow-profile workload` in Codex restore
explicit class-based routing for future runs without deleting context settings or
custom profiles. The local entity chooses its class and matching model with a
recorded reason; there is no automatic measured difficulty classifier. Canonical
`model_class` defaults, the `standard` projection fallback and the lightweight
native chooser have different purposes. See [workload complexity and routing](execution-profiles.md#how-workload-complexity-is-chosen).
