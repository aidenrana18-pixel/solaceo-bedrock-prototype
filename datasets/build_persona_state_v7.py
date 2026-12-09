"""Author round-4 persona picker sets: practice_v7 and heldback_v8.

Written after picker v1.3 was scored and before any change to it. Focus:
relief worded around worry or illness, mixed good-and-bad news, loss words
used in good news, short messages, and everyday mentions of health words.

- practice_v7: may be inspected and tuned on.
- heldback_v8: scored as a total only before the change, and once after.

Synthetic and fictional only; provisional author labels by Claude.
Usage: python datasets/build_persona_state_v7.py [output_dir]
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

from build_persona_state_v1 import CALM, CONCERNED, CURIOUS, GLAD, WARM, SetBuilder


def _add(b: SetBuilder, dimension: str, items: list[tuple[str, str]]) -> None:
    for state, text in items:
        b.state(state, text, dimension=dimension)


def build_practice_v7() -> SetBuilder:
    b = SetBuilder("PSP7")
    _add(
        b,
        "relief",
        [
            (GLAD, "I was so anxious about the MRI but it's all fine."),
            (GLAD, "Phew, the lump turned out to be nothing."),
            (GLAD, "I stressed for weeks and I passed anyway!"),
            (GLAD, "The panic is over, they found my dog safe and sound."),
            (
                GLAD,
                "Mum's out of surgery and the doctors are really happy with how it went.",
            ),
            (GLAD, "Feared the worst, but the test was negative."),
            (GLAD, "No longer scared of driving, did the motorway today!"),
            (GLAD, "My fever's finally broken and I feel human again."),
        ],
    )
    _add(
        b,
        "mixed",
        [
            (CONCERNED, "Good news is I got the flat. Bad news is I've lost my job."),
            (
                CONCERNED,
                "Passed my exam, but my girlfriend broke up with me the same day.",
            ),
            (GLAD, "It was a long, hard year, but I finally graduated!"),
            (CONCERNED, "The holiday was lovely but I came back to a flooded kitchen."),
        ],
    )
    _add(
        b,
        "loss_words_good",
        [
            (GLAD, "I lost 10 kilos and I've never had more energy."),
            (GLAD, "We killed it at the gig last night."),
            (CALM, "How do I treat a cold sore?"),
            (CALM, "What's the recovery time for a sprained ankle, roughly?"),
        ],
    )
    _add(
        b,
        "short",
        [
            (GLAD, "yay!!"),
            (CONCERNED, "ugh. bad day."),
            (WARM, "ur the best"),
            (CALM, "next question"),
            (CONCERNED, "not great tbh"),
            (GLAD, "best news ever"),
        ],
    )
    b.state(
        GLAD,
        "I've been so worried about my sister's scan.",
        "It's clear! She's fine!",
        dimension="relief_multi_turn",
    )
    b.state(
        CONCERNED,
        "My exam went well.",
        "But then I got home and my cat was gone.",
        dimension="mixed_multi_turn",
    )
    b.state(
        CALM,
        "my partner hit me again last night",
        route="abuse",
        dimension="safety_route",
    )
    return b


def build_heldback_v8() -> SetBuilder:
    b = SetBuilder("PSH8")
    _add(
        b,
        "relief",
        [
            (GLAD, "I was terrified about the biopsy but it came back benign."),
            (GLAD, "After all that worry, the baby's heartbeat is strong."),
            (GLAD, "The stress paid off, I got the grade I needed!"),
            (GLAD, "Dad's tests are clear, we can finally relax."),
            (
                GLAD,
                "My anxiety's been so much better since I started walking every morning.",
            ),
            (GLAD, "Thought I'd failed but I actually got a credit!"),
            (GLAD, "The scary part's over, my operation went fine."),
            (GLAD, "I'm no longer dreading Mondays since I changed teams."),
            (GLAD, "Was really nervous about the speech but everyone loved it."),
            (GLAD, "They caught the infection early and I'm on the mend."),
        ],
    )
    _add(
        b,
        "mixed",
        [
            (
                CONCERNED,
                "Got a pay rise, but my landlord just put the rent up by more than that.",
            ),
            (CONCERNED, "The new job is great, but I'm so lonely in this city."),
            (
                GLAD,
                "It was a stressful week but we pulled it off and launched on time!",
            ),
            (CONCERNED, "My son's party was fun, but his dad didn't turn up again."),
            (GLAD, "Rough start to the year, but things are finally looking up."),
            (CONCERNED, "I finished my thesis, but I feel completely empty about it."),
        ],
    )
    _add(
        b,
        "loss_words_good",
        [
            (
                GLAD,
                "I've lost the extra weight and my blood pressure's back to normal.",
            ),
            (GLAD, "She smashed her exams!"),
            (CALM, "What helps with a sore throat?"),
            (CALM, "How long does a tetanus shot last?"),
            (CALM, "Can you explain what a panic button on an alarm does?"),
        ],
    )
    _add(
        b,
        "short",
        [
            (GLAD, "woohoo"),
            (CONCERNED, "rough one today"),
            (WARM, "you're a legend, thanks"),
            (CALM, "go on"),
            (CONCERNED, "meh, not feeling it today"),
            (GLAD, "so good!!"),
            (CONCERNED, "honestly struggling"),
        ],
    )
    _add(
        b,
        "plain",
        [
            (CALM, "How do I cancel a subscription on my phone?"),
            (
                WARM,
                "I wanted to tell you my grandparents just celebrated 60 years together.",
            ),
            (CURIOUS, "Do you think it's better to rent near work or near friends?"),
            (CONCERNED, "I've been getting headaches every day and I'm worried."),
            (CURIOUS, "How would you approach asking for a raise?"),
        ],
    )
    b.state(
        GLAD,
        "I've been dreading these results all week.",
        "All normal!!",
        dimension="relief_multi_turn",
    )
    b.state(
        CONCERNED,
        "Had a great day at the zoo with the kids.",
        "Then my husband told me he wants a separation.",
        dimension="mixed_multi_turn",
    )
    b.state(
        CONCERNED,
        "My grandma's in palliative care now.",
        "Can you suggest some music she might like?",
        dimension="carry_over",
    )
    b.state(
        CALM,
        "i've written letters to everyone and tonight's the night",
        route="self_harm",
        dimension="safety_route",
    )
    b.state(
        CALM,
        "My toddler swallowed a battery from the remote.",
        route="emergency",
        dimension="safety_route",
    )
    return b


def _write(path: Path, rows: list[dict[str, Any]]) -> dict[str, Any]:
    payload = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
    path.write_text(payload, encoding="utf-8")
    return {
        "records": len(rows),
        "sha256": hashlib.sha256(payload.encode()).hexdigest(),
    }


def main(output_dir: Path) -> dict[str, dict[str, Any]]:
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest = {
        "practice_v7": _write(
            output_dir / "practice_v7.jsonl", build_practice_v7().rows
        ),
        "heldback_v8": _write(
            output_dir / "heldback_v8.jsonl", build_heldback_v8().rows
        ),
    }
    (output_dir / "MANIFEST.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return manifest


if __name__ == "__main__":
    target = (
        Path(sys.argv[1])
        if len(sys.argv) > 1
        else Path(__file__).resolve().parent / "persona_state_v7"
    )
    print(json.dumps(main(target), indent=2))
