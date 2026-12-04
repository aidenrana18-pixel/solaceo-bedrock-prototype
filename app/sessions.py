"""Bounded, process-local sessions for the local preview only.

Cloud conversations use the transactional DynamoDB lease store instead. Local
session expiry uses a monotonic clock and all index mutations are synchronized.
"""

from __future__ import annotations

import hashlib
import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass
from threading import RLock

from .conversation import Conversation


@dataclass
class _Entry:
    owner_key: str
    conversation: Conversation
    created_at: float
    last_seen: float


class SessionError(ValueError):
    """Raised when a local session is invalid, expired, or unavailable."""


class EphemeralSessionStore:
    """Process-local sessions; no transcript persistence or cross-worker guarantee."""

    def __init__(
        self,
        *,
        idle_ttl: int = 900,
        absolute_ttl: int = 7200,
        max_sessions: int = 1000,
        clock: Callable[[], float] = time.monotonic,
    ):
        if idle_ttl <= 0 or absolute_ttl <= 0 or max_sessions <= 0:
            raise ValueError("Session limits must be positive")
        self.idle_ttl = idle_ttl
        self.absolute_ttl = absolute_ttl
        self.max_sessions = max_sessions
        self.clock = clock
        self._entries: dict[str, _Entry] = {}
        self._lock = RLock()

    @staticmethod
    def _token_key(token: str) -> str:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    def _expire(self, now: float) -> None:
        expired = [
            token
            for token, entry in self._entries.items()
            if now - entry.last_seen >= self.idle_ttl
            or now - entry.created_at >= self.absolute_ttl
        ]
        for token in expired:
            del self._entries[token]

    def create(self, owner_key: str) -> str:
        if not isinstance(owner_key, str) or not owner_key:
            raise SessionError("Verified account identity is required")
        with self._lock:
            now = self.clock()
            self._expire(now)
            if len(self._entries) >= self.max_sessions:
                raise SessionError("Session capacity reached")
            token = secrets.token_urlsafe(32)
            self._entries[self._token_key(token)] = _Entry(
                owner_key, Conversation(), now, now
            )
            return token

    def get(self, token: str, owner_key: str) -> Conversation:
        if (
            not isinstance(token, str)
            or not token
            or not isinstance(owner_key, str)
            or not owner_key
        ):
            raise SessionError("Valid session and account identity are required")
        with self._lock:
            now = self.clock()
            self._expire(now)
            entry = self._entries.get(self._token_key(token))
            if entry is None or not secrets.compare_digest(entry.owner_key, owner_key):
                raise SessionError("Session is unavailable")
            entry.last_seen = now
            return entry.conversation

    def revoke(self, token: str, owner_key: str) -> bool:
        if (
            not isinstance(token, str)
            or not token
            or not isinstance(owner_key, str)
            or not owner_key
        ):
            return False
        with self._lock:
            now = self.clock()
            self._expire(now)
            key = self._token_key(token)
            entry = self._entries.get(key)
            if entry is None or not secrets.compare_digest(entry.owner_key, owner_key):
                return False
            del self._entries[key]
            return True

    def revoke_all(self, owner_key: str) -> int:
        if not isinstance(owner_key, str) or not owner_key:
            raise SessionError("Verified account identity is required")
        with self._lock:
            doomed = [
                token
                for token, entry in self._entries.items()
                if secrets.compare_digest(entry.owner_key, owner_key)
            ]
            for token in doomed:
                del self._entries[token]
            return len(doomed)

    def count(self) -> int:
        with self._lock:
            self._expire(self.clock())
            return len(self._entries)
