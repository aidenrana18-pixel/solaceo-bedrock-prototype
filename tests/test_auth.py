import unittest

from app.auth import AuthenticationError, consumer_key_from_event


def event(claims):
    return {"requestContext": {"authorizer": {"jwt": {"claims": claims}}}}


class AuthBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.claims = {
            "iss": "https://identity.example",
            "aud": "solaceo-api",
            "sub": "user-123",
            "exp": 2000,
            "nbf": 900,
            "token_use": "access",
        }

    def test_accepts_verified_gateway_claims(self):
        key = consumer_key_from_event(
            event(self.claims),
            now=1000,
            issuer="https://identity.example",
            audience="solaceo-api",
        )
        self.assertEqual(len(key), 64)

    def test_accepts_cognito_access_token_client_id_claim(self):
        claims = {key: value for key, value in self.claims.items() if key != "aud"}
        claims["client_id"] = "solaceo-api"
        key = consumer_key_from_event(
            event(claims),
            now=1000,
            issuer="https://identity.example",
            audience="solaceo-api",
        )
        self.assertEqual(len(key), 64)

    def test_missing_gateway_auth_context_rejected(self):
        with self.assertRaises(AuthenticationError):
            consumer_key_from_event({}, now=1000, issuer="i", audience="a")

    def test_wrong_issuer_rejected(self):
        with self.assertRaises(AuthenticationError):
            consumer_key_from_event(
                event(self.claims), now=1000, issuer="wrong", audience="solaceo-api"
            )

    def test_wrong_audience_rejected(self):
        with self.assertRaises(AuthenticationError):
            consumer_key_from_event(
                event(self.claims),
                now=1000,
                issuer="https://identity.example",
                audience="wrong",
            )

    def test_expired_token_rejected(self):
        claims = {**self.claims, "exp": 999}
        with self.assertRaises(AuthenticationError):
            consumer_key_from_event(
                event(claims),
                now=1000,
                issuer="https://identity.example",
                audience="solaceo-api",
            )

    def test_client_supplied_identity_is_ignored(self):
        ev = event(self.claims)
        ev["body"] = '{"user_id":"attacker"}'
        a = consumer_key_from_event(
            ev, now=1000, issuer="https://identity.example", audience="solaceo-api"
        )
        self.assertEqual(
            a,
            consumer_key_from_event(
                event(self.claims),
                now=1000,
                issuer="https://identity.example",
                audience="solaceo-api",
            ),
        )


if __name__ == "__main__":
    unittest.main()
