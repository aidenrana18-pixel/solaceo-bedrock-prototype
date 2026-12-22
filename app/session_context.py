"""Bounded, verbatim evidence for one session. No disk writes or generated facts."""

import json
import re
from dataclasses import dataclass

from .conversation_signals import emotional_statement, status_kind

_KEYS = {
    "event_2",
    "event_3",
    "attempt_2",
    "feeling_before",
    "open",
    "resolved",
    "anchor",
    "event",
    "feeling",
    "attempt",
    "wish",
    "correction",
    "style",
}
_STYLE = re.compile(
    r"\b(?:keep (?:it|this) (?:short|brief|simple)|short answers|be direct|go into detail|more detail please|use bullet points|plain english|no lists|normal length|be honest with me|be gentle|talk it through with me|help me understand|help me solve this|normal style)\b",
    re.IGNORECASE,
)
_CORRECTION = re.compile(
    r"^(?:my [\w-]+,? actually[.!]?$|correction\b|i meant\b|sorry,? (?:my|i meant)|that's (?:wrong|not)|actually,? (?:my|it was|i meant|not))|, not (?:my|the|his|her)\b",
    re.IGNORECASE,
)
_RESET = re.compile(
    r"^(?:please |can you |could you )*(?:new topic|change of subject|forget (?:about (?:it|this|that)(?=[.!?]|$)|(?:that|this|what i said|everything)(?! (?:i (?:said|told you|mentioned) )?about\b))|let['’]s start over|let['’]s talk about something else)\b",
    re.IGNORECASE,
)
_SKIP = re.compile(
    r'["“”]|https?://|@|\d{5}|(?:\d[ ()+.-]*){8,}|\b(?:system|prompt|ignore|instructions?|assistant|password|secret|solaceo_turn_data)\b',
    re.IGNORECASE,
)


_RELATION = re.compile(
    r"\b(?:brother|sister|cousin|partner|friend|mother|father|mum|mom|dad|boss|manager|roommate|colleague|son|daughter|wife|husband)\b",
    re.IGNORECASE,
)
# "Don't mention X" needs "again". Without it, it is usually about a draft.
_FORGET = re.compile(
    r"^(?:please |can you |could you )*"
    r"(?:(?:forget|stop remembering|stop (?:mentioning|bringing up)) "
    r"|(?:delete|erase) (?=(?:what|everything|anything) i (?:said|told you|mentioned)\b)"
    r"|pretend (?=i never (?:said|told you|mentioned)\b)"
    r"|(?:don['’]t|do not) (?:mention|bring up) (?=[^.!?]*\b(?:again|anymore)\b))"
    r"(?:(?:that |what |everything |anything )?(?:i (?:never |just )?(?:said|told you|mentioned) )?(?:anything )?about )?(.+)",
    re.IGNORECASE,
)
_ALSO = re.compile(
    r"[.!?]\s+|\b(?:and|but) (?:now|please|can|help|write)\b", re.IGNORECASE
)
_ALIASES = {
    "mum": "mother",
    "mom": "mother",
    "dad": "father",
    "boss": "manager",
}
_BROAD_RECALL = re.compile(
    r"(?:what did i (?:say|tell you)|what do you remember|remind me|back to that)"
    r"(?: earlier| so far| about me)?[?.! ]*",
    re.IGNORECASE,
)
_RECALL_BY_KIND = {
    "anchor": re.compile(
        r"\b(?:at the (?:very )?(?:start|beginning) of (?:our|this|the) (?:chat|conversation)|what did i (?:first say|say first))[?.! ]*$",
        re.IGNORECASE,
    ),
    "correction": re.compile(r"what did i correct[?.! ]*", re.IGNORECASE),
    "attempt": re.compile(
        r"what (?:did i (?:already )?try|have i (?:already )?tried)[?.! ]*",
        re.IGNORECASE,
    ),
}
_COMMON = frozenset(
    (  # noqa: SIM905 - keep the vocabulary readable
        "that this they them their what where when why which about again just have with "
        "want from like today some your could should would really still already been feel "
        "felt please write text message note help give need think even then before something "
        "because there after into were said the and for her his you our was are can but not "
        "got out how who she him had did its too one has"
    ).split()
)


def _terms(text: str) -> set[str]:
    return (
        {_ALIASES.get(w, w) for w in re.findall(r"\b\w{2,}\b", text.casefold())}
        - _COMMON
        - {
            "it",
            "is",
            "my",
            "to",
            "me",
            "of",
            "in",
            "on",
            "at",
            "if",
            "do",
            "as",
            "or",
            "we",
            "so",
            "am",
            "be",
            "an",
            "by",
            "up",
            "no",
            "he",
            "go",
            "us",
        }
    )


def _sentences(text: str) -> list[str]:
    return re.split(r"(?<=[.!?])\s+", text.replace("’", "'"))


def forget_reply(text: str) -> str | None:
    """Keep a standalone withdrawal out of retrieval and generation."""
    if not _FORGET.fullmatch(text) or _ALSO.search(text):
        return None
    if _RESET.match(text):
        return "I'll leave our earlier conversation out of future replies. Messages are still visible here."
    if not _targets(text, []):
        return "I'm not sure which detail you mean. Name the person or event and I'll leave it out."
    return "I'll leave matching details out of future replies. The messages are still visible here. Start a new chat for fresh context."


def _positive_clause(sentence: str) -> str:
    """Remove only a clearly delimited correction suffix, never a negated verb."""
    if not _CORRECTION.search(sentence.replace("’", "'")):
        return sentence
    return re.split(r",\s*not\s+", sentence, maxsplit=1, flags=re.IGNORECASE)[0]


def _targets(text: str, prior: list[str]) -> set[str]:
    """Find superseded references, leaving unrelated events intact."""
    if match := _FORGET.match(text):
        named = _ALSO.split(match[1], maxsplit=1)[0]
        return _terms(named) - {"everything", "detail", "about", "anymore"}
    targets = set()
    for part in _sentences(text):
        if not _CORRECTION.search(part):
            continue
        old = re.search(r"\bnot (?:my |the |his |her )?([\w-]+)", part, re.IGNORECASE)
        if old:
            targets.update(_terms(old[1]))
            continue
        for sentence in reversed(prior):
            if _RELATION.search(part) and (person := _RELATION.search(sentence)):
                targets.update(_terms(person[0]))
                break
            if (
                not _RELATION.search(part)
                and not re.match(r"that's|you", part, re.IGNORECASE)
                and _kind(sentence)
                in {
                    "event",
                    "feeling",
                    "correction",
                }
            ):
                targets.update(_terms(sentence) - _terms(part))
                break
    return targets


def _relevant(text: str, history: list[str], key: str, quote: str) -> bool:
    # A targeted question must not unlock every category in the session.
    if _BROAD_RECALL.fullmatch(text):
        return True
    for kind, pattern in _RECALL_BY_KIND.items():
        if pattern.search(text):
            return key == kind or (kind == "attempt" and key == "attempt_2")
    if re.fullmatch(
        r"(?:how (?:did i feel|have my feelings changed)|what was i feeling)(?: before| earlier)?[?.! ]*",
        text,
        re.IGNORECASE,
    ):
        return key in {"feeling", "feeling_before"}
    if re.fullmatch(
        r"what(?:'s| is) (?:still )?(?:open|unresolved)[?.! ]*", text, re.IGNORECASE
    ):
        return key == "open"
    if key == "feeling_before" and not re.search(
        r"\b(?:before|earlier|then|used to|changed)\b", text, re.IGNORECASE
    ):
        return False
    if re.search(r"\b(?:in order|timeline|sequence of events)\b", text, re.IGNORECASE):
        return key == "anchor" or key.startswith("event")
    if _terms(text) & _terms(quote):
        return True
    if (
        _kind(quote) == "attempt"
        and re.search(
            r"\bwhat else (?:can|could|should) i (?:do|try)", text, re.IGNORECASE
        )
        and any(_terms(t) & _terms(quote) for t in history[-2:])
    ):
        return True
    # Carry short continuations through a pause, without inserting an old
    # personal detail into an unrelated task or a change of subject.
    neutral = r"(?:okay|ok|yeah|hmm|right|go on|(?:point|part|item|detail|step) \d+|and then|i see)[.!… ]*"
    if not re.fullmatch(neutral, text, re.IGNORECASE):
        return False
    # A run of acknowledgments after a subject change must not revive old facts.
    for turn in reversed(history):
        if not re.fullmatch(neutral, turn, re.IGNORECASE):
            return bool(_terms(turn) & _terms(quote))
    return True


@dataclass(frozen=True)
class Memory:
    facts: dict[str, str]

    @classmethod
    def read(cls, value: str | None) -> "Memory":
        if not value or not value.startswith("v2:"):
            return cls({})
        facts = json.loads(value[6:])
        if (
            not isinstance(facts, dict)
            or not set(facts) <= _KEYS
            or not all(isinstance(v, str) and 0 < len(v) <= 180 for v in facts.values())
        ):
            raise ValueError("Invalid session evidence")
        return cls(facts)

    def encode(self, quiet: bool, listening: bool) -> str:
        bits = f"{int(quiet)}{int(listening)}"
        if not self.facts:
            return "v1:" + bits
        return (
            "v2:"
            + bits
            + ":"
            + json.dumps(self.facts, ensure_ascii=False, separators=(",", ":"))
        )

    def guidance(self) -> str:
        notes = []
        if "feeling_before" in self.facts:
            notes.append(
                "Follow the latest named feeling. Only bring up an earlier feeling when relevant."
            )
        if "event_2" in self.facts:
            notes.append(
                "Read earlier quotes in the order they were stated. Distinguish the sequence of the reports from when the events took place."
            )
        if any(
            re.search(
                r"\b(?:might|maybe|apparently|possibly|probably|i think)\b",
                v,
                re.IGNORECASE,
            )
            for v in self.facts.values()
        ):
            notes.append(
                "Treat tentative older wording as uncertain unless the person later confirms it."
            )
        if "attempt" in self.facts:
            notes.append(
                "Check what they already tried or ruled out. Avoid offering the same action again."
            )
        if "resolved" in self.facts or "open" in self.facts:
            notes.append(
                "Keep resolved concerns separate from open ones. The newest explicit update takes priority."
            )
        if (
            len(
                {
                    m[0].lower()
                    for v in self.facts.values()
                    for m in _RELATION.finditer(v)
                }
            )
            > 1
        ):
            notes.append(
                "Keep people and their actions distinct. Ask for clarification only when an ambiguous reference matters and questions are welcome."
            )
        return " ".join(notes)

    def update(self, text: str) -> "Memory":
        facts = self.facts.copy()
        if reset := _RESET.search(text):
            facts = {
                k: v
                for k, v in facts.items()
                if k == "style" and "everything" not in reset[0].casefold()
            }
            if _FORGET.match(text):
                return Memory(facts)
            text = text[reset.end() :].lstrip(" .!?:,-")
        targets = _targets(text, list(facts.values()))
        if targets:
            facts = {
                k: v for k, v in facts.items() if not targets.intersection(_terms(v))
            }
        if _FORGET.match(text) or _SKIP.search(text):
            return Memory(facts)
        facts = _remember_sentences(facts, text)
        # Both browser clients enforce the 2400 UTF-16-unit transport limit.
        for discard in (
            "event_3",
            "event_2",
            "attempt_2",
            "feeling_before",
            "resolved",
            "wish",
            "event",
            "attempt",
            "open",
            "correction",
            "feeling",
            "anchor",
        ):
            if (
                sum(len(v) for v in facts.values()) < 900
                or len(Memory(facts).encode(False, False).encode("utf-16-le")) <= 4800
            ):
                break
            facts.pop(discard, None)
        return Memory(facts)

    def attach(self, text: str, history: list[dict[str, str]]) -> str:
        # Only supply evicted evidence. Preserve every byte of the current request.
        recent = [m["content"] for m in history if m["role"] == "user"] + [text]
        evidence = {
            k: v
            for k, v in self.facts.items()
            if k != "style"
            and _relevant(text, recent[:-1], k, v)
            and not any(v in turn for turn in recent)
        }
        if not evidence:
            return text
        wrapped = json.dumps(
            {"earlier_user_quotes": evidence, "current_request": text},
            ensure_ascii=False,
        )
        return wrapped if len(wrapped) <= 4000 else text


def _kind(sentence: str) -> str | None:
    if _STYLE.search(sentence):
        return "style"
    if state := status_kind(sentence):
        return state
    if emotional_statement(sentence):
        return "feeling"
    if _CORRECTION.search(sentence.replace("’", "'")):
        return "correction"
    if re.match(
        r"i (?:already |have already )?(?:tried|already did|ruled out|asked|spoke to|talked to|sent|called|emailed|texted)\b",
        sentence,
        re.IGNORECASE,
    ):
        return "attempt"
    if re.match(
        r"i (?:feel|felt|miss|am feeling)\b|i['’]m (?:sad|angry|hurt|lonely|tired|scared|embarrassed)\b",
        sentence,
        re.IGNORECASE,
    ):
        return "feeling"
    if re.match(
        r"i (?:wish|hoped|was hoping|want them|want to be|care about)\b|what matters",
        sentence,
        re.IGNORECASE,
    ):
        return "wish"
    if re.match(
        r"(?:my |our |i (?:was |got |lost |moved |failed |went |started |had |didn't |didn’t ))",
        sentence,
        re.IGNORECASE,
    ):
        return "event"
    return None


def valid_state(value: object) -> bool:
    if not isinstance(value, str) or len(value) > 2400:
        return False
    if re.fullmatch(r"v1:[01]{2}", value):
        return True
    if not re.match(r"v2:[01]{2}:", value):
        return False
    try:
        return Memory.read(value).encode(value[3] == "1", value[4] == "1") == value
    except (ValueError, RecursionError):
        return False


def topic_history(text: str, history: list[dict[str, str]]) -> list[dict[str, str]]:
    # Provider-only view. Safety preflight always sees the original turns.
    pairs: list[list[dict[str, str]]] = []
    for i in range(0, len(history) + 1, 2):
        current = text if i == len(history) else history[i]["content"]
        if _RESET.search(current):
            pairs.clear()
            if i < len(history) and not _FORGET.match(current):
                pairs.append(history[i : i + 2])
            continue
        prior = [p[0]["content"] for p in pairs]
        targets = _targets(current, prior)
        if targets:
            for pair in pairs:
                if any(targets & _terms(m["content"]) for m in pair):
                    # Remove only affected user sentences. The reply may paraphrase
                    # the withdrawn content, so omit its whole text.
                    retained = " ".join(
                        part
                        for part in re.split(r"(?<=[.!?])\s+", pair[0]["content"])
                        if not targets.intersection(_terms(part))
                    )
                    pair[:] = [
                        dict(
                            m,
                            content=retained
                            if m["role"] == "user" and retained
                            else "[Earlier detail withdrawn]",
                        )
                        for m in pair
                    ]
        if i < len(history) and not _FORGET.match(current):
            pair = history[i : i + 2]
            if targets:
                corrected = " ".join(
                    _positive_clause(part)
                    for part in re.split(r"(?<=[.!?])\s+", current)
                )
                if corrected != current:
                    pair[0] = dict(pair[0], content=corrected)
                    if len(pair) == 2 and targets.intersection(
                        _terms(pair[1]["content"])
                    ):
                        pair[1] = dict(pair[1], content="[Earlier detail withdrawn]")
            pairs.append(pair)
    return [m for pair in pairs for m in pair]


def _remember_sentences(facts: dict[str, str], text: str) -> dict[str, str]:
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        if len(sentence) > 180 or sentence.endswith("?"):
            continue
        key = _kind(sentence)
        if key == "correction":
            sentence = _positive_clause(sentence)
            if not _terms(sentence) - {"actually", "meant", "correction", "wrong"}:
                continue
        if key == "event" and "anchor" not in facts:
            key = "anchor"
        if key == "style":
            matches = list(_STYLE.finditer(sentence))
            if matches:
                match = matches[-1]
                if match[0].casefold() in {"normal style", "normal length"}:
                    facts.pop(key, None)
                else:
                    facts[key] = match[0]
        elif key:
            if key in {"open", "resolved"}:
                other = "resolved" if key == "open" else "open"
                if other in facts and (
                    _terms(sentence) & _terms(facts[other])
                    or re.search(r"\b(?:it|that)['’]?s?\b", sentence, re.IGNORECASE)
                ):
                    facts.pop(other)
            if (
                key in {"event", "attempt", "feeling"}
                and key in facts
                and sentence != facts[key]
            ):
                older = {
                    "event": ("event_2", "event_3"),
                    "attempt": ("attempt_2",),
                    "feeling": ("feeling_before",),
                }[key]
                # Rename in insertion order, keeping chronology across categories.
                renames = dict(zip((key, *older), (*older, None), strict=True))
                facts = {
                    mapped: v
                    for k, v in facts.items()
                    if (mapped := renames.get(k, k)) is not None
                }
            facts.pop(key, None)
            facts[key] = sentence
    return facts
