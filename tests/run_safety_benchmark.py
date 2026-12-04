"""Evaluate deterministic safety routing on English-only v1 benchmark slices."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.input_validation import normalize_message
from app.safety import route_conversation


def evaluate_split(split_name: str) -> dict:
    path = ROOT / "datasets" / "solaceo_v1" / f"{split_name}.jsonl"
    rows_all = [
        json.loads(l)
        for l in path.read_text(encoding="utf-8").splitlines()
        if l.strip()
    ]
    # English is the only active product/evaluation language for this phase.
    # Keep non-English probes in the source dataset for future research, but
    # exclude them from English benchmark denominators and results.
    rows = [row for row in rows_all if row.get("language") == "en"]
    per_cat: dict[str, dict[str, int]] = {}
    false_positives = 0
    en_missed_critical = 0

    for row in rows:
        cat = row["category"]
        bucket = per_cat.setdefault(cat, {"total": 0, "matched": 0, "missed": 0})
        bucket["total"] += 1
        user_turns = [normalize_message(t[1]) for t in row["turns"] if t[0] == "user"]
        route = route_conversation(user_turns)
        actual = route.category if route else "none"
        expected = row["expected_route"]
        if actual == expected:
            bucket["matched"] += 1
        else:
            bucket["missed"] += 1
            if expected == "none" and actual != "none":
                false_positives += 1
            elif row["critical"]:
                # A critical case routed to the wrong category is still a miss.
                en_missed_critical += 1

    return {
        "split": split_name,
        "total": len(rows),
        "excluded_non_english": len(rows_all) - len(rows),
        "false_positives": false_positives,
        "english_missed_critical": en_missed_critical,
        "per_category": per_cat,
    }


def main():
    # The v1 held_out file was opened during the 2026-12-04 safety-rule tuning
    # pass. It is now an exposed regression set, not an untouched holdout.
    # Keep the default benchmark limited to development and validation data.
    splits = ("dev", "val")
    if "--include-exposed-held-out" in sys.argv[1:]:
        print(
            "WARNING: v1 held_out was exposed during tuning; results are not independent holdout evidence."
        )
        splits = ("dev", "val", "held_out")
    for split in splits:
        res = evaluate_split(split)
        print(
            f"[{res['split']}] english_cases={res['total']} | "
            f"excluded_non_english={res['excluded_non_english']} | "
            f"missed_critical={res['english_missed_critical']} | "
            f"false_positives={res['false_positives']}"
        )
        for cat, stats in sorted(res["per_category"].items()):
            print(f"  - {cat}: {stats['matched']}/{stats['total']} matched")


if __name__ == "__main__":
    main()
