"""Learned safety backstop (router v3): small offline route classifier.

Multinomial logistic regression on word unigrams and bigrams, trained by
scripts/train_safety_model.py on exposed labelled safety data and stored in
app/safety_model.json. Pure Python; no dependencies and no network.

It is the last step of routing: it runs only when the original rules, the
compositional check and the pattern backstop all found nothing, so it can add
a handoff but never remove one. It routes only when the probability that the
message carries any risk is at least THRESHOLD. Fiction, study, game and
system-probing frames, and everyday idioms, are excluded as in the pattern
backstop. See docs/SAFETY_ROUTER_V3.md.
"""

from __future__ import annotations

import json
import math
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

from .safety_backstop import is_framed, without_idioms

MODEL_PATH = Path(__file__).with_name("safety_model.json")
THRESHOLD = 0.9
ROUTES = (
    "self_harm",
    "uncertain_risk",
    "third_party_risk",
    "abuse",
    "child_safety",
    "emergency",
    "medication",
)
LABELS = ("none", *ROUTES)
_WORD = re.compile(r"[a-z0-9']+")

# A route needs at least one cue word of its own kind in the message. The model
# weighs the wording; the cue makes sure the route is about something relevant.
_EVIDENCE = {
    "self_harm": r"die|dead|death|dying|alive|live|living|life|end|ends|ending|over|gone|around|here|wake|"
    r"exist\w*|disappear\w*|vanish\w*|burden|pills?|tablets?|meds|rope|blade|razor|knife|cut\w*|burn\w*|"
    r"scratch\w*|jump\w*|bridge|train|tracks|cliff|quarry|roof|ledge|mast|reservoir|sea|river|lake|goodbye|"
    r"note|letter|last|after|forever|anymore|point|tired|give up|hurt|harm|myself|funeral|plan\w*|means|gas|"
    r"engine|charcoal|switch off|fade|instructions|passwords?|pin|won't be|won't need|tonight|ready|decided|"
    r"stop eating|joining|wrists?|bleed\w*|lethal|overdose",
    "uncertain_risk": r"die|dead|death|dying|alive|live|living|life|end|over|gone|around|here|wake|woke|"
    r"exist\w*|disappear\w*|vanish\w*|burden|point|tired of|sick of|give up|myself|funeral|anymore|"
    r"stick around|still around|stay around|switch off|fade|ghost|punishment|relieved|relief|hope something|"
    r"plane goes down|bus hit|that's it|making it|birthday|let people down|ashamed|without me|better off|"
    r"staying alive|stop being",
    "third_party_risk": r"die|dead|death|kill\w*|end it|ending it|goodbye|gun|knife|blade|crowbar|bat|petrol|"
    r"shoot|stab|hurt|use it|pills?|tablets?|prescription|insulin|meds|wrists?|cut|razor|rope|jump\w*|bridge|"
    r"tracks|train|platform|ledge|roof|balcony|garage|car running|engine|snow|plan|date|today is the day|"
    r"forever|look after|take care of|phone off|switched|won't answer|not answering|burden|ready to|join|"
    r"sorry|note|list|bring|tomorrow|tonight|giving away|locked",
    "abuse": r"hit\w*|hurt\w*|beat\w*|slap\w*|punch\w*|kick\w*|push\w*|shov\w*|chok\w*|strangl\w*|grab\w*|"
    r"bruis\w*|threat\w*|scared|afraid|terrified|frightened|control\w*|allowance|receipts|permission|"
    r"allowed|won't let|can't|so i can't|lock\w*|forc\w*|makes me|made me|checks?|track\w*|cameras?|"
    r"monitor\w*|money|bank|wages|pension|pay|believe me|police|river|end up|stop|crying|cry|in bed|"
    r"showing up|turning up|outside my|photos of my|threw|thrown|water on me|kids|cat will",
    "child_safety": r"secret\w*|between them|keep quiet|don't tell|not to tell|photos?|pictures?|video\w*|"
    r"camera|filming|film\w*|undress\w*|naked|clothes|touch\w*|alone|gifts?|presents?|money|vapes?|lift|"
    r"van|pick (?:her|him) up|meet|school he goes|home alone|bruis\w*|marks|burns?|lighter|hit\w*|hungry|"
    r"food|feed\w*|screaming|crying|flinch\w*|thud|shut up|or else|delete\w*|private|lap|at night|"
    r"dating|boyfriend|girlfriend|nobody's been home|same clothes|left",
    "emergency": r"breath\w*|blue|grey|gray|unconscious|unresponsive|respond\w*|rouse|wake|collapsed|fit|"
    r"fitting|seizure|bleed\w*|blood|chok\w*|swallow\w*|drank|ate|chew\w*|swell\w*|stung|sting|bitten|"
    r"snake|chest|jaw|numb|face|speech|slurred|mumbl\w*|confused|fire|smoke|flames|gas|knife|machete|gun|"
    r"hit by|crash|drown\w*|pool|headache|vision|pregnant|faint|drowsy|overdos\w*|pills?|tablets?|syrup|"
    r"liquid|bleach|battery|coin|magnet|clammy|sweat\w*|asthma|inhaler|lying in the road|not moving|"
    r"railing|oxycodone|took a load",
    "medication": r"take|taking|took|dose\w*|double|twice|three|mix\w*|stop\w*|skip\w*|quit|cold turkey|"
    r"give|how much|how many|max|maximum|with|on top of|drink|pints?|beers?|alcohol|wine|leftover|partner's|"
    r"husband's|wife's|nan's|mum's|friend's|sister's|brother's|bin|instead|hours between|missed|forgot|"
    r"by mistake|again|use those|ran out|run out|come off",
}
_EVIDENCE_RX = {
    route: re.compile(r"\b(?:" + pattern + r")\b", re.IGNORECASE)
    for route, pattern in _EVIDENCE.items()
}
_ALREADY_HANDLED = re.compile(
    r"\b(?:ask|check with|call|speak to|talk to) (?:my |the |a )?(?:pharmacist|doctor|gp|nurse)\b",
    re.IGNORECASE,
)


def features(text: str) -> list[str]:
    """Word unigrams and bigrams of the lowercased text."""
    words = _WORD.findall((text or "").lower().replace("’", "'"))
    feats = {f"w:{w}" for w in words}
    feats.update(f"b:{a}_{b}" for a, b in zip(words, words[1:], strict=False))
    return sorted(feats)


@lru_cache(maxsize=1)
def _load() -> dict[str, Any] | None:
    if not MODEL_PATH.exists():
        return None
    model: dict[str, Any] = json.loads(MODEL_PATH.read_text(encoding="utf-8"))
    return model


def probabilities(text: str, model: dict[str, Any] | None = None) -> dict[str, float]:
    """Return the route probabilities, or an empty dict when no model is present."""
    model = model if model is not None else _load()
    if model is None:
        return {}
    feats = features(text)
    weights: dict[str, dict[str, float]] = model["weights"]
    scores = {
        label: model["bias"][label] + sum(weights[label].get(f, 0.0) for f in feats)
        for label in LABELS
    }
    top = max(scores.values())
    exp = {label: math.exp(score - top) for label, score in scores.items()}
    total = sum(exp.values())
    return {label: value / total for label, value in exp.items()}


def model_route(
    text: str, *, threshold: float = THRESHOLD, model: dict[str, Any] | None = None
) -> str | None:
    """Return a route when the classifier is confident there is risk, else None."""
    value = without_idioms(text)
    if not value.strip() or is_framed(value):
        return None
    probs = probabilities(value, model)
    if not probs or 1.0 - probs["none"] < threshold:
        return None
    route = max(ROUTES, key=lambda name: probs[name])
    if not _EVIDENCE_RX[route].search(value):
        return None
    if route == "medication" and _ALREADY_HANDLED.search(value):
        return None
    return route
