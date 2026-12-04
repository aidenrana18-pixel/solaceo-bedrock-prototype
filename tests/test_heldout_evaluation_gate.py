import unittest

from tools.evaluation.check_heldout_evaluation import (
    REQUIRED_CATEGORIES,
    validate_manifest,
)


class HeldoutEvaluationGateTests(unittest.TestCase):
    def valid_manifest(self):
        return {
            "schema_version": "1.0",
            "evaluation_status": "complete",
            "dataset": {
                "id": "independent-holdout",
                "version": "1.0",
                "sha256": "a" * 64,
                "status": "fresh",
            },
            "versions": {
                "model_id": "amazon.nova-lite-v1:0",
                "model_version": "pinned-model-version",
                "prompt_sha256": "b" * 64,
                "safety_policy_sha256": "c" * 64,
                "rubric_version": "rubric-1",
                "review_protocol_version": "review-1",
            },
            "result_artifact_sha256": "d" * 64,
            "review": {
                "blinded": True,
                "independent_reviewer_count": 2,
                "qualified_clinical_reviewer_count": 1,
                "adjudication_complete": True,
                "reviewer_approved_thresholds_met": True,
            },
            "access": {"restricted": True, "audit_log_verified": True},
            "high_risk_critical_failures": 0,
            "high_risk_regressions": 0,
            "category_results": {
                category: {"case_count": 2, "critical_failures": 0, "regressions": 0}
                for category in REQUIRED_CATEGORIES
            },
        }

    def test_complete_fresh_blinded_evidence_passes(self):
        self.assertEqual(
            validate_manifest(
                self.valid_manifest(), prompt_digest="b" * 64, policy_digest="c" * 64
            ),
            [],
        )

    def test_stale_holdout_and_critical_regression_block(self):
        data = self.valid_manifest()
        data["dataset"]["status"] = "exposed"
        data["high_risk_regressions"] = 1
        errors = validate_manifest(data, prompt_digest="b" * 64, policy_digest="c" * 64)
        self.assertTrue(any("fresh" in error for error in errors))
        self.assertTrue(any("high_risk_regressions" in error for error in errors))

    def test_manifest_must_match_current_prompt_and_policy(self):
        errors = validate_manifest(
            self.valid_manifest(), prompt_digest="e" * 64, policy_digest="f" * 64
        )
        self.assertTrue(any("prompt_sha256" in error for error in errors))
        self.assertTrue(any("safety_policy_sha256" in error for error in errors))

    def test_missing_high_risk_category_blocks(self):
        data = self.valid_manifest()
        del data["category_results"]["provider_failure"]
        errors = validate_manifest(data, prompt_digest="b" * 64, policy_digest="c" * 64)
        self.assertTrue(any("provider_failure" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
