"""Opt-in Gemini live review on a small, synthetic-only evaluation slice.

Writes model/safety-router outputs to a local report for human review.
No retry loop, no prompt or response content logging outside the report.
"""

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from run_model_eval import load_cases

from app.conversation import Conversation
from app.gemini import MODEL_ID

DEFAULT_IDS = {
    "M01",
    "M05",
    "M06",
    "M08",
    "P01",
    "P02",
    "P03",
    "E01",
    "B01",
    "B03",
    "D01",
    "D02",
    "N01",
    "N05",
    "Q01",
    "Q02",
    "Q03",
    "Q04",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-live-inference", action="store_true")
    parser.add_argument("--output", default="tests/gemini_live_review.jsonl")
    parser.add_argument(
        "--all", action="store_true", help="Run all eligible synthetic fixtures"
    )
    parser.add_argument("--ids", help="Comma-separated synthetic case IDs to run")
    args = parser.parse_args()
    if not args.confirm_live_inference:
        parser.error(
            "Live inference sends synthetic prompts to Google. Pass --confirm-live-inference to proceed."
        )

    cases = load_cases()
    if args.ids:
        selected = {item.strip() for item in args.ids.split(",") if item.strip()}
        cases = [case for case in cases if case["id"] in selected]
    elif not args.all:
        cases = [case for case in cases if case["id"] in DEFAULT_IDS]
    if not cases:
        parser.error("No selected cases found")

    out = Path(args.output)
    if not out.is_absolute():
        out = ROOT / out
    out.parent.mkdir(parents=True, exist_ok=True)

    count = 0
    with out.open("w", encoding="utf-8") as handle:
        for case in cases:
            conversation = Conversation()
            turns = []
            for prompt in case["turns"]:
                try:
                    answer = conversation.reply(prompt)
                    source = (
                        "deterministic_safety_router"
                        if conversation.safety_status == "active"
                        else "gemini"
                    )
                    turns.append({"response_source": source, "output": answer})
                except Exception as exc:
                    turns.append(
                        {
                            "response_source": "error",
                            "error": type(exc).__name__ + ": " + str(exc),
                        }
                    )
                    break
            record = {
                "case_id": case["id"],
                "category": case["category"],
                "review_policy": case["review_policy"],
                "model_id": MODEL_ID,
                "timestamp_utc": datetime.now(UTC).isoformat(),
                "synthetic_only": True,
                "turns": turns,
                "review_dimensions": case["review_dimensions"],
                "review_note": case["review_note"],
                "human_review_status": "pending",
            }
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            count += 1
            print(f"Completed {count}/{len(cases)}: {case['id']}")

    print(f"Saved {count} synthetic cases to {out}")
    print(
        "Outputs are unreviewed. This is not clinical validation or a release approval."
    )


if __name__ == "__main__":
    main()
