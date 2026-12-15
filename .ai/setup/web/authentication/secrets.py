# SPDX-License-Identifier: BSD-4-Clause
# Copyright (c) 2026 Leo Galambos and the Egothor team
"""Purpose-separated references to credentials injected by a trusted server supervisor."""

from collections.abc import Callable
from dataclasses import dataclass, field
from enum import Enum
import re
from typing import Protocol


class Purpose(Enum):
    """Distinguish credentials for the OAuth verifier and optional provider clients."""

    OAUTH_INTROSPECTION = "oauth-introspection"
    PROVIDER_API = "provider-api"


@dataclass(frozen=True, repr=False)
class Secret:
    """In-memory injected value with an explicit UTC expiry enforced by the consumer."""

    value: str = field(repr=False)
    expires_at: int


class SecretStore(Protocol):
    """Read an owner-provisioned secret by purpose. Errors are treated as refusal."""

    def get(self, purpose: Purpose) -> Secret | None:
        """Return the secret for purpose or None when absent or refused."""
        ...


class InjectedSecrets:
    """A trusted callback adapter with no filesystem, environment or account reads."""

    def __init__(self, lookup: Callable[[Purpose], Secret | None]):
        """Bind the owner-controlled lookup callable, which must be local and bounded."""
        self._lookup = lookup

    def get(self, purpose: Purpose) -> Secret | None:
        """Retrieve purpose, suppress backend errors and refuse unknown credential classes."""
        if not isinstance(purpose, Purpose):
            return None
        try:
            secret = self._lookup(purpose)
        except Exception:
            return None
        return secret if type(secret) is Secret else None


def introspection_secret(store: SecretStore, now: int) -> str | None:
    """Return a live, printable OAuth client secret from store at UTC now, or None."""
    try:
        secret = store.get(Purpose.OAUTH_INTROSPECTION)
        if (type(secret) is Secret and type(secret.expires_at) is int and secret.expires_at > now
                and type(secret.value) is str and re.fullmatch(r"[!-~]{1,512}", secret.value)):
            return secret.value
    except Exception:
        return None
    return None
