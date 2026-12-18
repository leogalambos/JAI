# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Authenticated tool discovery and dispatch over existing JAI local services."""

from collections.abc import Callable
from copy import copy, deepcopy
from dataclasses import dataclass, field, replace
from hashlib import sha256
import json
import math
import re
import time
from unicodedata import category
from uuid import uuid4

from jsonschema import Draft202012Validator

from assurance.contracts import evaluate, request_digest
from assurance.profiles import CEILINGS, ENDORSEMENTS, OPERATIONS
from authentication.config import _invalid_constant, _pairs
from authentication.oauth import Authenticator, Principal as OAuthPrincipal
from authentication.tunnel import TunnelAuthenticator
from daemon.native import NativeBridge, NativeViewError
from daemon.service import AuthorizationTarget, Principal, Response, Service
from daemon.store import LocalState
import ir
from routing.route import Catalogue, RouteError

from .registry import MAX_RESPONSE_BYTES, MAX_WORKFLOW_DISCOVERY_BYTES, governed_tool_contracts, tool_matrix

_MATRIX = tool_matrix()["operations"]
_INPUTS = {name: Draft202012Validator(row["tool"]["inputSchema"])
           for name, row in _MATRIX.items() if "tool" in row}
_OUTPUTS = {name: Draft202012Validator(row["tool"]["outputSchema"])
            for name, row in _MATRIX.items() if "tool" in row}
_MAX_ARGUMENT_BYTES = 365_000
_RECEIPT_TOOL = "jai_submit_receipt"
_JOB_TOOLS = {name: tool for name, tool in governed_tool_contracts().items() if name != _RECEIPT_TOOL}
_JOB_INPUTS = {name: Draft202012Validator(tool["inputSchema"]) for name, tool in _JOB_TOOLS.items()}
_JOB_OUTPUTS = {name: Draft202012Validator(tool["outputSchema"]) for name, tool in _JOB_TOOLS.items()}
_AUTHORITY_EFFECTS = {op.authority: name for name, op in OPERATIONS.items() if op.authority}
_BAD_ID_PART = re.compile(r"(?:^|[/:])\.\.?(?:$|[/:])")
_MESSAGES = {
    "UNAUTHENTICATED": "Authentication is required.",
    "FORBIDDEN": "The requested operation is unavailable to this caller.",
    "INVALID_INPUT": "The request does not match the tool contract.",
    "UNSUPPORTED_CAPABILITY": "The requested capability is unavailable.",
    "INTEGRITY_FAILURE": "The current inputs or stored state could not be verified.",
    "NOT_FOUND": "The requested resource is unavailable.",
    "STALE_REVISION": "The native revision is no longer current.",
    "BLOCKED_AUTHORITY": "The receipt does not authorize a current native effect.",
    "JOB_PENDING": "The native journal is busy.",
}


@dataclass(frozen=True)
class _Call:
    bearer: object = field(repr=False)
    identity: tuple[str, str, str, str]
    profile: str


def _encode(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()


def _digest(value):
    return sha256(_encode(value)).hexdigest()


def _identity(principal):
    return principal.tenant, principal.subject, principal.issuer, principal.client_id


def _principal(principal):
    return Principal(principal.tenant, principal.subject, principal.kind, principal.scopes, principal.operations)


def _error(code, reason, *, profile=None, correlation=None):
    return Response(status="error", revision=None, assurance_profile=profile, data=None, evidence_refs=[],
                    next_actions=[], correlation_id=correlation or uuid4().hex,
                    error={"code": code, "reason": reason, "message": _MESSAGES[code], "retryable": False})


def _ok(profile, data, *next_actions):
    return Response(status="ok", revision=None, assurance_profile=profile, data=data, evidence_refs=[],
                    next_actions=list(next_actions), correlation_id=uuid4().hex, error=None)


def _arguments(name, args, inputs=_INPUTS):
    if (type(args) is not dict or len(args) > 5 or type(args.get("payload")) is not dict
            or len(args["payload"]) > 5):
        raise ValueError
    if name == _RECEIPT_TOOL:
        if (not _INPUTS[name].is_valid(args) or len(args["payload"]["receipt_json"].encode()) > 8192
                or len(_encode(args)) > _MAX_ARGUMENT_BYTES):
            raise ValueError
        return
    for fields in (args, args["payload"]):
        for key, value in fields.items():
            if type(key) is not str or len(key) > 128:
                raise ValueError
            if key == "payload" and fields is args:
                continue
            if type(value) not in (str, int):
                raise ValueError
            if type(value) is str and (len(value) > _MAX_ARGUMENT_BYTES or any(
                    category(char).startswith("C") and not (
                        key in {"draft", "intent"} and char in "\n\t") for char in value)):
                raise ValueError
    if len(_encode(args)) > _MAX_ARGUMENT_BYTES or not inputs[name].is_valid(args):
        raise ValueError
    for key in ("id", "after", "workflow_id", "variant"):
        if key in args["payload"] and _BAD_ID_PART.search(args["payload"][key]):
            raise ValueError


class ToolService:
    """Expose B-read, B0 and opt-in native receipt callbacks without a model SDK."""

    def __init__(self, state: LocalState, inventory_bytes: bytes, manifest_bytes: bytes, *,
                 catalogue: Catalogue, source_sha256: str, authenticator: Authenticator | TunnelAuthenticator,
                 profile_for: Callable[[OAuthPrincipal], str | None],
                 assurance_context: Callable[[Principal, AuthorizationTarget], dict],
                 native: NativeBridge | None = None, receipt_relay=None,
                 clock: Callable[[], int] = lambda: int(time.time()),
                 fault: Callable[[str], None] | None = None, read_probe_until: int | None = None,
                 workflow_probe_until: int | None = None, workflow_admission=None,
                 governed_execution=None, governed_admission=None):
        """Bind validated catalogue, authentication and the local daemon persistence boundary.

        Args:
            state: Owner-controlled local daemon state.
            inventory_bytes: Exact compiled canonical inventory.
            manifest_bytes: Matching canonical inventory digest envelope.
            catalogue: Independently digest-pinned catalogue projection loaded by trusted bootstrap.
            source_sha256: Trusted pin for the current canonical source.
            authenticator: Current OAuth or verified local hop resolver. An offline test may inject a fixture.
            profile_for: Trusted current host-permission resolver over the verified principal.
            assurance_context: Current assurance policy facts for the local daemon target. On discovery the
                target uses the catalog namespace with no engagement-specific authorization.
            native: Optional operator-owned local daemon read enrollment.
            receipt_relay: Optional protected native receipt relay. Enable only
                with the same operator enrollment and a qualified boundary.
            clock: Trusted integral UTC clock for assurance evaluation.
            fault: Optional local daemon fault injection for offline crash tests.
            read_probe_until: Exclusive deadline for trusted synthetic W00-M B-read fixture reads.
            workflow_probe_until: Exclusive deadline for an operator-enrolled disposable workflow fixture.
            workflow_admission: Optional verified in-process deployment admission from the managed listener.
            governed_execution: Trusted daemon bridge for durably enrolled native jobs.
            governed_admission: Separate machine-admin admission for this exact governed deployment.
        Raises:
            ValueError: Invalid inventory or projection lineage.
        """
        if read_probe_until is not None and (native is not None or receipt_relay is not None):
            raise ValueError("feasibility cannot use native bridges")
        if governed_execution is not None or governed_admission is not None:
            from authentication.workflow_admission import WorkflowAdmission
            from carrier.native_execution import NativeExecution

            if (type(governed_execution) is not NativeExecution
                    or type(governed_admission) is not WorkflowAdmission or governed_admission.profile != "B1"
                    or any(item is not None for item in (read_probe_until, workflow_probe_until, workflow_admission))):
                raise ValueError("governed serving requires a separate deployment admission and native bridge")
        inventory = ir.load(inventory_bytes, manifest_bytes)
        self._source = source_sha256
        self._policy = inventory["sources"][".ai/runtime/policy.json"]["sha256"]
        self._ir = sha256(inventory_bytes).hexdigest()
        if (catalogue.manifest["source_sha256"], catalogue.manifest["policy_sha256"],
                catalogue.manifest["ir_sha256"]) != (self._source, self._policy, self._ir):
            raise ValueError("routing projection differs from daemon input")
        self._catalogue = catalogue
        self._authenticate = authenticator.authenticate
        self._profile_for = profile_for
        self._context = assurance_context
        self._clock = clock
        self._receipt_relay = receipt_relay
        self._read_probe_until = read_probe_until
        self._workflow_probe_until = workflow_probe_until
        self._workflow_admission = workflow_admission
        self._governed_execution = governed_execution
        self._governed_admission = governed_admission
        self._daemon = Service(state, inventory_bytes, manifest_bytes, source_sha256=self._source,
                               authenticate=self._reauthenticate, assurance_context=self._context,
                               native=native, clock=clock, fault=fault, read_probe_until=read_probe_until,
                               workflow_probe_until=workflow_probe_until, workflow_admission=workflow_admission)

    def _caller(self, bearer):
        try:
            principal = self._authenticate(bearer)
            if type(principal) is OAuthPrincipal and principal.kind == "operator":
                return principal, self._profile_for(principal)
        except Exception:
            pass
        return None, None

    def _reauthenticate(self, call):
        principal, profile = self._caller(call.bearer)
        if principal is not None and _identity(principal) == call.identity and profile == call.profile:
            return _principal(principal)
        return None

    @staticmethod
    def _permitted(principal, profile, name):
        return (name in CEILINGS[profile] and name in principal.operations
                and OPERATIONS[name].scope in principal.scopes)

    def _decision(self, principal, profile, name, payload, now):
        object_id = _digest([name, payload])
        target = AuthorizationTarget(name, "catalog", object_id, None, self._source, self._policy)
        return self._policy_decision(principal, profile, target, _digest(payload), now)

    def _policy_decision(self, principal, profile, target, payload_digest, now, *, proof=None, endorsements=()):
        fields = {"tenant": principal.tenant, "engagement": target.engagement,
                  "object": target.object_id, "revision": _digest([target.engagement, target.revision])}
        request = {
            "schema_version": "jai-web-request/1", "id": proof["id"] if proof else uuid4().hex, "mode": "live",
            "profile": profile, "operation": target.operation, "purpose": OPERATIONS[target.operation].purpose,
            "command": None, "carrier": (self._governed_admission.carrier_kind if profile == "B1"
                                          and self._governed_admission is not None else "native" if profile == "B1" else "none"), "origin": "ordinary",
            "opt_in": False, "payload_sha256": payload_digest, **fields,
        }
        if proof:
            target = replace(target, request_sha256=request_digest(request))
        context = self._context(_principal(principal), target)
        if (not isinstance(context, dict) or not isinstance(context.get("scope"), dict)
                or (context["scope"].get("source"), context["scope"].get("policy"))
                != (target.source_sha256, target.policy_sha256)):
            return False
        if profile == "B1" and self._governed_admission is not None and not (
                self._governed_admission.covers(context["scope"], now)):
            return False
        actor = fields | {"subject": principal.subject, "kind": principal.kind, "authenticated": True,
                          "scopes": sorted(principal.scopes), "operations": sorted(principal.operations)}
        context = context | {"actor": actor, "native_request_sha256": None, "authority": None, "budget": None}
        if proof:
            context["native_request_sha256"] = proof["native_request_sha256"]
            context["authority"] = {key: value for key, value in proof.items() if key != "id"} | {
                "request_sha256": target.request_sha256, "policy_sha256": target.policy_sha256}
            if endorsements:
                context["endorsements"] = [
                    {"kind": kind, "outcome": "PASS", "request_sha256": target.request_sha256,
                     "reference": proof["native_request_sha256"], "expires_at": proof["expires_at"]}
                    for kind in sorted(endorsements)
                ]
        else:
            context["endorsements"] = []
        admission = self._workflow_admission
        if self._governed_admission is not None and self._governed_admission.qualification_sha256 is not None:
            admission = self._governed_admission
        decision = evaluate(request, context, now=now, receipt_relay=proof is not None,
                            read_probe_until=self._read_probe_until, workflow_probe_until=self._workflow_probe_until,
                            workflow_admission=admission,
                            defer_api_budget=(profile == "B1" and request["carrier"] == "api"
                                              and target.operation == "jai_dispatch"))
        return decision["outcome"] == "allow"

    def _available(self, principal, profile):
        now = self._clock()
        return [name for name in _INPUTS if self._permitted(principal, profile, name)
                and (self._receipt_relay is not None if name == _RECEIPT_TOOL else profile != "B1")
                and self._decision(principal, profile, name, {}, now)]

    def _governed_current(self, profile):
        return (profile == "B1" and self._governed_admission is not None
                and self._governed_admission.current(self._clock()))

    @property
    def governed_configured(self):
        """Indicate whether the trusted bootstrap supplied a separate governed bridge."""
        return self._governed_execution is not None

    def list_tools(self, authorization: object) -> Response:
        """Return discovery descriptors for one freshly authenticated caller.

        Args:
            authorization: Authenticated ingress input, separate from tool data.
        Returns:
            Redacted service envelope with tool descriptors or a stable error.
        """
        principal, profile = self._caller(authorization)
        if principal is None:
            return _error("UNAUTHENTICATED", "SESSION_REQUIRED")
        if self.governed_configured and profile != "B1":
            return _error("FORBIDDEN", "PROFILE_UNAVAILABLE")
        governed = self._governed_current(profile)
        if profile not in ("B-read", "B0") and not (
                governed or profile == "B1" and self._receipt_relay and self._governed_admission is None):
            return _error("FORBIDDEN", "PROFILE_UNAVAILABLE")
        try:
            tools = [_MATRIX[name]["tool"] for name in self._available(principal, profile)]
            if governed:
                tools.extend(tool for name, tool in _JOB_TOOLS.items()
                             if self._permitted(principal, profile, name)
                             and (self._governed_admission.qualification_sha256 is not None
                                  or self._decision(principal, profile, name, {}, self._clock())))
            data = {"tools": deepcopy(tools)}
            result = _ok(profile, data)
            limit = MAX_WORKFLOW_DISCOVERY_BYTES if profile == "B0" else MAX_RESPONSE_BYTES
            if len(_encode(result)) <= limit:
                return result
            return _error("UNSUPPORTED_CAPABILITY", "RESPONSE_LIMIT", profile=profile)
        except Exception:
            return _error("INTEGRITY_FAILURE", "DISCOVERY_UNAVAILABLE", profile=profile)

    def call_tool(self, authorization: object, name: str, arguments: dict) -> Response:
        """Validate one typed invocation and apply its existing local policy and transaction.

        Args:
            authorization: Bearer header or verified local hop proof from trusted ingress.
            name: Exact tool registry ID.
            arguments: Parsed JSON object satisfying the advertised input schema.
        Returns:
            Bounded structured response with stable errors. An exact durable retry
            retains the earlier effect, revision and correlation.
        """
        principal, profile = self._caller(authorization)
        if principal is None:
            return _error("UNAUTHENTICATED", "SESSION_REQUIRED")
        if self.governed_configured and profile != "B1":
            return _error("FORBIDDEN", "PROFILE_UNAVAILABLE")
        if self.governed_configured and type(name) is str and name in _JOB_TOOLS:
            return self._governed_job(authorization, principal, profile, name, arguments)
        if profile not in ("B-read", "B0") and not (profile == "B1" and name == _RECEIPT_TOOL
                and self._receipt_relay and (self._governed_admission is None or self._governed_current(profile))):
            return _error("FORBIDDEN", "PROFILE_UNAVAILABLE")
        if type(name) is not str or len(name) > 128 or name not in _INPUTS:
            return _error("UNSUPPORTED_CAPABILITY", "TOOL_UNAVAILABLE", profile=profile)
        if not self._permitted(principal, profile, name):
            return _error("FORBIDDEN", "TOOL_NOT_PERMITTED", profile=profile)
        try:
            _arguments(name, arguments)
        except (ValueError, TypeError, RecursionError):
            return _error("INVALID_INPUT", "REQUEST_SCHEMA", profile=profile)
        try:
            response = self._dispatch(authorization, principal, profile, name, arguments)
            if not _OUTPUTS[name].is_valid(response):
                return _error("INTEGRITY_FAILURE", "RESPONSE_CONTRACT", profile=profile)
            if len(_encode(response)) > MAX_RESPONSE_BYTES:
                return _error("UNSUPPORTED_CAPABILITY", "RESPONSE_LIMIT", profile=profile)
            return response
        except Exception:
            return _error("INTEGRITY_FAILURE", "SERVICE_UNAVAILABLE", profile=profile)

    def _governed_job(self, authorization, principal, profile, name, arguments):
        if not self._governed_current(profile) or not self._permitted(principal, profile, name):
            return _error("FORBIDDEN", "TOOL_NOT_PERMITTED", profile=profile)
        from carrier.contracts import CarrierError
        from daemon.jobs import JobError

        try:
            _arguments(name, arguments, _JOB_INPUTS)
        except (ValueError, TypeError, RecursionError):
            return _error("INVALID_INPUT", "REQUEST_SCHEMA", profile=profile)
        payload = arguments["payload"]
        target = AuthorizationTarget(name, arguments["engagement_id"], payload["job_id"], payload["revision"],
                                     self._source, self._policy)
        try:
            if not self._policy_decision(principal, profile, target, _digest(payload), self._clock()):
                return _error("FORBIDDEN", "TOOL_NOT_PERMITTED", profile=profile)
            current, current_profile = self._caller(authorization)
            if current is None or _identity(current) != _identity(principal) or current_profile != profile:
                return _error("UNAUTHENTICATED", "SESSION_CHANGED")
            if not self._governed_current(profile):
                return _error("FORBIDDEN", "DEPLOYMENT_ADMISSION_REQUIRED", profile=profile)
            response = _ok(profile, self._governed_execution.invoke_enrolled(
                _principal(current), name, target.engagement, payload))
            if _JOB_OUTPUTS[name].is_valid(response) and len(_encode(response)) <= MAX_RESPONSE_BYTES:
                return response
        except JobError as error:
            if error.code in _MESSAGES:
                return _error(error.code, "NATIVE_JOB_UNAVAILABLE", profile=profile)
        except CarrierError as error:
            if error.code == "NATIVE_PROVIDER_UNAVAILABLE":
                return _error("JOB_PENDING", "NATIVE_PROVIDER_UNAVAILABLE", profile=profile)
        except Exception:
            pass
        return _error("INTEGRITY_FAILURE", "SERVICE_UNAVAILABLE", profile=profile)

    def _dispatch(self, authorization, principal, profile, name, arguments):
        payload = arguments["payload"]
        if name == _RECEIPT_TOOL:
            return self._relay_receipt(authorization, principal, profile, arguments)
        if name == "jai_route":
            if not self._decision(principal, profile, name, payload, self._clock()):
                return _error("FORBIDDEN", "ROUTE_NOT_PERMITTED", profile=profile)
            try:
                result = self._catalogue.shortlist(payload["query"], kind=payload["mode"], profile=profile,
                                                   **{key: payload[key] for key in ("category", "limit")
                                                      if key in payload})
            except RouteError:
                return _error("INVALID_INPUT", "ROUTE_INPUT", profile=profile)
            action = "select-canonical-contract" if result["result"]["candidates"] else "refine-route-query"
            return _ok(profile, result, action)
        request = arguments | {"api_version": "jai-web-daemon/1", "operation": name, "assurance_profile": profile}
        if name == "jai_get_contract":
            request["payload"] = {key: payload[key] for key in ("id", "kind", "revision") if key in payload}
        response = self._daemon.execute(_Call(authorization, _identity(principal), profile), request)
        if response["status"] == "error":
            return response
        if name == "jai_capabilities":
            current, current_profile = self._caller(authorization)
            if (current is None or _identity(current) != _identity(principal) or current_profile != profile
                    or not self._permitted(current, profile, name)):
                return _error("UNAUTHENTICATED", "SESSION_CHANGED")
            available = self._available(current, profile)
            response["data"] = {"api_version": arguments["api_version"], "mode": "offline",
                                "native_writes": _RECEIPT_TOOL in available,
                                "carrier": "none", "qualification": "unqualified",
                                "available_tools": available,
                                "max_response_bytes": MAX_RESPONSE_BYTES,
                                "readiness": {key: {"qualification": item["qualification"], "reason": item["reason"]}
                                              for key, item in response["data"]["readiness"].items()}}
        elif name == "jai_get_contract" and payload["kind"] in {"role", "workflow"}:
            return self._selected_contract(response, payload, profile)
        elif name == "jai_get_artifact":
            response["data"] = {"transfer": "external-handoff-required"}
            response["next_actions"] = ["external-artifact-handoff"]
        elif name == "jai_submit_result":
            response["data"]["provenance"] = "b0-untrusted-draft"
        return response

    def _relay_receipt(self, authorization, principal, profile, arguments):
        if self._receipt_relay is None:
            return _error("UNSUPPORTED_CAPABILITY", "RECEIPT_RELAY_UNAVAILABLE", profile=profile)
        engagement = arguments["engagement_id"]
        binding = self._receipt_relay.binding(principal.tenant, principal.subject, engagement)
        if binding is None:
            return _error("NOT_FOUND", "RESOURCE_UNAVAILABLE", profile=profile)
        payload = arguments["payload"]
        handle, head = payload["handle"], payload["expected_head"]
        try:
            receipt = json.loads(payload["receipt_json"], object_pairs_hook=_pairs, parse_constant=_invalid_constant)
            if not isinstance(receipt, dict):
                raise ValueError("public receipt object required")
            payload_digest = _digest([handle, head, receipt])
        except (ValueError, RecursionError):
            return _error("INVALID_INPUT", "INVALID_PUBLIC_RECEIPT", profile=profile)
        target = AuthorizationTarget(_RECEIPT_TOOL, engagement, handle, head, self._source, self._policy)
        if not self._policy_decision(principal, profile, target, payload_digest, self._clock()):
            return _error("NOT_FOUND", "RESOURCE_UNAVAILABLE", profile=profile)

        def authorize(purpose, native_request, receipt, replay):
            current, current_profile = self._caller(authorization)
            if (current is None or _identity(current) != _identity(principal) or current_profile != profile
                    or not self._permitted(current, profile, _RECEIPT_TOOL)
                    or self._governed_admission is not None and not self._governed_current(profile)):
                raise NativeViewError("FORBIDDEN", "RECEIPT_TRANSPORT_GRANT_CHANGED")
            now = self._clock()
            if not self._policy_decision(current, profile, target, payload_digest, now):
                raise NativeViewError("NOT_FOUND", "RESOURCE_UNAVAILABLE")
            effect = _AUTHORITY_EFFECTS.get(purpose)
            if effect not in CEILINGS[profile]:
                raise NativeViewError("BLOCKED_AUTHORITY", "NATIVE_EFFECT_PROFILE_CEILING")
            if replay or not receipt["accepted"]:
                return True
            proof = {
                "id": native_request["request_id"], "native_request_sha256": native_request["request_hash"],
                "purpose": purpose, "decision": "APPROVE", "keyring": "governed-keyring/1",
                "verified": True, "bound": True, "revoked": False, "replayed": False,
                "verified_at": now, "expires_at": math.ceil(receipt["expires_at"]),
                "receipt_sha256": _digest(receipt),
            }
            endorsements = ()
            if self._governed_admission is not None and self._governed_admission.qualification_sha256 is not None:
                from authority.relay import ReceiptRelay

                # The actual native binder has verified this precise signed
                # request and checked the current applicable output closure,
                # including prior acceptance for release. Its authorization
                # callback is the only source of these effect-scoped facts.
                if type(self._receipt_relay) is ReceiptRelay and effect in ENDORSEMENTS:
                    intent = native_request.get("parameters", {}).get("intent", {})
                    if intent.get("decision", {}).get("action") != effect:
                        raise NativeViewError("BLOCKED_AUTHORITY", "NATIVE_EFFECT_POLICY_DENIED")
                    endorsements = ENDORSEMENTS[effect]
            if not self._policy_decision(current, profile, replace(target, operation=effect),
                                         payload_digest, now, proof=proof, endorsements=endorsements):
                raise NativeViewError("BLOCKED_AUTHORITY", "NATIVE_EFFECT_POLICY_DENIED")
            return True

        try:
            result = self._receipt_relay.submit(binding, handle, head, receipt, authorize)
        except NativeViewError as error:
            return _error(error.code, error.reason, profile=profile)
        return _ok(profile, result)

    def _selected_contract(self, response, payload, profile):
        result = response["data"]
        # catalogue records selected reads. Keep those diagnostics request-local while sharing the pinned index.
        catalogue = copy(self._catalogue)
        catalogue.reads = []
        try:
            context = catalogue.context(payload["kind"], payload["id"], profile=profile,
                                        step=payload.get("step"), variant=payload.get("variant"),
                                        limit_bytes=MAX_RESPONSE_BYTES - 1024)
        except RouteError as error:
            code, reason = {
                "INVALID_ID": ("NOT_FOUND", "RESOURCE_UNAVAILABLE"),
                "CONTENT_UNAVAILABLE": ("UNSUPPORTED_CAPABILITY", "CONTENT_UNAVAILABLE"),
                "CONTEXT_OVERFLOW": ("UNSUPPORTED_CAPABILITY", "RESPONSE_LIMIT"),
            }.get(error.code, ("INTEGRITY_FAILURE", "PROJECTION_INTEGRITY"))
            return _error(code, reason, profile=profile, correlation=response["correlation_id"])
        selection = context["result"]
        record_sha256 = result["record"]["data_sha256"]
        if selection["canonical"]["record_sha256"] != record_sha256:
            return _error("INTEGRITY_FAILURE", "PROJECTION_INTEGRITY", profile=profile,
                          correlation=response["correlation_id"])
        response["data"] = {
            "source_sha256": result["source_sha256"], "revision": result["revision"], "record_sha256": record_sha256,
            **{key: context[key] for key in ("status", "manifest_sha256", "next_action")},
            **{key: selection[key] for key in ("id", "kind", "step", "variant", "guard", "files")},
        }
        return response
