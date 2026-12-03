"""Ephemeral local session manager. Never use as shared Lambda session storage."""
from __future__ import annotations
from dataclasses import dataclass
import secrets
import hashlib
import time
from typing import Callable
from .conversation import Conversation

@dataclass
class _Entry:
    owner_key: str
    conversation: Conversation
    created_at: float
    last_seen: float

class SessionError(ValueError):
    pass

class EphemeralSessionStore:
    """Process-local sessions; no transcript persistence and no cross-worker guarantee."""
    def __init__(self, *, idle_ttl: int = 900, absolute_ttl: int = 7200,
                 max_sessions: int = 1000, clock: Callable[[], float] = time.time):
        if idle_ttl <= 0 or absolute_ttl <= 0 or max_sessions <= 0:
            raise ValueError("Session limits must be positive")
        self.idle_ttl, self.absolute_ttl = idle_ttl, absolute_ttl
        self.max_sessions, self.clock = max_sessions, clock
        self._entries: dict[str, _Entry] = {}

    @staticmethod
    def _token_key(token: str) -> str:
        return hashlib.sha256(token.encode("utf-8")).hexdigest()

    def _expire(self, now: float) -> None:
        expired = [token for token, entry in self._entries.items()
                   if now - entry.last_seen >= self.idle_ttl
                   or now - entry.created_at >= self.absolute_ttl]
        for token in expired:
            del self._entries[token]

    def create(self, owner_key: str) -> str:
        if not isinstance(owner_key, str) or not owner_key:
            raise SessionError("Verified account identity is required")
        now = self.clock()
        self._expire(now)
        if len(self._entries) >= self.max_sessions:
            raise SessionError("Session capacity reached")
        token = secrets.token_urlsafe(32)
        self._entries[self._token_key(token)] = _Entry(owner_key, Conversation(), now, now)
        return token

    def get(self, token: str, owner_key: str) -> Conversation:
        if not isinstance(token, str) or not token or not isinstance(owner_key, str) or not owner_key:
            raise SessionError("Valid session and account identity are required")
        now = self.clock()
        self._expire(now)
        entry = self._entries.get(self._token_key(token))
        if entry is None or not secrets.compare_digest(entry.owner_key, owner_key):
            raise SessionError("Session is unavailable")
        entry.last_seen = now
        return entry.conversation

    def revoke(self, token: str, owner_key: str) -> bool:
        try:
            self.get(token, owner_key)
        except SessionError:
            return False
        del self._entries[self._token_key(token)]
        return True

    def revoke_all(self, owner_key: str) -> int:
        if not isinstance(owner_key, str) or not owner_key:
            raise SessionError("Verified account identity is required")
        doomed = [token for token, entry in self._entries.items()
                  if secrets.compare_digest(entry.owner_key, owner_key)]
        for token in doomed:
            del self._entries[token]
        return len(doomed)

    def count(self) -> int:
        self._expire(self.clock())
        return len(self._entries)
