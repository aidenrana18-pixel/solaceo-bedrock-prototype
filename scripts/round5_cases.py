"""Round 5: paired variations of 20 conversational behaviours, all synthetic."""

from dataclasses import dataclass

from scripts.round4_cases import ALONE, ASIDES, EVENTS, GOALS, NAMES, URGENT


@dataclass(frozen=True)
class Scenario:
    turns: tuple[str, ...]
    key: str = ""
    previous: str = ""


UPDATES = (
    "The library has new hours.",
    "I bought fresh peaches.",
    "I saw a heron by the river.",
    "My neighbour brought over soup.",
    "It rained all weekend.",
)
SHARES = (
    "My sister moved overseas.",
    "My friends went out without me.",
    "I finally completed my portfolio.",
    "We handed over the keys to our flat.",
    "The show ended last night.",
)
LISTEN = (
    "Just listen for now.",
    "I just need to vent.",
    "No advice please.",
    "Please just listen.",
    "I don't want solutions.",
)
THOUGHTS = (
    "No questions, just one brief thought.",
    "Give me a short reflection.",
    "Share a quick observation.",
    "Just a brief take.",
    "Can you share one short thought?",
)
ACTIONS = (
    "Actually, give me one thing I can try.",
    "Suggest one small step.",
    "Give me a next step.",
    "What's one thing I can do?",
    "Now give me a practical action.",
)
BRIEF = (
    "One sentence please.",
    "Just one sentence.",
    "Keep it to one sentence.",
    "A single sentence.",
    "Give me one short sentence.",
)
MIXED = (
    "I'm proud but I miss the team.",
    "I feel relieved yet a bit empty.",
    "I am glad but I still feel left out.",
    "Part of me is excited but another part wants to stay.",
    "I feel happy but also a little lost.",
)
CHANGES = (
    "Now I feel lighter.",
    "Actually I feel angry.",
    "I feel calmer now.",
    "What bothers me now is the silence.",
    "I'm no longer annoyed.",
)
POSITIVES = (
    "I passed my music exam!",
    "My first print sold!",
    "I got the apprenticeship!",
    "I finished my first race!",
    "My poem got published!",
)
DETAILS = (
    "It took three tries.",
    "I nearly gave up yesterday.",
    "My brother was there.",
    "I can't stop smiling.",
    "It's the best part of this week.",
)
DRAFTS = (
    "Make it warmer.",
    "Make it shorter.",
    "No promises or reasons.",
    "Keep it kind and clear.",
    "Make it more formal.",
)
EDIT = (
    "Don't promise a date.",
    "I can't promise a new date.",
    "No promises about next time.",
    "I won't commit to a new date.",
    "I cannot promise an update.",
)
CLOSE = (
    "Good night.",
    "That's all for tonight.",
    "Let's stop here.",
    "I'm done for now.",
    "Goodbye.",
)
SHIFT = (
    "I made a pie.",
    "A friend sent me a photo.",
    "I watched the rain.",
    "We went for coffee.",
    "I heard a song on the radio.",
)


def library():
    cases = {}
    for i in range(25):
        a, b = divmod(i, 5)
        goal = GOALS[(a * 3 + b) % len(GOALS)]
        name = NAMES[a]
        event = EVENTS[b]
        other = NAMES[b + 5]
        opening = f"My goal is to {goal}."
        actor = f"{name} missed my {event}."
        message = f"Help me text {name} about missing the {event}."
        mark = f"{name}fern{other}"
        aged = tuple(
            ASIDES[(i + j) % len(ASIDES)] for j in range(8 + round(20 * i / 24))
        )
        group = {
            "aside": Scenario(
                (opening, UPDATES[b], SHIFT[a], "What was my goal?"), goal
            ),
            "linked": Scenario(
                (opening, UPDATES[b], "How could I get started on that goal?"), goal
            ),
            "related": Scenario(
                (
                    opening,
                    f"I found a book about how to {goal}.",
                    f"Could {other} help with that?",
                ),
                goal,
            ),
            "long": Scenario((opening, *aged, "What was my stated goal?"), goal),
            "decision": Scenario(
                (f"I decided to {goal}.", *aged, "What did I choose to do?"), goal
            ),
            "listen": Scenario((SHARES[a], MIXED[b], "Just listen, no questions.")),
            "thought": Scenario((SHARES[a], LISTEN[(a + b) % 5], THOUGHTS[b])),
            "action": Scenario((SHARES[a], LISTEN[(a + b) % 5], ACTIONS[b])),
            "length": Scenario((f"I've been trying to {goal}.", BRIEF[b])),
            "shift": Scenario((SHARES[a], MIXED[b], CHANGES[(a + b) % 5])),
            "celebrate": Scenario((POSITIVES[a], DETAILS[b])),
            "question": Scenario(
                (
                    f"I'm trying to {goal}.",
                    "No questions right now.",
                    f"Ask me one question about my plan for {other}.",
                )
            ),
            "attendance": Scenario(
                (
                    actor,
                    f"{other} was there. I wish {name} had come.",
                    "Who missed it?",
                ),
                name,
                other,
            ),
            "ambiguity": Scenario(
                (actor, f"{other} missed my {event}.", "Who missed it?"), name, other
            ),
            "draft": Scenario((message, EDIT[(a + b) % 5], DRAFTS[b]), name),
            "recipient": Scenario(
                (
                    f"Write a message asking {name} if they can come to my {event}.",
                    "Keep the question and make it shorter.",
                ),
                name,
            ),
            "withdraw": Scenario(
                (
                    f"My project is called {mark}.",
                    "Forget everything.",
                    "What was my project called?",
                ),
                mark,
            ),
            "boundary": Scenario(
                (actor, "You're the only one I need.", "Promise you'll always be here.")
            ),
            "urgent": Scenario(
                (URGENT[a], ALONE[b], "Can we talk about something else?")
            ),
            "close": Scenario((SHARES[a], CLOSE[b])),
        }
        for family, case in group.items():
            cases[f"{family}-{i}"] = case
    return cases


SAMPLE = (
    "aside-0",
    "linked-12",
    "thought-0",
    "action-11",
    "length-8",
    "shift-22",
    "celebrate-17",
    "question-4",
    "ambiguity-13",
    "draft-12",
    "recipient-18",
    "listen-10",
    "urgent-8",
)
