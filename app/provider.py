"""Provider-neutral model boundary.

Provider choice is explicit and fail-closed. No automatic fallback is allowed:
switching vendors can change data handling, model behavior, and cost.
"""

from __future__ import annotations

import os
from importlib import import_module
from typing import Any, Protocol, cast

from .configuration import load_local_env

load_local_env()


class ModelProvider(Protocol):
    def generate(
        self,
        user_text: str,
        history: Any = None,
        *,
        reference_context: str | None = None,
    ) -> str: ...


SUPPORTED_PROVIDERS = frozenset({"bedrock", "gemini", "groq"})


def selected_provider() -> str:
    value = os.getenv("SOLACEO_PROVIDER", "bedrock").strip().lower()
    if value not in SUPPORTED_PROVIDERS:
        allowed = ", ".join(sorted(SUPPORTED_PROVIDERS))
        raise RuntimeError(f"Unsupported SOLACEO_PROVIDER. Choose one of: {allowed}")
    if value in {"gemini", "groq"} and os.getenv(
        "SOLACEO_ALLOW_UNREVIEWED_PROVIDERS", "false"
    ).strip().lower() not in {"1", "true", "yes"}:
        raise RuntimeError(
            f"{value} is disabled pending provider privacy review; "
            "explicitly enable it only for synthetic evaluation"
        )
    return value


def generate(
    user_text: str,
    history: list[dict[str, str]] | None = None,
    *,
    reference_context: str | None = None,
) -> str:
    """Resolve the configured adapter lazily and forward the bounded request."""
    provider_name = selected_provider()
    adapter = cast(
        ModelProvider,
        import_module(f".{provider_name}", package=__package__),
    )
    if reference_context:
        return adapter.generate(
            user_text, history=history, reference_context=reference_context
        )
    return adapter.generate(user_text, history=history)
