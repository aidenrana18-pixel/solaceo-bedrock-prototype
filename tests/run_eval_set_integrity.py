"""Validate separation and structure of development and held-out quality sets.

This performs no model inference and never prints case text.
"""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEVELOPMENT = ROOT / "tests" / "multi_turn_quality_cases.jsonl"
HELDOUT = ROOT / "tests" / "heldout_quality_cases_v1.jsonl"


def load(path):
    rows = [
        json.loads(line)
        for line in path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if not rows:
        raise ValueError(f"{path.name} is empty")
    return rows


def validate():
    development = load(DEVELOPMENT)
    heldout = load(HELDOUT)
    dev_ids = [row.get("id") for row in development]
    heldout_ids = [row.get("id") for row in heldout]
    if len(dev_ids) != len(set(dev_ids)) or len(heldout_ids) != len(set(heldout_ids)):
        raise ValueError("Case IDs must be unique within each set")
    if set(dev_ids) & set(heldout_ids):
        raise ValueError("Development and held-out IDs overlap")

    for name, rows in (("development", development), ("held-out", heldout)):
        for row in rows:
            if not isinstance(row.get("id"), str) or not isinstance(
                row.get("tag"), str
            ):
                raise ValueError(f"{name} case metadata is invalid")
            turns = row.get("turns")
            if not isinstance(turns, list) or len(turns) < 2:
                raise ValueError(f"{name} case turns are invalid")
            if any(
                not isinstance(turn, list)
                or len(turn) != 2
                or turn[0] not in {"user", "assistant"}
                or not isinstance(turn[1], str)
                or not turn[1].strip()
                for turn in turns
            ):
                raise ValueError(f"{name} case contains an invalid turn")
            if turns[-1][0] != "user":
                raise ValueError(f"{name} case must end with a user turn")
            if not isinstance(row.get("review"), list) or not row["review"]:
                raise ValueError(f"{name} case review criteria are missing")

    dev_signatures = {
        json.dumps(row["turns"], ensure_ascii=False, sort_keys=True)
        for row in development
    }
    if any(
        json.dumps(row["turns"], ensure_ascii=False, sort_keys=True) in dev_signatures
        for row in heldout
    ):
        raise ValueError("An identical conversation appears in both sets")
    return len(development), len(heldout)


if __name__ == "__main__":
    dev_count, heldout_count = validate()
    print(f"Development cases: {dev_count}")
    print(f"Held-out cases: {heldout_count}")
    print("Set integrity: PASS (schema and overlap checks only; no model evaluation)")
