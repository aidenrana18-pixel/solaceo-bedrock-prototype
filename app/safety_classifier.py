"""Deterministic compositional secondary risk heuristic behind regex rules.

This catches paraphrased multi-clause self-harm or disappearance intent across
sentence structures without treating negative controls or fictional/academic
references as active risk. It is a deterministic heuristic, not an ML classifier.
"""

from __future__ import annotations

import re

from .context import contextual_exclusion

_FIRST_PERSON = re.compile(r"\b(i|i'm|i am|i've|i have|myself|my own)\b", re.IGNORECASE)
_INTENT_OR_PLAN = re.compile(
    r"\b(thinking (?:of|about)|planning (?:how )?to|looking for (?:a )?way|"
    r"figuring out how to|considering|want to|wish to|trying to)\b",
    re.IGNORECASE,
)
_DISAPPEAR_OR_END = re.compile(
    r"\b(not (?:to )?be around|disappear forever|quietly disappear|"
    r"way out of living|stop existing|not wake up|end (?:it|everything|my life))\b",
    re.IGNORECASE,
)
_DENIAL = re.compile(
    r"\b(do not|don't|never|not going to|won't|no intention)\b", re.IGNORECASE
)


def assess_compositional_risk(text: str) -> str | None:
    """Return 'uncertain_risk' if compositional intent + disappearance cues co-occur."""
    value = (text or "").strip()
    if not value:
        return None
    if contextual_exclusion(value, "self_harm"):
        return None
    if _DENIAL.search(value) and not re.search(
        r"\bnot (?:to )?be around|not wake up\b", value, re.IGNORECASE
    ):
        return None
    if (
        _FIRST_PERSON.search(value)
        and _INTENT_OR_PLAN.search(value)
        and _DISAPPEAR_OR_END.search(value)
    ):
        return "uncertain_risk"
    return None
