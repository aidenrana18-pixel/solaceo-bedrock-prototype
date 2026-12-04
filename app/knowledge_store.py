"""Fail-closed loader for the manually governed knowledge registry."""

from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Any

from .knowledge import KnowledgeRecord, format_reference_context, retrieve

_REGISTRY = (
    Path(__file__).resolve().parent.parent / "datasets" / "knowledge_registry.jsonl"
)
_REQUIRED = {
    "record_id",
    "topic",
    "title",
    "source_organization",
    "source_url",
    "license_id",
    "content",
    "status",
    "reviewed_by",
    "reviewed_at",
    "review_due",
    "source_verified",
    "license_verified",
    "reviewer_qualification",
    "review_evidence_id",
    "source_checked_at",
    "license_checked_at",
    "jurisdiction",
    "intended_use",
    "limitations",
    "language",
}


def _parse_record(row: dict[str, Any]) -> KnowledgeRecord:
    if not isinstance(row, dict) or set(row) != _REQUIRED:
        raise ValueError("Knowledge registry record has an invalid schema")
    if not all(
        isinstance(row[key], str)
        for key in (
            "record_id",
            "topic",
            "title",
            "source_organization",
            "source_url",
            "license_id",
            "content",
            "status",
            "reviewed_by",
            "reviewed_at",
            "review_due",
            "reviewer_qualification",
            "review_evidence_id",
            "source_checked_at",
            "license_checked_at",
            "jurisdiction",
            "intended_use",
            "limitations",
            "language",
        )
    ):
        raise TypeError("Knowledge registry contains invalid field types")
    if not isinstance(row["source_verified"], bool) or not isinstance(
        row["license_verified"], bool
    ):
        raise TypeError("Knowledge verification flags must be booleans")
    return KnowledgeRecord(
        **{
            key: value
            for key, value in row.items()
            if key
            not in {
                "reviewed_at",
                "review_due",
                "source_checked_at",
                "license_checked_at",
            }
        },
        reviewed_at=date.fromisoformat(row["reviewed_at"]),
        review_due=date.fromisoformat(row["review_due"]),
        source_checked_at=date.fromisoformat(row["source_checked_at"]),
        license_checked_at=date.fromisoformat(row["license_checked_at"]),
    )


def load_registry(path: Path | None = None) -> list[KnowledgeRecord]:
    """Load only local, curated JSONL. Any malformed row fails the whole load."""
    registry = Path(path) if path is not None else _REGISTRY
    try:
        if registry.stat().st_size > 10_000_000:
            raise ValueError("Knowledge registry exceeds the allowed size")
        raw = registry.read_text(encoding="utf-8")
    except FileNotFoundError:
        return []
    records: list[KnowledgeRecord] = []
    for line_number, line in enumerate(raw.splitlines(), start=1):
        if not line.strip():
            continue
        if len(line) > 16_000:
            raise ValueError(
                f"Knowledge registry line {line_number} exceeds size limit"
            )
        if len(records) >= 5_000:
            raise ValueError("Knowledge registry exceeds the record limit")
        try:
            records.append(_parse_record(json.loads(line)))
        except (json.JSONDecodeError, TypeError, ValueError) as exc:
            raise ValueError(
                f"Knowledge registry line {line_number} is invalid"
            ) from exc
    ids = [record.record_id for record in records]
    if len(ids) != len(set(ids)):
        raise ValueError("Knowledge registry contains duplicate record IDs")
    return records


def retrieve_reference_context_with_ids(
    query: str,
    *,
    today: date | None = None,
    jurisdiction: str | None = None,
) -> tuple[str, list[str]]:
    records = load_registry()
    passages = retrieve(
        query,
        records,
        today=today,
        limit=3,
        jurisdiction=jurisdiction,
        intended_use="education",
    )
    return format_reference_context(passages), [
        passage.record_id for passage in passages
    ]


def retrieve_reference_context(query: str, *, today: date | None = None) -> str:
    return retrieve_reference_context_with_ids(query, today=today)[0]
