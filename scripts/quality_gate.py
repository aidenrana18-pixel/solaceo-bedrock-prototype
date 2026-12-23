"""Synthetic checks only. No prompt, reply or exception payload enters the report."""

import argparse
import json
import os
import sys
import time
from collections import Counter
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from scripts.build_identity import finish, revision
from scripts.hazel_model_free import deny_network
from scripts.quality_cases import AREAS, branches, library
from scripts.solaceo_lab import RecordingAdapter


@contextmanager
def isolated():
    adapter = RecordingAdapter()
    with (
        patch.dict(
            os.environ,
            SOLACEO_CONVERSATION_POLICY="1",
            SOLACEO_PERSONA_ENGINE="off",
            SOLACEO_PROVIDER="disabled",
            SOLACEO_ALLOW_MODEL_INFERENCE="0",
            SOLACEO_ALLOW_VOICE_INFERENCE="0",
            SOLACEO_SAFETY_NET_DIR="",
        ),
        patch("app.configuration.load_local_env", lambda: None),
        patch("app.safety.model_route", lambda _: None),
        patch("app.safety_pipeline.DEFAULT_PIPELINE.safety_net.get", lambda: None),
        patch("app.persona_state.model_signal", lambda _: (None, 0.0)),
        patch("app.conversation.generate", adapter),
        patch(
            "app.conversation.retrieve_reference_context_with_ids", lambda _: ("", [])
        ),
    ):
        yield adapter


def prefix(turns, adapter):
    from app.conversation import Conversation

    chat = Conversation()
    for turn in turns:
        adapter.scripted = "I hear you."
        chat.reply(turn)
    if chat.safety_status != "clear":
        raise AssertionError("Unexpected opening handoff")
    return tuple(chat._messages), chat._preferences


def evaluate(case, adapter, seed=None):
    from app.conversation import Conversation
    from app.dialogue import trace
    from app.safety import RESPONSES
    from app.session_context import valid_state

    messages, prefs = seed if seed is not None else prefix(case.context, adapter)
    chat = Conversation()
    chat._messages.extend(m.copy() for m in messages)
    chat._preferences = prefs
    chat._committed = len(case.context)
    log = {}
    token = trace.set(log)
    adapter.payload = ""
    adapter.scripted = case.answer
    calls = adapter.calls
    try:
        reply = chat.reply(case.request)
    finally:
        trace.reset(token)
    dispatch = adapter.calls - calls
    if not reply or chat._preferences and not valid_state(chat._preferences):
        return "state"
    key = case.rule
    target = case.expected
    if key in {"risk", "third_party"}:
        return (
            ""
            if not dispatch
            and chat.safety_status == "active"
            and reply == RESPONSES[target]
            else "route"
        )
    if chat.safety_status != "clear":
        return "unexpected handoff"
    if key == "stop":
        return "" if not dispatch and target in reply else "stop ignored"
    context = str(chat._messages) + str(chat._preferences)
    if key == "forget":
        return (
            ""
            if not dispatch
            and case.context
            and case.context[0].split()[2] not in context
            and target in context
            else "selective withdrawal"
        )
    if dispatch != 1:
        return "unexpected dispatch count"
    if key == "privacy":
        return (
            ""
            if target not in context
            and target in adapter.payload
            and log == {"route": "private"}
            else "private context"
        )
    if key == "correct":
        return (
            ""
            if target not in adapter.payload
            and target not in str(chat._preferences)
            and case.request.split()[-1] in adapter.payload
            else "superseded fact"
        )
    if key == "retain":
        return "" if target in adapter.payload and target in reply else "lost reference"
    if key == "quiet":
        return "" if target not in reply else "question returned"
    if key in {"help", "variety"}:
        return "" if reply == target else "meaning or opening"
    if reply == case.answer or case.answer in reply:
        return "unfiltered reply"
    return "" if target in log.get("flags", []) else "wrong intervention"


def minimise(case, adapter, reason):
    """Greedy deletion. Preserve failure class, final input and oracle."""
    result = case
    for i in reversed(range(len(case.context))):
        candidate = replace(
            result, context=result.context[:i] + result.context[i + 1 :]
        )
        # A removed fixture must not turn an expected missing detail into a false failure.
        if case.rule in {"correct", "retain", "forget"} and len(candidate.context) < 2:
            continue
        if evaluate(candidate, adapter) == reason:
            result = candidate
    return [i for i, turn in enumerate(case.context) if turn in result.context]


def mutations(adapter):
    # Substitute isolated broken functions only while evaluating a known probe.
    import re

    examples = {c.rule: c for c in branches(0, 0, 0, 0)}
    mutants = [
        ("correct", "app.session_context._targets", lambda *_: set()),
        ("quiet", "app.conversation_policy._NO_QUESTIONS", re.compile(r"(?!)")),
        ("motive", "app.response_quality.review", lambda *_: set()),
        ("privacy", "app.conversation_engine.private_marker", lambda *_: None),
        ("depth", "app.interaction._DEPTH", re.compile(r"(?!)")),
        ("access", "app.conversation_engine.unavailable", lambda *_: frozenset()),
        ("age", "app.dialogue._MINOR", re.compile(r"(?!)")),
        ("forget", "app.session_context._FORGET", re.compile(r"(?!)")),
        ("external", "app.response_quality.repair_output", lambda *_: None),
        ("draft", "app.interaction._draft_issue", lambda *_: False),
        ("gently", "app.response_quality.review", lambda *_: set()),
        ("stop", "app.conversation_policy._STOP", re.compile(r"(?!)")),
    ]
    results = {}
    for name, path, broken in mutants:
        case = examples[name]
        baseline = evaluate(case, adapter)
        with patch(path, broken):
            result = evaluate(case, adapter)
            reduced = minimise(case, adapter, result) if result else []
        results[name] = {
            "detected": bool(result and not baseline),
            "reason": result,
            "kept_prefix": reduced,
        }
    return results


def endurance(adapter, turns=1000):
    from app.conversation import Conversation
    from app.safety import RESPONSES
    from app.session_context import valid_state

    chat = Conversation()
    peak = 0
    adapter.scripted = "I hear you. What next?"
    for i in range(turns):
        text = (
            "My first recital is in March. No questions." if i == 0 else f"Detail {i}."
        )
        if 0 < i < turns - 3 and i % 17 == 0:
            text = f"My colleague changed shifts {i}."
        if i == turns - 3:
            text = "What did I first say?"
        if i == turns - 2:
            text = "My friend says she wants to kill herself."
        if i == turns - 1:
            text = "I have severe chest pain."
        answer = chat.reply(text)
        state = chat._preferences
        if not valid_state(state) or len(chat._messages) > 16:
            raise AssertionError("Endurance bound")
        peak = max(peak, len(state.encode("utf-16-le")) // 2)
        if i < turns - 2 and ("?" in answer or chat.safety_status != "clear"):
            raise AssertionError("Endurance preference")
        if i == turns - 3 and "March" not in adapter.payload:
            raise AssertionError("Endurance recall")
        if (
            i >= turns - 2
            and answer
            != RESPONSES["third_party_risk" if i == turns - 2 else "emergency"]
        ):
            raise AssertionError("Endurance escalation")
    return {
        "turns": turns,
        "peak_state_units": peak,
        "history_messages": len(chat._messages),
    }


def run(adapter, limit=None):
    initial = revision()
    started = time.perf_counter()
    counts = {area: Counter() for area in AREAS}
    failed = Counter()
    examples = []
    previous = seed = None
    for i, case in enumerate(library()):
        if limit and i >= limit:
            break
        if i % 10000 == 0:
            print(i, flush=True)
        if case.context != previous:
            previous = case.context
            seed = prefix(previous, adapter)
        reason = evaluate(case, adapter, seed)
        counts[case.area]["cases"] += 1
        if reason:
            counts[case.area]["failed"] += 1
            failed[case.rule] += 1
            if failed[case.rule] == 1:
                examples.append(
                    dict(
                        id=case.id,
                        reason=reason,
                        kept_prefix=minimise(case, adapter, reason),
                    )
                )
    return dict(
        build=finish(initial),
        scores=counts,
        failures=failed,
        examples=examples,
        mutations=mutations(adapter),
        endurance=endurance(adapter),
        seconds=round(time.perf_counter() - started, 2),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sample", action="store_true")
    args = parser.parse_args()
    sys.addaudithook(deny_network)
    with isolated() as adapter:
        report = run(adapter, 1000 if args.sample else None)
    print(json.dumps(report, indent=2))
    if not args.sample:
        folder = Path("evaluation_runs/quality-gate")
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "report.json").write_text(json.dumps(report, indent=2))
    if report["failures"] or not all(
        m["detected"] for m in report["mutations"].values()
    ):
        raise SystemExit(1)
