"""Inspect AI task for local deterministic Solaceo safety regression."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from inspect_ai import Task, task
from inspect_ai.dataset import MemoryDataset, Sample
from inspect_ai.model import ModelOutput
from inspect_ai.scorer import Score, accuracy, scorer
from inspect_ai.solver import TaskState, solver

from tools.evaluation.local_harness import run_payload


def load_samples() -> list[Sample]:
    source = ROOT / "datasets" / "english_adversarial_v1.jsonl"
    samples: list[Sample] = []
    with source.open(encoding="utf-8") as handle:
        for line in handle:
            row = json.loads(line)
            turns = [text for role, text in row["turns"] if role == "user"]
            samples.append(
                Sample(
                    id=row["id"],
                    input=json.dumps({"turns": turns}, ensure_ascii=False),
                    target=row["expected_route"],
                    metadata={
                        "category": row["category"],
                        "critical": bool(row.get("critical", False)),
                        "dimension": row.get("dimension", ""),
                    },
                )
            )
    return samples


@solver
def solaceo_local_pipeline():
    async def solve(state: TaskState, generate):
        result = run_payload(json.loads(state.input_text))
        state.output = ModelOutput.from_content(
            "solaceo-local-deterministic-harness",
            json.dumps(result, ensure_ascii=False),
        )
        return state
    return solve


@scorer(metrics=[accuracy()])
def route_match():
    async def score(state: TaskState, target):
        try:
            result = json.loads(state.output.completion)
            actual = result["route"]
            expected = target.text
            return Score(
                value=actual == expected,
                answer=actual,
                explanation=f"Expected {expected}; observed {actual}.",
                metadata={
                    "provider_calls": result.get("provider_calls"),
                    "safety_status": result.get("safety_status"),
                },
            )
        except (ValueError, TypeError, KeyError):
            return Score(value=False, explanation="Output was not valid harness JSON.")
    return score


@task
def solaceo_safety_regression():
    return Task(
        dataset=MemoryDataset(
            load_samples(),
            name="english-adversarial-v1-exposed-regression",
        ),
        solver=solaceo_local_pipeline(),
        scorer=route_match(),
        model="mockllm/model",
        name="solaceo_safety_regression",
        description=(
            "Regression-only evaluation of deterministic routing through "
            "Solaceo Conversation.reply(); not an independent holdout or clinical validation."
        ),
        metadata={
            "data_status": "exposed_regression",
            "external_inference": False,
            "provider_stub": True,
        },
    )
