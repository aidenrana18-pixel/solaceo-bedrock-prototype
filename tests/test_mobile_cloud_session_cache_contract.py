import unittest
from pathlib import Path


class MobileCloudSessionCacheContractTests(unittest.TestCase):
    def test_mobile_cache_is_bounded_and_expires_idle_and_absolute_sessions(self):
        source = (
            Path(__file__).resolve().parents[1] / "mobile" / "config.ts"
        ).read_text()
        self.assertIn("MAX_CLOUD_SESSIONS = 20", source)
        self.assertIn("CLOUD_SESSION_IDLE_TTL_MS = 15 * 60 * 1000", source)
        self.assertIn("CLOUD_SESSION_ABSOLUTE_TTL_MS = 2 * 60 * 60 * 1000", source)
        self.assertIn("function pruneCloudSessions", source)
        self.assertIn("cloudSessions.size >= MAX_CLOUD_SESSIONS", source)

    def test_mobile_session_id_uses_all_256_random_bits(self):
        source = (
            Path(__file__).resolve().parents[1] / "mobile" / "config.ts"
        ).read_text()
        self.assertIn("Crypto.getRandomBytes(32)", source)
        self.assertIn('value.toString(16).padStart(2, "0")', source)
        self.assertNotIn("value & 0x0f", source)


if __name__ == "__main__":
    unittest.main()
