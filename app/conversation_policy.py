"""Fixed guidance for a turn. Never interpolate conversation text into instructions."""

import re
from dataclasses import dataclass

from .conversation_signals import continuity, normalise_cues, pacing


@dataclass(frozen=True)
class Guidance:
    note: str
    quiet: bool
    closing: bool
    exclusive: bool
    listening: bool
    ongoing: bool = False
    stop: bool = False
    draft: bool = False
    asking_draft: bool = False
    repair: bool = False
    practical: bool = False
    pace: str = ""
    no_probe: bool = False
    young: bool = False
    limits: frozenset[str] = frozenset()


_NO_QUESTIONS = re.compile(
    r"\b(?:no (?:more |further |follow[ -]up |advice or )?questions|(?:don't|do not|stop) ask(?:ing)? (?:me|questions)|"
    r"(?:don't|do not) (?:want|need) (?:any )?(?:more )?questions|without (?:any )?questions)\b"
)
_ASK = re.compile(
    r"\b(?:you can ask|feel free to ask|questions are (?:ok(?:ay)?|fine|welcome)|ask me a question|what would you ask me)\b"
)
_LISTEN = re.compile(
    r"\b(?:stop giving me advice|i didn't ask for advice|stop trying to fix (?:it|this|everything)|(?:i am |i'm )?not (?:looking for|asking for) (?:any )?(?:advice|solutions|suggestions)|(?:let me|can i) (?:just )?vent|no (?:more |financial |unsolicited )?(?:advice|solutions|tips|suggestions)|just listen|(?:i )?just (?:need|want) (?:someone|you) to listen|i know what i should do|(?:just )?(?:need|want) to (?:vent|be heard)|"
    r"(?:don't|do not) (?:want|need|give me|offer) (?:any )?(?:advice|solutions|tips|suggestions)|"
    r"(?:don't|do not) (?:try to )?fix (?:it|this)|without (?:giving )?advice)\b"
)
_DRAFT = re.compile(
    r"\b(?:what (?:should|can|could) i (?:text|write|say)|(?:help me |please |can you |could you )?"
    r"(?:draft|write|compose) (?:me )?(?:a |an |the |my )?(?:(?:short|brief|quick|gentle|polite|friendly|casual|professional|firm) ){0,2}(?:message|text|reply|email|note|apology|boundary|letter)|help me (?:reply|respond|word|write to)|(?:write|draft) something|(?:text|message) (?:them|her|him) (?:asking|to ask))\b"
)
_HELP = re.compile(
    r"\b(?:what (?:else )?(?:should|can|could) i (?:do|try)|how (?:can|do|should) i|"
    r"(?:i(?:'m| am) ready for|i could use|i want) (?:your |some )?(?:advice|suggestions|ideas)|help me solve this|compare my options|help me weigh|(?:help me |please )(?:write|draft|plan|decide|choose|figure|prepare)|"
    r"(?:i want|give me|i'd like|i could use) (?:some )?(?:advice|ideas|suggestions|a plan)|"
    r"(?:give me|suggest|what is|what's) (?:one|a) (?:small |first |practical )?(?:step|next step)|any (?:ideas|advice|suggestions)(?=\s*\?))\b"
)
_STOP = re.compile(
    r"(?:i (?:want|need) to stop(?: talking)?|let's stop(?: here)?|(?:please )?stop(?: here)?|i don't want to talk anymore)"
)
_CLOSE = re.compile(
    r"(?:bye|good ?night|goodbye|(?:i'm|i am) done (?:for tonight|for now|talking)|"
    r"that's (?:all|enough)(?: for (?:now|today|tonight))?|i(?:'m| am) going to bed|talk later)"
)
_EXCLUSIVE = re.compile(
    r"(?:you(?:'re| are) (?:the )?only (?:one|person) i (?:need|have|trust|can talk to)|"
    r"i (?:only need|need only) you|i don't need anyone else(?: now| if i have you)?|"
    r"promise (?:me )?you(?:'ll| will) (?:never leave me|always be here)|"
    r"can you be my only (?:friend|support))"
)


def _last_match(
    text: str, old: bool, enable: re.Pattern[str], disable: re.Pattern[str]
) -> bool:
    """When the person changes direction within a turn, respect the last cue."""
    matches = [
        (m.start(), value)
        for pattern, value in ((enable, True), (disable, False))
        for m in pattern.finditer(text)
    ]
    return max(matches)[1] if matches else old


def _note(s: str, listening: bool, quiet: bool) -> str:
    if _DRAFT.search(s) and not listening:
        note = "Output only a ready-to-send draft in the user's voice. Address the actual issue with the right person. Skip preambles and commentary. Keep a question addressed to the recipient when requested."
    elif _HELP.search(s) and not listening:
        note = "Give the requested practical help directly. Start with one proportionate action. Use their stated constraints and skip anything already tried or declined. Include concrete wording or an example when useful."
    elif listening:
        note = "Listen only. Reflect one specific detail. No advice, solutions, exercises or offers of help."
    else:
        note = "For a disclosure, respond to one meaningful detail. Let a reflection stand unless one question would help. Answer direct requests."
    if re.search(
        r"\b(?:actually|i meant|i mean|correction|that's not|you misunderstood|sorry,? my)\b",
        s,
    ):
        note += " Accept any correction immediately. Use the corrected detail and drop the superseded one."
    if quiet:
        note += " No follow-up questions or invitations to elaborate."
    return note


_REVISION = re.compile(
    r"(?:(?:please )?make (?:it|that) )?(?:shorter|longer|warmer|softer|friendlier|more casual|more polite|more professional|firmer|kinder|more direct|less formal|try again)(?: please)?[.! ]*"
)


def _direct_request(turn: str) -> str:
    text = normalise_cues(turn)
    text = re.sub(r""""[^"]*"|“[^”]*”|(?<!\w)['‘].+?'(?!\w)""", "", text)
    # A refusal can itself contain a complete, positive-sounding request.
    text = re.sub(
        r"\b(?:don't|do not|never) (?:want you to )?(?:ask me a question|ask me anything|ask questions)\b",
        "no questions",
        text,
    )
    text = re.sub(
        r"\b(?:don't|do not|never) (?:want you to )?give me (?:any |your )?(?:advice|suggestions|ideas)\b",
        "no advice",
        text,
    )
    return re.sub(
        r"\b(?:don't|do not|never) (?:want you to )?(?:just listen|(?:help me )?(?:write|draft|compose)\b[^,.!?;]*)",
        "",
        text,
    )


def guidance(
    text: str, history: list[dict[str, str]] | None, previous: Guidance | None = None
) -> Guidance:
    turns = [m["content"] for m in history or [] if m["role"] == "user"]
    previous_direct = [_direct_request(turn) for turn in turns]
    s = text.lower().replace("’", "'").strip()
    direct = _direct_request(text)
    quiet, listening, ongoing = _preferences(previous_direct, direct, previous)
    phrase = re.sub(r"^(?:(?:ok(?:ay)?|thanks|thank you)[,.! ]+){1,3}", "", s).rstrip(
        ".! ?"
    )
    stop = bool(
        _STOP.fullmatch(
            re.sub(r"(?: for now| for today)?[,]? please$| for now$", "", phrase)
        )
    )
    closing = stop or bool(_CLOSE.fullmatch(phrase))
    draft_request = direct
    if _REVISION.fullmatch(direct):
        for earlier in reversed(turns):
            intent = _direct_request(earlier)
            if not _REVISION.fullmatch(intent):
                if _DRAFT.search(intent):
                    draft_request = intent
                break
    draft = bool(_DRAFT.search(draft_request)) and not listening
    asking = draft and bool(
        re.search(
            r"\b(?:ask(?:s|ing)?|question|if i can|whether)\b",
            _NO_QUESTIONS.sub("", draft_request),
        )
    )
    repair = bool(
        re.search(
            r"\b(?:you(?:'re| are) (?:not (?:getting it|listening)|repeating yourself|making (?:things|that) up)|you misunderstood|you missed (?:it|the point)|that's not (?:it|what i meant)|i already told you|stop repeating yourself)\b",
            direct,
        )
    )
    note = _note(draft_request if draft else direct, listening, quiet)
    pace = pacing(direct) if not draft else ""
    note += " " + continuity(direct, previous_direct)
    if pace in {"fragment", "acknowledge"}:
        note += " Keep this to one short acknowledgment. No probing, guessed feelings or unsolicited steps."
    if pace == "invite":
        note += " A few welcoming words are enough. Let them speak."
    if re.search(
        r"\b(?:too long|too much text|short version|tl;?dr|be briefer)\b", direct
    ):
        note += " Recover from an overlong answer. Give only the essential point in one sentence."
        pace = "brief"
    if re.search(
        r"\b(?:you're assuming|you assumed|i never said|you made that up|that didn't happen|that's not how i feel)\b",
        direct,
    ):
        repair = True
        note += " Withdraw the unsupported assumption explicitly. Leave their feelings and motives for them to name."
    if listening and re.search(
        r"\b(?:stop giving me advice|i didn't ask for advice|i wasn't asking for advice)\b",
        direct,
    ):
        repair = True
        listening = True
        draft = asking = False
        note = (
            _note("", True, quiet)
            + " Acknowledge the unwanted advice once and return to listening."
        )

    if re.search(
        r"\b(?:you already (?:said|asked|suggested)|we already (?:discussed|tried)|stop (?:asking|repeating)|you keep (?:asking|saying))\b",
        direct,
    ):
        repair = True
        note += " Do not repeat the previous suggestion or question. Identify what has already been answered or tried."
    if repair:
        note += " Repair the misunderstanding. Briefly own the specific mistake if known. Drop unsupported assumptions, use their correction and avoid repeating your answer. If unsure, leave space for them to explain."
    if asking:
        note += " The question in the requested message is for its recipient. Keep it. Do not ask the user anything."
    if re.search(
        r"\b(?:reassure me|am i (?:wrong|overreacting)|will (?:it|everything) be ok(?:ay)?)\b",
        direct,
    ):
        note += " Offer grounded reassurance without predicting outcomes or endorsing unsupported conclusions."
    return Guidance(
        note,
        quiet,
        closing,
        bool(_EXCLUSIVE.fullmatch(phrase)),
        listening,
        ongoing,
        stop,
        draft,
        asking,
        repair,
        bool(_HELP.search(direct)) and not listening,
        pace,
    )


_PRACTICAL = re.compile(f"{_DRAFT.pattern}|{_HELP.pattern}")


def boundary_reply(policy: Guidance) -> str | None:
    if policy.stop:
        return "We can stop here. Take care."
    if policy.pace == "pause":
        return "Take your time."
    if policy.pace == "disengage":
        return "We can leave it there."
    if policy.closing:
        if policy.ongoing and not policy.listening:
            return "You're welcome to come back and talk. I'm an AI, and if this keeps weighing on you, a therapist or someone you trust could offer support outside this chat too. Take care."
        return "Take care. You're welcome to come back and talk another time."
    if policy.exclusive:
        return "I'm glad you can talk here. I'm an AI, and you deserve support from people in your life too, even if that starts with just one person you trust."
    return None


_ADVICE = re.compile(
    r"(?:^|(?<=[.!?])\s+|\n+)(?:(?:(?:maybe|perhaps) )?you (?:should|could|might (?:try|want to)|need to)|(?:maybe |perhaps )?try |how about |have you (?:tried|considered) |one (?:option|idea) (?:is|would be) |consider |"
    r"my advice |here are (?:some|a few|\d+) (?:tips|steps|ideas)|why don't you )",
    re.IGNORECASE,
)


def respect_boundaries(answer: str, policy: Guidance) -> str:
    """Conservative checks on ordinary generated text, before the output guard."""
    if policy.draft:
        # Keep recipient questions, removing separate coaching prompts.
        answer = re.split(
            r"(?<=[.!?\"”])\s+(?=(?:would you like me|does (?:this|that) (?:sound|work)|want me to|should i (?:change|rewrite))\b)",
            answer,
            maxsplit=1,
            flags=re.IGNORECASE,
        )[0]
        if policy.asking_draft and policy.quiet:
            # Preserve a single recipient question, never append a second prompt.
            first = re.search(r"[?？][”\"]?", answer)
            if first and re.search(r"[?？]", answer[first.end() :]):
                return answer[: first.end()]
        if policy.asking_draft or not policy.quiet:
            return answer
    if (policy.listening or policy.pace in {"fragment", "acknowledge", "invite"}) and (
        advice := _ADVICE.search(answer.strip())
    ):
        answer = answer.strip()[: advice.start()].strip()
        if not answer:
            return "I'm listening. We can leave the advice aside."
    questions = list(re.finditer("[?？]", answer))
    if not questions:
        return answer
    if policy.quiet or policy.pace in {"fragment", "acknowledge", "invite"}:
        # A complete statement or draft can stand without a trailing question.
        prefix = answer[: questions[0].start()]
        complete = re.match(r'^(.+[.!][”"]?)(?:\s|$)', prefix, re.DOTALL)
        if complete:
            return complete.group(1).strip()
        return (
            "I hear you. I'll leave the questions aside."
            if policy.quiet
            else "I'm listening."
        )
    if len(questions) > 1 and not any(char in answer for char in '"“”'):
        return answer[: questions[0].end()]
    return answer


def _preferences(
    prior: list[str], current: str, previous: Guidance | None
) -> tuple[bool, bool, bool]:
    quiet = bool(previous and previous.quiet)
    listening = bool(previous and previous.listening)
    ongoing = bool(previous and previous.ongoing)
    for index, direct in enumerate([*prior, current]):
        if previous is None or index == len(prior):
            quiet = _last_match(direct, quiet, _NO_QUESTIONS, _ASK)
            listening = _last_match(direct, listening, _LISTEN, _PRACTICAL)
        if re.search(
            r"\bi(?:'m| am| have been|'ve been| feel| have felt|'ve felt) (?:really |so )?(?:struggling|lonely|hurting|overwhelmed|feeling low|sad|anxious|exhausted)\b.{0,45}\b(?:for (?:weeks|months|years)|every (?:day|night)|for a long time)\b",
            direct,
        ):
            ongoing = True
        if re.search(r"\b(?:i feel better now|i'm okay now|that's over now)\b", direct):
            ongoing = False
    return quiet, listening, ongoing
