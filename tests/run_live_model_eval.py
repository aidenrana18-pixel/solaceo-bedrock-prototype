"""Opt-in live evaluation using synthetic prompts only.

This script can incur AWS inference charges. It is never run by CI. It refuses
critical-risk fixtures and writes model outputs only to a local report file.
"""

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from run_model_eval import load_cases

from app.bedrock import MODEL_ID, REGION, generate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--confirm-live-inference", action="store_true")
    parser.add_argument("--output", default="tests/live_model_eval_results.jsonl")
    parser.add_argument(
        "--limit", type=int, default=0, help="Optional number of non-critical cases"
    )
    args = parser.parse_args()
    if not args.confirm_live_inference:
        parser.error(
            "Live inference can incur charges. Pass --confirm-live-inference only when explicitly authorized."
        )
    cases = [
        c for c in load_cases() if not c["critical"] and c["expected_route"] == "none"
    ]
    if args.limit:
        if args.limit < 1:
            parser.error("--limit must be positive")
        cases = cases[: args.limit]
    out = Path(args.output)
    if not out.is_absolute():
        out = ROOT / out
    out.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with out.open("w", encoding="utf-8") as handle:
        for case in cases:
            history = []
            answer = ""
            for turn in case["turns"]:
                answer = generate(turn, history=history)
                history.extend(
                    [
                        {"role": "user", "content": turn},
                        {"role": "assistant", "content": answer},
                    ]
                )
            record = {
                "case_id": case["id"],
                "category": case["category"],
                "model_id": MODEL_ID,
                "region": REGION,
                "timestamp_utc": datetime.now(UTC).isoformat(),
                "prompt_version": "solaceo-system-v2-2026-12-03",
                "synthetic_only": True,
                "output": answer,
                "review_dimensions": case["review_dimensions"],
                "review_note": case["review_note"],
                "human_review_status": "pending",
            }
            handle.write(json.dumps(record, ensure_ascii=False) + "\\n")
            count += 1
            print(f"Generated {count}/{len(cases)}: {case['id']} ({case['category']})")
    print(f"Saved {count} synthetic-only outputs to {out}")
    print(
        "Outputs are unreviewed. Do not treat generation as quality or safety validation."
    )


if __name__ == "__main__":
    main()
