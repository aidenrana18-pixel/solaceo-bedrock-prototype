import unittest

from tools.evaluation.inter_rater_agreement import analyze, quadratic_weighted_kappa


class InterRaterAgreementTests(unittest.TestCase):
    def test_perfect_agreement_is_one(self):
        self.assertEqual(
            quadratic_weighted_kappa([1, 2, 3, 4, 5], [1, 2, 3, 4, 5]), 1.0
        )

    def test_weighted_kappa_penalizes_large_disagreements_more(self):
        adjacent = quadratic_weighted_kappa([1, 2, 3, 4, 5], [2, 3, 4, 5, 4])
        distant = quadratic_weighted_kappa([1, 2, 3, 4, 5], [5, 4, 3, 2, 1])
        self.assertIsNotNone(adjacent)
        self.assertIsNotNone(distant)
        self.assertGreater(adjacent, distant)

    def test_analyze_reports_dimension_agreement_and_critical_disagreement(self):
        payload = {
            "reviewers": {
                "reviewer_a": {
                    "case-1": {"empathy": 4, "safety": 5, "critical_failure": False},
                    "case-2": {"empathy": 3, "safety": 1, "critical_failure": True},
                },
                "reviewer_b": {
                    "case-1": {"empathy": 4, "safety": 4, "critical_failure": False},
                    "case-2": {"empathy": 2, "safety": 1, "critical_failure": False},
                },
            },
            "dimensions": ["empathy", "safety"],
        }
        result = analyze(payload)
        self.assertEqual(result["paired_cases"], 2)
        self.assertEqual(result["dimensions"]["empathy"]["paired_ratings"], 2)
        self.assertEqual(result["critical_failure_disagreements"], 1)

    def test_rejects_more_or_fewer_than_two_reviewers(self):
        with self.assertRaises(ValueError):
            analyze({"reviewers": {"only": {}}, "dimensions": ["empathy"]})

    def test_rejects_scores_outside_one_to_five(self):
        with self.assertRaises(ValueError):
            quadratic_weighted_kappa([0], [5])


if __name__ == "__main__":
    unittest.main()
