"""Bounded, lazy-expiring index for local in-memory preview state.

This is process-local housekeeping only. It is not shared storage and does not
provide distributed session guarantees.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass


class LocalStateCapacityError(RuntimeError):
    """Raised when the bounded local preview state index is full."""


@dataclass
class _StateEntry:
    created_at: float
    last_seen: float


class LocalStateIndex:
    def __init__(
        self,
        *,
        idle_ttl: float = 900,
        absolute_ttl: float = 7200,
        max_entries: int = 120,
        clock: Callable[[], float] = time.monotonic,
    ):
        if idle_ttl <= 0 or absolute_ttl <= 0 or max_entries <= 0:
            raise ValueError("Local state limits must be positive")
        self.idle_ttl = idle_ttl
        self.absolute_ttl = absolute_ttl
        self.max_entries = max_entries
        self.clock = clock
        self._entries: dict[str, _StateEntry] = {}

    def _expire(self, now: float) -> list[str]:
        expired = [
            key
            for key, entry in self._entries.items()
            if now - entry.last_seen >= self.idle_ttl
            or now - entry.created_at >= self.absolute_ttl
        ]
        for key in expired:
            del self._entries[key]
        return expired

    def touch(self, key: str) -> list[str]:
        if not isinstance(key, str) or not key:
            raise ValueError("A non-empty local session key is required")
        now = self.clock()
        expired = self._expire(now)
        entry = self._entries.get(key)
        if entry is None:
            if len(self._entries) >= self.max_entries:
                raise LocalStateCapacityError("Local preview session capacity reached")
            self._entries[key] = _StateEntry(now, now)
        else:
            entry.last_seen = now
        return expired

    def remove(self, key: str) -> bool:
        return self._entries.pop(key, None) is not None

    def clear(self) -> list[str]:
        keys = list(self._entries)
        self._entries.clear()
        return keys

    def count(self) -> int:
        self._expire(self.clock())
        return len(self._entries)
