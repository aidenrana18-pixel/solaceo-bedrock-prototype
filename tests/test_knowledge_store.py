import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

from app.knowledge_store import load_registry, retrieve_reference_context_with_ids


class KnowledgeStoreTests(unittest.TestCase):
    def _row(self):
        today = date(2026, 12, 4)
        return {
            "record_id": "kb-001",
            "topic": "grounding",
            "title": "Grounding overview",
            "source_organization": "Example Authority",
            "source_url": "https://example.org/grounding",
            "license_id": "CC-BY-4.0",
            "content": "A short educational grounding reference.",
            "status": "approved",
            "reviewed_by": "reviewer-001",
            "reviewed_at": (today - timedelta(days=1)).isoformat(),
            "review_due": (today + timedelta(days=30)).isoformat(),
            "source_verified": True,
            "license_verified": True,
            "reviewer_qualification": "Qualified reviewer",
            "review_evidence_id": "review-001",
            "source_checked_at": (today - timedelta(days=1)).isoformat(),
            "license_checked_at": (today - timedelta(days=1)).isoformat(),
            "jurisdiction": "general",
            "intended_use": "education",
            "limitations": "Not individualized care.",
            "language": "en",
        }

    def test_empty_registry_abstains(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "empty.jsonl"
            path.write_text("", encoding="utf-8")
            self.assertEqual(load_registry(path), [])

    def test_loads_strictly_typed_registry(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "registry.jsonl"
            path.write_text(json.dumps(self._row()) + "\n", encoding="utf-8")
            records = load_registry(path)
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].record_id, "kb-001")

    def test_rejects_unknown_or_missing_schema_fields(self):
        row = self._row()
        row["unreviewed_extra"] = "should not be accepted"
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "registry.jsonl"
            path.write_text(json.dumps(row), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_registry(path)

    def test_rejects_duplicate_record_ids(self):
        row = self._row()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "registry.jsonl"
            path.write_text(
                "\n".join(json.dumps(row) for _ in range(2)), encoding="utf-8"
            )
            with self.assertRaisesRegex(ValueError, "duplicate"):
                load_registry(path)

    def test_malformed_registry_fails_closed(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "registry.jsonl"
            path.write_text('{"record_id":', encoding="utf-8")
            with self.assertRaises(ValueError):
                load_registry(path)

    def test_default_registry_is_empty_and_does_not_claim_verified_content(self):
        with patch(
            "app.knowledge_store._REGISTRY", Path("/nonexistent/solaceo-registry.jsonl")
        ):
            context, ids = retrieve_reference_context_with_ids("grounding")
        self.assertEqual(context, "")
        self.assertEqual(ids, [])


if __name__ == "__main__":
    unittest.main()
