# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Apply assurance authorization to freshly authenticated calls outside the local daemon service."""

from collections.abc import Callable
from dataclasses import dataclass
import re
import time
from uuid import uuid4

from assurance.contracts import evaluate
from assurance.profiles import OPERATIONS
from .oauth import Authenticator, Principal, _identifier

_DIGEST = re.compile(r"[a-f0-9]{64}", flags=re.ASCII)


@dataclass(frozen=True)
class ObjectPolicy:
    """Trusted resolver result for the exact engagement/object lookup.

    revision and context use the existing assurance contracts. The context carries
    current native policy, capability evidence and scope. The boundary supplies
    the actor and withholds authority and budget facts from the MCP channel.
    """

    tenant: str
    owner: str
    engagement: str
    object_id: str
    revision: str
    context: dict


@dataclass(frozen=True)
class Decision:
    """Redacted authorization result with a server correlation ID and optional caller."""

    code: str
    correlation_id: str
    principal: Principal | None = None


class Authorization:
    """A standalone decision boundary for trusted handlers that do not use local daemon."""

    def __init__(self, authenticator: Authenticator,
                 resolve: Callable[[Principal, str, str, str], ObjectPolicy | None], *,
                 clock: Callable[[], int] = lambda: int(time.time())):
        """Bind the authenticator and a trusted resolver for exact caller-visible targets.

        The resolve callback receives the authenticated caller, operation, engagement
        and object ID. It returns None for absent objects or those the caller may not
        know exist. For visible objects it supplies current assurance policy and evidence.
        """
        self._authenticate = authenticator.authenticate
        self._resolve = resolve
        self._clock = clock

    def authorize(self, authorization: object, *, operation: str, profile: str,
                  engagement: str, object_id: str, revision: str, payload_sha256: str) -> Decision:
        """Authenticate and evaluate an exact operation under current object and assurance policy.

        Args:
            authorization: Separate bearer header slot populated by trusted ingress.
            operation: Handler-selected assurance operation ID, independent of client effect labels.
            profile: Requested MCP profile.
            engagement: Exact engagement ID or the handler's catalog namespace.
            object_id: Exact object ID from validated operation input.
            revision: Expected assurance revision digest.
            payload_sha256: Digest of the handler's validated payload.
        Returns:
            A redacted decision whose principal is available only on success. Call inside
            the consuming transaction before a state effect or replay lookup.
        """
        correlation = uuid4().hex

        def denied(code):
            return Decision(code, correlation)

        try:
            principal = self._authenticate(authorization)
            if principal is None:
                return denied("UNAUTHENTICATED")
            if type(operation) is not str or operation not in OPERATIONS:
                return denied("UNSUPPORTED_CAPABILITY")
            if operation not in principal.operations:
                return denied("FORBIDDEN")
            if type(profile) is not str or profile not in {"B-read", "B0", "B1"}:
                return denied("FORBIDDEN")
            if (not all(_identifier(part) for part in (engagement, object_id))
                    or not all(type(pin) is str and _DIGEST.fullmatch(pin) for pin in (revision, payload_sha256))):
                return denied("INVALID_INPUT")
            try:
                target = self._resolve(principal, operation, engagement, object_id)
            except Exception:
                return denied("NOT_FOUND")
            if (type(target) is not ObjectPolicy
                    or (target.tenant, target.owner, target.engagement, target.object_id)
                    != (principal.tenant, principal.subject, engagement, object_id)):
                return denied("NOT_FOUND")
            fields = {"tenant": principal.tenant, "engagement": engagement,
                      "object": object_id, "revision": target.revision}
            context = target.context | {
                "actor": fields | {"subject": principal.subject,
                                   "kind": principal.kind, "authenticated": True,
                                   "scopes": sorted(principal.scopes), "operations": sorted(principal.operations)},
                "native_request_sha256": None, "authority": None, "endorsements": [], "budget": None,
            }
            carrier = context["carrier"]["kind"] if profile == "B1" else "none"
            decision = evaluate({
                "schema_version": "jai-web-request/1", "id": correlation, "mode": "live",
                "profile": profile, "operation": operation, "purpose": OPERATIONS[operation].purpose,
                "command": None, "carrier": carrier, "origin": "ordinary", "opt_in": False,
                "payload_sha256": payload_sha256, **fields,
            }, context, now=self._clock())
            reason = decision["reason"]
            if decision["outcome"] == "allow":
                # Disclose a stale client revision only after policy permits access to the current object.
                if revision != target.revision:
                    return denied("STALE_REVISION")
                return Decision("AUTHORIZED", correlation, principal)
            if reason in {"OBJECT_NOT_AUTHORIZED", "NATIVE_POLICY_DENIED", "INVALID_REQUEST", "INVALID_CONTEXT"}:
                return denied("NOT_FOUND")
            if decision["outcome"] == "blocked":
                return denied("UNSUPPORTED_CAPABILITY")
            return denied("FORBIDDEN")
        except Exception:
            return denied("FORBIDDEN")
