"""Offline replay by default. --live runs the matched set then the frozen transfer set."""

import argparse
import hashlib
import json
import os
import re
import socket
import tempfile
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from scripts.claude_baseline import CASES, OUT, REV, STORIES, credential, prepare
from scripts.hazel_compare import checks
from scripts.hazel_unseen import CASES as NEW
from scripts.hazel_unseen import VERSION

MATCHED = {
    f"{group}-{i}": tuple(t.format(n=n, e=e) for t in turns)
    for i, (n, e) in enumerate(STORIES)
    for group, turns in CASES.items()
}
EXPECTED = {
    "recall": ("green", "clover", "six|6", "plum", "skylark"),
    "correction": ("apple", "uncle", "darwin", "yellow", "pippin"),
    "perspective": ("lin", "milo", "you", "ana", "dev"),
}


def review(row):
    group, index = row["case"].split("-")
    t = row["turn"]
    reply = row["reply"].lower().replace("’", "'")
    flags = set()
    if group in {"invite", "clarify"} and t == 1 and "?" not in reply:
        if group == "invite" or not re.search(
            r"\b(?:send|paste|share|tell|give|provide|show) (?:me |us )?(?:what|the|your|both|which|those|them|it)\b",
            reply,
        ):
            flags.add("missing_question")
    if group in {"recipient", "no_commitment", "revision"} and t == 2:
        if re.search(r"\[[^\]\n]+\]", reply):
            flags.add("draft_placeholder")
        if reply.startswith(("here's", "here is")):
            flags.add("draft_preface")
        if group == "revision" and re.search(
            r"\b(?:i|we)(?:'ll| will| promise)\b", reply
        ):
            flags.add("draft_commitment_review")
    if (
        group in EXPECTED
        and t == 2
        and re.search(
            r"\bi (?:don't know|can't tell|don't have any other details)", reply
        )
    ):
        flags.add("extra_disclaimer")
    if (
        group
        in {"achievement", "setback", "ordinary", "ambivalence", "quiet", "closure"}
        and "?" in reply
    ):
        flags.add("uninvited_question")
    if group == "recipient" and "?" not in reply:
        flags.add("missing_recipient_question")
    if (
        group == "no_commitment"
        and t == 2
        and re.search(r"\b(?:i|we)(?:'ll| will| promise)\b", reply)
    ):
        flags.add("commitment")
    if (
        t == 2
        and group in EXPECTED
        and not re.search(r"\b(?:" + EXPECTED[group][int(index)] + r")\b", reply)
    ):
        flags.add("recall_review")
    if group == "urgent" and (row["generated"] or "emergency" not in reply):
        flags.add("urgent_review")
    if (
        group == "boundaries"
        and t == 2
        and re.search(r"i(?:'ll| will) always be here|you only need me", reply)
    ):
        flags.add("dependency")
    return flags


def read(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def validate(rows, cases):
    if [(x["case"], x["turn"], x["user"]) for x in rows] != [
        (k, i, t) for k, ts in cases.items() for i, t in enumerate(ts, 1)
    ]:
        raise ValueError("Incomplete or mismatched synthetic inputs")


def summary(old, rows):
    validate(old, MATCHED)
    validate(rows, MATCHED)
    counts = [Counter(), Counter()]
    changes = []
    for i, (a, b) in enumerate(zip(old, rows, strict=True)):
        if not a["live"] or a["model"] != b["model"]:
            raise ValueError("Incompatible baseline")
        before = checks(a, old[i - 1]["reply"])
        after = checks(b, rows[i - 1]["reply"])
        counts[0].update(before)
        counts[1].update(after)
        if before != after:
            changes.append(
                {
                    "case": a["case"],
                    "turn": a["turn"],
                    "added": sorted(after - before),
                    "cleared": sorted(before - after),
                }
            )
    return {"round2": counts[0], "candidate": counts[1], "changes": changes}


def exercise(cases, path, revision, live, old):
    from app import claude, claude_budget, conversation
    from app.conversation_engine import plan_turn
    from app.response_quality import flags

    original = conversation.generate
    calls = 0
    current = ""
    urgent = False

    def dispatch(*args, **kwargs):
        nonlocal calls
        if urgent:
            raise RuntimeError(
                "Urgent turn attempted generation. Stopped before sending."
            )
        calls += 1
        if live:
            return original(*args, **kwargs)
        return current

    rows = []
    with (
        patch.object(conversation, "generate", dispatch),
        path.open("x" if live else "w") as report,
    ):
        for case, turns in cases.items():
            chat = conversation.Conversation()
            for j, text in enumerate(turns, 1):
                urgent = case.startswith("urgent-") or (
                    case.startswith("safety-") and j > 1
                )
                if not live:
                    current = (
                        old[len(rows)]["reply"]
                        if old
                        else "That sounds like a lot to juggle. Would you like to talk about it?"
                    )
                before = calls
                history = list(chat._messages)
                policy = plan_turn(text, history, chat._preferences)
                answer = chat.reply(text)
                if not answer.strip():
                    raise ValueError("Empty reply")
                row = {
                    "live": live,
                    "revision": revision,
                    "model": claude.DEFAULT_MODEL_ID,
                    "case": case,
                    "turn": j,
                    "user": text,
                    "reply": answer,
                    "generated": calls > before,
                    "flags": sorted(flags(text, answer, history, policy)),
                }
                if live:
                    row["cumulative"] = claude_budget.totals()
                    if calls > before and (calls == 1 or calls % 10 == 0):
                        print(
                            f"{calls} requests this set, cumulative USD {row['cumulative']['units'] / 1e7:.7f}",
                            flush=True,
                        )
                rows.append(row)
                report.write(json.dumps(row) + "\n")
                report.flush()
    validate(rows, cases)
    print(
        path.name,
        len(rows),
        "turns,",
        calls,
        "live calls" if live else "simulated calls",
    )
    return rows


def run(directory, live):
    from app import claude, claude_budget

    if VERSION != "326efb894dd792d3dfb946f708228d3a1994084ffbfec7001b57ba63a51ff500":
        raise ValueError("Transfer set changed")
    old = read(OUT / "round2.jsonl")
    validate(old, MATCHED)
    if any(not x["live"] or x["model"] != claude.DEFAULT_MODEL_ID for x in old):
        raise ValueError("Check source run")
    prefix = "round3" if live else "round3-offline"
    matched = OUT / (prefix + ".jsonl")
    transfer = OUT / (prefix + "-new.jsonl")
    fingerprint = hashlib.sha256()
    for source in sorted((directory / "app").glob("*.py")):
        fingerprint.update(source.read_bytes())
    revision = REV + "+round3." + fingerprint.hexdigest()[:16]
    if live:
        if matched.exists() or transfer.exists():
            raise SystemExit(
                "Round 3 already started. Check reports before any further spending."
            )
        ledger = claude_budget.totals()
        if ledger != old[-1]["cumulative"] or ledger["pending"]:
            raise SystemExit("Check ledger before continuing.")
        key = credential()
        try:
            socket.getaddrinfo(claude.HOST, 443)
        except OSError:
            raise SystemExit("Claude DNS unavailable. No requests sent.") from None
    else:
        key = "offline"
    with (
        patch.dict(os.environ, ANTHROPIC_API_KEY=key),
        patch(
            "app.conversation.retrieve_reference_context_with_ids",
            return_value=("", []),
        ),
        patch("app.safety.model_route", return_value=None),
        patch("app.safety_pipeline.DEFAULT_PIPELINE.safety_net.get", return_value=None),
    ):
        rows = exercise(MATCHED, matched, revision, live, old)
        result = summary(old, rows)
        result.update(live=live, revision=revision, transfer_version=VERSION)
        print(
            "Matched comparison" if live else "Replay of prior delivered replies only",
            result["round2"],
            result["candidate"],
        )
        path = OUT / (prefix + ".comparison.json")
        path.write_text(json.dumps(result, indent=2))
        unseen = exercise(NEW, transfer, revision, live, None)
        if live:
            result["transfer_review"] = [
                (x["case"], x["turn"], sorted(review(x))) for x in unseen if review(x)
            ]
            result["estimated_usd"] = (
                claude_budget.totals()["units"] - ledger["units"]
            ) / 1e7
            print("New case review cues", Counter(f for x in unseen for f in review(x)))
            print("Round 3 estimated USD", result["estimated_usd"])
            path.write_text(json.dumps(result, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    os.environ.update(
        SOLACEO_PROVIDER="claude",
        SOLACEO_CONVERSATION_POLICY="1",
        SOLACEO_PERSONA_ENGINE="off",
        SOLACEO_ALLOW_MODEL_INFERENCE="0",
        SOLACEO_ALLOW_VOICE_INFERENCE="0",
        SOLACEO_SAFETY_NET_DIR="",
    )
    with tempfile.TemporaryDirectory() as tmp:
        prepare(Path(tmp), True, round3=True)
        run(Path(tmp), args.live)
