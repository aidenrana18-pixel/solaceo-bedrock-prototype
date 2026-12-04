import unittest
from unittest.mock import Mock

from app.request_validation import ChatRequest
from app.turn_execution import execute_turn


class TurnExecutionTests(unittest.TestCase):
    def setUp(self):
        self.request = ChatRequest(
            message="Continue",
            history=[
                {"role": "user", "content": "Earlier"},
                {"role": "assistant", "content": "Earlier answer"},
            ],
            session_id="session-1",
            signature="signed",
            history_version=4,
            safety_category=None,
            locale="en",
            bootstrap_session=False,
        )
        self.events = []
        self.assess = Mock(
            side_effect=lambda *a, **k: self.events.append("safety") or (None, None)
        )
        self.reserve = Mock(
            side_effect=lambda *a: self.events.append("reserve") or True
        )
        self.consume = Mock(side_effect=lambda *a: self.events.append("quota") or True)
        self.release = Mock(
            side_effect=lambda *a: self.events.append("release") or True
        )
        self.generate = Mock(
            side_effect=lambda *a, **k: (
                self.events.append("generate") or "A considered response."
            )
        )
        self.sign = Mock(
            side_effect=lambda *a, **k: self.events.append("sign") or "signature"
        )
        self.commit = Mock(side_effect=lambda *a: self.events.append("commit") or True)

    def execute(self):
        return execute_turn(
            "verified-principal",
            self.request,
            assess_safety=self.assess,
            reserve=self.reserve,
            consume=self.consume,
            release=self.release,
            generate=self.generate,
            sign=self.sign,
            commit=self.commit,
        )

    def test_normal_turn_preserves_safety_quota_inference_sign_commit_order(self):
        status, payload = self.execute()
        self.assertEqual(status, 200)
        self.assertEqual(
            self.events,
            ["safety", "reserve", "quota", "generate", "sign", "commit"],
        )
        self.assertEqual(payload["history_version"], 5)
        self.assertEqual(payload["history"][-2]["content"], "Continue")
        self.assertEqual(payload["history"][-1]["content"], "A considered response.")
        self.assertEqual(payload["history_signature"], "signature")

    def test_safety_handoff_bypasses_paid_quota_and_model(self):
        self.assess.side_effect = None
        self.assess.return_value = ("Immediate support response", "self_harm")
        status, payload = self.execute()
        self.assertEqual(status, 200)
        self.assertEqual(payload["safety_category"], "self_harm")
        self.assertEqual(
            self.events,
            ["reserve", "sign", "commit"],
        )
        self.consume.assert_not_called()
        self.generate.assert_not_called()

    def test_failed_reservation_stops_before_quota_and_inference(self):
        self.reserve.side_effect = None
        self.reserve.return_value = False
        status, _ = self.execute()
        self.assertEqual(status, 409)
        self.consume.assert_not_called()
        self.generate.assert_not_called()
        self.commit.assert_not_called()

    def test_quota_rejection_releases_lease_and_skips_inference(self):
        self.consume.side_effect = None
        self.consume.return_value = False
        status, _ = self.execute()
        self.assertEqual(status, 429)
        self.assertEqual(self.events, ["safety", "reserve", "release"])
        self.generate.assert_not_called()
        self.commit.assert_not_called()

    def test_safety_assessment_failure_stops_before_reservation(self):
        self.assess.side_effect = RuntimeError("internal detail")
        status, payload = self.execute()
        self.assertEqual(status, 503)
        self.assertEqual(
            payload, {"error": "Safety assessment is temporarily unavailable."}
        )
        self.reserve.assert_not_called()

    def test_provider_failure_releases_reserved_lease(self):
        self.generate.side_effect = RuntimeError("provider detail")
        status, payload = self.execute()
        self.assertEqual(status, 503)
        self.assertEqual(
            payload, {"error": "The prototype is temporarily unavailable."}
        )
        self.assertEqual(self.events, ["safety", "reserve", "quota", "release"])
        self.commit.assert_not_called()

    def test_commit_conflict_returns_conflict_without_attempting_second_release(self):
        self.commit.side_effect = None
        self.commit.return_value = False
        status, payload = self.execute()
        self.assertEqual(status, 409)
        self.assertIn("lease expired", payload["error"])
        self.release.assert_not_called()

    def test_reservation_store_exception_fails_closed_without_inference(self):
        self.reserve.side_effect = RuntimeError("database detail")
        status, payload = self.execute()
        self.assertEqual(status, 503)
        self.assertEqual(
            payload, {"error": "The prototype is temporarily unavailable."}
        )
        self.consume.assert_not_called()
        self.generate.assert_not_called()
        self.release.assert_not_called()

    def test_quota_store_exception_releases_once_and_hides_backend_detail(self):
        self.consume.side_effect = RuntimeError("quota backend detail")
        self.release.side_effect = RuntimeError("release backend detail")
        status, payload = self.execute()
        self.assertEqual(status, 503)
        self.assertEqual(
            payload, {"error": "Request protection is temporarily unavailable."}
        )
        self.release.assert_called_once()
        self.generate.assert_not_called()

    def test_quota_rejection_release_failure_is_not_reported_as_429(self):
        self.consume.side_effect = None
        self.consume.return_value = False
        self.release.side_effect = RuntimeError("release failed")
        status, payload = self.execute()
        self.assertEqual(status, 503)
        self.assertEqual(
            payload, {"error": "The prototype is temporarily unavailable."}
        )
        self.release.assert_called_once()

    def test_signing_failure_releases_lease_and_does_not_commit(self):
        self.sign.side_effect = RuntimeError("signing detail")
        status, payload = self.execute()
        self.assertEqual(status, 503)
        self.assertEqual(
            payload, {"error": "The prototype is temporarily unavailable."}
        )
        self.release.assert_called_once()
        self.commit.assert_not_called()

    def test_commit_store_exception_attempts_one_release(self):
        self.commit.side_effect = RuntimeError("commit detail")
        status, payload = self.execute()
        self.assertEqual(status, 503)
        self.assertEqual(
            payload, {"error": "The prototype is temporarily unavailable."}
        )
        self.release.assert_called_once()

    def test_release_failure_after_provider_timeout_does_not_leak_exception(self):
        self.generate.side_effect = TimeoutError("provider timeout detail")
        self.release.side_effect = RuntimeError("database detail")
        status, payload = self.execute()
        self.assertEqual(status, 503)
        self.assertEqual(
            payload, {"error": "The prototype is temporarily unavailable."}
        )
        self.assertNotIn("detail", str(payload))

    def test_concurrent_same_session_requests_only_one_reservation_wins(self):
        import threading
        from concurrent.futures import ThreadPoolExecutor

        lock = threading.Lock()
        active = False

        def atomic_reserve(*args):
            nonlocal active
            with lock:
                if active:
                    return False
                active = True
                return True

        self.reserve.side_effect = atomic_reserve
        barrier = threading.Barrier(8)

        def attempt(_):
            barrier.wait()
            return self.execute()[0]

        with ThreadPoolExecutor(max_workers=8) as pool:
            statuses = list(pool.map(attempt, range(8)))
        self.assertEqual(statuses.count(200), 1)
        self.assertEqual(statuses.count(409), 7)
        self.assertEqual(self.generate.call_count, 1)
        self.assertEqual(self.commit.call_count, 1)


if __name__ == "__main__":
    unittest.main()
