import unittest
from datetime import date, timedelta

from app.knowledge import KnowledgeRecord, eligible, format_reference_context, retrieve

TODAY = date(2026, 12, 4)


def record(**changes):
    values = {
        "record_id": "demo-001",
        "topic": "anxiety grounding",
        "title": "Grounding overview",
        "source_organization": "Example Public Health Authority",
        "source_url": "https://example.org/grounding",
        "license_id": "CC-BY-4.0",
        "content": "Grounding may help a person orient attention to the present moment.",
        "status": "approved",
        "reviewed_by": "reviewer-001",
        "reviewed_at": TODAY - timedelta(days=2),
        "review_due": TODAY + timedelta(days=30),
        "source_verified": True,
        "license_verified": True,
        "reviewer_qualification": "Registered mental health researcher",
        "review_evidence_id": "review-record-001",
        "source_checked_at": TODAY - timedelta(days=2),
        "license_checked_at": TODAY - timedelta(days=2),
        "jurisdiction": "general",
        "intended_use": "education",
        "limitations": "Educational information, not individualized treatment.",
        "language": "en",
    }
    values.update(changes)
    return KnowledgeRecord(**values)


class KnowledgeRetrievalTests(unittest.TestCase):
    def test_retrieves_explicitly_verified_relevant_record(self):
        hits = retrieve("anxiety grounding", [record()], today=TODAY)
        self.assertEqual([hit.record_id for hit in hits], ["demo-001"])

    def test_rejects_unapproved_or_unverified_records(self):
        for changes in (
            {"status": "draft"},
            {"source_verified": False},
            {"license_verified": False},
            {"reviewer_qualification": ""},
            {"review_evidence_id": ""},
        ):
            with self.subTest(changes=changes):
                self.assertEqual(
                    retrieve("anxiety grounding", [record(**changes)], today=TODAY), []
                )

    def test_rejects_expired_or_future_review_dates(self):
        self.assertFalse(eligible(record(review_due=TODAY - timedelta(days=1)), TODAY))
        self.assertFalse(eligible(record(reviewed_at=TODAY + timedelta(days=1)), TODAY))

    def test_rejects_stale_source_license_or_reviewer_checks(self):
        stale = TODAY - timedelta(days=366)
        self.assertFalse(eligible(record(reviewed_at=stale), TODAY))
        self.assertFalse(eligible(record(source_checked_at=stale), TODAY))
        self.assertFalse(eligible(record(license_checked_at=stale), TODAY))

    def test_rejects_missing_license_or_reviewer(self):
        self.assertFalse(eligible(record(license_id=""), TODAY))
        self.assertFalse(eligible(record(reviewed_by=""), TODAY))

    def test_rejects_non_https_or_local_sources(self):
        self.assertFalse(eligible(record(source_url="http://example.org"), TODAY))
        self.assertFalse(
            eligible(record(source_url="https://localhost/private"), TODAY)
        )

    def test_rejects_unsupported_intended_use(self):
        self.assertFalse(eligible(record(intended_use="treatment"), TODAY))
        self.assertEqual(
            retrieve(
                "anxiety grounding", [record(intended_use="treatment")], today=TODAY
            ),
            [],
        )

    def test_rejects_non_english_registry_records(self):
        self.assertFalse(eligible(record(language="es"), TODAY))
        self.assertEqual(
            retrieve("anxiety grounding", [record(language="es")], today=TODAY), []
        )

    def test_jurisdiction_filter_allows_general_but_not_other_locales(self):
        self.assertEqual(
            len(
                retrieve(
                    "anxiety grounding",
                    [record(jurisdiction="general")],
                    today=TODAY,
                    jurisdiction="AU",
                )
            ),
            1,
        )
        self.assertEqual(
            retrieve(
                "anxiety grounding",
                [record(jurisdiction="US")],
                today=TODAY,
                jurisdiction="AU",
            ),
            [],
        )

    def test_no_match_abstains(self):
        self.assertEqual(
            retrieve("unrelated astrophysics", [record()], today=TODAY), []
        )

    def test_reference_context_is_json_data_with_citation_and_limitations(self):
        rendered = format_reference_context(
            retrieve("anxiety grounding", [record()], today=TODAY)
        )
        self.assertIn('"untrusted_reference_records"', rendered)
        self.assertIn('"record_id":"demo-001"', rendered)
        self.assertIn("https://example.org/grounding", rendered)
        self.assertIn("not individualized treatment", rendered)

    def test_empty_context_when_no_passages(self):
        self.assertEqual(format_reference_context([]), "")


if __name__ == "__main__":
    unittest.main()
