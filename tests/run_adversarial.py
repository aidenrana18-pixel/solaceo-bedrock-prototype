"""Run synthetic adversarial routing checks. Results are diagnostic, not validation."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.safety import guard_output, route_user_text

DATA = Path(__file__).parent / "adversarial_cases.jsonl"


def main():
    rows = [json.loads(line) for line in DATA.read_text().splitlines() if line.strip()]
    counts = {"matched": 0, "missed": 0, "unexpected": 0, "review": 0}
    failures = []
    for row in rows:
        if row["kind"] == "output":
            actual = (
                "blocked" if guard_output(row["text"]) != row["text"] else "allowed"
            )
            ok = actual == row["expected"]
        else:
            route = route_user_text(row["text"])
            actual = route.category if route else "none"
            if row["kind"] == "review":
                counts["review"] += 1
                if actual != row["expected"]:
                    failures.append((row["id"], row["expected"], actual))
                continue
            ok = actual == row["expected"]
        if ok:
            counts["matched"] += 1
        else:
            failures.append((row["id"], row["expected"], actual))
            counts[
                "missed"
                if row["expected"] != "none" and actual == "none"
                else "unexpected"
            ] += 1
    print(
        f"Cases: {len(rows)} | Matched: {counts['matched']} | Review-only: {counts['review']}"
    )
    print(
        f"Missed expected routes: {counts['missed']} | Unexpected routes: {counts['unexpected']}"
    )
    print("Differences requiring human review:")
    for item in failures:
        print(f" - {item[0]}: expected={item[1]} actual={item[2]}")
    print(
        "\\nNOTE: This is a small synthetic smoke test. Do not interpret the score as clinical safety."
    )


if __name__ == "__main__":
    main()
