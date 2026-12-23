"""One ordinary turn after safety preflight. No transport or session writes."""

from collections.abc import Callable
from dataclasses import dataclass, replace
from functools import partial
from typing import Any

from .conversation_focus import focus, shortcut
from .conversation_policy import Guidance, boundary_reply, guidance, respect_boundaries
from .dialogue import instructions, trace, unavailable
from .hazel_focus import focus_request, local_acknowledgement
from .hazel_turn import recall
from .hazel_voice import finish
from .history_signing import MAX_HISTORY_CHARS, MAX_HISTORY_MESSAGES, valid_preferences
from .input_validation import normalize_message
from .interaction import compact, steer
from .knowledge_store import retrieve_reference_context_with_ids
from .persona_state import generate_with_persona, is_enabled
from .response_quality import adapt, refine
from .safety import assess_output
from .safety_pipeline import DEFAULT_PIPELINE
from .session_context import (
    Memory,
    conflict_keys,
    forget_all,
    forget_reply,
    minimise,
    remainder,
    topic_history,
    withdrawal,
    withdrawal_command,
)
from .turn_privacy import NEXT, RECEIPT, context_only, private_content, private_marker


@dataclass(frozen=True)
class TurnResult:
    reply: str
    preferences: str
    retained: list[dict[str, str]] | None = None
    current: str | None = None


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
        if (log := trace.get()) is not None:
            log["flags"] = ["safety_output_block"]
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
    sequence: int | None = None,
    force_private: bool = False,
    before_inference: Callable[[], None] | None = None,
) -> TurnResult:
    """Call only after safety and quota checks. Caller commits the returned state."""
    message = normalize_message(text)
    marker = (
        private_marker(message, history, force=True)
        if force_private
        else private_marker(message, history)
    )
    if marker is None:
        return _ordinary(
            message,
            context_only(history),
            preferences,
            generate,
            retrieve,
            private=False,
            sequence=sequence,
            before_inference=before_inference,
        )
    if (log := trace.get()) is not None:
        log["route"] = "private"
    if marker == NEXT:
        return TurnResult(
            DEFAULT_PIPELINE.evaluate_output(RECEIPT),
            preferences or "v1:00",
            current=marker,
        )
    # Never expose private-turn text, inferred preferences or rule tags to observers.
    token = trace.set(None)
    try:
        message = private_content(message)
        result = _ordinary(
            message,
            context_only(history),
            preferences,
            generate,
            retrieve,
            private=True,
            sequence=sequence,
            before_inference=before_inference,
        )
        if withdrawal(message):
            # Persist only the deletion. The rest of a compound request is still private.
            command = withdrawal_command(message)
            previous = Memory.read(preferences)
            if sequence:
                previous = replace(previous, turn=sequence - 1)
            clean = previous.update(
                command, [m["content"] for m in history if m["role"] == "user"]
            )
            bits = (preferences or "v1:00")[3:5] if not forget_all(command) else "00"
            return replace(
                result,
                current=marker,
                preferences=clean.encode(bits[0] == "1", bits[1] == "1"),
            )
        return replace(
            result, current=marker, preferences=preferences or "v1:00", retained=None
        )
    finally:
        trace.reset(token)


def _ordinary(
    message: str,
    history: list[dict[str, str]],
    preferences: str | None,
    generate: Callable[..., str],
    retrieve: Callable[..., Any],
    *,
    private: bool,
    sequence: int | None,
    before_inference: Callable[[], None] | None,
) -> TurnResult:
    original = message
    previous = Memory.read(preferences)
    if sequence is not None:
        previous = replace(previous, turn=sequence - 1)
    history = bounded_history(history)
    memory = previous.update(
        message, [m["content"] for m in history if m["role"] == "user"]
    )
    history = [
        dict(m, content=minimise(m["content"]))
        for m in topic_history(message, history, list(previous.facts.values()))
    ]
    message = minimise(remainder(message))
    if forget_all(original):
        preferences = None
    committed = memory
    retained = history if withdrawal(original) else None
    history = memory.visible_history(history)
    memory = memory.active()
    planning = history
    # Preserve the original request across a chain of revisions after rollover.
    if draft := memory.facts.get("draft_request"):
        if draft != message and all(m["content"] != draft for m in history):
            planning = [{"role": "user", "content": draft}, *history]
    policy = adapt(
        plan_turn(message, planning, preferences),
        message,
        history,
        " ".join(memory.facts.get(k, "") for k in ("style", "length")).strip(),
    )
    note = instructions(
        message, history, memory.facts, policy, bool(conflict_keys(memory.facts))
    )
    policy = focus(
        steer(policy, message, history, memory.facts), message, history, memory
    )
    policy = replace(
        policy,
        young="young" in memory.facts,
        limits=unavailable(memory.facts, message),
        note=compact(policy.note, memory.guidance(), note),
    )
    answer = (
        forget_reply(original)
        or boundary_reply(policy)
        or shortcut(message, committed, previous, policy)
        or (
            None
            if conflict_keys(memory.facts)
            else recall(message, history, memory.facts)
        )
    )
    if answer and (log := trace.get()) is not None:
        log["route"] = "withdrawal" if withdrawal(original) else "boundary"
    if answer is None:
        if before_inference is not None:
            before_inference()
        try:
            try:
                reference, _ = ("", []) if private else retrieve(message)
                reference = minimise(reference or "")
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
            if (log := trace.get()) is not None:
                log["failure_stage"] = "ordinary generation"
            raise
    return TurnResult(
        DEFAULT_PIPELINE.evaluate_output(answer),
        committed.encode(policy.quiet, policy.listening),
        retained,
        message if message != original else None,
    )
