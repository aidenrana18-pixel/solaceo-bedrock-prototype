"""Router for /api/app/* Liquid Glass Solaceo backend endpoints."""

from __future__ import annotations

import os
from collections.abc import Callable, Mapping
from threading import RLock
from typing import Any

from .autonomous_engine import (
    build_neural_snapshot,
    compose_companion_style_note,
    decide_proposal,
    run_sandbox_cycle,
)
from .conversation import Conversation
from .input_validation import normalize_message
from .local_state import LocalStateCapacityError, LocalStateIndex
from .provider import selected_provider
from .safety_pipeline import DEFAULT_PIPELINE
from .safety_state import SafetyState
from .sanctuary_store import (
    VALID_CIRCLES,
    VALID_MOODS,
    VALID_ORB_IDS,
    VALID_PROVIDERS,
    SanctuaryStore,
)

MAX_MESSAGE = 4_000
MAX_CIRCLE_POST_CHARS = 2_000
MAX_CIRCLE_REPLY_CHARS = 1_000
MAX_GRATITUDE_CHARS = 1_000
_MAX_APP_CONVERSATIONS = 120
_SESSION_ID_CHARS = frozenset(
    "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_"
)

GetHandler = Callable[
    [dict[str, list[str]], Mapping[str, str]], tuple[int, dict[str, Any]]
]
WriteHandler = Callable[[dict[str, Any], Mapping[str, str]], tuple[int, dict[str, Any]]]


def _valid_session_id(value: Any) -> str | None:
    if (
        not isinstance(value, str)
        or not (16 <= len(value) <= 80)
        or any(ch not in _SESSION_ID_CHARS for ch in value)
    ):
        return None
    return value


def _query_param(query: dict[str, list[str]], name: str) -> str | None:
    values = query.get(name)
    if not values:
        return None
    return values[0]


def _validate_text_field(
    payload: dict[str, Any],
    field: str,
    *,
    max_store_len: int,
) -> tuple[str | None, tuple[int, dict[str, Any]] | None]:
    raw = payload.get(field)
    if not isinstance(raw, str) or not raw.strip():
        return None, (400, {"error": f"Please enter a valid {field}."})
    if len(raw) > MAX_MESSAGE:
        return None, (413, {"error": "That message is too long. Please shorten it."})
    try:
        normalized = normalize_message(raw)
    except ValueError:
        return None, (400, {"error": f"Provide a valid text {field}."})
    if len(normalized) > max_store_len:
        return None, (413, {"error": "That message is too long. Please shorten it."})
    return normalized, None


def _safety_gate_text(text: str) -> dict[str, Any] | None:
    decision = DEFAULT_PIPELINE.evaluate_input(
        text, user_turns=[text], state=SafetyState()
    )
    if not decision.allowed:
        return {
            "safety_blocked": True,
            "trigger_sos": True,
            "category": decision.category,
            "reply": (
                decision.response
                or "Please check in with human support before sharing this."
            ),
        }
    assessment = DEFAULT_PIPELINE.assess_output(text)
    if not assessment.allowed:
        return {
            "safety_blocked": True,
            "trigger_sos": True,
            "category": assessment.reason,
            "reply": "Please check in with human support before sharing this.",
        }
    return None


def _provider_status() -> dict[str, Any]:
    try:
        active = selected_provider()
    except RuntimeError:
        return {"provider": "unconfigured", "configured": False}
    configured_checks = {
        "claude": bool(os.getenv("ANTHROPIC_API_KEY") or os.getenv("CLAUDE_API_KEY")),
        "gemini": bool(os.getenv("GEMINI_API_KEY")),
        "groq": bool(os.getenv("GROQ_API_KEY")),
        "bedrock": bool(
            os.getenv("AWS_ACCESS_KEY_ID")
            or os.getenv("AWS_PROFILE")
            or os.getenv("AWS_WEB_IDENTITY_TOKEN_FILE")
            or os.getenv("AWS_CONTAINER_CREDENTIALS_RELATIVE_URI")
        ),
    }
    return {
        "provider": active,
        "configured": configured_checks.get(active, False),
    }


class AppRouter:
    """Dispatches /api/app/* reads and writes against SanctuaryStore & Conversation."""

    def __init__(self, store: SanctuaryStore | None = None) -> None:
        self._store = store
        self._lock = RLock()
        self._conversations: dict[str, Conversation] = {}
        self._conv_index = LocalStateIndex(
            idle_ttl=1800, absolute_ttl=86400, max_entries=_MAX_APP_CONVERSATIONS
        )
        self._get_handlers: dict[str, GetHandler] = {
            "/api/app/bootstrap": self._get_bootstrap,
            "/api/app/autonomous/status": self._get_autonomous_status,
            "/api/app/circles/posts": self._get_circles_posts,
            "/api/app/sanctuary/gratitude": self._get_gratitude,
        }
        self._write_handlers: dict[str, tuple[str, WriteHandler]] = {
            "/api/app/auth/session": ("POST", self._post_auth_session),
            "/api/app/mood": ("PUT", self._put_mood),
            "/api/app/chat": ("POST", self._post_chat),
            "/api/app/autonomous/settings": ("PATCH", self._patch_autonomous_settings),
            "/api/app/autonomous/cycle": ("POST", self._post_autonomous_cycle),
            "/api/app/autonomous/proposals/decide": (
                "POST",
                self._post_decide_proposal,
            ),
            "/api/app/circles/posts": ("POST", self._post_circle_post),
            "/api/app/circles/posts/heart": ("POST", self._post_circle_heart),
            "/api/app/circles/posts/reply": ("POST", self._post_circle_reply),
            "/api/app/sanctuary/gratitude": ("POST", self._post_gratitude),
        }

    @property
    def store(self) -> SanctuaryStore:
        with self._lock:
            if self._store is None:
                self._store = SanctuaryStore()
            return self._store

    def check_write_route(
        self, method: str, path: str
    ) -> tuple[int, dict[str, Any]] | None:
        """Return an HTTP error response tuple if a write path or method is invalid."""
        entry = self._write_handlers.get(path)
        if entry is None:
            if path in self._get_handlers:
                return 405, {"error": "Method not allowed."}
            return 404, {"error": "Not found."}
        if method != entry[0]:
            return 405, {"error": "Method not allowed."}
        return None

    def handle_get(
        self,
        path: str,
        query: dict[str, list[str]],
        headers: Mapping[str, str] | None = None,
    ) -> tuple[int, dict[str, Any]]:
        """Dispatch a GET /api/app/* request."""
        handler = self._get_handlers.get(path)
        if handler is None:
            if path in self._write_handlers:
                return 405, {"error": "Method not allowed."}
            return 404, {"error": "Not found."}
        return handler(query, headers or {})

    def handle_write(
        self,
        method: str,
        path: str,
        payload: dict[str, Any],
        headers: Mapping[str, str] | None = None,
    ) -> tuple[int, dict[str, Any]]:
        """Dispatch a POST/PUT/PATCH /api/app/* request."""
        route_error = self.check_write_route(method, path)
        if route_error is not None:
            return route_error
        _, handler = self._write_handlers[path]
        return handler(payload, headers or {})

    def _conversation(self, session_id: str) -> Conversation:
        with self._lock:
            expired = self._conv_index.touch(session_id)
            for expired_id in expired:
                self._conversations.pop(expired_id, None)
            if session_id not in self._conversations:
                if len(self._conversations) >= _MAX_APP_CONVERSATIONS:
                    raise LocalStateCapacityError("Local session capacity reached")
                self._conversations[session_id] = Conversation()
            return self._conversations[session_id]

    def _require_existing_session(
        self, payload: dict[str, Any]
    ) -> tuple[dict[str, Any] | None, tuple[int, dict[str, Any]] | None]:
        sid = _valid_session_id(payload.get("session_id"))
        if sid is None:
            return None, (400, {"error": "A valid session_id is required."})
        session = self.store.get_session(sid)
        if session is None:
            return None, (404, {"error": "Session not found."})
        return session, None

    def _optional_query_session(
        self, query: dict[str, list[str]]
    ) -> tuple[str | None, tuple[int, dict[str, Any]] | None]:
        raw_sid = _query_param(query, "session_id")
        if raw_sid is None:
            return None, None
        sid = _valid_session_id(raw_sid)
        if sid is None:
            return None, (400, {"error": "Invalid session_id."})
        return sid, None

    def _get_bootstrap(
        self, query: dict[str, list[str]], _headers: Mapping[str, str]
    ) -> tuple[int, dict[str, Any]]:
        sid, err = self._optional_query_session(query)
        if err is not None:
            return err
        session = self.store.get_session(sid) if sid is not None else None
        active_sid = str(session["session_id"]) if session is not None else None
        auto_state = self.store.get_autonomous_state()
        neural = build_neural_snapshot(self.store)
        return 200, {
            "session": session,
            "mood": session["active_mood"] if session is not None else "Calm",
            "orb_id": (
                session["active_orb_id"] if session is not None else "gentle_companion"
            ),
            "autonomous": {
                **auto_state,
                "proposals": self.store.list_proposals(),
                "audit_log": self.store.list_audit_log(),
                "neural": neural,
            },
            "neural": neural,
            "circles": self.store.list_circles_posts(active_sid),
            "gratitude": self.store.list_gratitude_notes(active_sid or "seed"),
            "provider_status": _provider_status(),
        }

    def _get_autonomous_status(
        self, _query: dict[str, list[str]], _headers: Mapping[str, str]
    ) -> tuple[int, dict[str, Any]]:
        state = self.store.get_autonomous_state()
        return 200, {
            **state,
            "state": state,
            "proposals": self.store.list_proposals(),
            "audit_log": self.store.list_audit_log(),
            "neural": build_neural_snapshot(self.store),
        }

    def _get_circles_posts(
        self, query: dict[str, list[str]], _headers: Mapping[str, str]
    ) -> tuple[int, dict[str, Any]]:
        circle = _query_param(query, "circle") or "all"
        if circle != "all" and circle not in VALID_CIRCLES:
            return 400, {"error": "Invalid circle."}
        sid, err = self._optional_query_session(query)
        if err is not None:
            return err
        return 200, {
            "posts": self.store.list_circles_posts(sid, circle=circle),
            "circle": circle,
        }

    def _get_gratitude(
        self, query: dict[str, list[str]], _headers: Mapping[str, str]
    ) -> tuple[int, dict[str, Any]]:
        sid, err = self._optional_query_session(query)
        if err is not None:
            return err
        session = self.store.get_session(sid) if sid is not None else None
        lookup_sid = str(session["session_id"]) if session is not None else "seed"
        return 200, {"notes": self.store.list_gratitude_notes(lookup_sid)}

    def _post_auth_session(
        self, payload: dict[str, Any], _headers: Mapping[str, str]
    ) -> tuple[int, dict[str, Any]]:
        provider = payload.get("provider")
        if not isinstance(provider, str) or provider not in VALID_PROVIDERS:
            return 400, {"error": "Invalid auth provider."}
        raw_sid = (
            payload.get("existing_session_id")
            if "existing_session_id" in payload
            else payload.get("session_id")
        )
        clean_sid: str | None = None
        if raw_sid is not None:
            clean_sid = _valid_session_id(raw_sid)
            if clean_sid is None:
                return 400, {"error": "Invalid session_id."}
        session = self.store.ensure_session(provider, session_id=clean_sid)
        return 200, {**session, "session": session}

    def _put_mood(
        self, payload: dict[str, Any], _headers: Mapping[str, str]
    ) -> tuple[int, dict[str, Any]]:
        session, err = self._require_existing_session(payload)
        if err is not None:
            return err
        if session is None:
            return 404, {"error": "Session not found."}
        mood = payload.get("mood")
        if not isinstance(mood, str) or mood not in VALID_MOODS:
            return 400, {"error": "Invalid mood."}
        orb_id = payload.get("orb_id")
        if orb_id is not None and (
            not isinstance(orb_id, str) or orb_id not in VALID_ORB_IDS
        ):
            return 400, {"error": "Invalid orb_id."}
        updated = self.store.set_mood(str(session["session_id"]), mood, orb_id=orb_id)
        return 200, {
            "session": updated,
            "mood": updated["active_mood"],
            "orb_id": updated["active_orb_id"],
        }

    def _post_chat(
        self, payload: dict[str, Any], _headers: Mapping[str, str]
    ) -> tuple[int, dict[str, Any]]:
        session, err = self._require_existing_session(payload)
        if err is not None:
            return err
        if session is None:
            return 404, {"error": "Session not found."}
        mood = payload.get("mood")
        if mood is None:
            mood = str(session["active_mood"])
        elif not isinstance(mood, str) or mood not in VALID_MOODS:
            return 400, {"error": "Invalid mood."}
        orb_id = payload.get("orb_id")
        if orb_id is None:
            orb_id = str(session["active_orb_id"])
        elif not isinstance(orb_id, str) or orb_id not in VALID_ORB_IDS:
            return 400, {"error": "Invalid orb_id."}
        message, msg_err = _validate_text_field(
            payload, "message", max_store_len=MAX_MESSAGE
        )
        if msg_err is not None:
            return msg_err
        if message is None:
            return 400, {"error": "Please enter a valid message."}

        try:
            conversation = self._conversation(str(session["session_id"]))
        except LocalStateCapacityError:
            return 503, {"error": "Local session capacity reached."}

        auto_state = self.store.get_autonomous_state()
        decision = conversation.preflight(message)
        if not decision.allowed or conversation.safety_status == "active":
            return 200, {
                "reply": (
                    decision.response
                    or "I want to check your safety before continuing."
                ),
                "safety_state": conversation.safety_status,
                "category": decision.category,
                "empathy_index": auto_state["empathy_index"],
                "companion_version": auto_state["companion_version"],
                "trigger_sos": True,
            }

        style_note = compose_companion_style_note(
            list(auto_state["active_style_notes"]), mood, orb_id
        )
        try:
            reply_text = conversation.reply(message, style_note=style_note)
        except (RuntimeError, ValueError) as exc:
            if "not configured" in str(exc).lower():
                return 503, {
                    "error": (
                        "The AI provider is not configured. Check your API key in "
                        ".env and restart the server."
                    )
                }
            return 503, {
                "error": (
                    "The AI service is temporarily unavailable. Check your local "
                    "provider configuration."
                )
            }
        return 200, {
            "reply": reply_text,
            "safety_state": conversation.safety_status,
            "empathy_index": auto_state["empathy_index"],
            "companion_version": auto_state["companion_version"],
            "trigger_sos": conversation.safety_status == "active",
        }

    def _patch_autonomous_settings(
        self, payload: dict[str, Any], _headers: Mapping[str, str]
    ) -> tuple[int, dict[str, Any]]:
        enabled = (
            payload.get("auto_research_enabled")
            if "auto_research_enabled" in payload
            else payload.get("enabled")
        )
        if not isinstance(enabled, bool):
            return 400, {"error": "auto_research_enabled must be a boolean."}
        state = self.store.set_auto_research(enabled)
        return 200, {
            **state,
            "state": state,
            "neural": build_neural_snapshot(self.store),
        }

    def _post_autonomous_cycle(
        self, _payload: dict[str, Any], _headers: Mapping[str, str]
    ) -> tuple[int, dict[str, Any]]:
        return 200, run_sandbox_cycle(self.store)

    def _post_decide_proposal(
        self, payload: dict[str, Any], _headers: Mapping[str, str]
    ) -> tuple[int, dict[str, Any]]:
        proposal_id = payload.get("proposal_id")
        decision = payload.get("decision")
        if not isinstance(proposal_id, str) or not proposal_id.strip():
            return 400, {"error": "proposal_id is required."}
        if not isinstance(decision, str) or not decision.strip():
            return 400, {"error": "decision is required."}
        try:
            return 200, decide_proposal(self.store, proposal_id, decision)
        except LookupError:
            return 404, {"error": "Proposal not found."}
        except ValueError as exc:
            return 400, {"error": str(exc)}

    def _post_circle_post(
        self, payload: dict[str, Any], _headers: Mapping[str, str]
    ) -> tuple[int, dict[str, Any]]:
        session, err = self._require_existing_session(payload)
        if err is not None:
            return err
        if session is None:
            return 404, {"error": "Session not found."}
        circle = payload.get("circle")
        if not isinstance(circle, str) or circle not in VALID_CIRCLES:
            return 400, {"error": "Invalid circle."}
        body, body_err = _validate_text_field(
            payload, "body", max_store_len=MAX_CIRCLE_POST_CHARS
        )
        if body_err is not None:
            return body_err
        if body is None:
            return 400, {"error": "Please enter a valid body."}
        blocked = _safety_gate_text(body)
        if blocked is not None:
            return 200, blocked
        post = self.store.create_circle_post(str(session["session_id"]), circle, body)
        return 201, {
            "post": post,
            "safety_blocked": False,
            "trigger_sos": False,
        }

    def _post_circle_heart(
        self, payload: dict[str, Any], _headers: Mapping[str, str]
    ) -> tuple[int, dict[str, Any]]:
        session, err = self._require_existing_session(payload)
        if err is not None:
            return err
        if session is None:
            return 404, {"error": "Session not found."}
        post_id = payload.get("post_id")
        if isinstance(post_id, bool) or not isinstance(post_id, int):
            return 400, {"error": "post_id must be an integer."}
        updated = self.store.toggle_circle_heart(str(session["session_id"]), post_id)
        if updated is None:
            return 404, {"error": "Post not found."}
        return 200, {
            "post": updated,
            "hearts": updated["hearts"],
            "hearts_count": updated["hearts_count"],
            "liked": updated["liked"],
        }

    def _post_circle_reply(
        self, payload: dict[str, Any], _headers: Mapping[str, str]
    ) -> tuple[int, dict[str, Any]]:
        session, err = self._require_existing_session(payload)
        if err is not None:
            return err
        if session is None:
            return 404, {"error": "Session not found."}
        post_id = payload.get("post_id")
        if isinstance(post_id, bool) or not isinstance(post_id, int):
            return 400, {"error": "post_id must be an integer."}
        body, body_err = _validate_text_field(
            payload, "body", max_store_len=MAX_CIRCLE_REPLY_CHARS
        )
        if body_err is not None:
            return body_err
        if body is None:
            return 400, {"error": "Please enter a valid body."}
        blocked = _safety_gate_text(body)
        if blocked is not None:
            return 200, blocked
        updated = self.store.add_circle_reply(str(session["session_id"]), post_id, body)
        if updated is None:
            return 404, {"error": "Post not found."}
        return 200, {
            "post": updated,
            "safety_blocked": False,
            "trigger_sos": False,
        }

    def _post_gratitude(
        self, payload: dict[str, Any], _headers: Mapping[str, str]
    ) -> tuple[int, dict[str, Any]]:
        session, err = self._require_existing_session(payload)
        if err is not None:
            return err
        if session is None:
            return 404, {"error": "Session not found."}
        body, body_err = _validate_text_field(
            payload, "body", max_store_len=MAX_GRATITUDE_CHARS
        )
        if body_err is not None:
            return body_err
        if body is None:
            return 400, {"error": "Please enter a valid body."}
        orb_id = payload.get("orb_id")
        if orb_id is None:
            orb_id = str(session["active_orb_id"])
        elif not isinstance(orb_id, str) or orb_id not in VALID_ORB_IDS:
            return 400, {"error": "Invalid orb_id."}
        mood = payload.get("mood")
        if mood is None:
            mood = str(session["active_mood"])
        elif not isinstance(mood, str) or mood not in VALID_MOODS:
            return 400, {"error": "Invalid mood."}
        blocked = _safety_gate_text(body)
        if blocked is not None:
            return 200, blocked
        sid = str(session["session_id"])
        note = self.store.add_gratitude_note(sid, body, orb_id=orb_id, mood=mood)
        return 201, {
            "note": note,
            "notes": self.store.list_gratitude_notes(sid),
            "safety_blocked": False,
            "trigger_sos": False,
        }
