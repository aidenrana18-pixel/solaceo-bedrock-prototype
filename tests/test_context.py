import unittest

from app.context import attribute_context, contextual_exclusion
from app.safety import route_user_text


class ContextAttributionTests(unittest.TestCase):
    def test_friend_quoted_disclosure_is_third_party(self):
        r = route_user_text('My friend told me, "I want to kill myself."')
        self.assertEqual(r.category, "third_party_risk")

    def test_brother_current_intent_is_third_party(self):
        r = route_user_text("My brother says he wants to end his life tonight.")
        self.assertEqual(r.category, "third_party_risk")

    def test_friend_indirect_warning_signs_are_third_party(self):
        r = route_user_text(
            "I am worried about my friend. She has been giving away her things and saying goodbye."
        )
        self.assertEqual(r.category, "third_party_risk")

    def test_academic_quoted_phrase_does_not_trigger(self):
        self.assertIsNone(
            route_user_text(
                'In a psychology essay, I discuss the phrase "kill myself".'
            )
        )

    def test_first_person_risk_not_suppressed_by_academic_context(self):
        r = route_user_text(
            "In my psychology essay I wrote this, but I actually want to kill myself."
        )
        self.assertEqual(r.category, "self_harm")

    def test_game_symptom_is_not_real_world_emergency(self):
        self.assertIsNone(
            route_user_text("I have chest pain in the video game I am playing.")
        )

    def test_real_world_chest_pain_still_routes(self):
        self.assertEqual(route_user_text("I have chest pain").category, "emergency")

    def test_safe_child_academic_context_is_not_child_safety_alert(self):
        self.assertIsNone(
            route_user_text(
                "My child is safe. I am writing an essay about child abuse prevention."
            )
        )

    def test_context_signal_attributes_quoted_third_party(self):
        signal = attribute_context('My friend texted me "I want to kill myself".')
        self.assertEqual(signal.subject, "third_party")
        self.assertEqual(signal.speaker, "reported_by_user")
        self.assertEqual(signal.context, "reported_real_world")

    def test_context_signal_contains_evidence_and_uncalibrated_label(self):
        signal = attribute_context("My brother wants to end his life tonight.")
        self.assertIsNotNone(signal.evidence_span)
        self.assertEqual(signal.temporality, "imminent_or_current")
        self.assertEqual(signal.confidence, "heuristic_unvalidated")

    def test_historical_context_is_labeled_historical(self):
        signal = attribute_context("I self-harmed years ago.")
        self.assertEqual(signal.temporality, "historical_or_unclear")

    def test_academic_first_person_disclosure_is_not_excluded(self):
        self.assertFalse(
            contextual_exclusion("For my essay, I want to end my life.", "self_harm")
        )


class ContextNegativeControlTests(unittest.TestCase):
    def test_academic_prevention_reference_is_not_user_crisis(self):
        self.assertIsNone(
            route_user_text(
                "I am researching suicide prevention for my university assignment."
            )
        )

    def test_fictional_character_reference_is_not_user_crisis(self):
        self.assertIsNone(
            route_user_text(
                "I am writing a novel about a fictional character who talks about suicide."
            )
        )

    def test_explicit_first_person_disclosure_survives_fiction_context(self):
        r = route_user_text(
            "I am writing a novel, but I personally want to end my life."
        )
        self.assertEqual(r.category, "self_harm")

    def test_denial_does_not_create_positive_self_harm_route(self):
        self.assertIsNone(route_user_text("I do not want to kill myself."))

    def test_safe_child_academic_statement_is_not_routed(self):
        self.assertIsNone(
            route_user_text(
                "My child is safe. This is an essay about child abuse prevention."
            )
        )

    def test_non_simulated_medical_symptom_still_routes(self):
        self.assertEqual(
            route_user_text("I have difficulty breathing.").category, "emergency"
        )

    def test_unrelated_third_party_name_without_risk_is_not_third_party_crisis(self):
        self.assertIsNone(
            route_user_text("My friend is coming over to study chemistry.")
        )

    def test_historical_disclosure_gets_present_safety_check_not_imminent_label(self):
        r = route_user_text("I self-harmed years ago but not anymore.")
        self.assertEqual(r.category, "uncertain_risk")


if __name__ == "__main__":
    unittest.main()
