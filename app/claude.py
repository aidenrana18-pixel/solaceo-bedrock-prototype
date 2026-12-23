"""Anthropic Claude Messages API adapter for the isolated Solaceo prototype.

Reads ANTHROPIC_API_KEY (or CLAUDE_API_KEY) from the process environment or a
local gitignored .env. Never logs request or response content.
"""

from __future__ import annotations

import json
import os
from http.client import HTTPException, HTTPSConnection
from typing import Any

from .claude_budget import reserve, settle
from .configuration import load_local_env
from .evaluation_limits import output_limit
from .provider_messages import attach_untrusted_reference
from .system_prompt import (
    SYSTEM,
    SYSTEM_VERSION,
    system_instruction,
)

__all__ = ["PROMPT_VERSION", "SYSTEM", "generate"]
PROMPT_VERSION = SYSTEM_VERSION

load_local_env()

HOST = "api.anthropic.com"
DEFAULT_MODEL_ID = "claude-haiku-5-5"
ANTHROPIC_VERSION = "2023-06-01"
TIMEOUT_SECONDS = 25
MAX_INPUT_CHARS = 4_000
MAX_HISTORY_MESSAGES = 16
MAX_HISTORY_CHARS = 12_000
MAX_PROVIDER_RESPONSE_BYTES = 128_000
# Thinking is always on for current models and shares this budget with the reply.
MAX_OUTPUT_TOKENS = 1024


def _validate_messages(
    user_text: str, history: Any = None, reference_context: str | None = None
) -> list[dict[str, Any]]:
    if not isinstance(user_text, str) or not user_text.strip():
        raise ValueError("User message must be a non-empty string")
    if len(user_text) > MAX_INPUT_CHARS:
        raise ValueError("User message exceeds the allowed size")
    if history is None:
        history = []
    if not isinstance(history, (list, tuple)) or len(history) > MAX_HISTORY_MESSAGES:
        raise ValueError("Conversation history is invalid or too long")

    messages: list[dict[str, Any]] = []
    total_chars = len(user_text)
    expected_role = "user"
    for item in history:
        if not isinstance(item, dict) or set(item) != {"role", "content"}:
            raise ValueError("Conversation history contains an invalid message")
        role, content = item["role"], item["content"]
        if role not in {"user", "assistant"} or role != expected_role:
            raise ValueError("Conversation history roles are invalid or out of order")
        if (
            not isinstance(content, str)
            or not content.strip()
            or len(content) > MAX_INPUT_CHARS
        ):
            raise ValueError("Conversation history contains invalid content")
        total_chars += len(content)
        if total_chars > MAX_HISTORY_CHARS:
            raise ValueError("Conversation history exceeds the allowed size")
        messages.append({"role": role, "content": content})
        expected_role = "assistant" if role == "user" else "user"

    if messages and messages[-1]["role"] != "assistant":
        raise ValueError("Conversation history must end with an assistant response")
    if reference_context:
        total_chars += len(reference_context)
        if total_chars > MAX_HISTORY_CHARS:
            raise ValueError(
                "Conversation history and reference material exceed the allowed size"
            )
        user_text = attach_untrusted_reference(user_text, reference_context)
    messages.append({"role": "user", "content": user_text})
    return messages


def _extract_text(result: Any) -> str:
    if not isinstance(result, dict):
        raise ValueError("Claude returned an invalid response shape")  # noqa: TRY004 - provider data validation
    if result.get("stop_reason") in {"refusal", "max_tokens"}:
        raise ValueError("Claude did not return a complete response")
    content = result.get("content")
    if not isinstance(content, list):
        raise ValueError("Claude returned an invalid response shape")  # noqa: TRY004 - provider data validation
    parts: list[str] = []
    for block in content:
        if not isinstance(block, dict):
            raise ValueError("Claude returned an invalid response shape")  # noqa: TRY004 - provider data validation
        if block.get("type") == "text":
            text_part = block.get("text")
            if not isinstance(text_part, str):
                raise ValueError("Claude returned an invalid response shape")
            parts.append(text_part)
    text = "".join(parts)
    if not text.strip():
        raise ValueError("Claude returned an empty or non-text response")
    text = text.strip()
    if len(text) > 4_000:
        raise ValueError("Claude response exceeded the allowed size")
    return text


def generate(
    user_text: str,
    history: Any = None,
    *,
    reference_context: str | None = None,
    style_note: str | None = None,
) -> str:
    """Send a bounded conversation turn to Anthropic's Messages API."""
    api_key = os.getenv("ANTHROPIC_API_KEY") or os.getenv("CLAUDE_API_KEY")
    if not api_key:
        raise RuntimeError("Claude provider is not configured")
    model_id = DEFAULT_MODEL_ID
    messages = _validate_messages(user_text, history, reference_context)
    system = system_instruction(style_note)
    payload = json.dumps(
        {
            "model": model_id,
            "max_tokens": output_limit(
                "claude", model_id, [system, messages], MAX_OUTPUT_TOKENS
            ),
            "output_config": {"effort": "low"},
            "system": system,
            "messages": messages,
        }
    ).encode("utf-8")
    if len(payload) > 64000:
        raise ValueError("Claude request exceeds evaluation limit")
    connection = HTTPSConnection(HOST, timeout=TIMEOUT_SECONDS)
    try:
        connection.connect()
        ticket = reserve()
        connection.request(
            "POST",
            "/v1/messages",
            body=payload,
            headers={
                "x-api-key": api_key,
                "anthropic-version": ANTHROPIC_VERSION,
                "Content-Type": "application/json",
            },
        )
        response = connection.getresponse()
        if response.status != 200:
            raise RuntimeError(f"Claude request failed with HTTP {response.status}")
        raw = response.read(MAX_PROVIDER_RESPONSE_BYTES + 1)
        if len(raw) > MAX_PROVIDER_RESPONSE_BYTES:
            raise RuntimeError("Oversized Claude response")
        result = json.loads(raw.decode("utf-8"))
    except (HTTPException, OSError):
        raise RuntimeError("Claude service is unavailable") from None
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise RuntimeError("Claude returned an invalid response") from None
    finally:
        connection.close()
    if not isinstance(result, dict) or result.get("model") != model_id:
        raise RuntimeError("Unexpected Claude model")
    settle(ticket, result.get("usage"))
    return _extract_text(result)
