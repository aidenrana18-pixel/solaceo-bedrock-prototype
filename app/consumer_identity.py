"""Consumer identity validation for claims verified by API Gateway's JWT authorizer.

This module does NOT parse or verify JWTs. Call it only with claims supplied by
API Gateway after its configured JWT authorizer validates signature, issuer,
audience, expiry, and key rotation.
"""
import hashlib
import math
from typing import Any


def _numeric_date(value: Any, claim_name: str) -> float:
    """Accept JWT NumericDate numbers and API Gateway's numeric string form."""
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        raise IdentityError(f"Invalid identity {claim_name}")
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        raise IdentityError(f"Invalid identity {claim_name}") from None
    if not math.isfinite(parsed):
        raise IdentityError(f"Invalid identity {claim_name}")
    return parsed


class IdentityError(ValueError):
    pass

def resolve_consumer_key(claims: dict[str, Any], *, expected_issuer: str,
                         expected_audience: str, now: int) -> str:
    """Validate verified claims and return a pseudonymous stable key."""
    if not isinstance(claims, dict):
        raise IdentityError("Verified identity claims are required")
    if not expected_issuer or not expected_audience:
        raise IdentityError("Identity issuer and audience must be configured")
    issuer, subject = claims.get("iss"), claims.get("sub")
    if claims.get("token_use") != "access":
        raise IdentityError("Cognito access token is required")
    # Cognito access tokens use client_id instead of aud. API Gateway
    # JWT authorizers accept client_id when aud is absent. Match that rule.
    audience = claims.get("aud") if "aud" in claims else claims.get("client_id")
    expiry, not_before = claims.get("exp"), claims.get("nbf")
    if issuer != expected_issuer:
        raise IdentityError("Untrusted identity issuer")
    if not isinstance(subject, str) or not subject.strip() or len(subject) > 512:
        raise IdentityError("Invalid identity subject")
    audiences = [audience] if isinstance(audience, str) else audience
    if not isinstance(audiences, list) or expected_audience not in audiences:
        raise IdentityError("Identity audience mismatch")
    expiry = _numeric_date(expiry, "expiry")
    if now >= expiry:
        raise IdentityError("Identity token has expired")
    if not_before is not None and now < _numeric_date(not_before, "not-before time"):
        raise IdentityError("Identity token is not yet valid")
    material = f"{issuer}\\0{subject.strip()}".encode()
    return hashlib.sha256(material).hexdigest()
