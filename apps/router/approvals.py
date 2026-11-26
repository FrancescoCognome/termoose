"""In-memory, one-shot approval challenges bound to command and scope.

This is a primitive for a future trusted confirmation adapter. It does not
interpret natural-language confirmations and is not wired into the HTTP relay.
"""
from __future__ import annotations

import hashlib
import hmac
import secrets
import threading
import time
from dataclasses import dataclass
from typing import Callable


@dataclass(frozen=True)
class ApprovalChallenge:
    token: str
    expires_at: float


@dataclass(frozen=True)
class _PendingApproval:
    command_digest: str
    scope_digest: str
    expires_at: float


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


class ApprovalRegistry:
    """Issue and consume short-lived approvals for one exact command/scope.

    The token is random, single-use and expires after ttl_seconds. A wrong
    command or scope never consumes the pending token. Pending state exists
    only in memory and is lost on process restart.
    """

    def __init__(
        self,
        ttl_seconds: float = 120.0,
        token_factory: Callable[[], str] | None = None,
        clock: Callable[[], float] = time.time,
    ) -> None:
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be positive")
        self._ttl = ttl_seconds
        self._token_factory = token_factory or (lambda: secrets.token_urlsafe(32))
        self._clock = clock
        self._pending: dict[str, _PendingApproval] = {}
        self._lock = threading.Lock()

    def _purge_expired(self, now: float) -> None:
        expired = [token for token, item in self._pending.items() if item.expires_at <= now]
        for token in expired:
            self._pending.pop(token, None)

    def issue(self, command: str, scope: str) -> ApprovalChallenge:
        if not isinstance(command, str) or not command.strip():
            raise ValueError("command must be a non-empty string")
        if not isinstance(scope, str) or not scope.strip():
            raise ValueError("scope must be a non-empty string")

        now = self._clock()
        with self._lock:
            self._purge_expired(now)
            token = self._token_factory()
            if not isinstance(token, str) or not token or token in self._pending:
                raise RuntimeError("token factory returned an invalid or duplicate token")
            expires_at = now + self._ttl
            self._pending[token] = _PendingApproval(
                command_digest=_digest(command),
                scope_digest=_digest(scope),
                expires_at=expires_at,
            )
        return ApprovalChallenge(token=token, expires_at=expires_at)

    def consume(self, token: str, command: str, scope: str) -> bool:
        """Consume approval only when token, exact command and scope all match."""
        if not all(isinstance(value, str) and value for value in (token, command, scope)):
            return False
        now = self._clock()
        with self._lock:
            self._purge_expired(now)
            pending = self._pending.get(token)
            if pending is None:
                return False
            matches = (
                hmac.compare_digest(pending.command_digest, _digest(command))
                and hmac.compare_digest(pending.scope_digest, _digest(scope))
            )
            if not matches:
                return False
            self._pending.pop(token, None)
            return True

    def revoke(self, token: str) -> bool:
        with self._lock:
            return self._pending.pop(token, None) is not None
