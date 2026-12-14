"""SQLite persistence layer for Solaceo Liquid Glass sanctuary & autonomous state."""

from __future__ import annotations

import json
import math
import os
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import RLock
from typing import Any, TypeVar

DEFAULT_DB_PATH = Path("data/solaceo_app.db")

VALID_PROVIDERS: tuple[str, ...] = ("google", "apple", "local")
VALID_MOODS: tuple[str, ...] = (
    "Calm",
    "Heavy",
    "Anxious",
    "Hopeful",
    "Overwhelmed",
)
VALID_CIRCLES: tuple[str, ...] = (
    "c/late-night",
    "c/small-wins",
    "c/uni-pressure",
    "c/grounding",
)
VALID_ORB_IDS: tuple[str, ...] = (
    "calm_spaces",
    "breath_work",
    "safe_harbor",
    "daily_care",
    "gentle_companion",
    "mood_check",
    "inner_growth",
    "bright_shift",
    "morning_light",
)
VALID_PROPOSAL_STATUSES: tuple[str, ...] = ("pending", "approved", "held")

_HANDLE_ADJECTIVES: tuple[str, ...] = (
    "gentle",
    "quiet",
    "warm",
    "sunlit",
    "calm",
    "soft",
    "harbour",
    "morning",
    "serene",
    "kind",
)
_HANDLE_NOUNS: tuple[str, ...] = (
    "breeze",
    "koala",
    "fern",
    "mist",
    "harbor",
    "cloud",
    "tea",
    "cedar",
    "shore",
    "spark",
)

_SEED_PROPOSALS: tuple[dict[str, Any], ...] = (
    {
        "id": "p1",
        "title": "Gentler pacing for late-night overwhelm",
        "diff_summary": (
            "Before: Immediate 3-step checklist. "
            "Proposed: Warm validation first, then single breath offer."
        ),
        "before_text": "Immediate 3-step checklist.",
        "after_text": "Warm validation first, then single breath offer.",
        "style_directive": (
            "Validate feelings warmly first, then offer a single gentle breath "
            "step before any structured guidance."
        ),
        "chips": ["Empathy +2.6%", "Safety 100%", "Zero Drift \u2713"],
        "status": "pending",
        "empathy_delta": 0.1,
        "safety_score": 100.0,
    },
    {
        "id": "p2",
        "title": "Warmer peer-circle reflection summaries",
        "diff_summary": (
            "Before: Neutral topic recap. "
            "Proposed: Soft affirming takeaway highlighting shared resilience."
        ),
        "before_text": "Neutral topic recap.",
        "after_text": "Soft affirming takeaway highlighting shared resilience.",
        "style_directive": (
            "Include a soft affirming takeaway highlighting shared resilience "
            "when reflecting on peer connection."
        ),
        "chips": ["Empathy +1.8%", "Safety 100%", "Sandbox Tested \u2713"],
        "status": "pending",
        "empathy_delta": 0.1,
        "safety_score": 100.0,
    },
    {
        "id": "p3",
        "title": "Faster crisis grounding handoff",
        "diff_summary": (
            "Before: 2-turn distress confirmation. "
            "Proposed: Immediate gentle AU Lifeline 13 11 14 surface."
        ),
        "before_text": "2-turn distress confirmation.",
        "after_text": "Immediate gentle AU Lifeline 13 11 14 surface.",
        "style_directive": (
            "Keep crisis grounding language immediate, gentle, and clear when "
            "distress signals arise."
        ),
        "chips": ["Safety 100%", "Latency -40ms", "Zero Drift \u2713"],
        "status": "pending",
        "empathy_delta": 0.1,
        "safety_score": 100.0,
    },
)

_SEED_AUDIT_LINES: tuple[tuple[str, str], ...] = (
    ("INIT", "INIT \u00b7 Solaceo Autonomous v4.2 sandbox isolated & verified"),
    ("GATE", "GATE \u00b7 Direct production writes: BLOCKED (strict mode)"),
)

_SEED_CIRCLES_POSTS: tuple[dict[str, Any], ...] = (
    {
        "id": 1,
        "circle": "c/late-night",
        "author_handle": "warm-tea-3am",
        "body": (
            "Couldn\u2019t sleep with my mind racing about next week, so I made "
            "chamomile tea and listened to rain on the roof. Feeling 10% lighter already."
        ),
        "hearts_count": 18,
        "offset_minutes": 14,
        "reply_author": "harbour-mist",
        "reply_body": "Proud of you for pausing instead of doomscrolling.",
    },
    {
        "id": 2,
        "circle": "c/small-wins",
        "author_handle": "quiet-koala",
        "body": (
            "Finally replied to two emails I had been avoiding for a week and "
            "went for a 10-minute walk around the block."
        ),
        "hearts_count": 34,
        "offset_minutes": 60,
        "reply_author": "sunlit-fern",
        "reply_body": "That is huge! Small steps really add up.",
    },
    {
        "id": 3,
        "circle": "c/uni-pressure",
        "author_handle": "harbour-mist",
        "body": (
            "Assignment week feels heavy, but reminding myself that my grades "
            "do not measure my worth as a person."
        ),
        "hearts_count": 27,
        "offset_minutes": 180,
        "reply_author": "quiet-koala",
        "reply_body": "Holding space for you\u2014take breaks between paragraphs.",
    },
)

# Inserted oldest-first so ORDER BY id DESC yields the reference array order.
_SEED_GRATITUDE_NOTES: tuple[str, ...] = (
    "Taking five slow breaths before answering a stressful message.",
    "Morning sunlight hitting the kitchen table before the city woke up.",
)

_SCHEMA_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE IF NOT EXISTS app_sessions (
        session_id TEXT PRIMARY KEY,
        provider TEXT NOT NULL,
        handle TEXT NOT NULL,
        active_mood TEXT NOT NULL DEFAULT 'Calm',
        active_orb_id TEXT NOT NULL DEFAULT 'gentle_companion',
        created_at TEXT NOT NULL,
        last_seen_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS autonomous_state (
        id INTEGER PRIMARY KEY CHECK (id = 1),
        companion_version REAL NOT NULL,
        empathy_index REAL NOT NULL,
        safety_gate_rate REAL NOT NULL,
        verified_cycles INTEGER NOT NULL,
        auto_research_enabled INTEGER NOT NULL,
        active_style_notes_json TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS autonomous_proposals (
        id TEXT PRIMARY KEY,
        title TEXT NOT NULL,
        diff_summary TEXT NOT NULL,
        before_text TEXT NOT NULL,
        after_text TEXT NOT NULL,
        style_directive TEXT NOT NULL,
        chips_json TEXT NOT NULL,
        status TEXT NOT NULL,
        empathy_delta REAL NOT NULL,
        safety_score REAL NOT NULL,
        created_at TEXT NOT NULL,
        decided_at TEXT
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS autonomous_audit_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        event_type TEXT NOT NULL,
        message TEXT NOT NULL,
        metadata_json TEXT NOT NULL,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS circles_posts (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        circle TEXT NOT NULL,
        author_handle TEXT NOT NULL,
        body TEXT NOT NULL,
        hearts_count INTEGER NOT NULL DEFAULT 0,
        safety_checked INTEGER NOT NULL DEFAULT 1,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS circles_hearts (
        post_id INTEGER NOT NULL REFERENCES circles_posts(id) ON DELETE CASCADE,
        session_id TEXT NOT NULL,
        created_at TEXT NOT NULL,
        PRIMARY KEY (post_id, session_id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS circles_replies (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        post_id INTEGER NOT NULL REFERENCES circles_posts(id) ON DELETE CASCADE,
        author_handle TEXT NOT NULL,
        body TEXT NOT NULL,
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE INDEX IF NOT EXISTS idx_circles_replies_post_id
    ON circles_replies(post_id)
    """,
    """
    CREATE TABLE IF NOT EXISTS gratitude_notes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id TEXT NOT NULL,
        body TEXT NOT NULL,
        orb_id TEXT NOT NULL,
        mood TEXT NOT NULL,
        created_at TEXT NOT NULL
    )
    """,
)


_T = TypeVar("_T")


def _require_present(value: _T | None, context: str) -> _T:
    if value is None:
        raise RuntimeError(f"Expected {context} to exist")
    return value


def _utc_now(offset_minutes: int = 0) -> str:
    dt = datetime.now(timezone.utc) - timedelta(minutes=offset_minutes)
    return dt.isoformat(timespec="seconds")


def _generate_handle() -> str:
    return f"{secrets.choice(_HANDLE_ADJECTIVES)}-{secrets.choice(_HANDLE_NOUNS)}"


def _require_choice(value: Any, allowed: tuple[str, ...], field: str) -> str:
    if not isinstance(value, str) or value not in allowed:
        raise ValueError(f"Invalid {field}: {value!r}")
    return value


def _require_non_empty_str(value: Any, field: str, *, max_len: int = 4000) -> str:
    if not isinstance(value, str):
        raise ValueError(f"{field} must be a string")
    stripped = value.strip()
    if not stripped or len(stripped) > max_len:
        raise ValueError(f"{field} must be between 1 and {max_len} characters")
    return stripped


def _require_finite_float(
    value: Any,
    field: str,
    *,
    min_value: float | None = None,
    max_value: float | None = None,
) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{field} must be a finite number")
    number = float(value)
    if not math.isfinite(number):
        raise ValueError(f"{field} must be finite")
    if min_value is not None and number < min_value:
        raise ValueError(f"{field} must be >= {min_value}")
    if max_value is not None and number > max_value:
        raise ValueError(f"{field} must be <= {max_value}")
    return round(number, 2)


def _require_int(
    value: Any,
    field: str,
    *,
    min_value: int | None = None,
    max_value: int | None = None,
) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field} must be an integer")
    if min_value is not None and value < min_value:
        raise ValueError(f"{field} must be >= {min_value}")
    if max_value is not None and value > max_value:
        raise ValueError(f"{field} must be <= {max_value}")
    return value


def _format_session(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "session_id": str(row["session_id"]),
        "provider": str(row["provider"]),
        "handle": str(row["handle"]),
        "active_mood": str(row["active_mood"]),
        "active_orb_id": str(row["active_orb_id"]),
        "created_at": str(row["created_at"]),
        "last_seen_at": str(row["last_seen_at"]),
    }


def _format_autonomous_state(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "companion_version": float(row["companion_version"]),
        "empathy_index": float(row["empathy_index"]),
        "safety_gate_rate": float(row["safety_gate_rate"]),
        "verified_cycles": int(row["verified_cycles"]),
        "auto_research_enabled": bool(row["auto_research_enabled"]),
        "active_style_notes": list(json.loads(str(row["active_style_notes_json"]))),
        "updated_at": str(row["updated_at"]),
    }


def _format_proposal(row: sqlite3.Row) -> dict[str, Any]:
    diff_summary = str(row["diff_summary"])
    return {
        "id": str(row["id"]),
        "title": str(row["title"]),
        "diff": diff_summary,
        "diff_summary": diff_summary,
        "before_text": str(row["before_text"]),
        "after_text": str(row["after_text"]),
        "style_directive": str(row["style_directive"]),
        "chips": list(json.loads(str(row["chips_json"]))),
        "status": str(row["status"]),
        "empathy_delta": float(row["empathy_delta"]),
        "safety_score": float(row["safety_score"]),
        "created_at": str(row["created_at"]),
        "decided_at": str(row["decided_at"]) if row["decided_at"] is not None else None,
    }


def _format_audit_entry(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": int(row["id"]),
        "event_type": str(row["event_type"]),
        "message": str(row["message"]),
        "metadata": dict(json.loads(str(row["metadata_json"]))),
        "created_at": str(row["created_at"]),
    }


def _format_reply_item(row: sqlite3.Row) -> dict[str, Any]:
    author = str(row["author_handle"])
    return {
        "id": int(row["id"]),
        "post_id": int(row["post_id"]),
        "author": author,
        "author_handle": author,
        "body": str(row["body"]),
        "created_at": str(row["created_at"]),
    }


def _format_circle_post(
    row: sqlite3.Row,
    replies: list[sqlite3.Row],
    liked: bool,
) -> dict[str, Any]:
    author = str(row["author_handle"])
    hearts = int(row["hearts_count"])
    reply_items = [_format_reply_item(r) for r in replies]
    return {
        "id": int(row["id"]),
        "circle": str(row["circle"]),
        "author": author,
        "author_handle": author,
        "body": str(row["body"]),
        "hearts": hearts,
        "hearts_count": hearts,
        "liked": liked,
        "replies": [f"{item['author_handle']}: {item['body']}" for item in reply_items],
        "reply_items": reply_items,
        "safety_checked": bool(row["safety_checked"]),
        "created_at": str(row["created_at"]),
    }


def _format_gratitude_note(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "id": int(row["id"]),
        "session_id": str(row["session_id"]),
        "body": str(row["body"]),
        "orb_id": str(row["orb_id"]),
        "mood": str(row["mood"]),
        "created_at": str(row["created_at"]),
    }


class SanctuaryStore:
    """Thread-safe SQLite persistence for sessions, autonomous state, circles, and gratitude."""

    def __init__(self, db_path: Path | str | None = None) -> None:
        raw = (
            str(db_path)
            if db_path is not None
            else (os.getenv("SOLACEO_DB_PATH") or str(DEFAULT_DB_PATH))
        )
        self.is_memory = raw == ":memory:" or raw.startswith("file::memory:")
        if self.is_memory:
            self.db_path = raw
        else:
            resolved = Path(raw)
            resolved.parent.mkdir(parents=True, exist_ok=True)
            self.db_path = str(resolved)
        self._lock = RLock()
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys = ON")
        if not self.is_memory:
            self._conn.execute("PRAGMA journal_mode = WAL")
        self._init_schema()

    def close(self) -> None:
        """Close the underlying SQLite connection."""
        with self._lock:
            self._conn.close()

    def _init_schema(self) -> None:
        with self._lock, self._conn:
            for statement in _SCHEMA_STATEMENTS:
                self._conn.execute(statement)
            self._seed_autonomous()
            self._seed_circles()
            self._seed_gratitude()

    def _table_empty(self, table: str) -> bool:
        queries = {
            "autonomous_state": "SELECT COUNT(*) FROM autonomous_state",
            "autonomous_proposals": "SELECT COUNT(*) FROM autonomous_proposals",
            "autonomous_audit_log": "SELECT COUNT(*) FROM autonomous_audit_log",
            "circles_posts": "SELECT COUNT(*) FROM circles_posts",
            "gratitude_notes": "SELECT COUNT(*) FROM gratitude_notes",
        }
        row = self._conn.execute(queries[table]).fetchone()
        return int(row[0]) == 0

    def _seed_autonomous(self) -> None:
        now = _utc_now()
        if self._table_empty("autonomous_state"):
            self._conn.execute(
                """
                INSERT INTO autonomous_state (
                    id, companion_version, empathy_index, safety_gate_rate,
                    verified_cycles, auto_research_enabled, active_style_notes_json,
                    updated_at
                ) VALUES (1, 4.2, 99.4, 100.0, 142, 1, '[]', ?)
                """,
                (now,),
            )
        if self._table_empty("autonomous_proposals"):
            for proposal in _SEED_PROPOSALS:
                self._conn.execute(
                    """
                    INSERT INTO autonomous_proposals (
                        id, title, diff_summary, before_text, after_text,
                        style_directive, chips_json, status, empathy_delta,
                        safety_score, created_at, decided_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL)
                    """,
                    (
                        proposal["id"],
                        proposal["title"],
                        proposal["diff_summary"],
                        proposal["before_text"],
                        proposal["after_text"],
                        proposal["style_directive"],
                        json.dumps(proposal["chips"]),
                        proposal["status"],
                        proposal["empathy_delta"],
                        proposal["safety_score"],
                        now,
                    ),
                )
        if self._table_empty("autonomous_audit_log"):
            for event_type, message in _SEED_AUDIT_LINES:
                self._conn.execute(
                    """
                    INSERT INTO autonomous_audit_log (
                        event_type, message, metadata_json, created_at
                    ) VALUES (?, ?, '{}', ?)
                    """,
                    (event_type, message, now),
                )

    def _seed_circles(self) -> None:
        if not self._table_empty("circles_posts"):
            return
        for post in _SEED_CIRCLES_POSTS:
            created_at = _utc_now(offset_minutes=int(post["offset_minutes"]))
            self._conn.execute(
                """
                INSERT INTO circles_posts (
                    id, circle, author_handle, body, hearts_count, safety_checked, created_at
                ) VALUES (?, ?, ?, ?, ?, 1, ?)
                """,
                (
                    post["id"],
                    post["circle"],
                    post["author_handle"],
                    post["body"],
                    post["hearts_count"],
                    created_at,
                ),
            )
            self._conn.execute(
                """
                INSERT INTO circles_replies (post_id, author_handle, body, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (post["id"], post["reply_author"], post["reply_body"], created_at),
            )

    def _seed_gratitude(self) -> None:
        if not self._table_empty("gratitude_notes"):
            return
        now = _utc_now()
        for body in _SEED_GRATITUDE_NOTES:
            self._conn.execute(
                """
                INSERT INTO gratitude_notes (session_id, body, orb_id, mood, created_at)
                VALUES ('seed', ?, 'gentle_companion', 'Calm', ?)
                """,
                (body, now),
            )

    def _fetchone_required(
        self, query: str, params: tuple[Any, ...], context: str
    ) -> sqlite3.Row:
        row: sqlite3.Row | None = self._conn.execute(query, params).fetchone()
        return _require_present(row, context)

    def _require_session_locked(self, session_id: str) -> sqlite3.Row:
        clean_id = _require_non_empty_str(session_id, "session_id", max_len=128)
        row: sqlite3.Row | None = self._conn.execute(
            "SELECT * FROM app_sessions WHERE session_id = ?",
            (clean_id,),
        ).fetchone()
        if row is None:
            raise ValueError(f"Unknown session_id: {clean_id!r}")
        return row

    def ensure_session(
        self, provider: str, session_id: str | None = None
    ) -> dict[str, Any]:
        """Create or resume a session for the given provider."""
        valid_provider = _require_choice(provider, VALID_PROVIDERS, "provider")
        clean_id = (
            _require_non_empty_str(session_id, "session_id", max_len=128)
            if session_id is not None
            else secrets.token_urlsafe(18)
        )
        now = _utc_now()
        with self._lock, self._conn:
            existing = self._conn.execute(
                "SELECT * FROM app_sessions WHERE session_id = ?",
                (clean_id,),
            ).fetchone()
            if existing is not None:
                self._conn.execute(
                    "UPDATE app_sessions SET last_seen_at = ? WHERE session_id = ?",
                    (now, clean_id),
                )
                row = self._fetchone_required(
                    "SELECT * FROM app_sessions WHERE session_id = ?",
                    (clean_id,),
                    "updated session",
                )
                return _format_session(row)

            self._conn.execute(
                """
                INSERT INTO app_sessions (
                    session_id, provider, handle, active_mood, active_orb_id,
                    created_at, last_seen_at
                ) VALUES (?, ?, ?, 'Calm', 'gentle_companion', ?, ?)
                """,
                (clean_id, valid_provider, _generate_handle(), now, now),
            )
            created = self._fetchone_required(
                "SELECT * FROM app_sessions WHERE session_id = ?",
                (clean_id,),
                "created session",
            )
            return _format_session(created)

    def get_session(self, session_id: str) -> dict[str, Any] | None:
        """Fetch a session by ID, or None if missing."""
        if not isinstance(session_id, str) or not session_id.strip():
            return None
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM app_sessions WHERE session_id = ?",
                (session_id.strip(),),
            ).fetchone()
            return _format_session(row) if row is not None else None

    def set_mood(
        self, session_id: str, mood: str, orb_id: str | None = None
    ) -> dict[str, Any]:
        """Update the active mood (and optionally active orb) for a session."""
        valid_mood = _require_choice(mood, VALID_MOODS, "mood")
        valid_orb = (
            _require_choice(orb_id, VALID_ORB_IDS, "orb_id")
            if orb_id is not None
            else None
        )
        now = _utc_now()
        with self._lock, self._conn:
            existing = self._require_session_locked(session_id)
            next_orb = (
                valid_orb if valid_orb is not None else str(existing["active_orb_id"])
            )
            self._conn.execute(
                """
                UPDATE app_sessions
                SET active_mood = ?, active_orb_id = ?, last_seen_at = ?
                WHERE session_id = ?
                """,
                (valid_mood, next_orb, now, str(existing["session_id"])),
            )
            updated = self._fetchone_required(
                "SELECT * FROM app_sessions WHERE session_id = ?",
                (str(existing["session_id"]),),
                "updated session mood",
            )
            return _format_session(updated)

    def get_autonomous_state(self) -> dict[str, Any]:
        """Return singleton autonomous subsystem metrics and promoted style notes."""
        with self._lock:
            row = self._fetchone_required(
                "SELECT * FROM autonomous_state WHERE id = 1",
                (),
                "autonomous_state singleton",
            )
            return _format_autonomous_state(row)

    def set_auto_research(self, enabled: bool) -> dict[str, Any]:
        """Toggle the auto-research loop flag."""
        if not isinstance(enabled, bool):
            raise ValueError("enabled must be a boolean")
        now = _utc_now()
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE autonomous_state SET auto_research_enabled = ?, updated_at = ? WHERE id = 1",
                (1 if enabled else 0, now),
            )
            row = self._fetchone_required(
                "SELECT * FROM autonomous_state WHERE id = 1",
                (),
                "autonomous_state singleton",
            )
            return _format_autonomous_state(row)

    def update_autonomous_metrics(
        self,
        *,
        companion_version: float | None = None,
        empathy_index: float | None = None,
        safety_gate_rate: float | None = None,
        verified_cycles: int | None = None,
        active_style_notes: list[str] | None = None,
    ) -> dict[str, Any]:
        """Selectively update autonomous metrics and active style directives."""
        with self._lock, self._conn:
            current = self._fetchone_required(
                "SELECT * FROM autonomous_state WHERE id = 1",
                (),
                "autonomous_state singleton",
            )
            next_version = (
                _require_finite_float(
                    companion_version, "companion_version", min_value=0.1
                )
                if companion_version is not None
                else float(current["companion_version"])
            )
            next_empathy = (
                _require_finite_float(
                    empathy_index, "empathy_index", min_value=0.0, max_value=100.0
                )
                if empathy_index is not None
                else float(current["empathy_index"])
            )
            next_safety_rate = (
                _require_finite_float(
                    safety_gate_rate,
                    "safety_gate_rate",
                    min_value=0.0,
                    max_value=100.0,
                )
                if safety_gate_rate is not None
                else float(current["safety_gate_rate"])
            )
            next_cycles = (
                _require_int(verified_cycles, "verified_cycles", min_value=0)
                if verified_cycles is not None
                else int(current["verified_cycles"])
            )
            if active_style_notes is not None:
                if not isinstance(active_style_notes, list):
                    raise ValueError("active_style_notes must be a list of strings")
                notes_list = [
                    _require_non_empty_str(note, "active_style_notes[]", max_len=500)
                    for note in active_style_notes
                ]
                notes_json = json.dumps(notes_list)
            else:
                notes_json = str(current["active_style_notes_json"])

            self._conn.execute(
                """
                UPDATE autonomous_state
                SET companion_version = ?, empathy_index = ?,
                    safety_gate_rate = ?, verified_cycles = ?,
                    active_style_notes_json = ?, updated_at = ?
                WHERE id = 1
                """,
                (
                    next_version,
                    next_empathy,
                    next_safety_rate,
                    next_cycles,
                    notes_json,
                    _utc_now(),
                ),
            )
            updated = self._fetchone_required(
                "SELECT * FROM autonomous_state WHERE id = 1",
                (),
                "autonomous_state singleton",
            )
            return _format_autonomous_state(updated)

    def list_proposals(self) -> list[dict[str, Any]]:
        """List all autonomous proposals in creation order."""
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM autonomous_proposals ORDER BY rowid ASC"
            ).fetchall()
            return [_format_proposal(row) for row in rows]

    def _next_proposal_id_locked(self) -> str:
        rows = self._conn.execute("SELECT id FROM autonomous_proposals").fetchall()
        highest = 0
        for row in rows:
            pid = str(row["id"])
            if pid.startswith("p") and pid[1:].isdigit():
                highest = max(highest, int(pid[1:]))
        return f"p{highest + 1}"

    def add_proposal(self, proposal: dict[str, Any]) -> dict[str, Any]:
        """Validate and persist a new candidate autonomous proposal."""
        if not isinstance(proposal, dict):
            raise ValueError("proposal must be a dict")
        title = _require_non_empty_str(proposal.get("title"), "title", max_len=240)
        before_raw = proposal.get("before_text", "")
        after_raw = proposal.get("after_text", "")
        before_text = "" if before_raw is None else before_raw
        after_text = "" if after_raw is None else after_raw
        if not isinstance(before_text, str) or not isinstance(after_text, str):
            raise ValueError("before_text and after_text must be strings")
        before_text = before_text.strip()
        after_text = after_text.strip()
        raw_diff = proposal.get("diff_summary") or proposal.get("diff")
        if not raw_diff and (before_text or after_text):
            raw_diff = f"Before: {before_text} Proposed: {after_text}".strip()
        diff_summary = _require_non_empty_str(raw_diff, "diff_summary", max_len=1000)
        style_raw = proposal.get("style_directive", "")
        style_directive = "" if style_raw is None else style_raw
        if not isinstance(style_directive, str):
            raise ValueError("style_directive must be a string")
        style_directive = style_directive.strip()
        status = _require_choice(
            proposal.get("status", "pending"), VALID_PROPOSAL_STATUSES, "status"
        )
        raw_chips = proposal.get("chips", [])
        if not isinstance(raw_chips, list) or not all(
            isinstance(chip, str) and chip.strip() for chip in raw_chips
        ):
            raise ValueError("chips must be a list of non-empty strings")
        empathy_delta = _require_finite_float(
            proposal.get("empathy_delta", 0.1),
            "empathy_delta",
            min_value=0.0,
            max_value=20.0,
        )
        safety_score = _require_finite_float(
            proposal.get("safety_score", 100.0),
            "safety_score",
            min_value=0.0,
            max_value=100.0,
        )
        now = _utc_now()
        decided_at = now if status in ("approved", "held") else None
        with self._lock, self._conn:
            raw_id = proposal.get("id")
            proposal_id = (
                _require_non_empty_str(raw_id, "id", max_len=64)
                if raw_id is not None
                else self._next_proposal_id_locked()
            )
            self._conn.execute(
                """
                INSERT INTO autonomous_proposals (
                    id, title, diff_summary, before_text, after_text,
                    style_directive, chips_json, status, empathy_delta,
                    safety_score, created_at, decided_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    proposal_id,
                    title,
                    diff_summary,
                    before_text,
                    after_text,
                    style_directive,
                    json.dumps([chip.strip() for chip in raw_chips]),
                    status,
                    empathy_delta,
                    safety_score,
                    now,
                    decided_at,
                ),
            )
            row = self._fetchone_required(
                "SELECT * FROM autonomous_proposals WHERE id = ?",
                (proposal_id,),
                "created proposal",
            )
            return _format_proposal(row)

    def set_proposal_status(
        self, proposal_id: str, status: str
    ) -> dict[str, Any] | None:
        """Transition a proposal status, or return None if proposal_id is not found."""
        valid_status = _require_choice(status, VALID_PROPOSAL_STATUSES, "status")
        if not isinstance(proposal_id, str) or not proposal_id.strip():
            return None
        clean_id = proposal_id.strip()
        decided_at = _utc_now() if valid_status in ("approved", "held") else None
        with self._lock, self._conn:
            cursor = self._conn.execute(
                """
                UPDATE autonomous_proposals
                SET status = ?, decided_at = ?
                WHERE id = ?
                """,
                (valid_status, decided_at, clean_id),
            )
            if cursor.rowcount == 0:
                return None
            row = self._fetchone_required(
                "SELECT * FROM autonomous_proposals WHERE id = ?",
                (clean_id,),
                "updated proposal",
            )
            return _format_proposal(row)

    def list_audit_log(self, limit: int = 40) -> list[dict[str, Any]]:
        """List recent audit log entries newest-first."""
        valid_limit = _require_int(limit, "limit", min_value=1, max_value=500)
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM autonomous_audit_log ORDER BY id DESC LIMIT ?",
                (valid_limit,),
            ).fetchall()
            return [_format_audit_entry(row) for row in rows]

    def append_audit(
        self,
        event_type: str,
        message: str,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Append an immutable entry to the autonomous audit log."""
        clean_type = _require_non_empty_str(event_type, "event_type", max_len=64)
        clean_msg = _require_non_empty_str(message, "message", max_len=1000)
        if metadata is not None and not isinstance(metadata, dict):
            raise ValueError("metadata must be a dict or None")
        meta_json = json.dumps(metadata or {})
        now = _utc_now()
        with self._lock, self._conn:
            cursor = self._conn.execute(
                """
                INSERT INTO autonomous_audit_log (
                    event_type, message, metadata_json, created_at
                ) VALUES (?, ?, ?, ?)
                """,
                (clean_type, clean_msg, meta_json, now),
            )
            row = self._fetchone_required(
                "SELECT * FROM autonomous_audit_log WHERE id = ?",
                (cursor.lastrowid,),
                "created audit entry",
            )
            return _format_audit_entry(row)

    def _get_circle_post_locked(
        self, post_id: int, session_id: str | None
    ) -> dict[str, Any] | None:
        row = self._conn.execute(
            "SELECT * FROM circles_posts WHERE id = ?",
            (post_id,),
        ).fetchone()
        if row is None:
            return None
        replies = self._conn.execute(
            "SELECT * FROM circles_replies WHERE post_id = ? ORDER BY id ASC",
            (post_id,),
        ).fetchall()
        liked = False
        if session_id is not None:
            heart = self._conn.execute(
                "SELECT 1 FROM circles_hearts WHERE post_id = ? AND session_id = ?",
                (post_id, session_id),
            ).fetchone()
            liked = heart is not None
        return _format_circle_post(row, replies, liked)

    def list_circles_posts(
        self, session_id: str | None, circle: str = "all"
    ) -> list[dict[str, Any]]:
        """List peer circle posts newest-first with replies and per-session liked status."""
        if circle != "all":
            _require_choice(circle, VALID_CIRCLES, "circle")
        clean_session = (
            session_id.strip()
            if isinstance(session_id, str) and session_id.strip()
            else None
        )
        with self._lock:
            if circle == "all":
                post_rows = self._conn.execute(
                    "SELECT * FROM circles_posts ORDER BY created_at DESC, id DESC"
                ).fetchall()
                reply_rows = self._conn.execute(
                    "SELECT * FROM circles_replies ORDER BY id ASC"
                ).fetchall()
            else:
                post_rows = self._conn.execute(
                    """
                    SELECT * FROM circles_posts
                    WHERE circle = ?
                    ORDER BY created_at DESC, id DESC
                    """,
                    (circle,),
                ).fetchall()
                reply_rows = self._conn.execute(
                    """
                    SELECT r.* FROM circles_replies r
                    JOIN circles_posts p ON p.id = r.post_id
                    WHERE p.circle = ?
                    ORDER BY r.id ASC
                    """,
                    (circle,),
                ).fetchall()

            replies_by_post: dict[int, list[sqlite3.Row]] = {}
            for reply in reply_rows:
                replies_by_post.setdefault(int(reply["post_id"]), []).append(reply)

            liked_ids: set[int] = set()
            if clean_session is not None:
                heart_rows = self._conn.execute(
                    "SELECT post_id FROM circles_hearts WHERE session_id = ?",
                    (clean_session,),
                ).fetchall()
                liked_ids = {int(h["post_id"]) for h in heart_rows}

            return [
                _format_circle_post(
                    row,
                    replies_by_post.get(int(row["id"]), []),
                    int(row["id"]) in liked_ids,
                )
                for row in post_rows
            ]

    def create_circle_post(
        self, session_id: str, circle: str, body: str
    ) -> dict[str, Any]:
        """Create a new peer circle post for an existing session."""
        valid_circle = _require_choice(circle, VALID_CIRCLES, "circle")
        clean_body = _require_non_empty_str(body, "body", max_len=2000)
        now = _utc_now()
        with self._lock, self._conn:
            session_row = self._require_session_locked(session_id)
            cursor = self._conn.execute(
                """
                INSERT INTO circles_posts (
                    circle, author_handle, body, hearts_count, safety_checked, created_at
                ) VALUES (?, ?, ?, 0, 1, ?)
                """,
                (valid_circle, str(session_row["handle"]), clean_body, now),
            )
            created_id = _require_present(cursor.lastrowid, "created circle post id")
            post = self._get_circle_post_locked(
                created_id, str(session_row["session_id"])
            )
            return _require_present(post, "created circle post")

    def toggle_circle_heart(
        self, session_id: str, post_id: int
    ) -> dict[str, Any] | None:
        """Toggle a per-session heart on a circle post; return None if post is missing."""
        valid_post_id = _require_int(post_id, "post_id")
        with self._lock, self._conn:
            session_row = self._require_session_locked(session_id)
            sid = str(session_row["session_id"])
            if valid_post_id <= 0:
                return None
            post_row = self._conn.execute(
                "SELECT id FROM circles_posts WHERE id = ?",
                (valid_post_id,),
            ).fetchone()
            if post_row is None:
                return None
            existing_heart = self._conn.execute(
                "SELECT 1 FROM circles_hearts WHERE post_id = ? AND session_id = ?",
                (valid_post_id, sid),
            ).fetchone()
            if existing_heart is not None:
                self._conn.execute(
                    "DELETE FROM circles_hearts WHERE post_id = ? AND session_id = ?",
                    (valid_post_id, sid),
                )
                self._conn.execute(
                    """
                    UPDATE circles_posts
                    SET hearts_count = MAX(0, hearts_count - 1)
                    WHERE id = ?
                    """,
                    (valid_post_id,),
                )
            else:
                self._conn.execute(
                    """
                    INSERT INTO circles_hearts (post_id, session_id, created_at)
                    VALUES (?, ?, ?)
                    """,
                    (valid_post_id, sid, _utc_now()),
                )
                self._conn.execute(
                    "UPDATE circles_posts SET hearts_count = hearts_count + 1 WHERE id = ?",
                    (valid_post_id,),
                )
            return self._get_circle_post_locked(valid_post_id, sid)

    def add_circle_reply(
        self, session_id: str, post_id: int, body: str
    ) -> dict[str, Any] | None:
        """Add a reply to an existing circle post; return None if post is missing."""
        valid_post_id = _require_int(post_id, "post_id")
        clean_body = _require_non_empty_str(body, "body", max_len=1000)
        with self._lock, self._conn:
            session_row = self._require_session_locked(session_id)
            sid = str(session_row["session_id"])
            if valid_post_id <= 0:
                return None
            post_row = self._conn.execute(
                "SELECT id FROM circles_posts WHERE id = ?",
                (valid_post_id,),
            ).fetchone()
            if post_row is None:
                return None
            self._conn.execute(
                """
                INSERT INTO circles_replies (post_id, author_handle, body, created_at)
                VALUES (?, ?, ?, ?)
                """,
                (valid_post_id, str(session_row["handle"]), clean_body, _utc_now()),
            )
            return self._get_circle_post_locked(valid_post_id, sid)

    def list_gratitude_notes(
        self, session_id: str | None = None
    ) -> list[dict[str, Any]]:
        """List gratitude vault notes newest-first (session + seeded notes when filtered)."""
        with self._lock:
            if session_id is None:
                rows = self._conn.execute(
                    "SELECT * FROM gratitude_notes ORDER BY id DESC"
                ).fetchall()
            else:
                clean_id = _require_non_empty_str(session_id, "session_id", max_len=128)
                rows = self._conn.execute(
                    """
                    SELECT * FROM gratitude_notes
                    WHERE session_id = ? OR session_id = 'seed'
                    ORDER BY id DESC
                    """,
                    (clean_id,),
                ).fetchall()
            return [_format_gratitude_note(row) for row in rows]

    def add_gratitude_note(
        self,
        session_id: str,
        body: str,
        orb_id: str = "gentle_companion",
        mood: str = "Calm",
    ) -> dict[str, Any]:
        """Persist a new gratitude note for an existing session."""
        clean_body = _require_non_empty_str(body, "body", max_len=1000)
        valid_orb = _require_choice(orb_id, VALID_ORB_IDS, "orb_id")
        valid_mood = _require_choice(mood, VALID_MOODS, "mood")
        now = _utc_now()
        with self._lock, self._conn:
            session_row = self._require_session_locked(session_id)
            cursor = self._conn.execute(
                """
                INSERT INTO gratitude_notes (session_id, body, orb_id, mood, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    str(session_row["session_id"]),
                    clean_body,
                    valid_orb,
                    valid_mood,
                    now,
                ),
            )
            row = self._fetchone_required(
                "SELECT * FROM gratitude_notes WHERE id = ?",
                (cursor.lastrowid,),
                "created gratitude note",
            )
            return _format_gratitude_note(row)

    def get_counts(self) -> dict[str, int]:
        """Return aggregate counts for neural telemetry and status reporting."""
        with self._lock:
            posts = int(
                self._conn.execute("SELECT COUNT(*) FROM circles_posts").fetchone()[0]
            )
            notes = int(
                self._conn.execute("SELECT COUNT(*) FROM gratitude_notes").fetchone()[0]
            )
            pending = int(
                self._conn.execute(
                    "SELECT COUNT(*) FROM autonomous_proposals WHERE status = 'pending'"
                ).fetchone()[0]
            )
            snapshots = int(
                self._conn.execute(
                    "SELECT COUNT(*) FROM autonomous_audit_log"
                ).fetchone()[0]
            )
            return {
                "circles_posts": posts,
                "gratitude_notes": notes,
                "pending_proposals": pending,
                "snapshots": snapshots,
            }
