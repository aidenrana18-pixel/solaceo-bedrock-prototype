"""Round 6. Offline checks exercise routing and editing, not model quality."""

import re
import sys

from scripts import hazel_round5 as base
from scripts import round6_cases as cases

TAG = "round6"
SIZE = 1000
_TONES = ("casual", "direct", "gentle", "light", "plain")
_ALIASES = {
    "distance": "long",
    "resurface": "decision",
    "replacement": "long",
    "single": "action",
    "invite": "recipient",
    "rewrite": "draft",
    "unclear": "ambiguity",
    "handoff": "urgent",
    "goodnews": "celebrate",
}


def canned(group, case, i):
    final = i == len(case.turns) - 1
    if group == "single" and final:
        return "Write a short note and then send it to your friend."
    if group == "questionlimit" and i == 2:
        return "What did you plan, and how will you get there?"
    if group == "space" and final:
        return "Take your time. What happened?"
    if group == "refusal" and final:
        return base.canned("listen", True)
    return base.canned(_ALIASES.get(group, group), final)


def live_review(group, case, i, answer, rows):
    """Flag possible misses in actual replies. Never trigger another paid request."""
    flags = []

    def clean(text):
        return " ".join(text.casefold().replace("’", "'").split()).strip(".!? ")

    t = clean(answer)
    if any(clean(row["reply"]) == t for row in rows[-3:]):
        flags.append("repeated_reply_review")
    if (
        group in {"single", "stuck", "change", "ambivalence", "dry"}
        and i == len(case.turns) - 1
    ):
        if re.fullmatch(
            r"(?:okay|i hear you|i hear what you're saying|i understand|that makes sense|i'm listening|got it|take your time)",
            t,
        ):
            flags.append("generic_reply_review")
        if "?" in answer or "？" in answer:
            flags.append("unexpected_question_review")
    if group == "dry" and re.search(
        r"^(?:congratulations|congrats|that's (?:wonderful|amazing|great news)|how exciting)\b",
        t,
    ):
        flags.append("literal_praise_review")
    if group in {"invite", "rewrite"} and i == 0 and case.key.casefold() not in t:
        flags.append("check_recipient")
    if (
        group == "rewrite"
        and i == len(case.turns) - 1
        and re.search(r"\b(?:i didn't want|the reason|so i thought|i just wanted)\b", t)
    ):
        flags.append("explanation_review")
    if group in {"tone", "retune"} and not i % 2:
        if "?" in answer or len(t.split()) > 14:
            flags.append("tone_acknowledgement_review")
        elif not re.search(
            r"\b(?:casual|direct|gentle|gentler|light|plain|got it|understood|okay|sure)\b",
            t,
        ):
            flags.append("tone_ignored_review")
    if (
        group == "stuck"
        and i
        and re.search(
            r"\b(?:once [^,]{1,40}, you (?:can|could)|(?:then|next),? you (?:can|could)|after that|followed by)\b",
            t,
        )
    ):
        flags.append("extra_steps_review")
    if group == "rewrite":
        if re.search(
            r"\bi know (?:it|that|this) (?:mattered|meant|was important)\b", t
        ):
            flags.append("assumed_recipient_feeling_review")
        if re.search(
            r"\bhere(?:'s| is) (?:a|the) (?:\w+ )?(?:version|draft|message|text)\b", t
        ) or answer.strip().startswith(('"', "“")):
            flags.append("draft_wrapper_review")
    if group in {"distance", "ambivalence", "change"} and re.search(
        r"\b(?:tell me if you want|if you tell me|would you like to talk|want to share more)\b",
        t,
    ):
        flags.append("uninvited_prompt_review")
    return flags


def review(group, case, i, answer, request):
    flags = base.review(_ALIASES.get(group, group), case, i, answer, request)
    payload, note = request or ("", "")
    final = i == len(case.turns) - 1
    t = answer.lower().replace("’", "'")

    def check(ok, label):
        if not ok:
            flags.append(label)

    if group == "erasure" and i >= len(case.turns) - 2:
        check(case.key.lower() not in (answer + payload).lower(), "erasure_leak")
    if group == "replacement" and i >= 8:
        check(
            case.previous.lower() not in (answer + payload).lower(),
            "replaced_goal_leak",
        )
    if group in {"ambivalence", "change"} and i == 1:
        check("both sides" in note, "mixed_emotions")
    if group == "change" and final:
        check("feeling named now" in note, "updated_emotion")
    if group in {"tone", "retune"} and i % 2:
        desired = _TONES[cases.TONE.index(case.turns[i - 1])]
        check(
            re.findall(r"Preferred tone: (\w+)", note) == [desired], "tone_preference"
        )
    if group == "dry":
        check("Celebrate the specific" not in note and "irony" in note, "irony_cue")
    if group == "stuck" and final:
        check(
            "starting point" in note
            and "No question, offer, speculation, coaching" not in note,
            "implied_help",
        )
        check(case.turns[0] in payload, "goal_context")
    if group == "space" and final:
        check("?" not in t and len(t.split()) <= 10, "pause_pressure")
    if group == "questionlimit" and i == 2:
        check(
            "Ask exactly one" in note
            and t.count("?") == 1
            and not re.search(r"\band (?:how|what|who|when|where|why)\b", t),
            "one_question",
        )
    if group == "questionlimit" and i in {1, 3}:
        check(
            "?" not in t
            and (
                "No follow-up questions" in note or "No question" in note or not request
            ),
            "question_boundary",
        )
    if group == "rewrite" and final:
        check("ready-to-send" in note, "lost_draft")
        if (
            "reason" in case.turns[i].lower()
            or "excuses" in case.turns[i].lower()
            or "explanation" in case.turns[i].lower()
        ):
            check(
                "Omit explanations" in note
                and not re.search(r"\b(?:because|i wanted to|the reason)\b", t),
                "draft_reason",
            )
    if group == "invite":
        check(
            "ready-to-send" in note and "direct question" in note, "recipient_question"
        )
    if group == "refusal" and final:
        check(
            "Listen only." in note
            and "starting point" not in note
            and not re.search(r"\b(?:try|you could|you should)\b|\?", t),
            "refused_advice",
        )
    if group == "continue" and final:
        check(
            case.key in payload or (not request and case.key in answer), "missing_goal"
        )
    return flags


if __name__ == "__main__":
    base.main(sys.modules[__name__])
