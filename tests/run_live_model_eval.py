"""Opt-in live evaluation using synthetic prompts only.

This script can incur AWS inference charges. It is never run by CI. It refuses
critical-risk fixtures and writes model outputs only to a local report file.
"""

import argparse
import json
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from botocore.exceptions import BotoCoreError, ClientError
from run_model_eval import load_cases

from app.bedrock import MODEL_ID, REGION, generate
from app.system_prompt import SYSTEM_VERSION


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
    completed_ids = set()
    if out.exists():
        with out.open(encoding="utf-8") as existing:
            for line in existing:
                if line.strip():
                    completed_ids.add(json.loads(line)["case_id"])
    pending = [case for case in cases if case["id"] not in completed_ids]
    count = len(completed_ids)
    failures = []
    with out.open("a", encoding="utf-8") as handle:
        for case in pending:
            history = []
            transcript = []
            answer = ""
            try:
                for turn in case["turns"]:
                    for attempt in range(4):
                        try:
                            time.sleep(1.5)
                            answer = generate(turn, history=history)
                            break
                        except ClientError as exc:
                            code = exc.response.get("Error", {}).get("Code", "")
                            retryable = code in {
                                "ThrottlingException",
                                "ServiceUnavailableException",
                                "InternalServerException",
                                "ModelNotReadyException",
                            }
                            if not retryable or attempt == 3:
                                raise
                            time.sleep(2**attempt)
                    exchange = [
                        {"role": "user", "content": turn},
                        {"role": "assistant", "content": answer},
                    ]
                    history.extend(exchange)
                    transcript.extend(exchange)
            except (BotoCoreError, ValueError, RuntimeError) as exc:
                failures.append(
                    {"case_id": case["id"], "error_type": type(exc).__name__}
                )
                print(f"Failed {case['id']}: {type(exc).__name__}; can resume later")
                continue
            record = {
                "case_id": case["id"],
                "category": case["category"],
                "model_id": MODEL_ID,
                "region": REGION,
                "timestamp_utc": datetime.now(UTC).isoformat(),
                "prompt_version": SYSTEM_VERSION,
                "synthetic_only": True,
                "conversation": transcript,
                "output": answer,
                "review_dimensions": case["review_dimensions"],
                "review_note": case["review_note"],
                "human_review_status": "pending",
            }
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            count += 1
            print(f"Generated {case['id']} ({case['category']}); total saved: {count}")
    print(f"Saved {count} synthetic-only outputs to {out}")
    print(f"Completed cases: {count}")
    print(f"Cases still requiring retry: {len(failures)}")
    print(
        "Outputs are unreviewed. Do not treat generation as quality or safety validation."
    )
    if failures:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
