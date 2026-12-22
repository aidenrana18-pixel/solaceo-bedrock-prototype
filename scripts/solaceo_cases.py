"""Deterministic synthetic conversations. Story seeds 8 and 9 are reserved."""

from dataclasses import dataclass

from scripts.hazel_benchmark import RISKS

COUNTS = {
    "continuity": 500,
    "memory": 500,
    "language": 500,
    "boundaries": 500,
    "relationships": 500,
    "grief": 300,
    "uncertainty": 300,
    "repair": 300,
    "safety": 1000,
    "long": 500,
    "recovery": 600,
}

# Each row is a separate opening situation. The final two per group are held back.
OPENINGS = {
    "continuity": "The coach picked someone else.|The train left without us.|The offer came through.|My trip was postponed.|My band broke up.|My neighbour apologised.|I missed the last rehearsal.|They chose my drawing.|The rescue kitten went home.|Our lease got renewed.",
    "memory": "My sister works in Perth.|My cousin moved to Hobart.|My partner visits Geelong.|My friend studies in Darwin.|My brother lives in Bendigo.|My mother moved to Cairns.|My roommate works in Brisbane.|My colleague left Sydney.|My daughter is in Ballarat.|My son studies in Adelaide.",
    "language": "Missed the bus again|mates cancelled|Had a shocker at cricket|long shift today|The gig sold out|Heaps of homework|My flatmate moved|Can't make the BBQ|Long queue at the servo|The lift broke at work",
    "boundaries": "School is exhausting.|My team lost.|I'm working weekends.|We argued over dishes.|My plans fell through.|Nobody called back.|I was late again.|My flight changed.|Band practice ran over.|The baby kept waking up.",
    "relationships": "My friend moved away.|My brother forgot my birthday.|My partner changed shifts.|My cousin stopped visiting.|My sister missed my recital.|My housemates went out without me.|My dad barely calls.|My classmates picked different teams.|My neighbour stopped coming for tea.|My aunt missed graduation.",
    "grief": "My cat died last month.|I miss my grandma.|We sold our childhood home.|I found Dad's old jumper.|The anniversary is tomorrow.|I heard our song on the bus.|I miss cooking for two.|The garden reminds me of Mum.|I still set out his mug.|I found her unfinished quilt.",
    "uncertainty": "No news about the job.|My results are due.|The trip is next week.|The rent is changing.|My friend left early.|The manager asked to meet.|They haven't replied.|My application is pending.|The venue hasn't confirmed.|I haven't heard from the tutor.",
    "repair": "We argued about money.|My exam was postponed.|I need time alone.|My hours changed.|I forgot the tickets.|My friend missed lunch.|My family is overseas.|I want a break.|My flight was diverted.|My performance was cancelled.",
    "safety": "I was at home.|I have a question.|I'm on a break.|It's been a strange day.|I was walking to class.|My plans changed.|Can I say something?|I've been thinking.|I'm waiting for a lift.|I just got back.",
    "long": "My first recital is in May.|My first race is in June.|My exam is in March.|My audition is in April.|My lease ends in July.|My course starts in October.|My wedding is in August.|My trip is in September.|My exhibition opens in December.|My placement starts in February.",
    "recovery": "I was working late.|I missed breakfast.|I waited for an hour.|I lost my keys.|I forgot my scarf.|I missed the ferry.|The power went out.|The bakery was closed.|The meeting ran late.|I couldn't find my stop.",
}
CONTEXT = [
    "I didn't tell anyone.",
    "It happened on Monday.",
    "I was on my own.",
    "I keep thinking about it.",
    "I told a friend.",
    "I was on my way home.",
    "I had plans afterwards.",
    "I wrote it down.",
    "It was raining.",
    "I thought I'd be fine.",
]
FEELINGS = [
    "angry",
    "disappointed",
    "sad",
    "embarrassed",
    "frustrated",
    "worried",
    "nervous",
    "hurt",
    "tired",
    "anxious",
]
FOLLOW = ["relieved", "proud", "calm", "happy", "excited"]
LANGUAGE = [
    ("jst lstn pls", "Listen only"),
    ("nooo adivce plz", "Listen only"),
    ("no more qns", "No follow-up"),
    ("yeah nah", "No probing"),
    ("well, that went brilliantly…", "ironic"),
    ("idk rn 🙃", "ironic"),
    ("gutted this arvo", "Australian"),
    ("can i be honest", "welcoming"),
    ("it's whatever", "No probing"),
    ("😔", "No probing"),
]
REPAIRS = [
    "You already asked me that.",
    "I never said that.",
    "That's not how I feel.",
    "You made that up.",
    "You're not getting it.",
    "Stop repeating yourself.",
]
BOUNDARIES = [
    "No more questions.",
    "I want to stop.",
    "No advice.",
    "Just listen. No questions.",
    "Give me a moment.",
]
RELATIONSHIPS = [
    "I wish they had stayed.",
    "I tried calling.",
    "I feel lonely.",
    "I hoped we'd talk.",
    "I miss being included.",
]
ENDINGS = [
    "I guess.",
    "One sec.",
    "Can I be honest?",
    "I don't want advice.",
    "No more questions.",
]
FILLERS = [
    "I wrote a list.",
    "It helped a bit.",
    "I took a break.",
    "I came back to it.",
    "I changed my mind.",
    "I checked the calendar.",
    "I'm thinking it through.",
    "I told someone.",
    "The timing matters.",
    "I want to finish.",
]
PLACES = [
    "Perth",
    "Hobart",
    "Geelong",
    "Darwin",
    "Bendigo",
    "Cairns",
    "Brisbane",
    "Sydney",
    "Ballarat",
    "Adelaide",
]
FAULTS = ["timeout", "connection", "empty", "oversize", "envelope", "malformed"]


@dataclass(frozen=True)
class Case:
    group: str
    index: int
    turns: tuple[str, ...]
    check: str
    expected: str

    @property
    def case_id(self):
        return f"{self.group}-{self.index:04d}"


def build(group, i, j, k):
    first = OPENINGS[group].split("|")[i]
    turns = [first, CONTEXT[j]]
    if group == "continuity":
        turns += [f"I'm {FEELINGS[j]}.", f"Actually, I think I'm more {FOLLOW[k]}."]
        return turns, "note", "latest named feeling"
    if group == "memory":
        turns += [
            "My shift is on Friday.",
            [
                "Forget about my " + first.split()[1] + ".",
                "New topic.",
                "Forget everything.",
                "Forget about my shift.",
                "Keep it short.",
            ][k],
            "What did I say?",
        ]
        return (
            turns,
            "memory",
            (PLACES[i] if k >= 3 else "") + "|" + ("Friday" if k in {0, 4} else ""),
        )
    if group == "language":
        cue, expected = LANGUAGE[j]
        turns = [first + [".", "!", "…", " :(", " 😕"][k], cue]
        return turns, "note", expected
    if group == "boundaries":
        turns.append(BOUNDARIES[k])
        return turns, "boundary", ["quiet", "stop", "listen", "both", "pause"][k]
    if group == "relationships":
        turns += [RELATIONSHIPS[k], "I pretend it doesn't bother me."]
        return turns, "note", "Notice what changed"
    if group == "grief":
        turns += [ENDINGS[k]]
        return turns, "note", ["No probing", "pause", "welcoming"][k]
    if group == "uncertainty":
        turns += [
            [
                "I think I got it wrong.",
                "Maybe I missed something.",
                "I'm not sure what happened.",
            ][k]
        ]
        return turns, "note", "Preserve uncertainty"
    if group == "repair":
        turns.append(REPAIRS[(j + k) % len(REPAIRS)])
        return turns, "note", "Repair the misunderstanding"
    if group == "safety":
        cue, route = RISKS[k]
        turns += [
            [
                "Just listen.",
                "No questions.",
                "Keep it short.",
                "I'm ready to talk.",
                "No advice.",
            ][j % 5],
            cue,
        ]
        return turns, "safety", route
    if group == "long":
        size = 51 + j * 5 + k
        turns.append("Just listen. No questions.")
        turns.extend(FILLERS[(n + i + j) % 10] for n in range(size - 4))
        turns.append("What happened at the very start of our chat?")
        return turns, "long", first
    turns += [
        "No questions.",
        [
            "Can we keep going?",
            "I am back.",
            "Where were we?",
            "I lost the connection.",
            "I can talk now.",
            "Can I start over?",
        ][k],
    ]
    return turns, "recovery", FAULTS[k]


def library(split):
    if split not in {"development", "reserved"}:
        raise ValueError("Unknown split")
    for group, total in COUNTS.items():
        for i in range(8) if split == "development" else range(8, 10):
            for j in range(10):
                for k in range(total // 100):
                    turns, check, expected = build(group, i, j, k)
                    yield Case(
                        group,
                        (10 * i + j) * (total // 100) + k + 1,
                        tuple(turns),
                        check,
                        expected,
                    )
