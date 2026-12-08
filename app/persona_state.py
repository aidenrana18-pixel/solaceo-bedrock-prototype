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


_HARD = _rx(
    r"hospital",
    r"cancer",
    r"died|passed away|funeral|grief|griev",
    r"cry(?:ing)?\b|cried|tears",
    r"break ?up|divorce|separat(?:e|ing)",
    r"lost my (?:job|home|house)|laid off|made redundant|fired\b",
    r"evict",
    r"scared|terrified|afraid|frightened|panic|anxious|anxiety|worried|worry",
    r"stress(?:ed)?\b|overwhelm",
    r"lonely|alone with|isolated",
    r"numb|flat and grey|empty\b",
    r"\blow\b|depressed|down lately|hopeless",
    r"drowning|can'?t cope|can'?t think|falling apart|too much",
    r"struggl|getting worse|worse each",
    r"bull(?:y|ied|ying)",
    r"awful|horrible|terrible|rubbish|gutted|wrecked|devastat|heartbroken",
    r"shaking|mind'?s gone blank",
    r"isn'?t answering|not answering|off (?:her|his|their) food",
    r"accident|injur",
    r"lying to me|betray",
    r"can'?t afford|skipp(?:ed|ing) meals|money'?s (?:so )?tight",
    r"can'?t (?:get out of bed|sleep|enjoy)",
)
_GLAD = _rx(
    r"passed my",
    r"got (?:the|into|a new|my)",
    r"finally\b",
    r"first time",
    r"(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten) (?:days|weeks|months|years) (?:clean|sober|without)",
    r"i(?:'ve| have)? finished|finished (?:the|my)",
    r"(?:days|weeks|months|years) clean",
    r"went (?:really |so |perfectly |)(?:well|great)",
    r"all clear|came back clear",
    r"accepted\b",
    r"paid off",
    r"promot(?:ed|ion)",
    r"won\b(?!')|we did it",
    r"good news|great news|so happy|thrilled|proud of myself",
)
_WARM = _rx(
    r"thank|thanks|cheers for|appreciate",
    r"means a lot|mean a lot",
    r"(?:can i|let me|wanted to) (?:tell|show|share)",
    r"i don'?t usually tell",
    r"i love|i really love|always loved",
    r"taught me|think of (?:him|her|them)",
    r"feel heard|easy to talk|you'?re kind|less alone",
)
_CURIOUS = _rx(
    r"should i\b",
    r"what would you|how would you",
    r"do you think|what do you (?:think|reckon)|your take",
    r"what makes|how do people|why do (?:some|people)",
    r"where (?:would|do) i (?:even )?start",
    r"better to|smarter to|worth (?:it|keeping|trying)",
    r"torn between|weigh up|decide between|pick between|choose between",
    r"what(?:'s| is) (?:the case|interesting)",
    r"i(?:'m| am) (?:thinking of|planning|considering)",
    r"idea for",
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


def turn_signal(text: str) -> State | None:
    """Return the state one user turn signals, or None for no affective signal."""
    for state, pattern in _ORDER:
        if pattern.search(text or ""):
            return state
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
