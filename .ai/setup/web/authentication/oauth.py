# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Authenticate opaque OAuth access tokens through a pinned RFC 7662 HTTPS endpoint."""

import base64
from collections.abc import Callable
from dataclasses import dataclass
from hmac import compare_digest
import http.client
import json
from queue import Empty, Queue
import re
import socket
import ssl
from threading import BoundedSemaphore, Thread, Timer
import time
from urllib.parse import quote_plus, urlencode, urlsplit

from assurance.profiles import OPERATIONS
from .config import Deployment, OAUTH, _invalid_constant, _pairs
from .secrets import SecretStore, introspection_secret

_OPERATIONS = frozenset(name for name, operation in OPERATIONS.items()
                        if name.startswith("jai_") and not operation.principal
                        and not operation.authority) | {"jai_submit_receipt"}
MCP_SCOPES = frozenset(OPERATIONS[name].scope for name in _OPERATIONS) | {"receipt:submit"}
_TOKEN = re.compile(r"(?i:Bearer) ([A-Za-z0-9_~+/-]{1,4096}={0,2})", flags=re.ASCII)
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._~:@/-]{0,127}", flags=re.ASCII)
_MAX_RESPONSE = 8192


def _identifier(value):
    return type(value) is str and bool(_IDENTIFIER.fullmatch(value))


@dataclass(frozen=True)
class Enrollment:
    """Owner enrollment matching the exact IdP subject and OAuth client, with local grants."""

    subject: str
    client_id: str
    tenant: str
    operations: frozenset[str]


@dataclass(frozen=True)
class Principal:
    """Verified operator context. Private tunnel bindings use server-owned issuer and client labels."""

    tenant: str
    subject: str
    issuer: str
    client_id: str
    scopes: frozenset[str]
    operations: frozenset[str]
    kind: str = "operator"


class Authenticator:
    """Resolve current bearer grants using HTTPS introspection and one local enrollment."""

    def __init__(self, deployment: Deployment, secrets: SecretStore,
                 enrollment: Callable[[], Enrollment | None], *,
                 clock: Callable[[], int] = lambda: int(time.time()), cafile: str | None = None):
        """Bind validated settings, a secret store and a fresh local enrollment lookup.

        Args:
            deployment: Validated owner settings, including the exact resource and issuer.
            secrets: Local and bounded supervisor injection for the introspection credential.
            enrollment: Local and bounded owner lookup. None immediately revokes local access.
            clock: Trusted integral UTC epoch-seconds clock.
            cafile: Optional operator-provisioned CA file. TLS hostname checks remain enabled.
        Raises:
            ValueError: A TLS trust context could not be configured.
        """
        if deployment.auth_mode != OAUTH:
            raise ValueError("INVALID_CONFIG")
        try:
            self._tls = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            if cafile is None:
                self._tls.load_default_certs()
            else:
                self._tls.load_verify_locations(cafile=cafile)
            self._tls.minimum_version = ssl.TLSVersion.TLSv1_2
            self._tls.set_alpn_protocols(["http/1.1"])
        except (OSError, ValueError):
            raise ValueError("INVALID_CONFIG") from None
        self._config = deployment
        self._endpoint = urlsplit(deployment.introspection_endpoint)
        self._secrets = secrets
        self._enrollment = enrollment
        self._clock = clock
        self._slots = BoundedSemaphore(deployment.max_inflight)

    def preflight(self) -> bool:
        """Check startup prerequisites locally, without probing the authorization server."""
        try:
            now = self._clock()
            return (type(now) is int and now >= 0 and self._local_enrollment() is not None
                    and introspection_secret(self._secrets, now) is not None)
        except Exception:
            return False

    def authenticate(self, authorization: object) -> Principal | None:
        """Verify one Authorization header within the configured lookup deadline.

        Args:
            authorization: Header value from trusted ingress, separate from request data.
        Returns:
            A verified current principal, or None for any refusal or unavailable verifier.
        """
        if type(authorization) is not str or len(authorization) > 4105:
            return None
        match = _TOKEN.fullmatch(authorization)
        if match is None:
            return None
        try:
            now = self._clock()
            if type(now) is not int or now < 0:
                return None
            enrollment = self._local_enrollment()
            secret = introspection_secret(self._secrets, now)
            if enrollment is None or secret is None:
                return None
            claims = self._inspect(match[1], secret)
            now = self._clock()
            current = self._local_enrollment()
            if (claims is None or type(now) is not int or now < 0 or current is None
                    or (current.subject, current.client_id, current.tenant)
                    != (enrollment.subject, enrollment.client_id, enrollment.tenant)):
                return None
            refreshed_secret = introspection_secret(self._secrets, now)
            if refreshed_secret is None or not compare_digest(refreshed_secret, secret):
                return None
            return self._principal(claims, current, now)
        except Exception:
            return None

    def _local_enrollment(self):
        value = self._enrollment()
        if (type(value) is Enrollment and all(_identifier(part) for part in
                (value.subject, value.client_id, value.tenant))
                and type(value.operations) is frozenset and value.operations <= _OPERATIONS):
            return value
        return None

    def _inspect(self, token, secret):
        if not self._slots.acquire(blocking=False):
            return None
        result = Queue(maxsize=1)

        def lookup():
            try:
                result.put(self._post(token, secret))
            except Exception:
                result.put(None)
            finally:
                self._slots.release()

        # In-flight slots remain held even after the caller times out, including during DNS.
        try:
            Thread(target=lookup, daemon=True).start()
        except RuntimeError:
            self._slots.release()
            return None
        try:
            return result.get(timeout=self._config.introspection_timeout_seconds)
        except Empty:
            return None

    def _post(self, token, secret):
        basic = base64.b64encode(
            f"{quote_plus(self._config.introspection_client_id)}:{quote_plus(secret)}".encode("ascii")
        ).decode("ascii")
        # A fixed endpoint with direct TLS neither follows redirects nor uses environment proxies.
        connection = http.client.HTTPSConnection(self._endpoint.hostname, self._endpoint.port,
                                                 timeout=self._config.introspection_timeout_seconds,
                                                 context=self._tls)
        deadline = time.monotonic() + self._config.introspection_timeout_seconds
        watchdog = None
        try:
            connection.connect()
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return None
            stream = connection.sock

            def end_lookup():
                try:
                    stream.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

            watchdog = Timer(remaining, end_lookup)
            watchdog.daemon = True
            watchdog.start()
            connection.request("POST", self._endpoint.path,
                               urlencode({"token": token, "token_type_hint": "access_token"}),
                               {"Authorization": f"Basic {basic}", "Accept": "application/json",
                                "Content-Type": "application/x-www-form-urlencoded", "Connection": "close"})
            with connection.getresponse() as response:
                if (response.status != 200 or len(response.headers.get_all("Content-Type", [])) != 1
                        or response.headers.get_content_type() != "application/json"):
                    return None
                content_length = response.headers.get_all("Content-Length", [])
                encoding = response.headers.get_all("Transfer-Encoding", [])
                if encoding and ([value.lower() for value in encoding] != ["chunked"] or content_length):
                    return None
                if content_length and (len(content_length) != 1
                        or not re.fullmatch(r"[0-9]{1,5}", content_length[0])
                        or int(content_length[0]) > _MAX_RESPONSE):
                    return None
                raw = response.read(_MAX_RESPONSE + 1)
            if len(raw) <= _MAX_RESPONSE and (not content_length or len(raw) == int(content_length[0])):
                return json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs, parse_constant=_invalid_constant)
        finally:
            if watchdog is not None:
                watchdog.cancel()
            connection.close()
        return None

    def _principal(self, claims, enrollment, now):
        if (type(claims) is not dict or claims.get("active") is not True
                or claims.get("iss") != self._config.issuer
                or claims.get("sub") != enrollment.subject or claims.get("client_id") != enrollment.client_id
                or type(claims.get("token_type")) is not str or claims["token_type"].lower() != "bearer"
                or "cnf" in claims or type(now) is not int or now < 0):
            return None
        audience = claims.get("aud")
        resource = self._config.resource
        if audience not in (resource, [resource]) or claims.get("resource", resource) != resource:
            return None
        expiry = claims.get("exp")
        issued = claims.get("iat", 0)
        earliest = claims.get("nbf", 0)
        skew = self._config.clock_skew_seconds
        if (any(type(stamp) is not int or stamp < 0 for stamp in (expiry, issued, earliest))
                or not max(issued, earliest) < expiry
                or max(issued, earliest) > now + skew or now >= expiry + skew):
            return None
        raw_scope = claims.get("scope")
        if type(raw_scope) is not str or len(raw_scope) > 512:
            return None
        items = raw_scope.split(" ")
        scopes = frozenset(items)
        if len(items) != len(scopes) or not scopes <= MCP_SCOPES:
            return None
        operations = frozenset(name for name in enrollment.operations if OPERATIONS[name].scope in scopes)
        return Principal(enrollment.tenant, enrollment.subject, self._config.issuer,
                         enrollment.client_id, scopes, operations)
