"""Synthetic concurrent HTTP load and failure-recovery tests."""

from __future__ import annotations

import json
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
from threading import Lock, Thread
from typing import ClassVar
from unittest.mock import patch

from app import local_server


class LoadConversation:
    instances: ClassVar[list[LoadConversation]] = []
    instances_lock = Lock()

    def __init__(self) -> None:
        self.lock = Lock()
        self.messages: list[str] = []
        with self.instances_lock:
            self.instances.append(self)

    def preflight(self, message: str, locale: str | None = None):
        from types import SimpleNamespace

        return SimpleNamespace(allowed=True, response=None, category=None)

    def reply(self, message: str, locale: str | None = None) -> str:
        with self.lock:
            self.messages.append(message)
        return f"synthetic-reply:{message}"

    def reset(self) -> None:
        with self.lock:
            self.messages.clear()

    @property
    def safety_status(self) -> str:
        return "clear"


class LocalServerLoadTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = local_server.SolaceoHTTPServer(
            ("127.0.0.1", 0), local_server.Handler
        )
        cls.port = cls.server.server_address[1]
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=3)

    def setUp(self) -> None:
        LoadConversation.instances.clear()
        with local_server._sessions_lock:
            local_server._sessions.clear()
            local_server._mobile_sessions.clear()
            local_server._voice_history.clear()
            local_server._voice_safety.clear()
            local_server._local_state_index.clear()
        self.env = patch.dict(os.environ, {"SOLACEO_ALLOW_MODEL_INFERENCE": "1"})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.conversation_patch = patch(
            "app.local_server.Conversation", LoadConversation
        )
        self.conversation_patch.start()
        self.addCleanup(self.conversation_patch.stop)

    def post(
        self, message: str, cookie: str | None = None
    ) -> tuple[int, dict[str, str], dict]:
        body = json.dumps({"message": message, "adult_confirmed": True}).encode()
        headers = {
            "Content-Type": "application/json",
            "Content-Length": str(len(body)),
            "Origin": "http://127.0.0.1:8765",
        }
        if cookie:
            headers["Cookie"] = cookie
        connection = HTTPConnection("127.0.0.1", self.port, timeout=8)
        connection.request("POST", "/api/chat", body=body, headers=headers)
        response = connection.getresponse()
        raw = response.read()
        response_headers = dict(response.getheaders())
        connection.close()
        payload = json.loads(raw)
        return response.status, response_headers, payload

    def test_server_has_bounded_burst_accept_backlog(self) -> None:
        self.assertEqual(local_server.SolaceoHTTPServer.request_queue_size, 64)

    def test_concurrent_unique_sessions_remain_isolated(self) -> None:
        count = 80
        with ThreadPoolExecutor(max_workers=20) as pool:
            results = list(
                pool.map(lambda i: self.post(f"synthetic-{i}"), range(count))
            )
        self.assertTrue(all(status == 200 for status, _, _ in results))
        self.assertEqual(len(LoadConversation.instances), count)
        self.assertEqual(len(local_server._sessions), count)
        replies = {payload["reply"] for _, _, payload in results}
        self.assertEqual(len(replies), count)

    def test_concurrent_requests_share_one_session_without_corruption(self) -> None:
        status, headers, _ = self.post("bootstrap")
        self.assertEqual(status, 200)
        cookie = headers["Set-Cookie"].split(";", 1)[0]
        count = 32
        with ThreadPoolExecutor(max_workers=12) as pool:
            results = list(
                pool.map(
                    lambda i: self.post(f"same-session-{i}", cookie),
                    range(count),
                )
            )
        self.assertTrue(all(status == 200 for status, _, _ in results))
        self.assertEqual(len(LoadConversation.instances), 1)
        conversation = LoadConversation.instances[0]
        self.assertEqual(len(conversation.messages), count + 1)
        self.assertEqual(len(set(conversation.messages)), count + 1)

    def test_provider_failure_returns_generic_503_and_same_session_recovers(
        self,
    ) -> None:
        status, headers, _ = self.post("bootstrap")
        self.assertEqual(status, 200)
        cookie = headers["Set-Cookie"].split(";", 1)[0]
        with patch.object(
            LoadConversation,
            "reply",
            side_effect=[RuntimeError("synthetic provider failure"), "recovered reply"],
        ):
            failed_status, _, failed_payload = self.post("first attempt", cookie)
            recovered_status, _, recovered_payload = self.post("retry", cookie)
        self.assertEqual(failed_status, 503)
        self.assertNotIn("synthetic provider failure", failed_payload["error"])
        self.assertEqual(recovered_status, 200)
        self.assertEqual(recovered_payload["reply"], "recovered reply")
        self.assertEqual(len(LoadConversation.instances), 1)


if __name__ == "__main__":
    unittest.main()
