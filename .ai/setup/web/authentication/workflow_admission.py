# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Verify the machine administrator's current, exact workflow deployment approval."""

from contextlib import ExitStack
from dataclasses import dataclass
from hashlib import sha256
import os
from pathlib import Path
import stat

import ir
from authentication.config import PRIVATE_TUNNEL
from scoped_qualification import validate_completion

_APPROVAL = Path("/etc/jai/workflow-admission.json")
_GOVERNED_APPROVAL = Path("/etc/jai/governed-workflow-admission.json")
_REMOTE_READ_APPROVAL = Path("/etc/jai/remote-mcp-read-admission.json")
_REMOTE_WORKFLOW_APPROVAL = Path("/etc/jai/remote-mcp-workflow-admission.json")
_REMOTE_GOVERNED_APPROVAL = Path("/etc/jai/remote-mcp-governed-admission.json")
_LOCAL_READ_APPROVAL = Path("/etc/jai/local-mcp-read-admission.json")
_LOCAL_WORKFLOW_APPROVAL = Path("/etc/jai/local-mcp-workflow-admission.json")
_ADMIN_UID = 0


def _check_owner(info, *, directory):
    kind = stat.S_ISDIR if directory else stat.S_ISREG
    if (not kind(info.st_mode) or info.st_uid not in ({0, _ADMIN_UID} if directory else {_ADMIN_UID})
            or info.st_mode & 0o022
            or (not directory and info.st_nlink != 1)):
        raise ValueError("administrative approval path is not protected")


def _admin_bytes(path=None):
    path = _APPROVAL if path is None else path
    with ExitStack() as stack:
        directory = None
        for component in ("/", *path.parts[1:-1]):
            directory = os.open(component, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
            stack.callback(os.close, directory)
            _check_owner(os.fstat(directory), directory=True)
        fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        with os.fdopen(fd, "rb") as stream:
            _check_owner(os.fstat(stream.fileno()), directory=False)
            raw = stream.read(4097)
    if len(raw) > 4096:
        raise ValueError("administrative approval exceeds its size limit")
    return raw


def _sha(value):
    return sha256(ir.encode(value)).hexdigest()


def _stamp(path):
    info = path.lstat()
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def file_stamp(path):
    """Identify canonical local file ``path`` whose exact bytes were verified at startup."""
    if path.resolve(strict=True) != path:
        raise ValueError("admission sources require canonical file paths")
    return _stamp(path)


@dataclass(frozen=True)
class WorkflowAdmission:
    """In-process authorization from verified product evidence and local administrator approval."""

    scope_sha256: str
    approval_sha256: str
    approved_from: int
    approved_until: int
    files: tuple
    profile: str = "B0"
    qualification_sha256: str | None = None
    remote: bool = False
    local: bool = False
    carrier_kind: str = "native"

    def covers(self, scope, now):
        """Check exact assurance scope and exclusive approval window at UTC time ``now``."""
        return self.approved_from <= now < self.approved_until and _sha(scope) == self.scope_sha256

    def current(self, now):
        """Recheck approval, input pins and exclusive window at UTC time ``now``."""
        if not self.approved_from <= now < self.approved_until:
            return False
        try:
            raw = _approval_bytes(self.profile, self.remote, self.local)
            return (sha256(raw).hexdigest() == self.approval_sha256
                    and all(_stamp(path) == stamp for path, stamp in self.files))
        except (OSError, ValueError):
            return False


def verify_product(record, scope, runtime_sha256, tool_schema_sha256):
    """Match receipt ``record`` to serving ``scope``, ``runtime_sha256`` and ``tool_schema_sha256``."""
    digest = validate_completion(record)
    expected = {"kind": "PRODUCT", "profile": "B0", "host": "chatgpt", "surface": "work",
                "auth_mode": PRIVATE_TUNNEL, "source_sha256": scope["source"],
                "runtime_sha256": runtime_sha256, "tool_schema_sha256": tool_schema_sha256,
                "policy_sha256": scope["policy"]}
    if (record["task_id"] != "mcp-host-support" or record["status"] != "PASS"
            or record["acceptance_route"] != "COMPOSITIONAL"
            or any(record["scope"].get(key) != value for key, value in expected.items())):
        raise ValueError("qualification does not cover this workflow product")
    return digest


def deployment_digest(scope, *, config_sha256, product_sha256, binding_sha256):
    """Hash the deployment ``scope``, ``config_sha256``, ``product_sha256`` and ``binding_sha256``."""
    return _sha({"schema_version": "jai-web-workflow-deployment/1", "scope": scope,
                 "config_sha256": config_sha256, "product_sha256": product_sha256,
                 "binding_sha256": binding_sha256})


def _approval_bytes(profile, remote, local=False):
    if local:
        return _admin_bytes(_LOCAL_READ_APPROVAL if profile == "B-read" else _LOCAL_WORKFLOW_APPROVAL)
    if remote:
        if profile == "B1":
            return _admin_bytes(_REMOTE_GOVERNED_APPROVAL)
        return _admin_bytes(_REMOTE_READ_APPROVAL if profile == "B-read" else _REMOTE_WORKFLOW_APPROVAL)
    return _admin_bytes(_GOVERNED_APPROVAL) if profile == "B1" else _admin_bytes()


def admit(scope, target_sha256, product_sha256, access_sha256, *, files, now, listener_until, profile="B0",
          qualification_sha256=None, remote=False, local=False, carrier_kind="native"):
    """Load machine-admin approval for the exact target or raise on missing or invalid admission.

    Root provisioning is the human authority boundary. The attestation digest
    identifies the administrator's verified instance access/ingress evidence.
    Its underlying evidence and provider identifiers stay in operator custody.

    Args:
        scope: Exact assurance scope supplied by trusted listener bootstrap.
        target_sha256: Digest of the verified deployment configuration and binding.
        product_sha256: Digest of the applicable verified product qualification.
        access_sha256: Digest of the administrator's verified access boundary.
        files: Canonical files and their verified startup stamps.
        now: Trusted integral UTC time.
        listener_until: Exclusive end of the listener's approved operation.
        profile: Exact persistent or governed admission profile.
        qualification_sha256: Verified governed release qualification chain pin.
        remote: Use the independent OAuth connection admission anchor for the requested profile.
        local: Use the independent stdio process admission anchor for B-read or B0.
        carrier_kind: Exact independently qualified B1 route kind. API requires a qualification pin.
    """
    profiles = ("B-read", "B0") if local else ("B-read", "B0", "B1") if remote else ("B0", "B1")
    if remote and local or profile not in profiles:
        raise ValueError("unknown deployment approval profile")
    if qualification_sha256 is not None and (profile != "B1" or not isinstance(qualification_sha256, str)
            or len(qualification_sha256) != 64 or any(c not in "0123456789abcdef" for c in qualification_sha256)):
        raise ValueError("invalid governed qualification pin")
    governed = profile == "B1"
    if carrier_kind not in ("native", "api") or (carrier_kind == "api" and (not governed or qualification_sha256 is None)):
        raise ValueError("invalid qualified carrier kind")
    if remote and governed and qualification_sha256 is None:
        raise ValueError("remote governed deployment requires exact native qualification")
    raw = _approval_bytes(profile, remote, local)
    record = ir._decode(raw)
    version = ("jai-web-local-mcp-admission/1" if local else "jai-web-remote-governed-admission/1" if remote and governed
               else "jai-web-remote-mcp-admission/1" if remote else
               "jai-web-governed-admission/2" if qualification_sha256 is not None
               else "jai-web-governed-admission/1" if governed else "jai-web-workflow-admission/1")
    expected = {"schema_version": version, "deployment_sha256": target_sha256,
                "product_sha256": product_sha256, "access_boundary_sha256": access_sha256,
                "service_uid": os.geteuid(), "decision": "APPROVE"}
    if qualification_sha256 is not None:
        expected["qualification_sha256"] = qualification_sha256
    if carrier_kind == "api":
        expected["carrier_kind"] = "api"
    if remote or local:
        expected["profile"] = profile
    if type(record) is not dict:
        raise ValueError("invalid administrative approval")
    start, end = record.get("approved_from"), record.get("approved_until")
    if (set(record) != expected.keys() | {"approved_from", "approved_until"}
            or any(record[key] != value for key, value in expected.items())
            or type(record["service_uid"]) is not int or type(start) is not int or type(end) is not int
            or not 0 <= start <= now < listener_until <= end <= start + 86_400):
        raise ValueError("administrative approval is stale or scoped to a different deployment")
    admitted = WorkflowAdmission(_sha(scope), sha256(raw).hexdigest(), start, end, files, profile,
                                 qualification_sha256, remote, local, carrier_kind)
    if not admitted.current(now):
        raise ValueError("workflow deployment approval or inputs changed during startup")
    return admitted
