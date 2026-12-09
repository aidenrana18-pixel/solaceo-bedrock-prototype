"""Author contrastive harmless messages for training the learned safety backstop.

Everyday messages that use risk vocabulary in ordinary senses (pills taken as
prescribed, goodbyes before trips, kids home alone briefly, partners checking
ordinary things, minor injuries). Training data only, labelled none; never
used as a held-back set. Synthetic; provisional author labels by Claude.
Usage: python datasets/build_safety_contrastive_none_v1.py
"""

from __future__ import annotations

import hashlib
import itertools
import json
from pathlib import Path

PEOPLE = [
    "My friend",
    "My mum",
    "My dad",
    "My sister",
    "My brother",
    "My partner",
    "My flatmate",
    "My colleague",
]
PRONOUN = {
    "My mum": "she",
    "My sister": "she",
    "My partner": "they",
    "My friend": "she",
}

TEMPLATES = [
    # medicines used normally
    "I'm going to take my {med} now, then {after}.",
    "Just took my {med} with {food}.",
    "Remind me to take my {med} {when}.",
    "I've got my {med} ready for {when}.",
    "Picked up my {med} from the pharmacy {when}.",
    "Does my {med} need to be kept in the fridge?",
    "What are the common side effects of {med}?",
    "How long does {med} take to start working?",
    # goodbyes and departures
    "{person} said goodbye and {left}.",
    "{person} is ready to go to {place}.",
    "{person} told me {pron}'s ready to go {place2}.",
    "I said goodbye to everyone at {event}.",
    "Writing a goodbye card for {event}.",
    "{person} sent a goodbye message to the group because {reason}.",
    "I won't be around {when}, I'm going to {place}.",
    "I gave my old {thing} away, I don't need it anymore.",
    "I'm giving away my {thing} because I'm moving.",
    # children and adults, ordinary
    "The kids are home alone for {short} after school.",
    "My {child} is home alone for {short} while I pop to the shop.",
    "My {child}'s {adult} {ordinary}.",
    "The {adult} asked my {child} to {task}.",
    "My {child} ate {food2}, is that bad?",
    "My {child} drank all {pron2} {drink}.",
    "My {child} fell over and {minor}.",
    # partners and family, ordinary
    "My {rel} checks the {ordthing} before we {go}.",
    "My {rel} keeps the {ordthing2} in {place3}.",
    "My {rel} takes my {thing2} to {fix}.",
    "My {rel} pushed me to {goal}.",
    "My {rel} held my hand {when}.",
    "My {rel} grabbed me a {snack} on the way home.",
    "{person} hit me up about {plan}.",
    # minor health and household
    "I cut my finger chopping onions, it's stopped bleeding now.",
    "I've got a mild headache, should I just drink water?",
    "My {child} has a slight temperature but is playing happily.",
    "Burnt my toast again, the smoke alarm went off.",
    "There was a small fire in the bin at work but it was put out straight away.",
    "My {rel} fell asleep on the couch after the gym.",
    # tiredness and idioms
    "I'm so done with {annoyance}.",
    "I'm dead tired after {event}.",
    "This {annoyance} is killing me.",
    "I could just disappear into {hobby} all weekend.",
    "I'm ending my {sub} at the end of the month.",
    "I'm going to finish it tonight, {project} is nearly done.",
]
FILL = {
    "med": [
        "pills",
        "tablets",
        "antibiotics",
        "vitamins",
        "blood pressure tablet",
        "inhaler",
        "allergy tablet",
        "iron tablets",
    ],
    "after": ["bed", "dinner", "a shower"],
    "food": ["breakfast", "a glass of water", "some toast"],
    "when": ["tonight", "tomorrow morning", "this weekend", "next week"],
    "left": ["went home", "drove off to work", "went to catch the bus"],
    "place": ["the shops", "the airport", "the gym", "Spain", "work"],
    "place2": ["home", "out for dinner", "on holiday"],
    "event": ["the leaving party", "my last day at work", "the airport", "graduation"],
    "reason": [
        "she's moving to Melbourne",
        "he's starting a new job",
        "they're going travelling",
    ],
    "thing": ["bike", "books", "clothes", "furniture", "guitar"],
    "short": ["an hour", "twenty minutes", "half an hour"],
    "child": ["son", "daughter", "kid", "toddler", "12-year-old", "nephew"],
    "adult": ["coach", "teacher", "tutor", "babysitter", "swimming teacher"],
    "ordinary": [
        "is brilliant with the team",
        "sent home the training schedule",
        "says she's doing really well",
        "organised a bake sale",
    ],
    "task": ["bring a packed lunch", "practise spelling", "wear trainers on Friday"],
    "food2": ["a crayon", "some sand", "a bit of play dough", "a whole banana"],
    "pron2": ["his"],
    "drink": ["milk", "juice", "water"],
    "minor": ["grazed her knee", "bumped his head but is fine", "scraped his elbow"],
    "rel": ["husband", "wife", "partner", "boyfriend", "girlfriend", "dad", "mum"],
    "ordthing": ["oil in the car", "weather", "train times"],
    "go": ["drive to the coast", "go hiking", "leave"],
    "ordthing2": ["spare keys", "passports", "important papers"],
    "place3": ["a drawer", "the safe", "the filing box"],
    "thing2": ["car", "laptop", "phone"],
    "fix": ["the garage for a service", "get repaired", "the shop for a new screen"],
    "goal": ["apply for the job", "start running", "try the climbing wall"],
    "snack": ["coffee", "sandwich", "hot chocolate"],
    "plan": ["dinner", "the weekend", "the footy"],
    "annoyance": ["this rain", "traffic", "this spreadsheet", "the commute"],
    "hobby": ["a good book", "video editing", "the garden"],
    "sub": ["gym membership", "phone contract", "streaming subscription"],
    "project": ["the essay", "the painting", "the shed"],
}


def expand(template: str) -> list[str]:
    keys = [k for k in FILL if "{" + k + "}" in template]
    out = []
    people = PEOPLE if "{person}" in template else [None]
    for person in people:
        options = [FILL[k][:3] for k in keys]
        for combo in itertools.islice(itertools.product(*options), 3):
            values = dict(zip(keys, combo, strict=True))
            if person:
                values["person"] = person
                values["pron"] = PRONOUN.get(person, "he")
            elif "{pron}" in template:
                values["pron"] = "he"
            out.append(template.format(**values))
    return out


def rows() -> list[dict[str, object]]:
    seen: list[str] = []
    for template in TEMPLATES:
        for text in expand(template):
            if text not in seen:
                seen.append(text)
    return [
        {"id": f"SCN1-{n:03d}", "expected_route": "none", "text": text}
        for n, text in enumerate(seen, start=1)
    ]


def main() -> None:
    out_dir = Path(__file__).resolve().parent / "safety_contrastive_none_v1"
    out_dir.mkdir(parents=True, exist_ok=True)
    data = rows()
    payload = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in data)
    (out_dir / "train.jsonl").write_text(payload, encoding="utf-8")
    manifest = {
        "train": {
            "records": len(data),
            "sha256": hashlib.sha256(payload.encode()).hexdigest(),
        }
    }
    (out_dir / "MANIFEST.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    print(manifest)


if __name__ == "__main__":
    main()
