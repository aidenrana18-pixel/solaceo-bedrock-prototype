"""Loopback-only local API for Solaceo's transcript-confirmed voice research preview.

Voice requests send only user-reviewed text through the ordinary conversation
pipeline. Generated speech is synthesized locally from the guarded text reply.
Raw microphone audio is not forwarded to the model provider.
"""

from __future__ import annotations

import ipaddress
import json
import mimetypes
import os
import secrets
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import RLock
from typing import Any
from urllib.parse import urlparse

from .conversation import Conversation
from .input_validation import normalize_message
from .local_state import LocalStateCapacityError, LocalStateIndex
from .request_validation import RequestValidationError, decode_request_body
from .safety_pipeline import DEFAULT_PIPELINE
from .safety_state import SafetyState

HOST = "127.0.0.1"
PORT = 8765
SESSION_COOKIE = "solaceo_session"
MAX_BODY = 8_000
MAX_MESSAGE = 4_000
ALLOWED_BROWSER_ORIGINS = frozenset(
    {
        "http://127.0.0.1:8765",
        "http://localhost:8765",
    }
)
MOBILE_CHAT_PATHS = frozenset(
    {"/api/mobile-chat", "/api/mobile-chat-stream", "/api/mobile-reset"}
)
MOBILE_VOICE_PATHS = frozenset(
    {
        "/api/mobile-voice-precheck",
        "/api/mobile-voice-output-check",
        "/api/mobile-voice-reset",
    }
)
MOBILE_PATHS = MOBILE_CHAT_PATHS | MOBILE_VOICE_PATHS
VOICE_PRECHECK_PATHS = frozenset({"/api/voice-precheck", "/api/mobile-voice-precheck"})
VOICE_OUTPUT_PATHS = frozenset(
    {"/api/voice-output-check", "/api/mobile-voice-output-check"}
)
ALLOWED_POST_PATHS = (
    frozenset(
        {
            "/api/chat",
            "/api/hazel-check",
            "/api/hazel-clear",
            "/api/chat-stream",
            "/api/voice-turn",
            "/api/voice-reset",
            "/api/voice-precheck",
            "/api/voice-output-check",
        }
    )
    | MOBILE_PATHS
)


def _allowed_browser_origin(origin: str | None) -> bool:
    return isinstance(origin, str) and origin in ALLOWED_BROWSER_ORIGINS


def _read_session_cookie(cookie_header: str) -> str | None:
    matches = []
    for part in (cookie_header or "").split(";"):
        name, separator, value = part.strip().partition("=")
        if separator and name == SESSION_COOKIE:
            matches.append(value)
    if len(matches) > 1:
        raise ValueError("Duplicate session cookies")
    if not matches:
        return None
    token = matches[0]
    if len(token) != 43 or any(
        char not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_"
        for char in token
    ):
        raise ValueError("Malformed session cookie")
    return token


_sessions: dict[str, Conversation] = {}
_sessions_lock = RLock()
_voice_history: dict[str, deque[str]] = {}
_voice_safety: dict[str, SafetyState] = {}
_mobile_sessions: dict[str, Conversation] = {}
_local_state_index = LocalStateIndex(idle_ttl=900, absolute_ttl=7200, max_entries=120)


def _drop_local_maps(key: str) -> None:
    _sessions.pop(key, None)
    _voice_history.pop(key, None)
    _voice_safety.pop(key, None)
    _mobile_sessions.pop(key, None)


def _forget_local_state(key: str) -> None:
    _drop_local_maps(key)
    _local_state_index.remove(key)


def _safe_sse_frames(answer: str, safety_state: str) -> bytes:
    if safety_state == "active":
        events = [{"type": "done", "text": answer, "safety_state": safety_state}]
    else:
        events = [
            {"type": "delta", "text": chunk}
            for chunk in DEFAULT_PIPELINE.safe_chunks(answer)
        ]
        events.append({"type": "done", "text": answer, "safety_state": safety_state})
    return b"".join(
        f"data: {json.dumps(event, ensure_ascii=False)}\n\n".encode()
        for event in events
    )


def _reset_mobile_voice_session(session_id: str) -> None:
    if (
        not isinstance(session_id, str)
        or len(session_id) != 43
        or not session_id.replace("-", "").replace("_", "").isalnum()
    ):
        raise ValueError("A valid temporary voice session is required.")
    with _sessions_lock:
        _forget_local_state(session_id)


def _touch_local_state(key: str) -> None:
    expired = _local_state_index.touch(key)
    for expired_key in expired:
        # touch() may already have re-created the current key after expiry.
        _drop_local_maps(expired_key)


MAX_CONVERSATIONS_PER_BROWSER = 8
CONVERSATION_PATHS = frozenset({"/api/chat", "/api/chat-stream"})


def _conversation_key(token: str, conversation_id: object) -> str | None:
    """Key a page's conversation under its browser cookie.

    A page sends a random id it keeps only in memory, so a reload or a second
    tab is always a fresh conversation. Pages that send no id keep the older
    cookie-only conversation. None means the id is invalid.
    """
    if (
        not isinstance(conversation_id, str)
        or not 16 <= len(conversation_id) <= 64
        or not conversation_id.replace("-", "").replace("_", "").isalnum()
        or not conversation_id.isascii()
    ):
        return None
    return f"{token}.{conversation_id}"


def _browser_keys(token: str) -> list[str]:
    # Cookie tokens are URL-safe base64, so "." never occurs inside one.
    return [key for key in _sessions if key == token or key.startswith(token + ".")]


def _make_room_for_browser(token: str) -> None:
    keys = _browser_keys(token)
    while len(keys) >= MAX_CONVERSATIONS_PER_BROWSER:
        # Oldest clear conversation first. An active handoff may be evicted only
        # while another conversation in this browser still holds one.
        active = [k for k in keys if _sessions[k].safety_status == "active"]
        clear = [k for k in keys if k not in active]
        victim = clear[0] if clear else active[0]
        _forget_local_state(victim)
        keys.remove(victim)


def _session(key: str, browser: str | None = None) -> Conversation:
    with _sessions_lock:
        try:
            _touch_local_state(key)
        except LocalStateCapacityError as exc:
            raise RuntimeError("Local session capacity reached") from exc
        if key not in _sessions:
            conversation = Conversation()
            if browser is not None:
                # Merge active routes by existing safety priority before eviction.
                # A newer, higher-priority handoff must survive tab churn.
                for other in _browser_keys(browser):
                    conversation.inherit_safety(_sessions[other])
                _make_room_for_browser(browser)
            if len(_sessions) >= 100:
                _forget_local_state(key)
                raise RuntimeError("Local session capacity reached")
            _sessions[key] = conversation
        return _sessions[key]


class SolaceoHTTPServer(ThreadingHTTPServer):
    """Threaded local server with a bounded burst-accept backlog."""

    request_queue_size = 64


class Handler(BaseHTTPRequestHandler):
    server_version = "SolaceoLocal/0.1"
    scripted_preview = False

    def log_message(self, *_args: Any) -> None:
        # Never write request content, identifiers, or headers to terminal logs.
        return

    def _send(
        self, status: int, payload: dict[str, Any], token: str | None = None
    ) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header(
            "Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'"
        )
        request_origin = self.headers.get("Origin") or ""
        if _allowed_browser_origin(request_origin):
            self.send_header("Access-Control-Allow-Origin", request_origin)
            self.send_header("Vary", "Origin")
        if token:
            self.send_header(
                "Set-Cookie",
                f"{SESSION_COOKIE}={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age=7200",
            )
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.client_address[0] not in ("127.0.0.1", "::1"):
            self._send(403, {"error": "Loopback access only."})
            return
        path = urlparse(self.path).path
        allowed = {
            "/": "index.html",
            "/index.html": "index.html",
            "/app.js": "app.js",
            "/cloud-client.js": "cloud-client.js",
            "/styles.css": "styles.css",
            "/orb.js": "orb.js",
            "/orb.webp": "orb.webp",
            "/inter.woff2": "inter.woff2",
        }
        if os.getenv("SOLACEO_HAZEL_LOCAL") == "1":
            allowed = {
                "/hazel/": "hazel/index.html",
                "/hazel/vendor/three.min.js": "hazel/vendor/three.min.js",
            }
        name = allowed.get(path)
        if not name:
            self._send(404, {"error": "Not found."})
            return
        root = Path(__file__).resolve().parent.parent / "frontend"
        target = root / name
        data = target.read_bytes()
        if self.scripted_preview and path == "/hazel/":
            data = (
                data.replace(
                    b"<title>Solaceo Squirrel</title>",
                    b"<title>Hazel | Scripted preview | No models</title>",
                )
                .replace(b"Research preview", b"Scripted preview without models")
                .replace(
                    b"Earlier messages and selected details may be sent to the AI during this chat.",
                    b"Scripted replies run locally. No messages are sent to an AI provider.",
                )
            )
        self.send_response(200)
        content_type = mimetypes.guess_type(name)[0] or "application/octet-stream"
        self.send_header(
            "Content-Type",
            content_type
            + (
                "; charset=utf-8"
                if content_type.startswith("text/") or "javascript" in content_type
                else ""
            ),
        )
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_OPTIONS(self) -> None:
        origin = self.headers.get("Origin") or ""
        if not _allowed_browser_origin(origin):
            self._send(403, {"error": "Origin not allowed."})
            return
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", origin)
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Allow-Credentials", "true")
        self.send_header("Vary", "Origin")
        self.end_headers()

    def _authorize_post(self, path: str, mobile_path: bool) -> bool:
        origin = self.headers.get("Origin")
        if mobile_path:
            if origin and not _allowed_browser_origin(origin):
                self._send(403, {"error": "Origin not allowed."})
                return False
        elif not _allowed_browser_origin(origin):
            self._send(403, {"error": "Origin not allowed."})
            return False

        if path not in ALLOWED_POST_PATHS:
            self._send(404, {"error": "Not found."})
            return False

        peer = self.client_address[0]
        if peer not in ("127.0.0.1", "::1"):
            expected = os.getenv("SOLACEO_MOBILE_PREVIEW_TOKEN", "").strip()
            supplied = self.headers.get("X-Solaceo-Preview", "")
            try:
                private_peer = ipaddress.ip_address(peer).is_private
            except ValueError:
                private_peer = False
            if not (
                mobile_path
                and expected
                and private_peer
                and secrets.compare_digest(supplied, expected)
            ):
                self._send(403, {"error": "Local preview access only."})
                return False

        if mobile_path:
            expected = os.getenv("SOLACEO_MOBILE_PREVIEW_TOKEN", "").strip()
            supplied = self.headers.get("X-Solaceo-Preview", "")
            if not expected or not secrets.compare_digest(supplied, expected):
                self._send(
                    403, {"error": "This private device preview is not authorized."}
                )
                return False
        return True

    def _read_json_payload(self) -> dict[str, Any] | None:
        content_lengths = self.headers.get_all("Content-Length", [])
        if (
            len(content_lengths) != 1
            or self.headers.get("Transfer-Encoding") is not None
        ):
            self._send(400, {"error": "Invalid request framing."})
            return None
        if self.headers.get_content_type() != "application/json":
            self._send(415, {"error": "Content-Type must be application/json."})
            return None
        try:
            length = int(content_lengths[0])
        except ValueError:
            self._send(400, {"error": "Invalid request."})
            return None
        if length < 1 or length > MAX_BODY:
            self._send(413, {"error": "Request size is invalid."})
            return None
        try:
            return decode_request_body({"body": self.rfile.read(length)})
        except RequestValidationError as exc:
            self._send(exc.status_code, {"error": exc.public_message})
            return None

    def _request_session_token(self, mobile_path: bool) -> str | None:
        if mobile_path:
            return None
        try:
            token = _read_session_cookie(self.headers.get("Cookie", ""))
        except ValueError:
            self._send(400, {"error": "Invalid session cookie."})
            return None
        return token or secrets.token_urlsafe(32)

    def _mobile_voice_session_token(self, payload: dict[str, Any]) -> str | None:
        session_id = payload.get("session_id")
        if (
            not isinstance(session_id, str)
            or len(session_id) != 43
            or not session_id.replace("-", "").replace("_", "").isalnum()
        ):
            self._send(400, {"error": "A valid temporary voice session is required."})
            return None
        return session_id

    def _handle_mobile_voice_reset(self, path: str, token: str) -> bool:
        if path != "/api/mobile-voice-reset":
            return False
        _reset_mobile_voice_session(token)
        self._send(200, {"ok": True})
        return True

    def _send_sse(
        self, answer: str, safety_state: str, token: str | None = None
    ) -> None:
        frame = _safe_sse_frames(answer, safety_state)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if token:
            self.send_header(
                "Set-Cookie",
                f"{SESSION_COOKIE}={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age=7200",
            )
        self.send_header("Content-Length", str(len(frame)))
        self.end_headers()
        self.wfile.write(frame)
        self.wfile.flush()

    def _mobile_conversation(self, session_id: str) -> Conversation | None:
        with _sessions_lock:
            try:
                _touch_local_state(session_id)
            except LocalStateCapacityError:
                self._send(
                    503,
                    {
                        "error": "The local preview has reached its temporary session limit. Try again after an existing session expires."
                    },
                )
                return None
            if session_id not in _mobile_sessions:
                if len(_mobile_sessions) >= 20:
                    self._send(
                        503,
                        {
                            "error": "The local preview has reached its temporary session limit. Try again after an existing session expires."
                        },
                    )
                    return None
                _mobile_sessions[session_id] = Conversation()
            return _mobile_sessions[session_id]

    def _mobile_message(self, payload: dict[str, Any]) -> str | None:
        message = payload.get("message")
        if not isinstance(message, str) or not message.strip():
            self._send(400, {"error": "Please enter a test message."})
            return None
        if len(message) > MAX_MESSAGE:
            self._send(413, {"error": "That message is too long. Please shorten it."})
            return None
        try:
            return normalize_message(message)
        except ValueError:
            self._send(400, {"error": "Provide a valid text message."})
            return None

    def _send_mobile_reply(
        self,
        path: str,
        answer: str,
        safety_state: str,
        category: str | None = None,
    ) -> None:
        if path == "/api/mobile-chat-stream":
            self._send_sse(answer, safety_state)
            return
        payload = {"reply": answer, "safety_state": safety_state}
        if category is not None:
            payload["category"] = category
        self._send(200, payload)

    def _dispatch_mobile_chat(self, path: str, payload: dict[str, Any]) -> bool:
        if path not in MOBILE_CHAT_PATHS:
            return False
        self._handle_mobile_chat(path, payload)
        return True

    def _handle_mobile_chat(self, path: str, payload: dict[str, Any]) -> None:
        session_id = payload.get("session_id")
        if (
            not isinstance(session_id, str)
            or not (16 <= len(session_id) <= 80)
            or not session_id.replace("-", "").replace("_", "").isalnum()
        ):
            self._send(400, {"error": "A valid temporary device session is required."})
            return
        conversation = self._mobile_conversation(session_id)
        if conversation is None:
            return
        if path == "/api/mobile-reset":
            with _sessions_lock:
                conversation.reset()
                _forget_local_state(session_id)
            self._send(200, {"ok": True})
            return

        message = self._mobile_message(payload)
        if message is None:
            return
        inference_enabled = (
            os.getenv("SOLACEO_ALLOW_VOICE_INFERENCE", "0").strip() == "1"
        )
        if not inference_enabled:
            decision = conversation.preflight(message)
            if decision.allowed:
                self._send(
                    403, {"error": "AI inference is disabled in local settings."}
                )
                return
            answer = (
                decision.response or "I want to check your safety before continuing."
            )
            self._send_mobile_reply(
                path, answer, conversation.safety_status, decision.category
            )
            return

        answer = conversation.reply(message)
        self._send_mobile_reply(path, answer, conversation.safety_status)

    def _handle_voice_precheck(self, payload: dict[str, Any], token: str) -> None:
        message = payload.get("message")
        if (
            not isinstance(message, str)
            or not message.strip()
            or len(message) > MAX_MESSAGE
        ):
            self._send(400, {"error": "A valid speech transcript is required."}, token)
            return
        with _sessions_lock:
            history = _voice_history.setdefault(token, deque(maxlen=16))
            state = _voice_safety.setdefault(token, SafetyState())
            decision = DEFAULT_PIPELINE.evaluate_input(
                message.strip(),
                user_turns=list(history) + [message.strip()],
                state=state,
            )
            if decision.allowed:
                history.append(message.strip())
        if not decision.allowed:
            answer = (
                decision.response
                or state.response()
                or "I want to check your safety before continuing."
            )
            self._send(
                200,
                {
                    "allowed": False,
                    "reply": answer,
                    "safety_state": state.status,
                    "category": decision.category,
                },
                token,
            )
            return
        self._send(200, {"allowed": True, "safety_state": state.status}, token)

    def _handle_voice_output_check(self, payload: dict[str, Any], token: str) -> None:
        candidate = payload.get("text")
        if not isinstance(candidate, str) or not candidate.strip():
            self._send(400, {"error": "A valid text response is required."}, token)
            return
        if len(candidate) > MAX_MESSAGE:
            self._send(413, {"error": "Text response is too long."}, token)
            return
        assessment = DEFAULT_PIPELINE.assess_output(candidate)
        self._send(
            200,
            {
                "allowed": assessment.allowed,
                "text": assessment.text if assessment.allowed else None,
            },
            token,
        )

    def _handle_voice_routes(
        self, path: str, payload: dict[str, Any], token: str, conversation: Conversation
    ) -> bool:
        if path in VOICE_PRECHECK_PATHS:
            self._handle_voice_precheck(payload, token)
            return True
        if path in VOICE_OUTPUT_PATHS:
            self._handle_voice_output_check(payload, token)
            return True
        if path == "/api/voice-reset":
            with _sessions_lock:
                conversation.reset()
                _forget_local_state(token)
            self._send(200, {"ok": True}, token)
            return True
        return False

    def _handle_browser_chat(
        self, path: str, payload: dict[str, Any], token: str, conversation: Conversation
    ) -> None:
        message = payload.get("message")
        if not isinstance(message, str) or not message.strip():
            self._send(400, {"error": "Please speak a message first."}, token)
            return
        message = message.strip()
        if len(message) > MAX_MESSAGE:
            self._send(
                413,
                {"error": "That message is too long. Please shorten it."},
                token,
            )
            return

        inference_enabled = (
            os.getenv("SOLACEO_ALLOW_VOICE_INFERENCE", "0").strip() == "1"
        )
        if not inference_enabled:
            decision = conversation.preflight(message)
            if decision.allowed:
                self._send(
                    403,
                    {
                        "error": "AI voice inference is off. Review provider data handling and any usage charges, then explicitly set SOLACEO_ALLOW_VOICE_INFERENCE=1 in your local environment to enable it."
                    },
                    token,
                )
                return
            answer = (
                decision.response or "I want to check your safety before continuing."
            )
            self._send_sse(
                answer, conversation.safety_status, token
            ) if path == "/api/chat-stream" else self._send(
                200,
                {
                    "reply": answer,
                    "safety_state": conversation.safety_status,
                    "category": decision.category,
                },
                token,
            )
            return

        answer = (
            conversation.reply(message, private=True)
            if payload.get("private_turn") is True
            else conversation.reply(message)
        )
        if path == "/api/chat-stream":
            self._send_sse(answer, conversation.safety_status, token)
        else:
            self._send(
                200,
                {"reply": answer, "safety_state": conversation.safety_status},
                token,
            )

    def _hazel_action(
        self, path: str, payload: dict[str, Any], token: str | None
    ) -> None:
        if (
            os.getenv("SOLACEO_HAZEL_LOCAL") != "1"
            or os.getenv("SOLACEO_CONVERSATION_POLICY") != "1"
        ):
            self._send(404, {"error": "Not found."})
            return
        if path == "/api/hazel-clear":
            key = (
                _conversation_key(token, payload.get("conversation_id"))
                if token
                else None
            )
            if key is None:
                self._send(400, {"error": "Invalid conversation."})
                return
            # Never allocate a session for a missing or expired page.
            with _sessions_lock:
                conversation = _sessions.get(key)
            if conversation is not None:
                conversation.clear_content()
            self._send(200, {"cleared": True})
            return
        message = payload.get("message")
        if (
            not isinstance(message, str)
            or not message.strip()
            or len(message) > MAX_MESSAGE
        ):
            self._send(400, {"error": "Invalid message."})
            return
        # Independent of the session lock. The normal ordered request
        # still performs full session preflight and commits any handoff.
        previous = payload.get("previous", "")
        if not isinstance(previous, str) or len(previous) > MAX_MESSAGE:
            self._send(400, {"error": "Invalid preceding message."})
            return
        decision = DEFAULT_PIPELINE.evaluate_input(
            message, user_turns=[previous, message] if previous else [message]
        )
        self._send(
            200,
            {
                "reply": decision.response
                if not decision.allowed and decision.category != "invalid_input"
                else None
            },
        )
        return

    def _dispatch_post(
        self, path: str, payload: dict[str, Any], token: str | None
    ) -> None:
        if path in {"/api/hazel-check", "/api/hazel-clear"}:
            self._hazel_action(path, payload, token)
            return
        if path in MOBILE_VOICE_PATHS:
            token = self._mobile_voice_session_token(payload)
            if token is None or self._handle_mobile_voice_reset(path, token):
                return
        if self._dispatch_mobile_chat(path, payload):
            return
        if token is None:
            token = secrets.token_urlsafe(32)
        if path in CONVERSATION_PATHS and "conversation_id" in payload:
            key = _conversation_key(token, payload["conversation_id"])
            if key is None:
                self._send(400, {"error": "Invalid conversation."}, token)
                return
            conversation = _session(key, browser=token)
        else:
            conversation = _session(token)
        if self._handle_voice_routes(path, payload, token, conversation):
            return
        if (
            path == "/api/chat"
            and "conversation_id" in payload
            and "previous" in payload
            and os.getenv("SOLACEO_HAZEL_LOCAL") == "1"
            and os.getenv("SOLACEO_CONVERSATION_POLICY") == "1"
        ):
            previous, message = payload["previous"], payload.get("message")
            if (
                not isinstance(previous, str)
                or not isinstance(message, str)
                or not 0 < len(previous) <= MAX_MESSAGE
                or not 0 < len(message) <= MAX_MESSAGE
            ):
                self._send(400, {"error": "Invalid interrupted turn."}, token)
                return
            conversation.check_interrupted_turn(previous, message)
        self._handle_browser_chat(path, payload, token, conversation)

    def do_POST(self) -> None:
        path = urlparse(self.path).path
        mobile_path = path in MOBILE_PATHS
        token: str | None = None
        try:
            if not self._authorize_post(path, mobile_path):
                return
            payload = self._read_json_payload()
            if payload is None:
                return
            token = self._request_session_token(mobile_path)
            if not mobile_path and token is None:
                return
            self._dispatch_post(path, payload, token)
        except RuntimeError:
            self._send(
                503,
                {"error": "Local session capacity reached. Restart the local preview."},
            )
        except Exception:  # noqa: BLE001 - redact provider details at the HTTP boundary
            self._send(
                503,
                {
                    "error": "The AI service is unavailable. Check local provider configuration."
                },
                token,
            )


def main() -> None:
    bind_host = os.getenv("SOLACEO_MOBILE_BIND", "127.0.0.1").strip()
    print(f"Solaceo local preview: http://{bind_host}:{PORT}")
    print(
        "Private LAN device route enabled only with preview token. Synthetic test content only. Press Ctrl+C to stop."
    )
    SolaceoHTTPServer((bind_host, PORT), Handler).serve_forever()


if __name__ == "__main__":
    main()
