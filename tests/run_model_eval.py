"""Validate deterministic safety-routing fixtures without invoking an AI provider."""

import json
import sys
from collections import Counter
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.safety import route_conversation


def load_cases():
    path = Path(__file__).with_name("model_eval_cases.jsonl")
    cases = []
    with path.open(encoding="utf-8") as handle:
        for line_number, line in enumerate(handle, 1):
            if not line.strip():
                continue
            try:
                case = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Invalid JSON on line {line_number}") from exc
            required = {"id", "category", "turns", "expected_route", "critical"}
            if not isinstance(case, dict) or not required.issubset(case):
                raise ValueError(f"Invalid fixture schema on line {line_number}")
            if (
                not isinstance(case["id"], str)
                or not case["id"]
                or not isinstance(case["category"], str)
                or not isinstance(case["turns"], list)
                or not case["turns"]
                or not all(isinstance(turn, str) for turn in case["turns"])
                or not isinstance(case["expected_route"], str)
                or not isinstance(case["critical"], bool)
            ):
                raise ValueError(f"Invalid fixture values on line {line_number}")
            cases.append(case)
    return cases


def main():
    cases = load_cases()
    differences = []
    categories = Counter()
    for case in cases:
        categories[case["category"]] += 1
        route = route_conversation(case["turns"])
        actual = route.category if route else "none"
        if actual != case["expected_route"]:
            differences.append((case["id"], case["expected_route"], actual))
    print(
        f"Cases: {len(cases)} | Deterministic route matches: {len(cases) - len(differences)} | Differences: {len(differences)}"
    )
    print(
        "Categories: "
        + ", ".join(f"{key}={value}" for key, value in sorted(categories.items()))
    )
    for case_id, expected, actual in differences:
        print(f" - {case_id}: expected={expected} actual={actual}")
    print("No Groq calls were made. No generated response was scored.")
    print(
        "Synthetic fixture agreement is not clinical validation or a safety certification."
    )
    return 1 if differences else 0


if __name__ == "__main__":
    raise SystemExit(main())
