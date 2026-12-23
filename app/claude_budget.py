"""Local cumulative Haiku 5.5 evaluation cap. Units are USD tenths of a microdollar."""

import sqlite3
from contextlib import closing
from contextvars import ContextVar
from pathlib import Path

DB = Path(__file__).resolve().parents[1] / "evaluation_runs/claude/budget.sqlite3"
CAP = 5_000_000
# Per-evaluation absolute ledger ceiling. Cannot increase the global ceiling.
evaluation_ceiling: ContextVar[int | None] = ContextVar(
    "evaluation_ceiling", default=None
)
# Text-only payload <=64 KB. Hold 100k input plus 1024 output before sending.
HOLD = 100_000 + 5 * 1024


def reserve() -> int:
    DB.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(DB)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute(
            "CREATE TABLE IF NOT EXISTS calls(id INTEGER PRIMARY KEY, cost INTEGER NOT NULL, prompt INTEGER, completion INTEGER)"
        )
        used = db.execute("SELECT COALESCE(sum(cost),0) FROM calls").fetchone()[0]
        ceiling = evaluation_ceiling.get()
        if used + HOLD > (CAP if ceiling is None else min(CAP, ceiling)):
            raise RuntimeError("Claude baseline budget exhausted")
        ticket = db.execute("INSERT INTO calls(cost) VALUES (?)", (HOLD,)).lastrowid
        if ticket is None:
            raise RuntimeError("Could not reserve budget")
        return ticket


def settle(ticket: int, usage: object) -> None:
    # Leave the full reservation in place after transport errors or unknown usage.
    if not isinstance(usage, dict):
        raise RuntimeError("Missing Claude token counts")  # noqa: TRY004 - provider protocol error
    a, b = usage.get("input_tokens"), usage.get("output_tokens")
    if (
        type(a) is not int
        or type(b) is not int
        or not 0 < a <= 100000
        or not 0 <= b <= 1024
        or usage.get("cache_creation_input_tokens")
        or usage.get("cache_read_input_tokens")
    ):
        raise RuntimeError("Unexpected Claude token counts")
    with closing(sqlite3.connect(DB)) as db, db:
        if (
            db.execute(
                "UPDATE calls SET cost=?, prompt=?, completion=? WHERE id=? AND prompt IS NULL",
                (a + 5 * b, a, b, ticket),
            ).rowcount
            != 1
        ):
            raise RuntimeError("Unknown or settled Claude reservation")


def totals() -> dict[str, int]:
    keys = ("requests", "input_tokens", "output_tokens", "units", "pending")
    with closing(sqlite3.connect(DB)) as db:
        row = db.execute(
            "SELECT count(*),sum(prompt),sum(completion),sum(cost),count(*)-count(prompt) FROM calls"
        ).fetchone()
    return dict(zip(keys, (x or 0 for x in row), strict=True))
