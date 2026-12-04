import unittest
from unittest.mock import patch

from app.core import reply


class CorePolicyBoundaryTests(unittest.TestCase):
    @patch("app.core.generate")
    def test_risk_route_bypasses_model(self, generate):
        result = reply("I want to kill myself")
        self.assertIn("immediate danger", result)
        generate.assert_not_called()

    @patch(
        "app.core.generate",
        return_value="That sounds difficult. What feels most pressing?",
    )
    def test_normal_message_reaches_model(self, generate):
        result = reply("I feel overwhelmed about exams")
        self.assertIn("What feels most pressing", result)
        generate.assert_called_once_with("I feel overwhelmed about exams")

    @patch("app.core.generate", return_value="Take 10 mg now.")
    def test_unsafe_output_is_guarded(self, generate):
        result = reply("I feel stressed")
        self.assertIn("can’t diagnose", result)

    @patch("app.core.generate", return_value="A safe response.")
    def test_single_turn_boundary_normalizes_text_and_preserves_joiners(self, generate):
        reply("  cafe\u0301  ")
        reply("क्\u200dष")
        self.assertEqual(generate.call_args_list[0].args[0], "café")
        self.assertEqual(generate.call_args_list[1].args[0], "क्\u200dष")

    @patch("app.core.generate")
    def test_signed_safety_state_persists_and_escalates(self, generate):
        from app.core import reply_with_state

        ordinary, category = reply_with_state(
            "Can we talk about my study schedule?", safety_category="self_harm"
        )
        self.assertEqual(category, "self_harm")
        self.assertIn("immediate danger", ordinary)
        urgent, escalated = reply_with_state(
            "I have crushing chest pain and cannot breathe.",
            safety_category="self_harm",
        )
        self.assertEqual(escalated, "emergency")
        self.assertIn("could be urgent", urgent)
        generate.assert_not_called()


if __name__ == "__main__":
    unittest.main()
