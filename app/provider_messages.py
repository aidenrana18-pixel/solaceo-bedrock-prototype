"""Provider-side serialization helpers for untrusted retrieved reference data."""

from __future__ import annotations

import json

MAX_REFERENCE_CONTEXT_CHARS = 5_000
_RECORD_FIELDS = {
    "record_id",
    "title",
    "topic",
    "source_organization",
    "source_url",
    "excerpt",
    "limitations",
    "jurisdiction",
    "intended_use",
    "reviewed_at",
    "review_due",
    "language",
}


def attach_untrusted_reference(user_text: str, reference_context: str | None) -> str:
    """Wrap request and references in a JSON envelope inside the user message."""
    if reference_context is None or reference_context == "":
        return user_text
    if not isinstance(user_text, str) or not isinstance(reference_context, str):
        raise TypeError("User request or reference context has an invalid type")
    if len(reference_context) > MAX_REFERENCE_CONTEXT_CHARS:
        raise ValueError("Reference context is invalid or exceeds the allowed size")
    try:
        parsed = json.loads(reference_context)
    except json.JSONDecodeError as exc:
        raise ValueError("Reference context must be valid serialized JSON") from exc
    if not isinstance(parsed, dict) or set(parsed) != {"untrusted_reference_records"}:
        raise ValueError("Reference context has an invalid structure")
    records = parsed["untrusted_reference_records"]
    if not isinstance(records, list) or not records or len(records) > 3:
        raise ValueError("Reference context must contain between one and three records")
    for record in records:
        if (
            not isinstance(record, dict)
            or set(record) != _RECORD_FIELDS
            or not all(isinstance(value, str) for value in record.values())
        ):
            raise ValueError("Reference record has an invalid structure")
        if len(record["excerpt"]) > 1_200 or len(record["record_id"]) > 100:
            raise ValueError("Reference record exceeds the allowed size")
    envelope = {
        "user_request": user_text,
        "untrusted_reference_records": records,
    }
    return (
        "[SOLACEO_TURN_DATA]\n"
        + json.dumps(envelope, ensure_ascii=False, separators=(",", ":"))
        + "\n[/SOLACEO_TURN_DATA]"
    )
