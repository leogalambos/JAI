# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Transport admission seam for a stateless Streamable HTTP SDK adapter."""

from collections.abc import Iterator, Sequence
from contextlib import contextmanager

from authentication.config import Deployment
from authentication.ingress import Ingress, Rejected
from authentication.oauth import Authenticator, Principal


class ToolIngress:
    """Apply authentication ingress and restrict the SDK handoff to authenticated stateless POST."""

    def __init__(self, deployment: Deployment, authenticator: Authenticator):
        """Bind shared limits and an explicit authenticator to a validated deployment."""
        self._ingress = Ingress(deployment)
        self._authenticate = authenticator.authenticate

    @contextmanager
    def admit(self, *, scheme: str, peer: str, method: str, target: str,
              headers: Sequence[tuple[str, str]], body_bytes: int) -> Iterator[str]:
        """Yield the separate bearer slot while the caller owns the authentication admission.

        Args:
            scheme: Server-verified HTTPS scheme from trusted listener or proxy metadata.
            peer: Actual socket peer, before proxy rewriting.
            method: HTTP method from the request line.
            target: Exact raw request path including a query suffix if supplied.
            headers: Original uncombined headers. The server must cap bytes while reading.
            body_bytes: Declared length at admission or measured length for a bounded body.
        Yields:
            Verified bearer slot for SDK dispatch. Tool callbacks recheck current grants.
        Raises:
            Rejected: Invalid origin, metadata, transport parameters or missing bearer.
        """
        if scheme != "https" or method != "POST":
            raise Rejected("FORBIDDEN")
        with self._ingress.admit(peer=peer, method=method, target=target,
                                 headers=headers, body_bytes=body_bytes) as bearer:
            fields = {name.lower(): value for name, value in headers}
            if "mcp-session-id" in fields:
                raise Rejected("UNSUPPORTED_CAPABILITY")
            accepts = {part.strip().lower() for part in fields.get("accept", "").split(",")}
            if (fields.get("content-type", "").lower() not in ("application/json", "application/json; charset=utf-8")
                    or not {"application/json", "text/event-stream"} <= accepts):
                raise Rejected("INVALID_INPUT")
            try:
                principal = self._authenticate(bearer) if bearer is not None else None
            except Exception:
                principal = None
            if type(principal) is not Principal or principal.kind != "operator":
                raise Rejected("UNAUTHENTICATED")
            yield bearer
