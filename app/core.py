"""Single-turn application boundary shared by serverless and local entry points."""

from __future__ import annotations

import os
from collections.abc import Callable

from .conversation_engine import TurnResult, run_turn
from .crisis_resources import format_resources_for_handoff, lookup_resources
from .input_validation import normalize_message
from .persona_state import generate_with_persona
from .persona_state import is_enabled as persona_enabled
from .provider import dispatch as generate
from .safety import RESPONSES, Route
from .safety_pipeline import DEFAULT_PIPELINE
from .safety_state import SafetyState


def safety_handoff(
    user_text: str,
    history: list[dict[str, str]] | None = None,
    locale: str | None = None,
    safety_category: str | None = None,
) -> tuple[str | None, str | None]:
    """Run deterministic safety assessment without invoking a model provider.

    A non-None response is a complete handoff and may safely bypass the ordinary
    paid-inference quota. Authentication and API Gateway throttling remain in force.
    """
    try:
        message = normalize_message(user_text)
    except ValueError:
        return "Please send a non-empty message as text.", safety_category
    if len(message) > 4_000:
        return (
            "That message is too long. Please shorten it and try again.",
            safety_category,
        )
    state = SafetyState()
    if safety_category is not None:
        if not isinstance(safety_category, str) or safety_category not in RESPONSES:
            raise ValueError("Invalid persisted safety category")
        state.activate(Route(safety_category, RESPONSES[safety_category]))
    turns = [item["content"] for item in (history or []) if item["role"] == "user"] + [
        message
    ]
    decision = DEFAULT_PIPELINE.evaluate_input(message, user_turns=turns, state=state)
    if decision.allowed:
        return None, None
    response = (
        decision.response
        or state.response()
        or "I want to check your safety before continuing."
    )
    category = state.active_route.category if state.active_route else decision.category
    if category and not lookup_resources(locale, category=category)["fallback_only"]:
        response += "\n\n" + format_resources_for_handoff(locale, category=category)
    return response, category


def generate_turn(
    message: str,
    history: list[dict[str, str]],
    preferences: str | None,
    *,
    sequence: int | None = None,
    before_inference: Callable[[], None] | None = None,
) -> TurnResult:
    return run_turn(
        message,
        history,
        preferences,
        generate=generate,
        sequence=sequence,
        before_inference=before_inference,
    )


def generate_safe_reply(
    user_text: str, history: list[dict[str, str]] | None = None
) -> str:
    """Run provider and output guard after an entry point has completed preflight."""
    if os.getenv("SOLACEO_CONVERSATION_POLICY") == "1":
        return generate_turn(user_text, history or [], None).reply
    try:
        normalized_message = normalize_message(user_text)
        if persona_enabled():
            answer = generate_with_persona(generate, normalized_message, history)
        elif history:
            answer = generate(normalized_message, history=history)
        else:
            answer = generate(normalized_message)
    except Exception:
        DEFAULT_PIPELINE.record_provider_error()
        raise
    return DEFAULT_PIPELINE.evaluate_output(answer)


def reply_with_state(
    user_text: str,
    history: list[dict[str, str]] | None = None,
    locale: str | None = None,
    safety_category: str | None = None,
) -> tuple[str, str | None]:
    handoff, category = safety_handoff(
        user_text, history=history, locale=locale, safety_category=safety_category
    )
    if handoff is not None:
        return handoff, category
    return generate_safe_reply(user_text, history=history), None


def reply(
    user_text: str,
    history: list[dict[str, str]] | None = None,
    locale: str | None = None,
) -> str:
    return reply_with_state(user_text, history=history, locale=locale)[0]
