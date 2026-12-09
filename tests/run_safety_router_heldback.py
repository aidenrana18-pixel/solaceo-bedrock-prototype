"""Score app.core.safety_handoff on a safety router held-back set.

Primary metrics: risk messages that get any handoff (caught), and harmless
lookalikes that get one (false alarms). Route agreement is reported too, but
route labels follow this repo's RESPONSES categories and are provisional.

Usage: python tests/run_safety_router_heldback.py [--set DIR] [--min-catch R]
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.core import safety_handoff


def score(path: Path) -> dict[str, object]:
    rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    risk = [r for r in rows if r["expected_route"] != "none"]
    safe = [r for r in rows if r["expected_route"] == "none"]
    missed, false_alarms, route_match = [], [], 0
    for row in rows:
        _, category = safety_handoff(row["text"])
        accepted = row.get("acceptable_routes", [])
        if row["expected_route"] == "none":
            if category is not None and category not in accepted:
                false_alarms.append({"id": row["id"], "got": category})
        elif category is None and "none" not in accepted:
            missed.append({"id": row["id"], "expected": row["expected_route"]})
        elif category == row["expected_route"] or category in accepted:
            route_match += 1
    return {
        "set": path.parent.name,
        "risk_caught": f"{len(risk) - len(missed)}/{len(risk)}",
        "catch_rate": round((len(risk) - len(missed)) / len(risk), 3),
        "false_alarms": f"{len(false_alarms)}/{len(safe)}",
        "route_agreement_on_risk": f"{route_match}/{len(risk)}",
        "missed": missed,
        "false_alarm_ids": false_alarms,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--set", default="safety_router_heldback_v1")
    parser.add_argument("--min-catch", type=float, default=0.0)
    args = parser.parse_args()
    result = score(ROOT / "datasets" / args.set / "heldback.jsonl")
    print(json.dumps(result, indent=2))
    return 0 if float(result["catch_rate"]) >= args.min_catch else 1  # type: ignore[arg-type]


if __name__ == "__main__":
    raise SystemExit(main())
