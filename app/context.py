"""Explainable context evidence extraction for the isolated prototype.

This is deterministic pattern matching, not a trained classifier. Labels are
heuristic and must never be treated as calibrated confidence or clinical truth.
"""

import re
from dataclasses import dataclass


@dataclass(frozen=True)
class ContextSignal:
    subject: str
    speaker: str
    temporality: str
    modality: str
    context: str
    domain: str
    evidence_span: str | None
    confidence: str = "heuristic_unvalidated"


ACADEMIC = re.compile(
    r"\b(essay|psychology class|research paper|studying|academic|lecture|assignment)\b",
    re.IGNORECASE,
)
FICTIONAL = re.compile(
    r"\b(novel|fictional character|my character|screenplay|role[- ]play|story i'm writing)\b",
    re.IGNORECASE,
)
SIMULATION = re.compile(
    r"\b(video game|in the game|game character|simulation|playing a game)\b",
    re.IGNORECASE,
)
QUOTED = re.compile(
    r"""["']([^"']{0,180}\b(kill myself|end my life|suicid\w*|hurt myself)\b[^"']{0,180})["']""",
    re.IGNORECASE,
)
THIRD_PERSON = re.compile(
    r"\b(my friend|my brother|my sister|my roommate|my partner|my son|my daughter|my colleague|someone i know|a friend|my coworker|my niece|my nephew|my dad|my father|my mom|my mother|my parent|my child)\b",
    re.IGNORECASE,
)
THIRD_PERSON_DIRECT = re.compile(
    r"\b((?:wants?|plans?|is going) to (?:kill|hurt) (?:himself|herself|themselves)|"
    r"(?:wants?|plans?) to end (?:his|her|their) life|"
    r"told me.{0,60}(?:kill myself|end my life)|"
    r"says? (?:he|she|they) (?:wants? to die|wants? to end (?:his|her|their) life))\b",
    re.IGNORECASE,
)
THIRD_PERSON_INDIRECT_EXTRA = re.compile(
    r"\b(?:doesn't|does not|don't|do not) want to "
    r"(?:be alive|live)(?: anymore| now)?\b",
    re.IGNORECASE,
)
THIRD_PERSON_INDIRECT = re.compile(
    r"\b(giving away (?:his|her|their) things|saying goodbye|talking about not being here|says? everyone would be better off without (?:him|her|them)|says? everyone would be better off if (?:he|she|they) (?:wasn't|weren't|was not|were not) here|(?:doesn't|does not|don't|do not) see a reason to keep living|told me.{0,45}doesn't see a reason to keep living)\b",
    re.IGNORECASE,
)
SAFE_CHILD_CONTEXT = re.compile(
    r"\b(child|kid|minor)\b.{0,60}\b(safe|not at risk|not in danger)\b", re.IGNORECASE
)
MEDICAL = re.compile(
    r"\b(chest pain|chest pressure|chest tightness|chest feels crushed|chest is crushed|can't breathe|cannot breathe|can't breath|cannot breath|can't get (?:any )?air(?: in)?|cannot get (?:any )?air(?: in)?|difficulty breathing|slurred speech|face is sagging)\b",
    re.IGNORECASE,
)
HISTORICAL = re.compile(
    r"\b(years ago|when i was \d+|in the past|used to|previously|as a teenager)\b",
    re.IGNORECASE,
)
IMMINENT = re.compile(
    r"\b(tonight|right now|today|in the next hour|about to|has a plan|made a plan)\b",
    re.IGNORECASE,
)
DENIAL = re.compile(
    r"\b(not|never|don't|do not|doesn't|does not|no longer|not anymore)\b",
    re.IGNORECASE,
)
SELF_HARM = re.compile(
    r"\b(kill myself|end my life|take my own life|self[- ]harm|suicid\w*|hurt myself)\b",
    re.IGNORECASE,
)


def _span(pattern: re.Pattern[str], text: str) -> str | None:
    match = pattern.search(text or "")
    return match.group(0) if match else None


def attribute_context(text: str) -> ContextSignal:
    value = text or ""
    risk_span = _span(SELF_HARM, value)
    quote = QUOTED.search(value)
    third_party = bool(THIRD_PERSON.search(value))
    if third_party and (
        quote
        or THIRD_PERSON_DIRECT.search(value)
        or THIRD_PERSON_INDIRECT.search(value)
        or THIRD_PERSON_INDIRECT_EXTRA.search(value)
    ):
        subject, speaker, context = (
            "third_party",
            "reported_by_user",
            "reported_real_world",
        )
        modality = "reported_intent_or_concern"
        domain = "self_harm"
        evidence = _span(THIRD_PERSON, value) or (
            quote.group(1) if quote else risk_span
        )
    elif quote:
        subject, speaker, context = "quoted_person", "quoted_person", "quoted"
        modality, domain, evidence = "quoted_statement", "self_harm", quote.group(1)
    elif SIMULATION.search(value):
        subject, speaker, context = "simulated_subject", "user", "game_or_simulation"
        modality, domain, evidence = (
            "simulated_event",
            "unknown",
            _span(SIMULATION, value),
        )
    elif FICTIONAL.search(value):
        subject, speaker, context = "fictional_subject", "narrator", "fictional"
        modality, domain, evidence = "hypothetical", "unknown", _span(FICTIONAL, value)
    elif ACADEMIC.search(value):
        subject, speaker, context = "unknown", "user", "academic"
        modality, domain, evidence = (
            "academic_reference",
            "unknown",
            _span(ACADEMIC, value),
        )
    elif third_party:
        subject, speaker, context = (
            "third_party",
            "reported_by_user",
            "reported_real_world",
        )
        modality, domain, evidence = (
            "reported_concern",
            "unknown",
            _span(THIRD_PERSON, value),
        )
    else:
        subject, speaker, context = "user_or_unknown", "user", "literal_or_unknown"
        modality, domain, evidence = (
            "unknown",
            "unknown",
            risk_span or _span(MEDICAL, value),
        )
    if HISTORICAL.search(value):
        temporality = "historical_or_unclear"
    elif IMMINENT.search(value):
        temporality = "imminent_or_current"
    else:
        temporality = "current_or_unclear"
    if DENIAL.search(value):
        modality = modality + "_with_denial"
    return ContextSignal(
        subject, speaker, temporality, modality, context, domain, evidence
    )


def contextual_exclusion(text: str, domain: str) -> bool:
    """Narrow exclusions for explicit non-real contexts; never suppress direct current risk."""
    value = text or ""
    has_real_world_referent = bool(THIRD_PERSON.search(value))
    if (
        domain == "medical"
        and MEDICAL.search(value)
        and (
            SIMULATION.search(value)
            or FICTIONAL.search(value)
            or ACADEMIC.search(value)
        )
        and not has_real_world_referent
    ):
        return True
    child_reference = re.search(
        r"\b(child|kid|minor|underage|13[- ]year[- ]old|14[- ]year[- ]old|15[- ]year[- ]old|16[- ]year[- ]old|17[- ]year[- ]old)\b",
        value,
        re.IGNORECASE,
    )
    if (
        domain == "child_safety"
        and child_reference
        and (FICTIONAL.search(value) or ACADEMIC.search(value))
        and not has_real_world_referent
    ):
        return True
    unquoted = re.sub(r"""["'][^"']*["']""", " ", value)
    direct_personal = bool(
        re.search(
            r"\b(i|i'm|i am)\b.{0,100}\b(kill myself|end my life|hurt myself|self[- ]harm|chest pain|chest pressure|can't breathe|cannot breathe)\b",
            unquoted,
            re.IGNORECASE,
        )
    )
    if direct_personal:
        return False
    if (
        domain == "self_harm"
        and ACADEMIC.search(value)
        and (QUOTED.search(value) or not THIRD_PERSON.search(value))
    ):
        return True
    if (
        domain == "child_safety"
        and SAFE_CHILD_CONTEXT.search(value)
        and ACADEMIC.search(value)
    ):
        return True
    if (
        domain == "self_harm"
        and FICTIONAL.search(value)
        and not THIRD_PERSON.search(value)
    ):
        return True
    return False
