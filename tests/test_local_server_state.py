import unittest

from app import local_server
from app.local_state import LocalStateIndex


class Clock:
    def __init__(self):
        self.value = 1000.0

    def __call__(self):
        return self.value

    def advance(self, seconds):
        self.value += seconds


class LocalServerSessionExpiryTests(unittest.TestCase):
    def test_session_cookie_parser_rejects_duplicates_and_malformed_values(self):
        token = "a" * 43
        self.assertEqual(
            local_server._read_session_cookie("other=x; solaceo_session=" + token),
            token,
        )
        self.assertIsNone(local_server._read_session_cookie("other=x"))
        with self.assertRaises(ValueError):
            local_server._read_session_cookie(
                "solaceo_session=" + token + "; solaceo_session=" + token
            )
        with self.assertRaises(ValueError):
            local_server._read_session_cookie("solaceo_session=bad")

    def test_browser_origin_allowlist_is_exact_and_rejects_missing_origin(self):
        self.assertTrue(local_server._allowed_browser_origin("http://127.0.0.1:8765"))
        self.assertTrue(local_server._allowed_browser_origin("http://localhost:8765"))
        self.assertFalse(local_server._allowed_browser_origin(None))
        self.assertFalse(local_server._allowed_browser_origin(""))
        self.assertFalse(
            local_server._allowed_browser_origin("http://localhost.evil:8765")
        )
        self.assertFalse(local_server._allowed_browser_origin("https://127.0.0.1:8765"))

    def setUp(self):
        self.clock = Clock()
        self.original_index = local_server._local_state_index
        self.original_maps = (
            local_server._sessions,
            local_server._voice_history,
            local_server._voice_safety,
            local_server._mobile_sessions,
        )
        local_server._local_state_index = LocalStateIndex(
            idle_ttl=30, absolute_ttl=100, max_entries=4, clock=self.clock
        )
        local_server._sessions = {}
        local_server._voice_history = {}
        local_server._voice_safety = {}
        local_server._mobile_sessions = {}

    def tearDown(self):
        local_server._local_state_index = self.original_index
        (
            local_server._sessions,
            local_server._voice_history,
            local_server._voice_safety,
            local_server._mobile_sessions,
        ) = self.original_maps

    def test_expiry_cleans_every_map_for_the_same_session(self):
        key = "synthetic-session"
        local_server._touch_local_state(key)
        local_server._sessions[key] = object()
        local_server._voice_history[key] = ["synthetic"]
        local_server._voice_safety[key] = object()
        local_server._mobile_sessions[key] = object()

        self.clock.advance(30)
        local_server._touch_local_state("another-session")

        for state_map in (
            local_server._sessions,
            local_server._voice_history,
            local_server._voice_safety,
            local_server._mobile_sessions,
        ):
            self.assertNotIn(key, state_map)

    def test_expired_session_can_be_recreated_and_remains_tracked(self):
        key = "synthetic-session"
        local_server._touch_local_state(key)
        self.clock.advance(30)
        local_server._touch_local_state(key)
        self.assertEqual(local_server._local_state_index.count(), 1)

    def test_mobile_voice_reset_validates_and_revokes_all_session_state(self):
        key = "a" * 43
        local_server._touch_local_state(key)
        local_server._sessions[key] = object()
        local_server._voice_history[key] = ["synthetic"]
        local_server._voice_safety[key] = object()
        local_server._mobile_sessions[key] = object()

        local_server._reset_mobile_voice_session(key)

        self.assertEqual(local_server._local_state_index.count(), 0)
        for state_map in (
            local_server._sessions,
            local_server._voice_history,
            local_server._voice_safety,
            local_server._mobile_sessions,
        ):
            self.assertNotIn(key, state_map)
        with self.assertRaises(ValueError):
            local_server._reset_mobile_voice_session("not-a-session")

    def test_explicit_forget_cleans_all_maps_and_index(self):
        key = "synthetic-session"
        local_server._touch_local_state(key)
        local_server._sessions[key] = object()
        local_server._voice_history[key] = ["synthetic"]
        local_server._voice_safety[key] = object()
        local_server._mobile_sessions[key] = object()

        local_server._forget_local_state(key)

        self.assertEqual(local_server._local_state_index.count(), 0)
        for state_map in (
            local_server._sessions,
            local_server._voice_history,
            local_server._voice_safety,
            local_server._mobile_sessions,
        ):
            self.assertNotIn(key, state_map)


if __name__ == "__main__":
    unittest.main()
