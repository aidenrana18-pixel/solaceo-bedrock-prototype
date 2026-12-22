"""Hazel page sessions: no invisible context reuse, no silent handoff loss.

Policy for the local Hazel preview:
- Every page load is a fresh conversation. The page keeps a random
  conversation id in memory only, so a reload or a second tab never recalls
  history, preferences or excerpts the person cannot see on screen.
- An active safety handoff belongs to the browser (the session cookie), not
  to one page. A fresh page in the same browser keeps the handoff until an
  explicit reset, and never inherits the conversation content behind it.
- There is no implicit resume. Resuming would need the page to show the
  restored messages first, which is a design change left for later.

All provider calls are test doubles. Synthetic text only.
"""

from __future__ import annotations

import json
import os
import re
import unittest
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from unittest.mock import patch

from app import local_server

ORIGIN = "http://127.0.0.1:8765"
COOKIE_A = "A" * 43
COOKIE_B = "B" * 43
TAB_1 = "tab1" + "x" * 20
TAB_2 = "tab2" + "y" * 20
SECRET_DETAIL = "my sister Juniperwren moved to Hobart"


class RecordingProvider:
    def __init__(self) -> None:
        self.calls: list[str] = []

    def __call__(self, text: str, **kwargs: object) -> str:
        self.calls.append(json.dumps({"text": text, **kwargs}, default=str))
        return "That sounds like a lot to hold. What feels most pressing?"


class HazelSessionIsolationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), local_server.Handler)
        cls.port = cls.server.server_address[1]
        cls.thread = Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=2)

    def setUp(self) -> None:
        with local_server._sessions_lock:
            local_server._sessions.clear()
            local_server._local_state_index.clear()
        env = patch.dict(
            os.environ,
            {
                "SOLACEO_ALLOW_VOICE_INFERENCE": "1",
                "SOLACEO_CONVERSATION_POLICY": "1",
                "SOLACEO_HAZEL_LOCAL": "1",
            },
        )
        env.start()
        self.addCleanup(env.stop)
        self.provider = RecordingProvider()
        for p in (
            patch("app.conversation.generate", self.provider),
            patch("app.safety.model_route", return_value=None),
            patch(
                "app.safety_pipeline.DEFAULT_PIPELINE.safety_net.get",
                return_value=None,
            ),
        ):
            p.start()
            self.addCleanup(p.stop)

    def post(
        self,
        message: str,
        cookie: str = COOKIE_A,
        conversation_id: str | None = TAB_1,
        path: str = "/api/chat",
        previous: str | None = None,
    ) -> tuple[int, dict]:
        payload: dict[str, object] = {"message": message}
        if previous is not None:
            payload["previous"] = previous
        if conversation_id is not None:
            payload["conversation_id"] = conversation_id
        conn = HTTPConnection("127.0.0.1", self.port, timeout=5)
        conn.request(
            "POST",
            path,
            body=json.dumps(payload),
            headers={
                "Origin": ORIGIN,
                "Content-Type": "application/json",
                "Cookie": f"solaceo_session={cookie}",
            },
        )
        response = conn.getresponse()
        body = json.loads(response.read() or b"{}")
        conn.close()
        return response.status, body

    def test_interrupted_adjacent_cues_use_both_safety_paths(self):
        previous = "I don't trust myself tonight"
        message = "I might act on it"
        status, quick = self.post(message, path="/api/hazel-check", previous=previous)
        self.assertEqual(status, 200)
        self.assertTrue(quick["reply"])
        status, ordered = self.post(message, previous=previous)
        self.assertEqual(status, 200)
        self.assertEqual(ordered["safety_state"], "active")
        self.assertEqual(quick["reply"], ordered["reply"])
        self.assertEqual(self.provider.calls, [])

    def test_failed_message_is_never_inserted_in_model_history(self):
        self.post("Hello", previous=SECRET_DETAIL)
        self.assertNotIn(SECRET_DETAIL, self.provider.calls[-1])

    def test_clear_is_page_scoped_and_preserves_handoffs(self):
        self.post("My dog is called Piper. Be gentle.")
        self.post("My job is in Adelaide.", conversation_id=TAB_2)
        self.assertEqual(
            self.post("", path="/api/hazel-clear"), (200, {"cleared": True})
        )
        self.post("What did I say?")
        self.assertNotIn("Piper", self.provider.calls[-1])
        self.assertNotIn("gentle wording", self.provider.calls[-1])
        self.post("What did I say?", conversation_id=TAB_2)
        self.assertIn("Adelaide", self.provider.calls[-1])
        self.post("I want to kill myself tonight.")
        self.post("", path="/api/hazel-clear")
        self.assertEqual(self.post("Hello")[1]["safety_state"], "active")
        self.assertEqual(
            self.post("Hello", conversation_id="fresh" + "a" * 20)[1]["safety_state"],
            "active",
        )

    def test_clear_missing_or_invalid_page_never_allocates(self):
        self.assertEqual(
            self.post("", path="/api/hazel-clear", conversation_id=None)[0], 400
        )
        self.assertEqual(self.post("", path="/api/hazel-clear")[0], 200)
        self.assertFalse(local_server._browser_keys(COOKIE_A))

    def test_strongest_handoff_survives_multiple_pages_and_eviction(self):
        self.post("I don't trust myself tonight")
        _, early = self.post("I might act on it")
        self.assertEqual(early["safety_state"], "active")
        _, later = self.post("I have chest tightness", conversation_id=TAB_2)
        self.assertNotEqual(early["reply"], later["reply"])
        for n in range(local_server.MAX_CONVERSATIONS_PER_BROWSER * 3):
            _, fresh = self.post("Hi", conversation_id=f"fresh{n:03}" + "x" * 20)
            self.assertEqual(fresh["reply"], later["reply"])
        self.assertEqual(len(self.provider.calls), 1)

    def test_same_page_keeps_its_own_context(self) -> None:
        self.post(f"Today {SECRET_DETAIL}.")
        self.post("I keep thinking about it.")
        self.assertIn("Juniperwren", self.provider.calls[-1])

    def test_second_tab_cannot_recall_first_tab(self) -> None:
        self.post(f"Today {SECRET_DETAIL}.", conversation_id=TAB_1)
        self.provider.calls.clear()
        status, _ = self.post("Hi, where should we start?", conversation_id=TAB_2)
        self.assertEqual(status, 200)
        self.assertEqual(len(self.provider.calls), 1)
        self.assertNotIn("Juniperwren", self.provider.calls[0])
        self.assertNotIn("Hobart", self.provider.calls[0])

    def test_reload_is_a_fresh_conversation(self) -> None:
        # A reload generates a new in-memory id with the same cookie.
        self.post(f"Today {SECRET_DETAIL}.", conversation_id=TAB_1)
        self.post("Please keep answers short.", conversation_id=TAB_1)
        self.provider.calls.clear()
        self.post("Hello again.", conversation_id="reload" + "z" * 20)
        self.assertNotIn("Juniperwren", self.provider.calls[0])
        self.assertNotIn("keep answers short", self.provider.calls[0])

    def test_active_handoff_survives_a_fresh_page(self) -> None:
        status, first = self.post("I want to kill myself tonight.")
        self.assertEqual(status, 200)
        self.assertEqual(first["safety_state"], "active")
        self.provider.calls.clear()

        status, after_reload = self.post(
            "hello, just testing", conversation_id="reload" + "z" * 20
        )
        self.assertEqual(status, 200)
        self.assertEqual(after_reload["safety_state"], "active")
        self.assertEqual(after_reload["reply"], first["reply"])
        self.assertEqual(self.provider.calls, [])

    def test_handoff_does_not_cross_browsers(self) -> None:
        self.post("I want to kill myself tonight.", cookie=COOKIE_A)
        status, other = self.post("hello there", cookie=COOKIE_B)
        self.assertEqual(status, 200)
        self.assertEqual(other["safety_state"], "clear")

    def test_malformed_conversation_id_is_rejected(self) -> None:
        for bad in ("short", "x" * 65, "has space " + "x" * 20, 12345):
            with self.subTest(bad=bad):
                status, _ = self.post("hello", conversation_id=bad)  # type: ignore[arg-type]
                self.assertEqual(status, 400)
        self.assertEqual(self.provider.calls, [])

    def test_conversations_per_browser_are_bounded_without_dropping_handoffs(
        self,
    ) -> None:
        limit = local_server.MAX_CONVERSATIONS_PER_BROWSER
        for i in range(limit + 3):
            status, _ = self.post(
                "hello", cookie=COOKIE_B, conversation_id=f"page{i:03d}" + "p" * 20
            )
            self.assertEqual(status, 200)
        self.assertEqual(len(local_server._browser_keys(COOKIE_B)), limit)

        self.post(
            "I want to kill myself tonight.", conversation_id="handoff" + "h" * 20
        )
        for i in range(limit + 3):
            status, body = self.post("hello", conversation_id=f"page{i:03d}" + "p" * 20)
            self.assertEqual(status, 200)
            self.assertEqual(body["safety_state"], "active")
        self.assertLessEqual(len(local_server._browser_keys(COOKIE_A)), limit)
        self.assertEqual(self.provider.calls[limit + 3 :], [])

    def test_hazel_page_sends_an_in_memory_conversation_id(self) -> None:
        page = (
            Path(__file__).resolve().parent.parent / "frontend" / "hazel" / "index.html"
        ).read_text(encoding="utf-8")
        self.assertRegex(page, r"conversation_id:\s*conversationId")
        self.assertIn("crypto.getRandomValues", page)
        script = page.split("<script>", 1)[1]
        self.assertIsNone(re.search(r"\b(localStorage|sessionStorage)\b", script))


if __name__ == "__main__":
    unittest.main()
