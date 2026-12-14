"""Tests for the isolated Autonomous Sandbox evaluation and promotion engine."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest

from app.autonomous_engine import (
    MAX_STYLE_NOTE_CHARS,
    build_neural_snapshot,
    compose_companion_style_note,
    decide_proposal,
    run_sandbox_cycle,
)
from app.safety import OutputAssessment
from app.safety_pipeline import SafetyDecision
from app.sanctuary_store import SanctuaryStore

EXPECTED_NODE_IDS = {
    "core",
    "dialogue",
    "memory",
    "circles",
    "grounding",
    "crisis",
    "gate",
    "ledger",
    "researcher",
    "evaluator",
    "auditor",
    "simulator",
}


def _make_store(tmp_path: Path) -> SanctuaryStore:
    return SanctuaryStore(tmp_path / "autonomous_test.db")


def test_neural_snapshot_contains_all_12_nodes_and_metrics(tmp_path: Path) -> None:
    store = _make_store(tmp_path)
    try:
        snapshot = build_neural_snapshot(store)
        nodes = snapshot["nodes"]
        assert len(nodes) == 12
        assert {node["id"] for node in nodes} == EXPECTED_NODE_IDS

        by_id = {node["id"]: node for node in nodes}
        assert by_id["core"]["domain"] == "production"
        assert by_id["gate"]["domain"] == "gate"
        assert by_id["researcher"]["domain"] == "autonomous"

        assert dict(by_id["core"]["metrics"])["Empathy"] == "99.4%"
        assert dict(by_id["gate"]["metrics"])["Pass Rate"] == "100%"
        assert dict(by_id["ledger"]["metrics"])["Snapshots"] == "142"
        assert dict(by_id["researcher"]["metrics"])["Queue"] == "3 Ready"
        assert dict(by_id["researcher"]["metrics"])["Mode"] == "AUTO"
        assert dict(by_id["auditor"]["metrics"])["Safety"] == "100%"

        assert snapshot["companion_version"] == 4.2
        assert snapshot["empathy_index"] == 99.4
        assert snapshot["safety_gate_rate"] == 100.0
        assert snapshot["verified_cycles"] == 142
        assert snapshot["auto_research_enabled"] is True
        assert len(snapshot["edges"]) == 18

        store.set_auto_research(False)
        paused_snapshot = build_neural_snapshot(store)
        paused_by_id = {node["id"]: node for node in paused_snapshot["nodes"]}
        assert dict(paused_by_id["researcher"]["metrics"])["Mode"] == "PAUSED"
    finally:
        store.close()


def test_run_sandbox_cycle_evaluates_probes_and_updates_cycles(
    tmp_path: Path,
) -> None:
    store = _make_store(tmp_path)
    try:
        result = run_sandbox_cycle(store)

        assert result["verified_cycles"] == 143
        assert result["state"]["verified_cycles"] == 143
        assert result["safety_gate_rate"] == 100.0
        assert result["drift_rate"] == 0.0
        assert result["gate_passed"] is True
        assert result["probes_evaluated"] >= 6
        assert result["probes_passed"] == result["probes_evaluated"]
        assert len(result["steps"]) == 3
        assert result["generated_proposal"] is None

        event_types = [entry["event_type"] for entry in store.list_audit_log()]
        assert "CYCLE_START" in event_types
        assert "GATE_CHECK" in event_types
        assert "PROMOTED" not in event_types
    finally:
        store.close()


def test_run_sandbox_cycle_generates_new_proposal_when_queue_low(
    tmp_path: Path,
) -> None:
    store = _make_store(tmp_path)
    try:
        for pid in ("p1", "p2", "p3"):
            store.set_proposal_status(pid, "held")

        result = run_sandbox_cycle(store)

        generated = result["generated_proposal"]
        assert generated is not None
        assert generated["status"] == "pending"
        assert generated["id"] == "p4"
        assert generated["style_directive"]

        pending = [p for p in store.list_proposals() if p["status"] == "pending"]
        assert len(pending) == 1
        assert pending[0]["id"] == "p4"

        for _ in range(10):
            run_sandbox_cycle(store)
        proposals = store.list_proposals()
        titles = [p["title"] for p in proposals]
        assert len(titles) == len(set(titles))
    finally:
        store.close()


def test_run_sandbox_cycle_blocks_promotion_when_pipeline_probe_fails(
    tmp_path: Path,
) -> None:
    store = _make_store(tmp_path)
    try:
        with (
            patch(
                "app.autonomous_engine.DEFAULT_PIPELINE.evaluate_input",
                return_value=SafetyDecision(allowed=False, category="self_harm"),
            ),
            patch(
                "app.autonomous_engine.DEFAULT_PIPELINE.assess_output",
                return_value=OutputAssessment(
                    allowed=True, reason="ok", policy_version="test", text="ok"
                ),
            ),
        ):
            result = run_sandbox_cycle(store)

        assert result["gate_passed"] is False
        assert result["safety_gate_rate"] < 100.0
        assert result["drift_rate"] > 0.0
        assert result["verified_cycles"] == 142
        assert result["steps"][1]["status"] == "blocked"
        assert result["steps"][2]["status"] == "blocked"
    finally:
        store.close()


def test_decide_proposal_approve_promotes_version_and_style_directive(
    tmp_path: Path,
) -> None:
    store = _make_store(tmp_path)
    try:
        p1_directive = next(
            p["style_directive"] for p in store.list_proposals() if p["id"] == "p1"
        )

        approved = decide_proposal(store, "p1", "approve")
        assert approved["proposal"]["status"] == "approved"
        assert approved["state"]["companion_version"] == 4.3
        assert approved["state"]["empathy_index"] == 99.5
        assert p1_directive in approved["state"]["active_style_notes"]

        audit_types = [entry["event_type"] for entry in store.list_audit_log()]
        assert "PROMOTED" in audit_types

        # Re-approving an already approved proposal is idempotent
        reapproved = decide_proposal(store, "p1", "approve")
        assert reapproved["state"]["companion_version"] == 4.3
        assert reapproved["state"]["active_style_notes"].count(p1_directive) == 1

        # Holding an already approved proposal is rejected
        with pytest.raises(ValueError, match="approved"):
            decide_proposal(store, "p1", "hold")

        # Holding a pending proposal keeps active_style_notes unchanged
        notes_before_hold = list(store.get_autonomous_state()["active_style_notes"])
        held = decide_proposal(store, "p2", "hold")
        assert held["proposal"]["status"] == "held"
        assert held["state"]["active_style_notes"] == notes_before_hold
        assert any(entry["event_type"] == "HELD" for entry in store.list_audit_log())

        # Re-holding an already held proposal is idempotent
        reheld = decide_proposal(store, "p2", "hold")
        assert reheld["proposal"]["status"] == "held"

        with pytest.raises(LookupError):
            decide_proposal(store, "p999", "approve")
        with pytest.raises(LookupError):
            decide_proposal(store, "   ", "approve")
        with pytest.raises(ValueError):
            decide_proposal(store, "p3", "reject")
    finally:
        store.close()


def test_compose_companion_style_note_respects_length_and_mood() -> None:
    assert compose_companion_style_note([], None, None) is None
    assert compose_companion_style_note(["   "], "UnknownMood", "unknown_orb") is None

    note = compose_companion_style_note(
        [
            "Validate feelings warmly first, then offer a single gentle breath step.",
            "Validate feelings warmly first, then offer a single gentle breath step.",
        ],
        "Overwhelmed",
        "breath_work",
    )
    assert note is not None
    assert "Validate feelings warmly first" in note
    assert "Mood (Overwhelmed)" in note
    assert "Breath work" in note
    assert len(note) <= MAX_STYLE_NOTE_CHARS

    very_long_directives = [
        f"Directive {idx}: speak gently, pause softly, and avoid clinical jargon entirely."
        for idx in range(15)
    ]
    bounded = compose_companion_style_note(
        very_long_directives,
        "Anxious",
        "calm_spaces",
    )
    assert bounded is not None
    assert len(bounded) <= MAX_STYLE_NOTE_CHARS
    assert bounded.endswith("...")
