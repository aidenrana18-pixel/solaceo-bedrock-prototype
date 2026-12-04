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

    def test_rejects_invalid_field_types_and_non_boolean_verification_flags(self):
        for key, value in (("topic", 42), ("source_verified", "yes")):
            row = self._row()
            row[key] = value
            with self.subTest(key=key):
                with tempfile.TemporaryDirectory() as directory:
                    path = Path(directory) / "registry.jsonl"
                    path.write_text(json.dumps(row), encoding="utf-8")
                    with self.assertRaises(ValueError):
                        load_registry(path)

    def test_rejects_oversized_registry_and_oversized_line(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "registry.jsonl"
            with path.open("wb") as file:
                file.truncate(10_000_001)
            with self.assertRaisesRegex(ValueError, "allowed size"):
                load_registry(path)

            path.write_text("x" * 16_001, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "line 1 exceeds size limit"):
                load_registry(path)

    def test_skips_blank_lines_and_enforces_record_limit(self):
        row = self._row()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "registry.jsonl"
            path.write_text("\n" + json.dumps(row), encoding="utf-8")
            self.assertEqual(len(load_registry(path)), 1)

            rows = [dict(row, record_id=f"kb-{index:04d}") for index in range(5_001)]
            path.write_text(
                "\n".join(json.dumps(item) for item in rows), encoding="utf-8"
            )
            with self.assertRaisesRegex(ValueError, "record limit"):
                load_registry(path)

    def test_retrieval_uses_education_filter_and_returns_reference_ids(self):
        from types import SimpleNamespace

        records = [self._row()]
        passages = [SimpleNamespace(record_id="kb-001")]
        today = date(2026, 12, 4)
        with (
            patch("app.knowledge_store.load_registry", return_value=records),
            patch("app.knowledge_store.retrieve", return_value=passages) as retrieve,
            patch(
                "app.knowledge_store.format_reference_context",
                return_value="safe context",
            ),
        ):
            context, ids = retrieve_reference_context_with_ids(
                "grounding", today=today, jurisdiction="US"
            )
        self.assertEqual(context, "safe context")
        self.assertEqual(ids, ["kb-001"])
        retrieve.assert_called_once_with(
            "grounding",
            records,
            today=today,
            limit=3,
            jurisdiction="US",
            intended_use="education",
        )

    def test_simple_retrieval_wrapper_returns_context_only(self):
        from app.knowledge_store import retrieve_reference_context

        with patch(
            "app.knowledge_store.retrieve_reference_context_with_ids",
            return_value=("safe context", ["kb-001"]),
        ):
            self.assertEqual(retrieve_reference_context("grounding"), "safe context")

    def test_default_registry_is_empty_and_does_not_claim_verified_content(self):
        with patch(
            "app.knowledge_store._REGISTRY", Path("/nonexistent/solaceo-registry.jsonl")
        ):
            context, ids = retrieve_reference_context_with_ids("grounding")
        self.assertEqual(context, "")
        self.assertEqual(ids, [])


if __name__ == "__main__":
    unittest.main()
