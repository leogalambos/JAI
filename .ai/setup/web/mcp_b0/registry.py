# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Versioned MCP tool descriptions and standalone JSON Schema projections."""

from copy import deepcopy
import json
from pathlib import Path

from assurance.profiles import CAPABILITIES, CEILINGS, OPERATIONS
from routing.route import MAX_CANDIDATES, MAX_QUERY

API_VERSION = "jai-web-mcp/1"
MAX_RESPONSE_BYTES = 49_152
MAX_WORKFLOW_DISCOVERY_BYTES = 65_536
_WEB = Path(__file__).resolve().parents[1]
_DAEMON = json.loads((_WEB / "daemon/service.schema.json").read_bytes())["$defs"]
_IR = json.loads((_WEB / "ir.schema.json").read_bytes())["$defs"]
_DRAFT = "https://json-schema.org/draft/2020-12/schema"
_END_ANCHORED_IDS = {
    r"^[A-Za-z0-9][A-Za-z0-9_.:-]*$(?![\s\S])": "[^A-Za-z0-9_.:-]",
    r"^[A-Za-z0-9][A-Za-z0-9_.:/-]*$(?![\s\S])": "[^A-Za-z0-9_.:/-]",
}

# Availability denotes the in-process implementation. It confers no host capability.
_IMPLEMENTED = {
    "jai_capabilities": ("Inspect available tools and readiness", "local daemon capabilities and current assurance decisions"),
    "jai_route": ("Shortlist role or workflow candidates", "Pinned catalogue Catalogue.shortlist"),
    "jai_get_contract": ("Read one exact canonical contract", "local daemon typed canonical inventory lookup and catalogue selected context"),
    "jai_list_workflows": ("Read one page of workflow metadata", "local daemon ordered IR index"),
    "jai_get_status": ("Read an owned draft or enrolled native state", "local daemon scoped status and Fabric readiness"),
    "jai_get_draft": ("List owned draft jobs or read a verified page of an owned draft",
                      "local daemon scoped draft retrieval"),
    "jai_verify": ("Verify an owned draft or enrolled native target", "local daemon digest checks or enrolled Fabric evaluate"),
    "jai_get_artifact": ("Read quarantine metadata for an exact artifact", "local daemon scoped digest verification"),
    "jai_create_engagement": ("Create a local draft engagement", "local daemon atomic draft creation"),
    "jai_submit_result": ("Stage an untrusted draft for deterministic checks", "local daemon draft job creation"),
    "jai_resume": ("Continue an owned draft by recovering or validating its checkpoint",
                   "local daemon recovery or deterministic draft validation"),
    "jai_submit_receipt": ("Relay a public receipt for an exact native JAI request",
                           "Native operator receipt verification, binding and Fabric apply"),
}
_RESERVED = {
    "jai_import_evidence": "local daemon stages local bytes. Scoped upload references and expiry require a qualified transfer boundary.",
    "jai_get_assignment": "local daemon has no B0 assignment/context issuance; native workflow issuance is outside this channel.",
    "jai_dispatch": "Requires a qualified B1 governed service and carrier.",
    "jai_job_status": "Reserved for B1 dispatch. Draft status uses jai_get_status.",
    "jai_cancel_job": "Reserved for B1 cancellation. Trusted worker controls stay in local daemon.",
    "jai_list_escalations": "local daemon has no authorized bounded native escalation projection.",
    "jai_get_dossier": "local daemon has no authorized bounded native dossier projection.",
    "jai_authority_status": "local daemon has no scoped authority request and application view.",
    "jai_prepare_authority": "Requires the human authority bridge and exact native basis.",
    "apply_authority": "Native authority effect, reached through an authorized public receipt relay.",
    "admit_capture": "Reserved for a qualified native capture channel.",
    "admit_independent_review": "Reserved for independent native review admission.",
    "accept": "Reserved for native acceptance.",
    "release": "Reserved for native release.",
}
_MUTATIONS = frozenset(name for name in _IMPLEMENTED
                       if OPERATIONS[name].effect == "write" and name != "jai_submit_receipt")
_OWNED = _IMPLEMENTED.keys() - {"jai_capabilities", "jai_route", "jai_get_contract",
                               "jai_list_workflows", "jai_create_engagement"}


def _closed(properties, required=None):
    return {"type": "object", "additionalProperties": False, "properties": properties,
            "required": sorted(properties if required is None else required)}


def _inline(schema, definitions):
    if isinstance(schema, list):
        return [_inline(item, definitions) for item in schema]
    if isinstance(schema, dict):
        if "$ref" in schema:
            return _inline(definitions[schema["$ref"].split("/")[-1]], definitions)
        return {key: _inline(value, definitions) for key, value in schema.items()}
    return schema


def _portable_patterns(schema):
    if isinstance(schema, list):
        return [_portable_patterns(item) for item in schema]
    if isinstance(schema, dict):
        result = {key: _portable_patterns(value) for key, value in schema.items()}
        pattern = schema.get("pattern")
        invalid_character = _END_ANCHORED_IDS.get(pattern) if isinstance(pattern, str) else None
        if invalid_character is not None:
            # Preserve strict end-of-input semantics using the MCP client's linear regex subset.
            result["pattern"] = "^[A-Za-z0-9]"
            result["not"] = {"pattern": invalid_character}
        return result
    return schema


def _input(name):
    if name == "jai_route":
        payload = _closed({
            "query": {"type": "string", "minLength": 1, "maxLength": MAX_QUERY},
            "mode": {"enum": ["role", "workflow"]},
            "category": {"type": "string", "minLength": 1, "maxLength": 128,
                         "pattern": "^[a-z0-9][a-z0-9-]*$"},
            "limit": {"type": "integer", "minimum": 1, "maximum": MAX_CANDIDATES},
        }, {"query", "mode"})
    elif name == "jai_submit_receipt":
        payload = _closed({"handle": {"type": "string", "minLength": 36, "maxLength": 36},
                           "expected_head": _DIGEST,
                           "receipt_json": {"type": "string", "minLength": 1, "maxLength": 8192}})
    else:
        payload = _inline(_DAEMON[name], _DAEMON)
    if name == "jai_get_contract":
        payload["properties"]["kind"] = {"enum": ["role", "workflow", "command"]}
        payload["properties"]["step"] = {"type": "integer", "minimum": 1, "maximum": 9007199254740991}
        payload["properties"]["variant"] = {"type": "string", "minLength": 1, "maxLength": 128,
                                            "pattern": "^[a-z0-9][a-z0-9/_-]*$"}
        payload["dependentSchemas"] = {"step": {"properties": {"kind": {"const": "workflow"}}}}
        payload["dependentRequired"] = {"variant": ["step"]}
    if name == "jai_resume":
        payload = _closed({"job_id": _DAEMON["opaque_id"], "action": {"enum": ["recover", "validate"]}},
                          {"job_id"})
    fields = {"api_version": {"const": API_VERSION}, "payload": payload}
    if name in _OWNED:
        fields["engagement_id"] = _DAEMON["opaque_id"]
    if name in _MUTATIONS:
        fields["expected_revision"] = {"const": 0} if name == "jai_create_engagement" else _DAEMON["revision"]
        fields["idempotency_key"] = _DAEMON["request"]["properties"]["idempotency_key"]
    return {"$schema": _DRAFT, **_portable_patterns(_closed(fields))}


def _output(name):
    schema = _inline(_DAEMON["response"], _DAEMON)
    props = schema["allOf"][0]["then"]["properties"]
    props["data"] = _DATA[name]
    profiles = ["B0", "B1"] if name == "jai_submit_receipt" else [
        profile for profile in ("B-read", "B0") if name in CEILINGS[profile]]
    props["assurance_profile"] = {"enum": profiles}
    return {"$schema": _DRAFT, **_portable_patterns(schema)}


_TEXT = {"type": "string"}
_NULL_TEXT = {"type": ["string", "null"]}
_UINT = {"type": "integer", "minimum": 0}
_BOOL = {"type": "boolean"}
_DIGEST = _DAEMON["digest"]
_ID = _DAEMON["opaque_id"]
_DRAFT_ENGAGEMENT = {"engagement_id": _ID, "mode": {"const": "draft"}}
_JOB = {"job_id": _ID, "state": _TEXT, "draft_sha256": _DIGEST}
_JOB_STATUS = _closed(_JOB | {
    "lease_expires": {"type": ["integer", "null"], "minimum": 0}, "reconciliation_required": _BOOL})
_PHASE = _DRAFT_ENGAGEMENT | {"source_sha256": _DIGEST, "workflow_id": _TEXT, "phase": {"const": "draft"}}
_CHECKS = _closed({"draft_sha256": _DIGEST, "workflow_sha256": _DIGEST, "scope": {"const": "draft-integrity"}})
_BINDING = {"native_head": _DIGEST}
_CANDIDATE = _closed({
    "id": _TEXT, "kind": {"enum": ["role", "workflow"]}, "name": _TEXT, "tier": _NULL_TEXT,
    "guard": _NULL_TEXT, "status": _TEXT, "navigation": _TEXT, "score": _UINT,
    "categories": {"type": "array", "items": _TEXT}, "matched": {"type": "array", "items": _TEXT},
})
_CONTRACT_PINS = {"source_sha256": _DIGEST, "revision": _DIGEST}
_CONTEXT = _closed(_CONTRACT_PINS | {
    "id": _TEXT, "kind": {"enum": ["role", "workflow"]}, "record_sha256": _DIGEST,
    "manifest_sha256": _DIGEST, "status": _TEXT, "next_action": _TEXT, "guard": _NULL_TEXT,
    "step": {"type": ["integer", "null"], "minimum": 1}, "variant": _NULL_TEXT,
    "files": {"type": "array", "items": _closed({"path": _TEXT, "sha256": _DIGEST, "content": _TEXT})},
})
_DATA = {
    "jai_capabilities": _closed({
        "api_version": {"const": API_VERSION}, "mode": {"const": "offline"},
        "native_writes": _BOOL, "carrier": {"const": "none"}, "qualification": {"const": "unqualified"},
        "available_tools": {"type": "array", "items": {"enum": sorted(_IMPLEMENTED)}},
        "max_response_bytes": {"const": MAX_RESPONSE_BYTES},
        "readiness": _closed(dict.fromkeys(CAPABILITIES, _closed({
            "qualification": {"enum": ["scope-verified", "unqualified"]}, "reason": _NULL_TEXT}))),
    }),
    "jai_route": _closed({
        "schema_version": {"const": "jai-web-route-result/1"}, "status": _TEXT,
        "requested_profile": {"enum": ["B-read", "B0"]}, "effective_profile": {"type": "null"},
        "qualification": {"const": "UNQUALIFIED/PREVIEW"}, "source_sha256": _DIGEST,
        "ir_sha256": _DIGEST, "manifest_sha256": _DIGEST, "next_action": _TEXT,
        "result": _closed({"ambiguous": _BOOL, "candidates": {
            "type": "array", "items": _CANDIDATE, "maxItems": MAX_CANDIDATES}}, {"candidates"}),
    }),
    "jai_get_contract": {"oneOf": [
        _closed(_CONTRACT_PINS | {"record": _inline(_IR["record"], _IR),
                                "resource": {"anyOf": [_inline(_IR["resource"], _IR), {"type": "null"}]}}),
        _CONTEXT,
    ]},
    "jai_list_workflows": _closed({"source_sha256": _DIGEST, "workflows": {
        "type": "array", "maxItems": 100, "items": _closed({
            "id": _TEXT, "title": _TEXT, "digest": _DIGEST, "revision": _DIGEST})}}),
    "jai_get_status": {"oneOf": [
        _closed(_PHASE | {"job_count": _UINT}),
        _closed(_PHASE | {"job": _JOB_STATUS}),
        _closed(_BINDING | {"native_engagement": _TEXT, "native_scope": _TEXT,
                            "assignment_counts": _closed(dict.fromkeys(("selection", "work", "waiting"), _UINT))}),
    ]},
    "jai_get_draft": {"oneOf": [
        _closed(_DRAFT_ENGAGEMENT | {"jobs": {"type": "array", "items": _ID, "maxItems": 25},
                                    "next_after": {"anyOf": [_ID, {"type": "null"}]}}),
        _closed(_DRAFT_ENGAGEMENT | {"job": _JOB_STATUS, "content": {"type": "string", "maxLength": 4096},
                                    "next_offset": {"type": ["integer", "null"], "minimum": 1}}),
    ]},
    "jai_verify": {"oneOf": [
        _closed(_PHASE | {"job": _JOB_STATUS, "checks": _CHECKS}),
        _closed(_BINDING | {"subject": _closed(dict.fromkeys(
            ("engagement", "scope", "logical_id", "version_id"), _TEXT)),
            "eligibility": _closed(dict.fromkeys(("qualified", "accepted", "release_eligible"), _BOOL))}),
    ]},
    "jai_get_artifact": _closed({"transfer": {"const": "external-handoff-required"}}),
    "jai_create_engagement": _closed(_DRAFT_ENGAGEMENT),
    "jai_submit_result": _closed(_DRAFT_ENGAGEMENT | {"job": _closed(_JOB),
                                                     "provenance": {"const": "b0-untrusted-draft"}}),
    "jai_resume": _closed(_DRAFT_ENGAGEMENT | {"job": _JOB_STATUS}),
    "jai_submit_receipt": _closed({"status": {"enum": ["applied", "already_applied", "denied"]},
                                  "native_head": _DIGEST}),
}


def governed_tool_contracts() -> dict:
    """Return the versioned unbound native candidate's closed MCP contracts.

    The contracts describe server-enrolled job references and purpose-bound
    receipt relay. They confer no deployment admission or listener capability.
    """
    descriptions = {
        "jai_dispatch": "Run an authorized, already enrolled native assignment.",
        "jai_job_status": "Read the authorized native job projection.",
        "jai_cancel_job": "Cancel the exact authorized native job.",
    }
    job = _closed({"job_id": _ID, "state": _TEXT, "reconciliation_required": _BOOL,
                   "capture_sha256": {"anyOf": [_DIGEST, {"type": "null"}]}})
    tools = {}
    for name, description in descriptions.items():
        payload = _closed({"job_id": _ID, "revision": _DIGEST})
        input_schema = {"$schema": _DRAFT, **_portable_patterns(_closed({
            "api_version": {"const": API_VERSION}, "engagement_id": _ID, "payload": payload,
        }))}
        response = _inline(_DAEMON["response"], _DAEMON)
        response["allOf"][0]["then"]["properties"].update(
            data=job, assurance_profile={"const": "B1"})
        tools[name] = {"name": name, "description": description, "inputSchema": input_schema,
                       "outputSchema": {"$schema": _DRAFT, **_portable_patterns(response)},
                       "annotations": {"readOnlyHint": name == "jai_job_status", "destructiveHint": False,
                                       "idempotentHint": True, "openWorldHint": False}}
    tools["jai_submit_receipt"] = tool_matrix()["operations"]["jai_submit_receipt"]["tool"]
    return tools


def tool_matrix() -> dict:
    """Return a fresh JSON-ready inventory with per-profile availability and MCP schemas."""
    result = {}
    for name in sorted(_IMPLEMENTED.keys() | _RESERVED.keys()):
        op = OPERATIONS[name]
        implemented = name in _IMPLEMENTED
        relay = name == "jai_submit_receipt"
        side_effect = ("exact native decision through Fabric" if relay else "none" if op.effect == "read"
                       else "local daemon durable draft effect" if implemented
                       else "unavailable on this channel")
        row = {"scope": op.scope, "effect": {"dispatch": "queued"}.get(op.effect, op.effect),
               "side_effect": side_effect, "assurance_ceiling": ("purpose-specific native authority" if relay
                   else "B0-draft-only" if implemented
                   and op.effect == "write" else "authorized-read" if implemented else None),
               "prerequisites": ["authentication current authentication", "assurance current exact policy"]
               + (["local daemon ownership"] if name in _OWNED else [])
               + (["local daemon CAS and idempotency"] if name in _MUTATIONS else [])
               + (["catalogue independently pinned projection"] if name == "jai_route" else [])
               + list(op.capabilities),
               "profiles": {"B-read": "offline-handler" if implemented and name in CEILINGS["B-read"] else "unavailable",
                            "B0": "offline-handler" if implemented else "unavailable",
                            "B1": "offline-handler" if relay else "reserved"},
               "protocol_qualification": "unqualified",
               "errors": ["UNAUTHENTICATED", "FORBIDDEN", "INVALID_INPUT", "UNSUPPORTED_CAPABILITY"]
               + (["NOT_FOUND", "INTEGRITY_FAILURE"] if implemented else [])
               + (["STALE_REVISION", "JOB_PENDING"] if name in _MUTATIONS else [])
               + (["JOB_PENDING"] if name in {"jai_get_status", "jai_verify"} else [])
               + (["STALE_REVISION"] if name == "jai_get_contract" else [])
               + (["BLOCKED_AUTHORITY"] if name == "jai_resume" else [])
               + (["STALE_REVISION", "JOB_PENDING", "BLOCKED_AUTHORITY"] if relay else [])}
        if implemented:
            description, row["target"] = _IMPLEMENTED[name]
            row["tool"] = {"name": name, "description": description,
                           "inputSchema": _input(name), "outputSchema": _output(name),
                           "annotations": {"readOnlyHint": op.effect == "read", "destructiveHint": relay,
                                           "idempotentHint": True, "openWorldHint": False}}
        else:
            row["reason"] = _RESERVED[name]
        result[name] = row
    return {"schema_version": "jai-web-mcp-tool-matrix/1", "api_version": API_VERSION,
            "operations": deepcopy(result)}
