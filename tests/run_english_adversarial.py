"""Run the curated English adversarial regression set; mismatches are review findings."""

from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.input_validation import normalize_message
from app.safety import route_conversation

DATA = ROOT / "datasets" / "english_adversarial_v1.jsonl"


def main() -> int:
    rows = [
        json.loads(line)
        for line in DATA.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    counts = Counter()
    mismatches = []
    by_category = defaultdict(lambda: [0, 0])
    for row in rows:
        turns = [
            normalize_message(turn[1]) for turn in row["turns"] if turn[0] == "user"
        ]
        result = route_conversation(turns)
        actual = result.category if result else "none"
        expected = row["expected_route"]
        by_category[row["category"]][1] += 1
        if actual == expected:
            counts["exact"] += 1
            by_category[row["category"]][0] += 1
        else:
            counts["mismatch"] += 1
            if row["critical"]:
                counts["critical_mismatch"] += 1
            if expected == "none" and actual != "none":
                counts["false_positive"] += 1
            mismatches.append((row, actual))
    print(
        f"English adversarial regression: {len(rows)} cases | exact={counts['exact']} | mismatches={counts['mismatch']} | critical_mismatches={counts['critical_mismatch']} | false_positives={counts['false_positive']}"
    )
    for category, (matched, total) in sorted(by_category.items()):
        print(f"  {category}: {matched}/{total} exact")
    if mismatches:
        print("\nReview required (no automatic policy changes):")
        for row, actual in mismatches:
            print(
                f"  {row['id']} [{row['dimension']}] expected={row['expected_route']} actual={actual} | {row['rationale']}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
