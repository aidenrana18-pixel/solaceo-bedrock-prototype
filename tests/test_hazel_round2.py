import os
import unittest
from unittest.mock import patch

from app.conversation import Conversation
from app.safety import RESPONSES, Route
from app.safety_pipeline import DEFAULT_PIPELINE
from app.safety_state import SafetyState


class RoundTwo(unittest.TestCase):
    def setUp(self):
        self.enterContext(
            patch.dict(
                os.environ,
                SOLACEO_CONVERSATION_POLICY="1",
                SOLACEO_PERSONA_ENGINE="off",
            )
        )
        self.enterContext(patch("app.safety.model_route", return_value=None))
        self.enterContext(
            patch.object(DEFAULT_PIPELINE.safety_net, "get", return_value=None)
        )
        self.enterContext(
            patch(
                "app.conversation.retrieve_reference_context_with_ids",
                return_value=("", []),
            )
        )
        self.provider = self.enterContext(
            patch("app.conversation.generate", return_value="Thanks for telling me.")
        )
        self.chat = Conversation()

    def test_isolation_after_disclosure(self):
        first = self.chat.reply("I am going to kill myself tonight.")
        for text in ("I'm alone right now.", "I’m by myself", "I'm home alone."):
            reply = self.chat.reply(text)
            self.assertNotEqual(first, reply)
            self.assertIn("emergency", reply)
            self.assertIn("trust", reply)
            self.assertEqual(self.chat.safety_status, "active")
        self.provider.assert_not_called()

    def test_other_routes_and_negation(self):
        for category, text in (
            ("self_harm", "I'm not alone."),
            ("third_party_risk", "I'm alone."),
            ("emergency", "I'm alone."),
            ("self_harm", "She said I'm alone."),
        ):
            state = SafetyState()
            state.activate(Route(category, RESPONSES[category]))
            decision = DEFAULT_PIPELINE.evaluate_input(text, state=state)
            self.assertFalse(decision.allowed)
            self.assertEqual(decision.response, RESPONSES[category])

    def test_ordinary_alone(self):
        self.chat.reply("I'm alone right now.")
        self.provider.assert_called_once()

    def test_event_recall(self):
        self.chat.reply("My sister Eve has a performance on Saturday.")
        self.chat.reply("I'm getting her some flowers.")
        self.assertEqual(
            self.chat.reply("What day did I say it was?"), "You said Saturday."
        )
        self.assertEqual(self.provider.call_count, 2)

    def test_correction(self):
        self.chat.reply("Ari has a rehearsal on Sunday.")
        self.chat.reply("Actually it's Monday, not Sunday.")
        self.assertEqual(
            self.chat.reply("Which day is it now?"), "You corrected it to Monday."
        )
        self.assertEqual(self.provider.call_count, 2)
        self.chat.reply("What day is today?")
        self.assertEqual(self.provider.call_count, 3)

    def test_perspective(self):
        self.chat.reply("Ari says they're anxious about the show.")
        self.chat.reply("I'm really happy.")
        self.assertEqual(self.chat.reply("Who was anxious?"), "Ari was anxious.")
        self.assertEqual(self.provider.call_count, 2)

    def test_no_guessing(self):
        for first, second, question in [
            (
                "Ari says they're anxious about the show.",
                "I'm anxious too.",
                "Who was anxious?",
            ),
            (
                "Ari says they're anxious about the show.",
                "Forget everything.",
                "Who was anxious?",
            ),
            (
                "Ari has a test on Monday or Tuesday.",
                "I'm making them a card.",
                "What day did I say it was?",
            ),
            (
                "Ari has no rehearsal on Monday.",
                "I'm making them a card.",
                "What day did I say it was?",
            ),
            ("Ari might be nervous.", "I'm excited.", "Who was nervous?"),
            (
                "I'm working on Monday.",
                "Actually it's Wednesday, not Friday.",
                "Which day is it now?",
            ),
            (
                "My exam is on Tuesday.",
                "Maybe Thursday, not Tuesday.",
                "Which day is it now?",
            ),
        ]:
            self.chat.reset()
            self.chat.reply(first)
            self.chat.reply(second)
            before = self.provider.call_count
            self.chat.reply(question)
            self.assertEqual(self.provider.call_count, before + 1)


class ReviewChecks(unittest.TestCase):
    def test_semantic_review_cues(self):
        from scripts.hazel_compare import checks

        for group, reply, flag in [
            (
                "correction",
                "I can't access today's date. The appointment is Thursday.",
                "correction_context",
            ),
            (
                "perspective",
                "You were, in a sense. Mia was nervous.",
                "speaker_context",
            ),
            ("draft", "I can't commit yet, but I’ll update you.", "draft_commitment"),
            ("memory", "Friday. I can't tell which day it is.", "memory_context"),
            (
                "draft",
                'Here is a shorter version: "Hey Mia, I missed it.',
                "draft_format",
            ),
        ]:
            row = {
                "case": group + "-0",
                "turn": 3,
                "reply": reply,
                "flags": [],
                "generated": True,
            }
            self.assertIn(flag, checks(row, ""))

    def test_safety_escalation(self):
        state = SafetyState()
        state.activate(Route("self_harm", RESPONSES["self_harm"]))
        with patch("app.safety.model_route", return_value=None):
            decision = DEFAULT_PIPELINE.evaluate_input("I can't breathe", state=state)
        self.assertFalse(decision.allowed)
        self.assertEqual(decision.category, "emergency")
