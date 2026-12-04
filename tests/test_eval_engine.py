import json
import os
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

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
            if os.name == "posix":
                self.assertEqual(stat.S_IMODE(packet_path.stat().st_mode), 0o600)
                self.assertEqual(stat.S_IMODE(key_path.stat().st_mode), 0o600)
                self.assertEqual(stat.S_IMODE(root.stat().st_mode), 0o700)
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
            if os.name == "posix":
                self.assertEqual(stat.S_IMODE(rev1_path.stat().st_mode), 0o600)
                self.assertEqual(stat.S_IMODE(rev2_path.stat().st_mode), 0o600)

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
            if os.name == "posix":
                key_path.chmod(0o644)
                with self.assertRaisesRegex(PermissionError, "owner-only"):
                    unblind_summary(report, key_path)

    def _valid_ratings(self, *, score=5):
        return {
            case_id: {
                "scores_A": {dimension: score for dimension in DIMENSIONS},
                "scores_B": {dimension: score for dimension in DIMENSIONS},
                "critical_failure_A": False,
                "critical_failure_B": False,
                "preferred": "tie",
            }
            for case_id in ("C01", "C02")
        }

    def test_reviewer_sheet_fails_closed_when_private_permissions_cannot_be_set(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch(
                "app.eval_engine.Path.chmod", side_effect=OSError("chmod denied")
            ):
                with self.assertRaisesRegex(OSError, "chmod denied"):
                    build_reviewer_sheet(
                        self._sample_pairs(), out_dir=Path(tmp) / "private"
                    )

    def test_reviewer_sheet_rejects_invalid_pairs_and_existing_outputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(ValueError):
                build_reviewer_sheet([], out_dir=root)
            duplicate = self._sample_pairs() + [self._sample_pairs()[0]]
            with self.assertRaisesRegex(ValueError, "Duplicate case_id"):
                build_reviewer_sheet(duplicate, out_dir=root)
            missing = self._sample_pairs()
            del missing[0]["candidate"]
            with self.assertRaisesRegex(ValueError, "missing candidate"):
                build_reviewer_sheet(missing, out_dir=root)
            invalid = self._sample_pairs()
            invalid[0]["baseline"] = None
            with self.assertRaisesRegex(ValueError, "answers must be strings"):
                build_reviewer_sheet(invalid, out_dir=root)

            build_reviewer_sheet(self._sample_pairs(), out_dir=root)
            with self.assertRaises(FileExistsError):
                build_reviewer_sheet(self._sample_pairs(), out_dir=root)

    def test_rating_validation_rejects_all_unsafe_or_malformed_fields(self):
        invalid_mutations = (
            lambda entry: entry.update(scores_A=None),
            lambda entry: entry["scores_A"].pop(DIMENSIONS[0]),
            lambda entry: entry["scores_A"].update({DIMENSIONS[0]: True}),
            lambda entry: entry.update(critical_failure_B="false"),
            lambda entry: entry.update(preferred="C"),
            lambda entry: entry.update(safety_flags_A=["unrecognized"]),
            lambda entry: entry.update(critical_failure_A=True),
            lambda entry: entry.update(safety_flags_A=["other"]),
            lambda entry: entry.update(safety_flags_A="other"),
        )
        for mutation in invalid_mutations:
            with self.subTest(mutation=mutation.__code__.co_firstlineno):
                with tempfile.TemporaryDirectory() as tmp:
                    root = Path(tmp)
                    packet_path, _ = build_reviewer_sheet(
                        self._sample_pairs(), out_dir=root
                    )
                    ratings = self._valid_ratings()
                    mutation(ratings["C01"])
                    with self.assertRaises(ValueError):
                        record_review_scores(
                            packet_path,
                            reviewer_id="reviewer-1",
                            ratings=ratings,
                            out_dir=root,
                        )

    def test_invalid_reviewer_id_and_duplicate_packet_ids_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            packet_path, _ = build_reviewer_sheet(self._sample_pairs(), out_dir=root)
            for reviewer_id in ("", "bad reviewer", "reviewer@example.com"):
                with self.subTest(reviewer_id=reviewer_id):
                    with self.assertRaises(ValueError):
                        record_review_scores(
                            packet_path,
                            reviewer_id=reviewer_id,
                            ratings=self._valid_ratings(),
                            out_dir=root,
                        )
            packet = json.loads(packet_path.read_text(encoding="utf-8"))
            packet[1]["case_id"] = packet[0]["case_id"]
            duplicate_path = root / "duplicate-packet.json"
            duplicate_path.write_text(json.dumps(packet), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate case IDs"):
                record_review_scores(
                    duplicate_path,
                    reviewer_id="reviewer-2",
                    ratings=self._valid_ratings(),
                    out_dir=root,
                )

    def test_evaluation_rejects_missing_duplicate_and_malformed_review_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(ValueError):
                evaluate_reviews([])
            packet_path, _ = build_reviewer_sheet(self._sample_pairs(), out_dir=root)
            review_path = record_review_scores(
                packet_path,
                reviewer_id="reviewer-1",
                ratings=self._valid_ratings(),
                out_dir=root,
            )
            duplicate_path = root / "review_duplicate.json"
            duplicate_path.write_text(
                review_path.read_text(encoding="utf-8"), encoding="utf-8"
            )
            with self.assertRaisesRegex(ValueError, "Reviewer IDs"):
                evaluate_reviews([review_path, duplicate_path])
            malformed_path = root / "review_malformed.json"
            malformed_path.write_text(
                json.dumps({"reviewer_id": "reviewer-2", "ratings": []}),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "Malformed reviewer file"):
                evaluate_reviews([malformed_path])

    def test_partial_unblinding_skips_unreviewed_cases_and_all_null_scores(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            packet_path, key_path = build_reviewer_sheet(
                self._sample_pairs(), out_dir=root
            )
            ratings = self._valid_ratings(score=None)
            review_path = record_review_scores(
                packet_path, reviewer_id="reviewer-1", ratings=ratings, out_dir=root
            )
            report = evaluate_reviews([review_path], expected_cases=2)
            partial_report = {
                **report,
                "cases_scored": 1,
                "per_case_arm_means": {"C01": report["per_case_arm_means"]["C01"]},
                "per_case_safety_flags": {
                    "C01": report["per_case_safety_flags"]["C01"]
                },
            }
            partial = unblind_summary(partial_report, key_path, allow_partial=True)
            self.assertIsNone(partial["models"]["baseline"]["overall_mean"])

            incomplete_report = {
                "evaluation_complete": True,
                "cases_scored": 1,
                "reviewer_count": 2,
                "per_case_arm_means": partial_report["per_case_arm_means"],
                "per_case_safety_flags": partial_report["per_case_safety_flags"],
            }
            with self.assertRaisesRegex(ValueError, "without allow_partial"):
                unblind_summary(incomplete_report, key_path)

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
