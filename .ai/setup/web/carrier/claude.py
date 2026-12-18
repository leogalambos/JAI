# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Durable, scoped Claude Code CLI execution behind the common native job lease."""

from contextlib import contextmanager
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from subprocess import TimeoutExpired
import time
from uuid import UUID

from .native_base import NativeCarrierBase, TOOLS, _digest, _INTEGRITY, _PROVIDER_UNAVAILABLE
from .contracts import CarrierError, document_digest, native_model_snapshot, validate
from .native_base import lc, operator, native, LayeredSession
from governed_claude_transport import (ClaudeLaunchContext, parse_subscription_result, subscription_schema,
                                       _BROKER_MAX_CALLS)
from governed_native_provider import STRUCTURED_OUTPUT
from governed_structured_output import CLAUDE_STRICT
from model_router import resolve_snapshot


CARRIER = "claude-code-cli"


def _usage(observed):
    """Project Anthropic's observed token counters, including separate cache inputs."""
    value = observed.get("usage")
    if not isinstance(value, dict):
        return None
    keys = {"input_tokens": "input_tokens", "output_tokens": "output_tokens",
            "cache_read_input_tokens": "cached_input_tokens",
            "cache_creation_input_tokens": "cache_write_tokens"}
    counts = {key: value[source] for source, key in keys.items() if source in value}
    if ({"input_tokens", "output_tokens"} - counts.keys()
            or any(type(amount) is not int or not 0 <= amount <= 9007199254740991 for amount in counts.values())):
        return None
    total = sum(counts.values())
    if total > 9007199254740991:
        return None
    return {**counts, "total_tokens": total}


class ClaudeCarrier(NativeCarrierBase):
    """Drive one Claude CLI process; recover only persisted original observations.

    CLI termination and a missing result cannot establish remote non-dispatch.
    The durable native dispatch claim precedes process creation. No recovery
    path launches another process or resumes a provider session.
    """

    provider = "claude"
    carrier_id = CARRIER
    tools = TOOLS
    context_type = ClaudeLaunchContext
    prompt_key = "prompt"

    def __init__(self, **options):
        """Enroll the exact worker and keep the writable credential mount off the journal."""
        super().__init__(**options)
        self._prepared_cache = None
        self._terminal_cache = None
        self._schema_cache = None
        self._capabilities_cache = None
        home = self._context.home
        protected = (self._session.store.path.parent, self._session.locator.parent, self._directory)
        if (not isinstance(home, Path) or any(home.is_relative_to(path) or path.is_relative_to(home)
                                              for path in protected)):
            raise CarrierError("INVALID_NATIVE_WORKSPACE")

    def capabilities(self):
        """Declare exact configured models across the immutable workload registry."""
        if self._capabilities_cache is not None:
            return deepcopy(self._capabilities_cache)
        capabilities = super().capabilities()
        models = []
        for workload in sorted(self._registry["providers"][self.provider]["classes"]):
            selector, _ = resolve_snapshot(self._registry, self.provider, workload)
            if selector.startswith("claude-"):
                models.append(native_model_snapshot(self._registry, self.provider, workload,
                                                    resolve_snapshot=resolve_snapshot))
        if self._model not in models:
            raise CarrierError("UNSUPPORTED_MODEL")
        self._capabilities_cache = validate("capabilities", capabilities | {"models": models})
        return deepcopy(self._capabilities_cache)

    def _prepared(self):
        # The trusted service owns the exact context. The foreground Claude
        # interface may intentionally withhold arguments until qualification.
        if self._prepared_cache is None:
            self._prepared_cache = LayeredSession.prepare(self._session, self._invocation)
        return self._prepared_cache

    def _schema_pin(self):
        if self._schema_cache is None:
            self._schema_cache = sha256(lc.canonical(subscription_schema(self._prepared()))).hexdigest()
        return self._schema_cache

    def _authorized_arguments(self, prepared):
        arguments = prepared["invocation"]["arguments"]
        return (self._model["model"].startswith("claude-")
                and arguments.get("model") == self._model["model"]
                and arguments.get("effort") == self._initial["model_controls"]["model"].get("reasoning_effort")
                and "worker_content_schema" in prepared)

    def _binding_pin(self, *, legacy=False):
        context = self._context
        return _digest({
            "binary": str(context.binary), "binary_sha256": context.binary_sha256,
            "backend": str(context.backend), "backend_sha256": context.backend_sha256,
            "protocol": context.interface_version, "account_sha256": context.account_sha256,
            "home": str(context.home), "workspace": str(context.workspace),
            "qualification": self._qualification.approval_ref if self._qualification else None,
            "lease_token_sha256": sha256(self._lease_token.encode()).hexdigest(),
        })

    def _receipt_version(self):
        return {"cli_version": self._context.interface_version, "transport": CARRIER}

    @contextmanager
    def _launch_peer(self, deadline):
        try:
            identity = self._context.verify(deadline)
        except (ValueError, OSError, TimeoutExpired):
            raise CarrierError(_PROVIDER_UNAVAILABLE) from None
        yield identity

    def _native_receipt(self, row):
        receipt = self._read(self._receipt)
        if receipt is None:
            return None
        if (receipt.get("scope_binding") != row["handle"] or receipt.get("invocation") != self._invocation
                or receipt.get("prompt_id") != row["prompt_id"]
                or receipt.get("scope_digest") != native._scope_digest(receipt)
                or type(receipt.get("scope_sequence")) is not int or receipt["scope_sequence"] < 1
                or any(receipt.get(key) != value for key, value in self._receipt_version().items())
                or receipt.get("stage") not in {"sending", "bound", "ambiguous", "not-dispatched", "terminal", "stopped"}):
            raise CarrierError(_INTEGRITY)
        stage = receipt["stage"]
        if stage == "not-dispatched":
            if receipt.get("capture") not in ({"state": "not-dispatched", "reason": reason} for reason in
                                              ("permission-ended", "deadline", "provider-unavailable")):
                raise CarrierError(_INTEGRITY)
        elif stage in {"bound", "terminal", "stopped"} or "start" in receipt:
            start = receipt.get("start")
            self._validate_start(start, receipt.get("native_handle"))
            if stage in {"terminal", "stopped"}:
                capture = receipt.get("capture")
                if (not isinstance(capture, dict) or any(capture.get(key) != value for key, value in start.items())
                        or capture.get("provider_result_blob_id") != receipt.get("provider_result_blob_id")
                        or type(receipt.get("exit_code")) is not int
                        or type(capture.get("tool_calls")) is not int or not 0 <= capture["tool_calls"] <= _BROKER_MAX_CALLS):
                    raise CarrierError(_INTEGRITY)
                self._terminal_data(receipt)
        return receipt

    def _validate_start(self, start, handle):
        schema_pin = self._schema_pin()
        session_id = start.get("requested_session_id") if isinstance(start, dict) else None
        try:
            valid_session = isinstance(session_id, str) and str(UUID(session_id)) == session_id and UUID(session_id).version == 4
        except ValueError:
            valid_session = False
        if (not valid_session or type(start.get("pid")) is not int or start["pid"] <= 0
                or start.get("transport") != "claude-print"
                or start.get("version") != self._context.interface_version
                or start.get("interface") != "claude -p --json-schema" or start.get("auth_method") != "claude.ai"
                or not isinstance(start.get("organization_id"), str) or not start["organization_id"]
                or start.get("binary_sha256") != self._context.binary_sha256
                or start.get("backend_sha256") != self._context.backend_sha256
                or start.get("binary") != str(self._context.binary) or start.get("backend") != str(self._context.backend)
                or start.get("schema_sha256") != schema_pin or start.get("output_schema_sha256") != schema_pin
                or start.get("structured_output") != STRUCTURED_OUTPUT
                or start.get("structured_projection") != self._prepared()["model_view"]["return"].get("worker_projection", CLAUDE_STRICT)
                or start.get("requested_model") != self._model["model"]
                or start.get("account_sha256") != self._context.account_sha256
                or handle != "claude-print:" + session_id):
            raise CarrierError(_INTEGRITY)

    def _terminal_data(self, receipt):
        blob = receipt["provider_result_blob_id"]
        if self._terminal_cache is None or self._terminal_cache[0] != blob:
            observed = parse_subscription_result(self._session.store._blob(blob))
            raw = json.dumps(observed.get("structured_output"), ensure_ascii=True,
                             allow_nan=False, separators=(",", ":")).encode()
            self._terminal_cache = (blob, observed, raw, _usage(observed))
        _, observed, raw, usage = self._terminal_cache
        capture = receipt["capture"]
        if (observed["session_id"] != receipt["start"]["requested_session_id"]
                or any(capture.get(key) != observed.get(key) for key in ("session_id", "subtype", "is_error"))
                or capture.get("exit_code") != receipt["exit_code"] or receipt.get("usage") != usage):
            raise CarrierError(_INTEGRITY)
        return observed, raw

    def admission_claim(self, physical, handle):
        """Check the exact managed claim before starting the locally fenced process.

        Args:
            physical: Current verified physical invocation state supplied by the coordinator.
            handle: Exact stable handle of the originally authorized scoped launch.
        Returns:
            True only for the existing pre-process claim of this exact managed invocation.
        """
        if (physical.get("invocation_id") != self._invocation or physical.get("provider") != self.provider
                or physical["state"] != "uncertain" or physical.get("handle") is not None
                or "started_at_ms" in physical):
            return False
        capture = lc.loads(self._session.store._blob(physical["capture_blob_id"]))
        return (capture.get("phase") == "authorized-dispatch-exposure"
                and capture.get("transport") == "claude-print" and capture.get("scope_binding") == handle)

    def _claimed(self, handle):
        _, physical = self._session._invocation(self._invocation)
        return self.admission_claim(physical, handle)

    def _no_dispatch_proof(self, row, receipt):
        if self._claimed(row["handle"]):
            return None
        return super()._no_dispatch_proof(row, receipt)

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

    def _mark_ambiguous(self, receipt, *, raw=None, returncode=None, diagnostic=None, tool_calls=None,
                        stdout_truncated=False, stderr_truncated=False, fenced=None):
        if receipt["stage"] != "ambiguous" or raw is not None:
            receipt["stage"] = "ambiguous"
            if raw is not None:
                receipt["provider_result_blob_id"] = self._session.store.put_blob(raw)
                receipt["exit_code"] = returncode
                receipt["tool_calls"] = tool_calls
                receipt["stdout_truncated"] = stdout_truncated
                receipt["stderr_truncated"] = stderr_truncated
                if fenced is not None:
                    receipt["fenced"] = fenced
                if diagnostic:
                    receipt["diagnostic_blob_id"] = self._session.store.put_blob(diagnostic)
            native._save(self._receipt, receipt)
        status = self._session.status(self._invocation)
        if status["state"] == "running":
            if "start" not in receipt or status["handle"] != receipt["native_handle"]:
                raise CarrierError(_INTEGRITY)
            observation = {key: receipt[key] for key in ("provider_result_blob_id", "diagnostic_blob_id", "exit_code",
                                                        "tool_calls", "stdout_truncated", "stderr_truncated", "fenced") if key in receipt}
            self._session.stop(self._invocation, {**receipt["start"], **observation, "state": "uncertain"})

    def _drive(self, row, *, deadline, recovery_only, prepared=None, rpc=None):
        launch, cutoff = row["launch"], row["cutoff"]
        permitted = lambda: self._permitted(launch, cutoff) and time.monotonic() < deadline
        receipt = self._native_receipt(row)
        if recovery_only:
            if receipt is None:
                # An intent alone never gets as far as the provider. A missing
                # receipt cannot be retried, since it is part of the durable fence.
                if self._session.status(self._invocation)["state"] == "prepared":
                    local = {"scope_binding": row["handle"], "invocation": self._invocation,
                             "prompt_id": row["prompt_id"], **self._receipt_version()}
                    self._record_no_dispatch(local, "permission-ended")
                return
            if receipt["stage"] == "not-dispatched":
                self._replay_no_dispatch(receipt)
            elif receipt["stage"] in {"terminal", "stopped"}:
                self._admit_terminal(row, receipt, deadline)
            elif receipt["stage"] == "sending" and self._session.status(self._invocation)["state"] == "prepared":
                self._record_no_dispatch(receipt, "permission-ended")
            elif receipt["stage"] in {"sending", "bound", "ambiguous"}:
                self._mark_ambiguous(receipt)
            return

        schema_pin = self._schema_pin()
        receipt = {"scope_binding": row["handle"], "invocation": self._invocation,
                   "prompt_id": row["prompt_id"], **self._receipt_version(), "stage": "sending"}
        native._save(self._receipt, receipt)
        if not permitted():
            self._record_no_dispatch(receipt, "permission-ended")
            return
        self._session.claim_claude_dispatch(self._invocation, "print", scope_binding=row["handle"])

        def started(capture):
            if any(capture.get(key) != value for key, value in rpc.items()):
                raise CarrierError(_INTEGRITY)
            start = {**capture, "binary": str(self._context.binary), "backend": str(self._context.backend),
                     "structured_output": STRUCTURED_OUTPUT,
                     "structured_projection": prepared["model_view"]["return"].get("worker_projection", CLAUDE_STRICT),
                     "output_schema_sha256": schema_pin}
            if self._initial["phase"] == "selection":
                from governed_native_provider import selection_receipt_required
                if selection_receipt_required(prepared["output_schema"]):
                    start["role_selection"] = "catalogue-read/2"
            handle = "claude-print:" + str(start.get("requested_session_id"))
            self._validate_start(start, handle)
            receipt.update(stage="bound", start=start, native_handle=handle)
            native._save(self._receipt, receipt)
            LayeredSession.start(self._session, self._invocation, self.provider, receipt["native_handle"], start)
            status = self._session.status(self._invocation)
            if status["state"] != "running" or status["handle"] != receipt["native_handle"]:
                raise CarrierError(_INTEGRITY)

        result = self._context.execute(prepared, self._session, deadline=deadline, permitted=permitted,
                                       on_started=started, identity=rpc)
        if result.state == "not-dispatched" and "start" not in receipt:
            self._record_no_dispatch(receipt, "provider-unavailable" if permitted() else "permission-ended")
            return
        if result.state != "terminal" or "start" not in receipt:
            self._mark_ambiguous(receipt, raw=result.raw, returncode=result.returncode, diagnostic=result.stderr, tool_calls=result.tool_calls,
                                 stdout_truncated=result.stdout_truncated, stderr_truncated=result.stderr_truncated, fenced=result.fenced)
            return
        try:
            observed = parse_subscription_result(result.raw)
        except (ValueError, UnicodeError):
            self._mark_ambiguous(receipt, raw=result.raw, returncode=result.returncode, diagnostic=result.stderr, tool_calls=result.tool_calls,
                                 stdout_truncated=result.stdout_truncated, stderr_truncated=result.stderr_truncated, fenced=result.fenced)
            return
        if (observed.get("session_id") != receipt["start"]["requested_session_id"]
                or type(observed.get("is_error")) is not bool or not isinstance(observed.get("subtype"), str)
                or type(result.tool_calls) is not int or not 0 <= result.tool_calls <= _BROKER_MAX_CALLS
                or result.stdout_truncated or result.stderr_truncated):
            self._mark_ambiguous(receipt, raw=result.raw, returncode=result.returncode, diagnostic=result.stderr, tool_calls=result.tool_calls,
                                 stdout_truncated=result.stdout_truncated, stderr_truncated=result.stderr_truncated, fenced=result.fenced)
            return
        blob = self._session.store.put_blob(result.raw)
        capture = {**receipt["start"], "session_id": observed["session_id"], "exit_code": result.returncode,
                   "provider_result_blob_id": blob, "subtype": observed["subtype"],
                   "is_error": observed["is_error"], "tool_calls": result.tool_calls}
        if result.stderr:
            capture["diagnostic_blob_id"] = self._session.store.put_blob(result.stderr)
        if result.selection_preparation is not None:
            capture["selection_preparation"] = result.selection_preparation
        receipt.update(stage="terminal", provider_result_blob_id=blob, exit_code=result.returncode, capture=capture,
                       usage=_usage(observed))
        if result.fenced is not None:
            receipt["fenced"] = result.fenced
        native._save(self._receipt, receipt)
        self._admit_terminal(row, receipt, deadline)

    def _admit_terminal(self, row, receipt, deadline):
        status = self._session.status(self._invocation)
        if status["state"] in {"returned", "cancelled"}:
            return  # The exact stored capture will be verified by the observation reader.
        if status["state"] not in {"running", "uncertain"} or status["handle"] != receipt["native_handle"]:
            raise CarrierError(_INTEGRITY)
        capture = receipt["capture"]
        observed, raw = self._terminal_data(receipt)
        reason = receipt.get("fenced")
        if reason is None:
            if receipt["exit_code"] != 0 or observed["is_error"] or observed["subtype"] != "success":
                reason = "provider-failed"
            elif ("modelUsage" in observed and
                  (not isinstance(observed["modelUsage"], dict) or set(observed["modelUsage"]) != {self._model["model"]})):
                reason = "model-mismatch"
            elif receipt["usage"] is None:
                reason = "usage-unavailable"
            elif receipt["usage"]["total_tokens"] > self._max_tokens:
                reason = "token-limit"
            elif self._clock() >= row["cutoff"] or time.monotonic() >= deadline:
                reason = "deadline"
            else:
                with self._admission(row["launch"], row["cutoff"]) as granted:
                    if granted and time.monotonic() < deadline:
                        # Preserve the original envelope separately. A malformed
                        # semantic object reaches the existing exact validator and
                        # is rejected, including a missing structured_output.
                        self._session.complete(self._invocation, raw, capture)
                        return
                    reason = "permission-ended"
        if receipt["stage"] != "stopped":
            receipt.update(stage="stopped", fenced=reason,
                           capture={**capture, "state": "terminated", "output_observed": "structured_output" in observed})
            native._save(self._receipt, receipt)
        self._session.stop(self._invocation, receipt["capture"])

    def requires_reconciliation(self, handle):
        """Report a durable host ambiguity without attributing provider termination.

        Args:
            handle: Stable scoped handle of the original launch.
        Returns:
            True for an ambiguous invocation requiring local lease fencing.
        """
        row = self._record(handle)
        if row is None:
            return False
        self._authorize(row["launch"], "jai_job_status")
        receipt = self._native_receipt(row)
        if receipt is None:
            return False
        if receipt["stage"] == "ambiguous":
            return True
        if receipt["stage"] not in {"sending", "bound"}:
            return False
        try:
            with self._no_dispatch_lock():
                current = self._native_receipt(row)
                return current["stage"] == "bound" or (current["stage"] == "sending" and self._claimed(row["handle"]))
        except CarrierError as error:
            if error.code == "NATIVE_DRIVER_BUSY":
                return False
            raise

    def _observation(self, row, *, report_unavailable=True):
        status = self._session.status(self._invocation)
        receipt = self._native_receipt(row)
        if receipt is None:
            if status["state"] not in {"issued", "prepared"}:
                raise CarrierError(_INTEGRITY)
            return None
        stage = receipt["stage"]
        if stage == "not-dispatched":
            if (report_unavailable and receipt["capture"]["reason"] == "provider-unavailable"
                    and self._no_dispatch_proof(row, receipt)):
                raise CarrierError(_PROVIDER_UNAVAILABLE)
            return None
        if stage in {"sending", "bound", "ambiguous"}:
            return None  # Local process/partial output does not establish a provider terminal observation.
        outcome, failure = "unresolved", "unknown"
        sequence = receipt["scope_sequence"] * 2
        if status["state"] in {"returned", "cancelled"}:
            _, physical = self._session._invocation(self._invocation)
            if (stage not in {"terminal", "stopped"} or status["handle"] != receipt["native_handle"]
                    or physical["capture_blob_id"] != lc.blob(operator.canonical(receipt["capture"]))):
                raise CarrierError(_INTEGRITY)
            if status["state"] == "returned":
                _, raw = self._terminal_data(receipt)
                if physical["raw_return_blob_id"] != lc.blob(raw):
                    raise CarrierError(_INTEGRITY)
                accepted = all(item["state"] == "returned" for item in status["members"])
                outcome, failure = ("completed", None) if accepted else ("failed", "unknown")
            elif receipt.get("fenced") in {"permission-ended", "deadline"}:
                outcome, failure = "cancelled", "deadline" if receipt["fenced"] == "deadline" else "cancelled"
            else:
                outcome, failure = "failed", "unknown"
            sequence += 1
        evidence = _digest({"intent": row, "receipt": receipt, "outcome": outcome})
        return validate("observation", {
            "schema_version": "jai-web-carrier-observation/1", "handle": row["handle"],
            "launch_sha256": document_digest("launch", row["launch"]), "provenance": "provider-observed",
            "sequence": sequence, "id": evidence, "outcome": outcome, "failure": failure,
            "usage": receipt.get("usage"), "billed_micros": None, "evidence_sha256": evidence,
            "usage_final": receipt.get("usage") is not None and outcome in {"completed", "failed", "cancelled"},
        })
