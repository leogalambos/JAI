# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Transport admission seam for a stateless Streamable HTTP SDK adapter."""

from collections.abc import Iterator, Sequence
from contextlib import contextmanager

from authentication.config import Deployment, PRIVATE_TUNNEL
from authentication.ingress import Ingress, Rejected
from authentication.oauth import Authenticator, Principal
from authentication.tunnel import TunnelAuthenticator

_IDENTITY_HEADERS = {"x-user", "x-user-id", "x-auth-user", "x-remote-user", "remote-user", "x-ssl-client-cert"}


class ToolIngress:
    """Apply authentication ingress and restrict the SDK handoff to authenticated stateless POST."""

    def __init__(self, deployment: Deployment, authenticator: Authenticator | TunnelAuthenticator, *,
                 oauth_discovery: bool = False):
        """Bind shared limits and an explicit authenticator to a validated deployment."""
        self._private = deployment.auth_mode == PRIVATE_TUNNEL
        if self._private != isinstance(authenticator, TunnelAuthenticator) or (self._private and oauth_discovery):
            raise ValueError("authentication mode mismatch")
        self._ingress = Ingress(deployment)
        self._authenticate = authenticator.authenticate
        self._oauth_discovery = oauth_discovery

    @contextmanager
    def admit(self, *, scheme: str, peer: str, method: str, target: str,
              headers: Sequence[tuple[str, str]], body_bytes: int,
              discovery: bool = False, transport_proof: object = None) -> Iterator[object]:
        """Yield a credential or local transport proof during an admission.

        Args:
            scheme: Server-verified HTTPS scheme from trusted listener or proxy metadata.
            peer: Actual socket peer, before proxy rewriting.
            method: HTTP method from the request line.
            target: Exact raw request path including a query suffix if supplied.
            headers: Original uncombined headers. The server must cap bytes while reading.
            body_bytes: Declared length at admission or measured length for a bounded body.
            discovery: Server-selected public metadata route, enabled by the OAuth binding.
            transport_proof: In-process marker supplied by the verified local TLS adapter.
        Yields:
            Verified authentication input for SDK dispatch. Tool callbacks recheck current grants.
        Raises:
            Rejected: Invalid origin, metadata, transport parameters or missing bearer.
        """
        if scheme != "https" or ((method != "POST" or discovery) and not self._oauth_discovery):
            raise Rejected("FORBIDDEN")
        with self._ingress.admit(peer=peer, method=method, target=target,
                                 headers=headers, body_bytes=body_bytes, discovery=discovery) as bearer:
            if discovery:
                yield None
                return
            fields = {name.lower(): value for name, value in headers}
            if "mcp-session-id" in fields:
                raise Rejected("UNSUPPORTED_CAPABILITY")
            if not self._oauth_discovery:
                self._check_post(fields)
            if self._private and ("authorization" in fields or _IDENTITY_HEADERS & fields.keys()
                                  or any(name.startswith("x-jai-") for name in fields)):
                raise Rejected("FORBIDDEN")
            credential = transport_proof if self._private else bearer
            try:
                principal = self._authenticate(credential) if credential is not None else None
            except Exception:
                principal = None
            if type(principal) is not Principal or principal.kind != "operator":
                raise Rejected("FORBIDDEN" if self._private else "UNAUTHENTICATED")
            if self._oauth_discovery and method == "POST":
                self._check_post(fields)
            yield credential

    @staticmethod
    def _check_post(fields):
        accepts = {part.strip().lower() for part in fields.get("accept", "").split(",")}
        if (fields.get("content-type", "").lower() not in ("application/json", "application/json; charset=utf-8")
                or not {"application/json", "text/event-stream"} <= accepts):
            raise Rejected("INVALID_INPUT")
