"""AWS Lambda entry point. Request content is never logged."""

import hashlib
import hmac
import ipaddress
import json
import os
from functools import partial
from typing import Any

from .core import generate_safe_reply, generate_turn, safety_handoff
from .history_signing import (
    HistoryIntegrityError,
    sign_history,
    verify_history_signature,
)
from .history_signing import (
    _key as history_signing_key,
)
from .observability import METRICS
from .rate_limit import (
    commit_session_turn,
    consume_quota,
    release_session_turn,
    reserve_session_turn,
)
from .request_validation import (
    RequestValidationError,
    decode_request_body,
    validate_chat_request,
)
from .turn_execution import execute_turn


def handler(event: Any, context: Any) -> dict[str, Any]:
    try:
        return _handle_request(event, context)
    finally:
        METRICS.emit_cloudwatch_emf()


def anonymous_principal_from_event(event: dict[str, Any]) -> str:
    """Derive a pseudonymous, IP-scoped principal from API Gateway context.

    API Gateway supplies sourceIp; client-provided forwarding headers are never
    trusted. The raw address is not persisted or logged. IP-scoped quotas can
    affect users sharing a NAT and may require a new session if their IP changes.
    """
    try:
        raw_ip = event["requestContext"]["http"]["sourceIp"]
        normalized_ip = str(ipaddress.ip_address(raw_ip))
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("A valid API Gateway client address is required") from exc
    material = ("solaceo-anonymous:" + normalized_ip).encode("utf-8")
    return hmac.new(history_signing_key(), material, hashlib.sha256).hexdigest()


def _handle_request(event: Any, context: Any) -> dict[str, Any]:
    event = event if isinstance(event, dict) else {}
    try:
        payload = decode_request_body(event)
        request = validate_chat_request(payload)
    except RequestValidationError as exc:
        return _response(exc.status_code, {"error": exc.public_message})

    # Public anonymous access: derive a privacy-minimizing rate-limit/session
    # principal only from API Gateway's trusted sourceIp, never request headers.
    try:
        principal = anonymous_principal_from_event(event)
    except ValueError:
        return _response(400, {"error": "A valid client connection is required."})
    except HistoryIntegrityError:
        return _response(
            503, {"error": "Conversation integrity protection is unavailable."}
        )

    history = request.history
    session_id = request.session_id
    signature = request.signature
    history_version = request.history_version
    safety_category = request.safety_category
    bootstrap_session = request.bootstrap_session
    try:
        if bootstrap_session:
            sign_history(
                principal, session_id, [], history_version=0, safety_category=None
            )
        elif not verify_history_signature(
            signature,
            principal,
            session_id,
            history,
            history_version=history_version,
            safety_category=safety_category,
            preferences=request.preferences,
        ):
            return _response(
                503, {"error": "Conversation integrity protection is unavailable."}
            )
    except HistoryIntegrityError:
        return _response(
            503, {"error": "Conversation integrity protection is unavailable."}
        )
    status, response_payload = execute_turn(
        principal,
        request,
        assess_safety=safety_handoff,
        reserve=reserve_session_turn,
        consume=consume_quota,
        release=release_session_turn,
        generate=generate_safe_reply,
        defer_quota=True,
        engine=partial(generate_turn, sequence=request.history_version + 1)
        if os.getenv("SOLACEO_CONVERSATION_POLICY") == "1"
        else None,
        sign=sign_history,
        commit=commit_session_turn,
    )
    return _response(status, response_payload)


def _response(status: int, payload: dict[str, Any]) -> dict[str, Any]:
    return {
        "statusCode": status,
        "headers": {
            "content-type": "application/json; charset=utf-8",
            "cache-control": "no-store",
            "x-content-type-options": "nosniff",
            "x-frame-options": "DENY",
            "referrer-policy": "no-referrer",
            "strict-transport-security": "max-age=31536000; includeSubDomains",
        },
        "body": json.dumps(payload, ensure_ascii=False),
    }
