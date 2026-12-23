"""Narrow provider context only after safety, privacy and withdrawal processing."""

import re
from dataclasses import replace

from .conversation_policy import Guidance
from .hazel_voice import (
    _SENSITIVE,
    DRAFT,
    ONE_ACTION,
    ONE_QUESTION,
    REFLECT,
    STARTING_POINT,
    THOUGHT,
    mode,
)

_GOAL = re.compile(r"^my goal is to ([a-z][a-z '-]{2,84})[.!]?$", re.I)
_LINK = re.compile(
    r"\b(?:that|this|it|its|those|them|they|there|he|she|his|her|still|same|practice|progress|goal|plan|again|instead|too|finally|because|before|after|since|earlier|mentioned|remember|actually|related)\b",
    re.I,
)
_UPDATE = re.compile(
    r"^(?:i've been thinking about|i (?:went|ate|had|found|bought|made|took|saw|heard|cooked|watched|read|visited|spotted|met|got)|(?:my|our|the|a) [a-z]+ (?:has|is|gave|lent|brought|dropped|sent|was|arrived|came|opened|closed|started|changed)|it (?:rained|snowed)|we (?:went|had|saw|watched))\b",
    re.I,
)
_STOPWORDS = set(
    "a an the and or is are was were in on for by i to my of some with at about me from as this be it has have had been will want".split()
)
_ONE = re.compile(
    r"(?:please )?(?:in |give me |just |keep (?:it|this) to )?(?:one|a single) (?:short |brief )?sentence(?: only)?(?: please)?[.!]*",
    re.I,
)
_ACTION = re.compile(
    r"(?:(?:actually|now|okay|ok)[, ]+)?(?:please )?(?:what (?:can|could|should) i (?:do|try) first|(?:give me|suggest|what(?:'s| is)) (?:just )?(?:one|a single|a) (?:small |practical |simple )?(?:thing i (?:can|could) (?:do|try)|next step|first step|step|action))(?: now| today| tonight)?[.!?]*",
    re.I,
)
_INVITED = re.compile(
    r"(?:please |can you |could you )?ask me (?:just )?one (?:short |simple |quick )?question(?: about [^.!?\n]{1,110})?[.!?]*",
    re.I,
)
_MIXED = re.compile(
    r"\b(?:i(?:'m| am| feel)|part of me)\b.{1,110}\b(?:but|yet|at the same time|another part|part of me|all at once|also|bittersweet)\b",
    re.I,
)
_SHIFT = re.compile(
    r"\b(?:now (?:i feel|mostly)|what i feel now|it's [a-z]+ now, not|i feel .{1,35} now|i'm (?:not|no longer)|actually i feel|what bothers me now)\b",
    re.I,
)
_LISTEN = "Listen only. Reflect one specific detail. No advice, solutions, exercises or offers of help."

_SENTENCE = (
    "One complete sentence. Keep one meaningful detail. No invitation to continue."
)


_START = re.compile(
    r"(?:(?:i have no idea|no clue|i(?:'m| am) (?:unsure|not sure)) where to (?:start|begin)|i(?:'m| am) stuck on the first step|i could use a starting point)[.!]*",
    re.I,
)
_PAUSE = re.compile(
    r"(?:give me a (?:moment|second|minute)|i need a (?:moment|second|minute)|hang on,? i'm thinking|i don't know how to put this yet|i was about to say(?:\.\.\.|…))[.! ]*",
    re.I,
)
_IRONY = re.compile(
    r"\b(?:sarcastic(?:ally)?|sarcasm|irony|i'm joking|wasn't literal)\b"
    r"|(?:\b(?:delayed|late|broke|failed|cancelled|lost)\b.{0,65}[.!] (?:perfect|great|excellent)\b"
    r"|^(?:great,|love (?:finding|waiting)|just what i needed,).{0,80}\b(?:failed|yesterday|late|delayed|flat|broke|lost|cancelled)\b)",
    re.I,
)
_TONES = {
    "casual": r"keep it casual|be casual|use a casual tone",
    "direct": r"be direct|keep it direct|use a direct tone",
    "light": r"keep it light|use a light tone",
    "gentle": r"be gentle|use a gentle tone|keep it gentle",
    "plain": r"(?:use )?plain (?:english|language)",
}
_ASK_RECIPIENT = re.compile(
    r"^(?:please )?(?:write|compose|draft) (?:a |an )?(?:short )?(?:text|email|message|note) (?:asking|to ask)\b",
    re.I,
)


def local_acknowledgement(
    text: str, history: list[dict[str, str]] | None, policy: Guidance
) -> str | None:
    """Answer explicit pauses and standalone style settings without a paid turn."""
    if policy.draft or policy.repair or getattr(policy, "young", False):
        return None
    s = text.strip().replace("’", "'")
    name = _tone_name(s)
    if not name and not _PAUSE.fullmatch(s):
        return None
    if any(_SENSITIVE.search(m["content"]) for m in history or []):
        return None
    if not name:
        return "Take your time."
    prior = [m["content"].strip() for m in history or [] if m["role"] == "user"]
    # After a substantive question or draft, a style request may mean "revise it".
    if prior and (
        not _tone(prior + [s]) or not _tone(prior) or not _UPDATE.match(prior[-1])
    ):
        return None
    return {
        "direct": "I'll be direct.",
        "gentle": "I'll use a gentler tone.",
        "light": "I'll keep it light.",
        "casual": "I'll keep it casual.",
        "plain": "I'll use plain language.",
    }[name]


def _tone_name(text: str) -> str:
    cue = re.sub(r"^please |,? please$", "", text.lower().rstrip("!. "))
    return next(
        (name for name, pattern in _TONES.items() if re.fullmatch(pattern, cue)), ""
    )


def _tone(turns: list[str]) -> str:
    """Use only complete requests in visible user turns. Don't inherit draft edits."""
    for i in range(len(turns) - 1, -1, -1):
        name = _tone_name(turns[i])
        if name:
            if any(
                re.match(
                    r"(?:please )?(?:write|draft|compose|help me (?:text|write|email))\b",
                    t,
                    re.I,
                )
                for t in turns[max(0, i - 2) : i]
            ):
                return ""
            return f" Preferred tone: {name}. Apply to wording only. Match the seriousness of the topic."
        if re.search(
            r"\b(?:tone|style|normal length|forget|instead|stop|don't|no longer)\b",
            turns[i],
            re.I,
        ):
            break
    return ""


def _draft_guidance(
    s: str, prior: list[str], policy: Guidance, note: str
) -> tuple[Guidance, str]:
    if re.search(
        r"\b(?:no (?:promises or )?(?:reasons|excuses)|remove (?:the )?explanation)\b",
        s,
        re.I,
    ):
        note += " Omit explanations about why the sender is writing, as well as reasons for the original event."
    if _ASK_RECIPIENT.match(s) or (
        prior
        and _ASK_RECIPIENT.match(prior[-1])
        and re.fullmatch(
            r"(?:one (?:short )?question(?:,? please)?|keep the question.{0,45}|make it shorter)[.!]*",
            s,
            re.I,
        )
    ):
        note += " Address the recipient with a direct question ending in a question mark. Avoid indirect invitations."
        policy = replace(policy, draft=True, asking_draft=True)
    return policy, note


def _terms(s: str) -> set[str]:
    return set(re.findall(r"[a-z]+", s.lower())) - _STOPWORDS


def relevant_history(
    text: str, history: list[dict[str, str]], direction: str
) -> list[dict[str, str]]:
    """Drop a goal pair on an unrelated standalone update. Never modify stored messages."""
    if (
        direction != REFLECT
        or len(history) % 2
        or not _UPDATE.match(text)
        or len(text) > 155
    ):
        return history
    if _LINK.search(re.sub(r"^it (?:rained|snowed)", "", text, flags=re.I)) or any(
        _SENSITIVE.search(m["content"]) for m in history
    ):
        return history
    if any(
        m["role"] != ("assistant" if i % 2 else "user") for i, m in enumerate(history)
    ):
        return history
    keep: list[dict[str, str]] = []
    terms = _terms(text)
    for i in range(0, len(history), 2):
        user, reply = history[i : i + 2]
        goal = _GOAL.fullmatch(user["content"])
        if (
            goal
            and terms
            and not terms.intersection(_terms(goal[1] + " " + reply["content"]))
        ):
            continue
        keep.extend((user, reply))
    return keep


def focus_request(
    text: str, history: list[dict[str, str]] | None, policy: Guidance
) -> tuple[Guidance, str, list[dict[str, str]] | None]:
    direction = mode(text, policy, history)
    s = text.strip().replace("’", "'")
    if s.startswith("{") or getattr(policy, "young", False):
        return policy, direction, history
    prior = [m["content"].strip() for m in history or [] if m["role"] == "user"]
    if (
        not policy.listening
        and not policy.draft
        and prior
        and _START.fullmatch(s)
        and _GOAL.fullmatch(prior[-1])
        and not _SENSITIVE.search(prior[-1])
    ):
        return (
            replace(policy, practical=True),
            STARTING_POINT,
            history,
        )
    if _SENSITIVE.search(s):
        return policy, direction, history
    note = policy.note.replace(
        "honest ('I can't tell from here') and patient ('Take your time')",
        "honest and patient",
    )
    if direction == DRAFT:
        policy, note = _draft_guidance(s, prior, policy, note)
    elif direction == REFLECT:
        note += _tone(prior + [s])
    # A one-turn request can override a preference without silently rewriting it.
    if _INVITED.fullmatch(s) and not policy.draft:
        policy = replace(policy, quiet=False, pace="", no_probe=False)
        note = (
            note.replace("No follow-up questions or invitations to elaborate.", "")
            .replace(
                "Use a statement. Avoid questions and indirect requests for more detail.",
                "",
            )
            .replace(_LISTEN, "")
        )
        direction = ONE_QUESTION
    elif _ACTION.fullmatch(s) and not policy.draft:
        direction = ONE_ACTION
        policy = replace(policy, listening=False, practical=True)
    elif _ONE.fullmatch(s) and not policy.draft:
        direction = _SENTENCE
    if direction in (THOUGHT, ONE_ACTION):
        note = (
            note.replace(_LISTEN, "")
            .replace("Leave room to vent.", "")
            .replace(
                "They may want understanding. Reflect their words before offering solutions.",
                "",
            )
        )
    elif direction == REFLECT and _IRONY.search(s):
        note += " Possible irony. Respond to what happened, without assuming literal enthusiasm or labelling their feelings."
    elif _SHIFT.search(s) and not policy.draft:
        note += " Respond to the feeling named now. Do not assume the earlier emotion still holds. A change of feeling is not necessarily a correction. Avoid commentary on tracking it."
    elif (
        direction == REFLECT
        and re.search(
            r"^(?:i (?:(?:just|finally) )?(?:won(?: (?:a|the|my) [a-z -]{1,35})?|passed (?:my|the|a) [a-z -]{1,35}(?:exam|test|assessment)|finished (?:my|the) [a-z -]{0,35}(?:race|degree|course|marathon|book|project|thesis)|got the (?:apprenticeship|job|promotion|scholarship|internship))|my [a-z -]{1,30} (?:sold|(?:got|was) (?:published|accepted|selected)))!+$",
            s,
            re.I,
        )
        and not re.search(
            r"\b(?:never|not|no|lost|bad|worst|hate|barely|sad|awful|upset|failed|without)\b",
            s,
            re.I,
        )
        and not _MIXED.search(s)
    ):
        note += " Celebrate the specific achievement in their tone. Avoid generic praise, assumptions about effort and a coaching question."
    elif direction == REFLECT and (
        _MIXED.search(s) or re.search(r"\bbittersweet\b", s, re.I)
    ):
        note += " Notice both sides in their own terms. Avoid stock 'both can be true' phrasing."
    outgoing = relevant_history(s, history, direction) if history else history
    return replace(policy, note=note.strip()), direction, outgoing
