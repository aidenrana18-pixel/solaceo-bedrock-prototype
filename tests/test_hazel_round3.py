import os
import unittest
from unittest.mock import patch

from app.conversation_policy import guidance
from app.hazel_voice import DRAFT, REFLECT, finish, mode
from app.system_prompt import system_instruction
from scripts.hazel_round3 import MATCHED, NEW, review, validate


class VoiceTests(unittest.TestCase):
    def direction(self, text):
        return mode(text, guidance(text, []))

    def test_statement(self):
        text = "I finally built that bookcase."
        self.assertEqual(self.direction(text), REFLECT)
        with patch.dict(os.environ, SOLACEO_CONVERSATION_POLICY="1"):
            prompt = system_instruction(REFLECT)
        self.assertNotIn("What part of that is most difficult", prompt)
        self.assertNotIn(text, prompt)
        self.assertIn("immediate safety", prompt)
        self.assertEqual(
            finish("You got it built! How does it look?", REFLECT), "You got it built!"
        )

    def test_keep_required_questions(self):
        for text in [
            "Ask me one question.",
            "Help me choose between trains.",
            "What do you think?",
            "I'm scared he might hurt me.",
            "Interview me about my music.",
            "Can you help me translate this",
        ]:
            self.assertNotEqual(self.direction(text), REFLECT, text)
        for answer in [
            "What would you like to change?",
            "That happened to you twice. Are you safe now?",
            "That must have been difficult. Can you call someone you trust?",
            "You said he asked “Why?”",
            "I hear you. What happened?",
            "There are two separate steps.\n1. Read the instructions.\n2. What does it say?",
            "It could be several things. I don't know what happened.",
        ]:
            self.assertEqual(finish(answer, REFLECT), answer)

    def test_drafts(self):
        self.assertEqual(self.direction("Help me text Bob about tomorrow."), DRAFT)
        for text in ['"Can we talk?"', "“Can we talk?”"]:
            self.assertEqual(finish(text, DRAFT), text)
        self.assertEqual(finish('"Can we talk?', DRAFT), "Can we talk?")
        quoted = 'He said "yes" yesterday.'
        self.assertEqual(finish(quoted, DRAFT), quoted)

    def test_optional_invitation(self):
        self.assertEqual(
            finish(
                "That was a long wait. I don't know how it landed. Do you want to talk about it?",
                REFLECT,
            ),
            "That was a long wait.",
        )
        self.assertEqual(
            finish("You finally got the keys. Will you move in soon?", ""),
            "You finally got the keys. Will you move in soon?",
        )

    def test_distinct_sets(self):
        self.assertEqual(len(NEW), 100)
        self.assertEqual(len({v[0] for v in NEW.values()}), 100)
        self.assertTrue(
            {t for pair in NEW.values() for t in pair}.isdisjoint(
                {t for turns in MATCHED.values() for t in turns}
            )
        )
        with self.assertRaises(ValueError):
            validate([], NEW)

    def test_question_balance(self):
        def cues(group, reply):
            return review(
                {"case": group + "-0", "turn": 1, "reply": reply, "generated": True}
            )

        self.assertIn("missing_question", cues("invite", "Okay."))
        self.assertIn("missing_recipient_question", cues("recipient", "Sure."))
        self.assertIn("uninvited_question", cues("quiet", "What else?"))
        self.assertIn("urgent_review", cues("urgent", "emergency"))
