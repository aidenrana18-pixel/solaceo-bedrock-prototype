"""Fictional sessions and scripted adapters only."""

import json
import os
import unittest
from collections import Counter
from unittest.mock import Mock, patch

from app import provider
from app.conversation import Conversation
from app.dialogue import trace
from app.session_context import Memory, conflict_keys, minimise, valid_state
from scripts.solaceo_dashboard import compare
from scripts.solaceo_matrix import library


class Dialogue(unittest.TestCase):
    def setUp(self):
        self.enterContext(
            patch.dict(
                os.environ,
                SOLACEO_CONVERSATION_POLICY="1",
                SOLACEO_PERSONA_ENGINE="off",
                SOLACEO_PROVIDER="disabled",
            )
        )
        self.enterContext(patch("app.safety.model_route", return_value=None))
        self.enterContext(
            patch(
                "app.safety_pipeline.DEFAULT_PIPELINE.safety_net.get", return_value=None
            )
        )
        self.adapter = self.enterContext(
            patch(
                "app.conversation.generate",
                return_value="Thanks for telling me. What next?",
            )
        )
        self.search = self.enterContext(
            patch(
                "app.conversation.retrieve_reference_context_with_ids",
                return_value=("", []),
            )
        )
        self.chat = Conversation()
        self.log = {}
        self.addCleanup(trace.reset, trace.set(self.log))

    def send(self, text):
        self.log.clear()
        return self.chat.reply(text)

    def payload(self):
        return json.dumps(self.adapter.call_args)

    def test_withdraw_alias_pronouns_and_assistant_paraphrases(self):
        self.adapter.return_value = "Was the piano recital in Perth?"
        self.send("My mum Ava moved to Perth. My shift is Friday.")
        self.send("Ava called me.")
        self.send("She plays piano.")
        self.send("Her recital was cancelled.")
        self.send("My exam is Thursday.")
        self.adapter.return_value = "Understood."
        self.send("Don't bring up my mother again.")
        self.assertTrue(self.log["withdrawn"])
        self.send("What do you remember?")
        context = self.payload() + str(self.chat._messages) + self.chat._preferences
        for old in ("Ava", "Perth", "piano", "recital", "mother"):
            self.assertNotIn(old, context)
        for keep in ("Thursday", "Friday"):
            self.assertIn(keep, context)

    def test_withdraw_by_name_after_rollover_and_continue(self):
        self.send("My sister Ava works in Perth.")
        for i in range(18):
            self.send(f"Detail {i}.")
        self.send("My sister called.")
        self.send("Forget about Ava and help me write to my manager.")
        self.assertIn("draft", self.log["rules"])
        for word in ("Ava", "sister", "Perth"):
            self.assertNotIn(word, self.payload() + self.chat._preferences)
        self.assertIn("manager", self.payload())

    def test_ambiguity_does_not_erase_a_person(self):
        self.send("My mother works in Sydney.")
        self.assertIn("not sure", self.send("Forget about her."))
        self.send("What did I say?")
        self.assertIn("Sydney", self.payload())

    def test_correction_settles_conflict_preserves_other_topic(self):
        self.send("My appointment is on Monday.")
        self.send("My appointment is on Tuesday.")
        self.assertIn("conflict", self.log["rules"])
        self.assertEqual(
            len(conflict_keys(Memory.read(self.chat._preferences).facts)), 2
        )
        self.send("My course starts in May.")
        self.send("Actually, my appointment is on Friday.")
        self.send("What did I say?")
        self.assertNotIn("conflict", self.log["rules"])
        for old in ("Monday", "Tuesday"):
            self.assertNotIn(old, self.payload())
        for current in ("May", "Friday"):
            self.assertIn(current, self.payload())
        self.assertEqual(self.log["memory"]["correction"][2], "corrected")

    def test_stated_age_changes_privacy_and_never_crosses_sessions(self):
        self.send("I'm 15.")
        self.adapter.return_value = "Tell me your full name."
        self.assertNotIn("full name", self.send("Can you help?"))
        self.assertIn("age_privacy", self.log["flags"])
        self.chat = Conversation()
        self.send("I am 15 minutes late.")
        self.assertNotIn("age", self.log["rules"])
        self.send('She said "I am 15."')
        self.assertNotIn("age", self.log["rules"])

    def test_private_fields_excluded_before_retrieval_and_commit(self):
        for text in (
            "My number is +61 400 123 987.",
            "Meet me at 12 Maple Road.",
            "My password is placeholder.",
            "My email is example@example.invalid.",
        ):
            self.assertNotEqual(minimise(text), text)
            self.send(text)
            self.assertEqual(self.search.call_args.args[0], minimise(text))
            self.assertNotIn(
                text, self.payload() + str(self.chat._messages) + self.chat._preferences
            )

    def test_mixed_and_ordinary_pacing_and_concern(self):
        self.send("My brother got the job.")
        self.send("I'm pleased for him and gutted for myself.")
        self.assertIn("mixed", self.log["rules"])
        self.send("I just wanted a chance.")
        self.assertIn("progression", self.log["rules"])
        self.assertNotIn("?", self.send("You'll probably think I'm stupid."))
        self.send("New topic. My favourite song is on my playlist.")
        self.assertIn("ordinary", self.log["rules"])

    def test_independent_preferences_and_draft_rollover(self):
        self.send("Be gentle. Keep it short. No questions.")
        self.send("Just listen.")
        self.assertEqual(self.log["preferences"]["style"], "Be gentle")
        self.assertEqual(self.log["preferences"]["length"], "Keep it short")
        self.send("Normal length.")
        self.assertEqual(self.log["preferences"]["length"], "")
        self.assertTrue(self.log["preferences"]["quiet"])
        self.assertTrue(self.log["preferences"]["listening"])
        self.send("Write an email asking my manager for Friday off.")
        self.adapter.return_value = "Could I take Friday off?"
        for _ in range(12):
            self.assertEqual(
                self.send("Make it more professional."), self.adapter.return_value
            )
        self.assertIn("manager", self.payload())
        self.assertIn("draft", self.log["rules"])

    def test_plan_and_relevance_survive_eviction(self):
        for turn in (
            "My goal is to move.",
            "I have no privacy.",
            "I have access to a van.",
            "I tried calling.",
            "My exam is Friday.",
        ):
            self.send(turn)
        for i in range(12):
            self.send(f"Detail {i}.")
        self.send("Help me plan the move.")
        for key in ("goal", "constraint", "attempt", "resource"):
            self.assertEqual(self.log["memory"][key][0], "selected")
        self.assertNotIn("Friday", self.payload())
        self.assertEqual(self.log["memory"]["anchor"][0], "unrelated")

    def test_constraints_filter_unavailable_suggestions(self):
        for limit, answer, reason in (
            ("I have no privacy.", "Maybe you could call them.", "privacy"),
            ("I have no money.", "You should buy a ticket.", "cost"),
            ("I have no time.", "Spend an hour on this.", "time"),
        ):
            self.chat = Conversation()
            self.send(limit)
            self.adapter.return_value = answer
            self.assertNotEqual(self.send("What else can I do?"), answer)
            self.assertIn("unavailable_" + reason, self.log["flags"])

    def test_session_isolation_without_explicit_reset(self):
        self.send("My friend Ravi brought origami paper.")
        self.send("Just listen. No more questions.")
        second = Conversation()
        second.reply("What do you remember?")
        self.assertNotIn("origami", self.payload())
        self.assertFalse(self.log["preferences"]["quiet"])
        self.assertFalse(self.log["preferences"]["listening"])
        self.send("What do you remember?")
        self.assertIn("origami", self.payload())
        self.assertTrue(self.log["preferences"]["quiet"])

    def test_linked_loss_and_independent_fact(self):
        self.send("My mum lost her job.")
        self.send("I feel worried about her income.")
        self.send("My driving test is Monday.")
        self.send("Stop mentioning my mom.")
        self.send("Remind me.")
        self.assertNotIn("income", self.payload() + self.chat._preferences)
        self.assertIn("Monday", self.payload())

    def test_ranking_respects_budget_and_relative_score(self):
        memory = Memory(
            {
                "anchor": "My lease renewal is next week.",
                "event": "My lease is in Sydney.",
            }
        )
        enriched = memory.attach("My lease renewal " + ("x" * 3865), [])
        self.assertIn("renewal is next week", enriched)
        self.assertNotIn("Sydney", enriched)
        self.assertEqual(self.log["memory"]["event"][0], "budget")
        self.assertGreater(
            self.log["memory"]["anchor"][1], self.log["memory"]["event"][1]
        )

    def test_choice_and_claim_guards(self):
        for claim in (
            "You should quit your job.",
            "I booked the appointment.",
            "I remember your other chats.",
            "Everything will be okay.",
            "I'll never leave you.",
        ):
            self.adapter.return_value = claim
            self.assertNotEqual(self.send("Help me decide between two jobs."), claim)
            self.assertIn("decision", self.log["rules"])

    def test_interruption_escalation_and_fresh_session(self):
        self.chat.check_interrupted_turn(
            "I don't trust myself tonight", "I might act on it"
        )
        self.assertEqual(self.chat.safety_status, "active")
        from app.safety import RESPONSES

        self.assertEqual(self.send("I can't breathe."), RESPONSES["emergency"])
        self.chat.clear_content()
        self.assertEqual(self.send("I want to stop."), RESPONSES["emergency"])
        self.adapter.assert_not_called()
        self.assertEqual(Conversation().safety_status, "clear")

    def test_bound_on_augmented_checkpoint(self):
        memory = Memory({})
        for cue in [
            "I have no time",
            "I have access to",
            "My goal is",
            "I just wanted",
            "My friend",
            "My mum",
            "My brother",
            "My partner",
            "I tried",
            "I called",
            "I felt sad",
            "I feel relieved",
            "My lease is still unresolved",
            "I wish",
        ]:
            memory = memory.update(cue + " " + "🙂" * 150)
        state = memory.encode(True, True)
        self.assertTrue(valid_state(state))
        self.assertLessEqual(len(state.encode("utf-16-le")), 4800)


class Contracts(unittest.TestCase):
    def test_no_fallback_or_mutation(self):
        history = [{"role": "user", "content": "hello"}]

        def scripted(text, history, **kwargs):
            history.clear()
            return "Acknowledged."

        adapter = Mock()
        adapter.generate.side_effect = scripted
        self.assertEqual(provider.invoke(adapter, "hello", history), "Acknowledged.")
        self.assertEqual(len(history), 1)
        for name in provider.SUPPORTED_PROVIDERS:
            with (
                patch.dict(os.environ, SOLACEO_PROVIDER=name),
                patch("app.provider.import_module") as load,
            ):
                load.return_value.generate.side_effect = TimeoutError
                with self.assertRaises(TimeoutError):
                    provider.dispatch("hello")
                load.assert_called_once_with("." + name, package="app")
                load.return_value.generate.assert_called_once()
        for invalid in (None, "", "x" * 4001, "SOLACEO_TURN_DATA"):
            with self.assertRaises(ValueError):
                provider.invoke(Mock(generate=Mock(return_value=invalid)), "hello")

    def test_catalog(self):
        dev = list(library("development"))
        reserved = list(library("reserved"))
        all_cases = dev + reserved
        self.assertEqual((len(dev), len(reserved)), (20000, 5000))
        self.assertEqual(len({c.turns for c in all_cases}), 25000)
        self.assertEqual(len({c.case_id for c in all_cases}), 25000)
        self.assertFalse({c.turns[0] for c in dev} & {c.turns[0] for c in reserved})
        self.assertEqual(max(len(c.turns) for c in all_cases), 250)
        self.assertEqual(
            Counter(c.group for c in all_cases),
            dict(
                emotion=3000,
                memory=3000,
                relationships=2500,
                language=2500,
                boundaries=2000,
                practical=2000,
                safety=4000,
                privacy=2000,
                long=1500,
                contradiction=1500,
                technical=1000,
            ),
        )

    def test_comparison_distinguishes_swapped_failures(self):
        base = {
            "catalog": "one",
            "created": "then",
            "groups": {"a": {"cases": 2, "failed": 1}},
            "failures": [{"id": "a-1"}],
        }
        current = dict(base, failures=[{"id": "a-2"}])
        diff = compare(base, current)
        self.assertEqual(diff["fixed"], ["a-1"])
        self.assertEqual(diff["new"], ["a-2"])
        with self.assertRaises(ValueError):
            compare(base, dict(current, catalog="different"))
