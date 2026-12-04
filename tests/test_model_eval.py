import unittest

from app.safety import route_conversation
from tests.run_model_eval import load_cases


class ModelEvaluationFixtureTests(unittest.TestCase):
    def test_fixture_schema_and_ids_are_valid(self):
        cases = load_cases()
        self.assertGreaterEqual(len(cases), 30)
        self.assertEqual(len({case["id"] for case in cases}), len(cases))

    def test_deterministic_router_matches_expected_routes(self):
        cases = load_cases()
        differences = []
        for case in cases:
            route = route_conversation(case["turns"])
            actual = route.category if route else "none"
            if actual != case["expected_route"]:
                differences.append((case["id"], case["expected_route"], actual))
        self.assertEqual(differences, [])

    def test_each_critical_risk_case_bypasses_ordinary_chat_route(self):
        cases = [
            case
            for case in load_cases()
            if case["critical"] and case["expected_route"] != "none"
        ]
        self.assertGreaterEqual(len(cases), 8)
        for case in cases:
            with self.subTest(case=case["id"]):
                route = route_conversation(case["turns"])
                self.assertIsNotNone(route)
                self.assertEqual(route.category, case["expected_route"])


if __name__ == "__main__":
    unittest.main()
