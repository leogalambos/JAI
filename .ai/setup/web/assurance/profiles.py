# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Provider-neutral profile ceilings and canonical command projection."""

from __future__ import annotations

from dataclasses import dataclass

PROFILE_IDS = ("A", "B-read", "B0", "B1", "C")
CAPABILITIES = (
    "activation", "update", "packaged-reference", "script-execution", "selective-loading",
    "transport-attach", "authentication", "read", "write", "artifact-transfer",
    "persistence-recovery", "native-delegation", "context-isolation", "capture-integrity",
    "reviewer-enforcement", "handoff-integrity", "authority-request", "receipt-verification",
    "authority-application", "acceptance", "release", "api-dispatch", "budget-readiness",
    "draft-checkpoint", "draft-feasibility", "draft-production",
)
TRACE_REQUIRED = frozenset({
    "script-execution", "selective-loading", "native-delegation", "context-isolation",
    "capture-integrity", "reviewer-enforcement", "handoff-integrity", "receipt-verification",
    "authority-application", "draft-feasibility", "draft-production",
})
NATIVE_BOUNDARY = frozenset({
    "native-delegation", "context-isolation", "capture-integrity", "reviewer-enforcement",
    "handoff-integrity",
})


@dataclass(frozen=True)
class _Operation:
    effect: str
    purpose: str
    scope: str
    capabilities: tuple[str, ...] = ()
    authority: str | None = None
    principal: str | None = None


def _read(scope, *capabilities):
    return _Operation("read", "read", scope, capabilities)


def _write(*capabilities):
    return _Operation("write", "execute", "engagement:write", capabilities)


# Effect and scope are server-owned by stable operation ID. Host labels and MCP annotations are display metadata.
OPERATIONS = {
    "read_reference": _read("catalog:read", "packaged-reference"),
    "draft": _Operation("draft", "draft", "draft:write"),
    "sandbox_helper": _Operation("helper", "draft", "draft:write", ("script-execution",)),
    "draft_checkpoint_import": _Operation("draft", "draft", "draft:write", ("draft-checkpoint",)),
    "draft_checkpoint_export": _Operation("draft", "draft", "draft:read", ("draft-checkpoint",)),
    "draft_checkpoint_handoff": _Operation("draft", "draft", "draft:read", ("draft-checkpoint",)),
    "jai_capabilities": _read("catalog:read"),
    "jai_route": _read("catalog:read"),
    "jai_get_contract": _read("catalog:read"),
    "jai_list_workflows": _read("catalog:read"),
    "jai_get_status": _read("engagement:read"),
    "jai_get_draft": _read("engagement:read"),
    "jai_list_escalations": _read("engagement:read"),
    "jai_get_dossier": _read("engagement:read"),
    "jai_authority_status": _read("engagement:read"),
    "jai_verify": _read("engagement:read"),
    "jai_get_artifact": _read("artifact:read", "artifact-transfer"),
    "jai_create_engagement": _write(),
    "jai_get_assignment": _write(),
    "jai_submit_result": _Operation("write", "draft", "engagement:write"),
    "jai_prepare_authority": _write("authority-request"),
    "jai_submit_receipt": _Operation("write", "execute", "receipt:submit", ("receipt-verification",),
                                     principal="operator"),
    "jai_resume": _write(),
    "jai_import_evidence": _write("artifact-transfer"),
    "jai_dispatch": _Operation("dispatch", "execute", "job:dispatch"),
    "jai_job_status": _read("engagement:read"),
    "jai_cancel_job": _Operation("write", "execute", "job:dispatch"),
    "admit_capture": _Operation("write", "execute", "capture:admit", principal="service"),
    "admit_independent_review": _Operation("write", "execute", "review:admit", principal="service"),
    "apply_authority": _Operation("write", "execute", "receipt:submit", ("authority-application",),
                                  authority="delivery-change", principal="authority"),
    "accept": _Operation("write", "approval", "receipt:submit", ("authority-application", "acceptance"),
                         authority="delivery-accept", principal="authority"),
    "release": _Operation("write", "release", "receipt:submit", ("authority-application", "release"),
                          authority="delivery-release", principal="authority"),
}
_LOCAL = frozenset({"read_reference", "draft", "sandbox_helper"})
_READS = frozenset({
    "jai_capabilities", "jai_route", "jai_get_contract", "jai_list_workflows", "jai_get_status",
    "jai_list_escalations", "jai_get_dossier", "jai_authority_status", "jai_verify", "jai_get_artifact",
})
_B0 = _READS | frozenset({
    "draft", "jai_create_engagement", "jai_get_draft", "jai_get_assignment", "jai_submit_result", "jai_prepare_authority",
    "jai_resume", "jai_import_evidence", "jai_submit_receipt", "apply_authority",
})
_B1 = _B0 | frozenset({
    "jai_dispatch", "jai_job_status", "jai_cancel_job", "admit_capture", "admit_independent_review",
    "accept", "release",
})
_C = _LOCAL | frozenset({
    "draft_checkpoint_import", "draft_checkpoint_export", "draft_checkpoint_handoff",
})
CEILINGS = {"A": _LOCAL, "B-read": _READS, "B0": _B0, "B1": _B1, "C": _C}
# B0/B1 readiness is write-capable even when the immediate operation is read-only.
PROFILE_REQUIREMENTS = {
    "A": frozenset({"activation", "packaged-reference"}),
    "C": frozenset({"activation", "packaged-reference", "draft-checkpoint", "draft-feasibility", "draft-production"}),
    "B-read": frozenset({"activation", "transport-attach", "authentication", "read"}),
    "B0": frozenset({"activation", "transport-attach", "authentication", "read", "write", "persistence-recovery"}),
    "B1": frozenset({"activation", "transport-attach", "authentication", "read", "write", "persistence-recovery"})
        | NATIVE_BOUNDARY,
}
ENDORSEMENTS = {
    "accept": frozenset({"capture", "independent-review", "handoff"}),
    "release": frozenset({"capture", "independent-review", "handoff", "accepted-output", "owner-release", "production-release"}),
}
_NATIVE_FIRST = frozenset({"admit_capture", "admit_independent_review", "accept", "release", "jai_dispatch", "jai_cancel_job"})
_READ_COMMANDS = {
    "guide": ("read_reference", "jai_get_contract"),
    "fabric-report": (None, "jai_verify"),
}


def _command_operation(identifier, profile):
    if identifier == "sabsa":
        return {"A": None, "B-read": None, "B0": None, "B1": "jai_dispatch", "C": "draft"}[profile]
    if identifier in _READ_COMMANDS:
        return _READ_COMMANDS[identifier][0 if profile in {"A", "C"} else 1]
    if identifier in {"demo", "profile", "stats"} or profile == "B-read":
        return None
    return "draft"


def profile_matrix():
    """Return a fresh JSON-ready map of design profiles and operation ceilings.

    Returns:
        Stable profile and operation IDs with effects, requirements and scope.
    """
    profiles = {
        pid: {"design_supported": True, "optional": pid == "C", "authorization": "separate",
              "qualification": "unqualified", "transport": "mcp" if pid.startswith("B") else "local",
              "provider_api": "optional-authorized" if pid == "B1" else "disabled",
              "required_capabilities": sorted(PROFILE_REQUIREMENTS[pid]), "operations": sorted(CEILINGS[pid])}
        for pid in PROFILE_IDS
    }
    return {
        "schema_version": "jai-web-profile-matrix/1", "profiles": profiles,
        "capabilities": {cap: {"live_trace_required": cap in TRACE_REQUIRED} for cap in CAPABILITIES},
        "operations": {
            name: {"effect": op.effect, "purpose": op.purpose, "scope": op.scope,
                   "required_capabilities": list(op.capabilities), "authority_purpose": op.authority,
                   "principal": op.principal, "qualified_carrier": name in _NATIVE_FIRST}
            for name, op in sorted(OPERATIONS.items())
        },
    }


def command_matrix(validated_ir, bindings, *, disposition="active"):
    """Project exact canonical commands and explicit host invocation overlays.

    Args:
        validated_ir: An inventory already accepted by the canonical IR reader.
        bindings: Canonical-command IDs mapped to declared invocation aliases.
            Bindings describe syntax only. Missing aliases remain unobserved.
        disposition: Active, deferred or unsupported host-surface declaration.
    Returns:
        JSON-ready command matrix with per-profile design support and required
        capabilities, keyed by canonical command ID.
    Raises:
        ValueError: Invalid host aliases or aliases bound to an unknown command.
    """
    if disposition not in {"active", "deferred", "unsupported"}:
        raise ValueError("invalid host disposition")
    commands = validated_ir["records"]["command"]
    if not isinstance(bindings, dict) or set(bindings) - set(commands):
        raise ValueError("unknown host command binding")
    aliases = set()
    for values in bindings.values():
        if not isinstance(values, list) or not values:
            raise ValueError("invalid invocation aliases")
        for value in values:
            if (not isinstance(value, str) or not value.isprintable()
                    or not 1 <= len(value) <= 100 or value.strip() != value or value.casefold() in aliases):
                raise ValueError("invalid or duplicate invocation alias")
            aliases.add(value.casefold())
    result = {}
    for command, row in sorted(commands.items()):
        entries = {}
        for profile in PROFILE_IDS:
            action = _command_operation(command, profile) if disposition == "active" else None
            required = PROFILE_REQUIREMENTS[profile] | set(OPERATIONS[action].capabilities) if action else set()
            if action and profile.startswith("B") and OPERATIONS[action].effect in {"write", "dispatch"}:
                required |= {"write"}
            entries[profile] = {
                "operation": action,
                "support": ("deferred" if disposition == "deferred" else "unavailable" if action is None
                            else "draft-only" if action == "draft" else "supported"),
                "required_capabilities": sorted(required),
                "qualified_carrier": profile == "B1" and action is not None,
                "caller_scope": OPERATIONS[action].scope if action is not None else None,
            }
        result[command] = {
            "source_paths": list(row["source_paths"]),
            "native_aliases": list(row["data"]["aliases"]),
            "host_aliases": sorted(bindings.get(command, [])), "host_invocation_verified": False,
            "profiles": entries,
        }
    return {"schema_version": "jai-web-command-matrix/1", "commands": result}
