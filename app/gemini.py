"""Gemini Developer API adapter for the isolated Solaceo prototype.

Reads GEMINI_API_KEY from the process environment or a local gitignored .env.
Never logs request or response content.
"""

import json
import os
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .configuration import load_local_env
from .evaluation_limits import output_limit
from .provider_messages import attach_untrusted_reference
from .system_prompt import SYSTEM as SYSTEM  # re-exported for prompt parity checks
from .system_prompt import SYSTEM_VERSION, system_instruction

PROMPT_VERSION = SYSTEM_VERSION


load_local_env()
API_URL = "https://generativelanguage.googleapis.com/v1beta/models"
MODEL_ID = os.getenv("GEMINI_MODEL_ID", "gemini-3.5-flash-lite")
TIMEOUT_SECONDS = 25
MAX_INPUT_CHARS = 4_000
MAX_HISTORY_MESSAGES = 16
MAX_HISTORY_CHARS = 12_000
MAX_PROVIDER_RESPONSE_BYTES = 128_000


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
    contents: list[dict[str, Any]] = []
    total = len(user_text)
    expected = "user"
    for item in history:
        if not isinstance(item, dict) or set(item) != {"role", "content"}:
            raise ValueError("Conversation history contains an invalid message")
        role, content = item["role"], item["content"]
        if role not in {"user", "assistant"} or role != expected:
            raise ValueError("Conversation history roles are invalid or out of order")
        if (
            not isinstance(content, str)
            or not content.strip()
            or len(content) > MAX_INPUT_CHARS
        ):
            raise ValueError("Conversation history contains invalid content")
        total += len(content)
        if total > MAX_HISTORY_CHARS:
            raise ValueError("Conversation history exceeds the allowed size")
        contents.append(
            {
                "role": "user" if role == "user" else "model",
                "parts": [{"text": content}],
            }
        )
        expected = "assistant" if role == "user" else "user"
    if contents and expected != "user":
        raise ValueError("Conversation history must end with an assistant response")
    if reference_context:
        total += len(reference_context)
        if total > MAX_HISTORY_CHARS:
            raise ValueError(
                "Conversation history and reference material exceed the allowed size"
            )
        user_text = attach_untrusted_reference(user_text, reference_context)
    return contents + [{"role": "user", "parts": [{"text": user_text}]}]


def generate(
    user_text: str,
    history: Any = None,
    *,
    reference_context: str | None = None,
    style_note: str | None = None,
) -> str:
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise RuntimeError("Gemini provider is not configured")
    contents = _validate_messages(user_text, history, reference_context)
    system = system_instruction(style_note)
    limit = output_limit("gemini", MODEL_ID, [system, contents], 260)
    payload = json.dumps(
        {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": contents,
            "generationConfig": {
                "maxOutputTokens": limit,
                "temperature": 0.1,
                "topP": 0.8,
            },
        }
    ).encode("utf-8")
    request = Request(
        f"{API_URL}/{MODEL_ID}:generateContent",
        data=payload,
        headers={
            "x-goog-api-key": api_key,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
        # The request URL always uses the fixed HTTPS API_URL and a model path.
        with urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # nosec B310
            raw_response = response.read(MAX_PROVIDER_RESPONSE_BYTES + 1)
        if len(raw_response) > MAX_PROVIDER_RESPONSE_BYTES:
            raise RuntimeError("Provider response exceeded the allowed size")
        result = json.loads(raw_response.decode("utf-8"))
    except HTTPError as exc:
        raise RuntimeError(f"Gemini request failed with HTTP {exc.code}") from None
    except (URLError, TimeoutError, OSError):
        raise RuntimeError("Gemini service is unavailable") from None
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise RuntimeError("Gemini returned an invalid response") from None
    try:
        text = "".join(
            part.get("text", "") for part in result["candidates"][0]["content"]["parts"]
        )
    except (KeyError, TypeError, IndexError):
        raise ValueError("Gemini returned an invalid response shape") from None
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Gemini returned an empty or non-text response")
    text = text.strip()
    if len(text) > 4_000:
        raise ValueError("Gemini response exceeded the allowed size")
    return text
