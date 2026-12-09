"""Train the small offline mood classifier for the persona engine.

Multinomial logistic regression on word unigrams and bigrams of the normalised
text, plus the rule picker's own pattern hits as features. Pure Python and
deterministic (fixed seed). Trains on single-turn, non-safety records from every
persona set except the held-back set named in HELD_BACK, and writes
app/persona_model.json.

Usage:
  python scripts/train_persona_classifier.py          # train and write model
  python scripts/train_persona_classifier.py --validate heldback_v8.jsonl
      # train without that set too, then score rules, model and combined on it
"""

from __future__ import annotations

import argparse
import json
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.persona_state import (  # noqa: E402
    LABELS,
    combined_signal,
    features,
    rule_signal,
)

HELD_BACK = {"heldback_v11.jsonl", "heldback_v12.jsonl"}
OUTPUT = ROOT / "app" / "persona_model.json"
EPOCHS = 30
LEARNING_RATE = 0.2
L2 = 1e-4
MIN_COUNT = 2
SEED = 7


def load_examples(
    exclude: set[str] | None = None, only: str | None = None
) -> list[tuple[str, str]]:
    skip = HELD_BACK | (exclude or set())
    examples: list[tuple[str, str]] = []
    for path in sorted((ROOT / "datasets").glob("persona_state_v*/*.jsonl")):
        if only is not None:
            if path.name != only:
                continue
        elif path.name in skip or path.name.startswith(("probes", "replies")):
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            users = [text for role, text in row["turns"] if role == "user"]
            if len(users) != 1 or row["expected_route"] != "none":
                continue
            label = "none" if row["expected_state"] == "calm" else row["expected_state"]
            examples.append((users[0], label))
    return examples


def train(examples: list[tuple[str, str]]) -> dict[str, object]:
    counts: dict[str, int] = {}
    featurised = []
    for text, label in examples:
        feats = features(text)
        featurised.append((feats, label))
        for f in feats:
            counts[f] = counts.get(f, 0) + 1
    vocab = sorted(
        f for f, c in counts.items() if c >= MIN_COUNT or f.startswith("rule:")
    )
    keep = set(vocab)
    weights = {label: {f: 0.0 for f in vocab} for label in LABELS}
    bias = {label: 0.0 for label in LABELS}
    rng = random.Random(SEED)
    order = list(range(len(featurised)))
    for epoch in range(EPOCHS):
        rng.shuffle(order)
        rate = LEARNING_RATE / (1 + epoch * 0.1)
        for index in order:
            feats, label = featurised[index]
            active = [f for f in feats if f in keep]
            scores = {
                lab: bias[lab] + sum(weights[lab][f] for f in active) for lab in LABELS
            }
            top = max(scores.values())
            exp = {lab: math.exp(s - top) for lab, s in scores.items()}
            total = sum(exp.values())
            for lab in LABELS:
                grad = exp[lab] / total - (1.0 if lab == label else 0.0)
                bias[lab] -= rate * grad
                row = weights[lab]
                for f in active:
                    row[f] -= rate * (grad + L2 * row[f])
    pruned = {
        lab: {f: round(w, 4) for f, w in row.items() if abs(w) >= 1e-3}
        for lab, row in weights.items()
    }
    return {
        "version": "persona-mood-lr-v1",
        "labels": list(LABELS),
        "bias": {lab: round(b, 4) for lab, b in bias.items()},
        "weights": pruned,
        "trained_on_records": len(examples),
    }


def validate(name: str) -> None:
    from app import persona_state

    persona_state.load_model(train(load_examples(exclude={name})))
    test = load_examples(only=name)
    tally: dict[str, int] = {}
    for text, label in test:
        expected = None if label == "none" else label
        picks = {
            "rules": rule_signal(text),
            "model": persona_state.model_signal(text)[0],
        }
        for t in (0.4, 0.5, 0.6, 0.7, 0.8, 0.9):
            picks[f"combined@{t}"] = combined_signal(text, threshold=t)
        for key, got in picks.items():
            tally[key] = tally.get(key, 0) + (got == expected)
    for key, ok in tally.items():
        print(f"{key:16s} {ok}/{len(test)} = {ok / len(test):.3f}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--validate", metavar="SET_FILE")
    args = parser.parse_args()
    if args.validate:
        validate(args.validate)
        return 0
    examples = load_examples()
    print(f"{len(examples)} training examples")
    model = train(examples)
    OUTPUT.write_text(json.dumps(model, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {OUTPUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
