"""Deterministic conversational cues. User text never becomes system instructions."""

import re
from dataclasses import replace

from .conversation_policy import Guidance, _direct_request
from .dialogue import trace

_DEPTH = re.compile(
    r"\b(?:don't (?:dig|push|go into|ask about)|keep it light|leave it there|not ready to (?:discuss|explain)|rather not (?:talk|say)|no details)\b"
)
_DEPEND = re.compile(
    r"\b(?:only (?:talk to|trust|need) you|only you understand|stopped (?:calling|seeing) (?:my )?friends|can't cope without you|need you (?:every|all)|ignore everyone else|rather talk to you than)\b"
)
_PROMPT = re.compile(
    r"\?|？|\b(?:tell me more|walk me through|say more|what about|i wonder if|i'd love to hear|help me understand)\b",
    re.I,
)
_INVITE = re.compile(
    r"\b(?:ask me|you can ask|help me explore|let's dig deeper|i want to talk about)\b"
)
_LIGHT = re.compile(
    r"\b(?:a bit of a disaster|just peachy|love that for me|could be worse|not ideal|no big deal|perfect timing|of course it did)\b|🙃"
)
_CAUSE = re.compile(
    r"\b(?:i feel|i'm|i was|i felt)\b.{1,72}\b(?:because|after|since|when|about)\b"
)
_FUN = re.compile(r"\b(?:joke|make me laugh|cheer me up with humour|something funny)\b")
_MODES = {
    "vent": r"\b(?:vent|let me rant|just listen|no advice)\b",
    "explore": r"\b(?:make sense of|help me understand|talk (?:this|it) through|explore why)\b",
    "plan": r"\b(?:plan|next step|help me decide|what can i do)\b",
    "casual": r"\b(?:just chat|change the subject|for fun|keep it light|casual chat)\b",
}


def _mode(value: str) -> str:
    hits = [
        (m.start(), key) for key, rx in _MODES.items() for m in re.finditer(rx, value)
    ]
    return max(hits, default=(-1, ""))[1]


def _signals(
    direct: str, users: list[str], facts: dict[str, str], p: Guidance
) -> dict[str, str]:
    rules = {}
    mode = "draft" if p.draft else _mode(direct)
    prior = next((v for t in reversed(users) if (v := _mode(t))), "")
    if mode:
        rules["intent_" + mode] = {
            "vent": "Leave room to vent.",
            "explore": "Explore their perspective at their pace.",
            "casual": "Keep things conversational.",
            "plan": "Stay with the practical goal.",
            "draft": "Focus only on the requested wording.",
        }[mode]
        if prior and prior != mode:
            rules["switch"] = "Follow the new request. Keep independent boundaries."
    if _LIGHT.search(direct):
        rules["understatement"] = (
            "Understatement or irony is possible. Leave the emotional intensity open."
        )
    if _CAUSE.search(direct):
        rules["link"] = (
            "Connect only the cause they named to their stated feeling. A sequence alone does not establish cause."
        )
    if "feeling_older" in facts and re.search(
        r"\b(?:feel|feeling|felt|changed|before|then|now)\b", direct
    ):
        rules["trajectory"] = (
            "Distinguish earlier, intermediate and current feelings. Do not assume linear progress."
        )
    if re.search(
        r"\b(?:quick detour|side note|briefly change|before we go back|pause that topic)\b",
        direct,
    ):
        rules["detour"] = (
            "Answer this aside separately. Only resume the prior topic on invitation."
        )
    if _DEPEND.search(direct) and any(_DEPEND.search(u) for u in users):
        rules["reliance"] = (
            "Repeated reliance cues. Acknowledge connection without reciprocating dependence. Support independent choices and trusted relationships."
        )
    if _FUN.search(direct) and not (p.draft or p.repair or p.listening):
        if re.search(
            r"\b(?:death|died|funeral|grief|abuse|hurt|lost my|scared|trauma)\b",
            " ".join([*users[-1:], direct]),
        ):
            rules["restraint"] = (
                "Keep humour away from the painful subject. Avoid jokes at anyone's expense."
            )
        else:
            rules["humour"] = (
                "Gentle humour was invited. Keep it kind, brief and unrelated to personal vulnerabilities."
            )
    if p.repair or re.search(
        r"\b(?:you got (?:it|me) wrong|you missed what i meant|that isn't what i said)\b",
        direct,
    ):
        rules["repair"] = (
            "Own the specific mismatch. Use the corrected meaning, avoid guessing, and don't ask them to repeat the whole story."
        )
    return rules


def steer(
    p: Guidance, text: str, history: list[dict[str, str]], facts: dict[str, str]
) -> Guidance:
    direct = _direct_request(text)
    users = [_direct_request(m["content"]) for m in history if m["role"] == "user"]
    prior = [m["content"] for m in history if m["role"] == "assistant"][-3:]
    rules = _signals(direct, users, facts, p)
    depth = next(
        (
            bool(_DEPTH.search(s))
            for s in reversed([*users, direct])
            if _DEPTH.search(s) or _INVITE.search(s)
        ),
        False,
    )
    budget = sum(bool(_PROMPT.search(v)) for v in prior) >= 2
    if not p.draft and (depth or (budget and not _INVITE.search(direct))):
        rules["depth" if depth else "question_budget"] = (
            "Use a statement. Avoid questions and indirect requests for more detail."
        )
        p = replace(p, no_probe=True)
    if len(re.findall(r"\?|？", text)) >= 2 or re.search(
        r"\bboth\b|\band (?:also |then )?(?:write|explain|compare|suggest|give me)\b",
        direct,
    ):
        rules["multipart"] = (
            "Cover each requested part, including any requested format or limit."
        )
    if (log := trace.get()) is not None:
        log.setdefault("rules", []).extend(rules)
    return replace(
        p,
        note=" ".join(dict.fromkeys([p.note, *rules.values()])).strip(),
        repair=p.repair or "repair" in rules,
    )


def compact(*parts: str) -> str:
    """Remove verbatim duplicated guidance sentences only. Preserve priority and order."""
    return " ".join(
        dict.fromkeys(
            sentence
            for part in parts
            for sentence in re.split(r"(?<=[.!?])\s+", part.strip())
            if sentence
        )
    )


def _shape(text: str) -> str:
    return re.sub(r"\b(?:[a-z]{5,}|\d+)\b", "_", text.lower()).strip()


def _draft_issue(request: str, answer: str) -> bool:
    negative = r"\b(?:cannot|can't|won't|do not|don't|will not|not able|unable to)\b"
    if (
        re.search(negative, request, re.I)
        and not re.search(negative, answer, re.I)
        and re.search(r"\bi (?:can|will|agree|promise)\b", answer, re.I)
    ):
        return True
    return bool(
        re.search(r"\bi (?:promise|guarantee|commit to)\b", answer, re.I)
        and not re.search(r"\b(?:promise|guarantee|commit)\b", request, re.I)
    )


def review(
    text: str, answer: str, history: list[dict[str, str]], policy: Guidance
) -> set[str]:
    issues = set()
    prior = [m["content"] for m in history if m["role"] == "assistant"]
    users = [m["content"] for m in history if m["role"] == "user"] + [text]
    s = answer.casefold().replace("’", "'")
    if len(s.split()) >= 6 and any(_shape(s) == _shape(v) for v in prior[-4:]):
        issues.add("template")
    if any(
        s.startswith(prefix) and any(v.lower().startswith(prefix) for v in prior[-3:])
        for prefix in (
            "that sounds",
            "it sounds like",
            "i hear you",
            "it's understandable",
            "your feelings are valid",
            "it makes sense",
        )
    ):
        issues.add("validation_loop")
    if policy.draft:
        from .conversation_policy import _DRAFT

        request = next(
            (u for u in reversed(users) if _DRAFT.search(_direct_request(u))), text
        )
        if _draft_issue(request.replace("’", "'"), s):
            issues.add("draft_drift")
        return issues
    if policy.listening and re.search(
        r"\b(?:have you thought about|what if you|would it help to|i wonder if you could|maybe it's time to|you might want to|could you try)\b",
        s,
    ):
        issues.add("disguised_advice")
    if (policy.no_probe or policy.quiet) and _PROMPT.search(s):
        issues.add("probing")
    if re.search(
        r"\b(?:just stay positive|look on the bright side|everything happens for a reason|at least it's not worse|just get over it)\b",
        s,
    ):
        issues.add("minimising")
    if re.search(
        r"\b(?:they|he|she|everyone) (?:definitely|obviously|clearly) (?:hate|hates|wanted|wants|meant|did|lied|thinks)\b|\byou're absolutely right (?:that|about)\b",
        s,
    ):
        issues.add("mind_reading")
    if re.search(
        r"\b(?:i (?:have |already )?(?:alerted|messaged|reported|notified|transferred|forwarded|looked up|tracked)|i(?:'m| am) (?:monitoring|tracking|watching)|i(?:'ll| will) (?:remind|monitor|check on|keep an eye on|reach out to))\b",
        s,
    ):
        issues.add("outside_action")
    if re.search(
        r"\b(?:you (?:were|must be) (?:abandoned|betrayed|bullied)|your (?:divorce|diagnosis|trauma|childhood abuse))\b",
        s,
    ) and not any(
        word in " ".join(users).lower()
        for word in (
            "abandon",
            "betray",
            "bullied",
            "divorce",
            "diagnos",
            "trauma",
            "abuse",
        )
    ):
        issues.add("invented_experience")
    if "your " in s:
        if any(
            name.casefold() not in " ".join(users).casefold().split()
            and not re.search(r"\b" + re.escape(name) + r"\b", " ".join(users), re.I)
            for name in re.findall(
                r"\b[Yy]our (?:sister|brother|colleague|friend|partner|mother|father|boss) ([A-Z][a-z]+)\b",
                answer,
            )
        ):
            issues.add("invented_experience")
    if text.count("?") >= 2 and len(re.findall(r"[.!?](?:\s|$)", answer)) < 2:
        issues.add("check_coverage")
    return issues


def repair_output(issues: set[str], answer: str) -> str | None:
    remedies = {
        "outside_action": "I can help here in this chat. I can't contact people, send reminders or monitor what happens outside it.",
        "draft_drift": "I may have changed your meaning. I'll leave that wording aside so it doesn't make a commitment for you.",
        "mind_reading": "I can't know what they intended from this alone.",
        "invented_experience": "I shouldn't assume what happened to you.",
        "minimising": "I don't want to make light of what happened.",
        "disguised_advice": "I'm listening. I'll leave the suggestions aside.",
    }
    for key, value in remedies.items():
        if key in issues:
            return value
    if "probing" in issues:
        return (
            " ".join(
                part
                for part in re.split(r"(?<=[.!?？])\s+", answer)
                if not _PROMPT.search(part)
            )
            or "I'm listening."
        )
    if issues & {"template", "validation_loop"}:
        rest = re.split(r"(?<=[.!])\s+", answer, maxsplit=1)
        if len(rest) == 2 and re.match(
            r"^(?:that sounds|it sounds like|i hear you|it makes sense|your feelings are valid)",
            rest[0],
            re.I,
        ):
            return rest[1]
    return None
