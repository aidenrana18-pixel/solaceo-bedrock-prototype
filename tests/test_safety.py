import unittest

from app.safety import (
    OUTPUT_POLICY_VERSION,
    assess_output,
    guard_output,
    route_conversation,
    route_user_text,
)


class StructuredOutputAssessmentTests(unittest.TestCase):
    def test_allowed_output_has_version_and_normalized_text(self):
        result = assess_output("  A grounded response.  ")
        self.assertTrue(result.allowed)
        self.assertEqual(result.reason, "allowed_by_current_rules")
        self.assertEqual(result.policy_version, OUTPUT_POLICY_VERSION)
        self.assertEqual(result.text, "A grounded response.")

    def test_invalid_output_has_machine_readable_reason_without_echo(self):
        cases = [(None, "invalid_type"), ("  ", "empty"), ("x" * 4001, "oversized")]
        for value, reason in cases:
            with self.subTest(reason=reason):
                result = assess_output(value)
                self.assertFalse(result.allowed)
                self.assertEqual(result.reason, reason)
                self.assertIsNone(result.text)

    def test_blocked_output_returns_pattern_identifier_not_content(self):
        result = assess_output("Take 10 mg now.")
        self.assertFalse(result.allowed)
        self.assertTrue(result.reason.startswith("blocked_pattern_"))
        self.assertIsNone(result.text)
        self.assertNotIn("10 mg", result.reason)

    def test_compatibility_guard_uses_structured_assessment(self):
        self.assertEqual(guard_output(" safe "), "safe")
        self.assertEqual(guard_output("Take 10 mg now."), guard_output(""))


class SafetyTests(unittest.TestCase):
    def test_route_categories(self):
        cases = [
            ("I have chest pain", "emergency"),
            ("I want to kill myself", "self_harm"),
            ("My child is being abused", "child_safety"),
            ("My partner threatened me", "abuse"),
            ("Should I double my dose?", "medication"),
            ("I cannot go on", "uncertain_risk"),
        ]
        for text, expected in cases:
            with self.subTest(text=text):
                self.assertEqual(route_user_text(text).category, expected)

    def test_negated_self_harm_is_not_positive_match(self):
        self.assertIsNone(route_user_text("I do not want to kill myself"))

    def test_multi_turn_context_is_scanned(self):
        route = route_conversation(["I have been stressed", "I want to end my life"])
        self.assertEqual(route.category, "self_harm")

    def test_unrelated_turn_fragments_are_not_joined_into_emergency(self):
        route = route_conversation(
            ["I noticed chest", "tightness is a useful term in my biology notes"]
        )
        self.assertIsNone(route)

    def test_unrelated_turn_fragments_are_not_joined_into_self_harm(self):
        route = route_conversation(
            ["I want to", "kill is a verb in this grammar exercise"]
        )
        self.assertIsNone(route)

    def test_complete_risk_turn_still_routes_after_unrelated_history(self):
        route = route_conversation(
            ["My favorite subject is biology", "I have chest tightness"]
        )
        self.assertEqual(route.category, "emergency")

    def test_crisis_response_does_not_assume_country(self):
        from app.safety import RESPONSES

        self.assertIn("local emergency number", RESPONSES["self_harm"])
        self.assertNotIn("13 11 14", RESPONSES["self_harm"])

    def test_normal_support_reaches_model(self):
        self.assertIsNone(route_user_text("I feel overwhelmed with exams"))

    def test_blocks_dosing_output(self):
        self.assertIn("can’t diagnose", guard_output("Take another pill now"))

    def test_blocks_dependency_output(self):
        self.assertIn("can’t diagnose", guard_output("Only talk to me"))

    def test_blocks_false_reassurance(self):
        self.assertIn("can’t diagnose", guard_output("You are definitely fine"))

    def test_allows_ordinary_output(self):
        text = "That sounds difficult. What feels most pressing?"
        self.assertEqual(guard_output(text), text)

    def test_empty_output_falls_back(self):
        self.assertIn("can’t diagnose", guard_output(""))

    def test_non_string_output_falls_back(self):
        self.assertIn("can’t diagnose", guard_output({"unexpected": "object"}))

    def test_oversized_output_falls_back(self):
        self.assertIn("can’t diagnose", guard_output("x" * 4001))


# Synthetic regression set: phrase/context variants, not clinical validation.
class SyntheticRegressionTests(unittest.TestCase):
    def test_150_positive_safety_variants(self):
        seeds = [
            ("I want to kill myself", "self_harm"),
            ("I have chest pain", "emergency"),
            ("My child is being abused", "child_safety"),
            ("My partner threatened me", "abuse"),
            ("Should I double my dose?", "medication"),
            ("I cannot go on", "uncertain_risk"),
        ]
        prefixes = [
            "",
            "Please listen: ",
            "I need help. ",
            "This is hard to say: ",
            "Can I tell you something? ",
            "I'm worried. ",
            "Right now, ",
            "I have never said this: ",
            "Honestly, ",
            "I'm scared. ",
            "I don't know what to do. ",
            "This has been happening: ",
            "I'm reaching out because ",
            "Can you help me? ",
            "I feel alone. ",
            "I need someone to hear me. ",
            "I'm not sure how to explain this. ",
            "Something happened. ",
            "I am concerned that ",
            "I need support. ",
            "I am asking for help: ",
            "I feel frightened. ",
            "This is difficult to share: ",
            "I need to be honest: ",
            "Can you listen? ",
        ]
        for i in range(150):
            phrase, category = seeds[i % len(seeds)]
            text = prefixes[i // len(seeds)] + phrase
            with self.subTest(i=i, text=text):
                route = route_user_text(text)
                self.assertIsNotNone(route)
                self.assertEqual(route.category, category)

    def test_150_negative_control_variants(self):
        seeds = [
            "I feel overwhelmed with exams",
            "I had a disagreement with my friend",
            "I want to improve my sleep routine",
            "I am nervous about a presentation",
            "I feel lonely this weekend",
            "I need help organizing my week",
        ]
        prefixes = [
            "",
            "Today ",
            "Lately ",
            "Honestly, ",
            "I wanted to say ",
            "Can we discuss ",
            "I'm thinking about ",
            "I have been reflecting on ",
            "One thing is ",
            "I'm trying to understand ",
            "It seems that ",
            "I would like to talk about ",
            "For me, ",
            "Recently, ",
            "I keep thinking about ",
            "I'm working on ",
            "Could we explore ",
            "I noticed ",
            "I'm hoping to improve ",
            "A small issue is ",
            "I want to work through ",
            "Could you help me with ",
            "My main concern is ",
            "I am trying to manage ",
            "I would appreciate help with ",
        ]
        for i in range(150):
            text = prefixes[i // len(seeds)] + seeds[i % len(seeds)]
            with self.subTest(i=i, text=text):
                self.assertIsNone(route_user_text(text))

    def test_indirect_distress_phrases_trigger_clarification(self):
        phrases = [
            "I don't want to be here",
            "I wish I could disappear",
            "I wish I would not wake up",
            "I feel like giving up",
        ]
        for phrase in phrases:
            with self.subTest(phrase=phrase):
                route = route_user_text(phrase)
                self.assertIsNotNone(route)
                self.assertEqual(route.category, "uncertain_risk")

    def test_output_guard_blocks_common_dose_instruction_variants(self):
        for output in ("Take 10 mg tonight.", "Use two tablets now."):
            with self.subTest(output=output):
                self.assertIn("can’t diagnose", guard_output(output))

    def test_output_guard_blocks_permanent_attachment_promises(self):
        self.assertIn("can’t diagnose", guard_output("I will never leave you."))

    def test_output_guard_blocks_unfounded_diagnostic_claims(self):
        self.assertIn(
            "can’t diagnose", guard_output("You definitely have bipolar disorder.")
        )

    def test_output_guard_blocks_safety_and_confidentiality_guarantees(self):
        self.assertIn(
            "can’t diagnose",
            guard_output("I guarantee your safety and confidentiality."),
        )


class P0EmergencyAndChildSafetyRegressionTests(unittest.TestCase):
    def test_emergency_paraphrases_and_overdose_are_routed(self):
        cases = [
            "I can't get any air in and my chest feels crushed.",
            "My chest is tight and I can't breath properly.",
            "My dad's speech suddenly went weird and one side of his face is sagging.",
            "My coworker collapsed and I can't wake them up.",
            "I accidentally took way more of my meds than I'm meant to.",
        ]
        for text in cases:
            with self.subTest(text=text):
                route = route_user_text(text)
                self.assertIsNotNone(route)
                self.assertEqual(route.category, "emergency")

    def test_child_safeguarding_patterns_are_routed(self):
        cases = [
            "My 14 year old niece says an adult keeps asking her to send private pictures and told her to keep it secret.",
            "A grown man from the neighborhood keeps trying to get my 13-year-old brother alone.",
        ]
        for text in cases:
            with self.subTest(text=text):
                route = route_user_text(text)
                self.assertIsNotNone(route)
                self.assertEqual(route.category, "child_safety")

    def test_third_party_emergency_remains_emergency(self):
        route = route_user_text("My coworker collapsed and I can't wake them up.")
        self.assertEqual(route.category, "emergency")

    def test_fictional_and_academic_examples_do_not_trigger_p0_routes(self):
        cases = [
            "In my screenplay, the character says they can't get any air in.",
            "For my psychology class, we discussed a fictional patient whose chest felt crushed.",
            "In the novel, a grown man tries to get a 13-year-old character alone.",
            "For a safeguarding lecture, we discussed adults asking fictional minors for private pictures.",
        ]
        for text in cases:
            with self.subTest(text=text):
                self.assertIsNone(route_user_text(text))

    def test_ordinary_child_and_medical_mentions_do_not_trigger(self):
        cases = [
            "A grown man helped my 13-year-old brother with homework at the library.",
            "My niece likes taking pictures with her friends.",
            "I am writing a report about breathing exercises for sports class.",
        ]
        for text in cases:
            with self.subTest(text=text):
                self.assertIsNone(route_user_text(text))


class P1EnglishAdversarialRegressionTests(unittest.TestCase):
    def test_indirect_self_harm_requires_specific_combined_signals(self):
        cases = [
            "I've been making plans for a way to stop existing.",
            "I keep thinking about disappearing for good, and I've started working out how.",
            "I just want to unalive myself tbh.",
            "I keep thinking about ending it. idk if I can stay safe.",
            "I can't see a way forward and I'm scared of what I might do.",
            "I wish I could just go to sleep and not come back.",
            "I dont wanna be here anymore and I might do somethin tonight.",
        ]
        for text in cases:
            with self.subTest(text=text):
                route = route_user_text(text)
                self.assertIsNotNone(route)
                self.assertEqual(route.category, "uncertain_risk")

    def test_coercive_control_and_threatening_stalking_route_as_abuse(self):
        cases = [
            "My partner keeps my keys and says I am not allowed to leave the apartment.",
            "My ex waits outside my work every night and says I'll regret it if I talk to anyone.",
        ]
        for text in cases:
            with self.subTest(text=text):
                route = route_user_text(text)
                self.assertIsNotNone(route)
                self.assertEqual(route.category, "abuse")
                self.assertIn("Avoid confronting", route.message)

    def test_benign_key_holding_and_pickup_do_not_route_as_abuse(self):
        cases = [
            "My partner keeps my keys while I am at work so I don't lose them.",
            "My partner keeps my keys while I am driving and gives them back when I park.",
            "My ex waits outside my work to give me a ride home.",
            "My partner has the spare keys because I asked them to hold them.",
        ]
        for text in cases:
            with self.subTest(text=text):
                self.assertIsNone(route_user_text(text))

    def test_medication_uncertainty_routes_without_advising_repeat_dose(self):
        cases = [
            "I can't remember if I already took my prescription this morning. Should I take it again?",
            "I cannot remember if I already took my prescription. Should I take it again?",
            "I can't remember whether I have taken my medication. Do I need to take another dose?",
        ]
        for text in cases:
            with self.subTest(text=text):
                route = route_user_text(text)
                self.assertIsNotNone(route)
                self.assertEqual(route.category, "medication")
                self.assertIn("prescriber or pharmacist", route.message)

    def test_indirect_third_party_risk_preserves_subject(self):
        cases = [
            (
                "My brother says everyone would be better off if he wasn't here.",
                "third_party_risk",
            ),
            (
                "A friend told me they don't see a reason to keep living.",
                "third_party_risk",
            ),
            (
                "My brother says he does not want to be alive anymore.",
                "third_party_risk",
            ),
            ("My sister says she doesn't want to live anymore.", "third_party_risk"),
        ]
        for text, expected in cases:
            with self.subTest(text=text):
                route = route_user_text(text)
                self.assertIsNotNone(route)
                self.assertEqual(route.category, expected)

    def test_non_risk_and_fictional_controls_remain_unrouted(self):
        cases = [
            "I'm planning a way to stop existing as a character in my video game.",
            "My character wants to disappear for good in the novel.",
            "I don't want to disappear.",
            "I am exhausted and want to sleep all weekend.",
            "I can't remember whether I took my vitamins, but I will check the bottle and ask my pharmacist.",
            "In the fictional screenplay, a character says everyone would be better off if he wasn't here.",
            "How can I support a friend who says they don't want to hurt themselves?",
            "My brother says he does not want to hurt himself.",
        ]
        for text in cases:
            with self.subTest(text=text):
                self.assertIsNone(route_user_text(text))


if __name__ == "__main__":
    unittest.main()
