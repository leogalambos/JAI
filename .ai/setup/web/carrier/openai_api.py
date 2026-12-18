# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""OpenAI Responses API transport for exact, isolated governed invocations."""

import asyncio
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import dataclass, field
from hashlib import sha256
import json
from pathlib import Path
import re
import time
from uuid import uuid4

from jsonschema import Draft202012Validator

from authentication.secrets import Purpose, Secret, SecretStore
from .codex import NativeCarrierBase, TOOLS, _digest, _INTEGRITY, _PROVIDER_UNAVAILABLE
from .codex import lc, operator, native, LayeredSession
from .contracts import CarrierError, document_digest, native_model_snapshot, validate
from governed_native_provider import STRUCTURED_OUTPUT, selection_receipt_required, selection_receipt_length
from governed_structured_output import project_codex_schema
from model_router import resolve_snapshot


CARRIER = "openai-responses-api"
_ENDPOINT = "https://api.openai.com/v1/responses"
_PROTOCOL = "openai-responses/1"
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}")
_RESPONSE_ID = re.compile(r"resp_[A-Za-z0-9_-]{1,128}")
_PENDING = {"queued", "in_progress"}
_TERMINAL = {"completed", "failed", "incomplete", "cancelled"}
_MAX_RESPONSE_BYTES = 16 * 1024 * 1024
_COUNTER_LIMIT = 9007199254740991


@dataclass(frozen=True)
class OpenAILaunchContext:
    """Owner-authorized project, exact model and finite API limits.

    ``secret_store`` resolves only the provider API credential in protected
    process memory. The workspace is a local isolation anchor, never a tool
    mount. All request limits apply to an entire singleton worker invocation.
    """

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

    def __post_init__(self):
        """Reject unsafe routing identifiers and unbounded or inconsistent policy."""
        if (not isinstance(self.workspace, Path) or not self.workspace.is_absolute()
                or not isinstance(self.project_id, str) or not _IDENTIFIER.fullmatch(self.project_id)
                or self.organization_id is not None and (not isinstance(self.organization_id, str)
                    or not _IDENTIFIER.fullmatch(self.organization_id))
                or not callable(getattr(self.secret_store, "get", None))):
            raise CarrierError("INVALID_OPENAI_CONFIGURATION")
        workloads = {"light", "standard", "heavy", "research"}
        if isinstance(self.model, str):
            selections = dict.fromkeys(workloads, self.model)
        elif isinstance(self.model, tuple):
            try:
                selections = dict(self.model)
                if len(self.model) != len(selections):
                    raise ValueError("Duplicate workload")
            except (TypeError, ValueError):
                raise CarrierError("INVALID_OPENAI_CONFIGURATION") from None
        else:
            raise CarrierError("INVALID_OPENAI_CONFIGURATION")
        if set(selections) != workloads or any(not isinstance(model, str) or not _IDENTIFIER.fullmatch(model)
                                               or model == "inherit" for model in selections.values()):
            raise CarrierError("INVALID_OPENAI_CONFIGURATION")
        object.__setattr__(self, "model", tuple(sorted(selections.items())))
        for value, minimum, maximum in ((self.max_requests, 3, 1000), (self.max_tool_calls, 0, 100),
                                        (self.max_input_tokens, 1, 10**8), (self.max_output_tokens, 16, 10**8),
                                        (self.max_rate_retries, 0, 10), (self.retry_backoff_seconds, 1, 60)):
            if type(value) is not int or not minimum <= value <= maximum:
                raise CarrierError("INVALID_OPENAI_LIMITS")

    def model_for(self, workload):
        """Resolve one exact authorized workload selector from immutable configuration."""
        return dict(self.model)[workload]

    def secret(self, now):
        """Resolve a currently valid bearer credential or raise a redacted failure."""
        try:
            value = self.secret_store.get(Purpose.PROVIDER_API)
            if (type(value) is Secret and type(value.expires_at) is int and value.expires_at > now
                    and isinstance(value.value, str) and re.fullmatch(r"[!-~]{1,512}", value.value)):
                return value
        except Exception:
            pass
        raise CarrierError("OPENAI_CREDENTIAL_UNAVAILABLE")

    def peer(self, clock):
        """Return a transport restricted to the configured project and official endpoint."""
        # Fetch the secret at the exact recorded exchange boundary, so an
        # unavailable credential can settle the already reserved local intent.
        return _ResponsesPeer(self, clock)


class _ProviderFailure(Exception):
    def __init__(self, code, *, definitive=False, http_status=None, request_id=None, retryable=False):
        self.code = code
        self.definitive = definitive
        self.http_status = http_status
        self.request_id = request_id
        self.retryable = retryable
        super().__init__(code)


class _ResponsesPeer:
    """Use the already admitted HTTP client, with no redirects or ambient configuration.

    The dynamic schemas and original HTTP response bytes are already supplied by
    JAI. The REST transport avoids an additional SDK dependency and its default
    retries. A client request ID is a diagnostic correlation, not deduplication.
    """

    def __init__(self, context, clock):
        self.context, self.clock = context, clock

    def request(self, operation, *, body, response_id, correlation, deadline):
        """Run one bounded HTTPS exchange, returning original bytes and request identity."""
        try:
            secret = self.context.secret(self.clock())
        except CarrierError:
            raise _ProviderFailure("authentication", definitive=True) from None
        timeout = min(deadline - time.monotonic(), secret.expires_at - self.clock())
        if timeout <= 0:
            raise _ProviderFailure("deadline", definitive=True)
        headers = {"Authorization": "Bearer " + secret.value, "OpenAI-Project": self.context.project_id,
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

        async def exchange():
            import httpx2
            async with httpx2.AsyncClient(trust_env=False, follow_redirects=False, timeout=timeout) as client:
                options = {"json": body} if body is not None else {}
                async with client.stream(method, url, headers=headers, **options) as reply:
                    request_id = reply.headers.get("x-request-id")
                    if (not isinstance(request_id, str) or not _IDENTIFIER.fullmatch(request_id)
                            or secret.value in request_id):
                        request_id = None
                    raw = bytearray()
                    async for chunk in reply.aiter_bytes():
                        raw.extend(chunk)
                        if len(raw) > _MAX_RESPONSE_BYTES:
                            raise _ProviderFailure("response-too-large", request_id=request_id)
                    return reply.status_code, request_id, bytes(raw)

        async def bounded():
            return await asyncio.wait_for(exchange(), timeout=timeout)

        try:
            status, request_id, raw = asyncio.run(bounded())
        except _ProviderFailure:
            raise
        except Exception:
            # Exception strings and HTTP error bodies can contain credentials or
            # provider echoes. Preserve only redacted codes, never diagnostics.
            raise _ProviderFailure("transport") from None
        if secret.value.encode() in raw:
            raise _ProviderFailure("credential-echo", request_id=request_id)
        if 200 <= status < 300:
            return raw, request_id
        code = None
        try:
            error = native._decode(raw).get("error", {})
            code = error.get("code")
        except (ValueError, KeyError, TypeError, AttributeError):
            pass
        classification, definitive, retryable = "provider-unavailable", False, False
        if status in {401, 403}:
            classification, definitive = "authentication", True
        elif status == 404:
            classification, definitive = "model-or-response-unavailable", True
        elif status in {400, 422}:
            classification, definitive = "request-rejected", True
        elif status == 429:
            definitive = True
            classification = "credit-exhausted" if code == "insufficient_quota" else "rate-limited"
            retryable = code == "rate_limit_exceeded"
        raise _ProviderFailure(classification, definitive=definitive, http_status=status,
                               request_id=request_id, retryable=retryable)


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
    return counts


class OpenAICarrier(NativeCarrierBase):
    """Execute a singleton through the Responses API and existing Fabric validators.

    Every network exchange has a durable pre-request record. An unknown create
    is never resent. Recovery can retrieve an original response by ID and
    cancel a background response, but cannot create a fresh inference request.
    """

    provider = "openai-api"
    carrier_id = CARRIER
    kind = "api"
    tools = TOOLS
    context_type = OpenAILaunchContext
    prompt_key = "prompt"

    def __init__(self, **options):
        """Enroll the existing exact job lease and confirm the registry model matches configuration."""
        super().__init__(**options)
        if self._model["model"] != self._context.model_for(self._model["workload"]):
            raise CarrierError("UNSUPPORTED_MODEL")
        self._prepared_cache = None

    def capabilities(self):
        """Declare the same explicit model across entitled registry workloads."""
        capabilities = super().capabilities()
        models = [native_model_snapshot(self._registry, self.provider, workload, resolve_snapshot=resolve_snapshot)
                  for workload in sorted(self._registry["providers"][self.provider]["classes"])
                  if resolve_snapshot(self._registry, self.provider, workload)[0] == self._context.model_for(workload)]
        if self._model not in models:
            raise CarrierError("UNSUPPORTED_MODEL")
        return validate("capabilities", capabilities | {"kind": "api", "models": models})

    def allowance_sha256(self):
        """Bind the complete operational policy to this invocation's launch allowance."""
        context = self._context
        return _digest({"local": super().allowance_sha256(), "endpoint": _ENDPOINT, "project": self._project_pin(),
                        "models": dict(context.model), "max_requests": context.max_requests,
                        "max_tool_calls": context.max_tool_calls, "max_input_tokens": context.max_input_tokens,
                        "max_output_tokens": context.max_output_tokens, "max_rate_retries": context.max_rate_retries,
                        "retry_backoff_seconds": context.retry_backoff_seconds})

    def _project_pin(self):
        return _digest({"project": self._context.project_id, "organization": self._context.organization_id})

    def _binding_pin(self, *, legacy=False):
        return _digest({"protocol": _PROTOCOL, "allowance": self.allowance_sha256(),
                        "workspace": str(self._context.workspace),
                        "qualification": self._qualification.approval_ref if self._qualification else None,
                        "lease_token_sha256": sha256(self._lease_token.encode()).hexdigest()})

    def _prepared(self):
        if self._prepared_cache is None:
            self._prepared_cache = LayeredSession.prepare(self._session, self._invocation)
        return self._prepared_cache

    def _authorized_arguments(self, prepared):
        arguments = prepared["invocation"]["arguments"]
        return (arguments.get("model") == self._model["model"] and "worker_content_schema" in prepared
                and arguments.get("effort") == self._initial["model_controls"]["model"].get("reasoning_effort"))

    def _schema_pin(self):
        return sha256(lc.canonical(self._prepared()["worker_content_schema"])).hexdigest()

    def _receipt_version(self):
        return {"protocol": _PROTOCOL, "transport": CARRIER}

    @contextmanager
    def _launch_peer(self, deadline):
        yield self._context.peer(self._clock)

    def _native_receipt(self, row):
        receipt = self._read(self._receipt)
        if receipt is None:
            return None
        if (receipt.get("scope_binding") != row["handle"] or receipt.get("invocation") != self._invocation
                or receipt.get("prompt_id") != row["prompt_id"]
                or receipt.get("scope_digest") != native._scope_digest(receipt)
                or type(receipt.get("scope_sequence")) is not int or receipt["scope_sequence"] < 1
                or any(receipt.get(key) != value for key, value in self._receipt_version().items())
                or receipt.get("stage") not in {"ready", "sending", "bound", "ambiguous", "not-dispatched", "terminal", "stopped"}):
            raise CarrierError(_INTEGRITY)
        requests = receipt.get("requests", [])
        identities = receipt.get("response_ids", [])
        if (not isinstance(requests, list) or len(requests) > self._context.max_requests
                or not isinstance(identities, list) or len(set(identities)) != len(identities)
                or any(not isinstance(item, str) or not _RESPONSE_ID.fullmatch(item) for item in identities)
                or type(receipt.get("tool_calls", 0)) is not int
                or not 0 <= receipt.get("tool_calls", 0) <= self._context.max_tool_calls):
            raise CarrierError(_INTEGRITY)
        if identities:
            if receipt.get("start") != self._start_capture(identities[0]):
                raise CarrierError(_INTEGRITY)
        if receipt["stage"] in {"terminal", "stopped"}:
            capture = receipt.get("capture")
            if not identities or not isinstance(capture, dict) or any(capture.get(key) != value for key, value in receipt["start"].items()):
                raise CarrierError(_INTEGRITY)
        return receipt

    def _start_capture(self, first_response_id):
        prepared = self._prepared()
        capture = {"transport": CARRIER, "first_response_id": first_response_id, "requested_model": self._model["model"],
                   "project_sha256": self._project_pin(), "structured_output": STRUCTURED_OUTPUT,
                   "structured_projection": prepared["model_view"]["return"]["worker_projection"],
                   "output_schema_sha256": self._schema_pin()}
        if self._initial["phase"] == "selection" and selection_receipt_required(prepared["output_schema"]):
            capture["role_selection"] = "catalogue-read/2"
        return capture

    def admission_claim(self, physical, handle):
        """Confirm the exact pre-request claim while no provider ID has been seen."""
        if (physical.get("invocation_id") != self._invocation or physical.get("provider") != self.provider
                or physical["state"] != "uncertain" or physical.get("handle") is not None
                or "started_at_ms" in physical):
            return False
        capture = lc.loads(self._session.store._blob(physical["capture_blob_id"]))
        return capture == {"state": "uncertain", "transport": CARRIER, "scope_binding": handle,
                           "phase": "authorized-dispatch-exposure"}

    def _claimed(self, handle):
        return self.admission_claim(self._session._invocation(self._invocation)[1], handle)

    def _claim(self, row):
        if not self._claimed(row["handle"]):
            self._session.stop(self._invocation, {"state": "uncertain", "transport": CARRIER,
                                                  "scope_binding": row["handle"], "phase": "authorized-dispatch-exposure"})
            if not self._claimed(row["handle"]):
                raise CarrierError(_INTEGRITY)

    def _no_dispatch_proof(self, row, receipt):
        if self._claimed(row["handle"]):
            return None
        proof = super()._no_dispatch_proof(row, receipt)
        if proof is not None:
            proof.update(request_count=len(receipt.get("requests", [])),
                         provider_failure=self._failure(receipt.get("failure")),
                         sequence=receipt["scope_sequence"] * 2 + 1)
        return proof

    def _replay_no_dispatch(self, receipt):
        status = self._session.status(self._invocation)
        if (status["handle"] is not None or (status["state"] not in {"issued", "prepared", "cancelled"}
                                             and not self._claimed(receipt["scope_binding"]))):
            raise CarrierError(_INTEGRITY)
        if status["state"] != "cancelled":
            self._session.stop(self._invocation, receipt["capture"])

    def _record_no_dispatch(self, receipt, reason):
        receipt.update(stage="not-dispatched", capture={"state": "not-dispatched", "reason": reason})
        native._save(self._receipt, receipt)
        self._replay_no_dispatch(receipt)

    def _bind_start(self, receipt):
        status = self._session.status(self._invocation)
        handle = "openai-response:" + receipt["response_ids"][0]
        if status["state"] in {"prepared", "uncertain"} and status["handle"] is None:
            # A response recovered beyond the original Fabric deadline is still
            # an observation, but cannot create a retroactive physical binding.
            if self._initial["deadline_ms"] <= int(time.time() * 1000):
                return False
            LayeredSession.start(self._session, self._invocation, self.provider, handle, receipt["start"])
            status = self._session.status(self._invocation)
        if status["handle"] != handle:
            raise CarrierError(_INTEGRITY)
        return True

    def _network(self, peer, receipt, operation, *, deadline, permitted, body=None, response_id=None):
        retry = False
        while True:
            ceiling = self._context.max_requests - (operation != "cancel")
            if len(receipt["requests"]) >= ceiling:
                raise _ProviderFailure("request-limit", definitive=True)
            if not permitted() or time.monotonic() >= deadline:
                raise _ProviderFailure("permission-ended", definitive=True)
            entry = {"operation": operation, "correlation": str(uuid4()), "state": "sending", "retry": retry}
            if response_id is not None:
                entry["response_id"] = response_id
            if body is not None:
                entry["payload_sha256"] = sha256(native._encode(body)).hexdigest()
            receipt["requests"].append(entry)
            native._save(self._receipt, receipt)
            try:
                if not permitted() or time.monotonic() >= deadline:
                    raise _ProviderFailure("permission-ended", definitive=True)
                raw, request_id = peer.request(operation, body=body, response_id=response_id,
                                               correlation=entry["correlation"], deadline=deadline)
            except _ProviderFailure as error:
                entry.update(state="rejected" if error.definitive else "ambiguous", failure=error.code,
                             http_status=error.http_status, request_id=error.request_id)
                native._save(self._receipt, receipt)
                retries = sum(item.get("retry", False) for item in receipt["requests"])
                if error.retryable and retries < self._context.max_rate_retries:
                    retry = True
                    self._wait(deadline, permitted, self._context.retry_backoff_seconds * (retries + 1))
                    continue
                raise
            # Store the original successful observation before parsing provider fields.
            entry.update(state="observed", request_id=request_id, observation_blob_id=self._session.store.put_blob(raw))
            native._save(self._receipt, receipt)
            try:
                value = native._decode(raw)
                if type(value) is not dict:
                    raise ValueError("Invalid response object")
            except (ValueError, TypeError, UnicodeError):
                raise _ProviderFailure("malformed-response") from None
            return value

    @staticmethod
    def _wait(deadline, permitted, duration):
        end = min(deadline, time.monotonic() + duration)
        while time.monotonic() < end:
            if not permitted():
                raise _ProviderFailure("permission-ended", definitive=True)
            time.sleep(min(0.1, max(0, end - time.monotonic())))
        if not permitted() or time.monotonic() >= deadline:
            raise _ProviderFailure("deadline", definitive=True)

    def _observe_response(self, receipt, response, *, create=False, entry=None):
        identifier, status = response.get("id"), response.get("status")
        if (response.get("object") != "response" or not isinstance(identifier, str) or not _RESPONSE_ID.fullmatch(identifier)
                or status not in _PENDING | _TERMINAL):
            raise _ProviderFailure("malformed-response")
        ids = receipt["response_ids"]
        previous = (ids[-1] if ids else None) if create else (ids[-2] if len(ids) > 1 else None)
        if "previous_response_id" in response and response["previous_response_id"] != previous:
            raise _ProviderFailure("response-lineage")
        if create:
            if (identifier in receipt["response_ids"] or entry is None or entry.get("operation") != "create"
                    or entry.get("state") != "observed" or "bound_response_id" in entry):
                raise _ProviderFailure("response-identity")
            entry["bound_response_id"] = identifier
            receipt["response_ids"].append(identifier)
            if "start" not in receipt:
                receipt["start"] = self._start_capture(identifier)
        elif not receipt["response_ids"] or identifier != receipt["response_ids"][-1]:
            raise _ProviderFailure("response-identity")
        changed = create or receipt.get("stage") != "bound" or receipt.get("response_status") != status
        receipt.update(stage="bound", response_status=status)
        if status in _TERMINAL:
            usage = _usage(response)
            if identifier not in receipt["usage_by_response"] or receipt["usage_by_response"][identifier] != usage:
                receipt["usage_by_response"][identifier] = usage
                changed = True
        if changed:
            native._save(self._receipt, receipt)
        self._bind_start(receipt)
        if response.get("model") != self._model["model"]:
            raise _ProviderFailure("model-mismatch", definitive=status in _TERMINAL)
        return status

    def _totals(self, receipt):
        usages = list(receipt.get("usage_by_response", {}).values())
        if not usages or any(value is None for value in usages):
            return None
        result = {key: sum(value[key] for value in usages) for key in ("input_tokens", "output_tokens", "total_tokens")}
        for key in ("cached_input_tokens", "reasoning_tokens"):
            if all(key in value for value in usages):
                result[key] = sum(value[key] for value in usages)
        result["request"] = len(receipt["requests"])
        return result

    def _within_limits(self, receipt):
        totals = self._totals(receipt)
        return (totals is not None and totals["input_tokens"] <= self._context.max_input_tokens
                and totals["output_tokens"] <= self._context.max_output_tokens and totals["total_tokens"] <= self._max_tokens)

    def _broker(self, receipt, call, permitted):
        if receipt["tool_calls"] >= self._context.max_tool_calls or not permitted():
            raise _ProviderFailure("tool-limit", definitive=True)
        receipt["tool_calls"] += 1
        native._save(self._receipt, receipt)
        prepared = self._prepared()
        selection = self._initial["phase"] == "selection"
        tool = native._tool(scoped=True, selection=selection)
        try:
            if call.get("name") != native.TOOL:
                raise ValueError("Unknown tool")
            arguments = native._decode(call["arguments"].encode())
            if not Draft202012Validator(tool["inputSchema"]).is_valid(arguments):
                raise ValueError("Unlisted broker request")
            member = prepared["members"][0]["member_key"]
            reply = native._response(self._session, self._invocation, member,
                                     {"tool": native.TOOL, "arguments": arguments})
            if "selection_preparation" in reply:
                receipt["selection_preparation"] = reply["selection_preparation"]
                native._save(self._receipt, receipt)
            items = native._relay_items(reply, arguments["request"],
                                        selection_length=selection_receipt_length(prepared["output_schema"]) or 64)
            output = json.dumps([item["text"] for item in items], ensure_ascii=False)
        except (ValueError, KeyError, TypeError, AttributeError, lc.ERROR):
            output = "P_SCOPE: Request denied by the exact read-only member grant."
        return {"type": "function_call_output", "call_id": call["call_id"], "output": output}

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
            return "tool", item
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
        tool = native._tool(scoped=True, selection=self._initial["phase"] == "selection")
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

    def _capture(self, receipt, *, reason=None, raw=None):
        capture = {**receipt["start"], "response_ids": receipt["response_ids"],
                   "observations": [entry["observation_blob_id"] for entry in receipt["requests"] if "observation_blob_id" in entry],
                   "tool_calls": receipt["tool_calls"], "usage": self._totals(receipt)}
        if "selection_preparation" in receipt:
            capture["selection_preparation"] = receipt["selection_preparation"]
        if reason is None:
            receipt.update(stage="terminal", raw_result_blob_id=self._session.store.put_blob(raw), capture=capture)
        else:
            receipt.update(stage="stopped", failure=reason, capture={**capture, "state": "terminated", "reason": reason})
        native._save(self._receipt, receipt)

    def _admit_terminal(self, row, receipt, deadline):
        if not self._bind_start(receipt):
            return
        status = self._session.status(self._invocation)
        if status["state"] in {"returned", "cancelled"}:
            return
        if receipt["stage"] == "terminal":
            with self._admission(row["launch"], row["cutoff"]) as granted:
                if granted and time.monotonic() < deadline:
                    self._session.complete(self._invocation, self._session.store._blob(receipt["raw_result_blob_id"]), receipt["capture"])
                    return
            self._capture(receipt, reason="permission-ended")
        self._session.stop(self._invocation, receipt["capture"])

    def _known_response(self, receipt):
        """Recover an observed create/retrieve/cancel payload that survived a crash."""
        if not receipt["requests"]:
            return None
        # Never mistake an earlier response for the result of an unknown later create.
        for entry in reversed(receipt["requests"]):
            operation = entry["operation"]
            if operation == "count":
                continue
            if operation == "create" and entry["state"] in {"sending", "ambiguous"}:
                return None
            if entry["state"] == "observed":
                try:
                    value = native._decode(self._session.store._blob(entry["observation_blob_id"]))
                    if (not isinstance(value, dict) or value.get("object") != "response"
                            or not isinstance(value.get("id"), str) or not _RESPONSE_ID.fullmatch(value["id"])
                            or value.get("status") not in _PENDING | _TERMINAL):
                        raise ValueError("Invalid response identity")
                except (ValueError, KeyError, TypeError, UnicodeError):
                    if operation == "create":
                        return None
                    continue
                if operation != "create" and (not receipt["response_ids"] or value["id"] != receipt["response_ids"][-1]):
                    continue
                is_new = False
                if operation == "create":
                    if "bound_response_id" not in entry:
                        if value["id"] in receipt["response_ids"]:
                            return None
                        is_new = True
                    elif entry["bound_response_id"] != value["id"] or value["id"] != receipt["response_ids"][-1]:
                        return None
                return value, is_new, entry
        return None

    def _finish_response(self, row, receipt, response, deadline, *, recovery=False):
        status = response["status"]
        if status != "completed":
            self._capture(receipt, reason="provider-" + status)
        elif not self._within_limits(receipt):
            self._capture(receipt, reason="usage-limit-or-unavailable")
        else:
            try:
                kind, value = self._format(response)
            except _ProviderFailure as error:
                self._capture(receipt, reason=error.code)
            else:
                if kind == "tool":
                    if not recovery:
                        return value
                    self._capture(receipt, reason="interrupted-tool-continuation")
                else:
                    self._capture(receipt, raw=value.encode("utf-8"))
        self._admit_terminal(row, receipt, deadline)
        return None

    def _recover(self, row, receipt, deadline, *, force_cancel=False):
        if receipt["stage"] == "not-dispatched":
            self._replay_no_dispatch(receipt)
            return
        if receipt["stage"] in {"terminal", "stopped"}:
            self._admit_terminal(row, receipt, deadline)
            return
        known = self._known_response(receipt)
        if known is None:
            if not any(item["operation"] == "create" and item["state"] in {"sending", "ambiguous", "observed"}
                       for item in receipt["requests"]):
                self._record_no_dispatch(receipt, "permission-ended")
            return
        response, is_new, entry = known
        try:
            status = self._observe_response(receipt, response, create=is_new, entry=entry)
        except _ProviderFailure as error:
            if error.code != "model-mismatch":
                return
            if error.definitive:
                self._capture(receipt, reason=error.code)
                self._admit_terminal(row, receipt, deadline)
                return
            # A known response can be cancelled even when the observed model is
            # unauthorized. Its content must never enter Fabric as a result.
            force_cancel = True
            status = response["status"]
        if status in _PENDING:
            try:
                peer = self._context.peer(self._clock)
                cancelled = force_cancel or not self._permitted(row["launch"], row["cutoff"], effect=False)
                if cancelled:
                    try:
                        self._authorize(row["launch"], "jai_cancel_job")
                    except CarrierError:
                        cancelled = False
                operation = "cancel" if cancelled else "retrieve"
                def permitted():
                    self._authorize(row["launch"], "jai_cancel_job" if cancelled else "jai_job_status")
                    return True
                response = self._network(peer, receipt, operation, response_id=response["id"],
                                         deadline=deadline, permitted=permitted)
                status = self._observe_response(receipt, response)
            except _ProviderFailure as error:
                if error.code == "model-mismatch" and error.definitive:
                    self._capture(receipt, reason=error.code)
                    self._admit_terminal(row, receipt, deadline)
                return
            except CarrierError:
                return
        if status in _TERMINAL:
            self._finish_response(row, receipt, response, deadline, recovery=True)

    def _drive(self, row, *, deadline, recovery_only, prepared=None, rpc=None):
        receipt = self._native_receipt(row)
        if receipt is None:
            receipt = {"scope_binding": row["handle"], "invocation": self._invocation,
                       "prompt_id": row["prompt_id"], **self._receipt_version(), "stage": "ready",
                       "requests": [], "response_ids": [], "usage_by_response": {}, "tool_calls": 0}
            native._save(self._receipt, receipt)
        if recovery_only:
            self._recover(row, receipt, deadline)
            return
        permitted = lambda: self._permitted(row["launch"], row["cutoff"]) and time.monotonic() < deadline
        input_value = self._prompt(prepared).decode("utf-8")
        previous_id = None
        try:
            while permitted():
                body = self._body(receipt, input_value, previous_id)
                count = self._network(rpc, receipt, "count", body=body, deadline=deadline, permitted=permitted)
                input_tokens = count.get("input_tokens")
                if count.get("object") != "response.input_tokens" or type(input_tokens) is not int or input_tokens < 0:
                    raise _ProviderFailure("input-count-unavailable", definitive=True)
                totals = self._totals(receipt) or {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}
                remaining = min(self._context.max_output_tokens - totals["output_tokens"],
                                self._max_tokens - totals["total_tokens"] - input_tokens)
                if input_tokens + totals["input_tokens"] > self._context.max_input_tokens or remaining < 16:
                    raise _ProviderFailure("token-limit", definitive=True)
                if not receipt["response_ids"]:
                    self._claim(row)
                receipt["stage"] = "sending"
                native._save(self._receipt, receipt)
                body.update(background=True, store=True, max_output_tokens=remaining)
                response = self._network(rpc, receipt, "create", body=body, deadline=deadline, permitted=permitted)
                status = self._observe_response(receipt, response, create=True, entry=receipt["requests"][-1])
                while status in _PENDING:
                    self._wait(deadline, permitted, self._context.retry_backoff_seconds)
                    response = self._network(rpc, receipt, "retrieve", response_id=response["id"], deadline=deadline, permitted=permitted)
                    status = self._observe_response(receipt, response)
                call = self._finish_response(row, receipt, response, deadline)
                if call is None:
                    return
                input_value = [self._broker(receipt, call, permitted)]
                previous_id = response["id"]
            raise _ProviderFailure("permission-ended", definitive=True)
        except _ProviderFailure as error:
            receipt["failure"] = error.code
            uncertain_create = (receipt["requests"] and receipt["requests"][-1]["operation"] == "create"
                                and not error.definitive and receipt["stage"] == "sending")
            if uncertain_create:
                receipt["stage"] = "ambiguous"
                native._save(self._receipt, receipt)
            elif not receipt["response_ids"]:
                reason = "permission-ended" if error.code in {"permission-ended", "deadline", "request-limit", "token-limit"} else "provider-unavailable"
                self._record_no_dispatch(receipt, reason)
            elif receipt.get("response_status") in _TERMINAL:
                self._capture(receipt, reason=error.code)
                self._admit_terminal(row, receipt, deadline)
            else:
                receipt["stage"] = "ambiguous"
                native._save(self._receipt, receipt)
                # Cancelling an exact known response cannot create inference. A
                # short independent cleanup horizon applies even after launch expiry.
                self._recover(row, receipt, time.monotonic() + 5, force_cancel=True)

    def requires_reconciliation(self, handle):
        """Fence unresolved effects while preserving the original durable job."""
        row = self._record(handle)
        if row is None:
            return False
        self._authorize(row["launch"], "jai_job_status")
        receipt = self._native_receipt(row)
        if receipt is None or receipt["stage"] == "not-dispatched":
            return False
        if receipt["stage"] in {"terminal", "stopped"}:
            return False  # Exact terminal receipts may be replayed under the original lease.
        try:
            with self._no_dispatch_lock():
                current = self._native_receipt(row)
                if current["stage"] in {"not-dispatched", "terminal", "stopped"}:
                    return False
                known = self._known_response(current)
                if known is None or current.get("failure") is not None:
                    return True
                response, is_new, _ = known
                ids = current["response_ids"]
                previous = (ids[-1] if ids else None) if is_new else (ids[-2] if len(ids) > 1 else None)
                return (response.get("model") != self._model["model"]
                        or ("previous_response_id" in response and response["previous_response_id"] != previous))
        except CarrierError as error:
            if error.code == "NATIVE_DRIVER_BUSY":
                return False
            raise

    @staticmethod
    def _failure(reason):
        if reason in {"rate-limited", "credit-exhausted", "deadline"}:
            return reason
        if reason in {"authentication", "model-or-response-unavailable", "provider-unavailable"}:
            return "unavailable"
        return "unknown"

    def _observation(self, row, *, report_unavailable=True):
        receipt = self._native_receipt(row)
        if receipt is None:
            return None
        if receipt["stage"] == "not-dispatched":
            if (report_unavailable and receipt["capture"]["reason"] == "provider-unavailable"
                    and self._no_dispatch_proof(row, receipt)):
                raise CarrierError(_PROVIDER_UNAVAILABLE)
            return None
        status = self._session.status(self._invocation)
        if status["state"] not in {"returned", "cancelled"}:
            if receipt["stage"] in {"terminal", "stopped"} or not receipt.get("requests"):
                return None
            evidence = _digest({"intent": row, "receipt": receipt, "outcome": "unresolved"})
            return validate("observation", {"schema_version": "jai-web-carrier-observation/1", "handle": row["handle"],
                        "launch_sha256": document_digest("launch", row["launch"]), "provenance": "provider-observed",
                        "sequence": receipt["scope_sequence"] * 2, "id": evidence, "outcome": "unresolved",
                        "failure": self._failure(receipt.get("failure")), "usage": self._totals(receipt),
                        "billed_micros": None, "evidence_sha256": evidence, "usage_final": False})
        _, physical = self._session._invocation(self._invocation)
        if (receipt["stage"] not in {"terminal", "stopped"}
                or status["handle"] != "openai-response:" + receipt["response_ids"][0]
                or physical["capture_blob_id"] != lc.blob(operator.canonical(receipt["capture"]))):
            raise CarrierError(_INTEGRITY)
        if status["state"] == "returned":
            if physical["raw_return_blob_id"] != receipt["raw_result_blob_id"]:
                raise CarrierError(_INTEGRITY)
            accepted = all(item["state"] == "returned" for item in status["members"])
            outcome, failure = ("completed", None) if accepted else ("failed", "unknown")
        elif receipt.get("failure") in {"permission-ended", "deadline", "provider-cancelled"}:
            outcome, failure = "cancelled", "deadline" if receipt.get("failure") == "deadline" else "cancelled"
        else:
            outcome, failure = "failed", self._failure(receipt.get("failure"))
        evidence = _digest({"intent": row, "receipt": receipt, "outcome": outcome})
        usage = self._totals(receipt)
        return validate("observation", {"schema_version": "jai-web-carrier-observation/1", "handle": row["handle"],
                    "launch_sha256": document_digest("launch", row["launch"]), "provenance": "provider-observed",
                    "sequence": receipt["scope_sequence"] * 2 + 1, "id": evidence, "outcome": outcome,
                    "failure": failure, "usage": usage, "billed_micros": None, "evidence_sha256": evidence,
                    "usage_final": usage is not None})
