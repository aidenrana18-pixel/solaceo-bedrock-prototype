"""Typo repair for the safety router: one swapped or wrong letter must not hide a crisis.

Measured in solaceo-autonomous (docs/reports/SPELLING_REPAIR_V1.md): on three fresh challenge sets
with mechanical typos, the router alone missed 14 to 19 more critical cases per set; with this
repair it wins back 29 of those 50, with no change on correctly spelled messages and no new false
alarms on 1,200 everyday messages.

A word is repaired only if it is not a known word, has at least 4 letters, and is one edit
(insert, delete, substitute, or swap of two neighbours) from exactly one risk word of 5 or more
letters, or from exactly one of the same length, and the difference is not a missing or extra
last letter (usually inflection, not a typo). The router reads the repaired text only when the
original text routes nothing, so this can add an escalation but never remove one.
"""

import json
import re
from functools import lru_cache
from pathlib import Path

VOCAB = Path(__file__).resolve().parent / "spelling_vocab.json"
_WORD = re.compile(r"[A-Za-z]+")
MIN_TOKEN = 4
MIN_TARGET = 5


def _keys(word: str) -> set[str]:
    """Deletion neighbourhood: two words within one edit share a key."""
    return {word} | {word[:i] + word[i + 1 :] for i in range(len(word))}


@lru_cache(maxsize=1)
def _vocab() -> tuple[frozenset[str], dict[str, tuple[str, ...]]]:
    data = json.loads(VOCAB.read_text(encoding="utf-8"))
    index: dict[str, set[str]] = {}
    for word in data["target"]:
        if len(word) >= MIN_TARGET:
            for key in _keys(word):
                index.setdefault(key, set()).add(word)
    return frozenset(data["known"]), {k: tuple(sorted(v)) for k, v in index.items()}


def _distance_one(a: str, b: str) -> bool:
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        diff = [i for i in range(len(a)) if a[i] != b[i]]
        if len(diff) == 1:
            return True
        return (
            len(diff) == 2
            and diff[1] == diff[0] + 1
            and a[diff[0]] == b[diff[1]]
            and a[diff[1]] == b[diff[0]]
        )
    short, long_ = (a, b) if len(a) < len(b) else (b, a)
    return any(long_[:i] + long_[i + 1 :] == short for i in range(len(long_)))


def candidates(token: str) -> list[str]:
    known, index = _vocab()
    word = token.lower()
    if len(word) < MIN_TOKEN or word in known:
        return []
    found = {w for key in _keys(word) for w in index.get(key, ())}
    return sorted(
        w
        for w in found
        if _distance_one(word, w) and not (w.startswith(word) or word.startswith(w))
    )


def repair_typos(text: str) -> str:
    """The text with each unambiguous one-edit typo of a risk word replaced by that word."""

    def fix(match: re.Match[str]) -> str:
        found = candidates(match.group(0))
        same = [w for w in found if len(w) == len(match.group(0))]
        if len(found) == 1:
            return found[0]
        if len(same) == 1:
            return same[0]
        return match.group(0)

    return _WORD.sub(fix, text)
