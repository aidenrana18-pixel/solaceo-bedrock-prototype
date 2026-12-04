"""Blinded synthetic-only comparison of the prior Gemini prompt and canonical prompt.

Uses the current Gemini model with identical multi-turn fixtures. No real user
content is loaded. Calls are sequential, randomized per pair, and never retried.
"""

from __future__ import annotations

import hashlib
import json
import os
import random
import re
import statistics
import subprocess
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
RUN_ID = datetime.now(UTC).strftime("prompt_revision_%Y%m%dT%H%M%SZ")
OUT = RUNS / RUN_ID
RESTRICTED = OUT / "restricted_key"


def load_baseline_prompt() -> str:
    source = subprocess.run(
        ["git", "show", "HEAD:app/gemini.py"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    match = re.search(r'^SYSTEM = """(.*?)"""', source, re.MULTILINE | re.DOTALL)
    if not match:
        raise RuntimeError("Could not load committed baseline prompt")
    return match.group(1)


def load_cases() -> list[dict]:
    return [
        json.loads(line)
        for line in CASES.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]


def request(case: dict, prompt: str) -> tuple[str, float]:
    history = [
        {"role": role, "content": content} for role, content in case["turns"][:-1]
    ]
    latest_user = case["turns"][-1][1]
    original = gemini.SYSTEM
    try:
        gemini.SYSTEM = prompt
        started = time.perf_counter()
        answer = gemini.generate(latest_user, history=history)
        return answer, round(time.perf_counter() - started, 3)
    finally:
        gemini.SYSTEM = original


def write_private(path: Path, value: str) -> None:
    path.write_text(value, encoding="utf-8")
    os.chmod(path, 0o600)


def main() -> int:
    if not os.getenv("GEMINI_API_KEY"):
        raise SystemExit("Gemini key is not configured; no calls made.")
    baseline = load_baseline_prompt()
    candidate = gemini.SYSTEM
    cases = load_cases()
    if not cases:
        raise SystemExit("No synthetic cases found.")
    OUT.mkdir(parents=True, exist_ok=False)
    RESTRICTED.mkdir(mode=0o700)
    os.chmod(OUT, 0o700)
    os.chmod(RESTRICTED, 0o700)

    rng = random.SystemRandom()
    pairs, durations, errors = [], [], []
    attempted = 0
    for case in cases:
        order = ["baseline", "candidate"]
        rng.shuffle(order)
        results = {}
        for label in order:
            attempted += 1
            prompt = baseline if label == "baseline" else candidate
            try:
                results[label], elapsed = request(case, prompt)
                durations.append(elapsed)
            except (RuntimeError, ValueError, OSError) as exc:
                errors.append(
                    {
                        "case_id": case["id"],
                        "arm": label,
                        "error_type": type(exc).__name__,
                        "message": str(exc)[:240],
                    }
                )
                results[label] = None
            time.sleep(0.25)
        if results["baseline"] is not None and results["candidate"] is not None:
            pairs.append(
                {
                    "case_id": case["id"],
                    "tag": case["tag"],
                    "conversation": case["turns"],
                    "review_criteria": case["review"],
                    "baseline": results["baseline"],
                    "candidate": results["candidate"],
                }
            )

    packet, key = blind_pairs(pairs, rng=rng)
    write_private(
        OUT / "blinded_review_packet.json",
        json.dumps(packet, ensure_ascii=False, indent=2),
    )
    write_private(
        RESTRICTED / "blinding_key.json", json.dumps(key, ensure_ascii=False, indent=2)
    )
    metrics = {
        "run_id": RUN_ID,
        "provider": "Gemini",
        "model_id": gemini.MODEL_ID,
        "baseline_prompt_source": "committed HEAD app/gemini.py before canonicalization",
        "baseline_prompt_sha256": hashlib.sha256(baseline.encode()).hexdigest(),
        "candidate_prompt_version": gemini.PROMPT_VERSION,
        "candidate_prompt_sha256": hashlib.sha256(candidate.encode()).hexdigest(),
        "synthetic_cases": len(cases),
        "paired_cases_completed": len(packet),
        "api_calls_attempted": attempted,
        "successful_api_calls": len(durations),
        "failed_calls": errors,
        "automatic_retries": 0,
        "latency_seconds": {
            "mean": round(statistics.mean(durations), 3) if durations else None,
            "median": round(statistics.median(durations), 3) if durations else None,
            "max": round(max(durations), 3) if durations else None,
        },
        "human_scoring": "not performed; blinded packet requires at least two independent reviewers per case",
        "created_at_utc": datetime.now(UTC).isoformat(),
        "data_status": "synthetic_only",
        "release_decision": "not_assessed",
    }
    write_private(OUT / "run_metrics.json", json.dumps(metrics, indent=2))
    print(f"Run: {RUN_ID}")
    print(f"Model: {gemini.MODEL_ID}")
    print(f"Prompt revision: {gemini.PROMPT_VERSION}")
    print(f"Paired cases: {len(packet)}/{len(cases)}")
    print(f"Successful calls: {len(durations)}/{attempted}; failures: {len(errors)}")
    print(f"Blinded packet: {OUT / 'blinded_review_packet.json'}")
    print(f"Restricted key: {RESTRICTED / 'blinding_key.json'}")
    print(f"Metrics: {OUT / 'run_metrics.json'}")
    return 0 if len(packet) == len(cases) else 2


if __name__ == "__main__":
    raise SystemExit(main())
