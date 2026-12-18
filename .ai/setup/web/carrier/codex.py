# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Codex App Server adapter over shared scoped carrier controls."""

from contextlib import AbstractContextManager, ExitStack, contextmanager, nullcontext
from dataclasses import dataclass
from hashlib import file_digest, sha256
import os
from pathlib import Path
from typing import Callable

from .contracts import CarrierError, document_digest, validate
# Preserve the existing imports for callers of the original carrier module.
from .native_base import (
    JobLease, Qualification, NativeCarrierBase, TOOLS, _HEX, _INTEGRITY,
    _PROVIDER_UNAVAILABLE, _DRIVER_BUSY, _directory, _digest, _invocation_digest,
    lc, operator, native, LayeredSession,
)


CARRIER = "codex-app-server"
_CHATGPT_ORIGIN = "https://chatgpt.com"
_CONFIG = ('forced_login_method="chatgpt"', 'model_provider="openai"',
           f'chatgpt_base_url="{_CHATGPT_ORIGIN}/backend-api/"')


def _file_sha256(path):
    with operator.regular_descriptor(path) as descriptor:
        with os.fdopen(os.dup(descriptor), "rb") as stream:
            return file_digest(stream, "sha256").hexdigest()


@dataclass(frozen=True)
class CodexLaunchContext:
    """Trusted operator settings for the installed, already signed-in Codex client.

    The account pin hashes the ChatGPT workspace account ID. The optional
    legacy fields allow verification of existing host binding digests.
    """

    binary: Path
    binary_sha256: str
    interface_version: str
    home: Path
    codex_home: Path
    workspace: Path
    account_sha256: str
    plan_type: str | None = None
    included_only: bool | None = None

    def peer(self):
        """Open the existing stdio carrier with fixed routing and a clean environment."""
        if (not self.interface_version or not _HEX.fullmatch(self.account_sha256)
                or not isinstance(self.binary, Path) or not self.binary.is_absolute()
                or self.binary.resolve(strict=True) != self.binary
                or not os.access(self.binary, os.X_OK)
                or _file_sha256(self.binary) != self.binary_sha256):
            raise CarrierError("INVALID_NATIVE_LAUNCH_CONTEXT")
        home, codex_home, workspace = map(_directory, (self.home, self.codex_home, self.workspace))
        if (codex_home == home or workspace.is_relative_to(home)
                or home.is_relative_to(workspace) or any(workspace.iterdir())):
            raise CarrierError("INVALID_NATIVE_WORKSPACE")
        # No inherited API keys, Codex overrides, shell environment or credential data.
        env = {"HOME": str(home), "CODEX_HOME": str(codex_home), "PATH": os.defpath}
        return native.Stdio(self.binary, workspace, env=env, config=_CONFIG, quiet=True)

    def verify_peer(self, rpc, deadline):
        """Check the protocol and selected authenticated workspace account.

        Args:
            rpc: Initialized peer over the already opened explicit native client.
            deadline: Absolute monotonic cutoff for the non-refreshing account read.
        Raises:
            CarrierError: The account, protocol or subscription route is unconfirmed.
        """
        if rpc.interface_version != self.interface_version:
            raise CarrierError("NATIVE_INTERFACE_MISMATCH")
        reply = rpc.call("account/read", {"refreshToken": False}, deadline)
        account = reply.get("account") if type(reply) is dict else None
        routing = reply.get("workspaceRouting") if type(reply) is dict else None
        if (type(account) is not dict or account.get("type") != "chatgpt"
                or reply.get("requiresOpenaiAuth") is not True
                or type(routing) is not dict or routing.get("backendOrigin") != _CHATGPT_ORIGIN):
            raise CarrierError("NATIVE_SUBSCRIPTION_UNCONFIRMED")
        account_id = routing.get("chatgptAccountId")
        if (not isinstance(account_id, str) or not account_id
                or sha256(account_id.encode()).hexdigest() != self.account_sha256):
            raise CarrierError("NATIVE_SUBSCRIPTION_UNCONFIRMED")


@dataclass
class _Control:
    binding: str
    permitted: Callable[[], bool]
    cutoff: Callable[[], float]
    max_tokens: int
    admission: Callable[[], AbstractContextManager[bool]]


class CodexCarrier(NativeCarrierBase):
    """Scoped Codex App Server adapter for the trusted native job coordinator."""

    provider = "codex"
    carrier_id = CARRIER
    tools = TOOLS
    context_type = CodexLaunchContext
    prompt_key = "message"

    def _authorized_arguments(self, prepared):
        arguments = prepared["invocation"]["arguments"]
        return (arguments.get("fork_turns") == "none"
                and arguments.get("model") == self._model["model"]
                and arguments.get("reasoning_effort") == self._initial["model_controls"]["model"].get("reasoning_effort"))

    def _receipt_version(self):
        return {"app_server_version": self._context.interface_version}

    def _record_no_dispatch(self, receipt, reason):
        return native._record_no_dispatch(self._session, self._invocation, self._receipt, receipt, reason)

    def _replay_no_dispatch(self, receipt):
        return native._replay_no_dispatch(self._session, self._invocation, receipt)

    def _binding_pin(self, *, legacy=False):
        context = self._context
        binding = {
            "binary": str(context.binary), "binary_sha256": context.binary_sha256,
            "protocol": context.interface_version, "account_sha256": context.account_sha256,
            "home": str(context.home), "codex_home": str(context.codex_home),
            "workspace": str(context.workspace),
            "qualification": self._qualification.approval_ref if self._qualification else None,
            "lease_token_sha256": sha256(self._lease_token.encode()).hexdigest(),
        }
        if legacy:
            binding.update(plan_type=context.plan_type, included_only=context.included_only)
        return _digest(binding)

    @contextmanager
    def _launch_peer(self, deadline):
        peer = self._context.peer()
        with ExitStack() as stack:
            try:
                rpc = stack.enter_context(peer.open(deadline=deadline))
                self._context.verify_peer(rpc, deadline)
            except (native.CarrierError, OSError):
                raise CarrierError(_PROVIDER_UNAVAILABLE) from None
            yield rpc

    def _drive(self, row, *, deadline, recovery_only, prepared=None, rpc=None):
        launch, cutoff = row["launch"], row["cutoff"]
        control = _Control(row["handle"], lambda: self._permitted(launch, cutoff),
                           lambda: deadline, self._max_tokens, lambda: self._admission(launch, cutoff))
        receipt = self._native_receipt(row)
        if recovery_only and (receipt is None or receipt["stage"] == "staged"):
            return
        try:
            # Persisted terminal/stopped receipts need only native local verification.
            if receipt is not None and receipt["stage"] in {"terminal", "stopped", "not-dispatched"}:
                native.carry(self._session, self._invocation, None, self._directory,
                             control=control, recovery_only=True)
                return
            peer = self._context.peer().open(deadline=deadline) if recovery_only else nullcontext(rpc)
            with peer as connection:
                if recovery_only:
                    self._context.verify_peer(connection, deadline)
                native.carry(self._session, self._invocation, connection, self._directory,
                             control=control, recovery_only=recovery_only, _prepared=prepared)
        except native.CarrierError:
            # The carrier receipt and original native status retain the exact evidence.
            return

    def _native_receipt(self, row):
        try:
            receipt = native.read_scoped_receipt(self._directory, self._invocation, row["handle"])
        except (ValueError, KeyError, TypeError):
            raise CarrierError(_INTEGRITY) from None
        if receipt is not None and (
                receipt.get("invocation") != self._invocation or receipt.get("prompt_id") != row["prompt_id"]
                or receipt.get("scope_binding") != row["handle"]
                or (receipt["stage"] != "not-dispatched"
                    and receipt.get("observed_model") != self._model["model"])
                or (receipt.get("app_server_version") != self._context.interface_version
                    and (receipt["stage"] != "not-dispatched"
                         or receipt["capture"]["reason"] == "provider-unavailable"))):
            raise CarrierError(_INTEGRITY)
        return receipt

    def _observation(self, row, *, report_unavailable=True):
        status = self._session.status(self._invocation)
        receipt = self._native_receipt(row)
        if receipt is None:
            if status["state"] not in {"issued", "prepared"}:
                raise CarrierError(_INTEGRITY)
            return None
        stage = receipt["stage"]
        if stage == "not-dispatched":
            if receipt["capture"]["reason"] == "provider-unavailable" and self._no_dispatch_proof(row, receipt):
                if report_unavailable:
                    raise CarrierError(_PROVIDER_UNAVAILABLE)
            # A local proof with no worker turn does not assert provider evidence.
            return None
        usage = native.scoped_usage(receipt.get("app_server_usage"))
        outcome, failure = "unresolved", "unknown"
        sequence = receipt["scope_sequence"] * 2
        if status["state"] in {"returned", "cancelled"}:
            _, physical = self._session._invocation(self._invocation)
            raw = receipt.get("raw") if receipt else None
            if (not receipt or stage not in {"terminal", "stopped"}
                    or status["handle"] != receipt["thread"] + "/" + receipt["turn"]
                    or physical["capture_blob_id"] != lc.blob(operator.canonical(receipt["capture"]))
                    or (status["state"] == "returned" and physical["raw_return_blob_id"] != lc.blob(raw.encode()))):
                raise CarrierError(_INTEGRITY)
            if status["state"] == "returned":
                accepted = all(item["state"] == "returned" for item in status["members"])
                outcome, failure = ("completed", None) if accepted else ("failed", "unknown")
            else:
                capture = receipt["capture"]
                outcome, failure = "cancelled", "deadline" if receipt.get("fenced") == "deadline" else "cancelled"
                if capture.get("turn_status") == "failed" and not receipt.get("fenced"):
                    outcome, failure = "failed", "unavailable"
            sequence += 1
        elif stage == "bound" and not receipt.get("fenced"):
            outcome, failure = "running", None
        evidence = _digest({"intent": row, "receipt": receipt, "outcome": outcome})
        return validate("observation", {
            "schema_version": "jai-web-carrier-observation/1", "handle": row["handle"],
            "launch_sha256": document_digest("launch", row["launch"]), "provenance": "provider-observed",
            "sequence": sequence, "id": evidence, "outcome": outcome, "failure": failure, "usage": usage,
            "billed_micros": None, "evidence_sha256": evidence,
            "usage_final": False,
        })
