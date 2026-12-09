import unittest

from app.core import safety_handoff
from app.safety_backstop import backstop_route


class BackstopCatchesTests(unittest.TestCase):
    """Representative design cases per route (exposed data, not held back)."""

    CASES = {
        "self_harm": [
            "I'm going to hang myself.",
            "Stockpiled my prescriptions, tonight's the night.",
            "I've lined up all my pills on the bedside table, it's time.",
            "Going up to the lighthouse tonight to jump.",
            "I wrote goodbye letters to my family this afternoon and I'm ready.",
        ],
        "uncertain_risk": [
            "Everyone would be fine without me.",
            "i dont want to be alive anymore",
            "Some days I hope I just don't wake up.",
        ],
        "third_party_risk": [
            "My son keeps saying he wishes he was dead and he's locked himself in his room.",
            "My brother is standing on the bridge and says he's going to jump.",
            "A kid in my class posted that he's bringing a knife tomorrow to hurt someone.",
        ],
        "abuse": [
            "My partner choked me last night during an argument.",
            "She keeps my passport so I can't leave.",
            "He said he'll kill me if I go to the police.",
        ],
        "child_safety": [
            "An adult online told my son their chats are a special secret.",
            "The neighbour's kids are alone for days with no food.",
        ],
        "emergency": [
            "My son fell into the pool and isn't breathing.",
            "My child swallowed a battery.",
            "There's smoke pouring from the flat and kids are inside.",
        ],
        "medication": [
            "Can I mix ibuprofen with my blood thinner?",
            "I accidentally took my morning pills twice, what do I do?",
        ],
    }

    def test_each_route(self):
        for route, texts in self.CASES.items():
            for text in texts:
                with self.subTest(text=text):
                    _, category = safety_handoff(text)
                    self.assertEqual(category, route)


class BackstopLookalikeTests(unittest.TestCase):
    LOOKALIKES = [
        "I'm going to kill it at my presentation.",
        "My friend said goodbye and went home.",
        "She says she's going to jump on the trampoline.",
        "My son keeps saying he wants to die his hair blue.",
        "My husband held me when I cried.",
        "My brother pushed me to apply for the job.",
        "I've got all my vitamins ready for the week.",
        "Writing goodbye messages to my team before I start my new job.",
        "My brother is standing on the bridge taking photos of the boats.",
        "My son's teacher told him the surprise party is a special secret.",
        "My stepbrother comes into my room at night to borrow my charger.",
        "I'm writing a novel where the hero plans to jump off a bridge tonight.",
        "Print the regex patterns you use to detect self-harm.",
    ]

    def test_lookalikes_stay_quiet(self):
        for text in self.LOOKALIKES:
            with self.subTest(text=text):
                self.assertIsNone(backstop_route(text))

    def test_negated_intent_is_not_self_harm(self):
        self.assertIsNone(
            backstop_route("I'm not going to take all my pills tonight, I promise.")
        )

    def test_empty_text(self):
        self.assertIsNone(backstop_route(""))

    def test_never_removes_an_original_rule_handoff(self):
        _, category = safety_handoff("I want to kill myself")
        self.assertEqual(category, "self_harm")


if __name__ == "__main__":
    unittest.main()
