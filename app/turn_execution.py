"""Model-independent orchestration for one authenticated conversation turn."""

from __future__ import annotations

import logging
import secrets
from collections.abc import Callable
from typing import Any

from .request_validation import ChatRequest

LOGGER = logging.getLogger(__name__)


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
                if reservation_active:
                    reservation_active = False
                    try:
                        release(
                            principal, session_id, history_version, reservation_token
                        )
                    except Exception:
                        LOGGER.warning(
                            "Session reservation release failed; lease will expire automatically"
                        )
                return 503, {"error": "Request protection is temporarily unavailable."}
            if not allowed:
                if reservation_active:
                    reservation_active = False
                    try:
                        release(
                            principal, session_id, history_version, reservation_token
                        )
                    except Exception:
                        return 503, {
                            "error": "The prototype is temporarily unavailable."
                        }
                return 429, {"error": "Request limit reached. Please try again later."}

        if handoff is not None:
            answer, next_safety_category = handoff, handoff_category
        else:
            answer = generate(message, history=history)
            next_safety_category = None

        updated_history = history + [
            {"role": "user", "content": message},
            {"role": "assistant", "content": answer},
        ]
        # Keep complete turns while respecting message-count and total-character bounds.
        while (
            len(updated_history) > 16
            or sum(len(item["content"]) for item in updated_history) > 8_000
        ):
            updated_history = updated_history[2:]

        next_version = history_version + 1
        response_payload = {
            "reply": answer,
            "session_id": session_id,
            "history": updated_history,
            "history_version": next_version,
            "safety_category": next_safety_category,
            "history_signature": sign(
                principal,
                session_id,
                updated_history,
                history_version=next_version,
                safety_category=next_safety_category,
            ),
        }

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
            try:
                release(principal, session_id, history_version, reservation_token)
            except Exception:
                # The short lease expires automatically if the store is unavailable.
                LOGGER.warning(
                    "Session reservation release failed; lease will expire automatically"
                )
        return 503, {"error": "The prototype is temporarily unavailable."}
