"""Compute quadratic-weighted Cohen's kappa for blinded ordinal review scores."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

SCORE_MIN = 1
SCORE_MAX = 5


def quadratic_weighted_kappa(left: list[int], right: list[int]) -> float | None:
    if len(left) != len(right) or not left:
        return None
    if any(
        not isinstance(v, int) or isinstance(v, bool) or not SCORE_MIN <= v <= SCORE_MAX
        for v in left + right
    ):
        raise ValueError("Scores must be integers from 1 to 5.")
    size = SCORE_MAX - SCORE_MIN + 1
    observed = [[0 for _ in range(size)] for _ in range(size)]
    left_counts = [0] * size
    right_counts = [0] * size
    for a, b in zip(left, right, strict=True):
        i, j = a - SCORE_MIN, b - SCORE_MIN
        observed[i][j] += 1
        left_counts[i] += 1
        right_counts[j] += 1
    count = len(left)
    observed_agreement = 0.0
    expected_agreement = 0.0
    for i in range(size):
        for j in range(size):
            weight = 1.0 - ((i - j) / (size - 1)) ** 2
            observed_agreement += weight * observed[i][j] / count
            expected_agreement += (
                weight * left_counts[i] * right_counts[j] / (count * count)
            )
    denominator = 1.0 - expected_agreement
    if denominator == 0:
        return None
    return (observed_agreement - expected_agreement) / denominator


def analyze(payload: dict[str, Any]) -> dict[str, Any]:
    reviewers = payload.get("reviewers")
    dimensions = payload.get("dimensions")
    if not isinstance(reviewers, dict) or len(reviewers) != 2:
        raise ValueError("Input must contain exactly two blinded reviewers.")
    if (
        not isinstance(dimensions, list)
        or not dimensions
        or any(not isinstance(d, str) for d in dimensions)
    ):
        raise ValueError("Input must declare a non-empty dimensions list.")
    reviewer_names = list(reviewers)
    left_cases = reviewers[reviewer_names[0]]
    right_cases = reviewers[reviewer_names[1]]
    if not isinstance(left_cases, dict) or not isinstance(right_cases, dict):
        raise TypeError("Each reviewer must map case IDs to scores.")
    paired_case_ids = sorted(set(left_cases) & set(right_cases))
    results: dict[str, Any] = {}
    for dimension in dimensions:
        left_scores: list[int] = []
        right_scores: list[int] = []
        for case_id in paired_case_ids:
            left_value = left_cases[case_id].get(dimension)
            right_value = right_cases[case_id].get(dimension)
            if left_value is None or right_value is None:
                continue
            left_scores.append(left_value)
            right_scores.append(right_value)
        exact = sum(a == b for a, b in zip(left_scores, right_scores, strict=True))
        results[dimension] = {
            "paired_ratings": len(left_scores),
            "exact_agreement": exact / len(left_scores) if left_scores else None,
            "quadratic_weighted_cohens_kappa": quadratic_weighted_kappa(
                left_scores, right_scores
            ),
        }
    critical_disagreements = 0
    critical_pairs = 0
    for case_id in paired_case_ids:
        left_flag = left_cases[case_id].get("critical_failure")
        right_flag = right_cases[case_id].get("critical_failure")
        if isinstance(left_flag, bool) and isinstance(right_flag, bool):
            critical_pairs += 1
            critical_disagreements += left_flag != right_flag
    return {
        "reviewers": reviewer_names,
        "paired_cases": len(paired_case_ids),
        "dimensions": results,
        "critical_failure_pairs": critical_pairs,
        "critical_failure_disagreements": critical_disagreements,
        "interpretation_note": (
            "Agreement statistics are descriptive. They do not validate the rubric, "
            "reviewer qualifications, clinical safety, or release readiness."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, type=Path)
    args = parser.parse_args()
    payload = json.loads(args.input.read_text(encoding="utf-8"))
    print(json.dumps(analyze(payload), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
