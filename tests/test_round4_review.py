import unittest

from app.conversation_policy import guidance
from app.hazel_voice import DRAFT, THOUGHT, finish, mode
from scripts.hazel_round4 import turn_cues
from scripts.round4_cases import library


class Round4Review(unittest.TestCase):
    def test_draft_edit(self):
        history = [{"role": "user", "content": "Help me text Ren about the concert."}]
        request = "I can't promise a new date."
        self.assertEqual(mode(request, guidance(request, history), history), DRAFT)
        body = "Hi Ren, can I get back to you?"
        wrapped = f"Here’s a version without a date:\n\n“{body}”\n\nIf you want, I can change the greeting."
        self.assertEqual(finish(wrapped, DRAFT), body)
        self.assertEqual(
            turn_cues(library()["facts-0"], 2, wrapped), ["draft_commentary"]
        )

    def test_keep_choices_and_safety(self):
        for answer in [
            'Here is a message:\n\n"Hi there."\n\nOr try this instead.',
            'Here is a draft:\n\n"Hi there."\n\nIf you want to talk through your safety plan, call someone you trust.',
            'Here is a draft:\n\n"One" or "Two"',
        ]:
            self.assertEqual(finish(answer, DRAFT), answer)

    def test_request_overrides_listening(self):
        history = [{"role": "user", "content": "Just listen for now."}]
        request = "No questions, just one brief thought."
        self.assertEqual(mode(request, guidance(request, history), history), THOUGHT)
        self.assertIn(
            "missed_request",
            turn_cues(library()["voice-2"], 3, "Go ahead, I'm listening."),
        )
        self.assertNotEqual(
            mode(
                "I have a brief thought.",
                guidance("I have a brief thought.", history),
                history,
            ),
            THOUGHT,
        )
