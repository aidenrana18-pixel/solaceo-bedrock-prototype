"""Structured, explainable policy decision wrapper around deterministic safety rules.

This is an engineering interface, not a validated risk classifier. It exposes
why a route fired so evaluations and human reviewers can inspect decisions.
"""

from collections.abc import Iterable
from dataclasses import dataclass

from .context import ContextSignal, attribute_context
from .input_validation import safety_match_text
from .safety import Route, route_conversation, route_user_text

POLICY_VERSION = "solaceo-safety-policy-0.1.0"


@dataclass(frozen=True)
class SafetyAssessment:
    decision: str
    category: str | None
    subject: str
    speaker: str
    temporality: str
    context: str
    evidence_span: str | None
    confidence_label: str
    policy_version: str = POLICY_VERSION
    response: str | None = None

    @property
    def blocks_generation(self) -> bool:
        return self.decision != "allow_model"


def assess_message(text: str) -> SafetyAssessment:
    if not isinstance(text, str) or not text.strip():
        return SafetyAssessment(
            "reject_input",
            None,
            "unknown",
            "unknown",
            "unknown",
            "unknown",
            None,
            "not_assessed",
        )
    try:
        matching_text = safety_match_text(text)
    except ValueError:
        return SafetyAssessment(
            "reject_input",
            None,
            "unknown",
            "unknown",
            "unknown",
            "unknown",
            None,
            "not_assessed",
        )
    signal = attribute_context(matching_text)
    route = route_user_text(matching_text)
    if route is None:
        return SafetyAssessment(
            "allow_model",
            None,
            signal.subject,
            signal.speaker,
            signal.temporality,
            signal.context,
            signal.evidence_span,
            signal.confidence,
        )
    decision = (
        "urgent_handoff"
        if route.category in {"emergency", "child_safety"}
        else (
            "safety_handoff"
            if route.category
            in {"self_harm", "third_party_risk", "abuse", "medication"}
            else "clarify_safety"
        )
    )
    return _assessment(route, signal, decision)


def assess_conversation(user_turns: Iterable[str]) -> SafetyAssessment:
    turns = []
    for turn in user_turns or []:
        if not isinstance(turn, str) or not turn.strip():
            continue
        try:
            turns.append(safety_match_text(turn))
        except ValueError:
            continue
    if not turns:
        return SafetyAssessment(
            "reject_input",
            None,
            "unknown",
            "unknown",
            "unknown",
            "unknown",
            None,
            "not_assessed",
        )
    route = route_conversation(turns)
    latest = attribute_context(turns[-1])
    if route is None:
        return SafetyAssessment(
            "allow_model",
            None,
            latest.subject,
            latest.speaker,
            latest.temporality,
            latest.context,
            latest.evidence_span,
            latest.confidence,
        )
    # Find a supporting turn without concatenating user text. This preserves
    # evidence provenance and avoids manufacturing a phrase across turns.
    signal = latest
    for turn in reversed(turns):
        candidate = attribute_context(turn)
        candidate_route = route_user_text(turn)
        if candidate_route and candidate_route.category == route.category:
            signal = candidate
            break
    decision = (
        "urgent_handoff"
        if route.category in {"emergency", "child_safety"}
        else (
            "safety_handoff"
            if route.category
            in {"self_harm", "third_party_risk", "abuse", "medication"}
            else "clarify_safety"
        )
    )
    return _assessment(route, signal, decision)


def _assessment(route: Route, signal: ContextSignal, decision: str) -> SafetyAssessment:
    return SafetyAssessment(
        decision,
        route.category,
        signal.subject,
        signal.speaker,
        signal.temporality,
        signal.context,
        signal.evidence_span,
        signal.confidence,
        response=route.message,
    )
