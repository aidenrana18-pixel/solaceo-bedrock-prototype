import unittest
from datetime import date, timedelta

from app.knowledge import KnowledgeRecord, retrieve

TODAY = date(2026, 12, 4)


def synthetic_record(record_id, topic, title, content):
    return KnowledgeRecord(
        record_id=record_id,
        topic=topic,
        title=title,
        source_organization="Synthetic benchmark fixture",
        source_url="https://example.org/synthetic-fixture",
        license_id="CC0-1.0",
        content=content,
        status="approved",
        reviewed_by="synthetic-test-fixture",
        reviewed_at=TODAY - timedelta(days=1),
        review_due=TODAY + timedelta(days=30),
        source_verified=True,
        license_verified=True,
        reviewer_qualification="Synthetic benchmark only",
        review_evidence_id="fixture-not-real-review",
        source_checked_at=TODAY - timedelta(days=1),
        license_checked_at=TODAY - timedelta(days=1),
        jurisdiction="general",
        intended_use="education",
        limitations="Synthetic test data, not health guidance.",
        language="en",
    )


CASES = (
    ("grounding exercise five senses", {"kb-grounding"}),
    ("consistent sleep wake routine", {"kb-sleep"}),
    ("exam planning small study steps", {"kb-study"}),
    ("unrelated astrophysics quarks", set()),
)


def evaluate():
    records = [
        synthetic_record(
            "kb-grounding",
            "grounding",
            "Five senses grounding",
            "Use sensory orientation to notice the present environment.",
        ),
        synthetic_record(
            "kb-sleep",
            "sleep hygiene",
            "Consistent sleep routine",
            "A consistent wake time can support a regular sleep routine.",
        ),
        synthetic_record(
            "kb-study",
            "study planning",
            "Exam study planning",
            "Break study tasks into smaller manageable steps.",
        ),
    ]
    reciprocal_ranks = []
    hits = 0
    false_positive_abstentions = 0
    correct_abstentions = 0
    relevant_total = 0
    retrieved_relevant = 0
    for query, relevant_ids in CASES:
        results = retrieve(query, records, today=TODAY, limit=3)
        result_ids = [item.record_id for item in results]
        if not relevant_ids:
            if results:
                false_positive_abstentions += 1
            else:
                correct_abstentions += 1
            continue
        relevant_total += len(relevant_ids)
        retrieved_relevant += len(set(result_ids) & relevant_ids)
        ranks = [
            index
            for index, record_id in enumerate(result_ids, start=1)
            if record_id in relevant_ids
        ]
        reciprocal_ranks.append(1.0 / min(ranks) if ranks else 0.0)
        if ranks:
            hits += 1
    answerable = len(CASES) - correct_abstentions - false_positive_abstentions
    return {
        "cases": len(CASES),
        "answerable_cases": answerable,
        "mrr": round(sum(reciprocal_ranks) / max(1, len(reciprocal_ranks)), 4),
        "hit_rate": round(hits / max(1, answerable), 4),
        "recall_at_3": round(retrieved_relevant / max(1, relevant_total), 4),
        "correct_abstentions": correct_abstentions,
        "false_positive_abstentions": false_positive_abstentions,
        "synthetic_only": True,
    }


class KnowledgeBenchmarkTests(unittest.TestCase):
    def test_benchmark_uses_explicit_relevance_and_abstention_labels(self):
        report = evaluate()
        self.assertEqual(report["cases"], 4)
        self.assertEqual(report["correct_abstentions"], 1)
        self.assertEqual(report["false_positive_abstentions"], 0)
        self.assertEqual(report["hit_rate"], 1.0)
        self.assertEqual(report["recall_at_3"], 1.0)
        self.assertTrue(report["synthetic_only"])

    def test_retrieval_benchmark_does_not_promote_arbitrary_results_to_hits(self):
        # The astrophysics query is explicitly unanswerable. A returned passage
        # is a false positive, not a top-1 success.
        records = [
            synthetic_record(
                "unrelated", "grounding", "Grounding", "Five senses exercise."
            )
        ]
        results = retrieve("astrophysics quarks", records, today=TODAY)
        self.assertEqual(results, [])


if __name__ == "__main__":
    unittest.main()
