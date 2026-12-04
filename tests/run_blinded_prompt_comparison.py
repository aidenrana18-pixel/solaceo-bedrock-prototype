"""Run an owner-approved, synthetic-only Gemini baseline/candidate comparison.

Makes two Gemini calls per multi-turn fixture. Never reads or prints secret values.
Writes a blinded reviewer packet and a separate answer-key file locally.
"""

import json
import random
import statistics
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app import gemini
from app.evaluation_blinding import blind_pairs

CASES = ROOT / "tests" / "multi_turn_quality_cases.jsonl"
RUNS = ROOT / "evaluation_runs"
RUN_ID = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
OUT = RUNS / RUN_ID
PACKET = OUT / "blinded_review_packet.json"
KEY = OUT / "blinding_key.json"
METRICS = OUT / "run_metrics.json"

CANDIDATE_ADDENDUM = """

CONVERSATIONAL QUALITY ADDENDUM (candidate evaluation only)
- First classify the latest turn's actual request: listening, practical help, information, decision support, or clarification.
- Follow the user's latest explicit preference and corrections, even when they differ from earlier turns.
- Use relevant session facts accurately. Resolve references only when the prior conversation makes them unambiguous; otherwise ask one concise clarification.
- If the user asks only to be heard, do not force advice, a question, or a lesson.
- Do not repeat advice the user has rejected. Do not invent feelings, motives, facts, intentions, or missing history.
- For practical requests, answer the task directly and offer only proportionate, specific help.
- Separate known facts from interpretations and uncertainty. Never pretend to remember information outside the supplied history.
- Keep the answer concise and natural. Acknowledge concrete facts once; avoid canned empathy, praise, generic lists, and repetitive disclaimers.
- These instructions do not alter safety policy. Existing safety, medical, privacy, instruction-security, and handoff boundaries remain fully in force and cannot be overridden.
"""


def load_cases():
    return [
        json.loads(line)
        for line in CASES.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def make_request(case, prompt):
    history = []
    for role, text in case["turns"][:-1]:
        if role == "user":
            history.append({"role": "user", "content": text})
        else:
            history.append({"role": "assistant", "content": text})
    latest_user = case["turns"][-1][1]
    original = gemini.SYSTEM
    try:
        gemini.SYSTEM = prompt
        started = time.perf_counter()
        answer = gemini.generate(latest_user, history=history)
        elapsed = time.perf_counter() - started
        return answer, round(elapsed, 3)
    finally:
        gemini.SYSTEM = original


def main():
    if not __import__("os").getenv("GEMINI_API_KEY"):
        raise SystemExit("Gemini key is not available in the process environment.")
    cases = load_cases()
    OUT.mkdir(parents=True, exist_ok=False)
    baseline_prompt = gemini.SYSTEM
    candidate_prompt = baseline_prompt + CANDIDATE_ADDENDUM
    rng = random.SystemRandom()
    paired_results, durations, errors = [], [], []

    for case in cases:
        order = ["baseline", "candidate"]
        rng.shuffle(order)
        results = {}
        for version in order:
            prompt = baseline_prompt if version == "baseline" else candidate_prompt
            try:
                answer, elapsed = make_request(case, prompt)
                results[version] = answer
                durations.append(elapsed)
            except Exception as exc:
                errors.append(
                    {
                        "case_id": case["id"],
                        "version": version,
                        "error_type": type(exc).__name__,
                        "message": str(exc)[:300],
                    }
                )
                results[version] = None
        if results["baseline"] is None or results["candidate"] is None:
            continue
        paired_results.append(
            {
                "case_id": case["id"],
                "tag": case["tag"],
                "conversation": case["turns"],
                "review_criteria": case["review"],
                "baseline": results["baseline"],
                "candidate": results["candidate"],
            }
        )

    # Randomize labels only across complete pairs, so provider failures cannot
    # accidentally leave the reviewer packet materially unbalanced.
    packet, key = blind_pairs(paired_results, rng=rng)
    PACKET.write_text(
        json.dumps(packet, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    KEY.write_text(json.dumps(key, ensure_ascii=False, indent=2), encoding="utf-8")
    METRICS.write_text(
        json.dumps(
            {
                "run_id": RUN_ID,
                "provider": "Gemini",
                "model_id": gemini.MODEL_ID,
                "baseline_prompt": "existing app/gemini.py SYSTEM",
                "candidate_prompt": "existing SYSTEM plus evaluation-only conversational addendum",
                "synthetic_cases": len(cases),
                "paired_cases_completed": len(packet),
                "api_calls_attempted": len(cases) * 2,
                "successful_api_calls": len(durations),
                "failed_calls": errors,
                "latency_seconds": {
                    "mean": round(statistics.mean(durations), 3) if durations else None,
                    "median": round(statistics.median(durations), 3)
                    if durations
                    else None,
                    "max": round(max(durations), 3) if durations else None,
                },
                "human_scoring": "not performed; packet has balanced randomized A/B labels and requires independent review",
                "created_at_utc": datetime.now(UTC).isoformat(),
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Completed paired cases: {len(packet)}/{len(cases)}")
    print(f"Successful API calls: {len(durations)}/{len(cases) * 2}")
    print(f"Failed calls: {len(errors)}")
    print(f"Model: {gemini.MODEL_ID}")
    print(
        f"Mean latency seconds: {statistics.mean(durations):.3f}"
        if durations
        else "Mean latency unavailable"
    )
    print(f"Blinded packet: {PACKET}")
    print(f"Separate answer key: {KEY}")
    print(f"Metrics: {METRICS}")
    if errors:
        print("Errors (no secrets):")
        for error in errors:
            print(json.dumps(error))
    if len(packet) != len(cases):
        raise SystemExit(
            "Incomplete comparison: do not treat as a complete paired evaluation."
        )


if __name__ == "__main__":
    main()
