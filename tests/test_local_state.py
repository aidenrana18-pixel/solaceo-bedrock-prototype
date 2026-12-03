import unittest

from app.local_state import LocalStateCapacityError, LocalStateIndex


class Clock:
    def __init__(self):
        self.value = 1000.0

    def __call__(self):
        return self.value

    def advance(self, seconds):
        self.value += seconds


class LocalStateIndexTests(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.index = LocalStateIndex(
            idle_ttl=30, absolute_ttl=100, max_entries=2, clock=self.clock
        )

    def test_bounds_number_of_tracked_sessions(self):
        self.index.touch("a")
        self.index.touch("b")
        with self.assertRaises(LocalStateCapacityError):
            self.index.touch("c")

    def test_idle_expiry_returns_keys_for_cleanup(self):
        self.index.touch("a")
        self.clock.advance(30)
        self.assertEqual(self.index.touch("b"), ["a"])
        self.assertEqual(self.index.count(), 1)

    def test_activity_refreshes_idle_expiry(self):
        self.index.touch("a")
        self.clock.advance(20)
        self.assertEqual(self.index.touch("a"), [])
        self.clock.advance(20)
        self.assertEqual(self.index.touch("a"), [])

    def test_absolute_expiry_is_not_extended_by_activity(self):
        self.index.touch("a")
        self.clock.advance(20)
        self.index.touch("a")
        self.clock.advance(80)
        self.assertEqual(self.index.touch("b"), ["a"])

    def test_remove_and_clear(self):
        self.index.touch("a")
        self.index.touch("b")
        self.assertTrue(self.index.remove("a"))
        self.assertFalse(self.index.remove("a"))
        self.assertEqual(set(self.index.clear()), {"b"})
        self.assertEqual(self.index.count(), 0)

    def test_rejects_invalid_keys_and_limits(self):
        with self.assertRaises(ValueError):
            self.index.touch("")
        for kwargs in (
            {"idle_ttl": 0}, {"absolute_ttl": 0}, {"max_entries": 0}
        ):
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                LocalStateIndex(**kwargs)


if __name__ == "__main__":
    unittest.main()
