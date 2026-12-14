"""Tests for SQLite SanctuaryStore persistence."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.sanctuary_store import (
    VALID_CIRCLES,
    VALID_MOODS,
    VALID_ORB_IDS,
    VALID_PROVIDERS,
    SanctuaryStore,
)


def test_initial_seed_matches_reference_values(tmp_path: Path) -> None:
    store = SanctuaryStore(tmp_path / "test.db")
    try:
        state = store.get_autonomous_state()
        assert state["companion_version"] == 4.2
        assert state["empathy_index"] == 99.4
        assert state["safety_gate_rate"] == 100.0
        assert state["verified_cycles"] == 142
        assert state["auto_research_enabled"] is True
        assert state["active_style_notes"] == []

        proposals = store.list_proposals()
        assert [p["id"] for p in proposals] == ["p1", "p2", "p3"]
        assert all(p["status"] == "pending" for p in proposals)
        assert proposals[0]["title"] == "Gentler pacing for late-night overwhelm"
        assert (
            proposals[0]["diff"]
            == "Before: Immediate 3-step checklist. Proposed: Warm validation first, then single breath offer."
        )
        assert proposals[0]["chips"] == [
            "Empathy +2.6%",
            "Safety 100%",
            "Zero Drift \u2713",
        ]
        assert proposals[1]["title"] == "Warmer peer-circle reflection summaries"
        assert proposals[2]["title"] == "Faster crisis grounding handoff"

        posts = store.list_circles_posts(session_id=None)
        assert [p["id"] for p in posts] == [1, 2, 3]
        assert posts[0]["circle"] == "c/late-night"
        assert posts[0]["author"] == "warm-tea-3am"
        assert posts[0]["hearts"] == 18
        assert posts[0]["hearts_count"] == 18
        assert posts[0]["liked"] is False
        assert posts[0]["replies"] == [
            "harbour-mist: Proud of you for pausing instead of doomscrolling."
        ]
        assert posts[1]["hearts"] == 34
        assert posts[2]["hearts"] == 27

        notes = store.list_gratitude_notes()
        assert len(notes) == 2
        assert notes[0]["body"] == (
            "Morning sunlight hitting the kitchen table before the city woke up."
        )
        assert notes[1]["body"] == (
            "Taking five slow breaths before answering a stressful message."
        )

        audit = store.list_audit_log()
        assert len(audit) == 2
        assert {entry["event_type"] for entry in audit} == {"INIT", "GATE"}
        messages = {entry["message"] for entry in audit}
        assert (
            "INIT \u00b7 Solaceo Autonomous v4.2 sandbox isolated & verified"
            in messages
        )
        assert "GATE \u00b7 Direct production writes: BLOCKED (strict mode)" in messages

        counts = store.get_counts()
        assert counts == {
            "circles_posts": 3,
            "gratitude_notes": 2,
            "pending_proposals": 3,
            "snapshots": 2,
        }
    finally:
        store.close()


def test_seeding_is_idempotent_across_reopen(tmp_path: Path) -> None:
    db_path = tmp_path / "nested" / "solaceo.db"
    first = SanctuaryStore(db_path)
    first.close()

    second = SanctuaryStore(db_path)
    try:
        assert len(second.list_proposals()) == 3
        assert len(second.list_circles_posts(None)) == 3
        assert len(second.list_gratitude_notes()) == 2
        assert len(second.list_audit_log()) == 2
    finally:
        second.close()


def test_in_memory_and_env_db_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    mem_store = SanctuaryStore(":memory:")
    try:
        assert mem_store.get_autonomous_state()["companion_version"] == 4.2
    finally:
        mem_store.close()

    env_db = tmp_path / "env_dir" / "app.db"
    monkeypatch.setenv("SOLACEO_DB_PATH", str(env_db))
    env_store = SanctuaryStore()
    try:
        assert env_db.exists()
        assert env_store.get_counts()["circles_posts"] == 3
    finally:
        env_store.close()


def test_session_creation_and_mood_persistence(tmp_path: Path) -> None:
    db_path = tmp_path / "test.db"
    store = SanctuaryStore(db_path)
    try:
        session = store.ensure_session("apple")
        sid = session["session_id"]
        assert session["provider"] == "apple"
        assert session["active_mood"] == "Calm"
        assert session["active_orb_id"] == "gentle_companion"
        assert session["handle"]

        resumed = store.ensure_session("apple", session_id=sid)
        assert resumed["session_id"] == sid
        assert resumed["handle"] == session["handle"]

        explicit = store.ensure_session("google", session_id="custom-sess-1")
        assert explicit["session_id"] == "custom-sess-1"
        assert explicit["provider"] == "google"

        updated = store.set_mood(sid, "Anxious", orb_id="breath_work")
        assert updated["active_mood"] == "Anxious"
        assert updated["active_orb_id"] == "breath_work"

        mood_only = store.set_mood(sid, "Hopeful")
        assert mood_only["active_mood"] == "Hopeful"
        assert mood_only["active_orb_id"] == "breath_work"

        assert store.get_session("nonexistent") is None
        assert store.get_session("   ") is None
    finally:
        store.close()

    reopened = SanctuaryStore(db_path)
    try:
        persisted = reopened.get_session(sid)
        assert persisted is not None
        assert persisted["active_mood"] == "Hopeful"
        assert persisted["active_orb_id"] == "breath_work"
    finally:
        reopened.close()


def test_autonomous_state_proposals_and_audit(tmp_path: Path) -> None:
    store = SanctuaryStore(tmp_path / "test.db")
    try:
        disabled = store.set_auto_research(False)
        assert disabled["auto_research_enabled"] is False
        enabled = store.set_auto_research(True)
        assert enabled["auto_research_enabled"] is True

        metrics = store.update_autonomous_metrics(
            companion_version=4.3,
            empathy_index=99.6,
            safety_gate_rate=98.5,
            verified_cycles=145,
            active_style_notes=["Lead with warm validation."],
        )
        assert metrics["companion_version"] == 4.3
        assert metrics["empathy_index"] == 99.6
        assert metrics["safety_gate_rate"] == 98.5
        assert metrics["verified_cycles"] == 145
        assert metrics["active_style_notes"] == ["Lead with warm validation."]

        # No-op update keeps current values intact.
        unchanged = store.update_autonomous_metrics()
        assert unchanged["companion_version"] == 4.3

        created = store.add_proposal(
            {
                "title": "Steady grounding check-in",
                "before_text": "Long breathing paragraph.",
                "after_text": "Short 4-4-4-4 cue.",
                "style_directive": "Keep grounding cues concise.",
                "chips": ["Empathy +1.2%", "Safety 100%"],
            }
        )
        assert created["id"] == "p4"
        assert created["status"] == "pending"
        assert created["diff_summary"] == (
            "Before: Long breathing paragraph. Proposed: Short 4-4-4-4 cue."
        )

        empty_text = store.add_proposal(
            {
                "title": "No optional text",
                "diff_summary": "No copy change",
                "before_text": None,
                "after_text": None,
                "style_directive": None,
            }
        )
        assert empty_text["before_text"] == ""
        assert empty_text["after_text"] == ""
        assert empty_text["style_directive"] == ""

        approved = store.set_proposal_status("p1", "approved")
        assert approved is not None
        assert approved["status"] == "approved"
        assert approved["decided_at"] is not None

        reopened = store.set_proposal_status("p1", "pending")
        assert reopened is not None
        assert reopened["decided_at"] is None

        held = store.set_proposal_status("p2", "held")
        assert held is not None
        assert held["status"] == "held"

        assert store.set_proposal_status("missing-id", "approved") is None
        assert store.set_proposal_status("   ", "approved") is None

        audit_entry = store.append_audit(
            "CYCLE_START", "Sandbox cycle started", {"cycle": 143}
        )
        assert audit_entry["event_type"] == "CYCLE_START"
        assert audit_entry["metadata"] == {"cycle": 143}

        recent = store.list_audit_log(limit=1)
        assert len(recent) == 1
        assert recent[0]["event_type"] == "CYCLE_START"
    finally:
        store.close()


def test_circles_post_heart_toggle_and_reply(tmp_path: Path) -> None:
    store = SanctuaryStore(tmp_path / "test.db")
    try:
        s1 = store.ensure_session("local")["session_id"]
        s2 = store.ensure_session("google")["session_id"]

        created = store.create_circle_post(
            s1, "c/grounding", "Felt my feet on the floor and took three slow breaths."
        )
        post_id = created["id"]
        assert created["circle"] == "c/grounding"
        assert created["hearts"] == 0
        assert created["liked"] is False
        assert created["replies"] == []

        # Toggle heart on by s1, then on by s2, then off by s1.
        after_s1_like = store.toggle_circle_heart(s1, post_id)
        assert after_s1_like is not None
        assert after_s1_like["hearts"] == 1
        assert after_s1_like["liked"] is True

        after_s2_like = store.toggle_circle_heart(s2, post_id)
        assert after_s2_like is not None
        assert after_s2_like["hearts"] == 2
        assert after_s2_like["liked"] is True

        # Check s1 still sees liked=True before toggling off.
        s1_posts = store.list_circles_posts(s1, circle="c/grounding")
        assert len(s1_posts) == 1
        assert s1_posts[0]["id"] == post_id
        assert s1_posts[0]["liked"] is True
        assert s1_posts[0]["hearts"] == 2

        after_s1_unlike = store.toggle_circle_heart(s1, post_id)
        assert after_s1_unlike is not None
        assert after_s1_unlike["hearts"] == 1
        assert after_s1_unlike["liked"] is False

        # Reply adds formatted text and structured item.
        replied = store.add_circle_reply(s2, post_id, "Proud of that grounding pause.")
        assert replied is not None
        assert len(replied["replies"]) == 1
        assert replied["replies"][0].endswith(": Proud of that grounding pause.")
        assert len(replied["reply_items"]) == 1

        # Missing post IDs return None cleanly.
        assert store.toggle_circle_heart(s1, 99999) is None
        assert store.toggle_circle_heart(s1, 0) is None
        assert store.add_circle_reply(s1, 99999, "Hello") is None
        assert store.add_circle_reply(s1, 0, "Hello") is None
    finally:
        store.close()


def test_gratitude_persistence_newest_first(tmp_path: Path) -> None:
    store = SanctuaryStore(tmp_path / "test.db")
    try:
        s1 = store.ensure_session("apple")["session_id"]
        s2 = store.ensure_session("google")["session_id"]

        added = store.add_gratitude_note(
            s1,
            "Warm rain on the window while reading.",
            orb_id="safe_harbor",
            mood="Calm",
        )
        assert added["orb_id"] == "safe_harbor"
        assert added["mood"] == "Calm"

        s1_notes = store.list_gratitude_notes(s1)
        assert s1_notes[0]["body"] == "Warm rain on the window while reading."
        assert len(s1_notes) == 3

        s2_notes = store.list_gratitude_notes(s2)
        assert len(s2_notes) == 2
        assert all(n["session_id"] == "seed" for n in s2_notes)
    finally:
        store.close()


def test_validation_errors_on_invalid_inputs(tmp_path: Path) -> None:
    store = SanctuaryStore(tmp_path / "test.db")
    try:
        sid = store.ensure_session("local")["session_id"]

        assert "apple" in VALID_PROVIDERS
        assert "Calm" in VALID_MOODS
        assert "c/grounding" in VALID_CIRCLES
        assert "gentle_companion" in VALID_ORB_IDS

        with pytest.raises(ValueError):
            store.ensure_session("facebook")
        with pytest.raises(ValueError):
            store.ensure_session("apple", session_id="   ")

        with pytest.raises(ValueError):
            store.set_mood("unknown-session", "Calm")
        with pytest.raises(ValueError):
            store.set_mood(sid, "Furious")
        with pytest.raises(ValueError):
            store.set_mood(sid, "Calm", orb_id="nonexistent_orb")

        with pytest.raises(ValueError):
            store.set_auto_research("yes")  # type: ignore[arg-type]

        with pytest.raises(ValueError):
            store.update_autonomous_metrics(companion_version=0)
        with pytest.raises(ValueError):
            store.update_autonomous_metrics(empathy_index=101.0)
        with pytest.raises(ValueError):
            store.update_autonomous_metrics(safety_gate_rate=101.0)
        for invalid_float in (float("nan"), float("inf"), float("-inf")):
            with pytest.raises(ValueError):
                store.update_autonomous_metrics(empathy_index=invalid_float)
            with pytest.raises(ValueError):
                store.update_autonomous_metrics(safety_gate_rate=invalid_float)
        with pytest.raises(ValueError):
            store.update_autonomous_metrics(verified_cycles=-1)
        with pytest.raises(ValueError):
            store.update_autonomous_metrics(active_style_notes=[""])
        with pytest.raises(ValueError):
            store.update_autonomous_metrics(active_style_notes="not-a-list")  # type: ignore[arg-type]

        with pytest.raises(ValueError):
            store.add_proposal({"title": "   ", "diff": "x"})
        with pytest.raises(ValueError):
            store.add_proposal({"title": "Valid"})
        with pytest.raises(ValueError):
            store.add_proposal({"title": "Valid", "diff": "x", "status": "bogus"})
        with pytest.raises(ValueError):
            store.add_proposal({"title": "Valid", "diff": "x", "chips": [123]})
        with pytest.raises(ValueError):
            store.add_proposal({"title": "Valid", "diff": "x", "empathy_delta": True})
        for invalid_float in (float("nan"), float("inf"), float("-inf")):
            with pytest.raises(ValueError):
                store.add_proposal(
                    {"title": "Valid", "diff": "x", "empathy_delta": invalid_float}
                )
            with pytest.raises(ValueError):
                store.add_proposal(
                    {"title": "Valid", "diff": "x", "safety_score": invalid_float}
                )

        with pytest.raises(ValueError):
            store.set_proposal_status("p1", "deleted")

        with pytest.raises(ValueError):
            store.list_audit_log(limit=0)
        with pytest.raises(ValueError):
            store.append_audit("", "msg")
        with pytest.raises(ValueError):
            store.append_audit("INIT", "   ")
        with pytest.raises(ValueError):
            store.append_audit("INIT", "ok", metadata=["bad"])  # type: ignore[arg-type]

        with pytest.raises(ValueError):
            store.list_circles_posts(sid, circle="c/unknown")
        with pytest.raises(ValueError):
            store.create_circle_post("missing-session", "c/grounding", "hello")
        with pytest.raises(ValueError):
            store.create_circle_post(sid, "c/unknown", "hello")
        with pytest.raises(ValueError):
            store.create_circle_post(sid, "c/grounding", "   ")

        with pytest.raises(ValueError):
            store.toggle_circle_heart("missing-session", 1)
        with pytest.raises(ValueError):
            store.toggle_circle_heart(sid, True)

        with pytest.raises(ValueError):
            store.add_circle_reply("missing-session", 1, "hello")
        with pytest.raises(ValueError):
            store.add_circle_reply(sid, 1, "   ")
        with pytest.raises(ValueError):
            store.add_circle_reply(sid, True, "hello")

        with pytest.raises(ValueError):
            store.list_gratitude_notes("   ")
        with pytest.raises(ValueError):
            store.add_gratitude_note("missing-session", "note")
        with pytest.raises(ValueError):
            store.add_gratitude_note(sid, "   ")
        with pytest.raises(ValueError):
            store.add_gratitude_note(sid, "note", orb_id="bad_orb")
        with pytest.raises(ValueError):
            store.add_gratitude_note(sid, "note", mood="BadMood")
    finally:
        store.close()
