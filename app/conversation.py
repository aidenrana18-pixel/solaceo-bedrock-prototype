"""Ephemeral conversation orchestration. Nothing is written to disk."""

from collections import deque
from threading import RLock

from .input_validation import normalize_message
from .knowledge_store import retrieve_reference_context_with_ids
from .provider import generate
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
        self._messages: deque[dict[str, str]] = deque(maxlen=max_turns * 2)
        self._safety = SafetyState()
        # One conversation is a serialized state machine. This lock prevents
        # concurrent turns/reset from interleaving policy, history and writes.
        self._lock = RLock()

    def reset(self) -> None:
        """Explicitly clear the in-memory session and its safety state."""
        with self._lock:
            self._messages.clear()
            self._safety.reset()

    @property
    def safety_status(self) -> str:
        with self._lock:
            return self._safety.status

    def _provider_history(self) -> list[dict[str, str]]:
        """Return a bounded, complete user/assistant sequence for the model.

        A deque capped at an even number of messages can still begin with an
        assistant message after a new user turn evicts the oldest user message.
        Drop that orphaned leading assistant message before sending history.
        """
        history = list(self._messages)
        while history and history[0].get("role") != "user":
            history.pop(0)
        # The current user message is passed separately to the adapter.
        if history and history[-1].get("role") == "user":
            history.pop()
        return history

    def preflight(self, user_text: str, locale: str | None = None) -> SafetyDecision:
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
                text, user_turns=prior_turns + [text], state=self._safety, locale=locale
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

    def reply(self, user_text: str, locale: str | None = None) -> str:
        try:
            text = normalize_message(user_text)
        except ValueError:
            return "Please send a non-empty message as text."
        if len(text) > 4_000:
            return "That message is too long. Please shorten it and try again."
        with self._lock:
            return self._reply_locked(text, locale=locale)

    def _reply_locked(self, text: str, *, locale: str | None = None) -> str:
        """Process one turn while holding the conversation state lock."""
        self._messages.append({"role": "user", "content": text})
        decision = DEFAULT_PIPELINE.evaluate_input(
            text,
            user_turns=[m["content"] for m in self._messages if m["role"] == "user"],
            state=self._safety,
            locale=locale,
        )
        if not decision.allowed:
            return (
                decision.response
                or self._safety.response()
                or "I want to check your safety before continuing."
            )
        # Treat each model-backed turn as a small transaction. If provider
        # inference fails, roll back the just-added user turn so the in-memory
        # transcript remains a valid alternating sequence for a later retry.
        try:
            try:
                reference_context, _knowledge_ids = retrieve_reference_context_with_ids(
                    text
                )
            except (OSError, ValueError):
                reference_context = ""
            if reference_context:
                answer = generate(
                    text,
                    history=self._provider_history(),
                    reference_context=reference_context,
                )
            else:
                answer = generate(text, history=self._provider_history())
        except Exception:
            DEFAULT_PIPELINE.record_provider_error()
            self._messages.pop()
            raise
        safe = DEFAULT_PIPELINE.evaluate_output(answer)
        self._messages.append({"role": "assistant", "content": safe})
        return safe
