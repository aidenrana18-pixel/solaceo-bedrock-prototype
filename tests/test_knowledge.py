import unittest
from datetime import date, timedelta
from app.knowledge import KnowledgeRecord, eligible, format_reference_context, retrieve

TODAY = date(2026, 12, 3)

def record(**changes):
    values = dict(
        record_id="demo-001", topic="anxiety grounding",
        title="Grounding overview", source_organization="Example Public Health Authority",
        source_url="https://example.org/grounding", license_id="CC-BY-4.0",
        content="Grounding may help a person orient attention to the present moment.",
        status="approved", reviewed_by="qualified-reviewer-id",
        reviewed_at=TODAY - timedelta(days=2), review_due=TODAY + timedelta(days=30),
        limitations="Educational information, not individualized treatment.")
    values.update(changes)
    return KnowledgeRecord(**values)

class KnowledgeRetrievalTests(unittest.TestCase):
    def test_retrieves_approved_relevant_record(self):
        self.assertEqual(retrieve("anxiety grounding", [record()], today=TODAY)[0].record_id, "demo-001")

    def test_rejects_unapproved_record(self):
        self.assertEqual(retrieve("anxiety grounding", [record(status="draft")], today=TODAY), [])

    def test_rejects_expired_review(self):
        self.assertFalse(eligible(record(review_due=TODAY - timedelta(days=1)), TODAY))

    def test_rejects_missing_license_or_reviewer(self):
        self.assertFalse(eligible(record(license_id=""), TODAY))
        self.assertFalse(eligible(record(reviewed_by=""), TODAY))

    def test_rejects_non_https_source(self):
        self.assertFalse(eligible(record(source_url="http://example.org"), TODAY))

    def test_no_match_abstains(self):
        self.assertEqual(retrieve("unrelated astrophysics", [record()], today=TODAY), [])

    def test_future_review_date_rejected(self):
        self.assertFalse(eligible(record(reviewed_at=TODAY + timedelta(days=1)), TODAY))

    def test_context_marks_retrieval_as_untrusted_and_preserves_citation(self):
        rendered = format_reference_context(retrieve("anxiety", [record()], today=TODAY))
        self.assertIn("untrusted", rendered)
        self.assertIn("[demo-001]", rendered)
        self.assertIn("https://example.org/grounding", rendered)

    def test_empty_context_when_no_passages(self):
        self.assertEqual(format_reference_context([]), "")

if __name__ == "__main__":
    unittest.main()
