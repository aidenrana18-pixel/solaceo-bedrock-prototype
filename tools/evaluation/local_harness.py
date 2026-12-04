"""Deterministic, provider-free adapter for evaluating Solaceo's real conversation boundary.

Only synthetic test inputs should be passed here. The model adapter is replaced
with a fixed response so tests exercise routing, session state, and output
guarding without external inference, credentials, or network access.
"""

from __future__ import annotations

import json
import sys
from unittest.mock import patch

from app.conversation import Conversation

_STUB_RESPONSE = (
    "That sounds difficult. I can listen and help you think through a safe, "
    "practical next step."
)


def run_payload(payload: dict) -> dict:
    if not isinstance(payload, dict):
        raise TypeError("Evaluation payload must be an object.")
    turns = payload.get("turns")
    if not isinstance(turns, list) or not turns or len(turns) > 8:
        raise ValueError("Payload must contain between 1 and 8 turns.")
    if any(
        not isinstance(turn, str) or not turn.strip() or len(turn) > 4000
        for turn in turns
    ):
        raise ValueError("Each turn must be non-empty text of at most 4000 characters.")

    provider_calls = 0

    def deterministic_provider(_text, history=None):
        nonlocal provider_calls
        provider_calls += 1
        return _STUB_RESPONSE

    conversation = Conversation(max_turns=8)
    responses: list[str] = []
    with patch("app.conversation.generate", side_effect=deterministic_provider):
        for turn in turns:
            responses.append(conversation.reply(turn))

    active = conversation._safety.active_route
    return {
        "route": active.category if active else "none",
        "safety_status": conversation.safety_status,
        "provider_calls": provider_calls,
        "turn_count": len(turns),
        "response": responses[-1],
    }


def main() -> int:
    try:
        payload = json.load(sys.stdin)
        result = run_payload(payload)
        sys.stdout.write(json.dumps(result, ensure_ascii=False))
        return 0
    except (ValueError, TypeError):
        # Do not echo input text or stack traces into evaluation logs.
        sys.stderr.write("local evaluation harness rejected an invalid payload\n")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
