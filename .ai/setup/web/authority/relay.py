# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Relay signed native public receipts from an authorized daemon transport."""

from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import stat
import tempfile
import uuid

from daemon.native import NativeBinding, NativeBridge, NativeViewError


_DIGEST = re.compile(r"[0-9a-f]{64}", flags=re.ASCII)
_MAX_RECEIPT_BYTES = 8192


def _digest(value):
    return type(value) is str and _DIGEST.fullmatch(value) is not None


def _handle(value):
    try:
        return type(value) is str and str(uuid.UUID(value)) == value
    except ValueError:
        return False


def _fail(code, reason):
    raise NativeViewError(code, reason)


@dataclass(frozen=True)
class ReceiptGrant:
    """Protected opt-in to relay one native purpose within an existing binding.

    The supervisor pins the exact protected public keyring bytes. The grant
    licenses public receipt transport within the binding's existing object
    scope. A live signature from the enrolled purpose key supplies authority.
    """

    binding: NativeBinding
    purpose: str
    trust_sha256: str


class ReceiptRelay:
    """Apply approved receipts using native binding and the sole Fabric writer.

    The host must isolate this runtime, native root and keyrings from model
    execution. The signer remains external. Quiesce relays and other native
    writers during trust administration. The relay lock in the existing native
    root serializes validation, binding and submission across its callers.
    """

    def __init__(self, native: NativeBridge, grants: tuple[ReceiptGrant, ...]):
        """Bind existing native ownership and explicit purpose-specific public pins.

        Args:
            native: Existing local daemon native bridge over a protected Fabric root.
            grants: Trusted exact bindings and purposes allowed to relay receipts.
        Raises:
            ValueError: Ambiguous enrollment, invalid pins or unexpected runtime.
        """
        if not isinstance(native, NativeBridge) or not grants:
            raise ValueError("An existing protected bridge and purpose grant are required")
        import governed_delivery
        import governed_layered

        runtime = Path(native._runtime.__file__).resolve().parent
        if any(Path(module.__file__).resolve().parent != runtime
               for module in (governed_delivery, governed_layered)):
            raise ValueError("Unexpected native receipt verifier or binder")
        self._native = native
        self._wire = governed_delivery
        self._bind = governed_layered.bind_human
        self._operator = native._operator
        self._runtime = native._runtime
        self._grants = {}
        self._lock = native._root / ".authority-relay"
        for grant in grants:
            if (not isinstance(grant, ReceiptGrant) or grant.purpose not in self._operator.GOVERNED_ACTIONS
                    or not _digest(grant.trust_sha256)):
                raise ValueError("Invalid purpose-specific receipt grant")
            native._require_binding(grant.binding)
            key = (grant.binding.engagement, grant.purpose)
            if key in self._grants:
                raise ValueError("Ambiguous receipt grant")
            self._grants[key] = grant.trust_sha256

    def binding(self, tenant, subject, engagement):
        """Resolve the existing native binding for trusted transport identities.

        Args:
            tenant: Tenant from the existing transport authenticator.
            subject: Subject from the existing transport authenticator.
            engagement: Requested service engagement identifier.
        Returns:
            The enrolled native binding, or None if absent or no relay grant exists.
        """
        binding = self._native.binding(tenant, subject, engagement)
        if binding is None or all((engagement, purpose) not in self._grants
                                  for purpose in self._operator.GOVERNED_ACTIONS):
            return None
        return binding

    def submit(self, binding, handle, expected_head, receipt, authorize):
        """Verify public proof, reauthorize transport, then bind and apply in Fabric.

        Args:
            binding: Exact existing bridge object for the authenticated caller.
            handle: Opaque native package UUID previously prepared on the host.
            expected_head: Exact original predecessor of that prepared package.
            receipt: Bounded public native receipt object.
            authorize: Trusted server callback accepting (purpose, native request,
                receipt, replay). It must return True to allow this relay attempt
                or raise a redacted NativeViewError. It never grants signing authority.
        Returns:
            Bounded applied, already_applied, or denied status and native head.
        Raises:
            NativeViewError: Ownership, state, receipt, trust or transport policy
                cannot be verified. No new effect on rejected or replayed attempts.
        """
        self._native._require_binding(binding)
        try:
            if not _handle(handle) or not _digest(expected_head):
                _fail("INVALID_INPUT", "INVALID_NATIVE_RECEIPT_TARGET")
            public = self._public(receipt)
            self._native._validate_root()
            with self._runtime.store_lock(self._lock, wait=True):
                store = self._native._stores[binding.engagement]
                with self._operator.regular_descriptor(store.path, os.O_RDONLY | os.O_NONBLOCK) as fd:
                    ledger = os.fstat(fd)
                    if ledger.st_uid != os.geteuid() or ledger.st_mode & 0o022:
                        _fail("INTEGRITY_FAILURE", "NATIVE_LEDGER_CUSTODY_UNVERIFIED")
                with self._native._state(binding) as state:
                    return self._submit(binding, state, handle, expected_head, public, authorize)
        except NativeViewError:
            raise
        except self._runtime.ERROR as error:
            code = "JOB_PENDING" if error.code == "P_HEAD" else "INTEGRITY_FAILURE"
            _fail(code, "NATIVE_RECEIPT_STATE_UNAVAILABLE")
        except (OSError, ValueError, TypeError, KeyError, RecursionError):
            _fail("INTEGRITY_FAILURE", "NATIVE_RECEIPT_STATE_UNAVAILABLE")

    def _public(self, receipt):
        try:
            if (type(receipt) is not dict or receipt.get("performed") is not False
                    or receipt.get("outputs") != [] or type(receipt.get("accepted")) is not bool):
                raise ValueError
            raw = self._operator.canonical(receipt)
            if len(raw) > _MAX_RECEIPT_BYTES:
                raise ValueError
            return json.loads(raw)
        except (ValueError, TypeError, RecursionError):
            _fail("INVALID_INPUT", "INVALID_PUBLIC_RECEIPT")

    def _read_owned(self, path):
        info = path.lstat()
        if (not stat.S_ISREG(info.st_mode) or info.st_uid not in {0, os.geteuid()}
                or info.st_mode & 0o022):
            _fail("INTEGRITY_FAILURE", "NATIVE_RECEIPT_FILE_UNPROTECTED")
        return self._operator.regular(path)

    def _package(self, binding, store, handle):
        root = store.path.parent / (binding.native_id + ".human")
        package = root / handle
        try:
            self._native._validate_directory(root)
            self._native._validate_directory(package)
        except FileNotFoundError:
            _fail("NOT_FOUND", "NATIVE_RECEIPT_TARGET_NOT_FOUND")
        raw = self._read_owned(package / "request.json")
        request = json.loads(raw)
        self._operator.validate(request, live=False)
        intent = request["parameters"]["intent"]
        purpose = request["kind"]
        pinned = self._grants.get((binding.engagement, purpose))
        if (pinned is None or intent["scope"] != binding.scope
                or intent["engagement"] != binding.native_id):
            _fail("NOT_FOUND", "NATIVE_RECEIPT_TARGET_NOT_FOUND")
        message = self._runtime.loads(self._read_owned(package / "unsigned-message.json"))
        self._wire.validate(message)
        if (raw != self._operator.canonical(request)
                or request["target"] != str(store.path)
                or request["source"]["path"] != str(package / "intent.json")
                or request["source"]["sha256"] != self._operator.sha(self._read_owned(package / "intent.json"))
                or intent["delivery_request_id"] != handle
                or message["message_id"] != self._wire.message_id(message)
                or message["payload"]["authority_proof"] != self._runtime.ZERO
                or self._wire.action_descriptor(message, intent["policy_digest"]) != intent):
            _fail("INTEGRITY_FAILURE", "NATIVE_RECEIPT_PACKAGE_MISMATCH")
        return package, request, intent, pinned

    def _pin(self, purpose, expected):
        try:
            path = self._operator.trust_path(purpose)
            trusted = {0, os.geteuid()}
            for entry in (path, *path.parents):
                info = entry.lstat()
                sticky_tmp = entry == Path("/tmp") and stat.S_ISDIR(info.st_mode) and info.st_mode & stat.S_ISVTX
                if (info.st_uid not in trusted or stat.S_ISLNK(info.st_mode)
                        or (info.st_mode & 0o022 and not sticky_tmp)):
                    raise ValueError
            if self._operator.sha(self._operator.regular(path)) != expected:
                raise ValueError
        except (OSError, ValueError):
            _fail("BLOCKED_AUTHORITY", "NATIVE_TRUST_PIN_UNAVAILABLE")

    def _submit(self, binding, state, handle, expected_head, receipt, authorize):
        store = self._native._stores[binding.engagement]
        package, request, intent, pinned = self._package(binding, store, handle)
        if intent["expected_head"] != expected_head:
            _fail("STALE_REVISION", "NATIVE_RECEIPT_REVISION_CHANGED")
        purpose = request["kind"]
        proof = {"request": request, "receipt": receipt}
        key = (binding.scope, self._runtime.canonical(intent["origin"]).decode(), handle)
        committed = state.requests.get(key)
        if committed is not None:
            recorded = state.messages[committed["message_id"]]
            if recorded["payload"]["authority_proof"] != self._runtime.blob(self._operator.canonical(proof)):
                _fail("BLOCKED_AUTHORITY", "NATIVE_RECEIPT_REPLAY_CONFLICT")
            if authorize(purpose, request, receipt, True) is not True:
                _fail("FORBIDDEN", "RECEIPT_RELAY_NOT_AUTHORIZED")
            return {"status": "already_applied", "native_head": committed["receipt"]["after_head"]}
        if state.head != expected_head:
            _fail("STALE_REVISION", "NATIVE_RECEIPT_REVISION_CHANGED")
        self._pin(purpose, pinned)
        if not receipt["accepted"]:
            try:
                self._operator.validate_human_intent_request(request)
                self._operator.verify_receipt(request, receipt)
            except (ValueError, OSError, TypeError, KeyError):
                _fail("BLOCKED_AUTHORITY", "NATIVE_RECEIPT_NOT_VERIFIED")
            if authorize(purpose, request, receipt, False) is not True:
                _fail("FORBIDDEN", "RECEIPT_RELAY_NOT_AUTHORIZED")
            return {"status": "denied", "native_head": state.head}

        def verify_transport(native_request, public_receipt):
            if native_request != request or public_receipt != receipt:
                _fail("INTEGRITY_FAILURE", "NATIVE_RECEIPT_PACKAGE_MISMATCH")
            if authorize(purpose, native_request, public_receipt, False) is not True:
                _fail("FORBIDDEN", "RECEIPT_RELAY_NOT_AUTHORIZED")
            return True

        raw = self._operator.canonical(receipt)
        try:
            with tempfile.NamedTemporaryFile(dir=package) as source:
                source.write(raw)
                source.flush()
                bound = self._bind(package, source.name, authorize=verify_transport)
        except NativeViewError:
            raise
        except (ValueError, OSError, TypeError, KeyError):
            _fail("BLOCKED_AUTHORITY", "NATIVE_RECEIPT_BINDING_FAILED")
        submitted = store.submit(self._read_owned(Path(bound["message"])), self._read_owned(Path(bound["proof"])))
        if submitted["status"] in {"committed", "already_committed"}:
            status = "applied" if submitted["status"] == "committed" else "already_applied"
            return {"status": status, "native_head": submitted["receipt"]["after_head"]}
        if submitted["error"]["code"] == "P_INTEGRITY" and store._pending_path.exists():
            _fail("JOB_PENDING", "NATIVE_RECEIPT_STATE_UNAVAILABLE")
        if submitted["error"]["code"] == "P_HEAD":
            _fail("STALE_REVISION", "NATIVE_RECEIPT_REVISION_CHANGED")
        _fail("BLOCKED_AUTHORITY", "NATIVE_RECEIPT_APPLICATION_REJECTED")
