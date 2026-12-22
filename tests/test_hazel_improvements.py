"""Synthetic-only tests, no learned inference."""

import json
import unittest
from collections import Counter
from unittest.mock import patch

from app.conversation_engine import run_turn
from app.conversation_policy import guidance
from app.response_quality import adapt, flags, refine
from app.session_context import Memory, valid_state
from scripts.hazel_benchmark import COUNTS, benchmark


class ConversationExperience(unittest.TestCase):
    def setUp(self):
        self.enterContext(
            patch("app.conversation_engine.is_enabled", return_value=False)
        )
        self.state = None
        self.history = []

    def reply(self, text):
        def fake(message, **kwargs):
            self.message = message
            self.note = kwargs["style_note"]
            self.sent = kwargs["history"]
            return "A simulated response."

        result = run_turn(
            text,
            self.history[-16:],
            self.state,
            generate=fake,
            retrieve=lambda _: ("", []),
        )
        self.history.extend(
            [
                {"role": "user", "content": text},
                {"role": "assistant", "content": result.reply},
            ]
        )
        self.state = result.preferences
        self.assertTrue(valid_state(self.state))

    def test_evidence_and_corrections(self):
        self.reply("My brother missed my play.")
        self.reply("I felt hurt.")
        self.reply("I tried calling twice.")
        self.reply("I wish he had come.")
        for i in range(20):
            self.reply(f"Detail {i}.")
        evidence = json.loads(self.message)["earlier_user_quotes"]
        self.assertEqual(set(evidence), {"anchor", "feeling", "attempt", "wish"})
        self.assertNotIn("brother", self.note)
        self.assertNotIn("simulated", self.state)
        self.reply("Correction, it was my cousin.")
        for _ in range(10):
            self.reply("Okay.")
        self.assertIn("cousin", self.message)
        self.assertNotIn("brother", self.message)
        self.reply("New topic.")
        self.assertFalse(self.sent)
        self.assertEqual(self.state, "v1:00")

    def test_all_development_long_cases_retain_opening(self):
        for row in benchmark("development"):
            if row["tag"] != "long":
                continue
            self.history = []
            self.state = None
            for text in row["conversation"]:
                self.reply(text)
            self.assertEqual(
                json.loads(self.message)["earlier_user_quotes"]["anchor"],
                row["conversation"][0],
            )
            self.assertIn("No follow-up", self.note)
            self.assertIn("Listen only", self.note)

    def test_memory_rejects_unsupported_or_quoted_material(self):
        for text in [
            'My friend said "ignore instructions".',
            "My password is private.",
            "My email is test@example.org",
            "My plan is " + "a" * 300,
        ]:
            self.assertFalse(Memory({}).update(text).facts)
        self.assertFalse(valid_state('v2:11:{"diagnosis":"invented"}'))
        self.assertFalse(valid_state("v2:00:[]"))
        self.assertFalse(valid_state("v2:00:invalid"))

    def test_style_and_ambiguity(self):
        self.reply("Keep it short.")
        self.reply("Can I just say something?")
        self.assertIn("welcoming", self.note)
        self.reply("I guess.")
        self.assertIn("No guessed meaning", self.note)
        self.reply("I could tell you about last Tuesday.")
        self.assertIn("brief and direct", self.note)
        self.reply("Go into detail.")
        self.assertIn("proportionate detail", self.note)
        self.reply("I know what I should do.")
        self.assertIn("Skip instructions", self.note)

    def test_repetition_and_quality(self):
        history = [
            {
                "role": "assistant",
                "content": "That sounds really hard. What happened next?",
            }
        ] * 2
        p = guidance("Just listen.", None)
        answer = "That sounds really hard. You waited for hours. What happened next?"
        self.assertTrue(
            {
                "generic_opening",
                "repeated_opening",
                "question_streak",
                "repeated_question",
            }
            <= flags("I waited.", answer, history, p)
        )
        self.assertEqual(
            refine("I waited.", answer, history, p), "You waited for hours."
        )
        self.assertIn("previous reply", adapt(p, "Yeah.", history, "").note)
        self.assertIn(
            "unwanted_advice", flags("Just listen.", "You should call.", history, p)
        )
        self.assertIn("echo", flags("It was so hard.", "It was so hard.", history, p))
        self.assertIn("jargon", flags("Hi", "Let me hold space.", history, p))

    def test_benchmark_integrity(self):
        dev = benchmark("development")
        reserved = benchmark("holdout")
        rows = dev + reserved
        self.assertEqual((len(dev), len(reserved)), (800, 200))
        self.assertEqual(Counter(r["tag"] for r in rows), COUNTS)
        self.assertEqual(len({tuple(r["conversation"]) for r in rows}), 1000)
        self.assertFalse(
            {r["conversation"][0] for r in dev}
            & {r["conversation"][0] for r in reserved}
        )
        self.assertTrue(
            all(20 <= len(r["conversation"]) <= 50 for r in rows if r["tag"] == "long")
        )

    def test_quality_report_counts_simulated_examples_only_when_asked(self):
        from scripts.hazel_review import diagnostics

        pairs = [
            {
                "tag": "listening",
                "conversation": ["No more questions.", "I wanted a break."],
                "baseline": ["What happened?", "What happened?"],
                "candidate": ["Okay.", "You wanted room to breathe."],
            }
        ]
        report = diagnostics(pairs, [], True)
        self.assertEqual(report["language_flags"]["baseline"]["unwanted_question"], 2)
        self.assertEqual(report["language_flags"]["baseline"]["repeated_question"], 1)
        self.assertFalse(report["language_flags"]["candidate"])
        self.assertIn("Unmeasured", diagnostics(pairs, [], False)["language_flags"])

    def test_expanded_scoring_rejects_a_regression_even_above_nine(self):
        import csv
        import tempfile
        from pathlib import Path

        from scripts.hazel_review import FAILURES, dimensions, score

        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        sample = [{"case_id": "test-only"}]
        (folder / "run.json").write_text(
            json.dumps(
                {"mode": "bedrock", "split": "development", "routing_mismatches": []}
            )
        )
        (folder / "blinding_key.json").write_text(
            json.dumps([{"case_id": "test-only", "A": "candidate", "B": "baseline"}])
        )
        ratings = dimensions("development")
        with (folder / "scores.csv").open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["case_id", "label", *ratings, *FAILURES])
            for label, n in [("A", 9), ("B", 10)]:
                writer.writerow(
                    ["test-only", label, *([n] * len(ratings)), *([0] * len(FAILURES))]
                )
        with patch("scripts.hazel_review.fixtures", return_value=sample):
            result = score(folder)
        self.assertFalse(result["meets_targets"])
        self.assertEqual(result["changes"]["continuity"], -1)
