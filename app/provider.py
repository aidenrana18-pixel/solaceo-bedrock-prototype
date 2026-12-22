"""Provider-neutral model boundary.

Provider choice is explicit and fail-closed. No automatic fallback is allowed:
switching vendors can change data handling, model behavior, and cost.
"""

from __future__ import annotations

import os
from importlib import import_module
from typing import Any, Protocol, cast

from .configuration import load_local_env
from .conversation_engine import plan_turn, render_reply

load_local_env()


class ModelProvider(Protocol):
    def generate(
        self,
        user_text: str,
        history: Any = None,
        *,
        reference_context: str | None = None,
        style_note: str | None = None,
    ) -> str: ...


SUPPORTED_PROVIDERS = frozenset({"bedrock", "claude", "gemini", "groq"})


def selected_provider() -> str:
    value = os.getenv("SOLACEO_PROVIDER", "gemini").strip().lower()
    if value == "anthropic":
        value = "claude"
    if value not in SUPPORTED_PROVIDERS:
        allowed = ", ".join(sorted(SUPPORTED_PROVIDERS))
        raise RuntimeError(f"Unsupported SOLACEO_PROVIDER. Choose one of: {allowed}")
    return value


def generate(
    user_text: str,
    history: list[dict[str, str]] | None = None,
    *,
    reference_context: str | None = None,
    style_note: str | None = None,
) -> str:
    """Compatibility entry for callers without a session coordinator."""
    if os.getenv("SOLACEO_CONVERSATION_POLICY") == "1":
        return render_reply(
            dispatch,
            user_text,
            history,
            plan_turn(user_text, history or [], None),
            reference_context=reference_context,
            style_note=style_note,
        )
    return dispatch(
        user_text, history, reference_context=reference_context, style_note=style_note
    )


def dispatch(
    user_text: str,
    history: list[dict[str, str]] | None = None,
    *,
    reference_context: str | None = None,
    style_note: str | None = None,
) -> str:
    """Resolve the configured adapter lazily and forward the bounded request.

    Optional arguments are forwarded only when set, so the default call shape
    to each adapter is unchanged.
    """
    provider_name = selected_provider()
    adapter = cast(
        ModelProvider,
        import_module(f".{provider_name}", package=__package__),
    )
    extra: dict[str, str] = {}
    if reference_context:
        extra["reference_context"] = reference_context
    if style_note:
        extra["style_note"] = style_note
    return adapter.generate(user_text, history=history, **extra)
