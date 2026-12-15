# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Join a local daemon lease and a carrier attempt to one existing Codex singleton."""

from contextlib import AbstractContextManager, contextmanager
from copy import deepcopy
from dataclasses import dataclass
from hashlib import file_digest, sha256
import os
from pathlib import Path
import re
import time
from typing import Callable

from daemon.jobs import validate_job
from daemon.store import _private_directory
from daemon.native import _runtime
import ir

from .contracts import CarrierError, authorize, document_digest, job_handle
from .contracts import native_model_snapshot, protocol_pins, validate
from .service import IssuedLaunch

lc, operator = _runtime()
import governed_codex_carrier as native
from governed_layered import LayeredSession
from model_router import resolve_snapshot


CARRIER = "codex-app-server"
TOOLS = [{"id": native.TOOL, "access": "read"}]
_CONFIG = ('forced_login_method="chatgpt"', 'model_provider="openai"',
           'chatgpt_base_url="https://chatgpt.com/backend-api/"')
_HEX = re.compile(r"[0-9a-f]{64}")
_INTEGRITY = "NATIVE_CARRIER_INTEGRITY"


def _digest(value):
    return sha256(ir.encode(value)).hexdigest()


def _file_sha256(path):
    with operator.regular_descriptor(path) as descriptor:
        with os.fdopen(os.dup(descriptor), "rb") as stream:
            return file_digest(stream, "sha256").hexdigest()


def _directory(path):
    if not isinstance(path, Path) or not path.is_absolute() or path.resolve(strict=True) != path:
        raise CarrierError("INVALID_NATIVE_LAUNCH_CONTEXT")
    return _private_directory(path)


@dataclass(frozen=True)
class CodexLaunchContext:
    """Trusted operator settings for the installed, already signed-in Codex client.

    The account pin hashes the non-secret account ID from the native allowance
    response. The operator must independently confirm included-only execution
    and disable any charged fallback through their own account controls.
    """

    binary: Path
    binary_sha256: str
    interface_version: str
    home: Path
    codex_home: Path
    workspace: Path
    account_sha256: str
    plan_type: str
    included_only: bool

    def peer(self):
        """Open the existing stdio carrier with fixed routing and a clean environment."""
        if (not self.included_only is True or not self.interface_version
                or not self.plan_type or not _HEX.fullmatch(self.account_sha256)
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

    def verify_peer(self, rpc, deadline, *, recovery_only=False):
        """Check exact protocol and current subscription facts without login or refresh.

        Args:
            rpc: Initialized peer over the already opened explicit native client.
            deadline: Absolute monotonic cutoff for the account reads.
            recovery_only: Allow observing an original turn after ordinary allowance ends.
        Raises:
            CarrierError: The account, protocol or subscription route is unconfirmed.
        """
        if rpc.interface_version != self.interface_version:
            raise CarrierError("NATIVE_INTERFACE_MISMATCH")
        reply = rpc.call("account/read", {"refreshToken": False}, deadline)
        account = reply.get("account")
        if (type(account) is not dict or account.get("type") != "chatgpt"
                or account.get("planType") != self.plan_type
                or reply.get("requiresOpenaiAuth") is not True):
            raise CarrierError("NATIVE_SUBSCRIPTION_UNCONFIRMED")
        limits = rpc.call("account/rateLimits/read", {}, deadline)
        account_id = limits.get("accountId")
        if ((not recovery_only and limits.get("ordinaryUsageAllowed") is not True)
                or not isinstance(account_id, str)
                or not account_id or sha256(account_id.encode()).hexdigest() != self.account_sha256):
            raise CarrierError("NATIVE_ALLOWANCE_UNCONFIRMED")


@dataclass(frozen=True)
class JobLease:
    """Current scoped local daemon job snapshot obtained by the trusted host in its CAS boundary."""

    tenant: str
    caller: str
    project: str
    engagement: str
    job: str
    revision: str
    state: dict


@dataclass(frozen=True)
class Qualification:
    """Exact separate operator approval for a disposable launch, held by the host."""

    approval_ref: str
    disposable_root: Path
    launch_sha256: str
    expires_at: int


@dataclass
class _Control:
    binding: str
    permitted: Callable[[], bool]
    cutoff: Callable[[], float]
    max_tokens: int
    admission: Callable[[], AbstractContextManager[bool]]


class CodexCarrier:
    """carrier adapter for one enrolled native invocation and its local daemon lease.

    The host resolves current caller facts and job state. Production requires
    assurance authorization for the exact issued envelope. Qualification accepts
    only a host-supplied approval pinned to one disposable launch. A returned
    capture is a reference to native evidence and confers no authority.
    """

    def __init__(self, *, session: LayeredSession, invocation: str, launch_context: CodexLaunchContext,
                 inventory: dict, read_job: Callable[[], JobLease], lease_token: str,
                 max_tokens: int, max_reworks: int, expires_at: int,
                 hold_job: Callable[[], AbstractContextManager[JobLease]],
                 resolve: Callable[[dict], IssuedLaunch | None] | None = None,
                 request: Callable[[str], dict] | None = None,
                 qualification: Qualification | None = None, clock: Callable[[], int] | None = None):
        """Enroll the trusted session, lease, finite allowance and authorization source.

        The clock returns current UTC epoch seconds. A fixture may inject a
        clock and scripted App Server transport without access to an account.
        """
        if (not isinstance(session, LayeredSession) or not session.single_member
                or type(launch_context) is not CodexLaunchContext
                or not callable(read_job) or not callable(hold_job)
                or not isinstance(lease_token, str) or re.fullmatch(r"[a-f0-9]{32}", lease_token) is None
                or type(max_tokens) is not int or max_tokens <= 0
                or type(max_reworks) is not int or max_reworks < 0
                or type(expires_at) is not int or expires_at <= 0
                or (qualification is None and (not callable(resolve) or not callable(request)))
                or (qualification is not None and (resolve is not None or request is not None))):
            raise CarrierError("INVALID_NATIVE_ENROLLMENT")
        if qualification is not None:
            if (type(qualification) is not Qualification or not qualification.approval_ref
                    or not _HEX.fullmatch(qualification.launch_sha256)
                    or type(qualification.expires_at) is not int
                    or expires_at > qualification.expires_at):
                raise CarrierError("QUALIFICATION_APPROVAL_REQUIRED")
            root = _directory(qualification.disposable_root)
            if (not session.store.path.is_relative_to(root) or not session.locator.is_relative_to(root)
                    or not launch_context.workspace.is_relative_to(root)
                    or launch_context.workspace.is_relative_to(session.store.path.parent)
                    or session.store.path.is_relative_to(launch_context.workspace)
                    or launch_context.workspace == root):
                raise CarrierError("QUALIFICATION_ISOLATION_REQUIRED")
        self._session = session
        self._invocation = invocation
        self._context = launch_context
        self._inventory = inventory
        self._read_job = read_job
        self._hold_job = hold_job
        self._lease_token = lease_token
        self._max_tokens = max_tokens
        self._max_reworks = max_reworks
        self._expires_at = expires_at
        self._resolve = resolve
        self._request = request
        self._qualification = qualification
        self._clock = clock or (lambda: int(time.time()))
        state, physical = session._invocation(invocation)
        if physical["provider"] != "codex" or len(physical["members"]) != 1:
            raise CarrierError("NATIVE_SINGLETON_REQUIRED")
        self._member = physical["members"][0]
        self._ref = self._member["assignment"]
        self._initial = physical
        run = session._run(self._member["context"], state)
        execution = run.execution
        workload = (execution["snapshot"]["descriptor"]["bootstrap"]["workload_class"]
                    if physical["phase"] == "selection" else
                    state.resolve(execution["selection"])["message"]["payload"]["workload_class"])
        self._model = native_model_snapshot(execution["snapshot"]["models"], "codex", workload,
                                            resolve_snapshot=resolve_snapshot)
        self._directory = _directory(native._canonical_carrier_directory(session, create=True))
        workspace = launch_context.workspace
        if (not isinstance(workspace, Path) or workspace.is_relative_to(self._directory)
                or self._directory.is_relative_to(workspace)
                or workspace.is_relative_to(session.store.path.parent)
                or session.store.path.is_relative_to(workspace)):
            raise CarrierError("INVALID_NATIVE_WORKSPACE")
        native_identity = sha256(invocation.encode()).hexdigest()
        # These filenames are part of the persisted native reservation protocol.
        self._intent = self._directory / (native_identity + ".w11-intent.json")
        self._cancel = self._directory / (native_identity + ".w11-cancel.json")
        self._fence = self._directory / (native_identity + ".w11-admission")
        self._receipt = self._directory / (native_identity + ".json")

    def capabilities(self) -> dict:
        """Describe only the exact pinned native model and read-only broker."""
        return validate("capabilities", {
            "schema_version": "jai-web-carrier-capabilities/1", "carrier": CARRIER,
            "kind": "native", "provenance": "declared",
            "models": [dict(self._model)], "tools": [dict(tool) for tool in TOOLS],
            "supports": ["isolated-context", "readonly-review", "reconcile", "capture"],
        })

    def allowance_sha256(self) -> str:
        """Pin the native invocation time and external token and rework ceilings."""
        return _digest({"invocation": self._invocation, "deadline_ms": self._initial["deadline_ms"],
                        "bound_ms": self._initial["bound_ms"], "expires_at": self._expires_at,
                        "max_tokens": self._max_tokens, "max_reworks": self._max_reworks})

    def invocation_sha256(self) -> str:
        """Pin an exact native identity and its original immutable invocation controls."""
        fields = ("invocation_id", "provider", "scope", "root_generation", "layer",
                  "responsibility", "phase", "model_controls", "tool_controls",
                  "members", "input_union", "deadline_ms", "bound_ms")
        return _digest({key: self._initial[key] for key in fields})

    def _authorize(self, launch, operation):
        pin = document_digest("launch", launch)
        if self._qualification is not None:
            if (pin != self._qualification.launch_sha256
                    or (operation == "jai_dispatch" and self._clock() >= self._qualification.expires_at)):
                raise CarrierError("QUALIFICATION_APPROVAL_REQUIRED")
            return
        request = self._request(operation)
        issued = self._resolve(request)
        if type(issued) is not IssuedLaunch or issued.launch_sha256 != pin:
            raise CarrierError("UNISSUED_LAUNCH")
        # The evaluator expects the original facts. This adapter does not generate evidence.
        authorize(request, issued.context, launch, self.capabilities(), self._inventory,
                  issued_sha256=pin, operation=operation, now=self._clock())

    def _lease(self, launch, job=None):
        if job is None:
            job = self._read_job()
        keys = ("tenant", "caller", "project", "engagement", "job", "revision")
        if type(job) is not JobLease or any(getattr(job, key) != launch[key] for key in keys):
            raise CarrierError("NATIVE_JOB_SCOPE_MISMATCH")
        state = validate_job(job.state)
        if (state["state"] != "RUNNING" or state["lease_token"] != self._lease_token
                or not state["heartbeat_at"] <= self._clock() < state["lease_expires"]):
            raise CarrierError("NATIVE_LEASE_STALE")
        return state["lease_expires"]

    def _permitted(self, launch, cutoff, job=None):
        try:
            if self._clock() >= min(cutoff, launch["deadline"], self._expires_at) or self._read(self._cancel) is not None:
                return False
            self._lease(launch, job)
            self._authorize(launch, "jai_dispatch")
            return True
        except (ValueError, KeyError, TypeError, OSError):
            return False

    @contextmanager
    def _admission(self, launch, cutoff):
        # The local daemon host holds its exact job row stable during the native commit.
        # The short carrier fence also orders the explicit carrier cancellation.
        with lc.store_lock(self._fence, wait=True), self._hold_job() as job:
            yield type(job) is JobLease and self._permitted(launch, cutoff, job)

    def _bind(self, launch, isolated_context):
        if (launch["carrier"] != CARRIER or launch["assignment"] != self._ref
                or launch["work_context"] != self._member["context"]
                or launch["responsibility"] != self._initial["responsibility"]
                or launch["protocol"] != protocol_pins(self._inventory)
                or launch["model"] != self._model
                or launch["invocation_sha256"] != self.invocation_sha256()
                or launch["budget"] != {"mode": "native-local", "allowance_sha256": self.allowance_sha256()}
                or launch["permissions"] != {"workspace": "read-only", "tools": TOOLS}
                or any(effect["destination_handle"] is not None or effect["tool_policy"] is not None
                       for effect in self._initial["tool_controls"]["effects"])
                or launch["deadline"] * 1000 > self._initial["deadline_ms"]
                or launch["deadline"] > self._expires_at
                or not isinstance(isolated_context, bytes)
                or sha256(isolated_context).hexdigest() != launch["context_sha256"]):
            raise CarrierError("NATIVE_ASSIGNMENT_MISMATCH")
        prepared = self._session.prepare(self._invocation)
        arguments = prepared["invocation"]["arguments"]
        if (arguments["message"].encode() != isolated_context or arguments.get("fork_turns") != "none"
                or arguments.get("model") != self._model["model"]
                or arguments.get("reasoning_effort") != self._initial["model_controls"]["model"].get("reasoning_effort")):
            raise CarrierError("NATIVE_CONTEXT_MISMATCH")
        return prepared

    @staticmethod
    def _read(path):
        try:
            raw = operator.regular(path)
        except FileNotFoundError:
            return None
        row = native._decode(raw)
        if type(row) is not dict:
            raise CarrierError(_INTEGRITY)
        return row

    def _binding_pin(self):
        context = self._context
        return _digest({
            "binary": str(context.binary), "binary_sha256": context.binary_sha256,
            "protocol": context.interface_version, "account_sha256": context.account_sha256,
            "plan_type": context.plan_type, "included_only": context.included_only,
            "home": str(context.home), "codex_home": str(context.codex_home),
            "workspace": str(context.workspace),
            "qualification": self._qualification.approval_ref if self._qualification else None,
            "lease_token_sha256": sha256(self._lease_token.encode()).hexdigest(),
        })

    def _record(self, handle):
        row = self._read(self._intent)
        if row is None:
            return None
        checksum = row.pop("intent_sha256", None)
        if (checksum != _digest(row)
                or set(row) != {"launch", "handle", "host_sha256", "cutoff", "prompt_id"}
                or row["handle"] != job_handle(row["launch"])
                or row["launch"]["invocation_sha256"] != self.invocation_sha256()
                or row["host_sha256"] != self._binding_pin()
                or type(row["cutoff"]) is not int
                or not 0 < row["cutoff"] <= min(self._expires_at, row["launch"]["deadline"])
                or row["prompt_id"] != self._session.prepare(self._invocation)["host_delivery"]["prompt_blob_id"]):
            raise CarrierError(_INTEGRITY)
        return row if row["handle"] == handle else None

    def _drive(self, row, *, recovery_only, prepared=None):
        launch, cutoff = row["launch"], row["cutoff"]
        deadline = time.monotonic() + (30 if recovery_only else max(0, cutoff - self._clock()))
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
            with self._context.peer().open() as rpc:
                self._context.verify_peer(rpc, deadline, recovery_only=recovery_only)
                native.carry(self._session, self._invocation, rpc, self._directory,
                             control=control, recovery_only=recovery_only, _prepared=prepared)
        except native.CarrierError:
            # The carrier receipt and original native status retain the exact evidence.
            return

    def launch(self, handle: str, launch: dict, isolated_context: bytes, *, permit_until: int) -> dict | None:
        """Record one local intent, then carry the exact preissued singleton once.

        Args:
            handle: Stable carrier key for the exact launch.
            launch: Strict carrier launch envelope for an issued Codex singleton.
            isolated_context: Exact prepared UTF-8 bytes from the native Store.
            permit_until: UTC cutoff supplied by the scope authorizer.
        Returns:
            Current provider observation when one exists.
        Raises:
            CarrierError: Scope, authority, allowance or receipt integrity fails.
        """
        launch = deepcopy(validate("launch", launch))
        if handle != job_handle(launch) or type(permit_until) is not int:
            raise CarrierError("NATIVE_HANDLE_MISMATCH")
        self._authorize(launch, "jai_dispatch")
        with native._driver_lock(self._directory):
            previous = self._read(self._intent)
            if previous is not None:
                row = self._record(handle)
                if row is None:
                    raise CarrierError("NATIVE_INVOCATION_ALREADY_BOUND")
                self._bind(launch, isolated_context)
                return self._observation(row)
            siblings = self._directory.parent.glob(self._session.store.engagement + ".*.session.app-server")
            prior_paths = [self._receipt]
            prior_paths.extend(directory / self._receipt.name for directory in siblings
                               if re.fullmatch(r"[a-f0-9]{64}", directory.name.split(".")[-3]))
            if (any(path.exists() or path.is_symlink() for path in prior_paths)
                    or self._session.status(self._invocation)["state"] not in {"issued", "prepared"}):
                raise CarrierError("NATIVE_INVOCATION_ALREADY_BOUND")
            prepared = self._bind(launch, isolated_context)
            cutoff = min(permit_until, launch["deadline"], self._lease(launch))
            allowance = self._session.local_budget_status(self._ref)
            if (self._clock() >= cutoff or allowance is None or not allowance["applicable"]
                    or allowance["remaining_ms"] <= 0 or allowance["reworks_used"] > self._max_reworks):
                raise CarrierError("NATIVE_ALLOWANCE_EXHAUSTED")
            row = {"handle": handle, "launch": launch, "host_sha256": self._binding_pin(),
                   "cutoff": cutoff, "prompt_id": prepared["host_delivery"]["prompt_blob_id"]}
            native._save(self._intent, row | {"intent_sha256": _digest(row)})
            self._drive(row, recovery_only=False, prepared=prepared)
            return self._observation(row)

    def _native_receipt(self, row):
        try:
            receipt = native.read_scoped_receipt(self._directory, self._invocation, row["handle"])
        except (ValueError, KeyError, TypeError):
            raise CarrierError(_INTEGRITY) from None
        if receipt is not None and (
                receipt.get("invocation") != self._invocation or receipt.get("prompt_id") != row["prompt_id"]
                or receipt.get("scope_binding") != row["handle"]
                or (receipt["stage"] != "not-dispatched"
                    and (receipt.get("observed_model") != self._model["model"]
                         or receipt.get("app_server_version") != self._context.interface_version))):
            raise CarrierError(_INTEGRITY)
        return receipt

    def _observation(self, row):
        status = self._session.status(self._invocation)
        receipt = self._native_receipt(row)
        if receipt is None:
            if status["state"] not in {"issued", "prepared"}:
                raise CarrierError(_INTEGRITY)
            return None
        stage = receipt["stage"]
        if stage == "not-dispatched":
            # The native journal retains the local proof. carrier provider evidence
            # remains absent because no worker turn crossed the effect boundary.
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

    def status(self, handle: str) -> dict | None:
        """Read a scoped observation without opening an App Server process.

        Args:
            handle: Stable carrier key within this adapter's enrolled scope.
        """
        row = self._record(handle)
        if row is None:
            return None
        self._authorize(row["launch"], "jai_job_status")
        return self._observation(row)

    def capture(self, handle: str) -> dict | None:
        """Reference actual validated results only; qualification cannot publish a capture.

        Args:
            handle: Stable carrier key within this adapter's enrolled scope.
        """
        row = self._record(handle)
        if row is None:
            return None
        self._authorize(row["launch"], "jai_job_status")
        observation = self._observation(row)
        if observation is None or observation["outcome"] != "completed" or self._qualification is not None:
            return None
        _, physical = self._session._invocation(self._invocation)
        raw = self._session.store._blob(physical["raw_return_blob_id"])
        return validate("capture", {
            "schema_version": "jai-web-carrier-capture/1", "handle": handle,
            "launch_sha256": observation["launch_sha256"], "provenance": "provider-native-reference",
            "observation_id": observation["id"], "evidence_sha256": observation["evidence_sha256"],
            "result_sha256": sha256(raw).hexdigest(),
        })

    def cancel(self, handle: str) -> dict | None:
        """Fence the local lease and retain any later original provider observation.

        Args:
            handle: Stable carrier key within this adapter's enrolled scope.
        """
        row = self._record(handle)
        if row is None:
            return None
        self._authorize(row["launch"], "jai_cancel_job")
        with lc.store_lock(self._fence, wait=True):
            result = self._observation(row)
            if result is None or result["outcome"] in {"running", "unresolved"}:
                native._save(self._cancel, {"handle": handle})
            return result

    def reconcile(self, handle: str) -> dict | None:
        """Observe only an existing exact native turn, even with an expired lease.

        Args:
            handle: Stable carrier key within this adapter's enrolled scope.
        """
        row = self._record(handle)
        if row is None:
            return None
        self._authorize(row["launch"], "jai_job_status")
        with native._driver_lock(self._directory):
            observation = self._observation(row)
            if observation is None or observation["outcome"] in {"unresolved", "running"}:
                self._drive(row, recovery_only=True)
                observation = self._observation(row)
            return observation
