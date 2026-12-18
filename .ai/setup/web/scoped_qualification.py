# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Validate offline qualification scopes and trusted receipt shapes."""

from hashlib import sha256
import re

from ir import encode

_SCOPE = "jai-web-qualification-scope/1"
_COMPLETION = "jai-web-scoped-completion/1"
_GOVERNED_SCOPE = "jai-web-qualification-scope/2"
_GOVERNED_COMPLETION = "jai-web-scoped-completion/2"
_DIGEST = re.compile(r"[0-9a-f]{64}")
_IDENTITY = {"schema_version": _SCOPE, "profile": "B0", "host": "chatgpt", "surface": "work",
             "auth_mode": "private-tunnel-single-user"}
_PRODUCT_PINS = {"source_sha256", "runtime_sha256", "tool_schema_sha256", "policy_sha256"}
_DISTRIBUTION_PINS = {"product_scope_sha256", "artifact_sha256"}
_GOVERNED_PRODUCT_PINS = _PRODUCT_PINS | {"dependency_sha256", "ingress_sha256", "host_eligibility_sha256"}
_LIMITATIONS = frozenset({"chatgpt_write_discovery", "chatgpt_write_invocation", "host_write_approval_interface",
                          "remote_lifecycle_update", "exact_zip_import", "exact_zip_attachment"})
_RECEIPTS = {
    "mcp-host-support": ("PRODUCT", {"read_host", "local_delta", "native_authority", "owner_decision", "compatibility"}),
    "mcp-production": ("DISTRIBUTION", {"product", "archive_packaging", "mcp_transport", "native_authority",
                                      "distribution_verification"}),
    "installer-verification": ("DISTRIBUTION", {"distribution", "installer_verification"}),
}
GOVERNED_LIMITATIONS = frozenset({"governed_tool_discovery", "governed_tool_invocation",
                                 "host_approval_interface", "remote_handoff", "exact_zip_import",
                                 "exact_zip_attachment"})
_GOVERNED_RECEIPTS = _RECEIPTS | {
    "mcp-host-support": ("PRODUCT", _RECEIPTS["mcp-host-support"][1] | {"sdk_inspector", "persistent_workflow_parity"}),
    "native-carrier": ("PRODUCT", {"author_capture", "reviewer_capture", "native_validation", "bounded_carrier"}),
    "trusted-admission": ("PRODUCT", {"native_carrier", "mcp_transport", "native_authority",
                                      "native_acceptance", "native_release", "authority_parity",
                                      "trusted_integration"}),
}


def _digests(document, fields):
    return all(isinstance(document[key], str) and _DIGEST.fullmatch(document[key]) for key in fields)


def validate_scope(scope):
    """Return the canonical digest of an exact product or Linux distribution scope.

    Args:
        scope: Decoded scope object. Distribution links to the product scope
            that already pins runtime, policy and the serving contract.
    Raises:
        ValueError: The scope has an unsupported identity, field or value.
    """
    if type(scope) is not dict:
        raise ValueError("invalid qualification scope")
    kind = scope.get("kind")
    governed = scope.get("schema_version") == _GOVERNED_SCOPE
    identity = _IDENTITY | {"schema_version": _GOVERNED_SCOPE, "profile": "B1", "platform": "linux"} if governed else _IDENTITY
    if kind == "PRODUCT":
        fixed, pins = identity | {"kind": "PRODUCT"}, _GOVERNED_PRODUCT_PINS if governed else _PRODUCT_PINS
    elif kind == "DISTRIBUTION":
        fixed = identity | {"kind": "DISTRIBUTION", "platform": "linux", "install_scope": "local-offline-export"}
        pins = _DISTRIBUTION_PINS | {"binding_contract_sha256"} if governed else _DISTRIBUTION_PINS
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
    governed = type(record) is dict and record.get("schema_version") == _GOVERNED_COMPLETION
    receipts = _GOVERNED_RECEIPTS if governed else _RECEIPTS
    fixed = {"schema_version": _GOVERNED_COMPLETION if governed else _COMPLETION, "dag_revision": 4, "status": "PASS",
             "acceptance_route": "COMPOSITIONAL"}
    if (type(record) is not dict or record.keys() != fixed.keys() | {"scope", "task_id", "witnesses", "limitations"}
            or any(record[key] != value for key, value in fixed.items()) or type(record["dag_revision"]) is not int
            or type(record["task_id"]) is not str
            or record["task_id"] not in receipts):
        raise ValueError("invalid scoped completion")
    validate_scope(record["scope"])
    kind, expected = receipts[record["task_id"]]
    witnesses = record["witnesses"]
    limitations = GOVERNED_LIMITATIONS if governed else _LIMITATIONS
    if (record["scope"]["kind"] != kind or record["scope"]["profile"] != ("B1" if governed else "B0")
            or type(witnesses) is not dict or witnesses.keys() != expected
            or not _digests(witnesses, expected) or record["limitations"] != dict.fromkeys(limitations, "NOT_OBSERVED")):
        raise ValueError("invalid scoped completion witnesses or limitations")
    if governed and record["task_id"] == "native-carrier" and witnesses["author_capture"] == witnesses["reviewer_capture"]:
        raise ValueError("governed qualification requires distinct author and reviewer captures")
    if governed and record["task_id"] == "trusted-admission" and len({
            witnesses["native_authority"], witnesses["native_acceptance"], witnesses["native_release"]}) != 3:
        raise ValueError("governed authority witnesses require distinct native purposes")
    return sha256(encode(record)).hexdigest()


def validate_remote_product(record, expected_scope, *, carrier_kind="native"):
    """Validate separately accepted documented and locally tested MCP product evidence.

    The administrator must verify evidence provenance before approving a deployment.
    A legacy provider-specific completion cannot substitute for this receipt.

    Args:
        record: Decoded remote MCP product acceptance receipt.
        expected_scope: Server-calculated exact provider, profile and product pins.
        carrier_kind: Exact independently qualified B1 carrier route kind.
    Returns:
        Canonical receipt SHA-256 digest.
    Raises:
        ValueError: Invalid receipt or mismatch with the serving profile.
    """
    scope_fields = _PRODUCT_PINS | {"kind", "profile", "host", "surface", "auth_mode"}
    if (type(expected_scope) is not dict or expected_scope.keys() != scope_fields
            or expected_scope["kind"] != "PRODUCT" or expected_scope["profile"] not in ("B-read", "B0", "B1")
            or expected_scope["auth_mode"] != "oauth" or not _digests(expected_scope, _PRODUCT_PINS)):
        raise ValueError("invalid remote MCP product scope")
    fixed = {"schema_version": "jai-web-remote-mcp-product/1", "status": "PASS",
             "acceptance_route": "COMPOSITIONAL", "provider_compatibility": "DOCUMENTED",
             "provider_observation": "NOT_OBSERVED"}
    witnesses = {"provider_documentation", "local_delta", "reused_common", "owner_decision"}
    if expected_scope["profile"] in ("B0", "B1"):
        witnesses.add("native_authority")
    if carrier_kind == "api" and expected_scope["profile"] == "B1":
        fixed.update(schema_version="jai-web-remote-mcp-product/2", carrier_kind="api")
        witnesses.update({"governed_product", "api_carrier"})
    elif carrier_kind == "native" and expected_scope["profile"] == "B1":
        witnesses.update({"governed_product", "native_carrier"})
    elif carrier_kind != "native":
        raise ValueError("unsupported remote product carrier kind")
    if (type(record) is not dict or record.keys() != fixed.keys() | {"scope", "witnesses"}
            or any(record[key] != value for key, value in fixed.items())
            or record["scope"] != expected_scope or type(record["witnesses"]) is not dict
            or record["witnesses"].keys() != witnesses or not _digests(record["witnesses"], witnesses)):
        raise ValueError("qualification does not cover this remote MCP product")
    return sha256(encode(record)).hexdigest()


def validate_carrier_route(record, *, provider, configuration_sha256, carrier_sha256, native_carrier_sha256):
    """Bind accepted native capture evidence to one configured execution route.

    The administrator verifies the underlying actual capture witnesses before
    approving the exact deployment. Client compatibility is scoped separately.

    Args:
        record: Independently accepted route evidence record.
        provider: Canonical configured native execution provider.
        configuration_sha256: Digest of exact deployment carrier settings.
        carrier_sha256: Digest of the authorized carrier capability declaration.
        native_carrier_sha256: Digest of the accepted actual capture receipt.
    """
    expected = {"schema_version": "jai-web-native-carrier-route/1", "provider": provider,
                "configuration_sha256": configuration_sha256, "carrier_sha256": carrier_sha256,
                "native_carrier_sha256": native_carrier_sha256, "provider_observation": "LIVE_VERIFIED"}
    pins = {"configuration_sha256", "carrier_sha256", "native_carrier_sha256"}
    if record != expected or provider not in ("codex", "claude") or not _digests(expected, pins):
        raise ValueError("exact observed native carrier route required")
    return sha256(encode(record)).hexdigest()


def validate_api_carrier_route(record, *, configuration_sha256, carrier_sha256, runtime_sha256,
                               source_sha256, policy_sha256, tool_schema_sha256, now, listener_until, remote,
                               provider="openai-api"):
    """Require independent API qualification for the exact configured route.

    Args:
        record: Independently accepted route declaration, with evidence kept by the owner.
        configuration_sha256: Digest of exact deployment carrier and limit settings.
        carrier_sha256: Digest of the authorized API capability declaration.
        runtime_sha256: Digest of exact serving runtime.
        source_sha256: Exact canonical product source digest.
        policy_sha256: Exact applicable policy digest.
        tool_schema_sha256: Digest of the common governed MCP contract.
        now: UTC seconds from the operator clock.
        listener_until: Exclusive end of the listener's approved operation.
        remote: True for an OAuth connection without a bound distribution artifact.
        provider: Canonical configured API provider (OpenAI or Anthropic).
    Returns:
        Canonical receipt digest, after structural and identity validation.
    Raises:
        ValueError: Unobserved execution, missing witness or mismatched route.
    """
    if provider not in ("openai-api", "anthropic-api"):
        raise ValueError("unsupported API carrier route")
    expected = {"schema_version": "jai-web-api-carrier-route/1", "provider": provider,
                "status": "PASS", "provider_observation": "LIVE_VERIFIED",
                "configuration_sha256": configuration_sha256, "carrier_sha256": carrier_sha256,
                "runtime_sha256": runtime_sha256, "source_sha256": source_sha256,
                "policy_sha256": policy_sha256, "tool_schema_sha256": tool_schema_sha256}
    pins = {"configuration_sha256", "carrier_sha256", "runtime_sha256", "source_sha256",
            "policy_sha256", "tool_schema_sha256"}
    witnesses = {"api_carrier", "governed_service", "capability_declaration", "author_capture",
                 "reviewer_capture", "bounded_execution", "authority_parity", "local_delta", "mcp_transport"}
    if (type(record) is not dict or set(record) != set(expected) | {"witnesses", "distribution", "verified_at", "expires_at"}
            or any(record[key] != value for key, value in expected.items()) or not _digests(expected, pins)
            or type(record["witnesses"]) is not dict or set(record["witnesses"]) != witnesses
            or not _digests(record["witnesses"], witnesses)
            or record["witnesses"]["author_capture"] == record["witnesses"]["reviewer_capture"]
            or type(record["verified_at"]) is not int or type(record["expires_at"]) is not int
            or not record["verified_at"] <= now < listener_until <= record["expires_at"]):
        raise ValueError("exact current independently observed API carrier route required")
    distribution = record["distribution"]
    distribution_pins = {"artifact_sha256", "binding_contract_sha256"}
    if (remote and distribution is not None or not remote and (type(distribution) is not dict
            or set(distribution) != distribution_pins or not _digests(distribution, distribution_pins))):
        raise ValueError("API qualification must match the configured MCP binding")
    return sha256(encode(record)).hexdigest()


def validate_local_product(record, expected_scope):
    """Verify a locally tested, independently accepted stdio product receipt.

    Args:
        record: Decoded local product acceptance receipt.
        expected_scope: Exact server-computed local profile, runtime and contract pins.
    Returns:
        Canonical receipt SHA-256 digest.
    Raises:
        ValueError: Invalid receipt or mismatch with the local serving profile.
    """
    scope_fields = _PRODUCT_PINS | {"kind", "profile", "host", "surface", "auth_mode"}
    if (type(expected_scope) is not dict or expected_scope.keys() != scope_fields
            or expected_scope["kind"] != "PRODUCT" or expected_scope["profile"] not in ("B-read", "B0")
            or (expected_scope["host"], expected_scope["surface"], expected_scope["auth_mode"])
            != ("local-mcp", "stdio", "local-stdio") or not _digests(expected_scope, _PRODUCT_PINS)):
        raise ValueError("invalid local MCP product scope")
    fixed = {"schema_version": "jai-web-local-mcp-product/1", "status": "PASS",
             "acceptance_route": "COMPOSITIONAL", "local_protocol": "VERIFIED",
             "provider_observation": "NOT_OBSERVED"}
    witnesses = {"local_delta", "reused_common", "owner_decision"}
    if expected_scope["profile"] == "B0":
        witnesses.add("native_authority")
    if (type(record) is not dict or record.keys() != fixed.keys() | {"scope", "witnesses"}
            or any(record[key] != value for key, value in fixed.items()) or record["scope"] != expected_scope
            or type(record["witnesses"]) is not dict or record["witnesses"].keys() != witnesses
            or not _digests(record["witnesses"], witnesses)):
        raise ValueError("qualification does not cover this local MCP product")
    return sha256(encode(record)).hexdigest()
