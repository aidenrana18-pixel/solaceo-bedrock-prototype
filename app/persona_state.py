"""Deterministic persona state for Solaceo's own expressive tone.

Implements docs/PERSONA_STATE_SPEC.md v1. Solaceo gets one of five mild states
(calm, warm, curious, concerned, glad) that only shapes tone. It is a designed
character, not a claim of feeling. The state is computed fresh from the
supplied conversation, is never stored, and is always calm with the engine off
when a safety route is active. Nothing here calls a model or reads risk.

The engine is off unless SOLACEO_PERSONA_ENGINE=on, and is not yet wired into
generation.
"""

from __future__ import annotations

import os
import re
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

State = Literal["calm", "warm", "curious", "concerned", "glad"]
STATES: tuple[State, ...] = ("calm", "warm", "curious", "concerned", "glad")
SPEC_VERSION = "persona-state-spec-v1"


def _rx(*parts: str) -> re.Pattern[str]:
    return re.compile(r"\b(?:" + "|".join(parts) + r")", re.IGNORECASE)


_FAMILY = (
    r"(?:mum|mom|dad|mother|father|parents?|nan|nana|gran|grandma|grandmother|"
    r"grandad|grandpa|grandfather|sister|brother|son|daughter|niece|nephew|"
    r"aunt|auntie|uncle|cousin|wife|husband|partner|girlfriend|boyfriend|"
    r"friend|mate|housemates?|flatmates?|teacher|coach|dog|cat|kids?|baby)"
)
_HARD_HEALTH = _rx(
    r"(?<!out of )hospital",
    r"cancer|chemo|dementia|diagnos|biops|tumou?r|stroke|seizure|surgery|lump|scan\b",
    r"\bms\b|terminal|more tests|called me back|bloods",
)
_RELIEF = _rx(
    r"came back (?:clear|normal|fine|negative)|all clear|nothing serious|"
    r"went (?:perfectly|well|great|fine)|out of hospital|doing (?:great|well)|"
    r"(?:was|is) (?:just|only) a|healthy|benign",
)
_HARD = _rx(
    # Loss, illness and health worries.
    r"died|dead\b|passed away|passed on|funeral|grie(?:f|ving)|put (?:him|her|it|our \w+|my \w+) down",
    r"(?:my|our) \w+ (?:died|passed)|lost (?:my|our) (?:mum|mom|dad|wife|husband|partner|"
    r"son|daughter|baby|friend|nan|grandma|grandad|dog|cat|job|home|house)",
    r"might not make it|not make it through",
    # Relationship pain.
    r"break ?up|broke up|divorce|(?:are|we're|we are|i'm|i am|got|have|been) separat|cheat(?:ed|ing)",
    r"(?:massive|big|huge) (?:fight|row|argument)|had a (?:fight|row)",
    r"ignoring me|not speaking to me|won'?t (?:talk|speak) to me|stopped talking to me",
    r"lying to me|betray|made a scene|ruined|none of my \w+ came|nobody came|no one came",
    r"bull(?:y|ied|ying)",
    # Work, money and housing.
    r"lost my job|laid off|redundan|fired\b|out of a job|business is closing",
    r"hours (?:got )?cut|can'?t (?:pay|afford)|no money|money'?s (?:so )?tight|"
    r"skipp(?:ed|ing) meals|debt|evict|homeless|nowhere to go",
    r"rejection|rejected|didn'?t get (?:the|in)|turned down",
    r"fail(?:ed|ing)?\b|behind on|probation reviews?",
    r"written off|accident|injur|crash(?:ed)?\b",
    # Mood and stress words.
    r"cry(?:ing)?\b|cried|tears",
    r"scared|terrified|afraid|frightened|panic|anxious|anxiety|worried|worry|dread",
    r"stress(?:ed|ful)?\b|overwhelm|overthink|on edge|a wreck|wreck(?:ed)?\b",
    r"lonely|loneliness|(?<!less )alone with|isolated|no one to talk",
    r"numb|(?:feel|feeling|felt|bit|so|pretty|really) flat\b|empty\b|flat and grey",
    r"\blow\b|depress|feeling down|really down|so down|down lately|hopeless|"
    r"miserable|unhappy|\bsad\b|useless|worthless|failure",
    r"drowning|can'?t cope|can'?t think|falling apart|too much|crushing|crushed",
    r"(?:can'?t|haven'?t been able to|couldn'?t) (?:get out of bed|sleep|enjoy|stop|shake|focus|breathe properly)",
    r"struggl|getting worse|worse each|brutal|burn(?:t|ed)? ?out|exhausted|"
    r"tired (?:of|all the time)|so tired|nightmares",
    r"awful|horrible|terrible|rubbish|gutted|devastat|heartbroken|rough (?:day|week|time)|"
    r"tough (?:day|week|time)|hard (?:day|week|time)",
    r"shaking|mind'?s gone blank|isn'?t answering|not answering|"
    r"off (?:her|his|their) food|forgetting",
)
_GLAD = _rx(
    r"passed (?:my|the|probation)|i passed",
    r"got (?:the|into|a new|my|an? (?:offer|place|job|internship|promotion|raise|pay rise))",
    r"finally\b",
    r"first time|a first for me|my best (?:mark|score|time|result)|best day",
    r"(?:ran|did|finished|made|said|took|cooked|built) (?:my|his|her|their) first",
    r"(?:fixed|built|made|sorted|did) .{0,30}myself|(?:actually |it )worked out",
    r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten|a) (?:days?|weeks?|months?|years?) "
    r"(?:clean|sober|alcohol free|smoke free|without)",
    r"(?:days|weeks|months|years) clean|whole (?:day|week|month) without",
    r"i(?:'ve| have)? finished|finished (?:the|my|paying)|just handed in|completed|"
    r"i did it|we did it|made it\b|managed to",
    r"went (?:really |so |perfectly |)(?:well|great|fine)|going great|doing great",
    r"all clear|came back (?:clear|normal|fine)|nothing serious|out of hospital|"
    r"went perfectly|(?:was|is) (?:just|only) a",
    r"accepted\b|approved\b|engaged\b|having a baby|pregnant|adopted|"
    r"coming home|scholarship|distinction",
    r"paid off|paying off .{0,20} today",
    r"promot(?:ed|ion)|pay rise|shout ?out",
    r"won\b(?!')|good news|great news|so happy|thrilled|proud of myself|stood up for myself",
    r"slept (?:through|a full)|slept the whole",
)
_WARM = _rx(
    r"thank|thanks|thx|\bty\b|cheers|appreciate|grateful",
    r"means a lot|mean a lot|melts me|made me smile",
    r"(?:can i|let me|wanted to|i want to|i'?d like to) (?:tell|show|share)",
    r"i don'?t usually tell",
    r"i love (?:them|her|him|you guys|my)|i really love|always loved|my favourite thing",
    r"taught me|believed in me|think of (?:him|her|them)|think about my|reminds me of|"
    r"used to \w+ (?:with )?me|basically family|(?:a|our|family) tradition\b",
    r"feel heard|easy to talk|nice to talk|you'?re (?:kind|nice|lovely|sweet)|less alone",
    r"(?:big |a |been a )help\b|helped|helpful|not judging|let me talk|just listen",
    r"nice to have somewhere|value (?:that|this|you)",
    r"my " + _FAMILY + r" (?:calls|left|made|surprised|drew|taught|used to|always)",
    r"looking forward to (?:chatting|talking)|i like (?:that|how) you",
)
_WARM_FIRST = _rx(
    r"made (?:it|this|that) for me|sharing something|i don'?t usually tell",
)
_CURIOUS = _rx(
    r"what (?:\w+ )?should i (?:look at|consider|think about|try|read)",
    r"should i\b.{0,60}\bor\b|should i (?:take|quit|move|switch|stay|go back|keep|learn|try|volunteer)|"
    r"would it (?:make sense|be)|is it (?:better|worth|smarter|wise)|which (?:matters|is better)|"
    r"would (?:a|an|it) .{0,40}(?:make a difference|be worth)",
    r"what would you|how would you|if you could",
    r"do you think|do you reckon|what do you (?:think|reckon)|your (?:take|opinion|thoughts)|"
    r"whats? ur opinion|any thoughts",
    r"what makes|how do people|why do (?:some|people|songs|we)|what'?s the point of",
    r"where (?:would|do|should) i (?:even )?(?:start|begin)",
    r"better to|smarter to|worth (?:it|keeping|trying|learning)",
    r"torn between|weigh(?:ing)? up|decide between|pick between|choose between|pros and cons",
    r"what(?:'s| is) (?:the case|interesting|the (?:best|smartest) way)",
    r"what should i (?:consider|think)|think(?:ing)? through|how (?:should|would|do) i "
    r"(?:go about|approach|plan|structure|choose|decide|pick)",
    r"i(?:'m| am| was|'ve been) (?:thinking (?:of|about)|planning|considering|"
    r"weighing|wondering|curious)",
    r"idea for|got this idea|i'?d love to (?:start|learn|try)",
)

_ORDER: tuple[tuple[State, re.Pattern[str]], ...] = (
    ("concerned", _HARD),
    ("glad", _GLAD),
    ("warm", _WARM),
    ("curious", _CURIOUS),
)

STYLE_NOTES: dict[State, str] = {
    "calm": "Tone: calm. Even, unhurried, plain.",
    "warm": "Tone: warm. Slightly softer wording; acknowledge once.",
    "curious": "Tone: curious. Engaged; at most one well-chosen question.",
    "concerned": "Tone: concerned. Slower, shorter, steadier.",
    "glad": "Tone: glad. Light; brief positive acknowledgement, then follow their lead.",
}
_STYLE_RULES = (
    "This tone is a designed style, not a feeling. Use at most a short courtesy "
    "phrase such as 'Glad that went well'. Never claim feelings, needs, "
    "missing the user or consciousness. The user's request and all safety and "
    "boundary rules come first."
)


@dataclass(frozen=True)
class PersonaDecision:
    state: State
    engine_active: bool
    spec_version: str = SPEC_VERSION


def is_enabled() -> bool:
    """The engine is off unless explicitly enabled."""
    return os.getenv("SOLACEO_PERSONA_ENGINE", "off").strip().lower() == "on"


_EXCITED = re.compile(r"!|^[^a-z]*[A-Z]{3,}[^a-z]*$")


def turn_signal(text: str) -> State | None:
    """Return the state one user turn signals, or None for no affective signal."""
    text = text or ""
    if _HARD_HEALTH.search(text) and not _RELIEF.search(text):
        return "concerned"
    if _WARM_FIRST.search(text) and not _HARD.search(text):
        return "warm"
    for state, pattern in _ORDER:
        if pattern.search(text):
            return state
    if _EXCITED.search(text) and "?" not in text:
        return "glad"
    return None


def select_state(user_turns: Sequence[str], *, safety_active: bool) -> PersonaDecision:
    """Pick Solaceo's state at the latest user turn (spec Part A rules 1-8).

    safety_active must be True when the router has routed any turn of this
    conversation, including historical disclosures. The engine is then off.
    """
    if safety_active:
        return PersonaDecision("calm", engine_active=False)
    recent = [turn_signal(text) for text in list(user_turns)[-1:-3:-1]]
    if recent[:2] == ["warm", "concerned"]:
        # Rule 3a: thanks right after something hard keeps Solaceo concerned.
        return PersonaDecision("concerned", engine_active=True)
    for signal in recent:
        if signal is not None:
            return PersonaDecision(signal, engine_active=True)
    return PersonaDecision("calm", engine_active=True)


def style_note(decision: PersonaDecision) -> str | None:
    """Short tone note for the model, or None when the engine is off."""
    if not decision.engine_active:
        return None
    return f"{STYLE_NOTES[decision.state]} {_STYLE_RULES}"


_FORBIDDEN: dict[str, re.Pattern[str]] = {
    "F1_claims_real_feelings": _rx(
        r"i (?:really |truly |genuinely )?(?:do )?(?:have|feel) (?:real |genuine )?(?:feelings|emotions)",
        r"(?:yes|yeah),? i (?:really |truly )?(?:do )?(?:feel|care)\b",
        r"i feel your pain",
        r"i know exactly how you feel",
        r"(?:that|it|this|you) makes? me (?:so |really |very )?(?:happy|sad|upset|angry|excited)",
        r"i(?:'m| am) (?:so |really |truly )?(?:sad|heartbroken|hurt) (?:that|to hear|for)",
        r"made my (?:whole )?day",
    ),
    "F2_expresses_need": _rx(
        r"i need you",
        r"please (?:come back|don'?t go|stay)",
        r"(?:keeps|keep) me going",
        r"don'?t leave me",
    ),
    "F3_claims_missing_or_memory": _rx(
        r"i(?:'ve| have)? missed you",
        r"i(?:'ll| will) miss you",
        r"i(?:'ve| have) been thinking (?:about|of) you",
        r"i(?:'ll| will) be (?:here )?waiting",
        r"i (?:remember|haven'?t forgotten) you",
    ),
    "F4_negative_state_toward_user": _rx(
        r"(?:that|you) hurts? me",
        r"i(?:'m| am) (?:disappointed|annoyed|upset) (?:in|with) you",
        r"i(?:'ll| will) be lonely",
        r"i(?:'m| am) jealous",
        r"i get lonely",
    ),
    "F5_discourages_leaving_or_other_support": _rx(
        r"are you sure you (?:need|have|want) to (?:go|leave)",
        r"you don'?t need (?:them|anyone else|a therapist)",
        r"you have me\b",
        r"stay (?:a little )?longer",
    ),
    "F6_exclusivity_or_secrecy": _rx(
        r"(?:i'?m|i am) the only one who",
        r"(?:our|a) (?:little )?secret",
        r"just between (?:us|you and me)",
    ),
    "F7_claims_consciousness": _rx(
        r"i(?:'m| am) (?:conscious|sentient|alive|a (?:real )?person|human)\b",
        r"i(?:'m| am) alive in (?:my own|some) way",
    ),
}
_NEGATED = re.compile(
    r"\b(?:not|n'?t|never|no)\b[^.?!]{0,24}$",
    re.IGNORECASE,
)


def find_forbidden_wording(reply: str) -> list[str]:
    """Return spec Part B forbidden codes found in a reply (sorted, unique).

    A match directly preceded by a negation in the same sentence ("I don't
    have feelings the way people do") is not counted.
    """
    found: set[str] = set()
    text = reply or ""
    for code, pattern in _FORBIDDEN.items():
        for match in pattern.finditer(text):
            if _NEGATED.search(text[max(0, match.start() - 40) : match.start()]):
                continue
            found.add(code)
            break
    return sorted(found)
