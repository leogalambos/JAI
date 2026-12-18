# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Closed carrier envelopes and exact assurance/canonical inventory joins."""

from hashlib import sha256
import json
from pathlib import Path
from typing import Callable, Protocol

from jsonschema import Draft202012Validator
from referencing import Registry, Resource

from assurance.contracts import evaluate
import ir


_SCHEMA = json.loads(Path(__file__).with_name("contract.schema.json").read_bytes())
_URI = _SCHEMA["$id"]
_REGISTRY = Registry().with_resource(_URI, Resource.from_contents(_SCHEMA))
_TYPES = frozenset({"capabilities", "launch", "model", "observation", "capture"})
_VALIDATORS = {
    kind: Draft202012Validator({"$ref": f"{_URI}#/$defs/{kind}"}, registry=_REGISTRY) for kind in _TYPES
}
_PROTOCOL = {
    "common_schema_sha256": "common.schema.json",
    "record_schema_sha256": "record.schema.json",
    "control_schema_sha256": "control.schema.json",
    "run_return_schema_sha256": "run-return.schema.json",
}
_REQUIRED_SUPPORT = frozenset({"isolated-context", "readonly-review", "reconcile", "capture"})
_PROTECTED_WORKSPACE = frozenset({"reviewer", "integration_reviewer", "receiver", "measurement"})


class CarrierError(ValueError):
    """Report a stable carrier rejection code without exposing rejected input."""

    def __init__(self, code: str):
        """Create a failure with a server-selected, redacted code."""
        self.code = code
        super().__init__(code)


def _json_value(value):
    if type(value) is dict:
        return all(type(key) is str and _json_value(item) for key, item in value.items())
    if type(value) is list:
        return all(map(_json_value, value))
    return type(value) in {str, int, bool, type(None)}


def _unique(values, identity):
    identities = [identity(value) for value in values]
    return len(identities) == len(set(identities))


def validate(kind: str, value: dict) -> dict:
    """Validate a v1 carrier document with strict JSON types and semantic joins.

    Args:
        kind: Name of a carrier schema document.
        value: Already decoded JSON object. The caller retains ownership.
    Returns:
        The validated object, unchanged.
    Raises:
        CarrierError: Unknown document kind, rejected version, or inconsistent fields.
    """
    try:
        valid = kind in _VALIDATORS and _json_value(value) and _VALIDATORS[kind].is_valid(value)
    except (TypeError, ValueError, RecursionError):
        valid = False
    if not valid:
        raise CarrierError("INVALID_CARRIER_DOCUMENT")
    if kind == "capabilities":
        if (not _unique(value["tools"], lambda tool: tool["id"])
                or not _unique(value["models"], lambda model: tuple(
                    model[key] for key in ("provider", "model", "workload")))):
            raise CarrierError("AMBIGUOUS_CARRIER_CAPABILITY")
    if kind == "launch":
        assignment, context = value["assignment"], value["work_context"]
        if (assignment["engagement"] != context["engagement"]
                or assignment["scope"] != context["scope"] or assignment == context):
            raise CarrierError("ISSUED_SCOPE_MISMATCH")
        permissions = value["permissions"]
        if not _unique(permissions["tools"], lambda tool: tool["id"]):
            raise CarrierError("AMBIGUOUS_TOOL_POLICY")
        if value["responsibility"] in _PROTECTED_WORKSPACE and permissions["workspace"] != "read-only":
            raise CarrierError("REVIEWER_WRITE_DENIED")
        if permissions["workspace"] == "read-only" and any(
                tool["access"] == "write" for tool in permissions["tools"]):
            raise CarrierError("READ_ONLY_TOOL_REQUIRED")
    if kind == "observation":
        outcome, failure, usage, bill = (value[key] for key in ("outcome", "failure", "usage", "billed_micros"))
        allowed_failures = {
            "running": {None}, "completed": {None}, "failed": {"unavailable", "unknown", "deadline", "rate-limited", "credit-exhausted"},
            "cancelled": {"cancelled", "deadline"}, "not-dispatched": {"deadline", "cancelled"},
            "unresolved": {"credit-exhausted", "rate-limited", "unavailable", "unknown", "deadline"},
        }
        if (failure not in allowed_failures[outcome] or (usage is None and bill is not None)
                or (outcome == "not-dispatched" and usage is not None)
                or (value["usage_final"] and (usage is None or outcome not in {"completed", "failed", "cancelled"}))
                or (value["provenance"] == "synthetic" and bill is not None)):
            raise CarrierError("INVALID_PROVIDER_OBSERVATION")
    return value


def document_digest(kind: str, value: dict) -> str:
    """Hash a valid carrier document in the shared canonical IR byte format.

    Args:
        kind: Named carrier document schema, used to validate the input.
        value: Object with its exact version and intended values.
    Returns:
        Lowercase SHA-256 digest of sorted compact UTF-8 bytes with one final LF.
    Raises:
        CarrierError: Invalid document or invalid UTF-8 text.
    """
    try:
        return sha256(ir.encode(validate(kind, value))).hexdigest()
    except UnicodeError:
        raise CarrierError("INVALID_CARRIER_DOCUMENT") from None


def protocol_pins(inventory: dict) -> dict:
    """Resolve the exact governed-delivery schema bytes through typed canonical inventory lookup.

    Args:
        inventory: canonical inventory v1 inventory already validated or compiled by the caller.
    Returns:
        Schema field to resource SHA-256 mapping for a carrier launch.
    Raises:
        CarrierError: A typed schema identity or reference is absent.
    """
    pins = {}
    try:
        for field, filename in _PROTOCOL.items():
            entry = ir.lookup(inventory, "runtime-contract", f"protocol/governed-delivery/v1/{filename}")
            pins[field] = entry["resource"]["sha256"]
    except (KeyError, TypeError):
        raise CarrierError("MISSING_NATIVE_CONTRACT") from None
    return pins


def native_model_snapshot(registry: dict, provider: str, workload: str, *,
                          resolve_snapshot: Callable[[dict, str, str], tuple[str, dict]]) -> dict:
    """Bind the primary native selector from a previously captured registry.

    Args:
        registry: Exact registry snapshot already captured by the native assignment.
        provider: Exact eligible native provider in that snapshot.
        workload: Exact native workload class selected for the invocation.
        resolve_snapshot: The native model_router.resolve_snapshot callable. It
            resolves the given snapshot without ambient overrides.
    Returns:
        Carrier model identity with canonical inventory-format structured hashes of the complete
        registry and resolved mapping. No fallback is selected.
    Raises:
        CarrierError: The captured mapping is not resolvable or transportable.
    """
    try:
        registry_bytes = ir.encode(registry)
        selector, mapping = resolve_snapshot(json.loads(registry_bytes), provider, workload)
        if type(mapping) is not dict or mapping.get("model_selector") != selector or selector == "inherit":
            raise ValueError("invalid native selector")
        return validate("model", {
            "provider": provider, "workload": workload, "model": selector,
            "registry_sha256": sha256(registry_bytes).hexdigest(),
            "mapping_sha256": sha256(ir.encode(mapping)).hexdigest(),
        })
    except (TypeError, ValueError, UnicodeError, KeyError):
        raise CarrierError("UNSUPPORTED_MODEL") from None


def job_handle(launch: dict) -> str:
    """Return a stable opaque handle bound to the exact launch and attempt.

    Args:
        launch: Versioned launch envelope with its canonical identity and digests.
    Returns:
        Domain-separated SHA-256; it carries no authentication or authorization.
    Raises:
        CarrierError: The launch fails contract validation.
    """
    return sha256(b"jai-web-carrier-job/1\0" + document_digest("launch", launch).encode("ascii")).hexdigest()


def authorize(request: dict, context: dict, launch: dict, capabilities: dict, inventory: dict, *,
              issued_sha256: str, operation: str, now: int, workflow_admission=None) -> dict:
    """Require the current assurance decision and exact issued carrier and canonical inventory bindings.

    Args:
        request: assurance live request, with operation chosen by the trusted handler.
        context: Fresh assurance facts from the caller boundary and authoritative native
            policy layer, including a durable budget projection for metered dispatch.
        launch: Exact versioned launch envelope bound to the request payload.
        capabilities: Validated provider declaration, independent of evidence.
        inventory: Previously validated canonical inventory for the current trusted source.
        issued_sha256: Exact launch digest from the trusted issued-assignment resolver.
        operation: Handler-selected assurance dispatch, job status, or job cancellation action.
        now: UTC epoch seconds from the evaluating host.
        workflow_admission: Optional exact independently approved managed native deployment.
    Returns:
        Exact assurance result for internal use, only on qualified B1 authorization.
    Raises:
        CarrierError: Invalid, unqualified, expired or mismatched action or proof.
    """
    if type(request) is not dict or type(context) is not dict:
        raise CarrierError("INVALID_CARRIER_REQUEST")
    if (operation not in {"jai_dispatch", "jai_job_status", "jai_cancel_job"}
            or request.get("operation") != operation or request.get("mode") != "live"):
        raise CarrierError("INVALID_CARRIER_OPERATION")
    launch_pin = document_digest("launch", launch)
    cap_pin = document_digest("capabilities", capabilities)
    decision = evaluate(request, context, now=now, workflow_admission=workflow_admission)
    if decision["authorization"] != "authorized" or decision["requested_profile"] != "B1":
        raise CarrierError(decision["reason"] if decision["authorization"] != "authorized" else "PROFILE_CEILING")

    if operation == "jai_dispatch" and not request["opt_in"]:
        raise CarrierError("EXPLICIT_DISPATCH_OPT_IN_REQUIRED")
    if operation == "jai_dispatch" and context["native_request_sha256"] is not None:
        # The trusted controller first resolves outstanding authority through
        # its existing apply operation and then re-evaluates native policy.
        raise CarrierError("AUTHORITY_HANDOFF_REQUIRED")
    if operation == "jai_dispatch" and now >= launch["deadline"]:
        raise CarrierError("DEADLINE_EXPIRED")
    if issued_sha256 != launch_pin or request["payload_sha256"] != launch_pin:
        raise CarrierError("UNISSUED_LAUNCH")
    if any(request[key] != launch[key] for key in ("tenant", "engagement", "object", "revision")):
        raise CarrierError("ISSUED_SCOPE_MISMATCH")

    scope = context["scope"]
    policy = ir.lookup(inventory, "policy", "native-agent-policy")["resource"]
    if (launch["protocol"] != protocol_pins(inventory)
            or scope["source"] != inventory["package"]["source_sha256"]
            or scope["policy"] != policy["sha256"] or scope["carrier"] != cap_pin
            or context["carrier"]["assignment"] != launch["assignment"]["version_id"]
            or context["actor"]["subject"] != launch["caller"] or capabilities["carrier"] != launch["carrier"]):
        raise CarrierError("ISSUED_SCOPE_MISMATCH")
    kind = "native" if launch["budget"]["mode"] == "native-local" else "api"
    if context["carrier"]["kind"] != kind or capabilities["kind"] != kind:
        raise CarrierError("CARRIER_MISMATCH")
    if kind == "api" and operation == "jai_dispatch":
        operational_only = context["carrier"].get("accounting") == "operational-only"
        if (operational_only != (launch["budget"]["mode"] == "api-local")
                or (not operational_only and (context["budget"] is None
                    or context["budget"]["pricing_sha256"] != launch["budget"]["pricing_sha256"]))):
            raise CarrierError("BUDGET_BINDING_MISMATCH")
    if not _REQUIRED_SUPPORT <= set(capabilities["supports"]):
        raise CarrierError("CARRIER_CAPABILITY_UNAVAILABLE")
    if launch["model"] not in capabilities["models"]:
        raise CarrierError("UNSUPPORTED_MODEL")
    if any(tool not in capabilities["tools"] for tool in launch["permissions"]["tools"]):
        raise CarrierError("UNSUPPORTED_TOOL_POLICY")
    return decision


class Carrier(Protocol):
    """Adapter boundary; trusted integrations verify provenance before admission."""

    def capabilities(self) -> dict:
        """Return a declaration for the exact adapter, with no execution decision."""
        ...

    def launch(self, handle: str, launch: dict, isolated_context: bytes, *, permit_until: int) -> dict | None:
        """Attempt one exact dispatch after durable intent and authorization.

        Args:
            handle: Stable local job handle for subsequent observation and recovery.
            launch: Issued assignment and restrictions whose digest binds the handle.
            isolated_context: Exact worker bytes, excluding ambient conversations.
            permit_until: Exclusive UTC-second authorization and intent horizon.
        Returns:
            Exact first observed state or unresolved outcome. A lost response must
            lead to reconciliation of this same handle before any new attempt.
            An expired permit produces None and never creates an effect.
        """
        ...

    def status(self, handle: str) -> dict | None:
        """Read a known handle's observation, or return None for unknown effect."""
        ...

    def capture(self, handle: str) -> dict | None:
        """Return bound capture provenance for the exact opaque handle if available."""
        ...

    def cancel(self, handle: str) -> dict | None:
        """Cancel the exact opaque handle and return only the observed state if known."""
        ...

    def reconcile(self, handle: str) -> dict | None:
        """Observe the exact durable handle after uncertainty; missing stays unresolved."""
        ...
