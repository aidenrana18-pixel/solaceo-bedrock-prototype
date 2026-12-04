import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from app.sessions import EphemeralSessionStore, SessionError


class Clock:
    def __init__(self):
        self.value = 1000.0

    def __call__(self):
        return self.value

    def advance(self, seconds):
        self.value += seconds


class EphemeralSessionTests(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.store = EphemeralSessionStore(
            idle_ttl=30, absolute_ttl=100, max_sessions=3, clock=self.clock
        )

    def test_token_is_random_and_long(self):
        token = self.store.create("account-a")
        self.assertGreaterEqual(len(token), 40)

    def test_only_token_digest_is_used_as_storage_key(self):
        token = self.store.create("account-a")
        self.assertNotIn(token, self.store._entries)
        self.assertEqual(len(next(iter(self.store._entries))), 64)

    def test_tokens_are_unique(self):
        a = self.store.create("account-a")
        b = self.store.create("account-a")
        self.assertNotEqual(a, b)

    def test_owner_binding_prevents_cross_account_access(self):
        token = self.store.create("account-a")
        with self.assertRaises(SessionError):
            self.store.get(token, "account-b")

    def test_idle_expiry(self):
        token = self.store.create("account-a")
        self.clock.advance(30)
        with self.assertRaises(SessionError):
            self.store.get(token, "account-a")

    def test_activity_refreshes_idle_timeout(self):
        token = self.store.create("account-a")
        self.clock.advance(20)
        self.store.get(token, "account-a")
        self.clock.advance(20)
        self.store.get(token, "account-a")

    def test_absolute_expiry_is_not_extended_by_activity(self):
        token = self.store.create("account-a")
        self.clock.advance(20)
        self.store.get(token, "account-a")
        self.clock.advance(80)
        with self.assertRaises(SessionError):
            self.store.get(token, "account-a")

    def test_logout_revokes_token(self):
        token = self.store.create("account-a")
        self.assertTrue(self.store.revoke(token, "account-a"))
        with self.assertRaises(SessionError):
            self.store.get(token, "account-a")

    def test_revoke_all_only_affects_owner(self):
        a = self.store.create("account-a")
        self.store.create("account-a")
        c = self.store.create("account-b")
        self.assertEqual(self.store.revoke_all("account-a"), 2)
        with self.assertRaises(SessionError):
            self.store.get(a, "account-a")
        self.store.get(c, "account-b")

    def test_capacity_is_bounded(self):
        self.store.create("a")
        self.store.create("b")
        self.store.create("c")
        with self.assertRaises(SessionError):
            self.store.create("d")

    def test_requires_verified_owner_key(self):
        with self.assertRaises(SessionError):
            self.store.create("")

    def test_concurrent_creates_never_exceed_capacity(self):
        workers = 24
        barrier = Barrier(workers)

        def create_one(index):
            barrier.wait()
            try:
                return self.store.create(f"account-{index}")
            except SessionError:
                return None

        with ThreadPoolExecutor(max_workers=workers) as executor:
            results = list(executor.map(create_one, range(workers)))

        self.assertEqual(sum(token is not None for token in results), 3)
        self.assertEqual(self.store.count(), 3)


if __name__ == "__main__":
    unittest.main()
