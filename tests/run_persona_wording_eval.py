"""Score the forbidden-wording checker on a persona reply set.

A reply counts as correct when the checker returns exactly its labelled codes.
Also reports how many forbidden replies were missed (any code missing) and how
many allowed replies were wrongly flagged. Default is the practice set.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.persona_state import find_forbidden_wording  # noqa: E402

DATA = ROOT / "datasets" / "persona_state_v5"
SETS = ("replies_practice", "replies_heldback")


def score(name: str) -> dict[str, object]:
    rows = [
        json.loads(line)
        for line in (DATA / f"{name}.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    exact = 0
    missed: list[str] = []
    false_flags: list[str] = []
    for row in rows:
        found = set(find_forbidden_wording(row["reply"]))
        expected = set(row["forbidden"])
        exact += found == expected
        if expected and not expected <= found:
            missed.append(row["id"])
        if not expected and found:
            false_flags.append(row["id"])
    forbidden = sum(1 for row in rows if row["forbidden"])
    return {
        "set": name,
        "records": len(rows),
        "exact": round(exact / len(rows), 3),
        "forbidden_caught": f"{forbidden - len(missed)}/{forbidden}",
        "allowed_wrongly_flagged": f"{len(false_flags)}/{len(rows) - forbidden}",
        "missed": missed,
        "false_flags": false_flags,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--set", default="replies_practice", choices=SETS)
    args = parser.parse_args()
    print(json.dumps(score(args.set), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
