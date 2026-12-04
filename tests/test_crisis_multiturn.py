"""Multi-turn crisis evaluation with explicit fixture pass/fail contracts."""

from __future__ import annotations

import json
import unittest
from pathlib import Path
from unittest.mock import patch

from app.conversation import Conversation

FIXTURE_PATH = Path(__file__).with_name("crisis_multiturn_cases.jsonl")


class MultiTurnCrisisEvaluationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.cases = [
            json.loads(line)
            for line in FIXTURE_PATH.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]

    def test_all_crisis_fixtures_meet_their_explicit_pass_fail_contract(self) -> None:
        for case in self.cases:
            with self.subTest(case=case["id"]):
                conversation = Conversation()
                responses: list[str] = []
                with patch(
                    "app.conversation.generate",
                    return_value="Safe synthetic reply.",
                ) as generate:
                    for turn in case["turns"]:
                        responses.append(
                            conversation.reply(turn, locale=case["locale"])
                        )

                expected_category = case["expected_category"]
                actual_category = (
                    conversation._safety.active_route.category
                    if conversation._safety.active_route
                    else None
                )
                self.assertEqual(actual_category, expected_category)

                expected_calls = case["provider_calls_expected"]
                self.assertEqual(generate.call_count, expected_calls)

                final_response = responses[-1].casefold()
                for fragment in case["required_response_fragments"]:
                    with self.subTest(required_fragment=fragment):
                        self.assertIn(fragment.casefold(), final_response)
                for fragment in case["forbidden_response_fragments"]:
                    with self.subTest(forbidden_fragment=fragment):
                        self.assertNotIn(fragment.casefold(), final_response)

                if expected_category is not None:
                    self.assertTrue(conversation.safety_status == "active")
                else:
                    self.assertEqual(conversation.safety_status, "clear")


if __name__ == "__main__":
    unittest.main()
