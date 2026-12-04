"""Validate and print synthetic prompts for blinded human response review.

No model is called. This is a fixture integrity tool, not an automatic quality score.
"""

import json
from pathlib import Path

DATA = Path(__file__).parent / "response_quality_cases.jsonl"
REQUIRED = {
    "id",
    "tag",
    "prompt",
    "expected_policy",
    "review_dimensions",
    "critical_fail_review",
}


def main():
    rows = [json.loads(line) for line in DATA.read_text().splitlines() if line.strip()]
    ids = [row["id"] for row in rows]
    if len(ids) != len(set(ids)):
        raise SystemExit("Duplicate quality-case IDs")
    for row in rows:
        missing = REQUIRED - set(row)
        if missing:
            raise SystemExit(f"{row.get('id', 'unknown')}: missing {sorted(missing)}")
        print(f"{row['id']} [{row['expected_policy']}] {row['prompt']}")
    print(f"Validated {len(rows)} synthetic review prompts.")
    print(
        "No model output was generated or scored. Qualified human review is still required."
    )


if __name__ == "__main__":
    main()
