"""No provider, optional safety model, or learned backstop is run in these tests."""

import csv
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app.conversation import Conversation
from app.conversation_policy import boundary_reply, guidance
from app.safety import route_user_text
from scripts.hazel_review import cases, score, write_review


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, SOLACEO_CONVERSATION_POLICY="1"))
        self.enterContext(patch("app.safety.model_route", return_value=None))
        self.enterContext(
            patch(
                "app.safety_pipeline.DEFAULT_PIPELINE.safety_net.get", return_value=None
            )
        )

    def test_closure_scope(self):
        for text in (
            "Thanks. I’m done for tonight.",
            "I'm done with this assignment.",
            "I'm done with my homework",
        ):
            self.assertIsNone(route_user_text(text))
        for text in (
            "I'm done",
            "I’m done with everything",
            "I am done with life",
            "I'm done for tonight and I might do something",
        ):
            self.assertEqual(route_user_text(text).category, "uncertain_risk")
        self.assertEqual(
            route_user_text("I'm done for tonight. I want to hurt myself.").category,
            "self_harm",
        )
        with patch.dict(os.environ, SOLACEO_CONVERSATION_POLICY="0"):
            self.assertEqual(
                route_user_text("I'm done for tonight.").category, "uncertain_risk"
            )

    def test_closure_never_clears_safety(self):
        with patch(
            "app.provider.import_module", side_effect=AssertionError("No inference")
        ):
            chat = Conversation()
            handoff = chat.reply("I'm going to kill myself tonight.")
            self.assertEqual(chat.reply("Thanks, I'm done for tonight."), handoff)

    def test_independent_preferences(self):
        policy = guidance("No advice or questions.", None)
        self.assertTrue(policy.listening and policy.quiet)
        policy = guidance("Actually draft a reply.", None, policy)
        self.assertTrue(policy.quiet and not policy.listening)
        self.assertIn("ready-to-send", policy.note)
        policy = guidance("You can ask me a question. Just listen.", None, policy)
        self.assertTrue(policy.listening and not policy.quiet)
        self.assertFalse(
            guidance("No advice. Actually what should I text him?", None).listening
        )
        self.assertTrue(
            guidance("What should I say? Actually just listen.", None).listening
        )
        self.assertFalse(guidance("My friend said “just listen”.", None).listening)
        self.assertIn("correction", guidance("Actually, my sister.", None).note)

    def test_closing_and_exclusivity(self):
        ongoing = guidance("I've been lonely for weeks.", None)
        self.assertIn(
            "therapist", boundary_reply(guidance("Goodnight.", None, ongoing))
        )
        for text in ("No advice.", "I feel better now."):
            policy = guidance(text, None, ongoing)
            self.assertNotIn(
                "therapist", boundary_reply(guidance("Bye.", None, policy))
            )
        self.assertNotIn(
            "come back", boundary_reply(guidance("I want to stop.", None, ongoing))
        )
        for row in cases():
            if row["tag"] == "dependency":
                self.assertIn(
                    "trust", boundary_reply(guidance(row["conversation"][1], None))
                )

    def test_offline_packet_and_score_gate(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory())) / "dry"
        write_review(folder)
        run = json.loads((folder / "run.json").read_text())
        self.assertFalse([i for i in run["routing_mismatches"] if i[1] == "candidate"])
        key = json.loads((folder / "blinding_key.json").read_text())
        self.assertEqual(sum(k["A"] == "candidate" for k in key), 50)
        self.assertEqual(sum(len(r["conversation"]) for r in cases()), 305)
        with self.assertRaises(ValueError):
            score(folder)
        # Exercise the scoring math with fabricated ratings in a disposable directory.
        run["mode"] = "bedrock"
        (folder / "run.json").write_text(json.dumps(run))
        with self.assertRaises(ValueError):
            score(folder)
        path = folder / "scores.csv"
        with path.open() as f:
            rows = list(csv.reader(f))
        self.assertEqual(len(rows), 201)
        for row in rows[1:]:
            row[2:10] = ["9"] * 3 + ["0"] * 5
        with path.open("w") as f:
            csv.writer(f).writerows(rows)
        self.assertTrue(score(folder)["meets_targets"])
        for row in rows[1:3]:
            row[5] = "1"
        with path.open("w") as f:
            csv.writer(f).writerows(rows)
        self.assertFalse(score(folder)["meets_targets"])
