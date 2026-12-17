# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""In-process admission and browser handoff checks for a future HTTP adapter."""

from collections import deque
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
import ipaddress
import re
from threading import Lock
import time
from urllib.parse import urlsplit
from uuid import uuid4

from .config import Deployment, PRIVATE_TUNNEL

_HEADER = re.compile(r"[!#$%&'*+.^_`|~0-9A-Za-z-]+", flags=re.ASCII)
_NONCE = re.compile(r"[A-Za-z0-9_-]{32,128}", flags=re.ASCII)
_DIGEST = re.compile(r"[a-f0-9]{64}", flags=re.ASCII)
_UNTRUSTED_FORWARDING = frozenset({"forwarded", "x-real-ip", "via"})
_MAX_HEADER_COUNT = 40
_MAX_HEADER_BYTES = 16_384


class Rejected(ValueError):
    """Ingress rejection with a static code and fresh correlation ID."""

    def __init__(self, code: str):
        """Associate a server-owned code with an opaque correlation ID."""
        self.code = code
        self.correlation_id = uuid4().hex
        super().__init__(code)


def _header_map(headers):
    if len(headers) > _MAX_HEADER_COUNT:
        raise Rejected("INVALID_INPUT")
    result = {}
    total = 0
    for name, value in headers:
        total += len(name) + len(value)
        if (total > _MAX_HEADER_BYTES or not _HEADER.fullmatch(name)
                or any(not 32 <= ord(char) <= 126 for char in value)):
            raise Rejected("INVALID_INPUT")
        key = name.lower()
        if key in result or key in _UNTRUSTED_FORWARDING or key.startswith("x-forwarded-"):
            raise Rejected("INVALID_INPUT")
        result[key] = value
    return result


def discard_x_forwarded_metadata(headers: list[tuple[bytes, bytes]]) -> list[tuple[bytes, bytes]]:
    """Drop well-formed X-Forwarded fields at a caller-verified private transport boundary.

    The caller must establish the dedicated peer before invoking this function.
    Preserve the original list on invalid framing or a limit violation so the
    ordinary ingress check can reject it. Other headers pass through unchanged.
    """
    forwarded = [(name, value) for name, value in headers if name.lower().startswith(b"x-forwarded-")]
    if (not forwarded or len(headers) > _MAX_HEADER_COUNT
            or sum(len(name) + len(value) for name, value in headers) > _MAX_HEADER_BYTES
            or len({name.lower() for name, _ in forwarded}) != len(forwarded)
            or any(not _HEADER.fullmatch(name.decode("latin-1"))
                   or any(not 32 <= byte <= 126 for byte in value) for name, value in forwarded)):
        return headers
    return [(name, value) for name, value in headers if not name.lower().startswith(b"x-forwarded-")]


class Ingress:
    """Validate original HTTP metadata and bound admissions for a single-user listener."""

    def __init__(self, deployment: Deployment, *, clock: Callable[[], float] = time.monotonic):
        """Share one deployment-wide admission budget using the supplied monotonic clock."""
        self._config = deployment
        self._clock = clock
        self._lock = Lock()
        self._active = 0
        self._arrivals = deque()
        self._resource = urlsplit(deployment.resource)
        self._browser = urlsplit(deployment.browser_handoff) if deployment.browser_handoff else None

    @contextmanager
    def admit(self, *, peer: str, method: str, target: str,
              headers: Sequence[tuple[str, str]], body_bytes: int,
              browser: bool = False, discovery: bool = False) -> Iterator[str | None]:
        """Hold an admission slot until the caller finishes work.

        Args:
            peer: Actual socket peer address supplied by the adapter.
            method: Original HTTP method.
            target: Original request target including any query string.
            headers: Original, unmerged header pairs.
            body_bytes: Declared length at admission or measured length for a bounded body.
            browser: Select the dedicated browser handoff path using server routing.
            discovery: Select the resource's public metadata GET path using server routing.
        Yields:
            Bearer header value for MCP, or None for a browser request.
        Raises:
            Rejected: Invalid request metadata or exhausted global admission budget.
        """
        if self._config.auth_mode == PRIVATE_TUNNEL and (browser or discovery):
            raise Rejected("FORBIDDEN")
        if type(body_bytes) is not int or not 0 <= body_bytes <= self._config.max_request_bytes:
            raise Rejected("INVALID_INPUT")
        try:
            direct_peer = ipaddress.ip_address(peer)
        except ValueError:
            raise Rejected("FORBIDDEN") from None
        if not direct_peer.is_loopback:
            raise Rejected("FORBIDDEN")
        mapping = _header_map(headers)
        endpoint = self._browser if browser else self._resource
        if endpoint is None or mapping.get("host") != endpoint.netloc:
            raise Rejected("FORBIDDEN")
        expected_path = urlsplit(self._config.protected_resource_metadata_url).path if discovery else endpoint.path
        if target != expected_path:
            raise Rejected("FORBIDDEN")
        origin = mapping.get("origin")
        expected_origin = f"https://{endpoint.netloc}"
        if browser:
            if method != "POST" or origin != expected_origin or "authorization" in mapping:
                raise Rejected("FORBIDDEN")
        elif (method not in {"POST", "GET", "DELETE"} or (origin is not None and origin != expected_origin)
              or "cookie" in mapping):
            raise Rejected("FORBIDDEN")
        if discovery and (method != "GET" or body_bytes or "transfer-encoding" in mapping):
            raise Rejected("FORBIDDEN")
        self._reserve()
        try:
            yield mapping.get("authorization")
        finally:
            with self._lock:
                self._active -= 1

    def _reserve(self):
        with self._lock:
            now = self._clock()
            while self._arrivals and self._arrivals[0] <= now - 60:
                self._arrivals.popleft()
            if self._active >= self._config.max_inflight or len(self._arrivals) >= self._config.requests_per_minute:
                raise Rejected("RATE_LIMITED")
            self._arrivals.append(now)
            self._active += 1


def check_browser_proof(session: object, nonce: object, *, basis: str,
                        consume: Callable[[object, str, str], bool]) -> None:
    """Require a purpose-bound CSRF nonce after browser ingress and session authentication.

    Args:
        session: Opaque verified browser session supplied by trusted server code.
        nonce: CSRF header supplied by the browser.
        basis: Exact server-selected authority request digest.
        consume: Trusted browser session store operation. It atomically verifies the
            session, expiry and nonce binding to basis and consumes the nonce.
    Raises:
        Rejected: Missing or rejected proof, including a replay or unavailable store.
    """
    if (session is not None and type(nonce) is str and _NONCE.fullmatch(nonce)
            and type(basis) is str and _DIGEST.fullmatch(basis)):
        try:
            if consume(session, nonce, basis) is True:
                return
        except Exception:
            pass
    raise Rejected("FORBIDDEN")
