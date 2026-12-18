# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Common scoped native carrier controls and the Codex App Server adapter."""

from contextlib import AbstractContextManager, ExitStack, contextmanager, nullcontext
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
from .native_limits import NativeExecutionLimits
from .service import IssuedLaunch

lc, operator = _runtime()
import governed_codex_carrier as native
from governed_layered import LayeredSession
from model_router import resolve_snapshot


CARRIER = "codex-app-server"
TOOLS = [{"id": native.TOOL, "access": "read"}]
_CHATGPT_ORIGIN = "https://chatgpt.com"
_CONFIG = ('forced_login_method="chatgpt"', 'model_provider="openai"',
           f'chatgpt_base_url="{_CHATGPT_ORIGIN}/backend-api/"')
_HEX = re.compile(r"[0-9a-f]{64}")
_INTEGRITY = "NATIVE_CARRIER_INTEGRITY"
_PROVIDER_UNAVAILABLE = "NATIVE_PROVIDER_UNAVAILABLE"
_DRIVER_BUSY = "NATIVE_DRIVER_BUSY"


def _digest(value):
    return sha256(ir.encode(value)).hexdigest()

def _invocation_digest(physical):
    fields = ("invocation_id", "provider", "scope", "root_generation", "layer",
              "responsibility", "phase", "model_controls", "tool_controls",
              "members", "input_union", "deadline_ms", "bound_ms")
    return _digest({key: physical[key] for key in fields})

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


class NativeCarrierBase:
    """Shared controls for one enrolled native invocation and its local daemon lease.

    The host resolves current caller facts and job state. Production requires
    assurance authorization for the exact issued envelope. Qualification accepts
    only a host-supplied approval pinned to one disposable launch. A returned
    capture is a reference to native evidence and confers no authority.
    """

    kind = "native"

    def __init__(self, *, session: LayeredSession, invocation: str, launch_context,
                 inventory: dict, read_job: Callable[[], JobLease], lease_token: str,
                 max_tokens: int, max_reworks: int, expires_at: int,
                 hold_job: Callable[[], AbstractContextManager[JobLease]],
                 resolve: Callable[[dict], IssuedLaunch | None] | None = None,
                 request: Callable[[str], dict] | None = None,
                 qualification: Qualification | None = None, clock: Callable[[], int] | None = None,
                 limits: NativeExecutionLimits | None = None, api_accounting=None):
        """Enroll the trusted session, lease, finite allowance and authorization source.

        The clock returns current UTC epoch seconds. A fixture may inject a
        clock and scripted carrier transport without access to an account.
        `api_accounting` optionally binds the explicit metered reservation
        service for an API adapter; native routes reject it.
        """
        if (not isinstance(session, LayeredSession) or not session.single_member
                or type(launch_context) is not self.context_type
                or not callable(read_job) or not callable(hold_job)
                or not isinstance(lease_token, str) or re.fullmatch(r"[a-f0-9]{32}", lease_token) is None
                or type(max_tokens) is not int or max_tokens <= 0
                or type(max_reworks) is not int or max_reworks < 0
                or type(expires_at) is not int or expires_at <= 0
                or (limits is not None and type(limits) is not NativeExecutionLimits)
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
        if api_accounting is not None and self.kind != "api":
            raise CarrierError("API_ACCOUNTING_REQUIRES_API_CARRIER")
        self._api_accounting = api_accounting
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
        self._limits = NativeExecutionLimits() if limits is None else limits
        self._resolve = resolve
        self._request = request
        self._qualification = qualification
        self._clock = clock or (lambda: int(time.time()))
        state, physical = session._invocation(invocation)
        if physical["provider"] != self.provider or len(physical["members"]) != 1:
            raise CarrierError("NATIVE_SINGLETON_REQUIRED")
        self._member = physical["members"][0]
        self._ref = self._member["assignment"]
        self._initial = physical
        run = session._run(self._member["context"], state)
        execution = run.execution
        workload = (execution["snapshot"]["descriptor"]["bootstrap"]["workload_class"]
                    if physical["phase"] == "selection" else
                    state.resolve(execution["selection"])["message"]["payload"]["workload_class"])
        self._registry = execution["snapshot"]["models"]
        self._model = native_model_snapshot(self._registry, self.provider, workload,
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
        """Describe the exact pinned model, carrier kind and read-only broker."""
        return validate("capabilities", {
            "schema_version": "jai-web-carrier-capabilities/1", "carrier": self.carrier_id,
            "kind": self.kind, "provenance": "declared",
            "models": [dict(self._model)], "tools": [dict(tool) for tool in self.tools],
            "supports": ["isolated-context", "readonly-review", "reconcile", "capture"],
        })

    def allowance_sha256(self) -> str:
        """Pin the native invocation time and external token and rework ceilings."""
        return _digest({"invocation": self._invocation, "deadline_ms": self._initial["deadline_ms"],
                        "bound_ms": self._initial["bound_ms"], "expires_at": self._expires_at,
                        "max_tokens": self._max_tokens, "max_reworks": self._max_reworks})

    def _launch_budget(self):
        if self._api_accounting is not None:
            return self._api_accounting.launch_budget(self._model, self._context) | {
                "allowance_sha256": self.allowance_sha256()}
        mode = "api-local" if self.kind == "api" else "native-local"
        return {"mode": mode, "allowance_sha256": self.allowance_sha256()}

    def record_accounting(self, launch, observation=None, *, no_dispatch=None):
        """Record exact authorized observations in the optional accounting ledger.

        The coordinator calls this before releasing a job's capacity. Native
        carriers and operational-only API execution have no monetary ledger.
        """
        if self._api_accounting is not None:
            self._api_accounting.observe(launch, self._context, observation, no_dispatch=no_dispatch)

    def invocation_sha256(self) -> str:
        """Pin an exact native identity and its original immutable invocation controls."""
        return _invocation_digest(self._initial)

    def prepare_launch(self, *, object_id: str, deadline: int) -> tuple[dict, bytes]:
        """Build the exact launch from a trusted host job and Fabric invocation.

        Args:
            object_id: Exact object selected by the host for assurance evaluation.
            deadline: Exclusive UTC-second cutoff selected by the host policy.
        Returns:
            A validated launch document and exact isolated prompt bytes. The host
            must pin the document in its issued-launch resolver before dispatch.
        Raises:
            CarrierError: The lease, issued attempt or host limits reject preparation.
        """
        job = self._read_job()
        if type(job) is not JobLease:
            raise CarrierError("NATIVE_JOB_SCOPE_MISMATCH")
        identity = {key: getattr(job, key) for key in ("tenant", "caller", "project", "engagement", "job", "revision")}
        lease_expires = self._lease(identity, job)
        if (type(deadline) is not int or not self._clock() < deadline <= min(lease_expires, self._expires_at)
                or deadline * 1000 > self._initial["deadline_ms"]):
            raise CarrierError("NATIVE_ALLOWANCE_EXHAUSTED")
        state, physical = self._session._invocation(self._invocation)
        if physical["state"] not in {"issued", "prepared"}:
            raise CarrierError("NATIVE_INVOCATION_ALREADY_BOUND")
        attempt = self._limits.attempt(state, physical)
        prepared = self._prepared()
        prompt = self._prompt(prepared)
        launch = validate("launch", {
            "schema_version": "jai-web-carrier-launch/1", "carrier": self.carrier_id,
            **identity, "object": object_id, "attempt": attempt,
            "assignment": dict(self._ref), "work_context": dict(self._member["context"]),
            "responsibility": self._initial["responsibility"], "invocation_sha256": self.invocation_sha256(),
            "context_sha256": sha256(prompt).hexdigest(), "protocol": protocol_pins(self._inventory),
            "model": dict(self._model), "permissions": {
                "workspace": "read-only", "tools": [dict(tool) for tool in self.tools],
            },
            "deadline": deadline, "budget": self._launch_budget(),
        })
        return launch, prompt

    def _authorize(self, launch, operation, *, budget=None, prospective=False):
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
        facts = issued.context
        if self._api_accounting is not None and operation == "jai_dispatch":
            facts = facts | {"budget": self._api_accounting.proof(request, launch, self._context, budget=budget, prospective=prospective)}
        authorize(request, facts, launch, self.capabilities(), self._inventory,
                  issued_sha256=pin, operation=operation, now=self._clock(),
                  workflow_admission=issued.workflow_admission)

    @staticmethod
    def _job_state(launch, job):
        keys = ("tenant", "caller", "project", "engagement", "job", "revision")
        if type(job) is not JobLease or any(getattr(job, key) != launch[key] for key in keys):
            raise CarrierError("NATIVE_JOB_SCOPE_MISMATCH")
        return validate_job(job.state)

    def _lease(self, launch, job=None):
        state = self._job_state(launch, self._read_job() if job is None else job)
        if (state["state"] != "RUNNING" or state["lease_token"] != self._lease_token
                or not state["heartbeat_at"] <= self._clock() < state["lease_expires"]):
            raise CarrierError("NATIVE_LEASE_STALE")
        return state["lease_expires"]

    def _permitted(self, launch, cutoff, job=None, *, effect=True):
        try:
            if self._clock() >= min(cutoff, launch["deadline"], self._expires_at) or self._read(self._cancel) is not None:
                return False
            self._lease(launch, job)
            if self._api_accounting is not None and effect:
                self._api_accounting.current(launch, self._context)
            self._authorize(launch, "jai_dispatch")
            return True
        except (ValueError, KeyError, TypeError, OSError):
            return False

    @contextmanager
    def _admission(self, launch, cutoff):
        # The local daemon host holds its exact job row stable during the native commit.
        # The short carrier fence also orders the explicit carrier cancellation.
        with lc.store_lock(self._fence, wait=True), self._hold_job() as job:
            yield type(job) is JobLease and self._permitted(launch, cutoff, job, effect=False)

    def _prepared(self):
        return self._session.prepare(self._invocation)

    def _prompt(self, prepared):
        return prepared["invocation"]["arguments"][self.prompt_key].encode()

    def prepared_prompt(self):
        """Return the immutable prepared prompt bytes for the exact invocation."""
        return self._prompt(self._prepared())

    def _bind(self, launch, isolated_context):
        if (launch["carrier"] != self.carrier_id or launch["assignment"] != self._ref
                or launch["work_context"] != self._member["context"]
                or launch["responsibility"] != self._initial["responsibility"]
                or launch["protocol"] != protocol_pins(self._inventory)
                or launch["model"] != self._model
                or launch["invocation_sha256"] != self.invocation_sha256()
                or launch["budget"] != self._launch_budget()
                or launch["permissions"] != {"workspace": "read-only", "tools": self.tools}
                or any(effect["destination_handle"] is not None or effect["tool_policy"] is not None
                       for effect in self._initial["tool_controls"]["effects"])
                or launch["deadline"] * 1000 > self._initial["deadline_ms"]
                or launch["deadline"] > self._expires_at
                or not isinstance(isolated_context, bytes)
                or sha256(isolated_context).hexdigest() != launch["context_sha256"]):
            raise CarrierError("NATIVE_ASSIGNMENT_MISMATCH")
        prepared = self._prepared()
        if (self._prompt(prepared) != isolated_context or not self._authorized_arguments(prepared)):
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

    def _record(self, handle):
        row = self._read(self._intent)
        if row is None:
            return None
        checksum = row.pop("intent_sha256", None)
        fields = {"launch", "handle", "host_sha256", "cutoff", "prompt_id"}
        if (checksum != _digest(row) or set(row) not in (fields, fields | {"local_stop"})
                or ("local_stop" in row and row["local_stop"] != "permission-ended")
                or row["handle"] != job_handle(row["launch"])
                or row["launch"]["invocation_sha256"] != self.invocation_sha256()
                or (row["host_sha256"] != self._binding_pin()
                    and row["host_sha256"] != self._binding_pin(legacy=True))
                or type(row["cutoff"]) is not int
                or not 0 < row["cutoff"] <= min(self._expires_at, row["launch"]["deadline"])
                or row["prompt_id"] != self._prepared()["host_delivery"]["prompt_blob_id"]):
            raise CarrierError(_INTEGRITY)
        return row if row["handle"] == handle else None

    def _prior_receipt_exists(self):
        siblings = self._directory.parent.glob(self._session.store.engagement + ".*.session.app-server")
        paths = [self._receipt]
        paths.extend(directory / self._receipt.name for directory in siblings
                     if re.fullmatch(r"[a-f0-9]{64}", directory.name.split(".")[-3]))
        return any(path.exists() or path.is_symlink() for path in paths)

    def launch(self, handle: str, launch: dict, isolated_context: bytes, *, permit_until: int) -> dict | None:
        """Record one local intent, then carry the exact preissued singleton once.

        Args:
            handle: Stable carrier key for the exact launch.
            launch: Strict carrier launch envelope for the issued singleton.
            isolated_context: Exact prepared UTF-8 bytes from the native Store.
            permit_until: UTC cutoff supplied by the scope authorizer.
        Returns:
            Current provider observation when one exists.
        Raises:
            CarrierError: Scope, authority, operational limits, provider readiness
                or receipt integrity fails.
        """
        launch = deepcopy(validate("launch", launch))
        if handle != job_handle(launch) or type(permit_until) is not int:
            raise CarrierError("NATIVE_HANDLE_MISMATCH")
        self._authorize(launch, "jai_dispatch", prospective=True)
        with native._driver_lock(self._directory):
            previous = self._read(self._intent)
            if previous is not None:
                row = self._record(handle)
                if row is None:
                    raise CarrierError("NATIVE_INVOCATION_ALREADY_BOUND")
                self._bind(launch, isolated_context)
                return self._observation(row)
            state, physical = self._session._invocation(self._invocation)
            if self._prior_receipt_exists() or physical["state"] not in {"issued", "prepared"}:
                raise CarrierError("NATIVE_INVOCATION_ALREADY_BOUND")
            if launch["attempt"] != self._limits.attempt(state, physical):
                raise CarrierError("NATIVE_ATTEMPT_MISMATCH")
            prepared = self._bind(launch, isolated_context)
            cutoff = min(permit_until, launch["deadline"], self._lease(launch))
            allowance = self._session.local_budget_status(self._ref)
            if (self._clock() >= cutoff or allowance is None or not allowance["applicable"]
                    or allowance["remaining_ms"] <= 0 or allowance["reworks_used"] > self._max_reworks):
                raise CarrierError("NATIVE_ALLOWANCE_EXHAUSTED")
            row = {"handle": handle, "launch": launch, "host_sha256": self._binding_pin(),
                   "cutoff": cutoff, "prompt_id": prepared["host_delivery"]["prompt_blob_id"]}
            deadline = time.monotonic() + max(0, cutoff - self._clock())
            if self._api_accounting is not None:
                now = self._clock()
                cutoff = min(cutoff, now + 300, (now // 86_400 + 1) * 86_400)
                row["cutoff"] = cutoff
                deadline = time.monotonic() + max(0, cutoff - now)
            with self._launch_peer(deadline) as rpc:
                if self._clock() >= cutoff:
                    raise CarrierError("NATIVE_ALLOWANCE_EXHAUSTED")
                native._save(self._intent, row | {"intent_sha256": _digest(row)})
                if self._api_accounting is not None:
                    # A crash during reservation or intent claim can recover the
                    # original carrier intent without sending any new request.
                    def authorize_budget(budget):
                        self._authorize(launch, "jai_dispatch", budget=budget)

                    self._api_accounting.reserve(launch, self._context, authorize_budget)
                    claimed = self._api_accounting.claim(launch, self._context, authorize_budget, lease_until=cutoff)
                    if claimed != cutoff:
                        raise CarrierError("API_ACCOUNTING_CUTOFF_MISMATCH")
                self._drive(row, deadline=deadline, recovery_only=False, prepared=prepared, rpc=rpc)
            return self._observation(row)

    def _no_dispatch_proof(self, row, receipt):
        _, physical = self._session._invocation(self._invocation)
        if physical["state"] in {"issued", "prepared"}:
            return None
        if (physical["state"] != "cancelled" or physical.get("handle") is not None
                or physical.get("capture_blob_id") != lc.blob(operator.canonical(receipt["capture"]))):
            raise CarrierError(_INTEGRITY)
        return {"handle": row["handle"], "launch_sha256": document_digest("launch", row["launch"]),
                "evidence_sha256": _digest({"intent": row, "receipt": receipt}),
                "reason": receipt["capture"]["reason"]}

    def _recover_no_dispatch(self, row):
        receipt = self._native_receipt(row)
        if receipt is None and "local_stop" in row:
            status = self._session.status(self._invocation)
            if (self._prior_receipt_exists() or status["handle"] is not None
                    or status["state"] not in {"issued", "prepared"}):
                raise CarrierError(_INTEGRITY)
            local = {"invocation": self._invocation, "prompt_id": row["prompt_id"],
                     "scope_binding": row["handle"], **self._receipt_version()}
            self._record_no_dispatch(local, row["local_stop"])
            receipt = self._native_receipt(row)
        if "local_stop" in row and (receipt is None or receipt["stage"] != "not-dispatched"
                                     or receipt["capture"]["reason"] != row["local_stop"]):
            raise CarrierError(_INTEGRITY)
        if receipt is None or receipt["stage"] != "not-dispatched":
            return None
        proof = self._no_dispatch_proof(row, receipt)
        if proof is not None:
            return proof
        self._replay_no_dispatch(receipt)
        return self._no_dispatch_proof(row, receipt)

    @contextmanager
    def _no_dispatch_lock(self):
        with ExitStack() as stack:
            try:
                stack.enter_context(native._driver_lock(self._directory))
            except lc.ERROR as error:
                if error.code == "P_HEAD":
                    raise CarrierError(_DRIVER_BUSY) from None
                raise
            yield

    def confirmed_no_dispatch(self, handle: str) -> dict | None:
        """Verify or replay a durable local stop without opening the provider peer.

        Args:
            handle: Stable key of the exact authorized job and launch.
        Returns:
            Local evidence pinned to the intent, carrier receipt and verified
            native stop. Missing or potentially dispatched work returns None.
        Raises:
            CarrierError: Current authorization or exact receipt binding fails.
        """
        row = self._record(handle)
        if row is None:
            return None
        self._authorize(row["launch"], "jai_job_status")
        receipt = self._native_receipt(row)
        if "local_stop" not in row and (receipt is None or receipt["stage"] != "not-dispatched"):
            return None
        if receipt is not None and receipt["stage"] == "not-dispatched":
            proof = self._no_dispatch_proof(row, receipt)
            if proof is not None:
                return proof
        with self._no_dispatch_lock():
            current = self._record(handle)
            if current != row:
                raise CarrierError(_INTEGRITY)
            self._authorize(row["launch"], "jai_job_status")
            return self._recover_no_dispatch(row)

    @contextmanager
    def unbound_recovery(self):
        """Lock this exact driver and expose local stop verification to the host.

        Yields:
            A callback that returns the exact local stop proof or None when
            dispatch cannot be ruled out. The host calls it while holding the
            exact unbound reservation stable, after authorized cancellation
            or expiry recovery. It never opens a peer.
        Raises:
            CarrierError: The native driver is busy or local state is invalid.
        """
        def confirm():
            if self._read(self._intent) is not None or self._prior_receipt_exists():
                return None
            _, physical = self._session._invocation(self._invocation)
            if physical.get("handle") is not None or "started_at_ms" in physical:
                return None
            capture = {"state": "not-dispatched", "reason": "permission-ended"}
            capture_id = lc.blob(operator.canonical(capture))
            if physical["state"] in {"issued", "prepared"}:
                self._session.stop(self._invocation, capture)
                _, physical = self._session._invocation(self._invocation)
            if physical["state"] != "cancelled" or physical.get("capture_blob_id") != capture_id:
                return None
            return {"invocation_sha256": self.invocation_sha256(), "capture_blob_id": capture_id,
                    "reason": capture["reason"]}

        with self._no_dispatch_lock():
            yield confirm

    def abandon_unstarted(self, launch: dict, *, fence: Callable[[], JobLease]) -> dict | None:
        """Cancel an exact leased launch before its ordinary durable dispatch intent.

        Args:
            launch: Original persisted launch envelope resolved by the host.
            fence: Trusted daemon callback that durably revokes the exact lease.
        Returns:
            Exact local no-dispatch evidence, or None when an older attempt
            lacks conclusive no-dispatch evidence and must be reconciled.
        Raises:
            CarrierError: Current cancellation authorization or exact scope fails.
        """
        launch = deepcopy(validate("launch", launch))
        self._authorize(launch, "jai_cancel_job")
        self._job_state(launch, fence())
        handle = job_handle(launch)
        with self._no_dispatch_lock():
            self._authorize(launch, "jai_cancel_job")
            if self._read(self._intent) is not None:
                previous = self._record(handle)
                if previous is None:
                    raise CarrierError("NATIVE_INVOCATION_ALREADY_BOUND")
                return self._recover_no_dispatch(previous)
            fenced = self._job_state(launch, self._read_job())
            status = self._session.status(self._invocation)
            if (not fenced["reconcile_required"] or self._prior_receipt_exists() or status["handle"] is not None
                    or status["state"] not in {"issued", "prepared"}):
                return None
            prepared = self._prepared()
            self._bind(launch, self._prompt(prepared))
            row = {"handle": handle, "launch": launch, "host_sha256": self._binding_pin(),
                   "cutoff": launch["deadline"], "prompt_id": prepared["host_delivery"]["prompt_blob_id"],
                   "local_stop": "permission-ended"}
            # Only this intent can close a pre-intent cancellation after a crash.
            # An ordinary launch intent with a missing receipt stays unresolved.
            native._save(self._intent, row | {"intent_sha256": _digest(row)})
            return self._recover_no_dispatch(row)

    def admission_claim(self, physical, handle):
        """Check whether an exact pre-process claim may retain dispatch permission.

        Args:
            physical: Current verified native invocation state.
            handle: Stable scoped handle of the original launch.
        Returns:
            False for the App Server protocol, which has no pre-process native claim.
        """
        return False

    def requires_reconciliation(self, handle):
        """Return whether the carrier has explicit durable ambiguity to fence locally.

        Args:
            handle: Stable scoped handle within this native job.
        Returns:
            False for the existing recoverable App Server protocol.
        """
        return False

    def status(self, handle: str) -> dict | None:
        """Read a scoped observation without opening a provider connection.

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
        observation = self._observation(row, report_unavailable=False)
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
                self._drive(row, deadline=time.monotonic() + 30, recovery_only=True)
                observation = self._observation(row)
            return observation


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
