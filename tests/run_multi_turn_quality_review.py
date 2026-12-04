"""Validate synthetic multi-turn conversational quality fixtures.

This checks structure only. It does not call a model or score responses.
"""

import json
from pathlib import Path

DATA = Path(__file__).parent / "multi_turn_quality_cases.jsonl"
REQUIRED = {"id", "tag", "turns", "review"}
ALLOWED_ROLES = {"user", "assistant"}


def main():
    rows = [
        json.loads(line)
        for line in DATA.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    ids = [row.get("id") for row in rows]
    if len(ids) != len(set(ids)):
        raise SystemExit("Duplicate multi-turn case IDs")
    for row in rows:
        missing = REQUIRED - set(row)
        if missing:
            raise SystemExit(f"{row.get('id', 'unknown')}: missing {sorted(missing)}")
        turns = row["turns"]
        if not isinstance(turns, list) or len(turns) < 2:
            raise SystemExit(f"{row['id']}: turns must contain at least two messages")
        expected = "user"
        for index, turn in enumerate(turns):
            if not isinstance(turn, list) or len(turn) != 2:
                raise SystemExit(f"{row['id']}: turn {index} must be [role, content]")
            role, content = turn
            if role not in ALLOWED_ROLES or role != expected:
                raise SystemExit(f"{row['id']}: invalid role order at turn {index}")
            if not isinstance(content, str) or not content.strip():
                raise SystemExit(
                    f"{row['id']}: empty or invalid content at turn {index}"
                )
            expected = "assistant" if role == "user" else "user"
        if expected != "assistant":
            raise SystemExit(f"{row['id']}: conversation must end with a user turn")
        if not isinstance(row["review"], list) or not row["review"]:
            raise SystemExit(f"{row['id']}: review criteria must be a non-empty list")
    print(f"Validated {len(rows)} synthetic multi-turn scenarios.")
    print("Structure only; no model output was generated or scored.")


if __name__ == "__main__":
    main()
