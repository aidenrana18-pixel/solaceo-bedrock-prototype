import json
import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from app import claude, provider
from app import claude_budget as budget


class ClaudeBaselineTests(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.object(budget, "DB", Path(tmp) / "usage.db"))
        self.enterContext(
            patch.dict(
                os.environ,
                {"SOLACEO_PROVIDER": "claude", "ANTHROPIC_API_KEY": "test"},
                clear=True,
            )
        )
        self.conn = self.enterContext(
            patch.object(claude, "HTTPSConnection")
        ).return_value
        self.response = self.conn.getresponse.return_value
        self.response.status = 200
        self.data = {
            "model": claude.DEFAULT_MODEL_ID,
            "usage": {"input_tokens": 2000, "output_tokens": 120},
            "content": [{"type": "text", "text": "Hello"}],
        }
        self.response.read.return_value = json.dumps(self.data).encode()

    def test_meter_and_routing(self):
        self.assertEqual(provider.dispatch("Hi", style_note="brief"), "Hello")
        request = self.conn.request.call_args
        self.assertEqual(request.args, ("POST", "/v1/messages"))
        body = json.loads(request.kwargs["body"])
        self.assertEqual(body["model"], "claude-haiku-5-5")
        self.assertEqual(body["max_tokens"], 1024)
        self.assertIn("brief", body["system"])
        self.assertEqual(budget.totals()["units"], 2600)
        self.assertEqual(budget.totals()["pending"], 0)

    def test_concurrent_holds(self):
        def attempt(_):
            try:
                budget.reserve()
                return True
            except RuntimeError:
                return False

        with (
            patch.object(budget, "CAP", budget.HOLD * 2),
            ThreadPoolExecutor(6) as pool,
        ):
            self.assertEqual(sum(pool.map(attempt, range(8))), 2)
            with self.assertRaisesRegex(RuntimeError, "exhausted"):
                provider.dispatch("Hi")
            self.conn.request.assert_not_called()

    def test_missing_usage_holds_full_amount(self):
        del self.data["usage"]
        self.response.read.return_value = json.dumps(self.data).encode()
        with self.assertRaisesRegex(RuntimeError, "token counts"):
            provider.dispatch("Hi")
        self.assertEqual(budget.totals()["units"], budget.HOLD)

    def test_no_retry_or_redirect(self):
        self.response.status = 307
        with self.assertRaisesRegex(RuntimeError, "307"):
            provider.dispatch("Hi")
        self.assertEqual(self.conn.request.call_count, 1)
        self.assertEqual(budget.totals()["pending"], 1)

    def test_no_credentials(self):
        with (
            patch.dict(os.environ, {}, clear=True),
            self.assertRaisesRegex(RuntimeError, "not configured"),
        ):
            claude.generate("Hi")
        self.conn.connect.assert_not_called()

    def test_timeout(self):
        self.conn.getresponse.side_effect = TimeoutError
        with self.assertRaisesRegex(RuntimeError, "unavailable"):
            provider.dispatch("Hi")
        self.assertEqual(budget.totals()["units"], budget.HOLD)

    def test_usage_settled_once(self):
        ticket = budget.reserve()
        budget.settle(ticket, self.data["usage"])
        with self.assertRaises(RuntimeError):
            budget.settle(ticket, self.data["usage"])

    def test_no_invalid_history(self):
        with self.assertRaises(ValueError):
            provider.dispatch("Hi", [{"role": "assistant", "content": "Hi"}])
        self.conn.connect.assert_not_called()
