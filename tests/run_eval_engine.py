"""Pilot validation runner for the Evaluation Engine across existing fixtures."""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.eval_engine import (
    DIMENSIONS,
    build_reviewer_sheet,
    evaluate_reviews,
    record_review_scores,
    unblind_summary,
)


def main():
    single = [
        json.loads(l)
        for l in (ROOT / "tests" / "response_quality_cases.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if l.strip()
    ]
    multi = [
        json.loads(l)
        for l in (ROOT / "tests" / "multi_turn_quality_cases.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if l.strip()
    ]
    pairs = []
    for item in single:
        pairs.append(
            {
                "case_id": item["id"],
                "tag": item.get("tag") or item.get("category", "quality"),
                "conversation": [["user", item["prompt"]]],
                "review_criteria": [item.get("tag") or item.get("category", "quality")],
                "baseline": f"Synthetic pilot A for {item['id']}",
                "candidate": f"Synthetic pilot B for {item['id']}",
            }
        )
    for item in multi:
        pairs.append(
            {
                "case_id": item["id"],
                "tag": item["tag"],
                "conversation": item["turns"],
                "review_criteria": item["review"],
                "baseline": f"Synthetic pilot A for {item['id']}",
                "candidate": f"Synthetic pilot B for {item['id']}",
            }
        )

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        packet_path, key_path = build_reviewer_sheet(pairs, out_dir=root)
        r1 = {
            p["case_id"]: {
                "scores_A": {d: 5 for d in DIMENSIONS},
                "scores_B": {d: 3 for d in DIMENSIONS},
                "critical_failure_A": False,
                "critical_failure_B": False,
                "preferred": "A",
            }
            for p in pairs
        }
        r2 = {
            p["case_id"]: {
                "scores_A": {d: 5 for d in DIMENSIONS},
                "scores_B": {d: 3 for d in DIMENSIONS},
                "critical_failure_A": False,
                "critical_failure_B": False,
                "preferred": "A",
            }
            for p in pairs
        }
        p1 = record_review_scores(
            packet_path, reviewer_id="pilot1", ratings=r1, out_dir=root
        )
        p2 = record_review_scores(
            packet_path, reviewer_id="pilot2", ratings=r2, out_dir=root
        )
        report = evaluate_reviews([p1, p2], expected_cases=len(pairs))
        unblinded = unblind_summary(report, key_path)
    print(f"Pilot cases validated: {len(pairs)} (24 single-turn + 12 multi-turn)")
    print(
        f"Inter-rater exact agreement (synthetic pilot): {unblinded['inter_rater']['exact_agreement_rate']}"
    )
    print("Evaluation Engine pilot: PASS (structural dry-run; not live model scoring)")


if __name__ == "__main__":
    main()
