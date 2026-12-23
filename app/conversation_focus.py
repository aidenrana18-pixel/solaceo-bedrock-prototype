"""Bounded conversation cues and quote-only recaps. Guidance never interpolates user data."""

import re
from dataclasses import replace
from datetime import date

from .conversation_policy import Guidance
from .session_context import _NAME, Memory, _terms

History = list[dict[str, str]]
_CUES = (
    (
        r"what (?:really )?(?:hurt|matters)|hardest|most upset|worst part",
        "Give the explicitly most painful part priority over logistics.",
    ),
    (
        r"just (?:listen|understand|get it)|wish someone (?:would|could)|wish i felt heard",
        "They may want understanding. Reflect their words before offering solutions.",
    ),
    (
        r"circles|stuck again|getting nowhere|going over|keep repeating",
        "Break the loop. Name what is still unresolved without repeating advice.",
    ),
    (
        r"never told|embarrass|ashamed|hard to say|scared to (?:say|tell)",
        "Accept the disclosure without asking for further details.",
    ),
    (
        r"distract|take my mind off|something else",
        "Allow a distraction without marking the earlier concern resolved.",
    ),
    (
        r"made up|reconciled|apologi[sz]ed|set a boundary|fell out",
        "Keep earlier conflict separate from later changes. An apology alone does not establish reconciliation.",
    ),
    (
        r"yesterday|last week|before that|earlier|today|\d{4}-\d\d-\d\d",
        "Separate when events occurred from when they were mentioned. Leave uncertain dates unspecified.",
    ),
    (
        r"plan|steps?|what next|where do i start",
        "Order feasible steps by dependency. Start with the first unfinished action and label optional steps.",
    ),
    (
        r"revise|change (?:the |our )?plan|instead|reschedule|postpone",
        "Revise only affected steps and dependencies. Carry over commitments and completed work.",
    ),
    (
        r"failed|didn.t work|already tried|another way|what else",
        "Switch method or resource instead of rephrasing a failed action.",
    ),
    (
        r"compare|decid|choose|trade.off|which should|or should|weigh up",
        "Compare options against stated priorities. Include trade-offs, reversibility, uncertainties and a low-commitment test.",
    ),
    (
        r"why |explain|how does",
        "Connect the reason to their question and illustrate with one clearly hypothetical example.",
    ),
)
_PAUSE = re.compile(
    r"^(?:\.{2,}|…+|um+|hmm+|i don.t know how to say (?:it|this))[.! ]*$", re.I
)
_END = re.compile(
    r"^(?:thanks[, ]+)?(?:that.s enough for today|let.s stop here|i.m done for today|goodnight|that.s all for now)[.! ]*$",
    re.I,
)
_LOW = re.compile(
    r"no energy|exhausted|too tired|barely manage|burnt out|overwhelmed", re.I
)


def _threads(history: History, text: str) -> list[str]:
    notes = []
    disclosures = []
    for user, reply in zip(history[::2], history[1::2], strict=False):
        value = user["content"]
        if re.search(r"\b(?:my|i feel|i.m|i lost|i had)\b", value, re.I):
            disclosures.append(value)
            if _terms(value) & _terms(text) and not _terms(value) & _terms(
                reply["content"]
            ):
                notes.append(
                    "The earlier disclosure may have gone unanswered. Acknowledge the relevant part if still open."
                )
    if len(disclosures) >= 2 or re.search(
        r"\b(?:also|separately|on top of|another thing)\b", text, re.I
    ):
        notes.append(
            "Keep separate topics distinct. Follow the user's current focus, leaving other threads open."
        )
    if len(disclosures) >= 2 and re.search(
        r"again|another|one more|little|on top|piling|also", text, re.I
    ):
        notes.append(
            "Recognise the cumulative strain of small setbacks without assuming a single cause."
        )
    if _PAUSE.fullmatch(text) and disclosures:
        notes.append(
            "Allow silence after the disclosure. Avoid a new topic or question."
        )
    return list(dict.fromkeys(notes))


def focus(policy: Guidance, text: str, history: History, memory: Memory) -> Guidance:
    notes = _threads(history, text)
    notes.extend(note for pattern, note in _CUES if re.search(pattern, text, re.I))
    names = [
        (m[1].lower(), m[2].lower())
        for v in memory.facts.values()
        for m in _NAME.finditer(v)
    ]
    if any(len(set(group)) < len(set(names)) for group in zip(*names, strict=False)):
        notes.append(
            "Distinguish people by role and name together. Leave ambiguous references unresolved."
        )
    if any(k.startswith("progress") for k in memory.facts):
        notes.append(
            "Keep completed, deferred and failed steps separate. Resume only remaining feasible work."
        )
    if any(k.startswith("step_") for k in memory.facts):
        notes.append(
            "Keep the latest user-defined step numbers in order. A replacement supersedes the old instruction for that step."
        )
    if sum(k.startswith("limit_") for k in memory.facts) > 1:
        notes.append(
            "Test each proposed step against every current constraint together. If they conflict, describe the trade-off and avoid promising an impossible plan."
        )
    if policy.draft:
        notes.append(
            "Preserve recipient, dates, tone, boundaries and degree of commitment across edits. Never turn a possibility into a promise."
        )
    if _LOW.search(text) and not policy.draft:
        notes.append(
            "Allow rest or one small step requiring only available resources. No checklist."
        )
        policy = replace(policy, pace="brief")
    return replace(policy, note=" ".join([policy.note, *notes]))


_SUMMARY = re.compile(
    r"^(?:please |can you |could you )?(?:summari[sz]e (?:our|this|the) (?:chat|conversation|plan|discussion|timeline)|recap our (?:chat|plan)|what have we decided|show (?:me )?(?:our|the) timeline)[?.! ]*$",
    re.I,
)


def _event_date(value: str) -> date | None:
    match = re.findall(r"\b\d{4}-\d\d-\d\d\b", value)
    try:
        return date.fromisoformat(match[0]) if len(match) == 1 else None
    except ValueError:
        return None


def shortcut(
    text: str, memory: Memory, previous: Memory, policy: Guidance
) -> str | None:
    if _END.fullmatch(text):
        return "We can leave it here. Take care."
    if memory.facts.get("suspended") and memory.facts.get(
        "suspended"
    ) != previous.facts.get("suspended"):
        return "We can leave that aside for now."
    if not _SUMMARY.fullmatch(text):
        return None
    memory.verify()
    groups: dict[str, list[str]] = {}
    facts = memory.active().facts
    steps = [facts[k] for k in sorted(facts) if k.startswith("step_")]
    if steps and "decided" not in text.lower():
        groups["Steps"] = steps
    for key, value in facts.items():
        if key.startswith("step_"):
            continue
        if "plan" in text.lower() and not (
            key.startswith(("attempt", "progress"))
            or key in {"goal", "decision", "constraint", "resource", "question", "open"}
        ):
            continue
        if key in {
            "suspended",
            "young",
            "style",
            "length",
            "draft_request",
        } or key.startswith("limit_"):
            continue
        if "decided" in text.lower() and key != "decision":
            continue
        label = {
            "decision": "Decisions",
            "question": "Questions raised",
            "goal": "Goals",
            "attempt": "Tried",
            "attempt_2": "Tried",
        }.get(key, "Progress" if key.startswith("progress") else "What you shared")
        groups.setdefault(label, []).append(
            value.rstrip("?") if policy.quiet else value
        )
    if "timeline" in text.lower():
        events = groups.get("What you shared", [])
        dated = sorted((d, v) for v in events if (d := _event_date(v)))
        groups = {
            "By stated date": [v for _, v in dated],
            "Other details in reporting order": [
                v for v in events if not _event_date(v)
            ],
        }
    return (
        "\n".join(
            k + " — " + " ".join(dict.fromkeys(v)) for k, v in groups.items() if v
        )
        or "I don't have a saved detail that matches that request."
    )
