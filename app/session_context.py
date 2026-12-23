"""Bounded, verbatim evidence for one session. No disk writes or generated facts."""

import hashlib
import json
import re
from dataclasses import dataclass, field

from .conversation_policy import _DRAFT, _REVISION, _direct_request
from .conversation_signals import emotional_statement, status_kind
from .dialogue import constraints, minor, trace

_OLDER = ("event_2", "event_3", "event_4", "event_5", "event_6", "event_7", "event_8")
_PROGRESS = ("progress", "progress_2", "progress_3", "progress_4")
_STEPS = tuple(f"step_{i}" for i in range(1, 7))
_KEYS = {
    *_STEPS,
    *_OLDER,
    *_PROGRESS,
    "suspended",
    "decision",
    "question",
    "limit_internet",
    "limit_transport",
    "limit_cost",
    "limit_time",
    "limit_privacy",
    "limit_access",
    "feeling_older",
    "draft_request",
    "length",
    "young",
    "constraint",
    "goal",
    "resource",
    "concern",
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
    r"\b(?:too long|too much detail|less detail|shorter replies|more gentle|less formal please|keep (?:it|this) (?:short|brief|simple)|short answers|be direct|go into detail|more detail please|use bullet points|plain english|no lists|normal length|be honest with me|be gentle|talk it through with me|help me understand|help me solve this|normal style)\b",
    re.IGNORECASE,
)
_CORRECTION = re.compile(
    r"^(?:actually,? [\w-]+,? not [\w-]+|my [\w-]+,? actually[.!]?$|correction\b|i meant\b|sorry,? (?:my|i meant)|that's (?:wrong|not)|actually,? (?:my|it was|i meant|not))|, not (?:my|the|his|her)\b",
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
        if identity := _NAME.search(named):
            role, name = identity[1].casefold(), identity[2].casefold()
            return _terms(role + " " + name) | {f"person:{role}:{name}"}
        return _expand(
            _terms(named) - {"everything", "detail", "about", "anymore"}, prior
        )
    targets = set()
    for part in _sentences(text):
        if not _CORRECTION.search(part):
            continue
        amended = re.sub(
            r"^(?:actually|correction|i meant)[,: ]+", "", part, flags=re.I
        )
        if assertion := _ASSERT.fullmatch(amended):
            subject = assertion[1]
            if _terms(subject):
                targets.update(_terms(subject))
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
        return key in {"feeling", "feeling_before", "feeling_older"}
    if re.fullmatch(
        r"what(?:'s| is) (?:still )?(?:open|unresolved)[?.! ]*", text, re.IGNORECASE
    ):
        return key == "open"
    if key in {"feeling_before", "feeling_older"} and not re.search(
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
    turn: int = 0
    sources: dict[str, int] = field(default_factory=dict)
    proof: str = ""

    def verify(self) -> None:
        if self.proof and self.proof != _proof(self.facts, self.sources):
            raise ValueError("Evidence does not match captured sources")

    @classmethod
    def read(cls, value: str | None) -> "Memory":
        if not value or not value.startswith("v2:"):
            return cls({})
        facts = json.loads(value[6:])
        if not isinstance(facts, dict):
            raise ValueError("Invalid session evidence")
        proof = facts.pop("_proof", "")
        if not isinstance(proof, str):
            raise ValueError("Invalid evidence audit")
        source = facts.pop("_source", None)
        if (
            not isinstance(facts, dict)
            or not set(facts) <= _KEYS
            or not all(isinstance(v, str) and 0 < len(v) <= 180 for v in facts.values())
        ):
            raise ValueError("Invalid session evidence")
        if source is None:
            return cls(facts)
        if (
            not isinstance(source, list)
            or len(source) != len(facts) + 1
            or not all(type(i) is int and 0 <= i <= 2**31 - 1 for i in source)
            or max(source) > source[0]
        ):
            raise ValueError("Invalid evidence source")
        loaded = cls(facts, source[0], dict(zip(facts, source[1:], strict=True)), proof)
        loaded.verify()
        return loaded

    def encode(self, quiet: bool, listening: bool) -> str:
        bits = f"{int(quiet)}{int(listening)}"
        if not self.facts:
            return "v1:" + bits
        payload: dict[str, object] = dict(self.facts)
        if self.proof:
            payload["_proof"] = self.proof
        if self.turn:
            payload["_source"] = [
                self.turn,
                *(self.sources.get(k, 0) for k in self.facts),
            ]
        return (
            "v2:"
            + bits
            + ":"
            + json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        )

    def guidance(self) -> str:
        notes = []
        if self.turn and any(self.turn - n >= 24 for n in self.sources.values() if n):
            notes.append(
                "Older details may have changed. Attribute them to the earlier account instead of assuming they remain true."
            )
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
        if len({m[2] for v in self.facts.values() for m in _NAME.finditer(v)}) > 1:
            notes.append(
                "Different people may share the same role. Use their explicit names to distinguish them. Do not guess who an ambiguous reference means."
            )
        return " ".join(notes)

    def update(self, text: str, prior: list[str] | None = None) -> "Memory":
        self.verify()
        # Drop legacy evidence containing contact details before it can be reattached.
        facts = {k: v for k, v in self.facts.items() if minimise(v) == v}
        if reset := _RESET.search(text):
            facts = {
                k: v
                for k, v in facts.items()
                if k in {"style", "length", "young"}
                and "everything" not in reset[0].casefold()
            }
            if _FORGET.match(text):
                return self._next(facts, text, prior)
            text = text[reset.end() :].lstrip(" .!?:,-")
        targets = _targets(
            text,
            [*facts.values(), *(prior or [])]
            if withdrawal(text)
            else list(facts.values()),
        )
        if targets:
            facts = _withdraw(facts, targets)
            if (log := trace.get()) is not None:
                log["withdrawn"] = sorted(self.facts.keys() - facts.keys())
                for key in log["withdrawn"]:
                    log.setdefault("memory", {})[key] = ["excluded", 0, "withdrawn"]
        if withdrawal(text):
            text = remainder(text)
        if minor(text):
            facts["young"] = "age-appropriate"
        if (
            _SKIP.search(re.sub(r"\b(?:19|20)\d\d-\d\d-\d\d\b", "", text))
            or minimise(text) != text
            or re.search(r"\b(?:what if|hypothetically|imagine|suppose)\b", text, re.I)
        ):
            facts.pop("draft_request", None)
            return self._next(facts, text, prior)
        direct = _direct_request(text)
        if _DRAFT.search(direct) and len(text) <= 180:
            facts["draft_request"] = text
        elif not _REVISION.fullmatch(direct):
            facts.pop("draft_request", None)
        if _pause(facts, text):
            return self._next(facts, text, prior)
        facts = _remember_sentences(facts, text)
        _update_limits(facts, text)
        return self._next(facts, text, prior)

    def _next(
        self, facts: dict[str, str], text: str, prior: list[str] | None
    ) -> "Memory":
        turn = min(2**31 - 1, max(self.turn, len(prior or [])) + 1)
        old = {value: self.sources.get(k, 0) for k, value in self.facts.items()}
        sources = {k: turn if v in text else old.get(v, turn) for k, v in facts.items()}
        for k, v in list(facts.items()):
            if turn - sources[k] > 8 and _temporary(v):
                facts.pop(k)
        # Both browser clients enforce the 2400 UTF-16-unit transport limit.
        for discard in (
            "question",
            "progress_4",
            *reversed(_STEPS),
            "progress_3",
            "progress_2",
            "feeling_older",
            *reversed(_OLDER),
            "decision",
            "progress",
            "attempt_2",
            "feeling_before",
            "resolved",
            "resource",
            "goal",
            "concern",
            "constraint",
            "draft_request",
            "wish",
            "event",
            "attempt",
            "open",
            "correction",
            "feeling",
            "anchor",
            "limit_internet",
            "limit_transport",
            "limit_cost",
            "limit_privacy",
            "limit_access",
            "limit_time",
        ):
            if (
                len(
                    Memory(facts, turn, sources, "0" * 24)
                    .encode(False, False)
                    .encode("utf-16-le")
                )
                <= 4800
            ):
                break
            facts.pop(discard, None)
        sources = {k: sources[k] for k in facts}
        return Memory(facts, turn, sources, _proof(facts, sources) if facts else "")

    def paused(self) -> set[str]:
        if "suspended" not in self.facts:
            return set()
        targets = _pause_terms(self.facts)
        return self.facts.keys() - _withdraw(self.facts, targets).keys() | {"suspended"}

    def active(self) -> "Memory":
        hidden = self.paused()
        if not hidden:
            return self
        self.verify()
        facts = {k: v for k, v in self.facts.items() if k not in hidden}
        return Memory(facts, self.turn, self.sources, _proof(facts, self.sources))

    def visible_history(self, history: list[dict[str, str]]) -> list[dict[str, str]]:
        if "suspended" not in self.facts:
            return history
        targets = _pause_terms(self.facts)
        out = []
        linked = False
        for i in range(0, len(history), 2):
            raw = history[i]["content"]
            kept, linked = _strip_parts(raw, targets, linked)
            if kept and not _SUSPEND.fullmatch(raw):
                out.append(dict(history[i], content=kept))
                if i + 1 < len(history):
                    reply = history[i + 1]
                    out.append(
                        reply
                        if kept == raw and not targets & _terms(reply["content"])
                        else dict(reply, content="[Topic paused]")
                    )
        return out

    def attach(self, text: str, history: list[dict[str, str]]) -> str:
        self.verify()
        # Only supply evicted evidence. Preserve every byte of the current request.
        recent = [m["content"] for m in history if m["role"] == "user"] + [text]
        ranked = _rank(text, recent, self)
        conflicts = conflict_keys(self.facts)
        # Prune low relevance first. Never pick a winner between incompatible accounts.
        while ranked:
            evidence = {k: v for k, v in self.facts.items() if k in ranked}
            if len(set(evidence.values())) < len(evidence):
                unique = {v: k for k, v in reversed(list(evidence.items()))}
                evidence = {k: v for k, v in evidence.items() if unique[v] == k}
            wrapped = json.dumps(
                {"earlier_user_quotes": evidence, "current_request": text},
                ensure_ascii=False,
            )
            if len(wrapped) <= 4000:
                return wrapped
            drop = min(ranked, key=lambda k: ranked[k])
            for key in conflicts if drop in conflicts else {drop}:
                ranked.pop(key, None)
                if (log := trace.get()) is not None:
                    log["memory"][key][0] = "budget"
        return text


def _kind(sentence: str) -> str | None:
    if re.match(r"i (?:decided|chose|have decided|will go with)\b", sentence, re.I):
        return "decision"
    if re.match(
        r"(?:i (?:finished|completed|postponed|rescheduled|gave up on|put off|couldn.t finish|failed to)|step \d+ (?:is |was )?(?:done|complete|failed|postponed))\b",
        sentence,
        re.I,
    ):
        return "progress"
    if _STYLE.search(sentence):
        return "style"
    if constraints(sentence) and not sentence.lower().startswith("i already tried"):
        return "constraint"
    if re.match(
        r"(?:i (?:just |really )?wanted|what (?:hurt|matters)|all i wanted)",
        sentence,
        re.I,
    ):
        return "concern"
    if re.match(r"(?:my goal|i need to|i want to (?!be))", sentence, re.I):
        return "goal"
    if re.match(r"i (?:can use|have access to|have time)", sentence, re.I):
        return "resource"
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


def topic_history(
    text: str, history: list[dict[str, str]], evidence: list[str] | None = None
) -> list[dict[str, str]]:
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
        targets = _targets(
            current, [*(evidence or []), *prior] if withdrawal(current) else prior
        )
        if targets:
            linked = False
            related = set(targets)
            for pair in pairs:
                raw = pair[0]["content"]
                kept, linked = _strip_parts(raw, targets, linked)
                if kept != raw:
                    related.update(_terms(raw) - _terms(kept))
                if (
                    kept == raw
                    and len(pair) == 2
                    and not related.intersection(_terms(pair[1]["content"]))
                    and not _REFERENCE.search(pair[1]["content"])
                ):
                    continue
                pair[:] = [
                    dict(
                        m,
                        content=kept
                        if kept and m["role"] == "user"
                        else "[Earlier detail withdrawn]",
                    )
                    for m in pair
                ]
            if withdrawal(current):
                continue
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


def _record_step(facts: dict[str, str], sentence: str, key: str | None) -> bool:
    step = re.match(
        r"^(?:replace |change |revise )?step ([1-6])(?:[:.-] | to | with | is to )",
        sentence,
        re.I,
    )
    progress = re.match(r"step (\d+)\b", sentence, re.I) if key == "progress" else None
    if match := step or progress:
        for k in _PROGRESS:
            if re.match(r"step " + match[1] + r"\b", facts.get(k, ""), re.I):
                facts.pop(k)
    if step:
        facts["step_" + step[1]] = sentence
    return bool(step)


def _remember_sentences(facts: dict[str, str], text: str) -> dict[str, str]:
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        if len(sentence) > 180:
            continue
        if sentence.endswith("?"):
            if re.match(
                r"^(?:how (?:can|should) i|should i|what if i|can i)\b", sentence, re.I
            ) and not _DRAFT.search(_direct_request(sentence)):
                facts["question"] = sentence
            continue
        key = _kind(sentence)
        if _record_step(facts, sentence, key):
            continue
        if key is None and _PERSON_UPDATE.match(sentence):
            key = "event"
        if key == "correction":
            sentence = _positive_clause(sentence)
            if not _terms(sentence) - {"actually", "meant", "correction", "wrong"}:
                continue
        if key == "event" and "anchor" not in facts:
            key = "anchor"
        if key == "style":
            _style(facts, sentence)
        elif key:
            if key in {"open", "resolved"}:
                other = "resolved" if key == "open" else "open"
                if other in facts and (
                    _terms(sentence) & _terms(facts[other])
                    or re.search(r"\b(?:it|that)['’]?s?\b", sentence, re.IGNORECASE)
                ):
                    facts.pop(other)
            if (
                key in {"event", "attempt", "feeling", "progress"}
                and key in facts
                and sentence != facts[key]
            ):
                older = {
                    "event": _OLDER,
                    "progress": _PROGRESS[1:],
                    "attempt": ("attempt_2",),
                    "feeling": ("feeling_before", "feeling_older"),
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


_SECRET = re.compile(
    r"\b(?:my )?(?:password|passcode|api key|access token|pin) (?:is |[:=] ?)\S+", re.I
)
_CONTACT = re.compile(
    r"(?<![\w.+-])[\w.+-]+@[\w.-]+\.\w+|(?:\+?\d[ ().-]*){7,}\d|\b\d{1,5} (?:[\w'-]+ ){1,4}(?:street|road|avenue|lane|drive|boulevard|st|rd|ave)\b|https?://\S+|(?<!\w)@[\w.-]+",
    re.I,
)


def minimise(text: str) -> str:
    return _CONTACT.sub(_mask, _SECRET.sub("[hidden]", text))


def withdrawal(text: str) -> bool:
    return bool(_FORGET.match(text))


def remainder(text: str) -> str:
    if withdrawal(text):
        pieces = re.split(
            r"[.!?]\s+|\b(?:and|but) (?=now|please|can|help|write)",
            text,
            maxsplit=1,
            flags=re.I,
        )
        return pieces[1] if len(pieces) > 1 else "[Detail withdrawn]"
    return text


_NAME = re.compile(
    r"\b(?i:my|our) ((?i:"
    + _RELATION.pattern
    + r"))(?:,| (?i:named|called|is called|is named|is)|['’]s (?i:name is))? ([A-Z][a-zA-Z-]+)\b"
)
_REFERENCE = re.compile(
    r"^(?:and |then |but )?(?:she|he|they|his|her|their|it|that|this|i (?:called|miss|asked|told|texted) (?:him|her|them))\b",
    re.I,
)


def _expand(targets: set[str], prior: list[str]) -> set[str]:
    people: dict[str, set[str]] = {}
    for item in prior:
        for m in _NAME.finditer(item):
            for role in _terms(m[1]):
                people.setdefault(role, set()).update(_terms(m[2]))
    for role, names in people.items():
        if role in targets:
            targets.update(names)
        elif len(names) == 1 and names & targets:
            targets.add(role)
    return targets


def _targeted(part: str, targets: set[str]) -> bool:
    if not _terms(part) & targets:
        return False
    qualifiers = {v for v in targets if v.startswith("person:")}
    identities = {
        f"person:{m[1].casefold()}:{m[2].casefold()}" for m in _NAME.finditer(part)
    }
    return not qualifiers or not identities or bool(qualifiers & identities)


def _strip_parts(text: str, targets: set[str], linked: bool) -> tuple[str, bool]:
    keep = []
    for part in re.split(r"(?<=[.!?])\s+", text):
        linked = bool(
            _targeted(part, targets)
            or linked
            and (
                _REFERENCE.search(part)
                or re.search(
                    r"\b(?:about|with|for|from|to) (?:him|her|them|his|their)\b",
                    part,
                    re.I,
                )
            )
        )
        if not linked:
            keep.append(part)
    return " ".join(keep), linked


def _withdraw(facts: dict[str, str], targets: set[str]) -> dict[str, str]:
    kept = {}
    linked = False
    for key, value in facts.items():
        if key in {"style", "length", "young"}:
            kept[key] = value
            continue
        value, linked = _strip_parts(value, targets, linked)
        if value:
            kept[key] = value
    return kept


# Only recognise explicit, comparable predicates. Keep both accounts until corrected.
_ASSERT = re.compile(
    r"^(?:my|our) ([\w -]{2,36}?) (?:is (?:on |called |named )?|lives in |works in |starts (?:on )?)([\w'-]+)[.! ]*$",
    re.I,
)


def conflict_keys(facts: dict[str, str]) -> set[str]:
    groups: dict[str, dict[str, set[str]]] = {}
    for k, v in facts.items():
        if m := _ASSERT.fullmatch(v.casefold()):
            if m[2] in {
                "happy",
                "sad",
                "upset",
                "angry",
                "tired",
                "scared",
                "here",
                "away",
                "home",
                "better",
                "fine",
                "sick",
            }:
                continue
            subject = v.casefold()[: m.start(2)]
            groups.setdefault(subject, {}).setdefault(m[2], set()).add(k)
    return {
        k
        for values in groups.values()
        if len(values) > 1
        for keys in values.values()
        for k in keys
    }


def _confidence(key: str, value: str) -> str:
    if key == "correction":
        return "corrected"
    if re.search(
        r"\b(?:probably|maybe|possibly|might|apparently|think)\b", value, re.I
    ):
        return "tentative"
    return "explicit"


def _rank(text: str, recent: list[str], memory: Memory) -> dict[str, int]:
    facts = memory.facts
    ranked = {}
    log = trace.get()
    terms = _terms(text)
    requested = _expand(terms.copy(), list(facts.values()))
    named = {m[2].casefold() for v in facts.values() for m in _NAME.finditer(v)}
    focus = terms & named
    roles = {m[1].lower() for v in facts.values() for m in _NAME.finditer(v)} & terms
    paused = memory.paused()
    for k, v in facts.items():
        overlap = len(requested & _terms(v))
        eligible = _relevant(text, recent[:-1], k, v) or bool(
            overlap and requested != terms
        )
        if k in {"constraint", "goal", "resource", "attempt", "concern"} and re.search(
            r"\b(?:plan|what else|next step|solve this|what matters)\b", text, re.I
        ):
            eligible = True
        if k in (*_PROGRESS, *_STEPS) and re.search(
            r"\b(?:steps?|next|progress|plan|already|finished|what else)\b", text, re.I
        ):
            eligible = True
        if k == "draft_request":
            eligible = bool(_REVISION.fullmatch(_direct_request(text)))
        if k == "open" and re.search(
            r"back to that|where were we|unfinished|pick up where", text, re.I
        ):
            eligible = True
        reason = "selected"
        if k in {"style", "length", "young", "suspended"} or k.startswith("limit_"):
            reason = "guidance only"
        elif k in paused:
            reason = "suspended"
        elif any(v in turn for turn in recent):
            reason = "already present"
        elif (
            focus
            and named.intersection(_terms(v))
            and (
                not focus.intersection(_terms(v))
                or roles
                and _NAME.search(v)
                and not roles.intersection(_terms(v))
            )
        ):
            reason = "different person"
        elif not eligible:
            reason = "unrelated"
        score = 10 * overlap + {
            "correction": 6,
            "open": 5,
            "constraint": 4,
            "concern": 3,
            "anchor": 2,
        }.get(k, 1)
        source = memory.sources.get(k, 0)
        age = memory.turn - source if source else 0
        score = max(
            0,
            score
            - min(5, age // 12)
            - (min(8, age // 5) if _confidence(k, v) == "tentative" else 0),
        )
        if (
            reason == "selected"
            and age >= 24
            and overlap == 0
            and _confidence(k, v) == "tentative"
            and not _BROAD_RECALL.fullmatch(text)
        ):
            reason = "stale"
        if reason == "selected":
            ranked[k] = score
        if log is not None:
            log.setdefault("memory", {})[k] = [
                reason,
                score,
                _confidence(k, v),
                source or None,
            ]
    return ranked


def _style(facts: dict[str, str], sentence: str) -> None:
    for match in _STYLE.finditer(sentence):
        cue = match[0].casefold()
        if cue == "normal style":
            facts.pop("style", None)
            facts.pop("length", None)
        elif cue == "normal length":
            facts.pop("length", None)
        elif re.search(r"short|brief|detail|too long", cue):
            facts["length"] = (
                "keep it short"
                if cue in {"too long", "too much detail", "less detail"}
                else match[0]
            )
        else:
            facts["style"] = match[0]


def _mask(match: re.Match[str]) -> str:
    token = match[0]
    if not re.search(
        r"(?:phone|number|mobile|call|contact|tel)\D{0,12}$",
        match.string[: match.start()],
        re.I,
    ) and (
        re.fullmatch(
            r"(?:19|20)\d\d[.-](?:0[1-9]|1[0-2])[.-](?:0[1-9]|[12]\d|3[01])", token
        )
        or re.fullmatch(
            r"(?:0[1-9]|[12]\d|3[01])[.-](?:0[1-9]|1[0-2])[.-](?:19|20)\d\d", token
        )
        or re.fullmatch(r"\d{8,10}", token)
        and re.match(
            r" (?:steps|points|views|people|metres|pixels)\b",
            match.string[match.end() :],
            re.I,
        )
    ):
        return token
    return "[hidden]"


def _temporary(value: str) -> bool:
    return bool(
        re.search(
            r"\b(?:just today|right now|for today|this afternoon|for the next \d+ minutes|this morning|tonight only)\b",
            value,
            re.I,
        )
    )


_LIMITS = {
    "internet": (
        r"no internet|no wi-fi|offline only|without internet",
        r"i have internet now|back online",
    ),
    "transport": (
        r"no transport|no car|can't drive",
        r"i have transport now|i can drive now",
    ),
    "cost": (
        r"no money|can't afford|can't pay|on a budget",
        r"money is no longer an issue|i can afford it now",
    ),
    "time": (
        r"no time|out of time|only (?:have )?\d+ minutes",
        r"i have time now|time is no longer an issue",
    ),
    "privacy": (
        r"no privacy|can't call|can't talk|not private",
        r"i can call now|i have privacy now",
    ),
    "access": (
        r"can't use stairs|need step[- ]free access|i use a wheelchair|can't climb stairs",
        r"i can use stairs now",
    ),
}


def _update_limits(facts: dict[str, str], text: str) -> None:
    for sentence in _sentences(text):
        if len(sentence) > 180 or sentence.endswith("?"):
            continue
        for kind, (blocked, clear) in _LIMITS.items():
            if re.search(r"\b(?:" + clear + r")\b", sentence, re.I):
                facts.pop("limit_" + kind, None)
                if re.search(blocked, facts.get("constraint", ""), re.I):
                    facts.pop("constraint", None)
            elif re.search(r"\b(?:" + blocked + r")\b", sentence, re.I):
                facts["limit_" + kind] = sentence


def withdrawal_command(text: str) -> str:
    return _ALSO.split(text, maxsplit=1)[0]


def forget_all(text: str) -> bool:
    return bool(
        _RESET.match(text)
        and withdrawal(text)
        and "everything" in withdrawal_command(text).lower()
    )


def _proof(facts: dict[str, str], sources: dict[str, int]) -> str:
    """Audit the exact excerpts with their capture turns, inside the signed envelope."""
    return hashlib.sha256(
        json.dumps(
            [(k, sources.get(k, 0), v) for k, v in facts.items()], ensure_ascii=False
        ).encode()
    ).hexdigest()[:24]


_PERSON_UPDATE = re.compile(
    r"^(?:she|he|they|we|[A-Z][a-z]+) (?:called|left|moved|apologised|apologized|cancelled|reconciled|argued|broke up|made up|visited|invited|rescheduled|missed|stopped|started|promised|agreed|refused|changed|replied|arrived|helped|set a boundary)\b",
    re.I,
)
_SUSPEND = re.compile(
    r"^(?:please |let['’]s )?(?:leave|pause|park|set aside|put aside) (.+?)(?: for now| aside)[.!? ]*$",
    re.I,
)
_RESUME = re.compile(
    r"^(?:please |let['’]s )?(?:go back to|back to|resume|pick up|return to|talk about) (.+?)[.!? ]*$",
    re.I,
)


def _pause_terms(facts: dict[str, str]) -> set[str]:
    return _expand(_terms(facts["suspended"]), list(facts.values()))


def _pause(facts: dict[str, str], text: str) -> bool:
    if resume := _RESUME.fullmatch(text):
        if "suspended" in facts and (
            _terms(resume[1]) & _pause_terms(facts)
            or resume[1].lower() in {"it", "that", "that topic", "where we left off"}
        ):
            facts.pop("suspended")
        return False
    if m := _SUSPEND.fullmatch(text):
        target = m[1]
        if target.lower() in {"this", "that", "it", "that topic"}:
            target = next(
                (
                    v
                    for k, v in reversed(facts.items())
                    if k.startswith("event")
                    or k in {"anchor", "concern", "open", "feeling", "goal"}
                ),
                "",
            )
        if target and len(target) <= 180 and _terms(target):
            facts["suspended"] = target
        return True
    return False
