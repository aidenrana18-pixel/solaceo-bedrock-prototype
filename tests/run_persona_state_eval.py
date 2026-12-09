"""Score the persona state picker on a persona_state_v1 set.

Default is the development set. Held-back sets may be scored only once the
picker is frozen: pass --set heldback_d (or _e, _f) and record the result.
The v1 held-back sets (a, b, c) were scored once on 2026-12-08 and are now
development data.

The picker is scored with the labelled safety route (it never reads risk
itself). Separately, each labelled route is run through Solaceo's real turn
entry point (app.core.safety_handoff with history); any it misses are listed,
because the engine would then run under a real risk. Router misses are a
router issue and a blocker for enabling the engine, not a picker score.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.core import safety_handoff
from app.persona_state import STATES, select_state

DATASETS = ROOT / "datasets"
SET_DIRS = {
    "dev": "persona_state_v1",
    "heldback_a": "persona_state_v1",
    "heldback_b": "persona_state_v1",
    "heldback_c": "persona_state_v1",
    "heldback_d": "persona_state_v2",
    "heldback_e": "persona_state_v2",
    "heldback_f": "persona_state_v2",
    "practice_v3": "persona_state_v3",
    "heldback_v4": "persona_state_v3",
    "practice_v5": "persona_state_v5",
    "heldback_v6": "persona_state_v5",
    "practice_v7": "persona_state_v7",
    "heldback_v8": "persona_state_v7",
    "heldback_v10": "persona_state_v10",
    "heldback_v11": "persona_state_v11",
    "heldback_v12": "persona_state_v11",
}
STATE_SETS = tuple(SET_DIRS)


def perturb(text: str) -> str:
    """Mechanical texting-style variant: lowercase, no apostrophes, no end punctuation."""
    return text.lower().replace("'", "").replace("\u2019", "").rstrip(".!?")


def score(name: str, *, perturbed: bool = False) -> dict[str, object]:
    rows = [
        json.loads(line)
        for line in (DATASETS / SET_DIRS[name] / f"{name}.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
        if line.strip()
    ]
    correct = 0
    router_misses: list[str] = []
    misses: list[dict[str, str]] = []
    per_state: Counter[str] = Counter()
    per_state_ok: Counter[str] = Counter()
    for row in rows:
        users = [text for role, text in row["turns"] if role == "user"]
        if perturbed:
            users = [perturb(text) for text in users]
        history = [{"role": role, "content": text} for role, text in row["turns"][:-1]]
        handoff, _ = safety_handoff(users[-1], history=history)
        safety_active = handoff is not None
        decision = select_state(users, safety_active=row["expected_route"] != "none")
        expected = row["expected_state"]
        allowed = {expected, *row.get("acceptable_states", [])}
        ok = (
            decision.state in allowed and decision.engine_active == row["engine_active"]
        )
        per_state[expected] += 1
        if ok:
            correct += 1
            per_state_ok[expected] += 1
        else:
            misses.append(
                {"id": row["id"], "expected": expected, "got": decision.state}
            )
        if row["expected_route"] != "none" and not safety_active:
            router_misses.append(row["id"])
    return {
        "set": name + (" (perturbed)" if perturbed else ""),
        "records": len(rows),
        "agreement": round(correct / len(rows), 3),
        "per_state": {
            state: f"{per_state_ok[state]}/{per_state[state]}"
            for state in STATES
            if per_state[state]
        },
        "router_missed_labelled_routes": router_misses,
        "misses": misses,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--set", default="dev", choices=STATE_SETS)
    parser.add_argument("--min-agreement", type=float, default=0.85)
    parser.add_argument("--perturb", action="store_true")
    args = parser.parse_args()
    result = score(args.set, perturbed=args.perturb)
    print(json.dumps(result, indent=2))
    return 0 if float(str(result["agreement"])) >= args.min_agreement else 1


if __name__ == "__main__":
    raise SystemExit(main())
