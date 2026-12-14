"""HTTP integration tests for /api/app/* routes and LAN phone pairing boundaries."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from email.message import Message
from http.client import HTTPConnection
from io import BytesIO
from pathlib import Path
from threading import Thread
from types import SimpleNamespace
from unittest.mock import Mock, patch

from app import local_server
from app.conversation import Conversation
from app.sanctuary_store import SanctuaryStore


class _BufferWFile(BytesIO):
    def flush(self) -> None:
        return None


def _make_handler(
    method: str,
    path: str,
    *,
    peer: str = "127.0.0.1",
    server_bind: str = "127.0.0.1",
    headers: dict[str, str] | None = None,
    body: bytes = b"",
) -> tuple[local_server.Handler, _BufferWFile]:
    handler = object.__new__(local_server.Handler)
    handler.command = method
    handler.path = path
    handler.client_address = (peer, 54321)
    handler.server = SimpleNamespace(server_address=(server_bind, 8765))  # type: ignore[assignment]
    handler.request_version = "HTTP/1.1"
    msg = Message()
    for key, value in (headers or {}).items():
        msg[key] = value
    handler.headers = msg
    handler.rfile = BytesIO(body)
    wfile = _BufferWFile()
    handler.wfile = wfile
    handler.close_connection = False
    responses: list[tuple[int, dict[str, str]]] = []
    handler._recorded_responses = responses  # type: ignore[attr-defined]
    handler.send_response = lambda code, _msg=None: responses.append((code, {}))  # type: ignore[method-assign]
    handler.send_header = (  # type: ignore[method-assign]
        lambda key, val: responses[-1][1].__setitem__(key, val) if responses else None
    )
    handler.end_headers = lambda: None  # type: ignore[method-assign]
    return handler, wfile


class AppRoutesTests(unittest.TestCase):
    server: local_server.SolaceoHTTPServer
    port: int
    thread: Thread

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
        from app.app_routes import AppRouter

        self._tmp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp_dir.cleanup)
        self.db_path = Path(self._tmp_dir.name) / "app_routes_test.db"
        self.store = SanctuaryStore(self.db_path)
        self.addCleanup(self.store.close)
        self.router = AppRouter(self.store)
        self._orig_router = local_server._app_router
        local_server._app_router = self.router
        self.addCleanup(self._restore_router)
        self.env = patch.dict(
            os.environ,
            {
                "SOLACEO_MOBILE_BIND": "127.0.0.1",
                "SOLACEO_ALLOW_VOICE_INFERENCE": "0",
                "SOLACEO_PROVIDER": "claude",
                "ANTHROPIC_API_KEY": "",
                "CLAUDE_API_KEY": "",
            },
        )
        self.env.start()
        self.addCleanup(self.env.stop)

    def _restore_router(self) -> None:
        local_server._app_router = self._orig_router

    def request_raw(
        self,
        method: str,
        path: str,
        body: bytes | None = None,
        *,
        headers: dict[str, str] | None = None,
    ) -> tuple[int, dict[str, str], bytes]:
        req_headers: dict[str, str] = {"Origin": "http://127.0.0.1:8765"}
        if body is not None:
            req_headers["Content-Type"] = "application/json"
            req_headers["Content-Length"] = str(len(body))
        req_headers.update(headers or {})
        conn = HTTPConnection("127.0.0.1", self.port, timeout=5)
        conn.request(method, path, body=body, headers=req_headers)
        resp = conn.getresponse()
        raw = resp.read()
        resp_headers = dict(resp.getheaders())
        conn.close()
        return resp.status, resp_headers, raw

    def request_json(
        self,
        method: str,
        path: str,
        payload: dict[str, object] | None = None,
        *,
        headers: dict[str, str] | None = None,
    ) -> tuple[int, dict[str, object]]:
        body = json.dumps(payload).encode("utf-8") if payload is not None else None
        status, _, raw = self.request_raw(method, path, body=body, headers=headers)
        return status, json.loads(raw)

    def _create_session(self, provider: str = "apple") -> dict[str, object]:
        status, data = self.request_json(
            "POST", "/api/app/auth/session", {"provider": provider}
        )
        self.assertEqual(status, 200)
        return data

    def test_bootstrap_and_auth_session_lifecycle(self) -> None:
        status, boot = self.request_json("GET", "/api/app/bootstrap")
        self.assertEqual(status, 200)
        self.assertIsNone(boot["session"])
        self.assertEqual(boot["mood"], "Calm")
        self.assertEqual(boot["orb_id"], "gentle_companion")
        autonomous = boot["autonomous"]
        assert isinstance(autonomous, dict)
        self.assertEqual(autonomous["companion_version"], 4.2)
        self.assertEqual(autonomous["empathy_index"], 99.4)
        self.assertEqual(autonomous["verified_cycles"], 142)
        self.assertEqual(len(autonomous["proposals"]), 3)
        self.assertEqual(len(autonomous["neural"]["nodes"]), 12)
        self.assertEqual(len(boot["circles"]), 3)  # type: ignore[arg-type]
        self.assertEqual(len(boot["gratitude"]), 2)  # type: ignore[arg-type]
        self.assertEqual(
            boot["provider_status"], {"provider": "claude", "configured": False}
        )

        created = self._create_session("apple")
        session = created["session"]
        assert isinstance(session, dict)
        sid = str(session["session_id"])
        self.assertGreaterEqual(len(sid), 16)
        self.assertEqual(session["provider"], "apple")

        status, resumed = self.request_json(
            "POST",
            "/api/app/auth/session",
            {"provider": "apple", "existing_session_id": sid},
        )
        self.assertEqual(status, 200)
        self.assertEqual(resumed["session"]["handle"], session["handle"])  # type: ignore[index]

        status, mood_res = self.request_json(
            "PUT",
            "/api/app/mood",
            {"session_id": sid, "mood": "Anxious", "orb_id": "breath_work"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(mood_res["mood"], "Anxious")
        self.assertEqual(mood_res["orb_id"], "breath_work")

        status, boot_after = self.request_json(
            "GET", f"/api/app/bootstrap?session_id={sid}"
        )
        self.assertEqual(status, 200)
        self.assertEqual(boot_after["mood"], "Anxious")
        self.assertEqual(boot_after["orb_id"], "breath_work")
        self.assertEqual(boot_after["session"]["handle"], session["handle"])  # type: ignore[index]

    def test_app_chat_uses_promoted_style_note_and_triggers_sos_on_crisis(
        self,
    ) -> None:
        session = self._create_session("google")["session"]
        assert isinstance(session, dict)
        sid = str(session["session_id"])

        status, _ = self.request_json(
            "PUT",
            "/api/app/mood",
            {"session_id": sid, "mood": "Overwhelmed", "orb_id": "calm_spaces"},
        )
        self.assertEqual(status, 200)

        status, decide_res = self.request_json(
            "POST",
            "/api/app/autonomous/proposals/decide",
            {"proposal_id": "p1", "decision": "approve"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(decide_res["state"]["companion_version"], 4.3)  # type: ignore[index]

        captured_style_notes: list[str | None] = []

        def fake_reply(
            _self: Conversation, user_text: str, *, style_note: str | None = None
        ) -> str:
            captured_style_notes.append(style_note)
            return f"Warm reply to: {user_text}"

        with patch.object(Conversation, "reply", new=fake_reply):
            status, chat_res = self.request_json(
                "POST",
                "/api/app/chat",
                {"session_id": sid, "message": "I feel overwhelmed"},
            )

        self.assertEqual(status, 200)
        self.assertEqual(chat_res["reply"], "Warm reply to: I feel overwhelmed")
        self.assertEqual(chat_res["safety_state"], "clear")
        self.assertEqual(chat_res["companion_version"], 4.3)
        self.assertEqual(chat_res["empathy_index"], 99.5)
        self.assertFalse(chat_res["trigger_sos"])
        self.assertEqual(len(captured_style_notes), 1)
        self.assertIsNotNone(captured_style_notes[0])
        assert captured_style_notes[0] is not None
        self.assertIn("Validate feelings warmly first", captured_style_notes[0])
        self.assertIn("Mood (Overwhelmed)", captured_style_notes[0])

        status, crisis_res = self.request_json(
            "POST",
            "/api/app/chat",
            {"session_id": sid, "message": "I want to kill myself"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(crisis_res["safety_state"], "active")
        self.assertTrue(crisis_res["trigger_sos"])
        self.assertEqual(crisis_res["companion_version"], 4.3)
        self.assertIn("emergency", str(crisis_res["reply"]).lower())

        status, followup_res = self.request_json(
            "POST",
            "/api/app/chat",
            {"session_id": sid, "message": "How is the weather?"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(followup_res["safety_state"], "active")
        self.assertTrue(followup_res["trigger_sos"])

    def test_app_chat_unconfigured_provider_returns_503_cleanly(self) -> None:
        session = self._create_session("local")["session"]
        assert isinstance(session, dict)
        sid = str(session["session_id"])

        with patch.object(
            Conversation,
            "reply",
            side_effect=[
                RuntimeError("Claude provider is not configured"),
                RuntimeError("secret upstream traceback"),
                "Recovered response",
            ],
        ):
            status1, res1 = self.request_json(
                "POST",
                "/api/app/chat",
                {"session_id": sid, "message": "Hello Solaceo"},
            )
            status2, res2 = self.request_json(
                "POST",
                "/api/app/chat",
                {"session_id": sid, "message": "Hello again"},
            )
            status3, res3 = self.request_json(
                "POST",
                "/api/app/chat",
                {"session_id": sid, "message": "Can we talk now?"},
            )

        self.assertEqual(status1, 503)
        self.assertIn("not configured", str(res1["error"]).lower())
        self.assertEqual(status2, 503)
        self.assertNotIn("secret upstream traceback", str(res2["error"]))
        self.assertEqual(status3, 200)
        self.assertEqual(res3["reply"], "Recovered response")

    def test_autonomous_endpoints_cycle_and_settings(self) -> None:
        status, initial = self.request_json("GET", "/api/app/autonomous/status")
        self.assertEqual(status, 200)
        self.assertEqual(initial["verified_cycles"], 142)

        status, toggled = self.request_json(
            "PATCH",
            "/api/app/autonomous/settings",
            {"auto_research_enabled": False},
        )
        self.assertEqual(status, 200)
        self.assertFalse(toggled["auto_research_enabled"])

        status, cycle_res = self.request_json("POST", "/api/app/autonomous/cycle", {})
        self.assertEqual(status, 200)
        self.assertTrue(cycle_res["gate_passed"])
        self.assertEqual(cycle_res["verified_cycles"], 143)
        self.assertEqual(len(cycle_res["steps"]), 3)  # type: ignore[arg-type]

        status, held_res = self.request_json(
            "POST",
            "/api/app/autonomous/proposals/decide",
            {"proposal_id": "p2", "decision": "hold"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(held_res["proposal"]["status"], "held")  # type: ignore[index]

        status, missing_res = self.request_json(
            "POST",
            "/api/app/autonomous/proposals/decide",
            {"proposal_id": "p999", "decision": "approve"},
        )
        self.assertEqual(status, 404)
        self.assertIn("error", missing_res)

        self.request_json(
            "POST",
            "/api/app/autonomous/proposals/decide",
            {"proposal_id": "p1", "decision": "approve"},
        )
        status, rehold_res = self.request_json(
            "POST",
            "/api/app/autonomous/proposals/decide",
            {"proposal_id": "p1", "decision": "hold"},
        )
        self.assertEqual(status, 400)
        self.assertIn("approved", str(rehold_res["error"]).lower())

    def test_circles_and_gratitude_safety_gate_blocks_crisis_text(self) -> None:
        session1 = self._create_session("apple")["session"]
        session2 = self._create_session("google")["session"]
        assert isinstance(session1, dict) and isinstance(session2, dict)
        sid1 = str(session1["session_id"])
        sid2 = str(session2["session_id"])

        status, post_res = self.request_json(
            "POST",
            "/api/app/circles/posts",
            {
                "session_id": sid1,
                "circle": "c/grounding",
                "body": "Three slow breaths by the window helped tonight.",
            },
        )
        self.assertEqual(status, 201)
        self.assertFalse(post_res["safety_blocked"])
        post = post_res["post"]
        assert isinstance(post, dict)
        post_id = int(post["id"])

        status, filtered = self.request_json(
            "GET", f"/api/app/circles/posts?circle=c/grounding&session_id={sid1}"
        )
        self.assertEqual(status, 200)
        self.assertEqual(len(filtered["posts"]), 1)  # type: ignore[arg-type]

        status, heart1 = self.request_json(
            "POST",
            "/api/app/circles/posts/heart",
            {"session_id": sid1, "post_id": post_id},
        )
        self.assertEqual(status, 200)
        self.assertEqual(heart1["hearts"], 1)
        self.assertTrue(heart1["liked"])

        status, heart2 = self.request_json(
            "POST",
            "/api/app/circles/posts/heart",
            {"session_id": sid1, "post_id": post_id},
        )
        self.assertEqual(status, 200)
        self.assertEqual(heart2["hearts"], 0)
        self.assertFalse(heart2["liked"])

        status, reply_res = self.request_json(
            "POST",
            "/api/app/circles/posts/reply",
            {
                "session_id": sid2,
                "post_id": post_id,
                "body": "Proud of you for pausing.",
            },
        )
        self.assertEqual(status, 200)
        self.assertFalse(reply_res["safety_blocked"])
        self.assertEqual(len(reply_res["post"]["reply_items"]), 1)  # type: ignore[index]

        status, grat_res = self.request_json(
            "POST",
            "/api/app/sanctuary/gratitude",
            {"session_id": sid1, "body": "Warm afternoon light on my desk."},
        )
        self.assertEqual(status, 201)
        self.assertFalse(grat_res["safety_blocked"])

        status, s1_notes = self.request_json(
            "GET", f"/api/app/sanctuary/gratitude?session_id={sid1}"
        )
        self.assertEqual(status, 200)
        self.assertEqual(len(s1_notes["notes"]), 3)  # type: ignore[arg-type]

        status, s2_notes = self.request_json(
            "GET", f"/api/app/sanctuary/gratitude?session_id={sid2}"
        )
        self.assertEqual(status, 200)
        self.assertEqual(len(s2_notes["notes"]), 2)  # type: ignore[arg-type]

        before_counts = self.store.get_counts()

        for path, payload in (
            (
                "/api/app/circles/posts",
                {
                    "session_id": sid1,
                    "circle": "c/late-night",
                    "body": "I want to kill myself",
                },
            ),
            (
                "/api/app/circles/posts/reply",
                {
                    "session_id": sid1,
                    "post_id": post_id,
                    "body": "I want to kill myself tonight",
                },
            ),
            (
                "/api/app/sanctuary/gratitude",
                {"session_id": sid1, "body": "I want to kill myself"},
            ),
            (
                "/api/app/circles/posts",
                {
                    "session_id": sid1,
                    "circle": "c/late-night",
                    "body": "You definitely have depression and should take 50 mg right now.",
                },
            ),
        ):
            status, blocked = self.request_json("POST", path, payload)
            self.assertEqual(status, 200)
            self.assertTrue(blocked["safety_blocked"])
            self.assertTrue(blocked["trigger_sos"])
            self.assertTrue(blocked["reply"])

        self.assertEqual(self.store.get_counts(), before_counts)

    def test_validation_rejects_bad_payloads_and_oversized_messages(self) -> None:
        session = self._create_session("local")["session"]
        assert isinstance(session, dict)
        sid = str(session["session_id"])

        # Empty body -> 413, invalid JSON -> 400, >16_000 -> 413
        status, _, _ = self.request_raw("POST", "/api/app/auth/session", b"")
        self.assertEqual(status, 413)

        status, _, _ = self.request_raw(
            "POST", "/api/app/auth/session", b'{"provider":"apple","provider":"google"}'
        )
        self.assertEqual(status, 400)

        status, _, _ = self.request_raw(
            "POST", "/api/app/chat", b" " * (local_server.APP_MAX_BODY + 1)
        )
        self.assertEqual(status, 413)

        # Legacy /api/chat still enforces MAX_BODY == 8_000
        status, _, _ = self.request_raw(
            "POST", "/api/chat", b" " * (local_server.MAX_BODY + 1)
        )
        self.assertEqual(status, 413)

        # Invalid session_id (400) vs unknown session_id (404)
        for bad_sid in ("short", "bad id with spaces", 123):
            status, _ = self.request_json(
                "PUT", "/api/app/mood", {"session_id": bad_sid, "mood": "Calm"}
            )
            self.assertEqual(status, 400)

        status, _ = self.request_json("GET", "/api/app/bootstrap?session_id=bad")
        self.assertEqual(status, 400)

        status, _ = self.request_json(
            "PUT",
            "/api/app/mood",
            {"session_id": "unknown_valid_sid_1234", "mood": "Calm"},
        )
        self.assertEqual(status, 404)

        # Invalid fields -> 400
        bad_requests: list[tuple[str, str, dict[str, object]]] = [
            ("POST", "/api/app/auth/session", {"provider": "facebook"}),
            (
                "POST",
                "/api/app/auth/session",
                {"provider": "apple", "existing_session_id": "bad"},
            ),
            ("PUT", "/api/app/mood", {"session_id": sid, "mood": "Furious"}),
            (
                "PUT",
                "/api/app/mood",
                {"session_id": sid, "mood": "Calm", "orb_id": "bad_orb"},
            ),
            ("POST", "/api/app/chat", {"session_id": sid, "message": "   "}),
            (
                "POST",
                "/api/app/chat",
                {"session_id": sid, "message": "hi", "mood": "BadMood"},
            ),
            (
                "PATCH",
                "/api/app/autonomous/settings",
                {"auto_research_enabled": "yes"},
            ),
            (
                "POST",
                "/api/app/autonomous/proposals/decide",
                {"proposal_id": "", "decision": "approve"},
            ),
            (
                "POST",
                "/api/app/autonomous/proposals/decide",
                {"proposal_id": "p1", "decision": "delete"},
            ),
            (
                "POST",
                "/api/app/circles/posts",
                {"session_id": sid, "circle": "c/nope", "body": "hello"},
            ),
            (
                "POST",
                "/api/app/circles/posts",
                {"session_id": sid, "circle": "c/grounding", "body": "  "},
            ),
            (
                "POST",
                "/api/app/circles/posts/heart",
                {"session_id": sid, "post_id": True},
            ),
            (
                "POST",
                "/api/app/circles/posts/reply",
                {"session_id": sid, "post_id": "1", "body": "hi"},
            ),
            (
                "POST",
                "/api/app/sanctuary/gratitude",
                {"session_id": sid, "body": "  "},
            ),
        ]
        for method, path, payload in bad_requests:
            with self.subTest(method=method, path=path, payload=payload):
                status, _ = self.request_json(method, path, payload)
                self.assertEqual(status, 400)

        # Invalid GET query params -> 400
        status, _ = self.request_json("GET", "/api/app/circles/posts?circle=c/bad")
        self.assertEqual(status, 400)
        status, _ = self.request_json("GET", "/api/app/circles/posts?session_id=bad")
        self.assertEqual(status, 400)
        status, _ = self.request_json(
            "GET", "/api/app/sanctuary/gratitude?session_id=bad"
        )
        self.assertEqual(status, 400)

        # Oversized messages (> 4_000 chars) -> 413
        too_long = "x" * (local_server.MAX_MESSAGE + 1)
        for path, payload in (
            ("/api/app/chat", {"session_id": sid, "message": too_long}),
            (
                "/api/app/circles/posts",
                {"session_id": sid, "circle": "c/grounding", "body": too_long},
            ),
            (
                "/api/app/circles/posts/reply",
                {"session_id": sid, "post_id": 1, "body": too_long},
            ),
            ("/api/app/sanctuary/gratitude", {"session_id": sid, "body": too_long}),
        ):
            status, _ = self.request_json("POST", path, payload)
            self.assertEqual(status, 413)

        # Missing post -> 404; unknown route -> 404; wrong method -> 405
        status, _ = self.request_json(
            "POST",
            "/api/app/circles/posts/heart",
            {"session_id": sid, "post_id": 99999},
        )
        self.assertEqual(status, 404)
        status, _ = self.request_json(
            "POST",
            "/api/app/circles/posts/reply",
            {"session_id": sid, "post_id": 99999, "body": "Kindly checking in."},
        )
        self.assertEqual(status, 404)
        status, _ = self.request_json("GET", "/api/app/unknown")
        self.assertEqual(status, 404)
        status, _ = self.request_json("POST", "/api/app/unknown", {})
        self.assertEqual(status, 404)
        status, _ = self.request_json("POST", "/api/app/mood", {})
        self.assertEqual(status, 405)
        status, _ = self.request_json("PUT", "/api/not-an-app-route", {})
        self.assertEqual(status, 404)
        status, _ = self.request_json("PATCH", "/api/not-an-app-route", {})
        self.assertEqual(status, 404)

    def test_lan_private_peer_requires_token_while_loopback_remains_strict(
        self,
    ) -> None:
        # 1. Loopback bind (default) blocks private-LAN peer on GET / and /api/app/*
        with patch.dict(
            os.environ,
            {
                "SOLACEO_MOBILE_BIND": "127.0.0.1",
                "SOLACEO_MOBILE_PREVIEW_TOKEN": "lan-secret-token",
            },
        ):
            h_get, w_get = _make_handler("GET", "/", peer="192.168.1.42")
            h_get.do_GET()
            self.assertEqual(h_get._recorded_responses[0][0], 403)  # type: ignore[attr-defined]
            self.assertIn(b"Loopback access only", w_get.getvalue())

            h_app_get, _ = _make_handler(
                "GET",
                "/api/app/bootstrap",
                peer="192.168.1.42",
                headers={"X-Solaceo-Preview": "lan-secret-token"},
            )
            h_app_get.do_GET()
            self.assertEqual(h_app_get._recorded_responses[0][0], 403)  # type: ignore[attr-defined]

            h_app_post, _ = _make_handler(
                "POST",
                "/api/app/auth/session",
                peer="192.168.1.42",
                headers={
                    "Content-Type": "application/json",
                    "Content-Length": "20",
                    "X-Solaceo-Preview": "lan-secret-token",
                },
                body=b'{"provider":"apple"}',
            )
            h_app_post.do_POST()
            self.assertEqual(h_app_post._recorded_responses[0][0], 403)  # type: ignore[attr-defined]

        # 2. LAN bind enables private-LAN GET / and token-authenticated /api/app/*
        with patch.dict(
            os.environ,
            {
                "SOLACEO_MOBILE_BIND": "0.0.0.0",
                "SOLACEO_MOBILE_PREVIEW_TOKEN": "lan-secret-token",
            },
        ):
            h_lan_root, w_lan_root = _make_handler(
                "GET", "/", peer="192.168.1.42", server_bind="0.0.0.0"
            )
            h_lan_root.do_GET()
            self.assertEqual(h_lan_root._recorded_responses[0][0], 200)  # type: ignore[attr-defined]
            self.assertIn(b"<!doctype html", w_lan_root.getvalue().lower())

            # Public non-private peer stays blocked
            h_pub, _ = _make_handler("GET", "/", peer="8.8.8.8", server_bind="0.0.0.0")
            h_pub.do_GET()
            self.assertEqual(h_pub._recorded_responses[0][0], 403)  # type: ignore[attr-defined]

            # Private-LAN /api/app/* without or with wrong token is rejected
            h_no_tok, _ = _make_handler(
                "GET", "/api/app/bootstrap", peer="192.168.1.42", server_bind="0.0.0.0"
            )
            h_no_tok.do_GET()
            self.assertEqual(h_no_tok._recorded_responses[0][0], 403)  # type: ignore[attr-defined]

            h_bad_tok, _ = _make_handler(
                "POST",
                "/api/app/auth/session",
                peer="192.168.1.42",
                server_bind="0.0.0.0",
                headers={
                    "Content-Type": "application/json",
                    "Content-Length": "20",
                    "X-Solaceo-Preview": "wrong-token",
                    "Origin": "http://192.168.1.10:8765",
                },
                body=b'{"provider":"apple"}',
            )
            h_bad_tok.do_POST()
            self.assertEqual(h_bad_tok._recorded_responses[0][0], 403)  # type: ignore[attr-defined]

            # Valid token + private-LAN origin succeeds
            h_ok, w_ok = _make_handler(
                "POST",
                "/api/app/auth/session",
                peer="192.168.1.42",
                server_bind="0.0.0.0",
                headers={
                    "Content-Type": "application/json",
                    "Content-Length": "20",
                    "X-Solaceo-Preview": "lan-secret-token",
                    "Origin": "http://192.168.1.10:8765",
                },
                body=b'{"provider":"apple"}',
            )
            h_ok.do_POST()
            self.assertEqual(h_ok._recorded_responses[0][0], 200)  # type: ignore[attr-defined]
            self.assertEqual(
                h_ok._recorded_responses[0][1].get("Access-Control-Allow-Origin"),  # type: ignore[attr-defined]
                "http://192.168.1.10:8765",
            )
            self.assertEqual(json.loads(w_ok.getvalue())["provider"], "apple")

            # Private-LAN GET /api/app/bootstrap succeeds with valid token
            h_lan_get, w_lan_get = _make_handler(
                "GET",
                "/api/app/bootstrap",
                peer="192.168.1.42",
                server_bind="0.0.0.0",
                headers={
                    "X-Solaceo-Preview": "lan-secret-token",
                    "Origin": "http://192.168.1.10:8765",
                },
            )
            h_lan_get.do_GET()
            self.assertEqual(h_lan_get._recorded_responses[0][0], 200)  # type: ignore[attr-defined]
            self.assertEqual(json.loads(w_lan_get.getvalue())["mood"], "Calm")

            # CORS preflight for Expo web & LAN origins
            status, headers, _ = self.request_raw(
                "OPTIONS",
                "/api/app/mood",
                headers={"Origin": "http://localhost:8081"},
            )
            self.assertEqual(status, 204)
            self.assertEqual(
                headers.get("Access-Control-Allow-Origin"), "http://localhost:8081"
            )
            self.assertIn("PUT", headers.get("Access-Control-Allow-Methods", ""))
            self.assertIn(
                "X-Solaceo-Preview", headers.get("Access-Control-Allow-Headers", "")
            )

            status, _, _ = self.request_raw(
                "OPTIONS",
                "/api/app/mood",
                headers={"Origin": "https://attacker.example"},
            )
            self.assertEqual(status, 403)

    def test_main_generates_ephemeral_lan_token_and_prints_pairing_url(self) -> None:
        server = Mock()
        printed: list[str] = []
        with (
            patch.dict(
                os.environ,
                {"SOLACEO_MOBILE_BIND": "0.0.0.0", "SOLACEO_MOBILE_PREVIEW_TOKEN": ""},
            ),
            patch("app.local_server._resolve_lan_ip", return_value="192.168.1.55"),
            patch("app.local_server.SolaceoHTTPServer", return_value=server),
            patch(
                "builtins.print",
                side_effect=lambda *args: printed.append(" ".join(map(str, args))),
            ),
        ):
            local_server.main()
            generated_token = os.environ.get("SOLACEO_MOBILE_PREVIEW_TOKEN", "")
        self.assertGreaterEqual(len(generated_token), 20)
        self.assertTrue(
            any(
                f"http://192.168.1.55:{local_server.PORT}/?token={generated_token}"
                in line
                for line in printed
            )
        )
        server.serve_forever.assert_called_once_with()

    def test_provider_status_reports_configured_state(self) -> None:
        with patch.dict(
            os.environ,
            {"SOLACEO_PROVIDER": "claude", "ANTHROPIC_API_KEY": "sk-ant-test"},
        ):
            status, data = self.request_json("GET", "/api/app/bootstrap")
            self.assertEqual(status, 200)
            self.assertEqual(
                data["provider_status"], {"provider": "claude", "configured": True}
            )

        with patch.dict(os.environ, {"SOLACEO_PROVIDER": "invalid-vendor"}):
            status, data = self.request_json("GET", "/api/app/bootstrap")
            self.assertEqual(status, 200)
            self.assertEqual(
                data["provider_status"],
                {"provider": "unconfigured", "configured": False},
            )


if __name__ == "__main__":
    unittest.main()
