# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Validate revision 4.4 offline qualification scopes and trusted receipt shapes."""

from hashlib import sha256
import re

from ir import encode

_SCOPE = "jai-web-qualification-scope/1"
_COMPLETION = "jai-web-scoped-completion/1"
_DIGEST = re.compile(r"[0-9a-f]{64}")
_IDENTITY = {"schema_version": _SCOPE, "profile": "B0", "host": "chatgpt", "surface": "work",
             "auth_mode": "private-tunnel-single-user"}
_PRODUCT_PINS = {"source_sha256", "runtime_sha256", "tool_schema_sha256", "policy_sha256"}
_DISTRIBUTION_PINS = {"product_scope_sha256", "artifact_sha256"}
_LIMITATIONS = frozenset({"chatgpt_write_discovery", "chatgpt_write_invocation", "host_write_approval_interface",
                          "remote_lifecycle_update", "exact_zip_import", "exact_zip_attachment"})
_RECEIPTS = {
    "mcp-host-support": ("PRODUCT", {"read_host", "local_delta", "native_authority", "owner_decision", "compatibility"}),
    "mcp-production": ("DISTRIBUTION", {"product", "archive_packaging", "mcp_transport", "native_authority",
                                      "distribution_verification"}),
    "installer-verification": ("DISTRIBUTION", {"distribution", "installer_verification"}),
}


def _digests(document, fields):
    return all(isinstance(document[key], str) and _DIGEST.fullmatch(document[key]) for key in fields)


def validate_scope(scope):
    """Return the canonical digest of an exact B0 product or Linux distribution scope.

    Args:
        scope: Decoded scope object. Distribution links to the product scope
            that already pins runtime, policy and the serving contract.
    Raises:
        ValueError: The scope has an unsupported identity, field or value.
    """
    if type(scope) is not dict:
        raise ValueError("invalid qualification scope")
    kind = scope.get("kind")
    if kind == "PRODUCT":
        fixed, pins = _IDENTITY | {"kind": "PRODUCT"}, _PRODUCT_PINS
    elif kind == "DISTRIBUTION":
        fixed = _IDENTITY | {"kind": "DISTRIBUTION", "platform": "linux", "install_scope": "local-offline-export"}
        pins = _DISTRIBUTION_PINS
    else:
        raise ValueError("unsupported offline qualification scope")
    if scope.keys() != fixed.keys() | pins or any(scope[key] != value for key, value in fixed.items()) or not _digests(scope, pins):
        raise ValueError("invalid qualification scope identity")
    return sha256(encode(scope)).hexdigest()


def validate_completion(record):
    """Return the canonical digest of a typed offline acceptance receipt.

    Args:
        record: Decoded receipt with exact evidence references and limitations.
            The caller must independently verify provenance and referenced evidence.
    Raises:
        ValueError: The receipt shape, scope or evidence references are invalid.
    """
    fixed = {"schema_version": _COMPLETION, "dag_revision": 4, "status": "PASS",
             "acceptance_route": "COMPOSITIONAL"}
    if (type(record) is not dict or record.keys() != fixed.keys() | {"scope", "task_id", "witnesses", "limitations"}
            or any(record[key] != value for key, value in fixed.items()) or type(record["dag_revision"]) is not int
            or type(record["task_id"]) is not str
            or record["task_id"] not in _RECEIPTS):
        raise ValueError("invalid scoped completion")
    validate_scope(record["scope"])
    kind, expected = _RECEIPTS[record["task_id"]]
    witnesses = record["witnesses"]
    if (record["scope"]["kind"] != kind or type(witnesses) is not dict or witnesses.keys() != expected
            or not _digests(witnesses, expected) or record["limitations"] != dict.fromkeys(_LIMITATIONS, "NOT_OBSERVED")):
        raise ValueError("invalid scoped completion witnesses or limitations")
    return sha256(encode(record)).hexdigest()
