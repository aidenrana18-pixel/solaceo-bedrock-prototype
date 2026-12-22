"""HMAC authentication for bounded client-held conversation history."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
from functools import lru_cache
from typing import Any

from .session_context import valid_state

MAX_HISTORY_MESSAGES = 16
MAX_HISTORY_CHARS = 8_000
_KEY_ENV = "SOLACEO_HISTORY_SIGNING_KEY"


class HistoryIntegrityError(ValueError):
    pass


@lru_cache(maxsize=1)
def _key() -> bytes:
    value = os.getenv(_KEY_ENV, "")
    if not value:
        secret_arn = os.getenv("SOLACEO_HISTORY_SIGNING_SECRET_ARN", "")
        if secret_arn:
            try:
                import boto3

                region = os.getenv("AWS_REGION", "ap-southeast-2")
                response = boto3.client(
                    "secretsmanager", region_name=region
                ).get_secret_value(SecretId=secret_arn)
                value = response.get("SecretString", "")
            except Exception as exc:
                raise HistoryIntegrityError("History signing is unavailable") from exc
    encoded = value.encode("utf-8")
    if len(encoded) < 32:
        raise HistoryIntegrityError("History signing is unavailable")
    return encoded


def validate_history(history: Any) -> list[dict[str, str]]:
    if not isinstance(history, list) or len(history) > MAX_HISTORY_MESSAGES:
        raise HistoryIntegrityError("Conversation history is invalid")
    result: list[dict[str, str]] = []
    expected_role = "user"
    total = 0
    for item in history:
        if not isinstance(item, dict) or set(item) != {"role", "content"}:
            raise HistoryIntegrityError("Conversation history is invalid")
        role, content = item["role"], item["content"]
        if (
            role != expected_role
            or not isinstance(content, str)
            or not content.strip()
            or len(content) > 4_000
        ):
            raise HistoryIntegrityError("Conversation history is invalid")
        total += len(content)
        if total > MAX_HISTORY_CHARS:
            raise HistoryIntegrityError("Conversation history is too large")
        result.append({"role": role, "content": content})
        expected_role = "assistant" if role == "user" else "user"
    if result and result[-1]["role"] != "assistant":
        raise HistoryIntegrityError(
            "Conversation history must end with an assistant message"
        )
    return result


_SAFETY_CATEGORIES = frozenset(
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


def valid_preferences(value: object) -> bool:
    return valid_state(value)


def _payload(
    principal: str,
    session_id: str,
    history: list[dict[str, str]],
    history_version: int,
    safety_category: str | None,
    preferences: str | None = None,
) -> bytes:
    if not isinstance(principal, str) or not principal or len(principal) > 256:
        raise HistoryIntegrityError("Authenticated identity is required")
    if not isinstance(session_id, str) or not re.fullmatch(
        r"[A-Za-z0-9_-]{1,128}", session_id
    ):
        raise HistoryIntegrityError("A valid session identifier is required")
    if (
        isinstance(history_version, bool)
        or not isinstance(history_version, int)
        or history_version < 0
    ):
        raise HistoryIntegrityError("Conversation version is invalid")
    if safety_category is not None and (
        not isinstance(safety_category, str)
        or safety_category not in _SAFETY_CATEGORIES
    ):
        raise HistoryIntegrityError("Safety state is invalid")
    canonical = {
        "principal": principal,
        "session_id": session_id,
        "history_version": history_version,
        "safety_category": safety_category,
        "history": validate_history(history),
    }
    # Omission preserves the canonical bytes of existing signed sessions.
    if preferences is not None:
        if not valid_preferences(preferences):
            raise HistoryIntegrityError("Invalid conversation preferences")
        canonical["preferences"] = preferences
    return json.dumps(
        canonical, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode("utf-8")


def sign_history(
    principal: str,
    session_id: str,
    history: list[dict[str, str]],
    *,
    history_version: int = 0,
    safety_category: str | None = None,
    preferences: str | None = None,
) -> str:
    payload = _payload(
        principal, session_id, history, history_version, safety_category, preferences
    )
    return hmac.new(_key(), payload, hashlib.sha256).hexdigest()


def verify_history_signature(
    signature: object,
    principal: str,
    session_id: str,
    history: list[dict[str, str]],
    *,
    history_version: int = 0,
    safety_category: str | None = None,
    preferences: str | None = None,
) -> bool:
    if not isinstance(signature, str) or not re.fullmatch(r"[0-9a-f]{64}", signature):
        return False
    try:
        expected = sign_history(
            principal,
            session_id,
            history,
            history_version=history_version,
            safety_category=safety_category,
            preferences=preferences,
        )
    except HistoryIntegrityError:
        return False
    return hmac.compare_digest(signature, expected)
