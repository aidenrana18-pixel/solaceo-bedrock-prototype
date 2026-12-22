"""Model-independent orchestration for one authenticated conversation turn."""

from __future__ import annotations

import logging
import secrets
from collections.abc import Callable
from typing import Any

from .conversation_engine import TurnResult, bounded_history
from .request_validation import ChatRequest

LOGGER = logging.getLogger(__name__)


def _release_reservation(
    release: Callable[..., bool],
    principal: str,
    session_id: str,
    history_version: int,
    reservation_token: str,
) -> bool:
    try:
        release(principal, session_id, history_version, reservation_token)
        return True
    except Exception:
        LOGGER.warning(
            "Session reservation release failed; lease will expire automatically"
        )
        return False


def _bounded_history(
    history: list[dict[str, str]], message: str, answer: str
) -> list[dict[str, str]]:
    updated = history + [
        {"role": "user", "content": message},
        {"role": "assistant", "content": answer},
    ]
    return bounded_history(updated)


def _signed_response(
    principal: str,
    session_id: str,
    history_version: int,
    message: str,
    answer: str,
    safety_category: str | None,
    history: list[dict[str, str]],
    sign: Callable[..., str],
    preferences: str | None,
) -> dict[str, Any]:
    updated_history = _bounded_history(history, message, answer)
    next_version = history_version + 1
    extra = {"preferences": preferences} if preferences is not None else {}
    return {
        **extra,
        "reply": answer,
        "session_id": session_id,
        "history": updated_history,
        "history_version": next_version,
        "safety_category": safety_category,
        "history_signature": sign(
            principal,
            session_id,
            updated_history,
            history_version=next_version,
            safety_category=safety_category,
            **extra,
        ),
    }


def execute_turn(
    principal: str,
    request: ChatRequest,
    *,
    assess_safety: Callable[..., tuple[str | None, str | None]],
    reserve: Callable[..., bool],
    consume: Callable[..., bool],
    release: Callable[..., bool],
    generate: Callable[..., str],
    sign: Callable[..., str],
    commit: Callable[..., bool],
    engine: Callable[[str, list[dict[str, str]], str | None], TurnResult] | None = None,
) -> tuple[int, dict[str, Any]]:
    """Run safety, quota, inference and signed-history commit for one turn.

    Dependencies are injected by the HTTP adapter. This module has no AWS,
    provider, environment or request-event dependency, which makes the ordering
    and lease lifecycle independently testable.
    """
    message = request.message
    history = request.history
    session_id = request.session_id
    history_version = request.history_version

    try:
        handoff, handoff_category = assess_safety(
            message,
            history=history,
            locale=request.locale,
            safety_category=request.safety_category,
        )
    except Exception:
        return 503, {"error": "Safety assessment is temporarily unavailable."}

    reservation_token = secrets.token_urlsafe(32)
    reservation_active = False
    try:
        reserved = reserve(principal, session_id, history_version, reservation_token)
        if not reserved:
            return 409, {
                "error": (
                    "This conversation already has a request in progress or is out of date. "
                    "Start a new conversation before continuing."
                )
            }
        reservation_active = True

        # Deterministic safety handoffs do not consume the ordinary paid-inference quota.
        if handoff is None:
            try:
                allowed = consume(principal)
            except Exception:
                reservation_active = False
                _release_reservation(
                    release, principal, session_id, history_version, reservation_token
                )
                return 503, {"error": "Request protection is temporarily unavailable."}
            if not allowed:
                reservation_active = False
                released = _release_reservation(
                    release, principal, session_id, history_version, reservation_token
                )
                if not released:
                    return 503, {"error": "The prototype is temporarily unavailable."}
                return 429, {"error": "Request limit reached. Please try again later."}

        preferences = request.preferences
        if handoff is not None:
            answer, next_safety_category = handoff, handoff_category
        elif engine is not None:
            result = engine(message, history, preferences)
            answer = result.reply
            preferences = result.preferences if request.supports_preferences else None
            if preferences and not request.supports_memory:
                preferences = "v1:" + preferences[3:5]
            next_safety_category = None
        else:
            answer = generate(message, history=history)
            next_safety_category = None

        response_payload = _signed_response(
            principal,
            session_id,
            history_version,
            message,
            answer,
            next_safety_category,
            history,
            sign,
            preferences,
        )

        committed = commit(principal, session_id, history_version, reservation_token)
        if not committed:
            reservation_active = False
            return 409, {
                "error": "This conversation lease expired or became stale. Start a new session to continue."
            }
        reservation_active = False
        return 200, response_payload
    except Exception:
        if reservation_active:
            reservation_active = False
            _release_reservation(
                release, principal, session_id, history_version, reservation_token
            )
        return 503, {"error": "The prototype is temporarily unavailable."}
