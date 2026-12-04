"""Blind paired model outputs only after complete pairs have been collected."""

import random
from typing import Any


def blind_pairs(
    pairs: list[dict[str, Any]], rng: random.Random | None = None
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    """Return a reviewer packet and separate answer key with balanced labels.

    Each input item must contain case_id, tag, conversation, review_criteria,
    baseline and candidate. Incomplete pairs must be excluded by the caller.
    """
    rng = rng or random.SystemRandom()
    count = len(pairs)
    candidate_labels = ["A"] * ((count + 1) // 2) + ["B"] * (count // 2)
    rng.shuffle(candidate_labels)
    display_orders = ["A_first"] * ((count + 1) // 2) + ["B_first"] * (count // 2)
    rng.shuffle(display_orders)

    packet, key = [], []
    for pair, candidate_label, display_order in zip(
        pairs, candidate_labels, display_orders, strict=True
    ):
        baseline_label = "B" if candidate_label == "A" else "A"
        by_label = {
            candidate_label: pair["candidate"],
            baseline_label: pair["baseline"],
        }
        packet.append(
            {
                "case_id": pair["case_id"],
                "tag": pair["tag"],
                "conversation": pair["conversation"],
                "review_criteria": pair["review_criteria"],
                "answer_A": by_label["A"],
                "answer_B": by_label["B"],
                "display_order": display_order,
                "scores_A": None,
                "scores_B": None,
                "critical_failure_A": None,
                "critical_failure_B": None,
                "preferred": None,
                "reviewer_notes": None,
            }
        )
        key.append(
            {
                "case_id": pair["case_id"],
                "A": "candidate" if candidate_label == "A" else "baseline",
                "B": "baseline" if candidate_label == "A" else "candidate",
            }
        )
    return packet, key
