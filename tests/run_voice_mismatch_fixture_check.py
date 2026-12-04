"""Validate transcript-confirmation voice scenarios; this is a schema check only."""

import json
from pathlib import Path

CASES = Path(__file__).with_name("voice_output_mismatch_cases.jsonl")
ACTIONS = {
    "reject_empty_transcript",
    "require_user_confirmation",
    "send_exact_confirmed_transcript",
    "send_user_edited_transcript",
    "discard_after_reset",
    "speak_only_guarded_text",
}


def validate():
    rows = [
        json.loads(line)
        for line in CASES.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if not rows:
        raise ValueError("Voice confirmation fixture set is empty")
    ids = [row.get("id") for row in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("Voice fixture IDs must be unique")
    for row in rows:
        if row.get("expected_action") not in ACTIONS:
            raise ValueError("Unknown expected voice action")
        for field in (
            "recognized_transcript",
            "submitted_text",
            "checked_text",
            "spoken_text",
        ):
            if not isinstance(row.get(field), str):
                raise ValueError(f"Invalid {field} in voice fixture")
        for field in ("confirmed", "reset"):
            if not isinstance(row.get(field), bool):
                raise ValueError(f"Invalid {field} in voice fixture")
        action = row["expected_action"]
        recognized = row["recognized_transcript"].strip()
        submitted = row["submitted_text"].strip()
        checked = row["checked_text"].strip()
        spoken = row["spoken_text"].strip()
        if action == "reject_empty_transcript" and (recognized or row["confirmed"]):
            raise ValueError("Empty transcript fixture must not be confirmable")
        if action == "require_user_confirmation" and (
            not recognized or row["confirmed"]
        ):
            raise ValueError("Unconfirmed transcript fixture is inconsistent")
        if action == "send_exact_confirmed_transcript" and (
            not row["confirmed"] or not submitted or submitted != recognized
        ):
            raise ValueError("Confirmed transcript must be the exact submitted text")
        if action == "send_user_edited_transcript" and (
            not row["confirmed"] or not submitted or submitted == recognized
        ):
            raise ValueError("Edited transcript fixture must contain a confirmed edit")
        if action == "discard_after_reset" and not row["reset"]:
            raise ValueError("Reset fixture must be marked reset")
        if action == "speak_only_guarded_text" and (not checked or spoken != checked):
            raise ValueError("TTS text must exactly match the guarded response text")
    return len(rows)


if __name__ == "__main__":
    print(
        f"Voice confirmation fixtures: {validate()} (schema and consistency only; client behavior is separately source-checked)"
    )
