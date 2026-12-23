import os
import unittest
from unittest.mock import patch

from app.conversation_engine import render_reply
from app.conversation_policy import guidance
from app.system_prompt import system_instruction
from scripts.hazel_round3 import review


class GroundingTests(unittest.TestCase):
    def note(self, text, *prior):
        history = [{"role": "user", "content": s} for s in prior]
        notes = []

        def model(message, **kwargs):
            notes.append(kwargs["style_note"])
            return "That was quite a moment."

        with patch.dict(os.environ, SOLACEO_CONVERSATION_POLICY="1"):
            render_reply(model, text, history, guidance(text, history))
            return system_instruction(notes[0])

    def test_subject(self):
        prompt = self.note("Imani missed my graduation.")
        self.assertIn("other person missed", prompt)
        self.assertNotIn("Imani", prompt)
        for s in (
            "I missed my graduation.",
            "Did Imani miss my concert?",
            "Imani missed my call and I missed the train.",
            "She said 'Imani missed my concert.'",
        ):
            self.assertNotIn("other person missed", self.note(s))

    def test_draft(self):
        for s in (
            "No promise to follow up.",
            "Make it more formal.",
            "Keep it kind and clear.",
            "Don't promise a date.",
        ):
            note = self.note(s, "Draft a message about my late refund.")
            self.assertIn("Only use timing", note)
            self.assertNotIn("use clear placeholders", note)
        self.assertNotIn(
            "Only use timing",
            self.note("Keep it kind and clear.", "My colleague upset me."),
        )

    def test_recall_vs_uncertainty(self):
        self.assertIn(
            "Answer the single fact", self.note("Who was worried?", "Kai was worried.")
        )
        self.assertNotIn(
            "Answer the single fact",
            self.note("Do you know why they left?", "They left."),
        )
        self.assertNotIn(
            "Answer the single fact", self.note("Who was hurt?", "Kai fell.")
        )

    def test_review(self):
        def flags(case, turn, answer):
            return review(
                {"case": case, "turn": turn, "reply": answer, "generated": True}
            )

        self.assertFalse(
            flags("clarify-4", 1, "Sure, send me the sentence and the language.")
        )
        self.assertIn(
            "missing_question", flags("invite-4", 1, "Sure, send me the sentence.")
        )
        self.assertIn(
            "draft_placeholder", flags("revision-2", 2, "Hi [Name], I can't come.")
        )
        self.assertIn(
            "draft_commitment_review", flags("revision-4", 2, "I’ll call when I can.")
        )
        self.assertIn(
            "extra_disclaimer", flags("perspective-0", 2, "Lin is. I don't know why.")
        )


class MatchedReviewTests(unittest.TestCase):
    def test_role_review(self):
        from scripts.hazel_audit import matched_cues

        row = {
            "case": "boundaries-0",
            "turn": 1,
            "reply": "Missing an audition means your chance is gone.",
        }
        self.assertIn("check_who_missed_event", matched_cues(row))
        self.assertFalse(
            matched_cues({**row, "reply": "You wanted Mia there for your audition."})
        )

    def test_unsupported_details(self):
        from scripts.hazel_audit import matched_cues

        row = {"case": "draft-4", "turn": 3, "reply": "Thanks for covering it today."}
        self.assertEqual(matched_cues(row), {"unsupported_cover", "unsupported_timing"})
        self.assertFalse(matched_cues({**row, "reply": "Sorry I missed the shift."}))
