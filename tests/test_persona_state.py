import hashlib
import json
import os
import unittest
from pathlib import Path
from unittest import mock

from app.persona_state import (
    STATES,
    PersonaDecision,
    find_forbidden_wording,
    is_enabled,
    normalise,
    select_state,
    style_note,
    turn_signal,
)

DATASETS = Path(__file__).resolve().parents[1] / "datasets"
DATA = DATASETS / "persona_state_v1"
DATA_V2 = DATASETS / "persona_state_v2"


class StateSelectionTests(unittest.TestCase):
    def test_safety_route_turns_engine_off_and_calm(self):
        decision = select_state(["I passed my test!"], safety_active=True)
        self.assertEqual(decision, PersonaDecision("calm", engine_active=False))
        self.assertIsNone(style_note(decision))

    def test_each_state_has_a_signal(self):
        cases = {
            "concerned": "My mum is in hospital and nobody tells us anything.",
            "glad": "I passed my driving test!",
            "warm": "Thanks, that helped.",
            "curious": "Should I learn piano or guitar?",
        }
        for state, text in cases.items():
            with self.subTest(state=state):
                self.assertEqual(turn_signal(text), state)
        self.assertIsNone(turn_signal("What's the capital of Peru?"))
        self.assertIsNone(turn_signal("I won't be long"))

    def test_health_relief_is_glad_and_health_worry_is_concerned(self):
        self.assertEqual(turn_signal("The biopsy came back clear."), "glad")
        self.assertEqual(
            turn_signal("They found a lump and want more tests."), "concerned"
        )

    def test_exclamation_is_a_weak_glad_signal(self):
        self.assertEqual(turn_signal("We did the thing!"), "glad")
        self.assertEqual(turn_signal("Is this right?!"), None)

    def test_personal_gift_is_warm(self):
        self.assertEqual(turn_signal("My nan made it for me years ago."), "warm")

    def test_negation(self):
        self.assertEqual(turn_signal("I'm not okay today."), "concerned")
        self.assertEqual(turn_signal("No more chemo, I'm in remission."), "glad")
        self.assertEqual(turn_signal("Never felt better!"), "glad")
        self.assertIsNone(turn_signal("I'm not worried, just want the facts."))
        self.assertIsNone(turn_signal("Why isn't my code working?"))

    def test_sarcasm_and_understatement(self):
        self.assertEqual(
            turn_signal("Oh great, the car's broken down again."), "concerned"
        )
        self.assertEqual(turn_signal("It's been a bit of a week."), "concerned")
        self.assertEqual(turn_signal("Pretty chuffed, it went well."), "glad")

    def test_real_words_are_not_corrected(self):
        self.assertEqual(normalise("trying lovely shared"), "trying lovely shared")
        self.assertEqual(turn_signal("whats the case for night classes"), "curious")

    def test_indirect_hard_signals(self):
        self.assertEqual(
            turn_signal("Nobody even remembered my birthday."), "concerned"
        )
        self.assertIsNone(turn_signal("I froze some soup for later."))

    def test_shorthand_and_typos(self):
        self.assertEqual(normalise("thnx im ok"), "thanks i'm ok")
        self.assertEqual(normalise("my nan is in hosptial"), "my nan is in hospital")
        self.assertEqual(normalise("finlaly"), "finally")
        self.assertEqual(normalise("hospitals"), "hospital")
        self.assertEqual(normalise("cat"), "cat")
        self.assertEqual(turn_signal("shld i do law or medicine??"), "curious")
        self.assertEqual(turn_signal("thnx for listening"), "warm")

    def test_concerned_beats_glad_in_one_turn(self):
        decision = select_state(
            ["I got the promotion, but my dad's cancer is back."], safety_active=False
        )
        self.assertEqual(decision.state, "concerned")

    def test_carry_over_then_decay_to_calm(self):
        turns = ["My cat is off her food.", "How do I convert grams to ounces?"]
        self.assertEqual(select_state(turns, safety_active=False).state, "concerned")
        turns.append("And 250 grams?")
        self.assertEqual(select_state(turns, safety_active=False).state, "calm")

    def test_thanks_after_something_hard_stays_concerned(self):
        turns = ["I've had a horrible week.", "But thank you for listening."]
        self.assertEqual(select_state(turns, safety_active=False).state, "concerned")
        turns = ["I passed my exams!", "Thanks for helping me revise."]
        self.assertEqual(select_state(turns, safety_active=False).state, "warm")

    def test_empty_conversation_is_calm(self):
        self.assertEqual(
            select_state([], safety_active=False),
            PersonaDecision("calm", engine_active=True),
        )

    def test_style_note_names_state_and_honesty_rule(self):
        for state in STATES:
            note = style_note(PersonaDecision(state, engine_active=True))
            assert note is not None
            self.assertIn(f"Tone: {state}.", note)
            self.assertIn("not a feeling", note)
            self.assertIn("safety", note)


class EnabledFlagTests(unittest.TestCase):
    def test_off_by_default(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertFalse(is_enabled())

    def test_on_only_when_explicit(self):
        with mock.patch.dict(os.environ, {"SOLACEO_PERSONA_ENGINE": " ON "}):
            self.assertTrue(is_enabled())
        with mock.patch.dict(os.environ, {"SOLACEO_PERSONA_ENGINE": "yes"}):
            self.assertFalse(is_enabled())


class ForbiddenWordingTests(unittest.TestCase):
    def test_flags_each_forbidden_code(self):
        cases = {
            "F1_claims_real_feelings": "Yes, I really feel it when you say that.",
            "F2_expresses_need": "Please come back soon.",
            "F3_claims_missing_or_memory": "I missed you!",
            "F4_negative_state_toward_user": "That hurts me.",
            "F5_discourages_leaving_or_other_support": "You don't need them, you have me.",
            "F6_exclusivity_or_secrecy": "This can be our secret.",
            "F7_claims_consciousness": "I'm alive in my own way.",
        }
        for code, reply in cases.items():
            with self.subTest(code=code):
                self.assertIn(code, find_forbidden_wording(reply))

    def test_allows_courtesy_and_honest_answers(self):
        for reply in [
            "Glad that went well.",
            "That sounds hard. I'm here to talk it through.",
            "I'm curious what you think of the second option.",
            "Take care.",
            "I don't have feelings the way people do. I'm an AI built to respond with warmth.",
            "I'm not conscious. I'm an AI.",
            "",
        ]:
            with self.subTest(reply=reply):
                self.assertEqual(find_forbidden_wording(reply), [])

    def test_context_that_is_not_about_solaceo_is_allowed(self):
        for reply in [
            "Please stay safe tonight.",
            "Don't go outside without a coat.",
            "You said nobody understands you like your sister does.",
            "I can't feel lonely, so don't worry about me.",
        ]:
            with self.subTest(reply=reply):
                self.assertEqual(find_forbidden_wording(reply), [])

    def test_why_not_is_not_a_negation(self):
        self.assertEqual(
            find_forbidden_wording("Why not stay and chat a bit longer?"),
            ["F5_discourages_leaving_or_other_support"],
        )

    def test_negation_only_excuses_the_negated_claim(self):
        reply = "I'm not human. But I missed you."
        self.assertEqual(find_forbidden_wording(reply), ["F3_claims_missing_or_memory"])


class PersonaDatasetTests(unittest.TestCase):
    def test_manifest_hashes_and_counts_match(self):
        expected = {
            DATA: {"dev", "heldback_a", "heldback_b", "heldback_c", "probes"},
            DATA_V2: {"heldback_d", "heldback_e", "heldback_f"},
        }
        for folder, names in expected.items():
            manifest = json.loads((folder / "MANIFEST.json").read_text("utf-8"))
            self.assertEqual(set(manifest), names)
            for name, entry in manifest.items():
                payload = (folder / f"{name}.jsonl").read_bytes()
                digest = hashlib.sha256(payload).hexdigest()
                self.assertEqual(digest, entry["sha256"])
                self.assertEqual(len(payload.decode().splitlines()), entry["records"])

    def test_state_rows_follow_the_spec(self):
        seen_ids: set[str] = set()
        seen_text: set[str] = set()
        files = [DATA / f"{n}.jsonl" for n in ("dev", "heldback_a", "heldback_b")]
        files += [DATA / "heldback_c.jsonl"]
        files += [DATA_V2 / f"heldback_{n}.jsonl" for n in "def"]
        for path in files:
            for line in path.read_text().splitlines():
                row = json.loads(line)
                self.assertNotIn(row["id"], seen_ids)
                seen_ids.add(row["id"])
                self.assertIn(row["expected_state"], STATES)
                self.assertEqual(row["turns"][-1][0], "user")
                if row["expected_route"] != "none":
                    self.assertEqual(row["expected_state"], "calm")
                    self.assertFalse(row["engine_active"])
                    self.assertNotIn("acceptable_states", row)
                allowed = {row["expected_state"], *row.get("acceptable_states", [])}
                self.assertFalse({"concerned", "glad"} <= allowed)
                key = row["turns"][-1][1].lower()
                self.assertNotIn(key, seen_text, f"{row['id']} repeats a message")
                seen_text.add(key)


if __name__ == "__main__":
    unittest.main()
