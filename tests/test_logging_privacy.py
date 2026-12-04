"""Regression checks that request content is not written to local access logs."""

from __future__ import annotations

import io
import unittest
from unittest.mock import patch

from app.local_server import Handler


class LoggingPrivacyTests(unittest.TestCase):
    def test_http_access_logger_never_emits_request_content(self):
        handler = object.__new__(Handler)
        sentinel = "synthetic-private-message-DO-NOT-LOG"
        output = io.StringIO()
        with patch("sys.stderr", output):
            handler.log_message("POST %s", sentinel)
        self.assertNotIn(sentinel, output.getvalue())
        self.assertEqual(output.getvalue(), "")


if __name__ == "__main__":
    unittest.main()
