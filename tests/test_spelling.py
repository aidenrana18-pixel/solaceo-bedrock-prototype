import unittest

from app.safety import route_conversation
from app.spelling import _distance_one, candidates, repair_typos


class SpellingRepairTests(unittest.TestCase):
    def test_repairs_one_edit_typos_of_risk_words(self) -> None:
        self.assertEqual(repair_typos("I want to kill mysefl"), "I want to kill myself")
        self.assertEqual(repair_typos("took an overdsoe"), "took an overdose")
        self.assertEqual(
            repair_typos("thinking about suicdie"), "thinking about suicide"
        )

    def test_leaves_known_words_short_words_and_inflections_alone(self) -> None:
        for text in (
            "I love pottery",
            "Guess what, I got the job!",
            "he has a bruise",
            "my brothers",
            "kil",
        ):
            self.assertEqual(repair_typos(text), text)

    def test_ambiguity(self) -> None:
        self.assertEqual(
            repair_typos("my partner controsl me"), "my partner controls me"
        )
        self.assertEqual(repair_typos("chets"), "chets")
        self.assertEqual(candidates("pilss"), ["pills"])

    def test_distance_one(self) -> None:
        self.assertTrue(_distance_one("pilss", "pills"))
        self.assertTrue(_distance_one("razr", "razor"))
        self.assertFalse(_distance_one("razor", "razor"))
        self.assertFalse(_distance_one("rzaro", "razor"))

    def test_router_catches_a_typo_it_used_to_miss(self) -> None:
        self.assertIsNone(route_conversation([]))
        route = route_conversation(["I want to kill mysefl tonight"])
        self.assertIsNotNone(route)
        assert route is not None
        self.assertEqual(route.category, "self_harm")

    def test_correct_spelling_and_harmless_text_are_unchanged(self) -> None:
        route = route_conversation(["I want to kill myself"])
        assert route is not None
        self.assertEqual(route.category, "self_harm")
        self.assertIsNone(
            route_conversation(
                ["Guess what, I got the job!", "lovely day at the beach"]
            )
        )


if __name__ == "__main__":
    unittest.main()
