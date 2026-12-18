# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""OpenAI Responses API transport for exact, isolated governed invocations."""

from dataclasses import dataclass, field
from pathlib import Path
import re

from authentication.secrets import SecretStore
from .native_base import native
from governed_structured_output import HOST_SELECTION_PROJECTIONS, project_codex_schema
from .api_runtime import ApiContext, ApiPeer, ApiCarrierBase, _ProviderFailure, _IDENTIFIER, _COUNTER_LIMIT


CARRIER = "openai-responses-api"
_ENDPOINT = "https://api.openai.com/v1/responses"
_PROTOCOL = "openai-responses/1"
_RESPONSE_ID = re.compile(r"resp_[A-Za-z0-9_-]{1,128}")
_PENDING = {"queued", "in_progress"}
_TERMINAL = {"completed", "failed", "incomplete", "cancelled"}


@dataclass(frozen=True)
class OpenAILaunchContext(ApiContext):
    """Owner-authorized project, exact model and finite API limits.

    ``secret_store`` resolves only the provider API credential in protected
    process memory. The workspace is a local isolation anchor, never a tool
    mount. All request limits apply to an entire singleton worker invocation.
    """

    error_provider = "OPENAI"

    workspace: Path
    project_id: str
    organization_id: str | None
    model: str | tuple[tuple[str, str], ...]
    secret_store: SecretStore = field(repr=False, compare=False)
    max_requests: int = 32
    max_tool_calls: int = 8
    max_input_tokens: int = 64000
    max_output_tokens: int = 16000
    max_rate_retries: int = 2
    retry_backoff_seconds: int = 2

    def peer(self, clock):
        """Return a transport restricted to the configured project and official endpoint."""
        # Fetch the secret at the exact recorded exchange boundary, so an
        # unavailable credential can settle the already reserved local intent.
        return _ResponsesPeer(self, clock)


class _ResponsesPeer(ApiPeer):
    """Official Responses API request construction and error classification."""

    request_id_header = "x-request-id"

    def _request_parameters(self, operation, response_id, correlation, credential):
        headers = {"Authorization": "Bearer " + credential, "OpenAI-Project": self.context.project_id,
                   "X-Client-Request-Id": correlation, "Accept": "application/json"}
        if self.context.organization_id is not None:
            headers["OpenAI-Organization"] = self.context.organization_id
        url, method = _ENDPOINT, "POST"
        if operation == "count":
            url += "/input_tokens"
        elif operation in {"retrieve", "cancel"}:
            if not isinstance(response_id, str) or not _RESPONSE_ID.fullmatch(response_id):
                raise _ProviderFailure("identity", definitive=True)
            url += "/" + response_id
            if operation == "retrieve":
                method = "GET"
            else:
                url += "/cancel"
        elif operation != "create":
            raise _ProviderFailure("identity", definitive=True)

        return method, url, headers

    def _classify(self, status, request_id, raw, response_headers):
        code = None
        try:
            error = native._decode(raw).get("error", {})
            code = error.get("code")
        except (ValueError, KeyError, TypeError, AttributeError, RecursionError, OverflowError):
            pass
        classification, definitive, retryable, retry_after = "provider-unavailable", False, False, 0
        if status in {401, 403}:
            classification, definitive = "authentication", True
        elif status == 404:
            classification, definitive = "model-or-response-unavailable", True
        elif status in {400, 422}:
            classification, definitive = "request-rejected", True
        elif status == 429:
            definitive = True
            classification = "credit-exhausted" if code == "insufficient_quota" else "rate-limited"
            retryable = code == "rate_limit_exceeded" and response_headers.get("x-should-retry") != "false"
            delay = response_headers.get("retry-after")
            if retryable and delay is not None:
                if re.fullmatch(r"[0-9]{1,3}", delay):
                    retry_after = int(delay)
                    retryable = retry_after <= self.context.retry_backoff_seconds * (self.context.max_rate_retries + 1)
                else:
                    retryable = False
        return _ProviderFailure(classification, definitive=definitive, http_status=status,
                               request_id=request_id, retryable=retryable, retry_after=retry_after)


def _usage(response):
    value = response.get("usage")
    if not isinstance(value, dict):
        return None
    counts = {key: value.get(key) for key in ("input_tokens", "output_tokens", "total_tokens")}
    if (any(type(amount) is not int or not 0 <= amount <= _COUNTER_LIMIT for amount in counts.values())
            or counts["total_tokens"] != counts["input_tokens"] + counts["output_tokens"]):
        return None
    for category, field, ceiling in (("input_tokens_details", "cached_tokens", "input_tokens"),
                                     ("output_tokens_details", "reasoning_tokens", "output_tokens")):
        details = value.get(category)
        if isinstance(details, dict):
            amount = details.get(field)
            if type(amount) is int and 0 <= amount <= counts[ceiling]:
                counts["cached_input_tokens" if field == "cached_tokens" else field] = amount
    details = value.get("input_tokens_details")
    if isinstance(details, dict):
        written = details.get("cache_write_tokens")
        # Report cache writes only when they fit alongside the observed read
        # count; the provider's input total already includes both categories.
        if type(written) is int and 0 <= written <= counts["input_tokens"] - counts.get("cached_input_tokens", 0):
            counts["cache_write_tokens"] = written
            breakdown = details.get("cache_write_tokens_details")
            if isinstance(breakdown, dict):
                short = breakdown.get("ttl_30m_tokens")
                long = breakdown.get("ttl_12h_tokens")
                if (all(type(amount) is int and 0 <= amount <= written for amount in (short, long))
                        and short + long == written):
                    counts.update(cache_write_30m_tokens=short, cache_write_12h_tokens=long)
    return counts


class OpenAICarrier(ApiCarrierBase):
    """Execute a singleton through the Responses API and its response recovery endpoints."""

    provider = "openai-api"
    carrier_id = CARRIER
    context_type = OpenAILaunchContext
    endpoint = _ENDPOINT
    protocol = _PROTOCOL
    response_id_pattern = _RESPONSE_ID
    pending_states = _PENDING
    terminal_states = _TERMINAL
    handle_prefix = "openai-response:"
    usage_categories = ("cached_input_tokens", "reasoning_tokens", "cache_write_tokens",
                        "cache_write_30m_tokens", "cache_write_12h_tokens")
    _usage = staticmethod(_usage)

    def _response_status(self, response):
        status = response.get("status")
        return status if (response.get("object") == "response" and isinstance(status, str)
                          and status in _PENDING | _TERMINAL) else None

    def _lineage_matches(self, response, previous):
        return "previous_response_id" not in response or response["previous_response_id"] == previous

    def _initial_input(self, prompt):
        return prompt

    def _input_count(self, count):
        return count.get("input_tokens") if count.get("object") == "response.input_tokens" else None

    def _create_body(self, body, remaining):
        return body | {"background": True, "store": True, "max_output_tokens": remaining}

    def _continuation(self, input_value, response, call, output):
        return [{"type": "function_call_output", "call_id": call["call_id"], "output": output}]

    def _format(self, response):
        items = response.get("output")
        if not isinstance(items, list) or any(not isinstance(item, dict) for item in items):
            raise _ProviderFailure("malformed-response", definitive=True)
        items = [item for item in items if item.get("type") != "reasoning"]
        if len(items) != 1:
            raise _ProviderFailure("malformed-response", definitive=True)
        item, = items
        if "status" in item and item["status"] != "completed":
            raise _ProviderFailure("malformed-response", definitive=True)
        if item.get("type") == "function_call":
            if not isinstance(item.get("call_id"), str) or not _IDENTIFIER.fullmatch(item["call_id"]):
                raise _ProviderFailure("malformed-response", definitive=True)
            try:
                arguments = native._decode(item["arguments"].encode())
            except (ValueError, KeyError, TypeError, AttributeError, RecursionError, OverflowError):
                arguments = None
            return "tool", {**item, "arguments": arguments}
        if item.get("type") == "message" and item.get("role") == "assistant":
            content = item.get("content")
            if isinstance(content, list) and len(content) == 1 and isinstance(content[0], dict):
                if content[0].get("type") == "refusal":
                    raise _ProviderFailure("provider-refusal", definitive=True)
                if content[0].get("type") == "output_text" and isinstance(content[0].get("text"), str):
                    return "content", content[0]["text"]
        raise _ProviderFailure("malformed-response", definitive=True)

    def _body(self, receipt, input_value, previous_id=None):
        prepared = self._prepared()
        selection = self._initial["phase"] == "selection"
        tool = native._tool(scoped=True, selection=selection, host_selection_receipt=selection
            and prepared["model_view"]["return"]["worker_projection"] in HOST_SELECTION_PROJECTIONS)
        body = {"model": self._model["model"], "input": input_value,
                "instructions": "Perform only the issued worker task. Use the scoped broker for entitled resources; return the exact structured work content.",
                "text": {"format": {"type": "json_schema", "name": "jai_worker_content", "strict": True,
                                    "schema": prepared["worker_content_schema"]}},
                "tools": [{"type": "function", "name": tool["name"], "description": tool["description"],
                           "parameters": project_codex_schema(tool["inputSchema"]), "strict": True}],
                "parallel_tool_calls": False, "truncation": "disabled"}
        effort = self._initial["model_controls"]["model"].get("reasoning_effort")
        if effort:
            body["reasoning"] = {"effort": effort}
        if previous_id is not None:
            body["previous_response_id"] = previous_id
        if receipt["tool_calls"] >= self._context.max_tool_calls:
            body["tool_choice"] = "none"
        return body
