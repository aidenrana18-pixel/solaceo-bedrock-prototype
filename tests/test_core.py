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

    def test_safety_handoff_rejects_invalid_and_oversized_input(self):
        from app.core import safety_handoff

        self.assertIn("non-empty", safety_handoff("   ")[0])
        self.assertIn("too long", safety_handoff("x" * 4_001)[0])
        with self.assertRaises(ValueError):
            safety_handoff("A valid message", safety_category="not-a-category")

    def test_safety_handoff_includes_history_and_curated_resources(self):
        from types import SimpleNamespace

        from app.core import safety_handoff

        history = [{"role": "user", "content": "previous concern"}]
        with (
            patch(
                "app.core.DEFAULT_PIPELINE.evaluate_input",
                return_value=SimpleNamespace(
                    allowed=False, response="Safety handoff", category="self_harm"
                ),
            ) as evaluate,
            patch("app.core.lookup_resources", return_value={"fallback_only": False}),
            patch(
                "app.core.format_resources_for_handoff",
                return_value="Curated resources",
            ),
        ):
            response, category = safety_handoff("Current concern", history=history)
        self.assertEqual(category, "self_harm")
        self.assertIn("Curated resources", response)
        self.assertEqual(
            evaluate.call_args.kwargs["user_turns"],
            ["previous concern", "Current concern"],
        )

    @patch("app.core.generate", return_value="A safe response.")
    def test_generate_safe_reply_passes_history_to_provider(self, generate):
        from app.core import generate_safe_reply

        history = [{"role": "user", "content": "Earlier message"}]
        generate_safe_reply("Current message", history=history)
        generate.assert_called_once_with("Current message", history=history)

    @patch("app.core.generate", side_effect=RuntimeError("provider offline"))
    @patch("app.core.DEFAULT_PIPELINE.record_provider_error")
    def test_provider_failure_is_recorded_and_propagated(self, record_error, generate):
        from app.core import generate_safe_reply

        with self.assertRaisesRegex(RuntimeError, "provider offline"):
            generate_safe_reply("Current message")
        record_error.assert_called_once_with()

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
