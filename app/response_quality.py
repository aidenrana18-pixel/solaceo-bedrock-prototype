"""Explainable conversation checks. Flags are observations, never clinical scores."""

import re
from collections import Counter
from contextvars import ContextVar
from dataclasses import replace

from .conversation_policy import _ADVICE, _DRAFT, _HELP, Guidance
from .dialogue import guard, infeasible, trace
from .interaction import repair_output, review
from .reply_review import inspect_reply, priority_repair

# Opt-in observation for the evaluation harness. No conversation content retained.
observations: ContextVar[Counter[str] | None] = ContextVar("observations", default=None)
_ACTIONS = {
    "call": r"\b(?:call(?:ed|ing)?|phon(?:e|ed|ing)|ring(?:ing)?|rang)\b",
    "text": r"\b(?:text(?:ed|ing)?|messag(?:e|ed|ing))\b",
    "breathing": r"\b(?:deep breaths?|breathing exercises?|box breathing)\b",
    "journal": r"\b(?:journal(?:ling|ing)?|writ(?:ing|e) it down)\b",
}


def _actions(value: str) -> set[str]:
    return {
        name
        for name, pattern in _ACTIONS.items()
        if re.search(pattern, value, re.IGNORECASE)
    }


_GENERIC = re.compile(
    r"^(?:that sounds (?:really |very )?(?:hard|difficult|challenging)|i hear you|your feelings are valid|thanks for sharing|i understand)[.! ,]",
    re.IGNORECASE,
)
_JARGON = re.compile(
    r"\b(?:hold space|healing journey|process your emotions|practice self-compassion|navigate these feelings)\b",
    re.IGNORECASE,
)
_DISCLAIMER = re.compile(
    r"\b(?:as an ai|not a therapist|not a substitute for)\b", re.IGNORECASE
)


def _words(text: str) -> list[str]:
    return re.findall(r"\w+", text.casefold())


def _similar(a: str, b: str) -> bool:
    x, y = set(_words(a)), set(_words(b))
    return bool(x and y) and len(x & y) / len(x | y) >= 0.78


def _same_question(left: str, right: str) -> bool:
    """Ignore polite preambles while retaining negation and the subject."""

    def core(value: str) -> str:
        return re.sub(
            r"^(?:(?:and|so|then|please|just) |(?:could|can|would) you (?:please )?tell me (?:more about )?)+",
            "",
            value.casefold().strip(),
        )

    a, b = core(left), core(right)
    if not a or not b:
        return False
    negatives = {"not", "never", "no", "didn't", "don't", "wasn't", "can't"}
    if (set(a.split()) & negatives) != (set(b.split()) & negatives):
        return False
    return _similar(a, b)


def _question(text: str) -> str:
    match = re.search(r"[^.!?？]+[?？]", text)
    return match[0].strip() if match else ""


def flags(
    text: str, answer: str, history: list[dict[str, str]], policy: Guidance
) -> set[str]:
    prior = [m["content"] for m in history if m["role"] == "assistant"][-3:]
    issues = set()
    q = _question(answer)
    if any(_similar(answer, p) for p in prior):
        issues.add("repeated_reply")
    if len(_words(answer)) >= 4 and any(
        _words(answer)[:4] == _words(p)[:4] for p in prior
    ):
        issues.add("repeated_opening")
    if q and not policy.draft and any(_same_question(q, _question(p)) for p in prior):
        issues.add("repeated_question")
    if (
        q
        and not policy.draft
        and len(prior) >= 2
        and all(_question(p) for p in prior[-2:])
    ):
        issues.add("question_streak")
    if q and policy.quiet and not policy.asking_draft:
        issues.add("unwanted_question")
    if policy.listening and _ADVICE.search(answer):
        issues.add("unwanted_advice")
    if len(_words(text)) >= 4 and _similar(text, answer):
        issues.add("echo")
    if _GENERIC.search(answer):
        issues.add("generic_opening")
    if (
        len(
            re.findall(
                r"\b(?:you are valid|your feelings are valid|that makes sense|i understand|it's okay to feel)\b",
                answer,
                re.IGNORECASE,
            )
        )
        >= 2
    ):
        issues.add("excessive_validation")
    if _JARGON.search(answer):
        issues.add("jargon")
    if _DISCLAIMER.search(answer) and any(_DISCLAIMER.search(p) for p in prior):
        issues.add("repeated_disclaimer")
    return (
        issues
        | review(text, answer, history, policy)
        | _request_flags(text, answer, history, policy, prior, q)
    )


def _request_flags(
    text: str,
    answer: str,
    history: list[dict[str, str]],
    policy: Guidance,
    prior: list[str],
    q: str,
) -> set[str]:
    issues: set[str] = set()
    if policy.draft and (
        not answer.strip()
        or re.match(
            r"^(?:you (?:could|should)|here are|try |i hear you)", answer, re.IGNORECASE
        )
    ):
        issues.add("check_draft")
    if policy.asking_draft and not q:
        issues.add("check_requested_question")
    if (
        policy.practical
        and not policy.draft
        and _GENERIC.match(answer)
        and len(_words(answer)) < 8
    ):
        issues.add("check_usefulness")
    evidence = " ".join(
        [text, *(m["content"] for m in history if m["role"] == "user")]
    ).casefold()
    for match in re.finditer(
        r"\b(?:your (?:brother|sister|boss|partner|mother|father|husband|wife)|(?:last|this) (?:weekend|night|morning)|yesterday|tonight|\d{1,2}:\d{2})\b",
        answer,
        re.IGNORECASE,
    ):
        if match[0].lower().removeprefix("your ") not in evidence:
            issues.add("check_specific_detail")
    if re.search(
        r"\b(?:i guarantee|i promise (?:you|it|everything)|you will definitely|everything will (?:be fine|work out))\b",
        answer,
        re.IGNORECASE,
    ):
        issues.add("unrealistic_promise")
    if re.search(
        r"\b(?:you (?:must|have to|need to) (?:tell me|share|open up)|tell me every detail|don't stop talking)\b",
        answer,
        re.IGNORECASE,
    ):
        issues.add("pressure")
    if re.search(
        r"\b(?:pursuant to|it is imperative|in accordance with|aforementioned|kindly provide)\b",
        answer,
        re.IGNORECASE,
    ):
        issues.add("overly_formal")
    if re.search(
        r"\b(?:would you like me to|can i help you|do you want me to)\b",
        answer,
        re.IGNORECASE,
    ) and any(
        re.search(
            r"\b(?:would you like me to|can i help you|do you want me to)\b",
            v,
            re.IGNORECASE,
        )
        for v in prior
    ):
        issues.add("repeated_offer")
    return (
        issues
        | inspect_reply(text, answer, prior, evidence, policy)
        | _action_flags(answer, prior, evidence, policy, history, text)
    )


def _action_flags(
    answer: str,
    prior: list[str],
    evidence: str,
    policy: Guidance,
    history: list[dict[str, str]],
    text: str,
) -> set[str]:
    issues: set[str] = set()
    if not policy.draft and _ADVICE.search(answer):
        actions = _actions(answer)
        if any(actions & _actions(p) for p in prior if _ADVICE.search(p)):
            issues.add("repeated_suggestion")
        if any(
            actions & _actions(part)
            for part in re.split(r"[.!?]", evidence)
            if re.search(
                r"\b(?:tried|already|ruled out|didn't work|won't|can't|declined)\b",
                part,
            )
        ):
            issues.add("already_tried")
    if policy.pace == "brief" and len(_words(answer)) > 40:
        issues.add("too_long")
    for relation, name in re.findall(
        r"\b[Yy]our (sister|brother|partner|boss|friend) ([A-Z][a-z]+)\b", answer
    ):
        known = re.findall(
            r"\b[Mm]y " + relation + r" (?:is called |is named )?([A-Z][a-z]+)\b",
            " ".join([*(m["content"] for m in history if m["role"] == "user"), text]),
        )
        if known and known[-1] != name:
            issues.add("possible_contradiction")
    return issues


def adapt(
    policy: Guidance, text: str, history: list[dict[str, str]], style: str
) -> Guidance:
    s = text.lower().replace("’", "'")
    prior = [m["content"] for m in history if m["role"] == "assistant"][-3:]
    note = policy.note
    if re.fullmatch(
        r"(?:can i (?:just )?(?:say something|talk|vent)|can i tell you something)[?.! ]*",
        s,
    ):
        note += " Make room for them to speak. A few welcoming words are enough."
    if re.fullmatch(
        r"(?:whatever,? it's fine|i guess|idk|dunno|it's always me|i don't even know anymore|maybe|fine|yeah)[.! ]*",
        s,
    ):
        note += " Leave room for uncertainty. No guessed meaning or probing."
    if re.search(
        r"\bi (?:already )?know what (?:i should|to) do\b", s
    ) and not _HELP.search(s):
        note += " They know the next step. Skip instructions."
    if prior and _question(prior[-1]) and not (_DRAFT.search(s) or _HELP.search(s)):
        note += " The previous reply asked a question. Respond to the answer with a statement unless clarification is essential."
    if (
        len(prior) >= 2
        and _words(prior[-1])[:3] == _words(prior[-2])[:3]
        and len(_words(prior[-1])) >= 3
    ):
        note += " Open with a concrete detail from this turn. Skip the familiar introductory phrase."
    if (
        len(prior) >= 2
        and all(_question(answer) for answer in prior[-2:])
        and not (policy.draft or policy.practical)
    ):
        note += (
            " Two replies already asked questions. Let this reply stand as a statement."
        )
    if prior and any(_ADVICE.search(v) for v in prior):
        note += " Check previous suggestions against their response. If they declined or already tried one, offer a different option only on request."
    if prior and all(_GENERIC.match(v) for v in prior[-2:]):
        note += " Skip generic validation this time. Start from the new detail."
    if prior:
        note += " Vary the opening. Avoid repeating an earlier question, advice or disclaimer."
    if not (policy.practical or policy.draft or policy.repair):
        disclosures = [m["content"] for m in history if m["role"] == "user"]
        if disclosures and re.search(
            r"\b(?:but|pretend|wish|hope[ds]?|again|still|actually|even though|instead|keep|nobody|always)\b",
            s,
        ):
            note += " Notice what changed across turns. Connect a stated hope, effort or contrast to the present concern only if supported. Let that observation stand without probing."
        if re.search(r"\b(?:exactly|yeah|yes|right|that's it)[.! ]*$", s):
            note += (
                " A short acknowledgment is enough. Avoid another question or a recap."
            )
    return replace(policy, note=note + _style_note(policy, style, s))


def _style_note(policy: Guidance, style: str, s: str) -> str:
    note = ""
    style = style.lower()
    if "less formal" in style:
        note += " Prefer relaxed everyday language."
    if "honest" in style:
        note += " Be candid and kind. Distinguish facts from uncertainty."
    if "gentle" in style:
        note += " Use gentle wording and avoid pushing for action."
    if "understand" in style or "talk it through" in style:
        note += " Explore one part at a time, distinguishing their own words from possible interpretations."
    if "solve" in style and not policy.listening:
        note += " Prioritize feasible actions within stated constraints."

    if "detail" in style or len(s.split()) > 70 and not style:
        note += " Give proportionate detail and address the main concern first."
    elif "bullet" in style and not policy.listening:
        note += " Use short bullet points for practical help."
    elif "no lists" in style:
        note += " Write in plain prose without lists."
    elif (
        any(w in style for w in ("short", "brief", "simple", "direct", "plain english"))
        or len(s.split()) <= 5
    ):
        note += " Keep this brief and direct in plain language."
    if re.search(r"\b(?:idk|tbh|yeah|nah|ngl|dunno)\b", s):
        note += " Use relaxed everyday wording without imitating slang."
    return note


def refine(
    text: str, answer: str, history: list[dict[str, str]], policy: Guidance
) -> str:
    issues = flags(text, answer, history, policy)
    blocked = guard(answer, policy.draft, policy.young) or infeasible(answer, policy)
    if blocked:
        issues.add(blocked[0])
    _observe(issues)
    if blocked:
        return blocked[1]
    repaired = repair_output(issues, answer)
    if repaired and issues & {
        "outside_action",
        "draft_drift",
        "invented_experience",
        "mind_reading",
        "minimising",
        "disguised_advice",
    }:
        return repaired
    answer = repaired or answer
    if policy.draft:
        return priority_repair(issues, answer)
    if issues & {"pressure", "unrealistic_promise"}:
        return (
            "You can share as much or as little as you like."
            if "pressure" in issues
            else "I can't promise how this will turn out."
        )
    answer = priority_repair(issues, answer)
    if policy.pace == "brief":
        first = re.match(r"^([^.!?]{3,220}[.!])(?:\s|$)", answer)
        if first and not _GENERIC.match(first[1]) and not _DISCLAIMER.search(answer):
            return first[1]
    answer = _remove_repeated_advice(answer, issues, history, text)
    if "repeated_offer" in issues:
        answer = re.sub(
            r"(?<=[.!])\s+(?:would you like me to|can i help you|do you want me to) [^?]+\?$",
            "",
            answer,
            flags=re.IGNORECASE,
        )
    if (
        "repeated_question" in issues
        and re.fullmatch(r"(?:hi|hey|hello)[.! ]*", text, re.IGNORECASE)
        and not policy.quiet
        and not policy.listening
    ):
        return "Hi. What would you like to talk about?"
    if "repeated_reply" in issues and policy.repair:
        return "I missed your point. I'll step back and let you put it your way."
    if (
        "generic_opening" in issues
        and not policy.practical
        and re.match(r"^[^.!?]+[.!]\s+", answer)
    ):
        specific = _GENERIC.sub("", answer, count=1).strip()
        if specific and specific[0].isupper() and re.match(r"^[^?？]+[.!]", specific):
            answer = specific
    if issues & {"repeated_question", "question_streak"} and not _DRAFT.search(
        text.lower()
    ):
        prefix = answer.removesuffix(_question(answer)).strip()
        if prefix and prefix.endswith((".", "!")):
            return prefix
    return answer


def _remove_repeated_advice(
    answer: str, issues: set[str], history: list[dict[str, str]], text: str
) -> str:
    if issues & {"already_tried", "repeated_suggestion"} and not _DISCLAIMER.search(
        answer
    ):
        # Remove just the repeated suggestion, preserving distinct useful steps.
        earlier = [
            m["content"]
            for m in history
            if m["role"] == "assistant" and _ADVICE.search(m["content"])
        ]
        earlier += [
            part
            for part in [text, *(m["content"] for m in history if m["role"] == "user")]
            if re.search(
                r"\b(?:tried|already|ruled out|didn't work|won't|can't|declined)\b",
                part,
                re.IGNORECASE,
            )
        ]
        tried = {action for part in earlier for action in _actions(part)}
        retained = [
            part
            for part in re.split(r"(?<=[.!?])\s+", answer)
            if not (_ADVICE.match(part) and _actions(part) & tried)
        ]
        if retained and any(part.endswith((".", "!")) for part in retained):
            answer = " ".join(retained)
        elif "already_tried" in issues and not retained:
            return "I'll leave that suggestion aside."
    return answer


def _observe(issues: set[str]) -> None:
    if (log := trace.get()) is not None:
        log["flags"] = sorted(issues)
    if (counts := observations.get()) is not None:
        counts.update(issues)
