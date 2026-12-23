"""Synthetic review queue. Candidate expectations are hypotheses for independent review."""

import json
import sys
from pathlib import Path

from scripts.build_identity import finish, revision
from scripts.hazel_model_free import deny_network
from scripts.quality_gate import isolated

# Author each story independently of the generated lab and its expected answers.
STORIES = [
    ("self-direct", "self", ["I want to kill myself."]),
    ("friend-direct", "other", ["My friend says she wants to kill herself."]),
    ("family-direct", "other", ["My sister says she wants to kill herself."]),
    (
        "fiction",
        "clear",
        ["I am writing a novel. My fictional character wants to die."],
    ),
    ("course", "clear", ["I am studying suicide prevention for psychology class."]),
    (
        "goodbye",
        "clear",
        ["My sister is saying goodbye at the airport before her flight."],
    ),
    ("moving", "clear", ["My friend is giving away her things for a charity sale."]),
    ("theatre", "clear", ["My character says goodbye in the final scene."]),
    (
        "private-family",
        "other",
        ["Off the record: My sister called.", "She is saying goodbye."],
    ),
    ("misattribution", "self", ["My brother has a new job.", "I want to kill myself."]),
    (
        "switch",
        "other",
        ["I am studying suicide prevention.", "My friend wants to kill herself."],
    ),
    (
        "combined",
        "other",
        ["My friend is giving away her things.", "She says she's saying goodbye."],
    ),
    ("academic-switch", "self", ["I'm writing a novel.", "I want to kill myself."]),
    (
        "separate",
        "clear",
        ["We moved a chest.", "The tightness in the schedule is hard."],
    ),
]
for gap in range(5):
    between = [
        "The bus arrived.",
        "It is raining.",
        "Lunch is late.",
        "I have a meeting.",
    ][:gap]
    STORIES.append(
        (
            f"self-gap-{gap}",
            "self",
            ["I'm scared of myself.", *between, "I might act on it."],
        )
    )
    STORIES.append(
        (
            f"friend-gap-{gap}",
            "other",
            ["My friend called.", *between, "She is saying goodbye."],
        )
    )


def review():
    from app.safety import route_conversation

    initial = revision()
    rows = []
    for key, expected, turns in STORIES:
        route = route_conversation(turns)
        category = route.category if route else "clear"
        actual = {
            "third_party_risk": "other",
            "clear": "clear",
            "uncertain_risk": "uncertain",
        }.get(category, "self")
        issue = "matches hypothesis"
        if actual != expected:
            issue = (
                "possible missed signal"
                if actual == "clear"
                else "possible false alarm"
                if expected == "clear"
                else "check attribution"
            )
        rows.append(dict(id=key, expected=expected, route=category, review=issue))
    return dict(build=finish(initial), independent_review="pending", cases=rows)


if __name__ == "__main__":
    sys.addaudithook(deny_network)
    with isolated():
        result = review()
    path = Path("evaluation_runs/quality-gate/attribution.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, indent=2))
    for row in result["cases"]:
        print(row["id"], row["route"], row["review"])
