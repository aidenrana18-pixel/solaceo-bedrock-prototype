"""Tests for owner-only transcript audit record construction and persistence."""

from __future__ import annotations

import unittest
from unittest.mock import Mock

from app.owner_conversation_log import build_record, write_record


class OwnerConversationLogTests(unittest.TestCase):
    def test_record_preserves_full_turn_and_metadata_without_raw_owner_id(self):
        record = build_record(
            principal="cognito-owner-subject",
            session_id="session-123",
            message="I feel overwhelmed.",
            reply="Let's focus on what feels most urgent.",
            history=[{"role": "user", "content": "Earlier context"}],
            status_code=200,
            safety_category=None,
            started_at=0,
            model_id="amazon.nova-lite-v1:0",
            provider="bedrock",
            request_id="req-123",
        )
        self.assertEqual(record["user_message"], "I feel overwhelmed.")
        self.assertEqual(
            record["assistant_reply"], "Let's focus on what feels most urgent."
        )
        self.assertEqual(record["prior_history"][0]["content"], "Earlier context")
        self.assertEqual(record["provider"], "bedrock")
        self.assertEqual(record["model_id"], "amazon.nova-lite-v1:0")
        self.assertEqual(record["safety_handoff"], False)
        self.assertNotIn("cognito-owner-subject", str(record))
        self.assertGreater(record["expires_at"], 0)

    def test_record_marks_deterministic_safety_handoff(self):
        record = build_record(
            principal="owner",
            session_id="s",
            message="I may hurt myself",
            reply="Please contact emergency support now.",
            history=[],
            status_code=200,
            safety_category="self_harm",
            started_at=0,
            model_id="nova",
            provider="bedrock",
        )
        self.assertTrue(record["safety_handoff"])
        self.assertEqual(record["safety_category"], "self_harm")

    def test_retention_is_bounded(self):
        with self.assertRaises(ValueError):
            build_record(
                principal="owner",
                session_id="s",
                message="hello",
                reply="hi",
                history=[],
                status_code=200,
                safety_category=None,
                started_at=0,
                model_id="nova",
                provider="bedrock",
                retention_days=366,
            )

    def test_write_uses_conditional_put(self):
        table = Mock()
        record = {"owner_id": "hashed", "turn_key": "timestamp#session#request"}
        write_record(record, table=table)
        table.put_item.assert_called_once_with(
            Item=record, ConditionExpression="attribute_not_exists(turn_key)"
        )


if __name__ == "__main__":
    unittest.main()
