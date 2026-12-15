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
    issuer: str
    introspection_endpoint: str
    resource: str
    introspection_client_id: str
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

    def __post_init__(self):
        """Reject invalid configuration even when constructed directly by server code."""
        document = vars(self).copy()
        if self.browser_handoff is None:
            del document["browser_handoff"]
        try:
            if not _SCHEMA.is_valid(document):
                raise ValueError
            # JSON Schema considers whole-valued floats integers. The runtime limit types are exact.
            if any(type(value) is not int for key, value in document.items()
                   if _SCHEMA.schema["properties"][key].get("type") == "integer"):
                raise ValueError
            issuer = _https(self.issuer)
            endpoint = _https(self.introspection_endpoint)
            resource = _https(self.resource)
            if (issuer.netloc != endpoint.netloc or not endpoint.path.strip("/")
                    or self.issuer == self.introspection_endpoint or not resource.path.strip("/")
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

    def protected_resource_metadata(self) -> dict:
        """Return RFC 9728 metadata with exact configured resource and issuer identifiers."""
        from .oauth import MCP_SCOPES

        return {
            "resource": self.resource,
            "authorization_servers": [self.issuer],
            "scopes_supported": sorted(MCP_SCOPES),
            "bearer_methods_supported": ["header"],
        }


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
