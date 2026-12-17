# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Validate the v1 deployment configuration without opening listeners or contacting the IdP."""

import argparse
from dataclasses import dataclass
import ipaddress
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from jsonschema import Draft202012Validator

_SCHEMA = Draft202012Validator(json.loads(Path(__file__).with_name("config.schema.json").read_bytes()))
_DNS = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")
_PATH = re.compile(r"(?:/[A-Za-z0-9._~-]+)*/?")
_MAX_CONFIG_BYTES = 16_384
OAUTH = "oauth"
PRIVATE_TUNNEL = "private-tunnel-single-user"


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON member")
        result[key] = value
    return result


def _invalid_constant(_):
    raise ValueError("invalid JSON constant")


def _https(value):
    parts = urlsplit(value)
    host = parts.hostname
    if not host or parts.scheme != "https" or not _PATH.fullmatch(parts.path):
        raise ValueError("HTTPS endpoint required")
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        if len(host) > 253 or not all(_DNS.fullmatch(label) for label in host.split(".")):
            raise ValueError("invalid DNS host") from None
        authority = host
    else:
        authority = f"[{address}]" if address.version == 6 else str(address)
    if parts.port is not None:
        if not 1 <= parts.port <= 65535 or parts.port == 443:
            raise ValueError("invalid HTTPS port")
        authority += f":{parts.port}"
    if value != f"https://{authority}{parts.path}" or {".", ".."} & set(parts.path.split("/")):
        raise ValueError("noncanonical HTTPS endpoint")
    return parts


def _local_host(host):
    return host in {"127.0.0.1", "::1", "localhost"}


@dataclass(frozen=True)
class Deployment:
    """Immutable deployment settings. Use from_json for untrusted configuration bytes."""

    schema_version: str
    issuer: str | None = None
    introspection_endpoint: str | None = None
    resource: str = ""
    introspection_client_id: str | None = None
    bind: str = "127.0.0.1"
    port: int = 18791
    exposure: str = "loopback"
    browser_handoff: str | None = None
    clock_skew_seconds: int = 0
    introspection_timeout_seconds: int = 3
    max_request_bytes: int = 365_000
    max_inflight: int = 4
    requests_per_minute: int = 60
    request_timeout_seconds: int = 15
    auth_mode: str = OAUTH

    def __post_init__(self):
        """Reject invalid configuration even when constructed directly by server code."""
        document = vars(self).copy()
        for key in ("issuer", "introspection_endpoint", "introspection_client_id", "browser_handoff"):
            if document[key] is None:
                del document[key]
        if self.auth_mode == PRIVATE_TUNNEL:
            for key, default in (("clock_skew_seconds", 0), ("introspection_timeout_seconds", 3)):
                if type(document.get(key)) is int and document[key] == default:
                    del document[key]
        try:
            if not _SCHEMA.is_valid(document):
                raise ValueError
            # JSON Schema considers whole-valued floats integers. The runtime limit types are exact.
            if any(type(value) is not int for key, value in document.items()
                   if _SCHEMA.schema["properties"][key].get("type") == "integer"):
                raise ValueError
            resource = _https(self.resource)
            if not resource.path.strip("/"):
                raise ValueError
            if self.auth_mode == PRIVATE_TUNNEL:
                if resource.hostname not in {"localhost", self.bind} or resource.port != self.port:
                    raise ValueError
                return
            issuer = _https(self.issuer)
            endpoint = _https(self.introspection_endpoint)
            if (issuer.netloc != endpoint.netloc or not endpoint.path.strip("/")
                    or self.issuer == self.introspection_endpoint
                    or self.introspection_timeout_seconds >= self.request_timeout_seconds):
                raise ValueError
            if (self.exposure == "loopback") != _local_host(resource.hostname):
                raise ValueError
            if self.browser_handoff is not None:
                browser = _https(self.browser_handoff)
                if (not browser.path.strip("/") or browser.hostname == resource.hostname
                        or (self.exposure == "loopback") != _local_host(browser.hostname)):
                    raise ValueError
        except (ValueError, TypeError):
            raise ValueError("INVALID_CONFIG") from None

    @classmethod
    def from_json(cls, raw: bytes) -> "Deployment":
        """Return validated settings from bounded UTF-8 raw bytes or raise ValueError."""
        try:
            if type(raw) is not bytes or len(raw) > _MAX_CONFIG_BYTES:
                raise ValueError
            document = json.loads(raw.decode("utf-8"), object_pairs_hook=_pairs, parse_constant=_invalid_constant)
            if type(document) is not dict or not _SCHEMA.is_valid(document):
                raise ValueError
            return cls(**document)
        except (TypeError, ValueError, RecursionError):
            raise ValueError("INVALID_CONFIG") from None

    def protected_resource_metadata(self, *, scopes: frozenset[str] | None = None) -> dict:
        """Return RFC 9728 metadata for the exact resource and issuer.

        Args:
            scopes: An explicit subset of supported MCP scopes, or None for all.
        Raises:
            ValueError: A provided scope is outside the MCP vocabulary.
        """
        from .oauth import MCP_SCOPES

        if self.auth_mode != OAUTH or (scopes is not None and not scopes <= MCP_SCOPES):
            raise ValueError("INVALID_CONFIG")
        return {
            "resource": self.resource,
            "authorization_servers": [self.issuer],
            "scopes_supported": sorted(MCP_SCOPES if scopes is None else scopes),
            "bearer_methods_supported": ["header"],
        }

    @property
    def protected_resource_metadata_url(self) -> str:
        """Return the RFC 9728 path-specific discovery URL for the configured resource."""
        if self.auth_mode != OAUTH:
            raise ValueError("INVALID_CONFIG")
        resource = urlsplit(self.resource)
        return f"https://{resource.netloc}/.well-known/oauth-protected-resource{resource.path}"


def main(argv: list[str] | None = None) -> int:
    """Check one config file from argv and return an exit code, without loading any secret."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config", type=Path)
    args = parser.parse_args(argv)
    try:
        with args.config.open("rb") as stream:
            Deployment.from_json(stream.read(_MAX_CONFIG_BYTES + 1))
    except (OSError, ValueError):
        print("INVALID_CONFIG")
        return 2
    print("OK (configuration only)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
