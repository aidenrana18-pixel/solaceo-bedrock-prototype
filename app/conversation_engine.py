"""One ordinary turn after safety preflight. No transport or session writes."""

from collections.abc import Callable
from dataclasses import dataclass, replace
from functools import partial
from typing import Any

from .conversation_policy import Guidance, boundary_reply, guidance, respect_boundaries
from .hazel_focus import focus_request, local_acknowledgement
from .hazel_turn import recall
from .hazel_voice import finish
from .history_signing import MAX_HISTORY_CHARS, MAX_HISTORY_MESSAGES, valid_preferences
from .input_validation import normalize_message
from .knowledge_store import retrieve_reference_context_with_ids
from .persona_state import generate_with_persona, is_enabled
from .response_quality import adapt, refine
from .safety import assess_output
from .safety_pipeline import DEFAULT_PIPELINE
from .session_context import Memory, forget_reply, topic_history


@dataclass(frozen=True)
class TurnResult:
    reply: str
    preferences: str


def bounded_history(
    history: list[dict[str, str]], budget: int = MAX_HISTORY_CHARS
) -> list[dict[str, str]]:
    """Keep only complete recent pairs, within both transport and model limits."""
    recent = history[-MAX_HISTORY_MESSAGES:]
    while recent and sum(len(m["content"]) for m in recent) > budget:
        del recent[:2]
    return recent


def plan_turn(
    text: str, history: list[dict[str, str]], preferences: str | None
) -> Guidance:
    # Legacy sessions can recover preferences from available user turns.
    # A verified preference pair supersedes history, including evicted turns.
    if preferences is None:
        return guidance(text, history)
    if not valid_preferences(preferences):
        raise ValueError("Invalid conversation preferences")
    prior = Guidance(
        note="",
        quiet=preferences[3] == "1",
        closing=False,
        exclusive=False,
        listening=preferences[4] == "1",
    )
    return guidance(text, history, prior)


def _guided_generation(
    generate: Callable[..., str],
    policy: Guidance,
    user_text: str,
    history: list[dict[str, str]] | None = None,
    *,
    reference_context: str | None = None,
    style_note: str | None = None,
) -> str:
    policy, direction, outgoing = focus_request(user_text, history, policy)
    if acknowledgement := local_acknowledgement(user_text, history, policy):
        return acknowledgement
    note = "\n".join(filter(None, [style_note, policy.note, direction]))
    answer = generate(
        user_text,
        history=outgoing,
        reference_context=reference_context,
        style_note=note,
    )
    if not isinstance(answer, str) or not answer.strip() or len(answer) > 4000:
        raise ValueError("Invalid provider response")
    if "SOLACEO_TURN_DATA" in answer:
        raise ValueError("Invalid provider response envelope")
    if not assess_output(answer).allowed:
        # Preserve the original for the persona retry and mandatory final guard.
        return answer
    result = respect_boundaries(
        refine(user_text, answer, history or [], policy), policy
    )
    return finish(
        result,
        direction,
        user_turns=[
            *[m["content"] for m in history or [] if m["role"] == "user"],
            user_text,
        ],
    )


def render_reply(
    generate: Callable[..., str],
    text: str,
    history: list[dict[str, str]] | None,
    policy: Guidance,
    *,
    reference_context: str | None = None,
    style_note: str | None = None,
) -> str:
    answer = boundary_reply(policy) or _guided_generation(
        generate,
        policy,
        text,
        history,
        reference_context=reference_context,
        style_note=style_note,
    )
    return DEFAULT_PIPELINE.evaluate_output(answer)


def run_turn(
    text: str,
    history: list[dict[str, str]],
    preferences: str | None,
    *,
    generate: Callable[..., str],
    retrieve: Callable[..., Any] = retrieve_reference_context_with_ids,
) -> TurnResult:
    """Call only after safety and quota checks. Caller commits the returned state."""
    message = normalize_message(text)
    history = topic_history(message, bounded_history(history))
    memory = Memory.read(preferences).update(message)
    if message.casefold().removeprefix("please ").rstrip(".! ") == "forget everything":
        preferences = None
    policy = adapt(
        plan_turn(message, history, preferences),
        message,
        history,
        memory.facts.get("style", ""),
    )
    policy = replace(
        policy, note=" ".join(filter(None, (policy.note, memory.guidance())))
    )
    answer = (
        boundary_reply(policy)
        or forget_reply(message)
        or recall(message, history, memory.facts)
    )
    if answer is None:
        try:
            try:
                reference, _ = retrieve(message)
            except (OSError, ValueError):
                reference = ""
            budget = min(MAX_HISTORY_CHARS, 12000 - len(message) - len(reference or ""))
            recent = bounded_history(history, budget)
            enriched = memory.attach(message, recent)
            if (
                len(enriched)
                + sum(len(m["content"]) for m in recent)
                + len(reference or "")
                > 12000
            ):
                enriched = message
            guided = partial(_guided_generation, generate, policy)
            if is_enabled():
                answer = generate_with_persona(
                    guided, enriched, recent, reference_context=reference or None
                )
            else:
                answer = guided(
                    enriched, history=recent, reference_context=reference or None
                )
        except Exception:
            DEFAULT_PIPELINE.record_provider_error()
            raise
    return TurnResult(
        DEFAULT_PIPELINE.evaluate_output(answer),
        memory.encode(policy.quiet, policy.listening),
    )
