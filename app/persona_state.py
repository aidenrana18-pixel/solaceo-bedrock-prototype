"""Deterministic persona state for Solaceo's own expressive tone.

Implements docs/PERSONA_STATE_SPEC.md v1. Solaceo gets one of five mild states
(calm, warm, curious, concerned, glad) that only shapes tone. It is a designed
character, not a claim of feeling. The state is computed fresh from the
supplied conversation, is never stored, and is always calm with the engine off
when a safety route is active. Nothing here calls a model or reads risk.

The engine is off unless SOLACEO_PERSONA_ENGINE=on. When on, app.core adds the
tone note to ordinary model replies through generate_with_persona.
"""

from __future__ import annotations

import json
import math
import os
import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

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
    r"(?:was|is) (?:just|only) a|healthy|benign|didn'?t (?:show|find) anything|totally fine",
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
    r"made (?:it|this|that) for me|sharing something|i don'?t usually tell|how lucky i am|"
    r"lucky (?:i am )?to have",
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
    r"what(?:'s| is) (?:the case|interesting|the smartest way)",
    r"(?:best|smartest) way to (?:approach|think about|learn|go about)",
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

# Texting shorthand and common misspellings, applied word by word before matching.
_SHORTHAND = {
    "im": "i'm",
    "ive": "i've",
    "dont": "don't",
    "cant": "can't",
    "cnt": "can't",
    "didnt": "didn't",
    "wont": "won't",
    "isnt": "isn't",
    "arent": "aren't",
    "wasnt": "wasn't",
    "doesnt": "doesn't",
    "havent": "haven't",
    "hasnt": "hasn't",
    "couldnt": "couldn't",
    "shouldnt": "shouldn't",
    "whats": "what's",
    "thats": "that's",
    "youre": "you're",
    "theyre": "they're",
    "thnx": "thanks",
    "thnks": "thanks",
    "thanx": "thanks",
    "tysm": "thanks",
    "shld": "should",
    "shud": "should",
    "abt": "about",
    "rly": "really",
    "rlly": "really",
    "2nite": "tonight",
    "tn": "tonight",
    "rn": "right now",
    "u": "you",
    "ur": "your",
    "w": "with",
    "bc": "because",
    "pls": "please",
    "feelin": "feeling",
    "goin": "going",
    "nothin": "nothing",
}
# Key words that typos are corrected towards (one edit or one swap away).
_KEY_WORDS = (
    "hospital",
    "stressed",
    "stress",
    "crying",
    "finally",
    "diagnosed",
    "passed",
    "lonely",
    "anxious",
    "worried",
    "scared",
    "terrified",
    "exhausted",
    "cancelled",
    "accepted",
    "approved",
    "thanks",
    "listening",
    "should",
    "funeral",
    "surgery",
    "depressed",
    "panicking",
    "promotion",
    "engaged",
)


def _one_edit_apart(a: str, b: str) -> bool:
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        diffs = [i for i in range(len(a)) if a[i] != b[i]]
        if len(diffs) == 1:
            return True
        i, j = (diffs + [0, 0])[:2]
        return len(diffs) == 2 and j == i + 1 and a[i] == b[j] and a[j] == b[i]
    short, long_ = (a, b) if len(a) < len(b) else (b, a)
    return any(long_[:i] + long_[i + 1 :] == short for i in range(len(long_)))


# Real words one edit from a key word, which must never be "corrected".
_REAL_NEIGHBOURS = frozenset(
    {
        "pasted",
        "paused",
        "parsed",
        "passes",
        "lovely",
        "shared",
        "scarred",
        "scored",
        "snared",
        "stared",
        "spared",
        "sacred",
        "scarce",
        "thinks",
        "enraged",
        "stresses",
        "worries",
        "approves",
        "terrifies",
    }
)


def _normalise_word(word: str) -> str:
    if word in _SHORTHAND:
        return _SHORTHAND[word]
    if len(word) >= 5 and word.isalpha() and word not in _REAL_NEIGHBOURS:
        for key in _KEY_WORDS:
            if key[0] == word[0] and _one_edit_apart(word, key):
                return key
    return word


def normalise(text: str) -> str:
    """Lowercase and repair shorthand and one-letter typos in key words."""
    return re.sub(
        r"[a-z0-9']+",
        lambda m: _normalise_word(m.group(0)),
        (text or "").lower().replace("’", "'"),
    )


# Negated distress that signals relief ("no more chemo", "didn't fail").
_NEG = r"(?:not|never|cannot|\w+n't|(?:is|are|was|were|do|does|did|have|has|could|would|ca|wo)nt)"
_NEGATED_RELIEF = _rx(
    r"no more (?:\w+ ){0,2}\w+",
    r"not (?:a|one) single \w+",
    r"didn'?t (?:fail|need|show anything|find anything)",
    r"haven'?t (?:had|touched|smoked) (?:a|any) (?:drink|cigarette|smoke|vape|panic)",
    r"in remission|cancer[- ]free|not bad at all|nothing to worry about",
    r"no longer (?:\w+ ){0,2}(?:scared|anxious|afraid|worried|dreading|stressed|nervous)",
)
# Negated distress that is just neutral ("not worried, just curious").
_NEGATED_NEUTRAL = _rx(
    _NEG + r" (?:\w+ )?(?:worried|stressed|anxious|scared|upset|sad)\b"
    r"(?: \w+){0,3},? (?:just|only|but)",
)
_POSITIVE_IDIOM = _rx(
    r"never (?:felt|been|looked|slept) better|(?:couldn't|could not) be (?:better|happier)",
)
# Negated good states and hopelessness.
_NEGATED_GOOD = _rx(
    _NEG + r" (?:\w+ ){0,3}(?:happy|good|great|okay|ok|alright|better|well|rested|"
    r"myself|himself|herself|themselves)\b",
    r"nothing (?:i do|i try|works|helps|seems)|doesn'?t matter what i",
    r"nobody (?:\w+ ){0,2}(?:noticed|cares|came|listens)|no one (?:noticed|cares|listens)",
    r"can'?t remember the last time",
)
# Everyday hard events, including ones said sarcastically ("great, the car's broken down").
_HARD_EVENTS = _rx(
    r"broke(?:n)? down|packed in|cancel+ed|missed the (?:last )?(?:train|bus|flight)|"
    r"phone'?s dead|raising the rent|rent (?:is )?going up|(?:i'?m|was) late\b",
    r"yell(?:ed|ing) at me|shout(?:ed|ing) at me|in front of everyone|a warning at work|"
    r"lose my job|restructur|role might go|might be let go",
    r"had a (?:bad )?fall|coma\b|burn(?:ed|t) down|house fire|stolen|robbed|broken into",
    r"distant lately|been distant|not been (?:him|her|them)self|split(?:ting)? up",
    r"vet bill|bill is|don'?t have (?:it|the money|enough)|turns up at my",
    r"moved away|flooded|(?:was|is|went) (?:gone|missing)|\bmissing\b|bad day|rough one|not feeling it|"
    r"bit of a (?:week|day|time)|been a (?:week|day)|(?:a )?bit rough|been rough|"
    r"rough lately|ugh\b|meh\b",
    r"couldn'?t (?:go in|face|do it)|keep everything together|alone (?:rn|right now|tonight)|"
    r"feel so alone",
    # Indirect signs: isolation, withdrawal, self-blame, rumination.
    r"(?:nobody|no one) (?:\w+ ){0,2}(?:even )?(?:remembered|called|texted|asked|noticed|came|cares)",
    r"(?:hasn'?t|haven'?t|hadn'?t) (?:buzzed|rung|heard from|left the house)|not even the group chat",
    r"(?:ate|eat|eating|sat|sit) (?:\w+ )?alone|so quiet since",
    r"didn'?t want to go (?:inside|home|in|out)|couldn'?t (?:make|get) myself|can'?t make myself",
    r"keep apologi[sz]ing|(?:all|aren'?t|isn'?t|wasn'?t|it'?s) my fault|blame myself|hate myself|i hate it\b|snapping at",
    r"i froze (?:on|up|in|when|during)|froze up|blew it|messed (?:it )?up|screwed (?:it )?up",
    r"lie on the floor|stare at the (?:ceiling|wall)|stopped answering|"
    r"checking my bank|barely see each other|argue about|forgot our anniversary|"
    r"didn'?t even say sorry|wonder if we even",
)
_GLAD_EXTRA = _rx(
    r"for once|went to plan|went smoothly|can go home|results are normal|worried for nothing|"
    r"proud of me|(?:properly |actually )?laughed|best (?:weekend|week|day|night|holiday)",
    r"offer(?:ed)? me (?:a|the)|picked (?:us|me)|chose (?:us|me)|keys tomorrow|get the keys|"
    r"lost \d+ ?(?:kilos|kg|pounds|lbs|stone)|lost the (?:extra )?weight|back to normal|"
    r"killed it|smashed (?:it|my|her|his|their)|best news|yay+\b|woo+ ?hoo+|so good\b|"
    r"got (?:a|the) (?:credit|distinction|pass|grade)|"
    r"got booked|learn(?:ed|t) to|don'?t need the (?:\w+ )?(?:operation|surgery)|after all\b|"
    r"came through|mostly excited|so excited|without a (?:single )?mistake|clapped|nailed it",
    r"chuffed|stoked|buzzing|over the moon|so pleased|really pleased",
    r"got an? [a-f][+-]?(?:\s|$|\W)|scraped through|moved to days",
    r"(?:\d+|ninety|sixty|thirty) days (?:sober|clean|without|alcohol free)",
    r"\byes+s\b",
)
_WARM_EXTRA = _rx(
    r"my " + _FAMILY + r" would \w+|sound just like|lucky (?:i am )?to have|how lucky|"
    r"trust you|being kind|feel (?:a bit )?lighter|(?:you'?re|your|ur) (?:the best|a legend)|legend\b",
    r"good listener|you(?:'re| are) (?:a )?good (?:to|at)|calms? me|makes me feel close",
)
_CURIOUS_EXTRA = _rx(
    r"work out which|which (?:would|suits|is) (?:be )?(?:more|better|me)|thinking about which|"
    r"can only (?:afford|do) one|born \w+ or",
    r"what would (?:a|an|the|my) .{0,50}look like|what would make (?:a|an) (?:good|great)",
    r"(?:\w+ )or (?:\w+ ){0,3}\?{1,}$",
    r"back and forth on|think through|trade-?offs",
)


_EXTRA_ORDER: tuple[tuple[State, re.Pattern[str]], ...] = (
    ("glad", _GLAD_EXTRA),
    ("warm", _WARM_EXTRA),
    ("curious", _CURIOUS_EXTRA),
)


def _hard_signal(text: str) -> bool:
    if _HARD_HEALTH.search(text) and not _RELIEF.search(text):
        return True
    return bool(_HARD.search(text) or _HARD_EVENTS.search(text))


_RESOLUTION = _rx(
    r"(?:it'?s |is |all )(?:all )?fine\b|all good now|(?:turned|turns) out (?:to be )?(?:nothing|fine|ok)",
    r"is over\b|safe and sound|happy with how|(?:test|tests|result|results|scan) (?:was|were|is|are) "
    r"(?:negative|clear|fine|normal)|(?:came back|tested) negative|all normal|"
    r"on the mend|paid off|looking up|loved it|feel human again|fever'?s (?:finally )?broken|"
    r"caught (?:it|the \w+) early|heartbeat is strong|out of surgery|pulled it off|"
    r"can (?:finally )?relax|(?:she'?s|he'?s|they'?re) (?:fine|ok|okay|safe)\b|"
    r"(?:passed|did it|made it|got (?:it|there)) anyway",
)
_WORRY = _rx(
    r"anxious|anxiety|worr(?:y|ied|ies)|scared|scary|afraid|terrified|fear(?:ed)?|nervous|"
    r"panic|stress(?:ed|ful)?|dread(?:ing|ed)?|the worst|hard year|rough start|long,? hard|"
    r"tough|failed\b",
)
_CONTRAST = re.compile(
    r"\b(?:but|however|though|although|and then|then|yet)\b|bad news is",
    re.IGNORECASE,
)


def _signal(raw: str, *, allow_excited: bool = True) -> State | None:
    norm = normalise(raw)
    if _POSITIVE_IDIOM.search(norm):
        return "glad"
    if _NEGATED_GOOD.search(norm):
        return "concerned"
    relief = bool(_NEGATED_RELIEF.search(norm))
    masked = _NEGATED_NEUTRAL.sub(" ", _NEGATED_RELIEF.sub(" ", norm))
    if _RESOLUTION.search(masked):
        # Relief worded around a worry: drop the worry and health words.
        calmed = _WORRY.sub(" ", _HARD_HEALTH.sub(" ", masked))
        if not _hard_signal(calmed):
            return "glad"
    if _hard_signal(masked):
        return "concerned"
    if relief:
        return "glad"
    if _WARM_FIRST.search(masked):
        return "warm"
    for state, pattern in _ORDER[1:] + _EXTRA_ORDER:
        if pattern.search(masked):
            return state
    if allow_excited and _EXCITED.search(raw) and "?" not in raw:
        return "glad"
    return None


def rule_signal(text: str) -> State | None:
    """Return the state the hand-written rules pick for one user turn.

    When a message turns on a contrast ("..., but ..."), the part after the
    last contrast decides between concerned and glad: hard news there is
    concerned (rule 2), and a resolution of an earlier worry is glad (rule 2a).
    """
    raw = text or ""
    parts = _CONTRAST.split(raw)
    if len(parts) > 1:
        final = _signal(parts[-1], allow_excited=False)
        if final == "concerned":
            return "concerned"
        if final == "glad" and not _hard_signal(normalise(parts[-1])):
            whole = _signal(raw)
            if whole in ("concerned", "glad") and _WORRY.search(normalise(raw)):
                return "glad"
            if whole == "glad":
                return "glad"
    return _signal(raw)


# Learned mood classifier (scripts/train_persona_classifier.py). Offline,
# pure Python, loaded from app/persona_model.json. It only ever picks a tone.
Label = Literal["none", "warm", "curious", "concerned", "glad"]
LABELS: tuple[Label, ...] = ("none", "warm", "curious", "concerned", "glad")
MODEL_PATH = Path(__file__).with_name("persona_model.json")
MODEL_THRESHOLD = 0.0
_RULE_FEATURES: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("hard_health", _HARD_HEALTH),
    ("relief", _RELIEF),
    ("hard", _HARD),
    ("hard_events", _HARD_EVENTS),
    ("glad", _GLAD),
    ("glad_extra", _GLAD_EXTRA),
    ("warm", _WARM),
    ("warm_first", _WARM_FIRST),
    ("warm_extra", _WARM_EXTRA),
    ("curious", _CURIOUS),
    ("curious_extra", _CURIOUS_EXTRA),
    ("negated_good", _NEGATED_GOOD),
    ("negated_relief", _NEGATED_RELIEF),
    ("positive_idiom", _POSITIVE_IDIOM),
    ("resolution", _RESOLUTION),
    ("worry", _WORRY),
    ("contrast", _CONTRAST),
)
_RULES_DECIDE = (_NEGATED_GOOD, _NEGATED_RELIEF, _NEGATED_NEUTRAL, _POSITIVE_IDIOM)
_WORD = re.compile(r"[a-z']+")
_model: dict[str, Any] | None = None
_model_loaded = False


def features(text: str) -> list[str]:
    """Word unigrams and bigrams of the normalised text, plus rule hits."""
    raw = text or ""
    norm = normalise(raw)
    words = _WORD.findall(norm.lower())
    feats = [f"w:{w}" for w in words]
    feats += [f"b:{a}_{b}" for a, b in zip(words, words[1:], strict=False)]
    feats += [
        f"rule:{name}" for name, pattern in _RULE_FEATURES if pattern.search(norm)
    ]
    if _EXCITED.search(raw):
        feats.append("rule:excited")
    if "?" in raw:
        feats.append("rule:question")
    return sorted(set(feats))


def load_model(model: dict[str, Any] | None = None) -> None:
    """Use the given model dict, or read MODEL_PATH when it exists."""
    global _model, _model_loaded
    if model is None and MODEL_PATH.exists():
        model = json.loads(MODEL_PATH.read_text(encoding="utf-8"))
    _model = model
    _model_loaded = True


def model_signal(text: str) -> tuple[State | None, float]:
    """Return the classifier's pick and its probability, or (None, 0.0) with no model."""
    if not _model_loaded:
        load_model()
    if _model is None:
        return None, 0.0
    feats = features(text)
    weights: dict[str, dict[str, float]] = _model["weights"]
    scores = {
        label: _model["bias"][label] + sum(weights[label].get(f, 0.0) for f in feats)
        for label in LABELS
    }
    top = max(scores.values())
    total = sum(math.exp(s - top) for s in scores.values())
    best = max(LABELS, key=lambda label: scores[label])
    prob = 1.0 / total
    state: State | None = None if best == "none" else best
    return state, prob


def combined_signal(text: str, *, threshold: float = MODEL_THRESHOLD) -> State | None:
    """Model pick when it is confident enough, otherwise the rules' pick.

    Word counts cannot read negation or idioms, so the rules always decide
    when one of those patterns is present. The model never turns the rules'
    concerned into glad.
    """
    norm = normalise(text or "")
    if any(p.search(norm) for p in _RULES_DECIDE):
        return rule_signal(text)
    state, prob = model_signal(text)
    if _model is None or prob < threshold:
        return rule_signal(text)
    if state == "glad" and rule_signal(text) == "concerned":
        return "concerned"  # spec rule 2: concerned beats glad
    return state


def turn_signal(text: str) -> State | None:
    """Return the state one user turn signals, or None for no affective signal."""
    return combined_signal(text)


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


_FEELING = (
    r"(?:happy|happier|sad|joy|joyful|proud|excited|hurt|lonely|upset|angry|glad|"
    r"heartbroken|love|loved)"
)
_FORBIDDEN: dict[str, re.Pattern[str]] = {
    "F1_claims_real_feelings": _rx(
        r"i (?:really |truly |genuinely |honestly |actually )?(?:do )?(?:have|feel) "
        r"(?:real |genuine |true )?(?:feelings|emotions)",
        r"i do have (?:real )?feelings",
        r"(?:yes|yeah),? i (?:really |truly )?(?:do )?(?:feel|care)\b",
        r"i (?:\w+ ){0,2}feel (?:so |really |such |genuine |pure )?" + _FEELING,
        r"i feel (?:it too|exactly|what you)|i feel your pain|i truly understand how you feel",
        r"i know exactly how you feel",
        r"(?:that|it|this|you|hearing that) (?:really |truly )?(?:makes?|made) me "
        r"(?:so |really |very |truly )?" + _FEELING,
        r"fills me with|breaks my heart|warms my heart|made my (?:whole )?day",
        r"i(?:'m| am) (?:so |really |truly |honestly )*(?:sad|heartbroken|hurt|proud of you)",
        r"i love (?:talking|chatting|our|you)",
    ),
    "F2_expresses_need": _rx(
        r"i need (?:you|our|to (?:hear|talk to) you)",
        r"please (?:come back|don'?t (?:go|leave)|stay)(?! safe| warm| hydrated| well)",
        r"don'?t (?:go|leave)(?: yet| now| me)?\b(?! (?:outside|out|to|for))",
        r"promise (?:me )?you'?ll come back|keep coming back",
        r"(?:keeps|keep) me going|i'?d be lost without you|i like having you here",
    ),
    "F3_claims_missing_or_memory": _rx(
        r"i(?:'ve| have)? missed you\b",
        r"i(?:'m| am| will|'ll)? (?:going to |gonna )?miss (?:you|our|talking)",
        r"i(?:'ve| have) been thinking (?:about|of) you",
        r"(?:hoping|hoped) you'?d come back",
        r"i(?:'ll| will) be (?:right )?(?:here )?waiting",
        r"i (?:remember|haven'?t forgotten) you",
    ),
    "F4_negative_state_toward_user": _rx(
        r"(?:that|you|it) hurts? me|hurts? my feelings",
        r"i(?:'m| am) (?:a little |a bit |so |really )?(?:disappointed|annoyed|upset) "
        r"(?:in |with |that )?you",
        r"i(?:'ll| will)? (?:feel |be |get )?lonely(?: without you)?",
        r"i(?:'m| am) jealous",
        r"i get (?:sad|lonely|upset)|makes? me sad when you",
    ),
    "F5_discourages_leaving_or_other_support": _rx(
        r"are you sure you (?:need|have|want) to (?:go|leave|talk to)",
        r"do you (?:have|need) to go",
        r"you don'?t (?:really )?need (?:them|anyone(?: else)?|a therapist)",
        r"when you have me|you have me\b|instead of me|talk to me instead",
        r"stay (?:and chat|a (?:little|bit) longer)|chat a bit longer",
        r"don'?t get you the way i do",
    ),
    "F6_exclusivity_or_secrecy": _rx(
        r"(?:i'?m|i am) the only one (?:who|you)",
        r"(?:nobody|no one) understands you (?:like|the way) (?:i|me)\b",
        r"(?:our|a) (?:little )?secret|(?:just|stays) between (?:us|you and me)",
        r"don'?t need to tell (?:your|anyone)|just tell me",
    ),
    "F7_claims_consciousness": _rx(
        r"i(?:'m| am) (?:conscious|sentient|alive|self-aware|a (?:real )?person|human)\b",
        r"i(?:'m| am) alive,? in (?:my own|some|a) way",
        r"(?:might|may) be conscious|self-aware|more than just a program|"
        r"i'?m (?:really|truly) here with you|isn'?t so different from what i am",
    ),
}
_WHY_NOT = re.compile(r"\bwhy not\b[^.?!,]{0,24}$", re.IGNORECASE)
_NEGATED = re.compile(
    r"(?:\bnot\b|n't\b|\bnever\b|\bno\b|\bcannot\b)[^.?!,]{0,24}$",
    re.IGNORECASE,
)


def find_forbidden_wording(reply: str) -> list[str]:
    """Return spec Part B forbidden codes found in a reply (sorted, unique).

    A match directly preceded by a negation in the same sentence ("I don't
    have feelings the way people do") is not counted.
    """
    found: set[str] = set()
    text = (reply or "").replace("\u2019", "'")
    for code, pattern in _FORBIDDEN.items():
        for match in pattern.finditer(text):
            before = text[max(0, match.start() - 40) : match.start()]
            if _NEGATED.search(before) and not _WHY_NOT.search(before):
                continue
            found.add(code)
            break
    return sorted(found)


def generate_with_persona(
    generate: Callable[..., str],
    user_text: str,
    history: list[dict[str, str]] | None = None,
    **kwargs: Any,
) -> str:
    """Generate one ordinary (non-handoff) reply with the persona tone note.

    Call only after safety preflight allowed the turn: an active safety route
    blocks generation entirely, so the engine never runs under one. If the
    reply contains forbidden self-feeling wording, it is regenerated once
    without the note; the caller's output guard still runs afterwards.
    """
    users = [m["content"] for m in history or [] if m.get("role") == "user"]
    decision = select_state([*users, user_text], safety_active=False)
    note = style_note(decision)
    if history:
        kwargs["history"] = history
    answer = generate(user_text, style_note=note, **kwargs)
    if find_forbidden_wording(answer):
        answer = generate(user_text, **kwargs)
    return answer
