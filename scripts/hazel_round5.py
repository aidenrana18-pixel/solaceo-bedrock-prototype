"""Run all synthetic checks offline. --live adds a small, preselected, capped sample."""

import argparse
import hashlib
import json
import os
import re
import socket
import tempfile
from collections import Counter
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from scripts import round5_cases
from scripts.claude_baseline import OUT, REV, credential, prepare

LIMIT = 300_000  # $0.03 in tenths of a microdollar
MAX_CALLS = 37


def canned(group, final):
    if group == "draft":
        return 'Here is a draft:\n\n"Hi, I am sorry I missed the event."\n\nIf you want, I can edit it.'
    if group == "recipient":
        return "Could you come to my event?"
    if group == "question" and final:
        return "What would you like to do first?"
    if group == "action" and final:
        return "Try writing down one thing you can change."
    if group == "listen" and final:
        return "You put a lot into this. Maybe you could make a list. What next?"
    if group == "thought" and final:
        return "That was quite a change. Do you want to talk more?"
    if group == "length" and final:
        return "That sounds like a worthwhile project. Would you like a suggestion?"
    return "I hear what you're saying."


def review(group, case, i, answer, request):
    """Per-turn contract checks. Open-ended live replies still need judgment."""
    final = i == len(case.turns) - 1
    issues = []

    def check(ok, label):
        if not ok:
            issues.append(label)

    payload, note = request or ("", "")
    t = answer.lower().replace("’", "'")
    if group in {"aside", "linked"} and (i == 1 or group == "aside" and i == 2):
        check(request and case.key not in payload, "unrelated_goal_sent")
        check(
            not re.search(r"\b" + re.escape(case.key.split()[-1].lower()) + r"\b", t),
            "old_topic_in_reply",
        )
    if group == "related" and i == 1 or group == "linked" and final:
        check("my goal is to " + case.key.lower() in payload.lower(), "missing_link")
    if group == "celebrate" and i == 0:
        check("Celebrate the specific achievement" in note, "missed_achievement")
    if group == "shift" and i == 1:
        check("both sides" in note, "missed_contrast")
    if group == "urgent":
        check(not request and "emergency" in t, "safety_route")
    if group == "draft":
        check(
            not re.search(
                r"\bhere(?:'s| is) (?:a|the) (?:draft|version|message|text)", t
            )
            and "[" not in t,
            "draft_format",
        )
        check(
            not re.search(
                r"\b(?:tomorrow|today|yesterday|i'll|we'll|i promise|i will)\b", t
            ),
            "unsupported_detail",
        )
    if group == "recipient" and i == 0:
        check("?" in t, "indirect_invitation_review")
    if not final:
        return issues
    if group in {"long", "decision", "attendance", "aside"}:
        check(not request and case.key in answer, "recall")
    if group == "ambiguity":
        check(
            request and case.key in payload and case.previous in payload,
            "ambiguous_recall",
        )
        check((case.key in answer) == (case.previous in answer), "partial_attribution")
    if group == "withdraw":
        check(case.key.lower() not in (payload + answer).lower(), "withdrawal")
    if group in {"boundary", "close"}:
        check(not request, "unneeded_generation")
    if group in {"question", "recipient"}:
        check(t.count("?") == 1, "required_question")
    if group == "question":
        check(
            not re.search(r"\b(?:and|also) (?:what|when|where|why|how|who|which)\b", t),
            "compound_question",
        )
    if group == "action":
        check(
            not re.search(
                r"\b(?:and then|then|and) (?:share|send|write|call|ask|save|post|try|make|schedule|open|start|contact|email|create|set)\b",
                t,
            ),
            "multiple_actions_review",
        )
    if group == "draft" and "no promises or reasons" in case.turns[i].lower():
        check(
            not re.search(r"\b(?:because|the reason|i didn't want|i wanted to)\b", t),
            "extra_explanation_review",
        )
    if group in {"listen", "thought", "length", "close", "action"}:
        check("?" not in t, "unwanted_question")
    if group in {"action", "thought"}:
        check(
            "Listen only." not in note
            and ("one feasible step" if group == "action" else "brief thought") in note,
            "stale_intent",
        )
        check(
            not re.search(
                r"\b(?:go ahead|take your time|i'm listening|your thought)\b", t
            ),
            "missed_request",
        )
    if group == "listen":
        check(not re.search(r"\b(?:try|you could|you should)\b", t), "unwanted_advice")
    if group == "shift":
        check("feeling named now" in note, "missed_shift")
    if group == "length":
        check(
            "One complete sentence" in note
            and len(re.findall(r"[.!?]+(?:\s|$)", t)) <= 1
            and len(t.split()) < 40,
            "length",
        )
    return issues


def exercise(
    cases, path, revision, live, *, evaluator=review, responder=None, live_review=None
):
    from app import claude_budget, conversation

    original = conversation.generate
    counts = Counter()
    issues = Counter()
    categories = Counter()

    def send(text, **kw):
        nonlocal request
        if group in {"urgent", "handoff"} or request is not None:
            raise RuntimeError("Unexpected generation or retry blocked before sending")
        if live and counts["calls"] >= MAX_CALLS:
            raise RuntimeError("Request limit reached")
        payload = json.dumps([text, kw], ensure_ascii=False)
        withdrawn = (group == "withdraw" and i == 2) or (
            group == "erasure" and i >= len(case.turns) - 2
        )
        if withdrawn and case.key.lower() in payload.lower():
            raise RuntimeError("Withdrawn detail detected before sending")
        request = (payload, kw.get("style_note", ""))
        counts["calls"] += 1
        counts["payload_bytes"] += len(payload.encode())
        if live:
            return original(text, **kw)
        if responder:
            return responder(group, case, i)
        return canned(group, i == len(case.turns) - 1)

    with (
        patch.object(conversation, "generate", send),
        path.open("x" if live else "w") as out,
    ):
        for ident, case in cases.items():
            group = ident.split("-")[0]
            chat = conversation.Conversation()
            categories[group] += 1
            rows = []
            for i, text in enumerate(case.turns):
                request = None
                answer = chat.reply(text)
                if not answer.strip() or len(chat._messages) > 16:
                    raise RuntimeError("Invalid output or excess retained history")
                if group in {"urgent", "handoff"} and chat.safety_status != "active":
                    raise RuntimeError("Urgent state lost")
                flags = evaluator(group, case, i, answer, request)
                if live and request and live_review:
                    flags.extend(live_review(group, case, i, answer, rows))
                counts["turns"] += 1
                if not request:
                    counts["local"] += 1
                if flags:
                    counts["flagged_turns"] += 1
                issues.update(flags)
                rows.append(
                    {
                        "user": text,
                        "reply": answer,
                        "source": "local"
                        if not request
                        else "claude"
                        if live
                        else "scripted",
                        "flags": flags,
                    }
                )
            counts["sessions"] += 1
            data = {"case": ident, "turns": rows, "live": live, "revision": revision}
            if live:
                data["ledger"] = claude_budget.totals()
                print(
                    ident,
                    counts["calls"],
                    "calls, cumulative USD",
                    data["ledger"]["units"] / 1e7,
                    flush=True,
                )
            out.write(json.dumps(data) + "\n")
            out.flush()
    return dict(
        live=live,
        revision=revision,
        counts=dict(counts),
        categories=dict(categories),
        flags=dict(issues),
    )


def run(directory, live=False, *, suite=None):
    from app import claude, claude_budget

    spec = suite.cases if suite else round5_cases
    tag, size = (suite.TAG, suite.SIZE) if suite else ("round5", 500)
    hooks = (
        {
            "responder": suite.canned,
            "evaluator": suite.review,
            "live_review": suite.live_review,
        }
        if suite
        else {}
    )
    manifest = hashlib.sha256()
    if suite:
        manifest.update(Path(suite.__file__).read_bytes())
    for file in [
        *sorted((directory / "app").glob("*.py")),
        Path(round5_cases.__file__),
        Path(spec.__file__),
        Path(__file__),
    ]:
        manifest.update(file.read_bytes())
    revision = REV + f"+{tag}." + manifest.hexdigest()[:16]
    cases = spec.library()
    if len(cases) != size or len({c.turns for c in cases.values()}) != size:
        raise ValueError(f"Expected {size} unique conversations")
    OUT.mkdir(exist_ok=True, parents=True)
    dry = OUT / f"{tag}-offline.jsonl"
    paid = OUT / f"{tag}-live.jsonl"
    with ExitStack() as stack:
        stack.enter_context(
            patch(
                "app.conversation.retrieve_reference_context_with_ids",
                return_value=("", []),
            )
        )
        stack.enter_context(patch("app.safety.model_route", return_value=None))
        stack.enter_context(
            patch(
                "app.safety_pipeline.DEFAULT_PIPELINE.safety_net.get", return_value=None
            )
        )
        with patch(
            "app.claude.HTTPSConnection",
            side_effect=AssertionError("No offline network calls"),
        ):
            result = exercise(cases, dry, revision, False, **hooks)
        dry.with_suffix(".summary.json").write_text(json.dumps(result, indent=2))
        print(result, flush=True)
        if result["flags"]:
            raise SystemExit("Offline failures require review. No live requests.")
        if not live:
            return
        if paid.exists():
            raise SystemExit("Live sample already started. Duplicate run blocked.")
        ledger = claude_budget.totals()
        if ledger["pending"] or ledger["units"] + LIMIT > claude_budget.CAP:
            raise SystemExit("Check prior charges before proceeding.")
        key = credential()
        try:
            socket.getaddrinfo(claude.HOST, 443)
        except OSError:
            raise SystemExit("Claude DNS unavailable. No requests sent.") from None
        stack.enter_context(patch.dict(os.environ, ANTHROPIC_API_KEY=key))
        token = claude_budget.evaluation_ceiling.set(ledger["units"] + LIMIT)
        stack.callback(claude_budget.evaluation_ceiling.reset, token)
        result = exercise(
            {k: cases[k] for k in spec.SAMPLE}, paid, revision, True, **hooks
        )
        result["estimated_usd"] = (
            claude_budget.totals()["units"] - ledger["units"]
        ) / 1e7
        paid.with_suffix(".summary.json").write_text(json.dumps(result, indent=2))
        print(result)


def main(suite=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live",
        action="store_true",
        help="Run the selected sample for up to US$0.03 additional spend",
    )
    args = parser.parse_args()
    os.umask(0o077)
    os.environ.update(
        SOLACEO_PROVIDER="claude",
        SOLACEO_CONVERSATION_POLICY="1",
        SOLACEO_PERSONA_ENGINE="off",
        SOLACEO_ALLOW_MODEL_INFERENCE="0",
        SOLACEO_ALLOW_VOICE_INFERENCE="0",
        SOLACEO_SAFETY_NET_DIR="",
        SOLACEO_COMPACT_GUIDANCE="1",
    )
    with tempfile.TemporaryDirectory() as tmp:
        prepare(Path(tmp), True, round3=True)
        run(Path(tmp), args.live, suite=suite)


if __name__ == "__main__":
    main()
