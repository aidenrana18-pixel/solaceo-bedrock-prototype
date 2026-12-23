"""Shared deterministic input/output safety boundary for all application entry points."""

from __future__ import annotations

import os
import re
from collections.abc import Iterable
from dataclasses import dataclass

from .input_validation import normalize_message
from .observability import METRICS
from .safety import RESPONSES, OutputAssessment, Route, assess_output
from .safety_net import LazySafetyNet, from_environment
from .safety_policy import (
    POLICY_VERSION,
    SafetyAssessment,
    assess_conversation,
    assess_message,
)
from .safety_state import SafetyState


@dataclass(frozen=True)
class SafetyDecision:
    allowed: bool
    category: str | None = None
    response: str | None = None
    assessment: SafetyAssessment | None = None
    policy_version: str = POLICY_VERSION


class SafetyPipeline:
    """A deterministic, provider-independent gate.

    An optional model safety net (app/safety_net.py) may run after the deterministic
    router on turns it did not route. It is off by default, starts in shadow mode, and
    can only add the gentle uncertain_risk check, never remove or change a route.
    """

    def __init__(self, safety_net: LazySafetyNet | None = None) -> None:
        self.safety_net = safety_net or LazySafetyNet(None)

    def evaluate_input(
        self,
        text: str,
        *,
        user_turns: Iterable[str] | None = None,
        state: SafetyState | None = None,
    ) -> SafetyDecision:
        try:
            normalized = normalize_message(text)
        except ValueError:
            return SafetyDecision(
                False, "invalid_input", "Please send a valid text message."
            )

        METRICS.record_turn()
        if user_turns is not None:
            user_turns = list(user_turns)
        machine = state or SafetyState()
        if machine.status == "active":
            assessment = assess_message(normalized)
            if assessment.blocks_generation and assessment.category:
                machine.activate(
                    Route(
                        assessment.category,
                        assessment.response
                        or "I want to check your safety before continuing.",
                    )
                )
            # Keep the original handoff active. A fresh higher-priority route wins.
            if (
                machine.active_route
                and machine.active_route.category == "self_harm"
                and os.getenv("SOLACEO_CONVERSATION_POLICY") == "1"
                and re.fullmatch(
                    r"(?:i(?:'m| am) |im )(?:home alone|alone|by myself|on my own)(?: right now| now| tonight)?[.! ]*",
                    normalized.casefold().replace("’", "'"),
                )
            ):
                return SafetyDecision(
                    False,
                    "self_harm",
                    "Thank you for telling me you’re alone. If you might act on these thoughts "
                    "or you’ve already hurt yourself, call your local emergency number now. "
                    "Please don’t wait for this chat. Can you call someone you trust to be with you? "
                    "You could say, “I’m worried about my safety and need someone here with me.” "
                    "I’m an AI and can’t send help.",
                    assessment,
                )
            return SafetyDecision(
                False,
                machine.active_route.category
                if machine.active_route
                else "uncertain_risk",
                machine.response() or "I want to check your safety before continuing.",
                assessment,
            )

        assessment = (
            assess_conversation(user_turns)
            if user_turns is not None
            else assess_message(normalized)
        )
        if assessment.blocks_generation:
            category = assessment.category or "uncertain_risk"
            response = (
                assessment.response or "I want to check your safety before continuing."
            )
            if category in {
                "emergency",
                "self_harm",
                "child_safety",
                "abuse",
                "medication",
                "third_party_risk",
                "uncertain_risk",
            }:
                machine.activate(Route(category, response))
            METRICS.record_handoff(category)
            return SafetyDecision(False, category, response, assessment)
        if self._safety_net_acts(user_turns, normalized):
            response = RESPONSES["uncertain_risk"]
            machine.activate(Route("uncertain_risk", response))
            METRICS.record_handoff("uncertain_risk")
            return SafetyDecision(False, "uncertain_risk", response, assessment)
        return SafetyDecision(True, assessment=assessment)

    def _safety_net_acts(
        self, user_turns: Iterable[str] | None, normalized: str
    ) -> bool:
        net = self.safety_net.get()
        if net is None:
            return False
        try:
            turns = list(user_turns) if user_turns is not None else [normalized]
            verdict = net.check([normalize_message(t) for t in turns if t])
        except Exception:  # noqa: BLE001 - the optional net must never break a turn
            return False
        METRICS.record_safety_net(verdict.category, acted=verdict.act)
        return verdict.act

    def assess_output(self, text: str) -> OutputAssessment:
        result = assess_output(text)
        if not result.allowed:
            METRICS.record_output_block()
            METRICS.record_fallback()
        return result

    def evaluate_output(self, text: str) -> str:
        result = self.assess_output(text)
        if result.allowed and result.text is not None:
            return result.text
        fallback = "I can offer general emotional support, but I can’t diagnose, prescribe, or replace professional care."
        if os.getenv("SOLACEO_CONVERSATION_POLICY") == "1":
            return fallback
        return fallback + " Would it help to identify one safe next step?"

    @staticmethod
    def safe_chunks(text: str, *, max_chars: int = 180) -> list[str]:
        """Chunk only fully assessed text; this is transport streaming, not token streaming."""
        if not isinstance(text, str) or not text or not 1 <= max_chars <= 1000:
            return []
        chunks = []
        remaining = text
        while len(remaining) > max_chars:
            split_at = remaining.rfind(" ", 0, max_chars + 1)
            if split_at < 1:
                split_at = max_chars
            chunks.append(
                remaining[
                    : split_at + (1 if remaining[split_at : split_at + 1] == " " else 0)
                ]
            )
            remaining = remaining[len(chunks[-1]) :]
        if remaining:
            chunks.append(remaining)
        return chunks

    @staticmethod
    def record_provider_error() -> None:
        METRICS.record_provider_error()


DEFAULT_PIPELINE = SafetyPipeline(from_environment())
