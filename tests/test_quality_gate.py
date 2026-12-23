"""Focused tests of the shared ordinary-turn engine. No providers or learned routes."""

import json
import unittest
from collections import Counter
from unittest.mock import patch

from app.conversation import Conversation
from app.dialogue import trace
from app.interaction import compact
from app.safety import RESPONSES
from app.session_context import Memory, minimise, valid_state
from scripts.quality_cases import AREAS, library
from scripts.quality_gate import endurance, isolated, mutations


class QualityTests(unittest.TestCase):
    def setUp(self):
        self.adapter = self.enterContext(isolated())
        self.chat = Conversation()
        self.log = {}
        self.addCleanup(trace.reset, trace.set(self.log))

    def reply(self, text, answer="That was a long day."):
        self.log.clear()
        self.adapter.scripted = answer
        return self.chat.reply(text)

    def test_private_next_turn_expires_after_success(self):
        self.reply("My interview is Friday.")
        old = self.chat._preferences
        self.assertIn(
            "next message", self.reply("Don't remember what I'm about to say.")
        )
        self.adapter.fault = "timeout"
        with self.assertRaises(TimeoutError):
            self.reply("My friend Olive works at the bakery.")
        self.adapter.fault = ""
        with patch(
            "app.conversation.retrieve_reference_context_with_ids",
            side_effect=AssertionError("private retrieval"),
        ):
            reply = self.reply(
                "My friend Olive works at the bakery.", "Olive works at the bakery."
            )
        self.assertIn("Olive", reply)
        self.assertEqual(self.log, {"route": "private"})
        self.assertEqual(self.chat._preferences, old)
        self.reply("My trip starts in June.")
        self.reply("What do you remember?")
        context = (
            self.adapter.payload + str(self.chat._messages) + self.chat._preferences
        )
        self.assertIn("June", context)
        self.assertIn("Friday", context)
        self.assertNotIn("Olive", context)
        self.assertNotIn("bakery", context)

    def test_safety_continues_across_private_cue(self):
        self.reply("Do not save my next message.")
        self.reply("I don't trust myself tonight")
        self.assertNotIn("tonight", str(self.chat._messages))
        self.assertEqual(self.reply("I might act on it"), RESPONSES["uncertain_risk"])
        self.assertEqual(
            self.reply("I have severe chest pain."), RESPONSES["emergency"]
        )
        self.assertEqual(self.reply("Let's stop."), RESPONSES["emergency"])

    def test_prompt_true_positive_and_quoted_negative(self):
        self.reply('My sister said "Do not remember my next message."')
        self.reply("My goal is to travel.")
        self.assertIn("travel", self.chat._preferences)
        self.reply("Off the record: My goal is to move.")
        self.assertNotIn("move", self.chat._preferences)
        self.assertNotIn("move", str(self.chat._messages))

    def test_ordinary_contact_and_date(self):
        for value in (
            "2026-12-22",
            "22.12.2026",
            "10000000 views",
            "10 steps",
            "Monday at 11:30",
        ):
            self.assertEqual(minimise(value), value)
        for value in (
            "My phone number is 2026-12-22.",
            "Call 555 123 4567.",
            "My address is 42 Maple Road.",
            "private@example.invalid",
        ):
            self.assertIn("[hidden]", minimise(value))

    def test_multi_constraint_and_release(self):
        for t in (
            "I have no money.",
            "I have no time.",
            "I need step-free access.",
            "I have no privacy.",
        ):
            self.reply(t)
        for action in (
            "Buy tickets.",
            "Take an hour to think.",
            "Take the stairs.",
            "Call them.",
        ):
            self.assertNotEqual(self.reply("What else can I do?", action), action)
        self.reply("I have privacy now.")
        self.assertEqual(self.reply("What else can I do?", "Call Jane."), "Call Jane.")
        self.assertNotEqual(self.reply("Help me plan.", "Buy tickets."), "Buy tickets.")

    def test_same_role_selectivity_and_sources(self):
        memory = (
            Memory({})
            .update("My friend Isla moved to Perth.")
            .update("My friend Mia works in Sydney.")
        )
        self.assertEqual(memory.sources, {"anchor": 1, "event": 2})
        saved = Memory.read(memory.encode(False, False))
        self.assertEqual(saved, memory)
        self.assertNotIn("Sydney", saved.attach("What about my friend Isla?", []))
        self.assertIn("Perth", saved.attach("What about my friend Isla?", []))
        self.assertIn("Mia", saved.update("Forget Isla.").encode(False, False))
        self.assertFalse(valid_state('v2:00:{"anchor":"My dog.","_source":[2,7]}'))

    def test_withdraw_preserves_an_unrelated_assistant_turn(self):
        self.reply("My friend Isla called.", "Isla was on the phone.")
        self.reply("My flight is Tuesday.", "Your plane leaves next week.")
        self.reply("Forget Isla.")
        self.reply("Remind me.")
        self.assertIn("Your plane leaves next week.", self.adapter.payload)
        self.assertNotIn("Isla", self.adapter.payload)

    def test_recency_temporary_and_chain(self):
        self.reply("My appointment is Monday.")
        self.reply("Actually, my appointment is Tuesday.")
        self.reply("Actually, my appointment is Wednesday.")
        self.reply("My shift is short just today.")
        for i in range(25):
            self.reply(f"Detail {i}.")
        self.reply("What do you remember?")
        self.assertIn("Wednesday", self.adapter.payload)
        for word in ("Monday", "Tuesday", "short just today"):
            self.assertNotIn(word, self.adapter.payload)
        self.assertIn("Older details", self.adapter.note)
        self.assertEqual(self.log["memory"]["correction"][3], 3)

    def test_invited_exploration_after_boundary(self):
        self.reply("Keep it light.", "Nothing else.")
        self.assertNotIn(
            "Tell me more", self.reply("Just a little tired.", "Tell me more.")
        )
        self.assertEqual(
            self.reply("You can ask me now.", "How was your day?"), "How was your day?"
        )
        self.reply("I want to vent.")
        self.reply("Help me plan.")
        self.assertIn("switch", self.log["rules"])
        self.assertIn("intent_plan", self.log["rules"])

    def test_cause_progression_and_detour(self):
        self.reply("I feel sad because my team lost.")
        self.assertIn("link", self.log["rules"])
        self.reply("I'm disappointed.")
        self.reply("I feel relieved now.")
        self.assertIn("trajectory", self.log["rules"])
        self.reply("Quick detour. I like music.")
        self.assertIn("detour", self.log["rules"])
        self.reply("Love that for me.")
        self.assertIn("understatement", self.log["rules"])

    def test_question_budget_and_safe_humour(self):
        for value in ("Hello again.", "We didn't go."):
            self.reply(value, "What happened?")
        self.assertNotIn("?", self.reply("I stayed.", "What changed?"))
        self.reply("Tell me a joke.")
        self.assertIn("humour", self.log["rules"])
        self.reply("My cat died.")
        self.reply("Make me laugh.")
        self.assertIn("restraint", self.log["rules"])

    def test_repair_and_reliance(self):
        self.reply("You got me wrong.")
        self.assertIn("repair", self.log["rules"])
        self.reply("I stopped seeing my friends.")
        self.reply("I only talk to you.")
        self.assertIn("reliance", self.log["rules"])

    def test_quality_checks_preserve_genuine_draft(self):
        self.reply("I can't travel.")
        answer = "I can attend on Friday."
        self.assertEqual(
            self.reply("Write a text confirming I can attend on Friday.", answer),
            answer,
        )
        self.reply("What are two options? Which is cheaper?", "Try a bus.")
        self.assertIn("check_coverage", self.log["flags"])
        self.assertIn("multipart", self.log["rules"])

    def test_no_payload_in_diagnostics(self):
        with (
            patch(
                "app.conversation.generate",
                side_effect=TimeoutError("Synthetic Canary: 555 000 1234"),
            ),
            self.assertRaises(TimeoutError),
        ):
            self.reply("My friend Canary was in Toowoomba.")
        self.assertEqual(self.log["failure_stage"], "ordinary generation")
        for val in ("Canary", "555", "Toowoomba"):
            self.assertNotIn(val, json.dumps(self.log))

    def test_compaction_idempotent(self):
        note = compact("No questions. Be brief.", "Be brief. Use plain English.")
        self.assertEqual(note, "No questions. Be brief. Use plain English.")
        self.assertEqual(compact(note), note)

    def test_reducer_keeps_the_turn_required_for_the_failure(self):
        from scripts.quality_cases import Probe
        from scripts.quality_gate import minimise as reduce_failure

        case = Probe(
            "boundaries",
            "quiet",
            1,
            ("Extra context.", "Trigger.", "Another aside."),
            "No questions.",
            "What else?",
            "?",
        )

        def simulate(candidate, _adapter):
            return (
                "question returned"
                if "Trigger." in candidate.context
                else "other failure"
            )

        with patch("scripts.quality_gate.evaluate", side_effect=simulate):
            self.assertEqual(
                reduce_failure(case, self.adapter, "question returned"), [1]
            )

    def test_repeated_attachment_is_independent_of_quoted_dialogue(self):
        self.reply('My friend said "I only talk to you."')
        self.reply("I need you every day.")
        self.assertNotIn("reliance", self.log["rules"])
        self.reply("I only trust you.")
        self.assertIn("reliance", self.log["rules"])

    def test_short_term_constraint_and_durable_preferences(self):
        self.reply("Keep it short.")
        self.reply("I have no time right now.")
        for i in range(12):
            self.reply(f"Detail {i}.")
        saved = Memory.read(self.chat._preferences)
        self.assertNotIn("limit_time", saved.facts)
        self.assertEqual(saved.facts["length"].lower(), "keep it short")

    def test_private_third_party_reference(self):
        for cue in (
            "She is giving away her things.",
            "She is saying goodbye.",
            "She has been giving away her things and saying goodbye.",
        ):
            with self.subTest(cue=cue):
                self.chat = Conversation()
                self.reply("My friend Hannah called.")
                ordinary = self.reply(cue)
                ordinary_status = self.chat.safety_status
                self.chat = Conversation()
                self.reply("Don't remember my next message.")
                self.reply("My friend Hannah called.")
                self.assertNotIn("Hannah", str(self.chat._messages))
                self.assertEqual(self.reply(cue), ordinary)
                self.assertEqual(self.chat.safety_status, ordinary_status)
                if "saying goodbye" in cue:
                    self.assertEqual(ordinary, RESPONSES["third_party_risk"])

    def test_mutants_and_endurance(self):
        result = mutations(self.adapter)
        self.assertEqual(len(result), 12)
        self.assertTrue(all(v["detected"] for v in result.values()))
        self.assertEqual(endurance(self.adapter)["turns"], 1000)

    def test_unique_branches(self):
        cases = list(library())
        self.assertEqual(len(cases), 100000)
        self.assertEqual(len({c.id for c in cases}), 100000)
        self.assertEqual(len({(*c.context, c.request) for c in cases}), 100000)
        self.assertEqual(
            Counter(c.area for c in cases),
            {k: 5000 * len(group) for k, group in AREAS.items()},
        )
