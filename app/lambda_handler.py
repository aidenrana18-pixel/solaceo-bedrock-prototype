"""AWS Lambda entry point. Request content is never logged."""
import base64
import json

from .auth import AuthenticationError, consumer_key_from_event
from .core import reply, reply_with_state
from .history_signing import (
    HistoryIntegrityError,
    sign_history,
    validate_history,
    verify_history_signature,
)
from .input_validation import normalize_message
from .observability import METRICS
from .rate_limit import consume_quota, consume_session_version

MAX_BODY_BYTES = 60_000
MAX_MESSAGE_CHARS = 4_000

def handler(event, context):
    try:
        return _handle_request(event, context)
    finally:
        METRICS.emit_cloudwatch_emf()


def _handle_request(event, context):
    event = event if isinstance(event, dict) else {}
    body = event.get("body")
    if body is None:
        return _response(400, {"error": "A JSON request body is required."})
    if not isinstance(body, (str, bytes)):
        return _response(400, {"error": "The request body must be JSON text."})
    try:
        if event.get("isBase64Encoded") is True:
            raw = base64.b64decode(body, validate=True)
        else:
            raw = body.encode("utf-8") if isinstance(body, str) else body
        if len(raw) > MAX_BODY_BYTES:
            return _response(413, {"error": "The request body is too large."})
        payload = json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError, json.JSONDecodeError):
        return _response(400, {"error": "The request body must contain valid JSON."})
    if not isinstance(payload, dict):
        return _response(400, {"error": "The JSON body must be an object."})
    message = payload.get("message")
    if not isinstance(message, str) or not message.strip():
        return _response(400, {"error": "Provide a non-empty message."})
    try:
        message = normalize_message(message)
    except ValueError:
        return _response(400, {"error": "Provide a valid text message."})
    if len(message) > MAX_MESSAGE_CHARS:
        return _response(413, {"error": "The message is too long."})
    history = payload.get("history", [])
    session_id = payload.get("session_id")
    signature = payload.get("history_signature")
    history_version = payload.get("history_version", 0)
    safety_category = payload.get("safety_category")
    if safety_category is not None and (not isinstance(safety_category, str) or safety_category not in {
        "emergency", "self_harm", "child_safety", "abuse",
        "medication", "third_party_risk", "uncertain_risk",
    }):
        return _response(400, {"error": "Conversation safety state is invalid."})
    if isinstance(history_version, bool) or not isinstance(history_version, int) or history_version < 0:
        return _response(400, {"error": "Conversation version is invalid."})
    if session_id is not None and (
        not isinstance(session_id, str) or not session_id
        or len(session_id) > 128
        or any(char not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_" for char in session_id)
    ):
        return _response(400, {"error": "A valid session identifier is required."})
    if not isinstance(history, list):
        return _response(400, {"error": "Conversation history is invalid."})
    try:
        history = validate_history(history)
    except HistoryIntegrityError:
        return _response(400, {"error": "Conversation history is invalid."})
    has_history_context = bool(history or session_id or signature or safety_category or history_version)
    bootstrap_session = bool(session_id and not history and not signature and history_version == 0 and safety_category is None)
    if has_history_context and (not session_id or (not signature and not bootstrap_session)):
        return _response(400, {"error": "Signed conversation history is required."})
    # Trust only claims supplied by the API Gateway JWT authorizer.
    try:
        principal = consumer_key_from_event(event)
    except AuthenticationError:
        return _response(401, {"error": "Authenticated identity is required."})
    if has_history_context:
        try:
            if bootstrap_session:
                sign_history(principal, session_id, [], history_version=0, safety_category=None)
            elif not verify_history_signature(
                signature, principal, session_id, history,
                history_version=history_version, safety_category=safety_category,
            ):
                return _response(503, {"error": "Conversation integrity protection is unavailable."})
        except HistoryIntegrityError:
            return _response(503, {"error": "Conversation integrity protection is unavailable."})
    try:
        allowed = consume_quota(principal)
    except Exception:
        # Fail closed: do not invoke paid inference if quota enforcement fails.
        return _response(503, {"error": "Request protection is temporarily unavailable."})
    if not allowed:
        return _response(429, {"error": "Request limit reached. Please try again later."})
    try:
        if has_history_context:
            answer, next_safety_category = reply_with_state(
                message,
                history=history,
                locale=payload.get("locale"),
                safety_category=safety_category,
            )
        else:
            answer = reply(message, locale=payload.get("locale")) if payload.get("locale") else reply(message)
            next_safety_category = None
        response_payload = {"reply": answer}
        if has_history_context:
            updated_history = history + [{"role": "user", "content": message}, {"role": "assistant", "content": answer}]
            # Keep complete turns while respecting message-count and total-character bounds.
            while len(updated_history) > 16 or sum(len(item["content"]) for item in updated_history) > 8_000:
                updated_history = updated_history[2:]
            response_payload.update({
                "session_id": session_id,
                "history": updated_history,
                "history_version": history_version + 1,
                "safety_category": next_safety_category,
                "history_signature": sign_history(
                    principal, session_id, updated_history,
                    history_version=history_version + 1,
                    safety_category=next_safety_category,
                ),
            })
            # Commit the sequence only after a complete, signed response exists.
            # Concurrent requests may both infer, but only one version can be accepted.
            try:
                advanced = consume_session_version(principal, session_id, history_version)
            except Exception:
                return _response(503, {"error": "Conversation state protection is temporarily unavailable."})
            if not advanced:
                return _response(409, {"error": "This conversation is out of date. Start a new session to continue."})
        return _response(200, response_payload)
    except Exception:
        return _response(503, {"error": "The prototype is temporarily unavailable."})

def _response(status, payload):
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json; charset=utf-8", "cache-control": "no-store", "x-content-type-options": "nosniff", "x-frame-options": "DENY", "referrer-policy": "no-referrer", "strict-transport-security": "max-age=31536000; includeSubDomains"},
        "body": json.dumps(payload, ensure_ascii=False),
    }
