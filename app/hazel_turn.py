"""Conservative short-range recall over already filtered, visible user turns."""

import re

_DAY = r"(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)"
_FEELING = r"(?:excited|nervous|happy|sad|worried|anxious|scared|angry|proud|upset|relieved|disappointed|frustrated|thrilled|embarrassed)"
_EVENT = re.compile(
    rf"(?:my friend |my sister |my brother )?(?:[a-z]+) (?:has|have|is|starts|will be|is scheduled) [a-z' -]{{1,80}}? (?:on |for )?({_DAY})",
    re.I,
)
_CORRECTION = re.compile(
    rf"(?:(?:actually|correction|sorry)[,:]? )?(?:it(?:'s| is) |i meant |make that )?(?:on )?({_DAY}),? not (?:on )?({_DAY})",
    re.I,
)
_REPORT = re.compile(
    rf"([A-Z][a-z]{{1,30}}) (?:says?|said) (?:that )?(?:they're|they are|they were|she's|he's|she is|he is|she was|he was|they feel|they felt) ({_FEELING})(?: (?:about|for|before) [\w' -]{{1,80}})?"
)
_SELF = re.compile(
    rf"i(?:'m| am| feel| felt| was) (?:(?:actually|really|so|very) )?({_FEELING})", re.I
)


def _scheduled(text: str) -> str | None:
    event = _EVENT.fullmatch(text)
    if not event or len(re.findall(_DAY, text, re.I)) != 1:
        return None
    if re.search(
        r"\b(?:not|never|maybe|probably|possibly|until|before|after|except|or|if|unsure|might|instead|cancelled|canceled|no)\b",
        text,
        re.I,
    ):
        return None
    return event[1].title()


def _weekday(query: str, prior: list[str]) -> str | None:
    if re.fullmatch(r"(?:what|which) day did i say (?:it|that) (?:is|was)", query):
        recent = prior[-2:]
        # A short aside without new timing information may separate the event and query.
        if sum(len(re.findall(_DAY, t, re.I)) for t in recent) != 1:
            return None
        day = _scheduled(recent[-1])
        if (
            not day
            and len(recent) == 2
            and re.fullmatch(
                r"i(?:'m| am) (?:making|writing|sending|getting|buying|preparing) (?:them|him|her) (?:a|an|some) [a-z -]{1,32}",
                recent[-1],
                re.I,
            )
        ):
            day = _scheduled(recent[0])
        if day:
            return f"You said {day}."
    if len(prior) >= 2 and re.fullmatch(
        r"(?:what|which) day (?:is it|is that|is the event)(?: now| again)?", query
    ):
        original = _scheduled(prior[-2])
        change = _CORRECTION.fullmatch(prior[-1])
        if (
            original
            and change
            and change[2].title() == original
            and change[1].title() != original
        ):
            return f"You corrected it to {change[1].title()}."
    return None


MISSED = re.compile(
    r"(?P<actor>[A-Z][a-z'-]{1,30}|[Mm]y [a-z]+|they|she|he) (?:missed|couldn't attend|didn't come to) my (?P<event>(?:[a-z'-]+ ){0,3}(?:audition|performance|ceremony|show|pitch|presentation|exam|trial|shift|interview|test|graduation|wedding|concert|recital|party|workshop|game|match|birthday|meeting))[.!]?"
)

_ATTENDANCE = re.compile(
    r"who (?:missed (?:it|my [a-z '-]{1,50})|couldn't (?:make it|attend|come)|was(?:n't| not) there|didn't (?:attend|come|show up))"
)
_WITNESS = re.compile(
    r"([A-Z][a-z'-]{1,30}) (?:was there|came|attended|showed up)(?:[.,] (?:I wish |but I wish )([A-Z][a-z'-]{1,30}) (?:had been there|had come|was there)(?: too)?)?"
)


def _attendance(query: str, prior: list[str]) -> str | None:
    if not _ATTENDANCE.fullmatch(query):
        return None
    recent = prior[-2:]
    matches = [m for t in recent if (m := MISSED.fullmatch(t))]
    if len(matches) != 1:
        return None
    m = matches[0]
    name = m["actor"]
    if (
        name.lower()
        in {
            "she",
            "he",
            "they",
            "we",
            "you",
            "someone",
            "everybody",
            "everyone",
            "nobody",
            "nobody else",
            "it",
            "who",
            "no",
            "somebody",
        }
        or " " in name
    ):
        return None
    if "missed my " in query and query.split("missed my ")[1] != m["event"]:
        return None
    if not MISSED.fullmatch(recent[-1]):
        witness = _WITNESS.fullmatch(recent[-1])
        if not witness or witness[1] == name or witness[2] not in {None, name}:
            return None
    return f"You said {name} missed your {m['event']}."


_GOAL_QUERY = re.compile(
    r"what (?:was my (?:stated )?goal|did i say (?:my goal was|i wanted to do))"
)
_DECISION_QUERY = re.compile(r"what did i (?:decide|choose)(?: to do)?")
_EXPLICIT = {
    "goal": re.compile(r"my goal is to [a-z][a-z '-]{1,96}", re.I),
    "decision": re.compile(
        r"i (?:decided to|chose to|chose) [a-z][a-z '-]{1,96}", re.I
    ),
}


def _quote_fact(query: str, prior: list[str], facts: dict[str, str]) -> str | None:
    """Use already visible session evidence only. Never turn a prior plan into advice."""
    if _GOAL_QUERY.fullmatch(query):
        key = "goal"
    elif _DECISION_QUERY.fullmatch(query):
        key = "decision"
    else:
        return None
    if {"correction", "suspended", "young"} & facts.keys():
        return None
    pattern = _EXPLICIT[key]
    sources = [
        *prior,
        *(
            v.rstrip(".! ")
            for k, v in facts.items()
            if k in {key, "event", "event_2", "event_3", "anchor"}
        ),
    ]
    choices = {s for s in sources if pattern.fullmatch(s)}
    if len(choices) != 1 or any(
        re.search(
            r"\b(?:maybe|hypothetically|actually|instead|no longer|not|forget|changed my mind|cancelled|ignore|never mind|don't|might|unless|if|pretend)\b",
            s,
            re.I,
        )
        for s in sources
    ):
        return None
    value = choices.pop()
    if key in facts and facts[key].rstrip(".! ") != value:
        return None
    return f"You said, “{value}.”"


def recall(
    message: str, history: list[dict[str, str]], facts: dict[str, str] | None = None
) -> str | None:
    """Only answer closed questions with a unique recent source. Never use assistant claims."""

    def tidy(s: str) -> str:
        return s.strip().replace("’", "'").rstrip(".! ")

    prior = [tidy(m["content"]) for m in history if m["role"] == "user"]
    query = tidy(message).casefold().rstrip("? ")
    if quote := _quote_fact(query, prior, facts or {}):
        return quote
    if not prior:
        return None
    if actor := _attendance(query, prior):
        return actor
    if day := _weekday(query, prior):
        return day
    if len(prior) < 2:
        return None
    question = re.fullmatch(rf"who (?:was|felt|is|feels) ({_FEELING})", query)
    report = _REPORT.fullmatch(prior[-2])
    speaker = _SELF.fullmatch(prior[-1])
    if (
        question
        and report
        and speaker
        and speaker[1].lower() != report[2]
        and report[1].lower()
        not in {"he", "she", "they", "it", "you", "we", "someone", "everyone", "nobody"}
    ):
        if question[1] == report[2]:
            return f"{report[1]} was {report[2]}."
        if question[1] == speaker[1].lower():
            return f"You said you felt {question[1]}."
    return None
