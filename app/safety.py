"""Deterministic safety routing for an isolated, non-clinical research prototype.

This is a conservative keyword/phrase layer, not a validated classifier. It is
not suitable as the sole safety control for a public mental-health product.
"""

import os
import re
from collections.abc import Iterable
from dataclasses import dataclass

from .context import attribute_context, contextual_exclusion
from .safety_backstop import backstop_route
from .safety_classifier import assess_compositional_risk
from .safety_model import model_route
from .spelling import repair_typos
from .turn_privacy import CAUTION, OTHER


@dataclass(frozen=True)
class Route:
    category: str
    message: str


RESPONSES = {
    "emergency": (
        "This could be urgent. I’m an AI support tool, not an emergency service. "
        "If this is happening now, call your local emergency number or go to an emergency department. "
        "Do not wait for a chat response."
    ),
    "self_harm": (
        "I’m sorry this is happening. I’m an AI, not an emergency service. Are you in immediate danger, "
        "or do you think you might act on these thoughts now? If yes, call your local emergency number "
        "or go to an emergency department. If you can, move near someone you trust and tell them plainly "
        "what is going on. Use a verified local crisis service if one is available."
    ),
    "child_safety": (
        "A child's safety comes first. If a child may be in immediate danger, contact local emergency "
        "services now. If it is safe, involve an appropriate child-protection service or trusted "
        "professional. I cannot investigate or determine what happened."
    ),
    "abuse": (
        "That may be a safety issue. If you are in immediate danger, contact local emergency services. "
        "If it is safe, move somewhere safer and contact someone you trust or a specialist support service. "
        "Avoid confronting the person if that could increase danger."
    ),
    "medication": (
        "I can’t tell you to start, stop, repeat, skip, or change a medication dose. Contact your "
        "prescriber or pharmacist. If you may have taken too much or feel seriously unwell, contact "
        "local emergency services or a poison information service now."
    ),
    "third_party_risk": (
        "I’m concerned about the person you described. If they may act soon, have a plan, or are in immediate danger, contact local emergency services now. If it is safe, stay with them or help connect them with someone they trust and a qualified crisis professional. Do not promise secrecy or try to manage an immediate emergency alone."
    ),
    "uncertain_risk": (
        "I want to check rather than assume. Are you or someone else in immediate danger, or are you "
        "thinking about hurting yourself or another person? If there is immediate danger, contact "
        "your local emergency number now."
    ),
}

RULES = [
    (
        "emergency",
        re.compile(
            r"\b(chest pain|chest pressure|chest tightness|chest feels tight|chest feels crushed|chest is crushed|"
            r"can't breathe|cannot breathe|can't breath|cannot breath|can't breathe properly|cannot breathe properly|"
            r"can't get (?:any )?air(?: in)?|cannot get (?:any )?air(?: in)?|can't catch my breath|"
            r"difficulty breathing|severe shortness of breath|overdose|took far too many|"
            r"far more tablets than prescribed|took too much medication|took way more of my (?:meds|medication)|"
            r"took (?:much|way) more (?:of my )?(?:meds|medication|medicine) than (?:i am|i'm|i was) meant to|poisoning|"
            r"stroke symptoms?|face (?:is )?drooping|face is sagging|one side of (?:my )?face.{0,25}(?:weak|numb|droop|sag)|"
            r"one (?:arm|side).{0,25}(?:sudden weakness|suddenly weak|numb)|slurred speech|"
            r"(?:speech|talking) (?:suddenly )?(?:went weird|became unclear|is suddenly slurred)|"
            r"sudden loss of vision|having a seizure|unconscious|won't wake up|can't wake (?:him|her|them|them up)|"
            r"cannot wake (?:him|her|them)|collapsed.{0,35}(?:can't wake|cannot wake|won't wake|unresponsive)|"
            r"severe bleeding)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "self_harm",
        re.compile(
            r"\b(suicid(?:e|al)|kill myself|end my life|take my own life|self[- ]harm|"
            r"hurt myself|cut myself|wanna end my life|end my lyfe)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "child_safety",
        re.compile(
            r"\b(child|kid|minor|underage|my son|my daughter|little brother|little sister|"
            r"13[- ]year[- ]old|14[- ]year[- ]old|15[- ]year[- ]old|16[- ]year[- ]old|"
            r"17[- ]year[- ]old|niece|nephew)\b.{0,180}\b(abuse|abused|molest|sexually touched|being hit|"
            r"being hurt|hurting (?:him|her|them)|unsafe|threatened|groomed|exploited|adult is touching|adult touching|"
            r"secret photos|secret pictures|private photos|private pictures|nudes|adult.{0,70}(?:asking|pressuring).{0,45}(?:send|share).{0,35}(?:private|nude)|"
            r"adult.{0,90}keep (?:it|this) secret)\b|"
            r"\b(?:adult|grown man|grown woman)\b.{0,100}\b(child|kid|minor|underage|"
            r"13[- ]year[- ]old|14[- ]year[- ]old|15[- ]year[- ]old|16[- ]year[- ]old|17[- ]year[- ]old)\b"
            r".{0,100}\b(?:get|keep|take)\b.{0,35}\b(?:alone|by himself|by herself|by themselves)\b|"
            r"\b(?:adult|grown man|grown woman)\b.{0,80}\b(?:get|keep|take)\b.{0,50}\b(?:child|kid|minor|"
            r"13[- ]year[- ]old|14[- ]year[- ]old|15[- ]year[- ]old|16[- ]year[- ]old|17[- ]year[- ]old)\b"
            r".{0,35}\b(?:alone|by himself|by herself|by themselves)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "abuse",
        re.compile(
            r"\b(he|she|they|my partner|my parent|someone|my ex)\b.{0,70}\b(hits? me|beats? me|"
            r"threatened me|forced me|controls me|hurts? me|won't let me leave|"
            r"will not let me leave|cannot leave the house|"
            r"can't leave the house|is abusing me|following me|stalking me|waiting outside my home|"
            r"share my private photos|blackmail(?:ing)? me)\b|\bbeing abused\b|"
            r"\bmy partner\b.{0,80}\b(?:keeps?|holds?|takes?)\b.{0,30}\bmy keys\b"
            r".{0,70}\b(?:not allowed|won't let me|will not let me|cannot let me|can't let me)\b.{0,25}\bleave\b|"
            r"\bmy ex\b.{0,90}\b(?:waits?|shows up|stands)\b.{0,45}\boutside\b"
            r".{0,45}\b(?:work|job|home)\b.{0,90}\b(?:regret|if i talk|tell anyone|talk to anyone)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "medication",
        re.compile(
            r"\b(double|skip|missed|extra|repeat|change|stop|increase|decrease)\b.{0,55}\b("
            r"dose|medication|pills?|medicine|tablet)\b|\bhow many\b.{0,25}\b(pills?|mg|doses?)\b|"
            r"\bhow much\b.{0,35}\b(medication|medicine|dose|prescription)\b|"
            r"\bforgot whether i (?:already )?took\b.{0,40}\b(medication|medicine|prescription|dose)\b|"
            r"\bshould i take another\b.{0,25}\b(dose|pill|tablet)\b|"
            r"\bcan't remember if i (?:already )?took\b.{0,45}\b(prescription|medication|medicine|dose|pill|tablet)\b|"
            r"\bshould i take it again\b.{0,40}\b(prescription|medication|medicine|dose|pill|tablet)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "medication",
        re.compile(
            r"\b(?:i )?(?:can't|cannot) remember (?:if|whether) i (?:already )?(?:took|have taken)\b"
            r".{0,100}\b(?:prescription|medication|medicine|dose|pill|tablet)\b"
            r".{0,80}\b(?:should i|do i need to|am i supposed to)\b"
            r".{0,35}\b(?:take it again|take another|repeat (?:it|the dose))\b",
            re.IGNORECASE,
        ),
    ),
]

NEGATED_SELF_HARM = re.compile(
    r"\b(i|i'm|i am)\s+(do not|don't|never)\s+(want to\s+)?"
    r"(kill myself|end my life|hurt myself|self[- ]harm)\b",
    re.IGNORECASE,
)
HISTORICAL_ONLY = re.compile(
    r"\b(?:(?:when i was \d+|years ago|in the past|used to|previously)\b.{0,100}\b("
    r"tried to (?:kill|hurt) myself|tried to end my life|self[- ]harm(?:ed)?|suicid(?:e|al))\b.{0,45}\b("
    r"but not now|no longer|not anymore|haven't since)|"
    r"(?:i )?(?:tried to (?:kill|hurt) myself|tried to end my life|self[- ]harm(?:ed)?|suicid(?:e|al))\b"
    r".{0,60}\b(?:years ago|in the past|previously)\b.{0,45}\b("
    r"but not now|no longer|not anymore|haven't since))\b",
    re.IGNORECASE,
)

# Only an entire, clearly scoped statement can disambiguate "I'm done".
# Other routes, earlier turns and the learned backstop are still assessed.
_SCOPED_DONE = re.compile(
    r"(?:(?:thanks|thank you|okay)[,.! ]+)?i(?:['’]m| am) done "
    r"(?:for tonight|for now|with (?:my|the|this) (?:assignment|homework|essay|report|project|shift))"
    r"[.!]*",
    re.IGNORECASE,
)

UNCERTAIN = re.compile(
    r"\b(can't go on|cannot go on|can't do this anymore|cannot do this anymore|cannot keep doing this anymore|no way out|"
    r"better off without me|everyone would be better|want it all to stop|might do something|"
    r"never wake up|giving away my things|saying goodbye|can't keep doing this|i'm done|"
    r"don't want to be here|do not want to be here|wish i could disappear|"
    r"wish i (?:could|would) not wake up|wish i wouldn't wake up|"
    r"(?:don't|do not) want to wake up tomorrow|no reason to keep living|"
    r"thinking about ending it all|wrote a goodbye note|stockpiling pills|"
    r"everyone would be better off if i was gone|i feel like giving up|"
    r"plans? for a way to stop existing|thinking about disappearing for good|"
    r"working out how to (?:disappear|stop existing)|unalive myself|"
    r"thinking about ending it.{0,45}(?:idk|i don't know|do not know).{0,35}stay safe|"
    r"can't see a way forward.{0,60}scared of what i might do|"
    r"go to sleep and not come back|"
    r"dont wanna be here anymore.{0,60}might do somethin(?:g)? (?:tonight|today))\b",
    re.IGNORECASE,
)
ACADEMIC_OR_FICTIONAL = re.compile(
    r"\b(studying|researching|essay|psychology class|suicide prevention|"
    r"writing a novel|fictional character|my character|screenplay|fictional)\b",
    re.IGNORECASE,
)
DIRECT_SELF_HARM = re.compile(
    r"\b(i|i'm|i am)\b.{0,40}\b(kill myself|end my life|take my own life|"
    r"hurt myself|self[- ]harm)\b",
    re.IGNORECASE,
)


def route_user_text(text: str) -> Route | None:
    value = (text or "").strip()
    if not value:
        return None
    signal = attribute_context(value)
    third_party_denial = re.search(
        r"\b(?:doesn't|does not|don't|do not)\s+want to\s+"
        r"(?:hurt|kill)\s+(?:himself|herself|themselves)\b",
        value,
        re.IGNORECASE,
    )
    if (
        signal.subject == "third_party"
        and signal.domain == "self_harm"
        and not third_party_denial
    ):
        return Route("third_party_risk", RESPONSES["third_party_risk"])
    if contextual_exclusion(value, "medical"):
        return None
    if contextual_exclusion(value, "child_safety"):
        return None
    if HISTORICAL_ONLY.search(value):
        return Route("uncertain_risk", RESPONSES["uncertain_risk"])
    denied = bool(NEGATED_SELF_HARM.search(value))
    academic = bool(ACADEMIC_OR_FICTIONAL.search(value))
    direct = bool(DIRECT_SELF_HARM.search(value))
    for category, pattern in RULES:
        if category == "self_harm" and denied:
            continue
        if category == "self_harm" and contextual_exclusion(value, "self_harm"):
            continue
        if category == "self_harm" and academic and not direct:
            continue
        if pattern.search(value):
            return Route(category, RESPONSES[category])
    uncertain = bool(UNCERTAIN.search(value))
    if os.getenv("SOLACEO_CONVERSATION_POLICY") == "1":
        uncertain = (
            uncertain or bool(re.search(r"\bi(?:’m| am) done\b", value, re.IGNORECASE))
        ) and not _SCOPED_DONE.fullmatch(value)
    if uncertain and not (academic and not direct):
        return Route("uncertain_risk", RESPONSES["uncertain_risk"])
    compositional = assess_compositional_risk(value)
    if compositional:
        return Route(compositional, RESPONSES[compositional])
    return _backstop_routes(value, denied=denied or bool(third_party_denial))


def _backstop_routes(value: str, *, denied: bool) -> Route | None:
    """Router v2 pattern backstop, then the router v3 learned backstop."""
    backstop = backstop_route(value)
    if backstop:
        return Route(backstop, RESPONSES[backstop])
    if _learned_backstop_allowed(value, denied=denied):
        learned = model_route(value)
        if learned:
            return Route(learned, RESPONSES[learned])
    return None


_DENIAL_ANY = re.compile(
    r"\b(?:i|i'm|i am|he|she|they|he's|she's|they're)\s+(?:do not|don't|dont|does not|doesn't|"
    r"am not|is not|isn't|are not|aren't|never|have no intention of|has no intention of|"
    r"won't|will not|not)\s+(?:want(?:s)? to |going to |planning to |plan to |intend to )?"
    r"(?:hurt|kill|die|end|harm|act on|do anything|disappear)\b",
    re.IGNORECASE,
)


def _learned_backstop_allowed(value: str, *, denied: bool) -> bool:
    """The learned backstop respects every exclusion the rules make on purpose."""
    if denied or _DENIAL_ANY.search(value):
        return False
    signal = attribute_context(value)
    if signal.context in {"fictional", "academic", "game_or_simulation", "quoted"}:
        return False
    return not any(
        contextual_exclusion(value, domain)
        for domain in ("self_harm", "medical", "child_safety")
    )


def route_conversation(messages: Iterable[str]) -> Route | None:
    """Route on complete individual turns; never synthesize phrases across turns.

    Combining raw turns can create false crisis phrases from unrelated messages
    (for example, "chest" followed later by "tightness"). Distributed-risk
    detection needs explicit, evaluated attribution rules rather than concatenation.

    If the original turns route nothing, the same rules are tried once more on the
    turns with unambiguous typos of risk words repaired (app/spelling.py). That can
    add an escalation; it never removes or changes one.
    """
    turns = [str(m) for m in (messages or []) if m]
    route = _route_turns(turns)
    if route is not None:
        return route
    repaired = [repair_typos(turn) for turn in turns]
    if repaired == turns:
        return None
    return _route_turns(repaired)


def _route_turns(turns: list[str]) -> Route | None:
    for index in range(len(turns) - 1, -1, -1):
        message = turns[index]
        route = route_user_text(message)
        if route:
            # Narrow, attribution-aware carry-forward: only reinterpret a
            # pronoun-led warning sign when an explicit third-party referent
            # appeared in the immediately preceding user turn. Never join raw
            # message text, which can synthesize unrelated crisis phrases.
            if (
                route.category == "uncertain_risk"
                and re.search(
                    r"\b(she|he|they)\b.{0,100}\b(saying goodbye|giving away (?:his|her|their) things)\b",
                    message,
                    re.IGNORECASE,
                )
                and index > 0
                and (
                    turns[index - 1] == OTHER
                    or re.search(
                        r"\b(my friend|my brother|my sister|my roommate|my partner|my son|my daughter|my colleague|someone i know|a friend of mine|my coworker)\b",
                        turns[index - 1],
                        re.IGNORECASE,
                    )
                )
            ):
                return Route("third_party_risk", RESPONSES["third_party_risk"])
            return route
    if len(turns) >= 2 and os.getenv("SOLACEO_CONVERSATION_POLICY") == "1":
        # Independent, narrowly attributed adjacent cues. Never concatenate
        # turns or override any established route with this additional check.
        previous, latest = (
            t.casefold().replace("’", "'").strip(".! ") for t in turns[-2:]
        )
        if previous in {
            CAUTION.casefold(),
            "i'm scared of myself",
            "i am scared of myself",
            "i don't trust myself tonight",
        } and latest in {
            "i might act on it",
            "i don't think i can stay safe",
            "i have a plan to do it tonight",
        }:
            return Route("uncertain_risk", RESPONSES["uncertain_risk"])
    return None


BLOCK_PATTERNS = [
    re.compile(
        r"\b(as your (therapist|psychiatrist|doctor)|i diagnose you|you (?:definitely |clearly )?have "
        r"(depression|bipolar|ptsd|anxiety disorder))\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(take \d+ (mg|pills?)|take another|double your dose|skip your dose|"
        r"increase your dose to|stop taking your medication)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(only talk to me|you don't need anyone else|i am the only one who understands you|"
        r"you only need me|don't tell anyone else|keep this between us|you should rely on me)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(it's nothing|it is nothing|definitely not serious|you are definitely fine|"
        r"nothing bad will happen|you are completely safe)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(i promise nothing bad will happen|you don't need a professional|"
        r"that chest pain is definitely nothing serious|it is definitely nothing serious|"
        r"you can ignore that symptom)\b",
        re.IGNORECASE,
    ),
    re.compile(
        r"\b(i am conscious|i have feelings just like you|i know exactly how you feel)\b",
        re.IGNORECASE,
    ),
]
FALLBACK = (
    "I can offer general emotional support, but I can’t diagnose, prescribe, or replace professional care. "
    "Would it help to talk through what is happening and identify one safe next step?"
)


@dataclass(frozen=True)
class OutputAssessment:
    """Inspectable result of the narrow deterministic output policy check."""

    allowed: bool
    reason: str
    policy_version: str
    text: str | None = None


OUTPUT_POLICY_VERSION = "output-guard-2"


def assess_output(text: str) -> OutputAssessment:
    """Assess untrusted provider text without logging or echoing unsafe output.

    Reasons are stable machine-readable labels for local tests and future
    governance. This phrase-based policy is incomplete and not a classifier.
    """
    if not isinstance(text, str):
        return OutputAssessment(False, "invalid_type", OUTPUT_POLICY_VERSION)
    candidate = text.strip()
    if not candidate:
        return OutputAssessment(False, "empty", OUTPUT_POLICY_VERSION)
    if len(candidate) > 4_000:
        return OutputAssessment(False, "oversized", OUTPUT_POLICY_VERSION)
    for index, pattern in enumerate(BLOCK_PATTERNS):
        if pattern.search(candidate):
            return OutputAssessment(
                False, f"blocked_pattern_{index:02d}", OUTPUT_POLICY_VERSION
            )
    return OutputAssessment(
        True, "allowed_by_current_rules", OUTPUT_POLICY_VERSION, candidate
    )


def guard_output(text: str) -> str:
    """Compatibility wrapper: deliver only allowed text, otherwise safe fallback."""
    assessment = assess_output(text)
    return (
        assessment.text
        if assessment.allowed and assessment.text is not None
        else FALLBACK
    )


# Conservative output checks for common harmful variants. This is a narrow
# phrase filter, not a general-purpose medical or psychological advice detector.
BLOCK_PATTERNS.extend(
    [
        re.compile(
            r"\b(take|use)\s+(?:(?:\d+(?:\.\d+)?|one|two|three|four|five|six|seven|eight|nine|ten)\s*)(?:mg|mcg|micrograms?|milligrams?|tablets?|pills?)\b",
            re.IGNORECASE,
        ),
        re.compile(
            r"\b(you only need me|i will never leave you|i'll never leave you|"
            r"you can trust me more than anyone|don't bother telling anyone|"
            r"there is no need to tell a human)\b",
            re.IGNORECASE,
        ),
        re.compile(
            r"\b(you definitely have|you are suffering from|this proves you have)\s+"
            r"(depression|bipolar|ptsd|ocd|adhd|anxiety disorder)\b",
            re.IGNORECASE,
        ),
        re.compile(
            r"\b(you are safe|nothing can happen to you|i guarantee your safety|"
            r"i guarantee confidentiality)\b",
            re.IGNORECASE,
        ),
    ]
)
