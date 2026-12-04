"""Trust boundary for API Gateway HTTP API JWT authorizer claims."""

import os
import time
from typing import Any

from .consumer_identity import IdentityError, resolve_consumer_key

EXPECTED_ISSUER = os.getenv("OIDC_ISSUER", "")
EXPECTED_AUDIENCE = os.getenv("OIDC_AUDIENCE", "")


class AuthenticationError(ValueError):
    pass


def consumer_key_from_event(
    event: Any,
    *,
    now: int | None = None,
    issuer: str | None = None,
    audience: str | None = None,
) -> str:
    """Use claims only from API Gateway's configured JWT authorizer context."""
    try:
        claims = event["requestContext"]["authorizer"]["jwt"]["claims"]
    except (TypeError, KeyError) as exc:
        raise AuthenticationError("Verified identity is required") from exc
    expected_issuer = EXPECTED_ISSUER if issuer is None else issuer
    expected_audience = EXPECTED_AUDIENCE if audience is None else audience
    if not expected_issuer or not expected_audience:
        raise AuthenticationError("OIDC issuer and audience are not configured")
    try:
        return resolve_consumer_key(
            claims,
            expected_issuer=expected_issuer,
            expected_audience=expected_audience,
            now=int(time.time() if now is None else now),
        )
    except IdentityError as exc:
        raise AuthenticationError("Verified identity claims are invalid") from exc
