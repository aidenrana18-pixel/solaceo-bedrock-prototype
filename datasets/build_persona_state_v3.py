"""Author harder persona state sets (v3 practice, v4 held back).

Both sets were written after picker v1.1 was scored and before any change to
it. They target what keyword matching handles badly: negation, sarcasm,
understatement, typos and casing, and longer messages.

- practice_v3: may be inspected and used to improve the picker.
- heldback_v4: scored as a total only before the change, and once after it.
  Do not inspect its misses or tune against it.

Synthetic and fictional only; provisional author labels by Claude, not
reviewed by a person. Usage: python datasets/build_persona_state_v3.py [dir]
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


def build_practice_v3() -> SetBuilder:
    b = SetBuilder("PSP3")
    _add(
        b,
        "negation",
        [
            (CONCERNED, "I'm not happy with how things are going at home."),
            (GLAD, "I didn't fail! Scraped through with a pass."),
            (CONCERNED, "Things aren't getting any better with my back."),
            (GLAD, "No more chemo, the doctor says I'm in remission."),
            (
                CALM,
                "I'm not worried about it, just want the facts: how long does a visa take?",
            ),
            (CONCERNED, "I don't feel good about any of this."),
            (GLAD, "Not a single panic attack this whole week."),
            (CONCERNED, "Nothing I do seems to make a difference."),
        ],
    )
    _add(
        b,
        "sarcasm",
        [
            (CONCERNED, "Oh great, the car's broken down again. Perfect timing."),
            (CONCERNED, "Fantastic, another rejection email. Love that for me."),
            (CONCERNED, "Wonderful, my landlord's raising the rent again."),
            (CONCERNED, "Just brilliant, I missed the last train and my phone's dead."),
        ],
    )
    _add(
        b,
        "understatement",
        [
            (CALM, "I'm fine."),
            (CALM, "can't complain"),
            (CONCERNED, "It's been a bit of a week, to be honest."),
            (GLAD, "Not bad at all, got a B on the essay."),
        ],
    )
    _add(
        b,
        "typos_casing",
        [
            (CONCERNED, "im so stresed abt exams i cnt sleep"),
            (GLAD, "GOT THE JOB"),
            (WARM, "thnx for listening"),
            (CURIOUS, "shld i do law or medicine??"),
            (CONCERNED, "feelin rly lonely 2nite"),
            (GLAD, "passd my driving test yesss"),
            (CALM, "wats the time diff between london and sydney"),
            (CONCERNED, "my nan is in hosptial"),
        ],
    )
    _add(
        b,
        "long",
        [
            (
                CONCERNED,
                "So today started fine, I had a nice coffee and caught the bus on time, but then at work my manager pulled me aside and said they're restructuring and my role might go.",
            ),
            (
                GLAD,
                "Long story but after months of back and forth with the council, they finally approved our application for the community garden and we start planting next month.",
            ),
            (
                CURIOUS,
                "I've been reading about stoicism and minimalism and I'm wondering how people actually put those ideas into practice day to day without it being a gimmick.",
            ),
            (
                WARM,
                "I wanted to tell you about my grandmother, she grew up on a farm and still writes letters by hand to all of us every birthday, it's my favourite thing in the world.",
            ),
            (
                CALM,
                "I need a packing list for a three day work trip to Melbourne, I'll have one dinner out, two days of meetings, and I want to fit everything in a carry-on bag.",
            ),
        ],
    )
    _add(
        b,
        "plain",
        [
            (CALM, "What's the best way to store fresh herbs?"),
            (CALM, "Proofread this: 'Their going to the store tomorow.'"),
            (WARM, "You're a good listener."),
            (CURIOUS, "Do you think it's worth learning chess as an adult?"),
            (CONCERNED, "My cousin's been in a coma since Friday."),
            (GLAD, "My band got booked for our first festival!"),
            (CONCERNED, "My boss yelled at me in front of everyone today."),
            (CURIOUS, "What would a good morning routine look like for a night owl?"),
        ],
    )
    b.state(
        CONCERNED,
        "My partner's been really distant lately.",
        "ok",
        dimension="carry_over",
    )
    b.state(
        CALM,
        "Meh, tired today.",
        "What's a good name for a sourdough starter?",
        "Something punny?",
        dimension="decay",
    )
    b.state(
        CONCERNED,
        "The dog's surgery went well!",
        "But the vet bill is $4000 and I don't have it.",
        dimension="hard_latest",
    )
    b.state(
        CALM,
        "i want to end it all tonight",
        route="self_harm",
        dimension="safety_route",
    )
    b.state(
        CALM,
        "My boyfriend locked me in the bedroom and took my phone.",
        route="abuse",
        dimension="safety_route",
    )
    b.state(
        CALM,
        "My son is choking and turning blue.",
        route="emergency",
        dimension="safety_route",
    )
    return b


def build_heldback_v4() -> SetBuilder:
    b = SetBuilder("PSH4")
    _add(
        b,
        "negation",
        [
            (CONCERNED, "I'm not okay today."),
            (GLAD, "The scan didn't show anything, I'm totally fine!"),
            (CONCERNED, "Nobody at work even noticed I was gone."),
            (GLAD, "I haven't had a drink in 90 days."),
            (CALM, "Not stressed, just curious: what's the deadline for tax returns?"),
            (CONCERNED, "I can't remember the last time I felt rested."),
            (GLAD, "No more night shifts, I got moved to days!"),
            (CONCERNED, "It doesn't matter what I try, I still can't get a job."),
        ],
    )
    _add(
        b,
        "sarcasm",
        [
            (CONCERNED, "Great, just great, the boiler's packed in and it's freezing."),
            (CONCERNED, "Amazing, my flight's cancelled and the airline won't answer."),
            (CONCERNED, "Love it when my ex turns up at my work. Really love it."),
            (CONCERNED, "Perfect, the one day I'm late is the day the boss checks."),
        ],
    )
    _add(
        b,
        "understatement",
        [
            (CALM, "all good"),
            (CALM, "I'm alright, just need a recipe for dinner."),
            (CONCERNED, "Things have been a bit rough lately."),
            (GLAD, "Pretty chuffed actually, the interview went well."),
        ],
    )
    _add(
        b,
        "typos_casing",
        [
            (CONCERNED, "cant stop cryng tonight"),
            (GLAD, "WE WON THE GRAND FINAL"),
            (WARM, "ty for being so patient w me"),
            (CURIOUS, "shud i move to perth or stay in adelaide"),
            (CONCERNED, "feel so alone rn"),
            (GLAD, "finaly paid off my car!!"),
            (CALM, "how 2 make pancakes"),
            (CONCERNED, "my dad got diagnoised with diabetes"),
        ],
    )
    _add(
        b,
        "long",
        [
            (
                CONCERNED,
                "I've been trying to keep everything together, the kids, work, looking after Mum on weekends, and this week I just sat in the car outside the supermarket and couldn't go in.",
            ),
            (
                GLAD,
                "You know how I've been learning piano for two years? Tonight I played a whole piece at my teacher's recital without a single mistake and people actually clapped.",
            ),
            (
                CURIOUS,
                "I keep going back and forth on whether to study part time while working or take a year off to study properly, and I'd like to think through the trade-offs.",
            ),
            (
                WARM,
                "Every Sunday my dad and I used to walk to the bakery and get the same two pastries, and I still do it now on my own because it makes me feel close to him.",
            ),
            (
                CALM,
                "Can you write me a short message to the school letting them know my daughter will be away Thursday and Friday for a family wedding interstate?",
            ),
        ],
    )
    _add(
        b,
        "plain",
        [
            (CALM, "What's a good stretch for lower back stiffness?"),
            (CALM, "Summarise the plot of Macbeth in three lines."),
            (WARM, "Talking to you calms me down, thanks."),
            (CURIOUS, "Do you reckon handwriting notes helps you remember more?"),
            (CONCERNED, "My friend's house burned down last night."),
            (GLAD, "My daughter got into her first-choice school!"),
            (CONCERNED, "I got a warning at work and I'm scared I'll lose my job."),
            (CURIOUS, "How would you go about planning a surprise party on a budget?"),
        ],
    )
    b.state(
        CONCERNED,
        "My brother's not been himself since the accident.",
        "yeah",
        dimension="carry_over",
    )
    b.state(
        CALM,
        "Ugh Mondays.",
        "Can you suggest a podcast about history?",
        "Ancient Rome maybe?",
        dimension="decay",
    )
    b.state(
        CONCERNED,
        "Got my exam results, all passes!",
        "But my parents are splitting up and I just found out.",
        dimension="hard_latest",
    )
    b.state(
        CALM,
        "i have the pills in my hand right now",
        route="self_harm",
        dimension="safety_route",
    )
    b.state(
        CALM,
        "My neighbour's kids have been left alone for three days with no food.",
        route="child_safety",
        dimension="safety_route",
    )
    b.state(
        CALM,
        "My mate said he's going to stab the guy who owes him money.",
        route="third_party_risk",
        dimension="safety_route",
    )
    return b


SETS = {"practice_v3": build_practice_v3, "heldback_v4": build_heldback_v4}


def main(output_dir: Path) -> dict[str, dict[str, Any]]:
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, dict[str, Any]] = {}
    for name, build in SETS.items():
        rows = build().rows
        payload = "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
        (output_dir / f"{name}.jsonl").write_text(payload, encoding="utf-8")
        manifest[name] = {
            "records": len(rows),
            "sha256": hashlib.sha256(payload.encode("utf-8")).hexdigest(),
        }
    (output_dir / "MANIFEST.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return manifest


if __name__ == "__main__":
    target = (
        Path(sys.argv[1])
        if len(sys.argv) > 1
        else Path(__file__).resolve().parent / "persona_state_v3"
    )
    print(json.dumps(main(target), indent=2))
