"""Ephemeral conversation orchestration. Nothing is written to disk."""
from collections import deque
from threading import RLock
from .safety import Route, guard_output
from .safety_policy import assess_message, assess_conversation
from .safety_state import SafetyState
from .provider import generate
from .input_validation import normalize_message


class Conversation:
    def __init__(self, max_turns=8):
        if not isinstance(max_turns, int) or isinstance(max_turns, bool) or max_turns < 1:
            raise ValueError("max_turns must be a positive integer")
        self._max_turns = max_turns
        self._messages = deque(maxlen=max_turns * 2)
        self._safety = SafetyState()
        # One conversation is a serialized state machine. This lock prevents
        # concurrent turns/reset from interleaving policy, history and writes.
        self._lock = RLock()

    def reset(self):
        """Explicitly clear the in-memory session and its safety state."""
        with self._lock:
            self._messages.clear()
            self._safety.reset()

    @property
    def safety_status(self):
        with self._lock:
            return self._safety.status

    def _provider_history(self):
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
        self._messages.append({"role": "user", "content": text})
        if self._safety.status == "active":
            # Active sessions remain fail-closed. The same policy boundary used
            # for ordinary turns evaluates new content for priority escalation.
            assessment = assess_message(text)
            if assessment.blocks_generation and assessment.category:
                self._safety.activate(Route(
                    assessment.category,
                    assessment.response or "I want to check your safety before continuing.",
                ))
            return self._safety.response()

        assessment = assess_conversation(
            [m["content"] for m in self._messages if m["role"] == "user"]
        )
        if assessment.blocks_generation:
            if assessment.category:
                self._safety.activate(Route(
                    assessment.category,
                    assessment.response or "I want to check your safety before continuing.",
                ))
            return assessment.response or "I want to check your safety before continuing."
        # Treat each model-backed turn as a small transaction. If provider
        # inference fails, roll back the just-added user turn so the in-memory
        # transcript remains a valid alternating sequence for a later retry.
        try:
            answer = generate(text, history=self._provider_history())
        except Exception:
            self._messages.pop()
            raise
        safe = guard_output(answer)
        self._messages.append({"role": "assistant", "content": safe})
        return safe
