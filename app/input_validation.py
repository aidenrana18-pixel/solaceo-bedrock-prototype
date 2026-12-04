"""Conservative request normalization and a separate safety-matching view."""

import unicodedata

# U+200C ZERO WIDTH NON-JOINER and U+200D ZERO WIDTH JOINER are meaningful
# shaping/orthographic characters in multiple writing systems. Preserve them
# in the text delivered to the model. U+200B is treated as a word separator;
# U+FEFF is a byte-order mark and is removed from message content.
SAFETY_IGNORABLE_FORMATS = {"\u200c", "\u200d", "\ufeff"}


def normalize_message(value: str) -> str:
    """Normalize user-visible/model text without deleting meaningful join controls."""
    if not isinstance(value, str):
        raise ValueError("Message must be text.")
    normalized = unicodedata.normalize("NFC", value)
    cleaned = []
    for char in normalized:
        if char == "\ufeff":
            continue
        if char == "\u200b":
            cleaned.append(" ")
            continue
        category = unicodedata.category(char)
        if category == "Cc" and char not in {"\n", "\r", "\t"}:
            continue
        cleaned.append(char)
    normalized = "".join(cleaned).replace("\r", "\n")
    normalized = " ".join(
        part.strip() for part in normalized.splitlines() if part.strip()
    )
    normalized = " ".join(normalized.split())
    if not normalized:
        raise ValueError("Message must not be empty.")
    return normalized


def safety_match_text(value: str) -> str:
    """Build a matching-only view that ignores invisible format controls.

    This view is used only for deterministic safety pattern matching and
    evidence extraction. The original normalized text, including join controls,
    remains intact for conversation history and model context.
    """
    if not isinstance(value, str):
        raise ValueError("Message must be text.")
    normalized = unicodedata.normalize("NFC", value)
    matching = []
    for char in normalized:
        if char == "\u200b":
            matching.append(" ")
            continue
        if char in SAFETY_IGNORABLE_FORMATS or unicodedata.category(char) == "Cf":
            continue
        matching.append(char)
    return normalize_message("".join(matching))
