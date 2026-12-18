# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Anthropic Messages API protocol for isolated governed worker invocations."""

from dataclasses import dataclass, field
from pathlib import Path
import re

from authentication.secrets import SecretStore
from .api_runtime import ApiCarrierBase, ApiContext, ApiPeer, _ProviderFailure, _COUNTER_LIMIT
from .native_base import native


CARRIER = "anthropic-messages-api"
_ENDPOINT = "https://api.anthropic.com/v1/messages"
_VERSION = "2023-06-01"
_STOP_STATES = {"end_turn": "completed", "tool_use": "completed", "max_tokens": "max-tokens",
                "refusal": "refusal", "stop_sequence": "stop-sequence", "pause_turn": "pause-turn",
                "model_context_window_exceeded": "context-window-exceeded"}
_TOOL_ID = re.compile(r"toolu_[A-Za-z0-9_-]{1,128}")


@dataclass(frozen=True)
class AnthropicLaunchContext(ApiContext):
    """Owner-authorized Anthropic workspace, exact model and bounded singleton policy.

    The credential store supplies the workspace's API key only at the exchange
    boundary. The local workspace is an isolation anchor, not a remote mount.
    """

    error_provider = "ANTHROPIC"
    workspace: Path
    workspace_id: str
    model: str | tuple[tuple[str, str], ...]
    secret_store: SecretStore = field(repr=False, compare=False)
    max_requests: int = 32
    max_tool_calls: int = 8
    max_input_tokens: int = 64000
    max_output_tokens: int = 16000
    max_rate_retries: int = 2
    retry_backoff_seconds: int = 2

    @property
    def project_id(self):
        """Return the workspace identity used by the shared optional API ledger."""
        return self.workspace_id

    @property
    def organization_id(self):
        """Return the absent secondary account selector for shared context validation."""
        return None

    def peer(self, clock):
        """Return the official Messages transport for this exact workspace."""
        return _MessagesPeer(self, clock)


class _MessagesPeer(ApiPeer):
    """Nonstreaming Messages and token counting with explicit workspace authentication."""

    request_id_header = "request-id"

    def _request_parameters(self, operation, response_id, correlation, credential):
        if operation not in {"create", "count"} or response_id is not None:
            raise _ProviderFailure("identity", definitive=True)
        headers = {"x-api-key": credential, "anthropic-version": _VERSION,
                   "anthropic-workspace-id": self.context.workspace_id, "Accept": "application/json"}
        return "POST", _ENDPOINT + ("/count_tokens" if operation == "count" else ""), headers

    def _classify(self, status, request_id, raw, response_headers):
        classification, definitive, retryable, retry_after = "provider-unavailable", False, False, 0
        if status in {401, 403}:
            classification, definitive = "authentication", True
        elif status == 404:
            classification, definitive = "model-or-response-unavailable", True
        elif status in {400, 413, 422}:
            classification, definitive = "request-rejected", True
        elif status == 429:
            classification, definitive = "rate-limited", True
            try:
                error = native._decode(raw)["error"]
                if error.get("details", {}).get("error_code") == "enforced_spend_limit_reached":
                    classification = "credit-exhausted"
                delay = response_headers.get("retry-after", "")
                # A missing retry-after can indicate a spend cap. Do not retry
                # ambiguous overloads or longer delays than the local policy permits.
                if (classification == "rate-limited" and error.get("type") == "rate_limit_error"
                        and response_headers.get("x-should-retry") != "false"
                        and re.fullmatch(r"[0-9]{1,3}", delay)):
                    retry_after = int(delay)
                    retryable = retry_after <= self.context.retry_backoff_seconds * (self.context.max_rate_retries + 1)
            except (ValueError, KeyError, TypeError, AttributeError, RecursionError, OverflowError):
                pass
        return _ProviderFailure(classification, definitive=definitive, http_status=status,
                               request_id=request_id, retryable=retryable, retry_after=retry_after)


def _usage(response):
    value = response.get("usage")
    if not isinstance(value, dict):
        return None
    uncached, output = value.get("input_tokens"), value.get("output_tokens")
    cached = value.get("cache_read_input_tokens")
    written = value.get("cache_creation_input_tokens")
    # For arithmetic, inactive nullable cache counters contribute zero.
    # Include the observed breakdown only when the provider supplies a count.
    categories = [uncached, output, 0 if cached is None else cached, 0 if written is None else written]
    if any(type(amount) is not int or not 0 <= amount <= _COUNTER_LIMIT for amount in categories):
        return None
    uncached, output, cache_read, cache_write = categories
    total_input = uncached + cache_read + cache_write
    if total_input + output > _COUNTER_LIMIT:
        return None
    counts = {"input_tokens": total_input, "output_tokens": output, "total_tokens": total_input + output}
    if cached is not None:
        counts["cached_input_tokens"] = cached
    if written is not None:
        counts["cache_write_tokens"] = written
    creation = value.get("cache_creation")
    if isinstance(creation, dict) and written is not None:
        five_minutes = creation.get("ephemeral_5m_input_tokens")
        one_hour = creation.get("ephemeral_1h_input_tokens")
        if (all(type(amount) is int and 0 <= amount <= written for amount in (five_minutes, one_hour))
                and five_minutes + one_hour == written):
            counts.update(cache_write_5m_tokens=five_minutes, cache_write_1h_tokens=one_hour)
    details = value.get("output_tokens_details")
    if isinstance(details, dict):
        thinking = details.get("thinking_tokens")
        if type(thinking) is int and 0 <= thinking <= output:
            counts["reasoning_tokens"] = thinking
    return counts


# Anthropic's grammar excludes several bounds and supports only a subset
# of regular expressions. Keep exact constraints in the pinned worker schema
# and validate that schema at native admission.
_LOCAL_CONSTRAINTS = {"minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum", "multipleOf",
                      "minLength", "maxLength", "maxItems", "uniqueItems", "pattern"}


def _grammar(schema):
    """Translate only schema positions, retaining closed types and exact value enums."""
    result = {}
    for key, value in schema.items():
        if key in _LOCAL_CONSTRAINTS:
            continue
        if key in {"properties", "$defs"}:
            result[key] = {name: _grammar(shape) for name, shape in value.items()}
        elif key in {"anyOf", "allOf"}:
            result[key] = [_grammar(shape) for shape in value]
        elif key == "items":
            result[key] = _grammar(value)
        elif key == "minItems":
            result[key] = min(value, 1)
        else:
            result[key] = value
    local = {key: value for key, value in schema.items() if key in _LOCAL_CONSTRAINTS}
    if schema.get("minItems", 0) > 1:
        local["minItems"] = schema["minItems"]
    if local:
        constraints = ", ".join(f"{key}={value}" for key, value in local.items())
        result["description"] = (result.get("description", "") + " Host-validated constraints: " + constraints).strip()
    return result


class AnthropicCarrier(ApiCarrierBase):
    """Execute a singleton over Messages with local, assignment-only continuation history.

    No remote retrieval or cancellation endpoint is assumed for a synchronous
    message. A lost generation response remains unresolved under its job lease.
    Recovery can replay only original durable observations and never sends a
    fresh message or continues an interrupted tool round.
    """

    provider = "anthropic-api"
    carrier_id = CARRIER
    context_type = AnthropicLaunchContext
    endpoint = _ENDPOINT
    protocol = "anthropic-messages/1"
    response_id_pattern = re.compile(r"msg_[A-Za-z0-9_-]{1,128}")
    pending_states = frozenset()
    terminal_states = frozenset(_STOP_STATES.values())
    handle_prefix = "anthropic-message:"
    usage_categories = ("cached_input_tokens", "cache_write_tokens", "cache_write_5m_tokens",
                        "cache_write_1h_tokens", "reasoning_tokens")
    _usage = staticmethod(_usage)

    def _response_status(self, response):
        stop = response.get("stop_reason")
        if response.get("type") == "message" and response.get("role") == "assistant" and isinstance(stop, str):
            return _STOP_STATES.get(stop)
        return None

    def _lineage_matches(self, response, previous):
        # Messages has no server-side previous-response reference. The exact
        # continuation request is bound by the shared durable payload digest.
        return True

    def _initial_input(self, prompt):
        return [{"role": "user", "content": prompt}]

    def _input_count(self, count):
        return count.get("input_tokens")

    def _create_body(self, body, remaining):
        return body | {"max_tokens": remaining}

    def _continuation(self, input_value, response, call, output):
        return [*input_value, {"role": "assistant", "content": response["content"]},
                {"role": "user", "content": [{"type": "tool_result", "tool_use_id": call["call_id"],
                                               "content": output, "is_error": output.startswith("P_SCOPE:")}]}]

    def _format(self, response):
        content = response.get("content")
        if not isinstance(content, list) or not content or any(not isinstance(block, dict) for block in content):
            raise _ProviderFailure("malformed-response", definitive=True)
        if response["stop_reason"] == "tool_use":
            tools = [block for block in content if block.get("type") == "tool_use"]
            if (len(tools) == 1 and all(block.get("type") in {"text", "tool_use"} for block in content)
                    and isinstance(tools[0].get("id"), str) and _TOOL_ID.fullmatch(tools[0]["id"])):
                tool = tools[0]
                return "tool", {"call_id": tool["id"], "name": tool.get("name"), "arguments": tool.get("input")}
        elif (len(content) == 1 and content[0].get("type") == "text"
              and isinstance(content[0].get("text"), str)):
            return "content", content[0]["text"]
        raise _ProviderFailure("malformed-response", definitive=True)

    def _body(self, receipt, input_value, previous_id=None):
        prepared = self._prepared()
        tool = native._tool(scoped=True, selection=self._initial["phase"] == "selection")
        return {"model": self._model["model"], "messages": input_value,
                "system": "Perform only the issued worker task. Use the scoped broker for entitled resources; return the exact structured work content.",
                "output_config": {"format": {"type": "json_schema", "schema": _grammar(prepared["worker_content_schema"])}},
                "tools": [{"name": tool["name"], "description": tool["description"],
                           "input_schema": _grammar(tool["inputSchema"]), "strict": True}],
                "thinking": {"type": "disabled"},
                "tool_choice": ({"type": "none"} if receipt["tool_calls"] >= self._context.max_tool_calls
                                else {"type": "auto", "disable_parallel_tool_use": True})}
