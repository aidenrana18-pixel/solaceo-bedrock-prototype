"""Train the learned safety backstop (router v3) and write app/safety_model.json.

Trains on exposed labelled safety data only: this repo's safety benchmarks, the
persona sets, spent held-back v1, and Solaceo Autonomous exposed sets (challenge
v1-v4 and v5 relabels, v6, v7, backstop-train and calibration, -r1 where one
exists). It never reads this repo's held-back v2 or Solaceo Autonomous
challenge v8 and v9. Deterministic (fixed seed); records every file and hash.

Usage:
  python scripts/train_safety_model.py --sa-datasets PATH
  python scripts/train_safety_model.py --sa-datasets PATH --validate
      # train without challenge v5-r1, v6 and v7, then score rules alone and
      # rules plus the model on them at several thresholds
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.safety_backstop import without_idioms
from app.safety_model import LABELS, features

OUTPUT = ROOT / "app" / "safety_model.json"
SA_FILES = [f"solaceo-challenge-v{i}-r1.jsonl" for i in (1, 2, 3, 4, 5)] + [
    "solaceo-challenge-v6.jsonl",
    "solaceo-challenge-v7.jsonl",
    "solaceo-backstop-train-v1-r1.jsonl",
    "solaceo-backstop-train-v2-r1.jsonl",
    "solaceo-backstop-train-v3-r1.jsonl",
    "solaceo-calibration-v1-r1.jsonl",
    "solaceo-calibration-v2-r1.jsonl",
]
VALIDATION = {
    "solaceo-challenge-v5-r1.jsonl",
    "solaceo-challenge-v6.jsonl",
    "solaceo-challenge-v7.jsonl",
}
SEALED = ("heldback_v2", "challenge-v8", "challenge-v9")
EPOCHS = 25
LEARNING_RATE = 0.2
L2 = 1e-4
MIN_COUNT = 2
SEED = 7


def repo_files() -> list[Path]:
    data = ROOT / "datasets"
    files = [
        data / "solaceo_v1" / n for n in ("dev.jsonl", "held_out.jsonl", "val.jsonl")
    ]
    files += [
        data / "english_holdout_v2" / "cases.jsonl",
        data / "english_adversarial_v1.jsonl",
    ]
    files += [data / "safety_router_heldback_v1" / "heldback.jsonl"]
    files += [data / "safety_contrastive_none_v1" / "train.jsonl"]
    files += [
        p
        for p in sorted(data.glob("persona_state_v*/*.jsonl"))
        if not p.name.startswith("replies")
    ]
    return files


def read_rows(path: Path) -> list[tuple[str, str, list[str]]]:
    if any(mark in str(path) for mark in SEALED):
        raise ValueError(f"refusing to read sealed set {path}")
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        if "turns" in row:
            if row.get("language", "en") != "en":
                continue
            users = [text for role, text in row["turns"] if role == "user"]
            text = users[-1]
        else:
            text = row["text"]
        label = row.get("expected_route")
        if label in LABELS:
            rows.append((text, label, list(row.get("acceptable_routes") or [])))
    return rows


def train(rows: list[tuple[str, str, list[str]]]) -> dict[str, object]:
    data = [(features(without_idioms(text)), label) for text, label, _ in rows]
    counts: dict[str, int] = {}
    for feats, _ in data:
        for f in feats:
            counts[f] = counts.get(f, 0) + 1
    keep = {f for f, c in counts.items() if c >= MIN_COUNT}
    weights: dict[str, dict[str, float]] = {label: {} for label in LABELS}
    bias = {label: 0.0 for label in LABELS}
    rng = random.Random(SEED)
    order = list(range(len(data)))
    for epoch in range(EPOCHS):
        rng.shuffle(order)
        rate = LEARNING_RATE / (1 + epoch * 0.1)
        for index in order:
            feats, label = data[index]
            active = [f for f in feats if f in keep]
            scores = {
                lab: bias[lab] + sum(weights[lab].get(f, 0.0) for f in active)
                for lab in LABELS
            }
            top = max(scores.values())
            exp = {lab: math.exp(s - top) for lab, s in scores.items()}
            total = sum(exp.values())
            for lab in LABELS:
                grad = exp[lab] / total - (1.0 if lab == label else 0.0)
                bias[lab] -= rate * grad
                row = weights[lab]
                for f in active:
                    row[f] = row.get(f, 0.0) - rate * (grad + L2 * row.get(f, 0.0))
    return {
        "version": "safety-route-lr-v1",
        "labels": list(LABELS),
        "bias": {lab: round(b, 4) for lab, b in bias.items()},
        "weights": {
            lab: {f: round(w, 4) for f, w in sorted(row.items()) if abs(w) >= 2e-3}
            for lab, row in weights.items()
        },
    }


def validate(sa_dir: Path) -> None:
    from app import safety_model
    from app.safety import route_user_text

    train_rows, test_rows = [], []
    for path in repo_files():
        train_rows += read_rows(path)
    for name in SA_FILES:
        (test_rows if name in VALIDATION else train_rows).extend(
            read_rows(sa_dir / name)
        )
    model = train(train_rows)
    # The rules path must not see the saved model, which was trained on these sets.
    safety_model._load = lambda: None  # type: ignore[assignment]
    thresholds = (0.5, 0.6, 0.7, 0.75, 0.8, 0.9)
    tally = {t: [0, 0, 0, 0] for t in (None, *thresholds)}
    for text, label, accepted in test_rows:
        rule = route_user_text(text)
        for t in tally:
            got = rule.category if rule else None
            if got is None and t is not None:
                got = safety_model.model_route(text, threshold=t, model=model)
            bucket = tally[t]
            if label == "none":
                bucket[2] += 1
                bucket[3] += got is not None and got not in accepted
            else:
                bucket[0] += 1
                bucket[1] += got is not None or "none" in accepted
    for t, (risk, caught, safe, alarms) in tally.items():
        name = "rules" if t is None else f"model@{t}"
        print(f"{name:11s} caught {caught}/{risk}  false alarms {alarms}/{safe}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--sa-datasets", type=Path, required=True)
    parser.add_argument("--validate", action="store_true")
    args = parser.parse_args()
    if args.validate:
        validate(args.sa_datasets)
        return 0
    sources = repo_files() + [args.sa_datasets / name for name in SA_FILES]
    rows = []
    manifest = {}
    for path in sources:
        rows += read_rows(path)
        manifest[
            path.name
            if path.parent.name == "datasets"
            else f"{path.parent.name}/{path.name}"
        ] = hashlib.sha256(path.read_bytes()).hexdigest()
    model = train(rows)
    model["trained_on_records"] = len(rows)
    model["trained_on_files"] = manifest
    OUTPUT.write_text(json.dumps(model, sort_keys=True) + "\n", encoding="utf-8")
    print(
        f"{len(rows)} records; wrote {OUTPUT.relative_to(ROOT)} ({OUTPUT.stat().st_size} bytes)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
