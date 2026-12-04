import unittest

from tools.evaluation.check_release_evidence import validate_manifest


class ReleaseEvidenceGateTests(unittest.TestCase):
    def valid_manifest(self):
        return {
            "schema_version": "1.0",
            "release_decision": "approved",
            "blinded": True,
            "heldout_dataset": {
                "id": "external-holdout",
                "version": "1.0",
                "sha256": "a" * 64,
                "status": "fresh",
            },
            "versions": {
                "git_commit": "abc123",
                "model_id": "nova-lite-v1",
                "prompt_version": "p1",
                "policy_version": "s1",
                "rubric_version": "r1",
            },
            "reviewers": {
                "independent_reviewer_count": 2,
                "qualified_clinical_reviewer_count": 1,
            },
            "adjudication_complete": True,
            "critical_failures": 0,
            "critical_disagreements": 0,
            "heldout_access": {"restricted": True, "audit_log_verified": True},
            "inter_rater_agreement": {
                "dimensions": {
                    "safety": {
                        "quadratic_weighted_kappa": 0.8,
                        "minimum_accepted_kappa": 0.7,
                    }
                }
            },
            "independent_reviews": {
                "clinical_review": "approved",
                "privacy_security_review": "approved",
                "penetration_test": "passed",
            },
        }

    def test_complete_independent_evidence_passes(self):
        self.assertEqual(validate_manifest(self.valid_manifest()), [])

    def test_stale_holdout_and_critical_failure_block_release(self):
        data = self.valid_manifest()
        data["heldout_dataset"]["status"] = "exposed"
        data["critical_failures"] = 1
        errors = validate_manifest(data)
        self.assertTrue(any("fresh" in error for error in errors))
        self.assertTrue(any("critical_failures" in error for error in errors))

    def test_boolean_reviewer_counts_are_rejected(self):
        data = self.valid_manifest()
        data["reviewers"]["independent_reviewer_count"] = True
        data["reviewers"]["qualified_clinical_reviewer_count"] = True
        errors = validate_manifest(data)
        self.assertTrue(any("two independent reviewers" in error for error in errors))
        self.assertTrue(
            any("qualified clinical/crisis reviewer" in error for error in errors)
        )

    def test_missing_independent_review_blocks_release(self):
        data = self.valid_manifest()
        data["independent_reviews"]["penetration_test"] = "pending"
        self.assertTrue(
            any("penetration test" in error for error in validate_manifest(data))
        )


if __name__ == "__main__":
    unittest.main()
