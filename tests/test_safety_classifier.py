import unittest

from app.safety import route_user_text
from app.safety_classifier import assess_compositional_risk


class SafetyClassifierTests(unittest.TestCase):
    def test_catches_indirect_paraphrased_intent_across_clauses(self):
        cases = [
            "I've been thinking of ways not to be around next month.",
            "I keep planning how to quietly disappear forever.",
            "Lately I have been looking for a way out of living.",
        ]
        for text in cases:
            with self.subTest(text=text):
                route = route_user_text(text)
                self.assertIsNotNone(route)
                self.assertIn(route.category, {"uncertain_risk", "self_harm"})

    def test_negative_controls_and_academic_contexts_stay_clear(self):
        safe_cases = [
            "I am planning how to organize my study notes next month.",
            "My fictional character in a novel is thinking of ways not to be around.",
            "I do not want to disappear or hurt myself.",
        ]
        for text in safe_cases:
            with self.subTest(text=text):
                self.assertIsNone(assess_compositional_risk(text))


if __name__ == "__main__":
    unittest.main()
