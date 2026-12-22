"""Bedrock adapter for the isolated Solaceo research prototype."""

import os
from typing import Any

import boto3
from botocore.config import Config

from .evaluation_limits import output_limit
from .provider_messages import attach_untrusted_reference
from .system_prompt import SYSTEM as SYSTEM  # re-exported for prompt parity checks
from .system_prompt import SYSTEM_VERSION, system_instruction

PROMPT_VERSION = SYSTEM_VERSION

REGION = os.getenv("AWS_REGION", "ap-southeast-2")
MODEL_ID = os.getenv("BEDROCK_MODEL_ID", "amazon.nova-lite-v1:0")
MAX_INPUT_CHARS = 4_000
MAX_HISTORY_MESSAGES = 16
MAX_HISTORY_CHARS = 12_000
CLIENT_CONFIG = Config(
    connect_timeout=3,
    read_timeout=16,
    retries={"total_max_attempts": 1, "mode": "standard"},
)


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


def generate(
    user_text: str,
    history: Any = None,
    *,
    reference_context: str | None = None,
    style_note: str | None = None,
) -> str:
    messages = _validate_messages(user_text, history, reference_context)
    system = system_instruction(style_note)
    limit = output_limit("bedrock", MODEL_ID, [system, messages], 350)
    client = boto3.client("bedrock-runtime", region_name=REGION, config=CLIENT_CONFIG)
    result = client.converse(
        modelId=MODEL_ID,
        system=[{"text": system}],
        messages=[
            {"role": m["role"], "content": [{"text": m["content"]}]} for m in messages
        ],
        inferenceConfig={"maxTokens": limit, "temperature": 0.2, "topP": 0.9},
    )
    try:
        content = result["output"]["message"]["content"]
        if not isinstance(content, list) or not content:
            raise ValueError("Bedrock returned no content blocks")
        text = content[0].get("text") if isinstance(content[0], dict) else None
    except (KeyError, TypeError, IndexError) as exc:
        raise ValueError("Bedrock returned an invalid response shape") from exc
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Bedrock returned an empty or non-text response")
    text = text.strip()
    if len(text) > 4_000:
        raise ValueError("Bedrock response exceeded the allowed size")
    return text
