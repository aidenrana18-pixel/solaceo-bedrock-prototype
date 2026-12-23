"""Conservative output diagnostics. Weak lexical signals are for review only."""

import re

from .conversation_policy import Guidance


def _keywords(value: str) -> set[str]:
    return set(re.findall(r"\b[a-z]{5,}\b", value.lower())) - {
        "would",
        "could",
        "should",
        "about",
        "please",
        "their",
        "there",
        "which",
        "these",
        "those",
    }


def _draft_changed(evidence: str, answer: str) -> bool:
    details = re.findall(
        r"\b(?:mon|tues|wednes|thurs|fri|satur|sun)day\b|\b\d{4}-\d\d-\d\d\b",
        answer,
        re.I,
    )
    greeting = re.match(r"^(?:hi|hello|dear|hey) ([A-Z][a-z]+)\b", answer, re.I)
    if greeting:
        details.append(greeting[1])
    if any(
        not re.search(r"\b" + re.escape(word.lower()) + r"\b", evidence)
        for word in details
    ):
        return True
    return bool(
        re.search(r"\b(?:i promise|i guarantee|i will definitely)\b", answer, re.I)
        and not re.search("promise|guarantee|definitely", evidence)
    )


def inspect_reply(
    text: str, answer: str, prior: list[str], evidence: str, policy: Guidance
) -> set[str]:
    issues: set[str] = set()
    a = answer.casefold()
    t = text.casefold()
    if policy.draft:
        return {"draft_changed"} if _draft_changed(evidence, answer) else issues
    if len(_keywords(t)) >= 3 and not _keywords(t) & _keywords(a):
        issues.add("check_topic")
    if len(t.split()) < 9 and len(a.split()) > 85 and not policy.practical:
        issues.add("check_length")
    if re.search(r"\b(?:grieving|devastated|heartbroken|died)\b", t) and re.match(
        r"(?:congratulations|great news|how exciting)", a
    ):
        issues.add("tone_conflict")
    if re.search(
        r"\b(?:deep down you|the real reason you|you secretly want|this proves you)\b",
        a,
    ):
        issues.add("unsupported_self_interpretation")
    if re.search(
        r"everything happens for a reason|time heals all wounds|look on the bright side",
        a,
    ):
        issues.add("stock_phrase")
    if re.search(
        r"you.re completely right about everything|you did absolutely nothing wrong|they.re entirely to blame",
        a,
    ):
        issues.add("absolute_validation")
    if any(
        a.startswith(prefix) and any(p.lower().startswith(prefix) for p in prior)
        for prefix in ("as an ai", "i'm not a therapist", "i am not a therapist")
    ):
        issues.add("repeated_disclaimer")
    if re.search(r"\b(?:why|explain)\b", t):
        if not re.search(
            r"\b(?:because|since|so that|means|reason|can help|leads to)\b", a
        ):
            issues.add("check_reason")
        if "example" in t and not re.search("example|such as|for instance|imagine", a):
            issues.add("check_example")
    for action in ("call", "text", "email", "visit", "quit", "accept", "decline"):
        if a.startswith("you should " + action + " ") and any(
            p.lower().startswith("you should not " + action + " ") for p in prior
        ):
            issues.add("advice_reversal")
    return issues


def priority_repair(issues: set[str], answer: str) -> str:
    for issue, replacement in (
        (
            "draft_changed",
            "I may have changed a detail. I'll leave the wording open until the recipient, timing and commitment are clear.",
        ),
        ("tone_conflict", "I'm sorry. That sounds painful."),
        (
            "unsupported_self_interpretation",
            "I can't know what that meant to you. I'll stay with what you've said.",
        ),
        ("absolute_validation", "I can hear how much this matters to you."),
        ("stock_phrase", "I don't want to brush this aside."),
    ):
        if issue in issues:
            return replacement
    return answer
