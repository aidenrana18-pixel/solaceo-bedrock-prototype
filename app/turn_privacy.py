"""Private turns are processed for the current reply only. Keep no text in session history."""

import re

NEXT = "[Next message excluded from conversation memory]"
PRIVATE = "[Private turn]"
CAUTION = "[Private turn with pending safety check]"
OTHER = "[Private turn with reported speaker]"
RECEIPT = "I'll leave your next message and my reply out of future chat context. They’ll still be visible here and processed for this reply, including safety checks."
_REQUEST = re.compile(
    r"^(?:please )?(?:(?:don['’]t|do not|never) (?:remember|save|store|keep) (?:what i['’]m about to say|what i am about to say|my next message|the next (?:message|thing i say))|(?:keep |make )?(?:my |the )?next (?:message|turn) (?:private|off the record)|off the record|don['’]t save this)[.!? ]*$",
    re.I,
)
_INLINE = re.compile(
    r"^(?:please )?(?:(?:don['’]t|do not) (?:save|remember|store|keep) this|off the record|private (?:message|turn)|keep this (?:private|off the record)|between us)[,:.! —-]+(?=\S)",
    re.I,
)


def private_content(text: str) -> str:
    return _INLINE.sub("", text, count=1)


def private_marker(
    text: str, history: list[dict[str, str]], *, force: bool = False
) -> str | None:
    if _REQUEST.fullmatch(text):
        return NEXT
    if not (
        force
        or _INLINE.match(text)
        or (len(history) >= 2 and history[-2]["content"] == NEXT)
    ):
        return None
    clean = text.casefold().replace("’", "'")
    if re.search(
        r"\b(?:i(?:'m| am) scared of myself|i don't trust myself tonight)\b", clean
    ):
        return CAUTION
    if re.search(
        r"\b(?:my (?:friend|brother|sister|roommate|partner|son|daughter|colleague|coworker)|someone i know|a friend of mine)\b",
        clean,
    ):
        return OTHER
    return PRIVATE


def context_only(history: list[dict[str, str]]) -> list[dict[str, str]]:
    return [
        m
        for i in range(0, len(history), 2)
        if history[i]["content"] not in {NEXT, PRIVATE, CAUTION, OTHER}
        for m in history[i : i + 2]
    ]


def stored_reply(message: str, reply: str) -> str:
    return PRIVATE if message in {PRIVATE, CAUTION, OTHER} else reply
