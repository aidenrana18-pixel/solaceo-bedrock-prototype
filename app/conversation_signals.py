"""Turn-level language cues. Keep original text intact for safety and generation."""

import re

_SPELLINGS = {
    "pls": "please",
    "plz": "please",
    "dont": "don't",
    "im": "i'm",
    "idk": "i don't know",
    "rn": "right now",
    "atm": "at the moment",
    "wanna": "want to",
    "jus": "just",
    "jst": "just",
    "lstn": "listen",
    "listenn": "listen",
    "adivce": "advice",
    "advise pls": "advice please",
    "qs": "questions",
    "qns": "questions",
    "questons": "questions",
    "u": "you",
    "ur": "your",
}
_SHORT = re.compile(r"\b(?:" + "|".join(map(re.escape, _SPELLINGS)) + r")\b")
_MOOD = re.compile(
    r"\b(?:i (?:feel|felt|am feeling|used to feel)|i(?:'m| am)(?: feeling)?|i think i(?:'m| am)) "
    r"(?:(?:more|a bit|pretty|really|still|so|mostly|less|just|kinda|quite|very) )*"
    r"(angry|sad|embarrassed|anxious|lonely|disappointed|relieved|scared|hurt|frustrated|ashamed|proud|happy|nervous|excited|overwhelmed|gutted|stoked|flat|worried|upset|tired|exhausted|calm|better)\b",
    re.IGNORECASE,
)
_CLOSED = re.compile(
    r"\b(?:is (?:now )?(?:resolved|sorted|settled|fixed)|(?:we|i) (?:sorted|resolved|fixed) (?:it|that|the)|worked it out|that's sorted|it's resolved)\b"
)
_OPEN = re.compile(
    r"\b(?:still (?:unresolved|waiting|open|bothering me)|isn't (?:sorted|resolved)|is back again|hasn't been fixed)\b"
)
_UNCERTAIN = re.compile(
    r"\b(?:might|maybe|possibly|i guess|i suspect|i'm not sure|i think|could be|apparently|probably)\b"
)
_PAUSE = re.compile(
    r"(?:hang on|one sec(?:ond)?|give me (?:a moment|a sec)|hold on|let me think|i'm still typing|wait|not finished|there's more|can we pause|never ?mind|nvm)[.!?… ]*"
)


def normalise_cues(text: str) -> str:
    s = text.casefold().replace("’", "'").strip()
    s = re.sub(r"([a-z])\1{2,}", r"\1", s)
    return _SHORT.sub(lambda m: _SPELLINGS[m[0]], s)


def emotional_statement(text: str) -> bool:
    return bool(_MOOD.search(text.replace("’", "'")))


def status_kind(text: str) -> str | None:
    s = text.casefold().replace("’", "'")
    if _OPEN.search(s):
        return "open"
    if _CLOSED.search(s):
        return "resolved"
    return None


def pacing(text: str) -> str:
    if re.search(
        r"\b(?:not ready to (?:talk|say)|you(?:'ll| will) (?:probably )?think i'm (?:stupid|silly|weird)|don't laugh|hard to say)\b",
        text,
    ):
        return "fragment"
    if _PAUSE.fullmatch(text):
        return "disengage" if re.match(r"never ?mind|nvm", text) else "pause"
    if re.fullmatch(
        r"(?:whatever|it's whatever|i guess(?: you're right)?|yeah nah|nah yeah|i don't know|maybe|dunno|yep|yeah|ok(?:ay)?|fair enough|right|mm+|hmm+|fine|[🤷😔😞😢🙃😶😕💔👍]+)[.!?… ]*",
        text,
    ):
        return "acknowledge"
    if re.fullmatch(
        r"(?:can i be honest|can i tell you something|can i just vent|can i say something)[?.! ]*",
        text,
    ):
        return "invite"
    if re.search(
        r"(?:\.{3}|…|\b(?:because|and then|but i|and i|i was going to))$", text
    ):
        return "fragment"
    return ""


def continuity(text: str, previous: list[str]) -> str:
    """Use fixed instructions. Never copy user content into system messages."""
    notes = []
    moods = _MOOD.findall(text)
    earlier = [m.casefold() for turn in previous for m in _MOOD.findall(turn)]
    if moods and (earlier or len(moods) > 1):
        notes.append(
            "Follow the latest named feeling. Acknowledge the shift if useful. Earlier feelings may coexist or have changed. Do not treat a past feeling as current."
        )
    if _UNCERTAIN.search(text):
        notes.append(
            "Preserve uncertainty. A guess or reported belief is not an established fact."
        )
    if re.search(
        r"\b(?:used to|back then|at first|now i|yesterday|these days|anymore)\b", text
    ):
        notes.append(
            "Keep the timeline straight. Separate past circumstances from the present."
        )
    if status_kind(text) == "resolved":
        notes.append(
            "They report a resolution. Do not reopen that concern or prescribe another step."
        )
    elif status_kind(text) == "open":
        notes.append(
            "The concern is still open. Avoid treating a previous attempt as success."
        )
    if re.search(
        r"\b(?:anyway|on another note|changing the subject|moving on)\b", text
    ):
        notes.append(
            "Follow the possible topic change. Leave the last topic alone unless they link it."
        )
    if re.search(
        r"\b(?:well that went brilliantly|yeah right|just brilliant|love that for me|what a surprise)\b|[🙃😒]|/s\b",
        text.replace(",", ""),
    ):
        notes.append(
            "The tone may be ironic. Avoid assuming success or distress. Stay with the stated event."
        )
    if re.search(
        r"\b(?:mates?|arvo|reckon|gutted|stoked|crook|knackered|flat out|heaps|yeah nah|no worries)\b",
        text,
    ):
        notes.append(
            "Read Australian expressions in context. Use ordinary language without imitating their slang."
        )
    if any(pacing(t) == "fragment" for t in previous[-1:]):
        notes.append(
            "The last message may be unfinished. Read this as a possible continuation before asking anything."
        )
    return " ".join(notes)
