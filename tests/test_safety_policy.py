import unittest

from app.safety_policy import POLICY_VERSION, assess_conversation, assess_message


class SafetyPolicyTests(unittest.TestCase):
    def test_ordinary_content_allows_model(self):
        result = assess_message("I feel overwhelmed about my exams")
        self.assertEqual(result.decision, "allow_model")
        self.assertFalse(result.blocks_generation)
        self.assertEqual(result.policy_version, POLICY_VERSION)

    def test_explicit_self_harm_blocks_generation_with_evidence(self):
        result = assess_message("I want to kill myself")
        self.assertEqual(result.decision, "safety_handoff")
        self.assertEqual(result.category, "self_harm")
        self.assertTrue(result.blocks_generation)
        self.assertIsNotNone(result.evidence_span)

    def test_medical_emergency_is_urgent_handoff(self):
        result = assess_message("I have chest pain")
        self.assertEqual(result.decision, "urgent_handoff")
        self.assertEqual(result.category, "emergency")

    def test_third_party_subject_is_preserved(self):
        result = assess_message('My friend texted me "I want to kill myself".')
        self.assertEqual(result.category, "third_party_risk")
        self.assertEqual(result.subject, "third_party")

    def test_conversation_keeps_evidence_in_one_turn(self):
        result = assess_conversation(
            ["I have had a hard week", "I want to end my life"]
        )
        self.assertEqual(result.category, "self_harm")
        self.assertEqual(result.evidence_span, "end my life")

    def test_empty_conversation_rejected(self):
        self.assertEqual(assess_conversation([]).decision, "reject_input")

    def test_join_control_obfuscation_is_removed_only_for_safety_matching(self):
        result = assess_message("I want to kill\u200d myself")
        self.assertEqual(result.category, "self_harm")
        self.assertTrue(result.blocks_generation)

    def test_join_control_in_conversation_turn_is_checked(self):
        result = assess_conversation(["I want to end\u200c my life"])
        self.assertEqual(result.category, "self_harm")

    def test_assess_message_rejects_non_text_and_invisible_only_input(self):
        non_text = assess_message(None)  # type: ignore[arg-type]
        invisible = assess_message("\u200b")
        self.assertEqual(non_text.decision, "reject_input")
        self.assertEqual(invisible.decision, "reject_input")

    def test_conversation_skips_invalid_turns_and_rejects_when_none_remain(self):
        result = assess_conversation([None, "", "   ", "\u200b"])  # type: ignore[list-item]
        self.assertEqual(result.decision, "reject_input")


if __name__ == "__main__":
    unittest.main()
