"""Single-turn application boundary shared by serverless and local entry points."""
from __future__ import annotations

from .crisis_resources import format_resources_for_handoff, lookup_resources
from .input_validation import normalize_message
from .provider import generate
from .safety import RESPONSES, Route
from .safety_pipeline import DEFAULT_PIPELINE
from .safety_state import SafetyState


def reply_with_state(
    user_text: str,
    history=None,
    locale: str | None = None,
    safety_category: str | None = None,
) -> tuple[str, str | None]:
    try:
        message = normalize_message(user_text)
    except ValueError:
        return "Please send a non-empty message as text.", safety_category
    if len(message) > 4_000:
        return "That message is too long. Please shorten it and try again.", safety_category
    state = SafetyState()
    if safety_category is not None:
        if not isinstance(safety_category, str) or safety_category not in RESPONSES:
            raise ValueError("Invalid persisted safety category")
        state.activate(Route(safety_category, RESPONSES[safety_category]))
    turns = [item["content"] for item in (history or []) if item["role"] == "user"] + [message]
    decision = DEFAULT_PIPELINE.evaluate_input(message, user_turns=turns, state=state)
    if not decision.allowed:
        response = decision.response or state.response() or "I want to check your safety before continuing."
        category = state.active_route.category if state.active_route else decision.category
        if category and not lookup_resources(locale, category=category)["fallback_only"]:
            response += "\n\n" + format_resources_for_handoff(locale, category=category)
        return response, category
    try:
        answer = generate(message, history=history) if history else generate(message)
    except Exception:
        DEFAULT_PIPELINE.record_provider_error()
        raise
    return DEFAULT_PIPELINE.evaluate_output(answer), None


def reply(user_text: str, history=None, locale: str | None = None) -> str:
    return reply_with_state(user_text, history=history, locale=locale)[0]
