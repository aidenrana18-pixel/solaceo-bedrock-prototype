"""Ephemeral conversation orchestration. Nothing is written to disk."""

import os
from collections import deque
from threading import RLock

from .conversation_engine import run_turn
from .input_validation import normalize_message
from .knowledge_store import retrieve_reference_context_with_ids
from .provider import dispatch as generate
from .safety_pipeline import DEFAULT_PIPELINE, SafetyDecision
from .safety_state import SafetyState


class Conversation:
    def __init__(self, max_turns: int = 8) -> None:
        if (
            not isinstance(max_turns, int)
            or isinstance(max_turns, bool)
            or max_turns < 1
        ):
            raise ValueError("max_turns must be a positive integer")
        self._max_turns = max_turns
        self._preferences: str | None = None
        self._messages: deque[dict[str, str]] = deque(maxlen=max_turns * 2)
        self._safety = SafetyState()
        # One conversation is a serialized state machine. This lock prevents
        # concurrent turns/reset from interleaving policy, history and writes.
        self._lock = RLock()

    def clear_content(self) -> None:
        """Discard a page's context without clearing an active safety handoff."""
        with self._lock:
            self._messages.clear()
            self._preferences = None

    def reset(self) -> None:
        """Explicitly clear the in-memory session and its safety state."""
        with self._lock:
            self.clear_content()
            self._safety.reset()

    def inherit_safety(self, other: "Conversation") -> None:
        """Carry an active handoff into this conversation, without any content."""
        with other._lock:
            route = other._safety.active_route
        if route is not None:
            with self._lock:
                self._safety.activate(route)

    @property
    def safety_status(self) -> str:
        with self._lock:
            return self._safety.status

    def preflight(self, user_text: str) -> SafetyDecision:
        """Apply deterministic safety routing without invoking a model provider."""
        try:
            text = normalize_message(user_text)
        except ValueError as exc:
            raise ValueError("Please send a valid text message.") from exc
        if len(text) > 4_000:
            raise ValueError("Message is too long.")
        with self._lock:
            prior_turns = [
                item["content"] for item in self._messages if item["role"] == "user"
            ]
            decision = DEFAULT_PIPELINE.evaluate_input(
                text, user_turns=prior_turns + [text], state=self._safety
            )
            if not decision.allowed:
                response = (
                    decision.response
                    or self._safety.response()
                    or "I want to check your safety before continuing."
                )
                self._messages.extend(
                    [
                        {"role": "user", "content": text},
                        {"role": "assistant", "content": response},
                    ]
                )
            return decision

    def check_interrupted_turn(self, previous: str, message: str) -> None:
        """A failed request may have left an adjacent cue outside committed history.

        Only carry a blocking decision forward. Ordinary content from a failed
        request must never be inserted into provider history.
        """
        with self._lock:
            DEFAULT_PIPELINE.evaluate_input(
                message, user_turns=[previous, message], state=self._safety
            )

    def reply(self, user_text: str) -> str:
        try:
            text = normalize_message(user_text)
        except ValueError:
            return "Please send a non-empty message as text."
        if len(text) > 4_000:
            return "That message is too long. Please shorten it and try again."
        with self._lock:
            return self._reply_locked(text)

    def _reply_locked(self, text: str) -> str:
        """Process one turn while holding the conversation state lock."""
        history = list(self._messages)
        decision = DEFAULT_PIPELINE.evaluate_input(
            text,
            user_turns=[m["content"] for m in history if m["role"] == "user"] + [text],
            state=self._safety,
        )
        if not decision.allowed:
            answer = (
                decision.response
                or self._safety.response()
                or "I want to check your safety before continuing."
            )
        elif os.getenv("SOLACEO_CONVERSATION_POLICY") == "1":
            result = run_turn(
                text,
                history,
                self._preferences,
                generate=generate,
                retrieve=retrieve_reference_context_with_ids,
            )
            answer = result.reply
            self._preferences = result.preferences
        else:
            # Preserve the baseline context size for flag-off comparisons.
            answer = self._legacy_reply(
                text, history[2:] if len(history) == self._max_turns * 2 else history
            )
        # Do not evict a pair on failed generation, even at full capacity.
        self._messages.extend(
            [
                {"role": "user", "content": text},
                {"role": "assistant", "content": answer},
            ]
        )
        return answer

    @staticmethod
    def _legacy_reply(text: str, history: list[dict[str, str]]) -> str:
        try:
            try:
                reference, _ = retrieve_reference_context_with_ids(text)
            except (OSError, ValueError):
                reference = ""
            if reference:
                answer = generate(text, history=history, reference_context=reference)
            else:
                answer = generate(text, history=history)
        except Exception:
            DEFAULT_PIPELINE.record_provider_error()
            raise
        return DEFAULT_PIPELINE.evaluate_output(answer)
