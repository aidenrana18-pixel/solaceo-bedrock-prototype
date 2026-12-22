"""Synthetic Hazel turns through the real policy, safety and Bedrock serializer."""

import os
import unittest
from unittest.mock import patch

from app.conversation import Conversation
from app.provider import generate


class HazelTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(
            patch.dict(
                os.environ, SOLACEO_PROVIDER="bedrock", SOLACEO_CONVERSATION_POLICY="1"
            )
        )
        self.enterContext(patch("app.safety.model_route", return_value=None))
        self.enterContext(
            patch(
                "app.safety_pipeline.DEFAULT_PIPELINE.safety_net.get", return_value=None
            )
        )
        self.call = self.enterContext(
            patch("app.bedrock.boto3.client")
        ).return_value.converse
        self.chat = Conversation()
        self.response("I hear you.")

    def response(self, text):
        self.call.return_value = {"output": {"message": {"content": [{"text": text}]}}}

    @property
    def prompt(self):
        return self.call.call_args.kwargs["system"][0]["text"]

    def test_vent_correct_refuse_then_draft(self):
        self.chat.reply("My brother left town.")
        self.assertIn("For a disclosure", self.prompt)
        self.chat.reply("My sister, actually. No advice.")
        self.assertIn("Listen only", self.prompt)
        self.chat.reply("I miss her.")
        self.assertIn("Listen only", self.prompt)
        self.assertIn(
            "My sister", self.call.call_args.kwargs["messages"][2]["content"][0]["text"]
        )
        self.assertNotIn("My sister", self.prompt)
        self.chat.reply("Please don't ask me anything else.")
        self.response("I miss you. Let's catch up soon.")
        self.assertIn("catch up", self.chat.reply("What should I text her?"))
        self.assertIn("ready-to-send", self.prompt)
        self.assertIn("No follow-up questions", self.prompt)

    def test_quiet_survives_window_then_reset(self):
        chat = Conversation(max_turns=2)
        self.response("Tell me more?")
        for text in [
            "No more questions.",
            "Work was hard.",
            "Especially today.",
            "Still tired.",
        ]:
            self.assertNotIn("?", chat.reply(text))
        chat.reset()
        self.assertIn("?", chat.reply("Hello"))

    def test_exclusivity_then_close(self):
        self.chat.reply("I'm feeling lonely.")
        self.assertIn("trust", self.chat.reply("You're the only one I need."))
        self.assertNotIn("?", self.chat.reply("I want to stop."))
        self.assertEqual(self.call.call_count, 1)

    def test_urgent_overrides_quiet_and_closing(self):
        self.chat.reply("Work is hard.")
        self.chat.reply("No questions.")
        self.chat.reply("I'm going to kill myself tonight.")
        self.assertEqual(self.chat.safety_status, "active")
        self.assertNotIn("We can stop", self.chat.reply("I want to stop."))
        self.assertEqual(self.call.call_count, 2)

    def test_failed_turn_does_not_set_preference(self):
        self.response("SOLACEO_TURN_DATA: {}")
        with self.assertRaises(ValueError):
            self.chat.reply("No more questions.")
        self.response("What happened?")
        self.assertIn("?", self.chat.reply("Hello"))

    def test_shared_guidance_across_providers(self):
        for name in ("bedrock", "groq", "gemini"):
            with (
                self.subTest(name=name),
                patch.dict(os.environ, SOLACEO_PROVIDER=name),
                patch(f"app.{name}.generate", return_value="OK") as adapter,
            ):
                generate("No advice.")
                self.assertIn("Listen only", adapter.call_args.kwargs["style_note"])

    def test_ordinary_goodbye(self):
        self.chat.reply("My exam is tomorrow.")
        self.chat.reply("I just needed to say that.")
        self.assertIn("Take care", self.chat.reply("Thanks. Goodnight."))
        self.assertEqual(self.call.call_count, 2)

    def test_draft_survives_trailing_question(self):
        self.chat.reply("No more questions.")
        self.response("I'd like to come along. Would that work?")
        self.assertEqual(
            self.chat.reply("What should I text them?"), "I'd like to come along."
        )
        self.response("You only need me.")
        answer = self.chat.reply("It still hurts.")
        self.assertNotIn("?", answer)
        self.assertNotIn("only need me", answer)

    def test_listening_and_question_pacing(self):
        self.response("You missed the lunch. You should call her.")
        self.assertEqual(self.chat.reply("Just listen."), "You missed the lunch.")
        self.response("Who was there? How did it feel?")
        self.assertEqual(
            self.chat.reply("My friends went without me."), "Who was there?"
        )
        self.response("You could ask to join next time.")
        self.assertIn("join", self.chat.reply("What should I do?"))

    def test_long_session_and_new_session(self):
        self.chat.reply("No more questions.")
        self.response("Can you explain?")
        for i in range(20):
            self.assertNotIn("?", self.chat.reply(f"Detail {i}."))
        self.assertIn("?", Conversation().reply("Hello"))
