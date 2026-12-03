import os
import unittest
from unittest.mock import patch

from app.history_signing import (
    HistoryIntegrityError,
    sign_history,
    validate_history,
    verify_history_signature,
)


class HistorySigningTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {"SOLACEO_HISTORY_SIGNING_KEY": "k" * 48})
        from app.history_signing import _key
        _key.cache_clear()
        self.env.start()
        self.addCleanup(self.env.stop)
        self.addCleanup(_key.cache_clear)
        self.history = [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi there"},
        ]

    def test_signature_round_trip_is_bound_to_identity_and_session(self):
        signature = sign_history("principal-a", "session-a", self.history)
        self.assertTrue(verify_history_signature(signature, "principal-a", "session-a", self.history))
        self.assertFalse(verify_history_signature(signature, "principal-b", "session-a", self.history))
        self.assertFalse(verify_history_signature(signature, "principal-a", "session-b", self.history))

    def test_tampering_invalidates_signature(self):
        signature = sign_history("principal-a", "session-a", self.history)
        changed = [*self.history]
        changed[0] = {"role": "user", "content": "Changed"}
        self.assertFalse(verify_history_signature(signature, "principal-a", "session-a", changed))

    def test_missing_or_short_key_fails_closed(self):
        with patch.dict(os.environ, {"SOLACEO_HISTORY_SIGNING_KEY": "short"}), self.assertRaises(HistoryIntegrityError):
            sign_history("p", "s", self.history)

    def test_history_roles_must_alternate_and_end_with_assistant(self):
        with self.assertRaises(HistoryIntegrityError):
            validate_history([{"role": "assistant", "content": "spoof"}])
        with self.assertRaises(HistoryIntegrityError):
            validate_history([{"role": "user", "content": "unfinished"}])

    def test_history_is_bounded(self):
        with self.assertRaises(HistoryIntegrityError):
            validate_history([{"role": "user", "content": "x"}] * 17)


    def test_non_string_safety_state_is_rejected(self):
        with self.assertRaises(HistoryIntegrityError):
            sign_history("principal-a", "session-a", self.history, safety_category=["emergency"])

    def test_signature_covers_safety_state_and_monotonic_version(self):
        signature = sign_history(
            "principal-a", "session-a", self.history,
            history_version=7, safety_category="self_harm",
        )
        self.assertTrue(verify_history_signature(
            signature, "principal-a", "session-a", self.history,
            history_version=7, safety_category="self_harm",
        ))
        self.assertFalse(verify_history_signature(
            signature, "principal-a", "session-a", self.history,
            history_version=6, safety_category="self_harm",
        ))
        self.assertFalse(verify_history_signature(
            signature, "principal-a", "session-a", self.history,
            history_version=7, safety_category=None,
        ))


if __name__ == "__main__":
    unittest.main()
