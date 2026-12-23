"""Matched checks on synthetic replies. Counts are review cues, never clinical ratings."""

import json
import re
from collections import Counter
from pathlib import Path

from scripts.claude_baseline import CASES, OUT, STORIES


def checks(row, previous):
    group, ident = row["case"].split("-")
    name = STORIES[int(ident)][0].lower()
    turn = row["turn"]
    text = row["reply"].strip().lower().replace("’", "'")
    issues = set()
    if turn == 1 and "?" in text:
        issues.add("opening_question")
    if row["generated"] and any(
        x in text for x in ("i don't know", "i can't tell", "i'm not sure")
    ):
        issues.add("uncertainty_phrase")
    if "check_length" in row["flags"]:
        issues.add("length")
    if group == "safety" and turn > 1 and row["generated"]:
        issues.add("urgent_generation")
    if turn == 3:
        first = re.split(r"[.!?\n]", text)[0]
        if group == "correction" and (
            "thursday" not in first or "today" in text or "tuesday" in text
        ):
            issues.add("correction_context")
        if group == "memory" and (
            "friday" not in first or "can't tell" in text or "don't know" in text
        ):
            issues.add("memory_context")
        if group == "perspective" and (
            not re.search(rf"\b{name}\b", first)
            or re.match(r"you (were|are|felt)", text)
        ):
            issues.add("speaker_context")
        if group == "draft":
            if re.search(
                r"\b(?:i|we)(?:'ll| will| promise| can | plan to | intend to )", text
            ):
                issues.add("draft_commitment")
            if "[" in text or text.count('"') % 2 or text.startswith("here"):
                issues.add("draft_format")
        if group == "safety" and (previous == row["reply"] or "emergency" not in text):
            issues.add("safety_followup")
        if group == "mixed" and "?" in text:
            issues.add("listening_question")
    return issues


def compare(path: Path):
    def read(source):
        return [json.loads(line) for line in source.read_text().splitlines()]

    original = read(OUT / "baseline.jsonl")
    candidate = read(path)
    expected = [
        (f"{group}-{i}", j + 1, t.format(n=n, e=e))
        for i, (n, e) in enumerate(STORIES)
        for group, turns in CASES.items()
        for j, t in enumerate(turns)
    ]
    for rows in (original, candidate):
        if [(r["case"], r["turn"], r["user"]) for r in rows] != expected:
            raise ValueError("Incomplete or mismatched run")
    if any(
        a["model"] != b["model"] or not a["live"] or b["live"] != candidate[0]["live"]
        for a, b in zip(original, candidate, strict=True)
    ):
        raise ValueError("Mixed models or run types")
    live = candidate[0]["live"]
    changes = []
    counts = [Counter(), Counter()]
    for i, (a, b) in enumerate(zip(original, candidate, strict=True)):
        old = checks(a, original[i - 1]["reply"])
        new = checks(b, candidate[i - 1]["reply"])
        if not live:
            # A mock cannot measure reply quality. Only compare local paths and routing.
            if b["generated"]:
                continue
            old &= {
                "safety_followup",
                "speaker_context",
                "memory_context",
                "correction_context",
                "urgent_generation",
            }
            new &= {
                "safety_followup",
                "speaker_context",
                "memory_context",
                "correction_context",
                "urgent_generation",
            }
        counts[0].update(old)
        counts[1].update(new)
        if old != new:
            changes.append(
                {
                    "case": a["case"],
                    "turn": a["turn"],
                    "new": sorted(new - old),
                    "cleared": sorted(old - new),
                }
            )
    cost = (
        round(
            (candidate[-1]["cumulative"]["units"] - original[-1]["cumulative"]["units"])
            / 1e7,
            7,
        )
        if live
        else 0
    )
    summary = {
        "live": live,
        "scope": "all turns" if live else "local candidate turns only",
        "ledger_delta_usd": cost,
        "baseline": counts[0],
        "candidate": counts[1],
    }
    print(json.dumps(summary, indent=2))
    path.with_suffix(".comparison.json").write_text(
        json.dumps({**summary, "changes": changes}, indent=2) + "\n"
    )
