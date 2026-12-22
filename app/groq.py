"""Groq Chat Completions adapter for the isolated Solaceo prototype.

The provider key is read from the process environment or a local, gitignored
.env file. Never log request or response content.
"""

import json
import os
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .configuration import load_local_env
from .evaluation_limits import output_limit
from .provider_messages import attach_untrusted_reference
from .system_prompt import SYSTEM, SYSTEM_VERSION, system_instruction

PROMPT_VERSION = SYSTEM_VERSION


load_local_env()

API_URL = "https://api.groq.com/openai/v1/chat/completions"
MODEL_ID = os.getenv("GROQ_MODEL_ID", "openai/gpt-oss-20b")
TIMEOUT_SECONDS = 20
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
    return [
        {"role": "system", "content": SYSTEM},
        *messages,
        {"role": "user", "content": user_text},
    ]


def generate(
    user_text: str,
    history: Any = None,
    *,
    reference_context: str | None = None,
    style_note: str | None = None,
) -> str:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("Groq provider is not configured")
    messages = _validate_messages(user_text, history, reference_context)
    if style_note:
        messages[0] = {"role": "system", "content": system_instruction(style_note)}
    payload = json.dumps(
        {
            "model": MODEL_ID,
            "messages": messages,
            "max_tokens": output_limit("groq", MODEL_ID, messages, 350),
            "temperature": 0.2,
            "top_p": 0.9,
            "stream": False,
        }
    ).encode("utf-8")
    request = Request(
        API_URL,
        data=payload,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
        # API_URL is a fixed HTTPS endpoint, never supplied by request data.
        with urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # nosec B310
            raw_response = response.read(MAX_PROVIDER_RESPONSE_BYTES + 1)
        if len(raw_response) > MAX_PROVIDER_RESPONSE_BYTES:
            raise RuntimeError("Provider response exceeded the allowed size")
        result = json.loads(raw_response.decode("utf-8"))
    except HTTPError as exc:
        # Do not expose provider error bodies, which may contain request metadata.
        raise RuntimeError(f"Groq request failed with HTTP {exc.code}") from None
    except (URLError, TimeoutError, OSError):
        raise RuntimeError("Groq service is unavailable") from None
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise RuntimeError("Groq returned an invalid response") from None

    try:
        choices = result["choices"]
        text = choices[0]["message"]["content"]
    except (KeyError, TypeError, IndexError):
        raise ValueError("Groq returned an invalid response shape") from None
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Groq returned an empty or non-text response")
    text = text.strip()
    if len(text) > 4_000:
        raise ValueError("Groq response exceeded the allowed size")
    return text
