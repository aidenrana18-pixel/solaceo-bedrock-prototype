"""AWS Lambda entry point. Request content is never logged."""
import base64
import json
from .core import reply
from .rate_limit import consume_quota
from .input_validation import normalize_message
from .auth import consumer_key_from_event, AuthenticationError

MAX_BODY_BYTES = 20_000
MAX_MESSAGE_CHARS = 4_000

def handler(event, context):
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
    # Trust only claims supplied by the API Gateway JWT authorizer.
    try:
        principal = consumer_key_from_event(event)
    except AuthenticationError:
        return _response(401, {"error": "Authenticated identity is required."})
    try:
        allowed = consume_quota(principal)
    except Exception:
        # Fail closed: do not invoke paid inference if quota enforcement fails.
        return _response(503, {"error": "Request protection is temporarily unavailable."})
    if not allowed:
        return _response(429, {"error": "Request limit reached. Please try again later."})
    try:
        return _response(200, {"reply": reply(message)})
    except Exception:
        return _response(503, {"error": "The prototype is temporarily unavailable."})

def _response(status, payload):
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json; charset=utf-8", "cache-control": "no-store", "x-content-type-options": "nosniff", "x-frame-options": "DENY", "referrer-policy": "no-referrer", "strict-transport-security": "max-age=31536000; includeSubDomains"},
        "body": json.dumps(payload, ensure_ascii=False),
    }
