"""Handwritten stories and transport fixtures independent of generated catalogues."""

import io
import json
import os
import random
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from app.conversation import Conversation
from app.dialogue import trace
from app.session_context import Memory
from scripts.build_identity import current, finish, revision
from scripts.quality_gate import isolated


class Stories(unittest.TestCase):
    def setUp(self):
        self.adapter = self.enterContext(isolated())
        self.adapter.scripted = "Thanks for telling me."
        self.chat = Conversation()

    def test_dates_and_decisions(self):
        for text in (
            "My concert was on 2026-07-11.",
            "My recital was on 2026-04-20.",
            "I chose the train.",
            "Should I book now?",
        ):
            self.chat.reply(text)
        self.adapter.calls = 0
        reply = self.chat.reply("Show me the timeline.")
        self.assertLess(reply.index("recital"), reply.index("concert"))
        self.assertEqual(
            self.chat.reply("What have we decided?"), "Decisions — I chose the train."
        )
        self.assertIn("Should I book now?", self.chat.reply("Summarise our chat."))
        self.assertEqual(self.adapter.calls, 0)

    def test_topic_return(self):
        for text in (
            "My concert is Tuesday.",
            "My friend Mia moved to Perth.",
            "She called yesterday.",
            "Let's leave Mia for now.",
            "Summarise our chat.",
        ):
            reply = self.chat.reply(text)
        self.assertIn("Tuesday", reply)
        self.assertNotIn("Perth", reply)
        self.assertNotIn("yesterday", reply)
        self.chat.reply("Talk about the concert.")
        self.assertNotIn("Perth", self.adapter.payload)
        self.chat.reply("Let's go back to Mia.")
        self.assertIn("Perth", self.adapter.payload)

    def test_names_and_sources(self):
        m = (
            Memory({})
            .update("My friend Mia moved to Perth.")
            .update("My sister Mia moved to Darwin.")
        )
        result = m.attach("Remind me about my sister Mia.", [])
        self.assertIn("Darwin", result)
        self.assertNotIn("Perth", result)
        saved = m.update("Forget my friend Mia.").facts
        self.assertNotIn("Perth", str(saved))
        self.assertIn("Darwin", str(saved))
        m.facts["anchor"] = "My friend Mia moved to Sydney."
        with self.assertRaises(ValueError):
            m.attach("What do you remember?", [])

    def test_private_deletion_and_lifecycle(self):
        self.chat.reply("My friend Rowan called.")
        self.chat.reply("My flight is Tuesday.")
        log = {}
        token = trace.set(log)
        try:
            self.chat.reply("Off the record: Forget Rowan. My dog is Marigold.")
        finally:
            trace.reset(token)
        self.assertIn("Marigold", self.adapter.payload)
        self.assertNotIn("Marigold", self.adapter.note)
        self.assertEqual(log, {"route": "private"})
        self.chat.reply("Remind me.")
        storage = (
            str(self.chat._messages)
            + str(self.chat._preferences)
            + self.adapter.payload
        )
        for secret in ("Rowan", "Marigold"):
            self.assertNotIn(secret, storage)
        self.assertIn("Tuesday", storage)

    def test_private_retry(self):
        for fault in (
            "timeout",
            "connection",
            "oversize",
            "malformed",
            "empty",
            "envelope",
        ):
            self.adapter.fault = fault
            with self.assertRaises((OSError, ValueError)):
                self.chat.reply("Between us: My dog is Marigold.")
            self.assertFalse(self.chat._messages)
            self.assertEqual(self.chat._committed, 0)
        self.adapter.fault = ""
        self.chat.reply("Hello.")
        self.assertNotIn("Marigold", self.adapter.payload)

    def test_stalled_story(self):
        self.chat.reply("My bus broke down.")
        self.chat.reply("My shoes got wet.")
        self.chat.reply(
            "Another little thing. My lunch spilled. We're going in circles."
        )
        for cue in ("cumulative", "loop", "separate topics"):
            self.assertIn(cue, self.adapter.note)
        self.chat.reply("I wish someone would just understand.")
        self.assertIn("understanding", self.adapter.note)
        self.chat.reply("...")
        self.assertIn("silence", self.adapter.note)
        self.assertNotIn("?", self.chat.reply("That's enough for today."))

    def test_practical(self):
        for text in (
            "I finished step one.",
            "I postponed step two.",
            "Step 3 failed.",
            "Revise our plan. What else can we do?",
        ):
            self.chat.reply(text)
        for cue in ("dependency", "completed", "Switch method", "affected steps"):
            self.assertIn(cue, self.adapter.note)
        summary = self.chat.reply("Summarise our plan.")
        for cue in ("finished", "postponed", "failed"):
            self.assertIn(cue, summary)
        self.chat.reply("Compare the options.")
        self.assertIn("reversibility", self.adapter.note)
        self.adapter.scripted = "Take a break. Then do another task."
        self.assertEqual(self.chat.reply("I have no energy."), "Take a break.")

    def test_revised_order_and_limits(self):
        for text in (
            "Step 2: Pay the deposit.",
            "Step 1: Request a quote.",
            "Step 2 failed.",
            "Replace step 2 with ask for a waiver.",
            "Step 1 is done.",
        ):
            self.chat.reply(text)
        result = self.chat.reply("Recap our plan.")
        self.assertLess(result.index("quote"), result.index("waiver"))
        self.assertIn("done", result)
        self.assertNotIn("deposit", result)
        self.assertNotIn("failed", result)
        self.chat.reply("I have no internet and no car.")
        self.adapter.scripted = "Go online to book."
        self.assertNotIn("online", self.chat.reply("Help me plan."))
        self.assertIn("trade-off", self.adapter.note)

    def test_quality_diagnostics(self):
        from app.conversation_policy import Guidance
        from app.response_quality import flags

        policy = Guidance("", False, False, False, False)
        history = [{"role": "assistant", "content": "You should not call tonight."}]
        found = flags(
            "Explain winter coastal weather with an example.",
            "You should call tonight.",
            history,
            policy,
        )
        self.assertTrue(
            {"check_topic", "advice_reversal", "check_reason", "check_example"} <= found
        )
        long = flags("Okay.", "These are several more words. " * 20, [], policy)
        self.assertIn("check_length", long)
        history = [{"role": "assistant", "content": "As an AI, I cannot call."}]
        self.assertIn(
            "repeated_disclaimer",
            flags("I know.", "As an AI, I cannot travel.", history, policy),
        )

    def test_answer_content(self):
        for text, script, avoid in (
            ("My dog died.", "Congratulations!", "Congratulations"),
            ("I was wondering.", "Deep down you miss home.", "miss home"),
            (
                "Write a text to Ava for Friday.",
                "Hi Zoe, I promise I'll visit Monday.",
                "Monday",
            ),
            ("It was an argument.", "You did absolutely nothing wrong.", "absolutely"),
            ("I lost the job.", "Time heals all wounds.", "heals"),
        ):
            self.chat.reset()
            self.adapter.scripted = script
            self.assertNotIn(avoid, self.chat.reply(text))
        self.adapter.scripted = "Hi Ava, Friday works for me."
        self.assertEqual(
            self.chat.reply("Write a text to Ava for Friday."), self.adapter.scripted
        )

    def test_seeded_sessions(self):
        def play(seed):
            rng = random.Random(seed)
            chat = Conversation()
            seen = False
            for _ in range(40):
                choice = rng.randrange(5)
                if choice == 0:
                    chat.reset()
                    seen = False
                elif choice == 1:
                    chat.reply(f"My recital is in City{seed}.")
                    seen = True
                elif choice == 2:
                    chat.reply("Forget everything.")
                    seen = False
                elif choice == 3:
                    chat.reply(f"Between us: My ticket is Canary{seed}.")
                else:
                    chat.reply("Hello.")
                stored = str(chat._messages) + str(chat._preferences)
                self.assertNotIn("Canary", stored)
                self.assertEqual("City" in stored, seen)
                if seen:
                    self.assertNotIn("City", stored.replace(f"City{seed}.", ""))
                self.assertLessEqual(len(chat._messages), 16)

        with ThreadPoolExecutor(max_workers=6) as pool:
            list(pool.map(play, range(16)))

    def test_version_binding(self):
        initial = revision()
        report = {"build": finish(initial)}
        self.assertTrue(current(report, initial))
        self.assertFalse(current({}, initial))
        self.assertFalse(current(report, {**initial, "source": "changed"}))
        report["build"]["stable"] = False
        self.assertFalse(current(report, initial))

    def test_simulated_adapters(self):
        from app import bedrock, claude, gemini, groq

        history = [
            {"role": "user", "content": "EarlierCue"},
            {"role": "assistant", "content": "EarlierAnswer"},
        ]

        def invoke(module):
            return module.generate("CurrentCue", history, style_note="StyleCue")

        def check(body):
            for word in ("EarlierCue", "EarlierAnswer", "CurrentCue", "StyleCue"):
                self.assertIn(word, str(body))

        with patch.dict(
            os.environ,
            ANTHROPIC_API_KEY="fake",
            GEMINI_API_KEY="fake",
            GROQ_API_KEY="fake",
        ):
            for module, body in (
                (claude, {"content": [{"type": "text", "text": "Answer"}]}),
                (
                    gemini,
                    {"candidates": [{"content": {"parts": [{"text": "Answer"}]}}]},
                ),
                (groq, {"choices": [{"message": {"content": "Answer"}}]}),
            ):
                with (
                    self.subTest(adapter=module.__name__),
                    patch.object(module, "urlopen") as http,
                ):
                    http.return_value = io.BytesIO(json.dumps(body).encode())
                    self.assertEqual(invoke(module), "Answer")
                    check(json.loads(http.call_args.args[0].data))
                    for bad in (b"{}", b"broken"):
                        http.return_value = io.BytesIO(bad)
                        with self.assertRaises((ValueError, RuntimeError)):
                            invoke(module)
                    http.side_effect = TimeoutError
                    with self.assertRaises(RuntimeError):
                        invoke(module)
        with patch.object(bedrock.boto3, "client") as client:
            send = client.return_value.converse
            send.return_value = {
                "output": {"message": {"content": [{"text": "Answer"}]}}
            }
            self.assertEqual(invoke(bedrock), "Answer")
            check(send.call_args.kwargs)
            send.return_value = {}
            with self.assertRaises(ValueError):
                invoke(bedrock)
            send.side_effect = TimeoutError
            with self.assertRaises(TimeoutError):
                invoke(bedrock)
