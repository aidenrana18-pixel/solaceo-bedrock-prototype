"""Turn-level voice guidance. No transcript text is copied into instructions."""

import re

from .conversation_policy import Guidance
from .hazel_turn import MISSED

_REQUEST = re.compile(
    r"[?？]|^(?:please |can |could |will |would |do |does |did |is |are |should |why |who |how |when |where |which |what |tell |give |suggest |explain |make |compare |write |draft |plan |recommend |help |show |pick |ask |remind |find |list |summari[sz]e |any |one small )"
    r"|\b(?:ask me|questions? (?:are |is )?(?:fine|welcome|okay)|need (?:your |some )?help|help me|your thoughts|what to do|any ideas|what do you think|what should|how to|advice please|quiz me|interview me)\b",
    re.I,
)
_SENSITIVE = re.compile(
    r"\b(?:safe|unsafe|alone|being followed|following you|break in|locked in|has access|nearby|conscious|concussion|burn|hit|attack|escape|touching|afraid of|force[ds]?|able to leave|protect|protecting|controlling|stuck|drunk|dizzy|seizure|suicide|afraid|scared|panic|harass\w*|stalk\w*|assault\w*|weapon\w*|threatened|trapped|police|ambulance|help now|support line|trust|accident|depressed|wound\w*|pills?|disappear|live|death|dead|trauma|pregnan\w*|bully\w*|consent|safety|danger|dangerous|harm|kill|die|dying|suicid\w*|hurt|threat\w*|abuse\w*|emergency|medical|doctor|pain|medication|dose|hospital|urgent|violence|overdose|crisis|risk|injur\w*|bleeding|breathing|poison\w*|diagnos\w*)\b",
    re.I,
)
_DRAFT = re.compile(
    r"\b(?:help me (?:text|message|email)|(?:write|draft|compose|rewrite|shorten) (?:a |an |the |my |this )?(?:text|message|email|note|reply)|make (?:it|that) (?:shorter|warmer|softer|friendlier)|no promises)\b",
    re.I,
)
_CAVEAT = re.compile(
    r"^(?:i (?:don't know|can't tell|am not sure)|i'm not sure) (?:yet |from here |from this alone )?(?:what|how|whether|if|why|which|who|when)\b",
    re.I,
)
_INVITE = re.compile(
    r"^(?:if you (?:want|like)|either way,? i|i(?:'m| am) happy to help|feel free to|let me know if|we (?:can|could) (?:talk|think))\b",
    re.I,
)
_QUESTION = re.compile(
    r"^(?:what|when|where|who|which|why|how|does|do|did|is|are|was|were|would|want|have|has|can|could|should|shall|any)\b",
    re.I,
)
REFLECT = "Ordinary sharing. Give one or two warm, specific statements and stop. No question, offer, speculation, coaching or disclaimer. Leave room for the next turn. Safety always takes priority."
DRAFT = "Return only the ready-to-send message. Only use timing, explanations, roles and commitments explicitly supplied by the user. Never assume how the recipient felt or what mattered to them. Past drafts are not evidence. Omit optional details or use a neutral greeting. Preserve recipient and requested questions. Omit unknown timing, invented explanations, placeholders and framing quotes. Respect any refusal to promise a date or follow-up."


_REVISION = re.compile(
    r"^(?:please )?(?:keep |drop |no reasons|no excuses|one (?:short )?question|no promise|i (?:can't|cannot|won't) (?:promise|commit)|don.t promise|do not promise|make (?:it|that) |shorter|more formal|less formal|remove |without )",
    re.I,
)
_PRIOR_DRAFT = re.compile(
    r"^(?:please )?(?:write|compose|draft|help me (?:text|email|write|reply)|text |email |rewrite )",
    re.I,
)
_FACT = re.compile(
    r"^(?:who (?:was|is|enjoys|felt)|which (?:one|of us|city|colour|color|flavour|flavor)|what (?:colour|color|time|day|did i|was the)|when does|where did i|what's the)\b",
    re.I,
)
FACT = "Answer the single fact requested using explicit user evidence in one sentence. Omit disclaimers about unrelated missing details. If the answer is missing or ambiguous, say so plainly."


_BRIEF = re.compile(
    r"(?:(?:no questions|no advice)[,.]? )?(?:just |give me |share |can you share )?(?:one |a )?(?:brief|quick|short) (?:thought|take|reflection|observation)[?.! ]*",
    re.I,
)
THOUGHT = "The user now wants a brief thought. Give one concrete observation about the last topic they shared, without advice or questions. Do not invite them to speak in your place."


def _standalone_draft(answer: str) -> str:
    """Unwrap one clearly delimited message, never select between alternatives."""
    blocks = re.split(r"\n[ \t]*\n", answer.strip())
    if len(blocks) == 1:
        body = blocks[0]
        if not re.match(r'^["“](?:hi|hey|hello|dear)\b', body, re.I):
            return answer
    elif len(blocks) in (2, 3):
        intro, body = blocks[:2]
        if not re.search(
            r"\bhere(?:'s|’s| is) (?:a|the) (?:(?:shorter|revised|updated|short|simpler) )?(?:draft|version|text|message|note)\b[^\n]*:$",
            intro,
            re.I,
        ):
            return answer
        if len(blocks) == 3 and not re.match(
            r"^If you (?:tell me|want|like|give me)\b", blocks[2], re.I
        ):
            return answer
    else:
        return answer
    if (body[:1], body[-1:]) not in {('"', '"'), ("“", "”")}:
        return answer
    message = body[1:-1].strip()
    if not message or re.search(r'["“”]', message):
        return answer
    return message


def mode(
    text: str, policy: Guidance, history: list[dict[str, str]] | None = None
) -> str:
    s = text.strip().replace("’", "'")
    if s.startswith("{") or getattr(policy, "young", False) or _SENSITIVE.search(s):
        return ""
    prior = [x["content"] for x in history or [] if x["role"] == "user"]
    edit = _REVISION.match(s) and any(
        _PRIOR_DRAFT.match(t) or _DRAFT.search(t) for t in prior[-2:]
    )
    if policy.draft or ((_DRAFT.search(s) or edit) and not policy.listening):
        return DRAFT
    if prior and _BRIEF.fullmatch(s):
        return THOUGHT
    if policy.listening and not re.search(
        r"\b(?:ask me|questions are welcome)\b", s, re.I
    ):
        return REFLECT
    if (
        prior
        and _FACT.match(s)
        and len(s) < 90
        and not re.search(r"\b(?:why|because|and|explain|how)\b", s, re.I)
    ):
        return FACT
    if policy.practical or _REQUEST.search(s) or len(s) > 480:
        return ""
    if MISSED.fullmatch(s):
        return (
            REFLECT
            + " The other person missed an event belonging to the speaker. Keep that person as the subject. Do not imply the speaker missed it, lost an opportunity or needs to reschedule."
        )
    return REFLECT


STARTING_POINT = "Offer one optional starting point for the stated goal. Give one actionable sentence and stop. No later stages, alternatives or questions."
ONE_ACTION = "Give exactly one feasible step. Use a single action verb. Stop before any second task, explanation or follow-up. Respect limits and avoid anything already tried."
ONE_QUESTION = "Ask exactly one short question on their chosen topic. Choose a single thing to ask about. No joined questions, advice or follow-up."


def _one_action(answer: str) -> str:
    """Keep an independent writing step only when the second task is optional sharing."""
    match = re.fullmatch(
        r"((?:write|draft|save|create|make) (?:a|one|the|your) [a-z -]{1,65}?)"
        r",? (?:and then|then|and) (?:share|send|post|email) (?:it|the (?:file|link|note|draft|message))"
        r"(?: (?:with|to) (?:a|your) (?:friend|colleague|teammate))?[.!]",
        answer,
        re.I,
    )
    if match and not re.search(
        r"\b(?:if|or|and|but|unless|until|without|before|after|except|only|never|not|first|either|both|then|instead|between)\b",
        match[1],
        re.I,
    ):
        return match[1] + "."
    return answer


def _one_question(answer: str) -> str:
    """Keep a complete independent first question only on an explicit one-question turn."""
    pair = re.fullmatch(
        r"((?:what|when|where|how|who|which)\b[^,?!:;.\n]{6,110}), and (?:what|how|why|where|when|who|which)\b[^?!.\n]+\?",
        answer,
        re.I,
    )
    if (
        pair
        and len(pair[1].split()) >= 4
        and not re.search(
            r"\b(?:if|unless|whether|either|both|between)\b", pair[1], re.I
        )
    ):
        return pair[1] + "?"
    return answer


def _draft_reply(answer: str, user_turns: list[str] | None) -> str:
    answer = _standalone_draft(answer)
    if (
        answer.startswith(('"', "“"))
        and answer.endswith((".", "!", "?"))
        and answer.count('"') + answer.count("“") + answer.count("”") == 1
    ):
        answer = answer[1:].strip()
    # Only remove a standalone assumption in a simple missed-event apology.
    # Keep user-supplied wording, quotations, qualified claims and other drafts.
    if (
        user_turns
        and re.fullmatch(
            r"(?:please )?help me (?:text|message|email) [a-z'-]+ about missing (?:the|a|an|their) [a-z -]{2,55}[.!]?",
            user_turns[0],
            re.I,
        )
        and not any(
            re.search(
                r"\b(?:matter\w*|meant|important|care\w*|know|include|say|add|keep (?:that|the|my)|quote)\b",
                u,
                re.I,
            )
            for u in user_turns
        )
        and not re.search(r'["“”]', answer)
        and re.search(r"\bsorry (?:i |for )?miss(?:ed|ing)\b", answer, re.I)
    ):
        answer = re.sub(
            r"(?<=[.!]) I know (?:it|that|this) (?:mattered to you|meant a lot to you|was important to you)(?:\.|, and (?=I wish))",
            lambda m: " " if m[0].endswith(", and ") else "",
            answer,
        )
    return answer


def _first_step(answer: str) -> str:
    """Drop only clearly separated optional next stages after an independent first step."""
    if re.search(
        r"\b(?:avoid|unless|except|never|only if|do not|don't|without|before|warning|caution|make sure|private|confidential)\b",
        answer,
        re.I,
    ):
        return answer
    parts = re.split(r"(?<=[.!])\s+", answer.strip())
    if not 2 <= len(parts) <= 4:
        return answer
    for i in range(min(2, len(parts) - 1)):
        if re.fullmatch(
            r"(?:a good first step is to|a good place to start is to|start by|try) [^?!:;]{8,180}\.",
            parts[i],
            re.I,
        ) and all(
            re.match(
                r"^(?:once [^,]{1,40}, you (?:can|could)|(?:then|next),? you (?:can|could)|if you want (?:a|another) [^,]{1,35}, try)\b",
                p,
                re.I,
            )
            for p in parts[i + 1 :]
        ):
            return " ".join(parts[: i + 1])
    return answer


def finish(answer: str, direction: str, *, user_turns: list[str] | None = None) -> str:
    """Remove optional follow-ups only after a complete answer."""
    if not direction or direction == FACT or _SENSITIVE.search(answer):
        return answer
    if direction == DRAFT:
        return _draft_reply(answer, user_turns)
    if any(c in answer for c in ('"', "“", "”", "`", "？", "•")) or re.search(
        r"\b(?:should|must|important|please|if you need|contact|call now|are you okay|are you ok|check on)\b",
        answer,
        re.I,
    ):
        return answer
    if re.search(r"(?:^|\n)\s*(?:[-*]|\d+[.)])\s", answer) or re.search(
        r"\b(?:legal|lawyer|bank|payment|money|debt|health|prescription|symptoms?|financial|emergencies|professional|immediate|tonight you|right now|under 18|adult|helpline|reach out|someone nearby)\b",
        answer,
        re.I,
    ):
        return answer
    if direction == STARTING_POINT:
        answer = _first_step(answer)
    if direction == ONE_ACTION:
        answer = _one_action(answer)
    if direction == ONE_QUESTION:
        return _one_question(answer)
    parts = re.split(r"(?<=[.!?])\s+", answer)
    if (
        len(parts) < 2
        or "?" in parts[0]
        or len(parts[0].split()) < 4
        or _CAVEAT.match(parts[0].replace("’", "'"))
    ):
        return answer
    # Do not cut into a sentence, a list, or text that answers a separate request.
    cut = len(parts)
    for part in reversed(parts[1:]):
        s = part.replace("’", "'")
        if not (
            (_QUESTION.match(s) and s.endswith("?"))
            or (
                direction == REFLECT
                and re.fullmatch(
                    r"If you tell me [^.!?]{2,80}, I can help you [^.!?]{2,80}\.",
                    s,
                    re.I,
                )
            )
            or (
                direction == REFLECT
                and re.fullmatch(
                    r"I don't know what [^.!?,]{1,70} for you, so tell me if you want to say more(?: about it)?\.",
                    s,
                    re.I,
                )
            )
            or (_INVITE.match(s) and not s.endswith("?") and len(s.split()) < 24)
            or (
                _CAVEAT.match(s)
                and cut < len(parts)
                and re.search(
                    r"\b(?:feel|feeling|means|meant|landed|sits|happened|went quiet|said|quiet)\b",
                    s,
                    re.I,
                )
            )
        ):
            break
        cut -= 1
    if cut == len(parts):
        return answer
    end = list(re.finditer(r"(?<=[.!?])\s+", answer))[cut - 1].start()
    return answer[:end]
