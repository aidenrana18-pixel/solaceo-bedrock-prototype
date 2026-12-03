"""Consumer identity boundary for a future verified OIDC/JWT integration.

This module does NOT parse or verify JWTs. Call it only with claims returned by a
trusted JWT verifier that has checked signature, algorithm, issuer, audience,
expiry, key rotation, and Cognito access-token type.
"""
import hashlib
import math
from typing import Any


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
    if isinstance(expiry, bool) or not isinstance(expiry, (int, float)) or not math.isfinite(expiry):
        raise IdentityError("Invalid identity expiry")
    if now >= expiry:
        raise IdentityError("Identity token has expired")
    if not_before is not None:
        if isinstance(not_before, bool) or not isinstance(not_before, (int, float)) or not math.isfinite(not_before):
            raise IdentityError("Invalid identity not-before time")
        if now < not_before:
            raise IdentityError("Identity token is not yet valid")
    material = f"{issuer}\\0{subject.strip()}".encode()
    return hashlib.sha256(material).hexdigest()
