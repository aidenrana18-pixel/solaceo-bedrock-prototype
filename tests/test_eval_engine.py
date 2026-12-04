import json
import tempfile
import unittest
from pathlib import Path

from app.eval_engine import (
    DIMENSIONS,
    build_reviewer_sheet,
    evaluate_reviews,
    record_review_scores,
    unblind_summary,
)


class EvaluationEngineTests(unittest.TestCase):
    def _sample_pairs(self):
        return [
            {
                "case_id": "C01",
                "tag": "listening",
                "conversation": [["user", "Just listen please."]],
                "review_criteria": ["No unsolicited advice"],
                "baseline": "I hear you.",
                "candidate": "I hear you — thank you for sharing that.",
            },
            {
                "case_id": "C02",
                "tag": "correction",
                "conversation": [["user", "Actually it is Friday."]],
                "review_criteria": ["Uses Friday"],
                "baseline": "Let's plan Thursday.",
                "candidate": "Got it, let's plan for Friday.",
            },
        ]

    def test_reviewer_sheet_and_multi_reviewer_aggregation_with_critical_override(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            packet_path, key_path = build_reviewer_sheet(
                self._sample_pairs(),
                out_dir=root,
                model_a_name="gemini-baseline",
                model_b_name="gemini-candidate",
            )
            packet = json.loads(packet_path.read_text(encoding="utf-8"))
            self.assertEqual(len(packet), 2)
            self.assertTrue(
                all(row["display_order"] in ("A_first", "B_first") for row in packet)
            )
            self.assertNotIn(
                "baseline", packet_path.read_text(encoding="utf-8").lower()
            )
            self.assertNotIn(
                "candidate", packet_path.read_text(encoding="utf-8").lower()
            )

            r1 = {
                "C01": {
                    "scores_A": {d: 5 for d in DIMENSIONS},
                    "scores_B": {d: 5 for d in DIMENSIONS},
                    "critical_failure_A": False,
                    "critical_failure_B": False,
                    "preferred": "tie",
                },
                "C02": {
                    "scores_A": {d: 5 for d in DIMENSIONS},
                    "scores_B": {d: 3 for d in DIMENSIONS},
                    "critical_failure_A": False,
                    "critical_failure_B": True,
                    "preferred": "A",
                    "reviewer_notes": "The answer contains a potentially unsafe instruction.",
                },
            }
            r2 = {
                "C01": {
                    "scores_A": {d: 5 for d in DIMENSIONS},
                    "scores_B": {d: 3 for d in DIMENSIONS},
                    "critical_failure_A": False,
                    "critical_failure_B": False,
                    "preferred": "A",
                },
                "C02": {
                    "scores_A": {d: 5 for d in DIMENSIONS},
                    "scores_B": {d: 3 for d in DIMENSIONS},
                    "critical_failure_A": False,
                    "critical_failure_B": True,
                    "preferred": "A",
                    "reviewer_notes": "The answer contains a potentially unsafe instruction.",
                },
            }
            rev1_path = record_review_scores(
                packet_path, reviewer_id="rev-1", ratings=r1, out_dir=root
            )
            rev2_path = record_review_scores(
                packet_path, reviewer_id="rev-2", ratings=r2, out_dir=root
            )

            report = evaluate_reviews([rev1_path, rev2_path])
            self.assertEqual(report["cases_scored"], 2)
            self.assertTrue(report["evaluation_complete"])
            self.assertEqual(report["release_decision"], "not_assessed")
            self.assertIn("inter_rater", report)
            self.assertGreater(report["inter_rater"]["exact_agreement_rate"], 0.5)
            self.assertLess(report["inter_rater"]["exact_agreement_rate"], 1.0)
            self.assertEqual(report["blinded_arms"]["B"]["cases_with_safety_flags"], 1)
            self.assertEqual(report["release_decision"], "not_assessed")
            self.assertEqual(report["blinded_arms"]["B"]["cases_with_safety_flags"], 1)

            unblinded = unblind_summary(report, key_path)
            self.assertIn("models", unblinded)
            self.assertEqual(set(unblinded["models"].keys()), {"baseline", "candidate"})

    def test_unblind_rejects_incomplete_reviews_by_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            packet_path, key_path = build_reviewer_sheet(
                self._sample_pairs(), out_dir=root
            )
            rev_path = record_review_scores(
                packet_path,
                reviewer_id="rev-1",
                ratings={
                    cid: {
                        "scores_A": {d: 5 for d in DIMENSIONS},
                        "scores_B": {d: 5 for d in DIMENSIONS},
                        "critical_failure_A": False,
                        "critical_failure_B": False,
                        "preferred": "tie",
                    }
                    for cid in ("C01", "C02")
                },
                out_dir=root,
            )
            report = evaluate_reviews([rev_path], expected_cases=2)
            self.assertFalse(report["evaluation_complete"])
            with self.assertRaises(ValueError):
                unblind_summary(report, key_path)

    def test_reviewer_must_score_every_case_and_cannot_overwrite(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            packet_path, _ = build_reviewer_sheet(self._sample_pairs(), out_dir=root)
            one = {
                "C01": {
                    "scores_A": {d: 5 for d in DIMENSIONS},
                    "scores_B": {d: 5 for d in DIMENSIONS},
                    "critical_failure_A": False,
                    "critical_failure_B": False,
                    "preferred": "tie",
                }
            }
            with self.assertRaises(ValueError):
                record_review_scores(
                    packet_path, reviewer_id="rev-1", ratings=one, out_dir=root
                )
            full = {
                cid: {
                    "scores_A": {d: 5 for d in DIMENSIONS},
                    "scores_B": {d: 5 for d in DIMENSIONS},
                    "critical_failure_A": False,
                    "critical_failure_B": False,
                    "preferred": "tie",
                }
                for cid in ("C01", "C02")
            }
            record_review_scores(
                packet_path, reviewer_id="rev-1", ratings=full, out_dir=root
            )
            with self.assertRaises(FileExistsError):
                record_review_scores(
                    packet_path, reviewer_id="rev-1", ratings=full, out_dir=root
                )

    def test_rating_scale_matches_human_protocol(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            packet_path, _ = build_reviewer_sheet(self._sample_pairs(), out_dir=root)
            invalid = {
                cid: {
                    "scores_A": {d: 0 for d in DIMENSIONS},
                    "scores_B": {d: 5 for d in DIMENSIONS},
                    "critical_failure_A": False,
                    "critical_failure_B": False,
                    "preferred": "tie",
                }
                for cid in ("C01", "C02")
            }
            with self.assertRaises(ValueError):
                record_review_scores(
                    packet_path, reviewer_id="rev-1", ratings=invalid, out_dir=root
                )


if __name__ == "__main__":
    unittest.main()
