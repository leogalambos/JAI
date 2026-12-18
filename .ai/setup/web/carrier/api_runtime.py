# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Shared bounded REST exchange and governed API invocation lifecycle."""

import asyncio
from contextlib import contextmanager
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re
import time
from uuid import uuid4

from jsonschema import Draft202012Validator

from authentication.secrets import Purpose, Secret
from .native_base import NativeCarrierBase, TOOLS, _digest, _INTEGRITY, _PROVIDER_UNAVAILABLE
from .native_base import lc, operator, native, LayeredSession
from .contracts import CarrierError, document_digest, native_model_snapshot, validate
from governed_native_provider import STRUCTURED_OUTPUT, selection_receipt_required, selection_receipt_length
from model_router import resolve_snapshot

_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}")
_MAX_RESPONSE_BYTES = 16 * 1024 * 1024
_ASCII_JSON_ESCAPE = re.compile(rb'\\+(?:u00([0-9a-fA-F]{2})|(["/\\]))')
_COUNTER_LIMIT = 9007199254740991


class ApiContext:
    """Validate owner-configured account, model selectors, limits and protected credential access."""

    def __post_init__(self):
        """Reject unsafe routing identifiers and unbounded or inconsistent policy."""
        if (not isinstance(self.workspace, Path) or not self.workspace.is_absolute()
                or not isinstance(self.project_id, str) or not _IDENTIFIER.fullmatch(self.project_id)
                or self.organization_id is not None and (not isinstance(self.organization_id, str)
                    or not _IDENTIFIER.fullmatch(self.organization_id))
                or not callable(getattr(self.secret_store, "get", None))):
            raise CarrierError(f"INVALID_{self.error_provider}_CONFIGURATION")
        workloads = {"light", "standard", "heavy", "research"}
        if isinstance(self.model, str):
            selections = dict.fromkeys(workloads, self.model)
        elif isinstance(self.model, tuple):
            try:
                selections = dict(self.model)
                if len(self.model) != len(selections):
                    raise ValueError("Duplicate workload")
            except (TypeError, ValueError):
                raise CarrierError(f"INVALID_{self.error_provider}_CONFIGURATION") from None
        else:
            raise CarrierError(f"INVALID_{self.error_provider}_CONFIGURATION")
        if set(selections) != workloads or any(not isinstance(model, str) or not _IDENTIFIER.fullmatch(model)
                                               or model == "inherit" for model in selections.values()):
            raise CarrierError(f"INVALID_{self.error_provider}_CONFIGURATION")
        object.__setattr__(self, "model", tuple(sorted(selections.items())))
        for value, minimum, maximum in ((self.max_requests, 3, 1000), (self.max_tool_calls, 0, 100),
                                        (self.max_input_tokens, 1, 10**8), (self.max_output_tokens, 16, 10**8),
                                        (self.max_rate_retries, 0, 10), (self.retry_backoff_seconds, 1, 60)):
            if type(value) is not int or not minimum <= value <= maximum:
                raise CarrierError(f"INVALID_{self.error_provider}_LIMITS")

    def model_for(self, workload):
        """Resolve one exact authorized workload selector from immutable configuration."""
        return dict(self.model)[workload]

    def secret(self, now):
        """Resolve a currently valid API credential or raise a redacted failure."""
        try:
            value = self.secret_store.get(Purpose.PROVIDER_API)
            if (type(value) is Secret and type(value.expires_at) is int and value.expires_at > now
                    and isinstance(value.value, str) and re.fullmatch(r"[!-~]{1,512}", value.value)):
                return value
        except Exception:
            pass
        raise CarrierError(f"{self.error_provider}_CREDENTIAL_UNAVAILABLE")


class _ProviderFailure(Exception):
    def __init__(self, code, *, definitive=False, http_status=None, request_id=None, retryable=False, retry_after=0):
        self.code = code
        self.definitive = definitive
        self.http_status = http_status
        self.request_id = request_id
        self.retryable = retryable
        self.retry_after = retry_after
        super().__init__(code)


class ApiPeer:
    """Bound HTTPS exchanges without redirects, ambient configuration or implicit retries."""

    def __init__(self, context, clock):
        """Bind the immutable provider context and trusted UTC clock."""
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
        method, url, headers = self._request_parameters(operation, response_id, correlation, secret.value)

        async def exchange():
            import httpx2
            async with httpx2.AsyncClient(trust_env=False, follow_redirects=False, timeout=timeout) as client:
                options = {"json": body} if body is not None else {}
                async with client.stream(method, url, headers=headers, **options) as reply:
                    request_id = reply.headers.get(self.request_id_header)
                    if (not isinstance(request_id, str) or not _IDENTIFIER.fullmatch(request_id)
                            or secret.value in request_id):
                        request_id = None
                    raw = bytearray()
                    async for chunk in reply.aiter_bytes():
                        raw.extend(chunk)
                        if len(raw) > _MAX_RESPONSE_BYTES:
                            raise _ProviderFailure("response-too-large", request_id=request_id)
                    return reply.status_code, request_id, bytes(raw), reply.headers

        async def bounded():
            return await asyncio.wait_for(exchange(), timeout=timeout)

        try:
            status, request_id, raw, response_headers = asyncio.run(bounded())
        except _ProviderFailure:
            raise
        except Exception:
            # Exception strings and HTTP error bodies can contain credentials or
            # provider echoes. Preserve only redacted codes, never diagnostics.
            raise _ProviderFailure("transport") from None
        # Check both literal and JSON-escaped ASCII credentials before retaining
        # raw bytes, including escapes inside the structured JSON response text.
        # Every admitted credential is printable ASCII.
        unescaped = _ASCII_JSON_ESCAPE.sub(
            lambda match: bytes([int(match[1], 16)]) if match[1] else match[2], raw)
        if secret.value.encode() in raw or secret.value.encode() in unescaped:
            raise _ProviderFailure("credential-echo", request_id=request_id)
        if 200 <= status < 300:
            return raw, request_id
        raise self._classify(status, request_id, raw, response_headers)


class ApiCarrierBase(NativeCarrierBase):
    """Shared exact-invocation API lifecycle over native Fabric and durable leases.

    Concrete adapters define HTTP semantics, response identity and status,
    structured request and continuation formats, and observed usage mapping.
    """

    kind = "api"
    tools = TOOLS
    prompt_key = "prompt"

    def __init__(self, **options):
        """Enroll the existing exact job lease and confirm the registry model matches configuration."""
        super().__init__(**options)
        if self._model["model"] != self._context.model_for(self._model["workload"]):
            raise CarrierError("UNSUPPORTED_MODEL")
        self._prepared_cache = None
        self._schema_cache = None
        self._capabilities_cache = None

    def capabilities(self):
        """Declare the same explicit model across entitled registry workloads."""
        if self._capabilities_cache is not None:
            return deepcopy(self._capabilities_cache)
        capabilities = super().capabilities()
        models = [native_model_snapshot(self._registry, self.provider, workload, resolve_snapshot=resolve_snapshot)
                  for workload in sorted(self._registry["providers"][self.provider]["classes"])
                  if resolve_snapshot(self._registry, self.provider, workload)[0] == self._context.model_for(workload)]
        if self._model not in models:
            raise CarrierError("UNSUPPORTED_MODEL")
        self._capabilities_cache = validate("capabilities", capabilities | {"kind": "api", "models": models})
        return deepcopy(self._capabilities_cache)

    def allowance_sha256(self):
        """Bind the complete operational policy to this invocation's launch allowance."""
        context = self._context
        return _digest({"local": super().allowance_sha256(), "endpoint": self.endpoint, "project": self._project_pin(),
                        "models": dict(context.model), "max_requests": context.max_requests,
                        "max_tool_calls": context.max_tool_calls, "max_input_tokens": context.max_input_tokens,
                        "max_output_tokens": context.max_output_tokens, "max_rate_retries": context.max_rate_retries,
                        "retry_backoff_seconds": context.retry_backoff_seconds})

    def _project_pin(self):
        return _digest({"project": self._context.project_id, "organization": self._context.organization_id})

    def _binding_pin(self, *, legacy=False):
        return _digest({"protocol": self.protocol, "allowance": self.allowance_sha256(),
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
        if self._schema_cache is None:
            self._schema_cache = sha256(lc.canonical(self._prepared()["worker_content_schema"])).hexdigest()
        return self._schema_cache

    def _receipt_version(self):
        return {"protocol": self.protocol, "transport": self.carrier_id}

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
                or any(not isinstance(item, str) or not self.response_id_pattern.fullmatch(item) for item in identities)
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
        capture = {"transport": self.carrier_id, "first_response_id": first_response_id, "requested_model": self._model["model"],
                   "project_sha256": self._project_pin(), "structured_output": STRUCTURED_OUTPUT,
                   "structured_projection": prepared["model_view"]["return"]["worker_projection"],
                   "output_schema_sha256": self._schema_pin()}
        if self._initial["phase"] == "selection" and selection_receipt_required(prepared["output_schema"]):
            capture["role_selection"] = "catalogue-read/2"
        return capture

    def admission_claim(self, physical, handle):
        """Confirm the exact pre-request claim before a physical provider binding.

        Args:
            physical: Verified native invocation state for this carrier's assignment.
            handle: Exact enrolled service launch handle.
        Returns:
            Whether the original scoped exposure is still the recorded claim.
        """
        if (physical.get("invocation_id") != self._invocation or physical.get("provider") != self.provider
                or physical["state"] != "uncertain" or physical.get("handle") is not None
                or "started_at_ms" in physical):
            return False
        capture = lc.loads(self._session.store._blob(physical["capture_blob_id"]))
        return capture == {"state": "uncertain", "transport": self.carrier_id, "scope_binding": handle,
                           "phase": "authorized-dispatch-exposure"}

    def _claimed(self, handle):
        return self.admission_claim(self._session._invocation(self._invocation)[1], handle)

    def _claim(self, row):
        if not self._claimed(row["handle"]):
            self._session.stop(self._invocation, {"state": "uncertain", "transport": self.carrier_id,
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
        handle = self.handle_prefix + receipt["response_ids"][0]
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
        payload_sha256 = None
        if body is not None:
            try:
                payload_sha256 = sha256(native._encode(body)).hexdigest()
            except (ValueError, TypeError, RecursionError, OverflowError):
                # The outgoing bytes cannot be constructed, so this exchange
                # cannot have occurred. Earlier observed effects remain bound.
                raise _ProviderFailure("malformed-request", definitive=True) from None
        retry = False
        while True:
            ceiling = self._context.max_requests - (operation != "cancel" and bool(self.pending_states))
            if len(receipt["requests"]) >= ceiling:
                raise _ProviderFailure("request-limit", definitive=True)
            if not permitted() or time.monotonic() >= deadline:
                raise _ProviderFailure("permission-ended", definitive=True)
            entry = {"operation": operation, "correlation": str(uuid4()), "state": "sending", "retry": retry}
            if response_id is not None:
                entry["response_id"] = response_id
            if payload_sha256 is not None:
                entry["payload_sha256"] = payload_sha256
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
                    self._wait(deadline, permitted, max(error.retry_after, self._context.retry_backoff_seconds * (retries + 1)))
                    continue
                raise
            # Store the original successful observation before parsing provider fields.
            entry.update(state="observed", request_id=request_id, observation_blob_id=self._session.store.put_blob(raw))
            native._save(self._receipt, receipt)
            try:
                value = native._decode(raw)
                if type(value) is not dict:
                    raise ValueError("Invalid response object")
            except (ValueError, TypeError, RecursionError, OverflowError):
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
        identifier, status = response.get("id"), self._response_status(response)
        if (not isinstance(identifier, str) or not self.response_id_pattern.fullmatch(identifier)
                or status is None):
            raise _ProviderFailure("malformed-response")
        ids = receipt["response_ids"]
        previous = (ids[-1] if ids else None) if create else (ids[-2] if len(ids) > 1 else None)
        if not self._lineage_matches(response, previous):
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
        if status in self.terminal_states:
            usage = self._usage(response)
            if identifier not in receipt["usage_by_response"] or receipt["usage_by_response"][identifier] != usage:
                receipt["usage_by_response"][identifier] = usage
                changed = True
        if changed:
            native._save(self._receipt, receipt)
        self._bind_start(receipt)
        if response.get("model") != self._model["model"]:
            raise _ProviderFailure("model-mismatch", definitive=status in self.terminal_states)
        return status

    def _totals(self, receipt):
        usages = list(receipt.get("usage_by_response", {}).values())
        if not usages or any(value is None for value in usages):
            return None
        result = {key: sum(value[key] for value in usages) for key in ("input_tokens", "output_tokens", "total_tokens")}
        for key in self.usage_categories:
            if all(key in value for value in usages):
                result[key] = sum(value[key] for value in usages)
        if any(value > _COUNTER_LIMIT for value in result.values()):
            return None
        result["request"] = len(receipt["requests"])
        return result

    def _within_limits(self, receipt):
        totals = self._totals(receipt)
        return (totals is not None and totals["input_tokens"] <= self._context.max_input_tokens
                and totals["output_tokens"] <= self._context.max_output_tokens and totals["total_tokens"] <= self._max_tokens)

    def _broker(self, receipt, call, permitted):
        from governed_structured_output import HOST_SELECTION_PROJECTIONS
        if receipt["tool_calls"] >= self._context.max_tool_calls or not permitted():
            raise _ProviderFailure("tool-limit", definitive=True)
        receipt["tool_calls"] += 1
        native._save(self._receipt, receipt)
        prepared = self._prepared()
        selection = self._initial["phase"] == "selection"
        host_receipt = selection and prepared["model_view"]["return"]["worker_projection"] in HOST_SELECTION_PROJECTIONS
        tool = native._tool(scoped=True, selection=selection, host_selection_receipt=host_receipt)
        try:
            if call.get("name") != native.TOOL:
                raise ValueError("Unknown tool")
            arguments = call["arguments"]
            if not Draft202012Validator(tool["inputSchema"]).is_valid(arguments):
                raise ValueError("Unlisted broker request")
            member = prepared["members"][0]["member_key"]
            reply = native._response(self._session, self._invocation, member,
                                     {"tool": native.TOOL, "arguments": arguments})
            if "selection_preparation" in reply:
                receipt["selection_preparation"] = reply["selection_preparation"]
                native._save(self._receipt, receipt)
            items = native._relay_items(reply, arguments["request"],
                                        selection_length=(None if host_receipt else
                                                          selection_receipt_length(prepared["output_schema"]) or 64))
            output = json.dumps([item["text"] for item in items], ensure_ascii=False)
        except (ValueError, KeyError, TypeError, AttributeError, lc.ERROR):
            output = "P_SCOPE: Request denied by the exact read-only member grant."
        return output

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

    def _admit_unbound_terminal(self, row, receipt):
        """Close only an exactly observed terminal response after physical expiry."""
        if not self._claimed(row["handle"]) or len(receipt["response_ids"]) != 1:
            return
        known = self._known_response(receipt)
        if known is None:
            return
        response, is_new, entry = known
        if (is_new or response["id"] != receipt["response_ids"][0]
                or not self._lineage_matches(response, None) or self._response_status(response) not in self.terminal_states):
            return
        proof = {"scope_binding": row["handle"], "observation_blob_id": entry["observation_blob_id"],
                 "response_id": response["id"]}
        reason = receipt.get("failure", "deadline") if receipt["stage"] == "stopped" else "deadline"
        capture = {**receipt["capture"], "state": "terminated-before-bind", "reason": reason,
                   "late_api_terminal": proof}
        if receipt["stage"] != "stopped" or receipt["capture"] != capture:
            receipt.update(stage="stopped", failure=reason, capture=capture)
            native._save(self._receipt, receipt)
        # Without an eligible physical start only the terminal fact can be admitted.
        self._session.stop(self._invocation, capture)

    def _admit_terminal(self, row, receipt, deadline):
        status = self._session.status(self._invocation)
        if status["state"] in {"returned", "cancelled"}:
            return
        if not self._bind_start(receipt):
            self._admit_unbound_terminal(row, receipt)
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
                    if (not isinstance(value, dict) or self._response_status(value) is None
                            or not isinstance(value.get("id"), str) or not self.response_id_pattern.fullmatch(value["id"])):
                        raise ValueError("Invalid response identity")
                except (ValueError, KeyError, TypeError, RecursionError, OverflowError):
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
        status = self._response_status(response)
        if status != "completed":
            self._capture(receipt, reason="provider-" + status)
        elif not self._within_limits(receipt):
            self._capture(receipt, reason="usage-limit-or-unavailable")
        else:
            try:
                kind, value = self._format(response)
                raw = value.encode("utf-8") if kind == "content" else None
            except _ProviderFailure as error:
                self._capture(receipt, reason=error.code)
            except (ValueError, TypeError, RecursionError, OverflowError):
                self._capture(receipt, reason="malformed-response")
            else:
                if kind == "tool":
                    if not recovery:
                        return value
                    self._capture(receipt, reason="interrupted-tool-continuation")
                else:
                    self._capture(receipt, raw=raw)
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
            status = self._response_status(response)
        if status in self.pending_states:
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
        if status in self.terminal_states:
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
        input_value = self._initial_input(self._prompt(prepared).decode("utf-8"))
        previous_id = None
        try:
            while permitted():
                body = self._body(receipt, input_value, previous_id)
                count = self._network(rpc, receipt, "count", body=body, deadline=deadline, permitted=permitted)
                input_tokens = self._input_count(count)
                if type(input_tokens) is not int or input_tokens < 0:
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
                body = self._create_body(body, remaining)
                response = self._network(rpc, receipt, "create", body=body, deadline=deadline, permitted=permitted)
                status = self._observe_response(receipt, response, create=True, entry=receipt["requests"][-1])
                while status in self.pending_states:
                    self._wait(deadline, permitted, self._context.retry_backoff_seconds)
                    response = self._network(rpc, receipt, "retrieve", response_id=response["id"], deadline=deadline, permitted=permitted)
                    status = self._observe_response(receipt, response)
                call = self._finish_response(row, receipt, response, deadline)
                if call is None:
                    return
                input_value = self._continuation(input_value, response, call, self._broker(receipt, call, permitted))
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
            elif receipt.get("response_status") in self.terminal_states:
                self._capture(receipt, reason=error.code)
                self._admit_terminal(row, receipt, deadline)
            else:
                receipt["stage"] = "ambiguous"
                native._save(self._receipt, receipt)
                # Cancelling an exact known response cannot create inference. A
                # short independent cleanup horizon applies even after launch expiry.
                self._recover(row, receipt, time.monotonic() + 5, force_cancel=True)

    def _terminal_requires_reconciliation(self, row):
        status = self._session.status(self._invocation)
        if status["handle"] is not None:
            return False
        if status["state"] == "cancelled":
            # The exact late-terminal cancellation has no native start handle.
            # Verify its durable capture before treating that job as settled.
            observation = self._observation(row)
            return observation is None or observation["outcome"] not in {"cancelled", "failed"}
        return True

    def requires_reconciliation(self, handle):
        """Fence unresolved effects for the exact handle while retaining its durable job."""
        row = self._record(handle)
        if row is None:
            return False
        self._authorize(row["launch"], "jai_job_status")
        receipt = self._native_receipt(row)
        if receipt is None or receipt["stage"] == "not-dispatched":
            return False
        if receipt["stage"] in {"terminal", "stopped"}:
            return self._terminal_requires_reconciliation(row)
        try:
            with self._no_dispatch_lock():
                current = self._native_receipt(row)
                if current["stage"] == "not-dispatched":
                    return False
                if current["stage"] in {"terminal", "stopped"}:
                    return self._terminal_requires_reconciliation(row)
                known = self._known_response(current)
                if known is None or current.get("failure") is not None:
                    return True
                response, is_new, _ = known
                ids = current["response_ids"]
                previous = (ids[-1] if ids else None) if is_new else (ids[-2] if len(ids) > 1 else None)
                return (response.get("model") != self._model["model"]
                        or not self._lineage_matches(response, previous))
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
            if (not receipt.get("requests") or
                    receipt["stage"] in {"terminal", "stopped"} and status["handle"] is not None):
                return None
            evidence = _digest({"intent": row, "receipt": receipt, "outcome": "unresolved"})
            return validate("observation", {"schema_version": "jai-web-carrier-observation/1", "handle": row["handle"],
                        "launch_sha256": document_digest("launch", row["launch"]), "provenance": "provider-observed",
                        "sequence": receipt["scope_sequence"] * 2, "id": evidence, "outcome": "unresolved",
                        "failure": self._failure(receipt.get("failure")), "usage": self._totals(receipt),
                        "billed_micros": None, "evidence_sha256": evidence, "usage_final": False})
        _, physical = self._session._invocation(self._invocation)
        if receipt["stage"] not in {"terminal", "stopped"}:
            raise CarrierError(_INTEGRITY)
        late_terminal = receipt["stage"] == "stopped" and receipt["capture"].get("state") == "terminated-before-bind"
        exact_binding = (status["state"] == "cancelled" and status["handle"] is None and "started_at_ms" not in physical
                         if late_terminal else status["handle"] == self.handle_prefix + receipt["response_ids"][0])
        if (not exact_binding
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
