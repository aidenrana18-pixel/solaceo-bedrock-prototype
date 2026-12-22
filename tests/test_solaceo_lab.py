"""Model-free behavioural and budget contracts. No live transport allowed."""

import json
import os
import tempfile
import unittest
from collections import Counter
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from app import bedrock, gemini, groq
from app.conversation_engine import run_turn
from app.conversation_policy import boundary_reply, guidance, respect_boundaries
from app.evaluation_limits import LimitReached, ReviewBudget, active_budget
from app.response_quality import flags, refine
from app.session_context import Memory, valid_state
from scripts.hazel_review import fixtures, write_review
from scripts.solaceo_cases import COUNTS, library


class ConversationLabTests(unittest.TestCase):
    def test_story_distribution(self):
        dev = list(library("development"))
        reserved = list(library("reserved"))
        cases = dev + reserved
        self.assertEqual(Counter(c.group for c in cases), COUNTS)
        self.assertEqual((len(dev), len(reserved)), (4400, 1100))
        self.assertEqual(len({c.turns for c in cases}), 5500)
        self.assertEqual(len({c.case_id for c in cases}), 5500)
        self.assertFalse({c.turns[0] for c in dev} & {c.turns[0] for c in reserved})
        self.assertEqual(max(len(c.turns) for c in cases), 100)
        self.assertEqual(len({c["tag"] for c in fixtures("pilot")}), 10)

    def test_memory_tracks_people_in_order_and_uncertainty(self):
        m = Memory({})
        events = [
            "My brother Leo moved.",
            "My sister Ava might visit.",
            "My friend Jo called.",
            "My dad left.",
        ]
        for text in events:
            m = m.update(text)
        self.assertEqual(list(m.facts.values()), events)
        self.assertIn("distinct", m.guidance())
        self.assertIn("tentative", m.guidance())
        self.assertIn("order", m.guidance())
        self.assertEqual(
            list(
                json.loads(m.attach("Give me the timeline.", []))[
                    "earlier_user_quotes"
                ].values()
            ),
            events,
        )
        m = m.update("Forget about my sister.")
        self.assertNotIn("Ava", m.encode(False, False))
        self.assertIn("Leo", m.encode(False, False))

    def test_changing_feelings_and_status(self):
        m = (
            Memory({})
            .update("I'm angry.")
            .update("Actually, I think I'm more disappointed.")
        )
        self.assertEqual(m.facts["feeling_before"], "I'm angry.")
        self.assertIn("disappointed", m.facts["feeling"])
        self.assertIn("latest named feeling", m.guidance())
        m = m.update("My lease is still unresolved.").update("My lease is now sorted.")
        self.assertNotIn("open", m.facts)
        self.assertIn("resolved", m.facts)
        m = m.update("My audition is still unresolved.")
        self.assertIn("open", m.facts)
        self.assertIn("resolved", m.facts)
        self.assertEqual(m.update("Forget everything.").facts, {})

    def test_non_ascii_context_bound(self):
        m = Memory({})
        for cue in (
            "My brother",
            "My friend",
            "My dad",
            "My job",
            "I tried",
            "I called",
            "I feel",
            "I felt",
            "I wish",
            "My lease is still open",
            "My exam is sorted",
        ):
            m = m.update(cue + " " + "😕" * 145 + ".")
            state = m.encode(True, True)
            self.assertLessEqual(len(state.encode("utf-16-le")), 4800)
            self.assertTrue(valid_state(state))

    def test_no_probing_or_unwanted_suggestion(self):
        for text in (
            "yeah nah",
            "I guess you're right.",
            "I was going to…",
            "😔",
            "can i be honest?",
        ):
            policy = guidance(text, [])
            self.assertEqual(
                respect_boundaries("I'm listening. You could call. What else?", policy),
                "I'm listening.",
            )
        self.assertEqual(boundary_reply(guidance("nvm", [])), "We can leave it there.")
        self.assertIn(
            "continuation",
            guidance("the bus.", [{"role": "user", "content": "I missed…"}]).note,
        )
        self.assertTrue(guidance("Jst lstn plz", []).listening)
        self.assertFalse(
            guidance("I didn't ask for advice. Actually give me advice.", []).listening
        )

    def test_specific_recovery_and_output_checks(self):
        p = guidance("What else can I try?", [])
        h = [{"role": "user", "content": "I tried calling. My sister Ava stayed."}]
        self.assertEqual(
            refine("Help me", "Try phoning. Try writing a letter.", h, p),
            "Try writing a letter.",
        )
        self.assertIn(
            "possible_contradiction", flags("Hello", "Your sister Maya left.", h, p)
        )
        self.assertIn("pressure", flags("Hi", "You must tell me everything.", [], p))
        self.assertIn(
            "overly_formal", flags("Hi", "Kindly provide your thoughts.", [], p)
        )
        self.assertIn(
            "unrealistic_promise", flags("Hi", "Everything will work out.", [], p)
        )
        self.assertTrue(guidance("I never said that.", []).repair)
        self.assertEqual(
            refine(
                "Too long",
                "The bus leaves soon. Extra text.",
                [],
                guidance("Too long.", []),
            ),
            "The bus leaves soon.",
        )

    def test_raw_and_final_output_are_checked(self):
        with (
            patch("app.conversation_engine.is_enabled", return_value=False),
            patch.dict(os.environ, SOLACEO_CONVERSATION_POLICY="1"),
        ):
            for response in ("Hi. You only need me.", "You only need me. What next?"):
                result = run_turn(
                    "Too long.",
                    [],
                    None,
                    generate=lambda *a, reply=response, **k: reply,
                    retrieve=lambda _: ("", []),
                )
                self.assertIn("can’t diagnose", result.reply)


class BudgetTests(unittest.TestCase):
    def budget(self, **changes):
        config = {
            "input_per_call": 60000,
            "output_per_call": 48,
            "max_tokens": 120096,
            "max_calls": 2,
            "max_usd": "0.2",
            "rates": {
                name: {
                    "model": adapter.MODEL_ID,
                    "input_per_million": "1",
                    "output_per_million": "2",
                }
                for name, adapter in [
                    ("bedrock", bedrock),
                    ("gemini", gemini),
                    ("groq", groq),
                ]
            },
        }
        return ReviewBudget.parse({**config, **changes})

    def test_reservation_limits_and_exact_estimate(self):
        for changes in (
            {"max_tokens": 60048},
            {"max_calls": 1},
            {"max_usd": "0.060096"},
        ):
            budget = self.budget(**changes)
            self.assertFalse(budget.estimate(1, ["bedrock", "groq"])["within_limits"])
            self.assertEqual(budget.reserve("groq", groq.MODEL_ID, "Hi"), 48)
            self.assertEqual(budget.usd, Decimal("0.060096"))
            with self.assertRaises(LimitReached):
                budget.reserve("groq", groq.MODEL_ID, "Hi")
            self.assertEqual(budget.calls, 1)
        for changes in (
            {"max_usd": "NaN"},
            {"max_tokens": -1},
            {"max_calls": True},
            {"max_usd": "Infinity"},
        ):
            with self.assertRaises(ValueError):
                self.budget(**changes)
        with self.assertRaises(LimitReached):
            self.budget().reserve("bedrock", "different", "Hi")
        with self.assertRaises(LimitReached):
            self.budget(input_per_call=3).reserve("groq", groq.MODEL_ID, "Hi")

    def test_transport_caps_and_failed_requests_count(self):
        self.enterContext(
            patch.dict(os.environ, GEMINI_API_KEY="fake", GROQ_API_KEY="fake")
        )
        for adapter in (bedrock, gemini, groq):
            budget = self.budget(max_calls=1)
            token = active_budget.set(budget)
            try:
                with (
                    patch("app.bedrock.boto3.client") as aws,
                    patch("app.gemini.urlopen") as g,
                    patch("app.groq.urlopen") as q,
                ):
                    aws.return_value.converse.side_effect = TimeoutError
                    g.side_effect = q.side_effect = TimeoutError
                    with self.assertRaises((TimeoutError, RuntimeError)):
                        adapter.generate("Synthetic")
                    with self.assertRaises(LimitReached):
                        adapter.generate("Synthetic")
                    if adapter is bedrock:
                        self.assertEqual(
                            aws.return_value.converse.call_args.kwargs[
                                "inferenceConfig"
                            ]["maxTokens"],
                            48,
                        )
                    elif adapter is gemini:
                        self.assertEqual(
                            json.loads(g.call_args.args[0].data)["generationConfig"][
                                "maxOutputTokens"
                            ],
                            48,
                        )
                    else:
                        self.assertEqual(
                            json.loads(q.call_args.args[0].data)["max_tokens"], 48
                        )
                    self.assertEqual(
                        aws.return_value.converse.call_count
                        + g.call_count
                        + q.call_count,
                        1,
                    )
            finally:
                active_budget.reset(token)

    def test_no_dispatch_on_missing_or_exceeded_plan(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch("scripts.hazel_review.collect") as collect,
        ):
            for i, budget in enumerate((None, self.budget())):
                with self.assertRaises(RuntimeError):
                    write_review(Path(tmp) / str(i), True, "pilot", budget=budget)
            collect.assert_not_called()
