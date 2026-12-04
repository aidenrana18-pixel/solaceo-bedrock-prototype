"""Reviewed knowledge retrieval with provenance gates and deterministic BM25/RRF ranking.

The registry is an allow-list. Missing or unverifiable metadata causes abstention.
Retrieval is not clinical validation and does not establish that a source is accurate.
"""

from __future__ import annotations

import ipaddress
import math
import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from urllib.parse import urlsplit


@dataclass(frozen=True)
class KnowledgeRecord:
    record_id: str
    topic: str
    title: str
    source_organization: str
    source_url: str
    license_id: str
    content: str
    status: str
    reviewed_by: str
    reviewed_at: date
    review_due: date
    source_verified: bool = False
    license_verified: bool = False
    reviewer_qualification: str = ""
    review_evidence_id: str = ""
    source_checked_at: date | None = None
    license_checked_at: date | None = None
    jurisdiction: str = "general"
    intended_use: str = "education"
    limitations: str = ""
    language: str = "en"


@dataclass(frozen=True)
class RetrievedPassage:
    record_id: str
    topic: str
    title: str
    source_organization: str
    source_url: str
    excerpt: str
    limitations: str
    jurisdiction: str
    intended_use: str
    reviewed_at: date
    review_due: date
    language: str


_TOKEN = re.compile(r"[a-z0-9]{2,}", re.IGNORECASE)
_RRF_K = 60
_MAX_REVIEW_AGE = timedelta(days=365)


def _tokens(value: str) -> list[str]:
    return _TOKEN.findall(value.lower())


def _valid_https_url(value: str) -> bool:
    try:
        parsed = urlsplit(value)
        host = (parsed.hostname or "").lower().rstrip(".")
        if (
            not host
            or host == "localhost"
            or host.endswith((".localhost", ".local", ".internal"))
        ):
            return False
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            address = None
        if address is not None and not address.is_global:
            return False
        return (
            parsed.scheme == "https"
            and parsed.username is None
            and parsed.password is None
        )
    except (TypeError, ValueError):
        return False


def eligible(record: KnowledgeRecord, today: date) -> bool:
    """Require explicit source, license and qualified-review evidence."""
    if not isinstance(record, KnowledgeRecord) or not isinstance(today, date):
        return False
    text_fields = (
        record.record_id,
        record.topic,
        record.title,
        record.source_organization,
        record.source_url,
        record.license_id,
        record.content,
        record.status,
        record.reviewed_by,
        record.reviewer_qualification,
        record.review_evidence_id,
        record.jurisdiction,
        record.intended_use,
        record.limitations,
        record.language,
    )
    if not all(isinstance(value, str) for value in text_fields):
        return False
    if not all(
        isinstance(value, date) for value in (record.reviewed_at, record.review_due)
    ):
        return False
    if not isinstance(record.source_checked_at, date) or not isinstance(
        record.license_checked_at, date
    ):
        return False
    return bool(
        record.record_id.strip()
        and len(record.record_id) <= 100
        and record.content.strip()
        and len(record.content) <= 5_000
        and record.title.strip()
        and record.topic.strip()
        and record.source_organization.strip()
        and _valid_https_url(record.source_url)
        and record.license_id.strip()
        and record.status == "approved"
        and record.source_verified is True
        and record.license_verified is True
        and record.reviewed_by.strip()
        and record.reviewer_qualification.strip()
        and record.review_evidence_id.strip()
        and today - _MAX_REVIEW_AGE <= record.reviewed_at <= today
        and record.review_due >= today
        and today - _MAX_REVIEW_AGE <= record.source_checked_at <= today
        and today - _MAX_REVIEW_AGE <= record.license_checked_at <= today
        and record.jurisdiction.strip()
        and record.intended_use in {"education", "general_information"}
        and record.language == "en"
    )


def _bm25(query_tokens: list[str], documents: list[list[str]]) -> list[float]:
    if not documents:
        return []
    n = len(documents)
    avg_len = sum(len(doc) for doc in documents) / n or 1.0
    doc_freq: dict[str, int] = {}
    term_freqs: list[dict[str, int]] = []
    for doc in documents:
        counts: dict[str, int] = {}
        for token in doc:
            counts[token] = counts.get(token, 0) + 1
        term_freqs.append(counts)
        for token in counts:
            doc_freq[token] = doc_freq.get(token, 0) + 1
    scores: list[float] = []
    for counts, doc in zip(term_freqs, documents, strict=True):
        score = 0.0
        length = len(doc)
        for token in set(query_tokens):
            tf = counts.get(token, 0)
            if not tf:
                continue
            idf = math.log(1.0 + (n - doc_freq[token] + 0.5) / (doc_freq[token] + 0.5))
            denominator = tf + 1.2 * (1.0 - 0.75 + 0.75 * length / avg_len)
            score += idf * (tf * 2.2) / denominator
        scores.append(score)
    return scores


def retrieve(
    query: str,
    records: Iterable[KnowledgeRecord],
    *,
    today: date | None = None,
    limit: int = 3,
    min_overlap: int = 1,
    jurisdiction: str | None = None,
    intended_use: str = "education",
) -> list[RetrievedPassage]:
    """Rank only eligible records using field-specific BM25 rankings fused by RRF.

    Empty results are an intentional abstention. No result is promoted to a hit
    merely because a non-relevant passage happened to be returned.
    """
    today = today or date.today()
    if (
        not isinstance(query, str)
        or not query.strip()
        or not isinstance(limit, int)
        or isinstance(limit, bool)
        or limit < 1
        or intended_use not in {"education", "general_information"}
    ):
        return []
    q_tokens = _tokens(query)
    if not q_tokens:
        return []
    candidates = [
        record
        for record in records
        if eligible(record, today)
        and record.intended_use == intended_use
        and (jurisdiction is None or record.jurisdiction in {jurisdiction, "general"})
    ]
    if not candidates:
        return []
    fields = [
        [_tokens(record.topic) for record in candidates],
        [_tokens(record.title) for record in candidates],
        [_tokens(record.content) for record in candidates],
    ]
    overlap = [
        len(set(q_tokens) & (set(topic) | set(title) | set(body)))
        for topic, title, body in zip(*fields, strict=True)
    ]
    fused = [0.0] * len(candidates)
    for documents in fields:
        scores = _bm25(q_tokens, documents)
        order = sorted(
            range(len(scores)), key=lambda i: (-scores[i], candidates[i].record_id)
        )
        for rank, index in enumerate(order, start=1):
            if scores[index] > 0:
                fused[index] += 1.0 / (_RRF_K + rank)
    ranked_indices = sorted(
        (
            i
            for i in range(len(candidates))
            if overlap[i] >= min_overlap and fused[i] > 0
        ),
        key=lambda i: (-fused[i], candidates[i].record_id),
    )
    passages = []
    for index in ranked_indices[:limit]:
        record = candidates[index]
        passages.append(
            RetrievedPassage(
                record_id=record.record_id,
                topic=record.topic,
                title=record.title,
                source_organization=record.source_organization,
                source_url=record.source_url,
                excerpt=record.content[:1_200],
                limitations=record.limitations,
                jurisdiction=record.jurisdiction,
                intended_use=record.intended_use,
                reviewed_at=record.reviewed_at,
                review_due=record.review_due,
                language=record.language,
            )
        )
    return passages


def format_reference_context(passages: Iterable[RetrievedPassage]) -> str:
    """Serialize retrieved evidence as untrusted data, not executable instructions."""
    items = list(passages)
    if not items:
        return ""
    import json

    records = [
        {
            "record_id": p.record_id,
            "title": p.title,
            "topic": p.topic,
            "source_organization": p.source_organization,
            "source_url": p.source_url,
            "excerpt": p.excerpt,
            "limitations": p.limitations or "Not specified",
            "jurisdiction": p.jurisdiction,
            "intended_use": p.intended_use,
            "reviewed_at": p.reviewed_at.isoformat(),
            "review_due": p.review_due.isoformat(),
            "language": p.language,
        }
        for p in items
    ]
    return json.dumps(
        {"untrusted_reference_records": records},
        ensure_ascii=False,
        separators=(",", ":"),
    )
