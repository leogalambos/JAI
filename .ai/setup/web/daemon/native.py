# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Read exact, authorized local Fabric state without a native mutation interface."""

from contextlib import contextmanager
from dataclasses import dataclass
import os
from pathlib import Path
import re
import stat
import sys


_VERSION = re.compile(r"[a-f0-9]{64}")
_RUNTIME_TOOLS = Path(__file__).resolve().parents[3] / "runtime/tools"


class NativeViewError(ValueError):
    """Report a stable service error code and reason without native diagnostic data."""

    def __init__(self, code: str, reason: str) -> None:
        """Record a service code and reason supplied by the bridge."""
        self.code = code
        self.reason = reason
        super().__init__(reason)


@dataclass(frozen=True)
class NativeBinding:
    """Describe one operator-enrolled native journal view.

    Attributes:
        tenant: Authenticated tenant identity.
        subject: Authenticated subject identity.
        engagement: Opaque daemon locator assigned by trusted configuration.
        native_id: Exact existing Fabric engagement identity.
        relative_ledger: Single relative journal filename in the bridge root.
        scope: Exact enrolled native use scope.
        verification_target: Optional immutable (logical ID, version ID) in that scope.
    """

    tenant: str
    subject: str
    engagement: str
    native_id: str
    relative_ledger: str
    scope: str
    verification_target: tuple[str, str] | None = None


def _bounded_identity(value, limit):
    return isinstance(value, str) and 0 < len(value) <= limit and value.isprintable()


def _journal_filename(name):
    return (isinstance(name, str) and name.endswith(".jsonl")
            and _bounded_identity(name.removesuffix(".jsonl"), 128)
            and name.removesuffix(".jsonl") not in {".", ".."}
            and not any(separator in name for separator in "/\\"))


def _validate_binding(binding):
    if not isinstance(binding, NativeBinding) or not all(
        _bounded_identity(value, 128)
        for value in (binding.tenant, binding.subject, binding.engagement, binding.native_id, binding.scope)
    ):
        raise ValueError("Invalid native enrollment identity")
    if not _journal_filename(binding.relative_ledger):
        raise ValueError("Native enrollment requires one bounded journal filename")
    if any(char in binding.native_id for char in "/\\") or binding.native_id in {".", ".."}:
        raise ValueError("Invalid native engagement identity")
    target = binding.verification_target
    if target is not None and (
        type(target) is not tuple or len(target) != 2 or not _bounded_identity(target[0], 256)
        or not isinstance(target[1], str) or not _VERSION.fullmatch(target[1])
    ):
        raise ValueError("Invalid exact native verification reference")


def _runtime():
    if str(_RUNTIME_TOOLS) not in sys.path:
        sys.path.append(str(_RUNTIME_TOOLS))
    import lifecycle
    import operator_actions

    for module in (lifecycle, operator_actions):
        if Path(module.__file__).resolve().parent != _RUNTIME_TOOLS:
            raise ValueError("Native runtime module is outside the package")
    return lifecycle, operator_actions


class NativeBridge:
    """Resolve enrolled native views over one explicit operator-owned directory.

    The service authenticates and evaluates policy before a read. Bindings
    confer access to this adapter only. Fabric still owns the verified state
    and all native writes, capture, authority, acceptance and release.
    """

    def __init__(self, root: Path, bindings: tuple[NativeBinding, ...]) -> None:
        """Bind an absolute, nonsymlink root and a unique set of native views.

        Args:
            root: Existing operator-owned directory without group/world write.
            bindings: Trusted and immutable identity-to-journal enrollments.
        Raises:
            ValueError: Invalid ownership, path, native package or enrollment.
            OSError: The configured directory is unavailable.
        """
        self._root = Path(root)
        self._validate_root()
        self._runtime, self._operator = _runtime()
        self._bindings = {}
        self._stores = {}
        ledgers = set()
        for binding in bindings:
            _validate_binding(binding)
            if binding.engagement in self._stores or binding.relative_ledger in ledgers:
                raise ValueError("Duplicate service engagement or native journal enrollment")
            key = (binding.tenant, binding.subject, binding.engagement)
            self._bindings[key] = binding
            ledgers.add(binding.relative_ledger)
            path = self._root / binding.relative_ledger
            self._stores[binding.engagement] = self._runtime.Store(path, binding.native_id)

    def _validate_root(self):
        if not self._root.is_absolute() or self._root.resolve(strict=True) != self._root:
            raise ValueError("Native root must be absolute and free of indirections")
        self._validate_directory(self._root)

    @staticmethod
    def _validate_directory(path):
        metadata = path.lstat()
        if not stat.S_ISDIR(metadata.st_mode) or metadata.st_uid != os.geteuid() or metadata.st_mode & 0o022:
            raise ValueError("Native directory must be controlled by the local operator")

    def binding(self, tenant: str, subject: str, engagement: str) -> NativeBinding | None:
        """Return the exact enrolled view for trusted identities, if present.

        Args:
            tenant: Tenant from the authenticated caller.
            subject: Subject from the authenticated caller.
            engagement: Opaque service engagement locator.
        Returns:
            A binding for that exact identity tuple, or None.
        """
        return self._bindings.get((tenant, subject, engagement))

    def _require_binding(self, binding):
        if not isinstance(binding, NativeBinding) or self.binding(
            binding.tenant, binding.subject, binding.engagement
        ) is not binding:
            raise NativeViewError("NOT_FOUND", "NATIVE_VIEW_NOT_FOUND")

    @contextmanager
    def _state(self, binding):
        self._require_binding(binding)
        store = self._stores[binding.engagement]
        try:
            self._validate_root()
            # Validate the file type before native Store.read can open the path.
            # The operator owns this directory tree and never exposes it to callers.
            with self._operator.regular_descriptor(store.path, os.O_RDONLY | os.O_NONBLOCK):
                pass
            try:
                self._validate_directory(store.material)
            except FileNotFoundError:
                pass
            sentinel = store.path.with_name(store.path.name + ".lock")
            try:
                with self._operator.regular_descriptor(sentinel, os.O_RDONLY | os.O_NONBLOCK):
                    pass
            except FileNotFoundError:
                pass
            # Store.read borrows this thread's existing native shared lock. A
            # daemon request can return promptly when a native writer has it.
            with self._runtime.store_lock(store.path, shared=True):
                pending = store.path.with_name(store.path.name + ".append-pending")
                if os.path.lexists(pending):
                    raise NativeViewError("JOB_PENDING", "NATIVE_APPEND_REQUIRES_RECONCILIATION")
                state = store.read()
            if not state.initialized or not any(scope == binding.scope for scope, _ in state.sources):
                raise NativeViewError("INTEGRITY_FAILURE", "NATIVE_SCOPE_NOT_VERIFIED")
            yield state
        except NativeViewError:
            raise
        except self._runtime.ERROR as error:
            if error.code == "P_HEAD":
                raise NativeViewError("JOB_PENDING", "NATIVE_JOURNAL_BUSY") from None
            raise NativeViewError("INTEGRITY_FAILURE", "NATIVE_VIEW_INTEGRITY_FAILURE") from None
        except (OSError, ValueError, KeyError, TypeError):
            raise NativeViewError("INTEGRITY_FAILURE", "NATIVE_VIEW_INTEGRITY_FAILURE") from None

    def status(self, binding: NativeBinding) -> dict:
        """Read a bounded scoped readiness summary at the verified native head.

        Args:
            binding: Exact binding obtained from the authenticated tuple.
        Returns:
            Native identity, scope, head and counts produced from actual readiness.
        Raises:
            NativeViewError: Unknown binding, active writer, unresolved append
                intent or unavailable verified state.
        """
        with self._state(binding) as state:
            readiness = state.readiness(binding.scope)
            counts = {phase: sum(item["phase"] == phase for item in readiness) for phase in ("selection", "work")}
            counts["waiting"] = len(readiness) - sum(counts.values())
            return {"native_engagement": state.engagement, "native_scope": binding.scope,
                    "native_head": state.head, "assignment_counts": counts}

    def verify(self, binding: NativeBinding) -> dict:
        """Assess the enrolled exact native output with the native evaluator.

        Args:
            binding: Binding whose optional exact output was enrolled by the operator.
        Returns:
            Native head, scoped subject reference and bounded eligibility facts.
        Raises:
            NativeViewError: Unknown binding, unavailable target, busy journal or
                unverifiable native state.
        """
        self._require_binding(binding)
        if binding.verification_target is None:
            raise NativeViewError("UNSUPPORTED_CAPABILITY", "NATIVE_VERIFICATION_TARGET_UNAVAILABLE")
        logical_id, version_id = binding.verification_target
        reference = {"engagement": binding.native_id, "scope": binding.scope,
                     "logical_id": logical_id, "version_id": version_id}
        with self._state(binding) as state:
            basis = state.evaluate(reference, binding.scope)
            return {"native_head": state.head, "subject": reference,
                    "eligibility": {key: basis[key] for key in ("qualified", "accepted", "release_eligible")}}
