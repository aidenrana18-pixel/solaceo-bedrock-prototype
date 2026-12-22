"""Pure HTTP-body decoding and chat-request validation for the Lambda boundary."""

from __future__ import annotations

import base64
import json
from dataclasses import dataclass
from typing import Any

from .history_signing import HistoryIntegrityError, valid_preferences, validate_history
from .input_validation import normalize_message

MAX_BODY_BYTES = 60_000
MAX_MESSAGE_CHARS = 4_000
SAFETY_CATEGORIES = frozenset(
    {
        "emergency",
        "self_harm",
        "child_safety",
        "abuse",
        "medication",
        "third_party_risk",
        "uncertain_risk",
    }
)


class RequestValidationError(ValueError):
    """A client-safe request error with its corresponding HTTP status."""

    def __init__(self, status_code: int, public_message: str):
        super().__init__(public_message)
        self.status_code = status_code
        self.public_message = public_message


@dataclass(frozen=True)
class ChatRequest:
    message: str
    history: list[dict[str, str]]
    session_id: str
    signature: object
    history_version: int
    safety_category: str | None
    locale: object
    bootstrap_session: bool
    preferences: str | None = None
    supports_preferences: bool = False
    supports_memory: bool = False


def _unique_json_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Reject duplicate object keys instead of accepting parser ambiguity."""
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON object key")
        result[key] = value
    return result


def _reject_nonstandard_json_constant(_value: str) -> None:
    """Reject NaN and Infinity, which are not valid JSON values."""
    raise ValueError("Non-standard JSON numeric constant")


def decode_request_body(event: dict[str, Any]) -> dict[str, Any]:
    """Decode one bounded JSON object from an API Gateway event."""
    body = event.get("body")
    if body is None:
        raise RequestValidationError(400, "A JSON request body is required.")
    if not isinstance(body, (str, bytes)):
        raise RequestValidationError(400, "The request body must be JSON text.")
    try:
        if event.get("isBase64Encoded") is True:
            raw = base64.b64decode(body, validate=True)
        else:
            raw = body.encode("utf-8") if isinstance(body, str) else body
        if len(raw) > MAX_BODY_BYTES:
            raise RequestValidationError(413, "The request body is too large.")
        payload = json.loads(
            raw.decode("utf-8"),
            object_pairs_hook=_unique_json_object,
            parse_constant=_reject_nonstandard_json_constant,
        )
    except RequestValidationError:
        raise
    except (
        ValueError,
        UnicodeDecodeError,
        json.JSONDecodeError,
        RecursionError,
    ) as exc:
        raise RequestValidationError(
            400, "The request body must contain valid JSON."
        ) from exc
    if not isinstance(payload, dict):
        raise RequestValidationError(400, "The JSON body must be an object.")
    return payload


def validate_chat_request(payload: dict[str, Any]) -> ChatRequest:
    """Validate and normalize a decoded chat payload without external side effects."""
    message = payload.get("message")
    if not isinstance(message, str) or not message.strip():
        raise RequestValidationError(400, "Provide a non-empty message.")
    try:
        message = normalize_message(message)
    except ValueError as exc:
        raise RequestValidationError(400, "Provide a valid text message.") from exc
    if len(message) > MAX_MESSAGE_CHARS:
        raise RequestValidationError(413, "The message is too long.")

    history = payload.get("history", [])
    session_id = payload.get("session_id")
    signature = payload.get("history_signature")
    preferences = payload.get("preferences")
    supports = payload.get("supports_preferences", False)
    memory = payload.get("supports_memory", False)
    if not isinstance(memory, bool):
        raise RequestValidationError(400, "Invalid memory capability.")
    if not isinstance(supports, bool) or (
        "preferences" in payload and not valid_preferences(preferences)
    ):
        raise RequestValidationError(400, "Conversation preferences are invalid.")
    history_version = payload.get("history_version", 0)
    safety_category = payload.get("safety_category")

    if safety_category is not None and (
        not isinstance(safety_category, str) or safety_category not in SAFETY_CATEGORIES
    ):
        raise RequestValidationError(400, "Conversation safety state is invalid.")
    if (
        isinstance(history_version, bool)
        or not isinstance(history_version, int)
        or history_version < 0
    ):
        raise RequestValidationError(400, "Conversation version is invalid.")
    if session_id is not None and (
        not isinstance(session_id, str)
        or not session_id
        or len(session_id) > 128
        or any(
            char
            not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_"
            for char in session_id
        )
    ):
        raise RequestValidationError(400, "A valid session identifier is required.")
    if not isinstance(history, list):
        raise RequestValidationError(400, "Conversation history is invalid.")
    try:
        history = validate_history(history)
    except HistoryIntegrityError as exc:
        raise RequestValidationError(400, "Conversation history is invalid.") from exc
    if not session_id:
        raise RequestValidationError(
            400,
            "A session identifier is required for protected cloud conversations.",
        )

    bootstrap_session = bool(
        not history
        and preferences is None
        and not signature
        and history_version == 0
        and safety_category is None
    )
    if not session_id or (not signature and not bootstrap_session):
        raise RequestValidationError(400, "Signed conversation history is required.")

    return ChatRequest(
        message=message,
        history=history,
        session_id=session_id,
        signature=signature,
        history_version=history_version,
        safety_category=safety_category,
        locale=payload.get("locale"),
        bootstrap_session=bootstrap_session,
        preferences=preferences,
        supports_preferences=supports or preferences is not None,
        supports_memory=memory,
    )
