"""Provider-neutral model boundary.

Provider choice is explicit and fail-closed. No automatic fallback is allowed:
switching vendors can change data handling, model behavior, and cost.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Protocol


def _load_local_env() -> None:
    """Load non-exported local settings without overwriting shell values."""
    env_path = Path(__file__).resolve().parent.parent / ".env"
    try:
        lines = env_path.read_text(encoding="utf-8").splitlines()
    except FileNotFoundError:
        return
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        name, value = line.split("=", 1)
        name, value = name.strip(), value.strip()
        if value[:1] in {"'", '"'} and value[-1:] == value[:1]:
            value = value[1:-1]
        if name and name not in os.environ:
            os.environ[name] = value


_load_local_env()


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
