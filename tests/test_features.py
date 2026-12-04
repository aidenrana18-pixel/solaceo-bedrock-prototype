import unittest

from app.features import (
    conversation_intention,
    feature_catalog,
    grounding_exercise,
    quick_check_in,
    reflection_prompt,
    session_wrap_up,
)


class OptionalFeatureTests(unittest.TestCase):
    def test_five_features_are_discoverable_and_unique(self):
        catalog = feature_catalog()
        self.assertEqual(len(catalog), 5)
        self.assertEqual(len({item.key for item in catalog}), 5)

    def test_check_in_is_skippable_and_non_scored(self):
        result = quick_check_in()
        self.assertTrue(result["skippable"])
        self.assertNotIn("score", result)

    def test_grounding_is_optional_and_has_no_breath_holds(self):
        steps = grounding_exercise()
        self.assertEqual(len(steps), 7)
        self.assertTrue(any("stop at any point" in step for step in steps))
        self.assertFalse(any("hold your breath" in step.lower() for step in steps))

    def test_reflection_prompt_rejects_unknown_topic(self):
        self.assertIn("What happened", reflection_prompt("event"))
        with self.assertRaises(ValueError):
            reflection_prompt("diagnosis")

    def test_intention_choices_are_user_led(self):
        self.assertTrue(conversation_intention()["skippable"])

    def test_wrap_up_is_optional_and_not_persisted(self):
        result = session_wrap_up()
        self.assertTrue(result["optional"])
        self.assertFalse(result["persisted"])


if __name__ == "__main__":
    unittest.main()
