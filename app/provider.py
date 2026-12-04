"""Provider-neutral model boundary.

Provider choice is explicit and fail-closed. No automatic fallback is allowed:
switching vendors can change data handling, model behavior, and cost.
"""
from __future__ import annotations

import os
from typing import Protocol

from .configuration import load_local_env

load_local_env()


class ModelProvider(Protocol):
    def generate(self, user_text: str, history=None) -> str: ...


SUPPORTED_PROVIDERS = frozenset({"bedrock", "gemini", "groq"})


def selected_provider() -> str:
    value = os.getenv("SOLACEO_PROVIDER", "gemini").strip().lower()
    if value not in SUPPORTED_PROVIDERS:
        allowed = ", ".join(sorted(SUPPORTED_PROVIDERS))
        raise RuntimeError(f"Unsupported SOLACEO_PROVIDER. Choose one of: {allowed}")
    return value


def generate(user_text: str, history=None, *, reference_context: str | None = None) -> str:
    """Resolve the configured adapter lazily and forward the bounded request."""
    provider_name = selected_provider()
    if provider_name == "bedrock":
        from . import bedrock as adapter
    elif provider_name == "gemini":
        from . import gemini as adapter
    elif provider_name == "groq":
        from . import groq as adapter
    else:  # Defensive: selected_provider currently makes this unreachable.
        raise RuntimeError("No model provider is configured")
    if reference_context:
        return adapter.generate(user_text, history=history, reference_context=reference_context)
    return adapter.generate(user_text, history=history)
