import unittest

from app.consumer_identity import IdentityError, resolve_consumer_key

BASE = {
    "iss": "https://identity.example.test/",
    "sub": "opaque-subject-123",
    "aud": ["solaceo-api"],
    "exp": 2_000_000_000,
    "nbf": 1_700_000_000,
    "token_use": "access",
}


class ConsumerIdentityTests(unittest.TestCase):
    def resolve(self, claims=None):
        return resolve_consumer_key(
            BASE if claims is None else claims,
            expected_issuer=BASE["iss"],
            expected_audience="solaceo-api",
            now=1_800_000_000,
        )

    def test_stable_pseudonymous_key(self):
        key = self.resolve()
        self.assertEqual(key, self.resolve())
        self.assertEqual(len(key), 64)
        self.assertNotIn(BASE["sub"], key)

    def test_issuer_must_match(self):
        with self.assertRaises(IdentityError):
            self.resolve({**BASE, "iss": "https://attacker.example/"})

    def test_audience_must_match(self):
        with self.assertRaises(IdentityError):
            self.resolve({**BASE, "aud": ["other-api"]})

    def test_cognito_access_token_client_id_is_accepted_when_aud_absent(self):
        claims = {key: value for key, value in BASE.items() if key != "aud"}
        claims["client_id"] = "solaceo-api"
        self.assertEqual(len(self.resolve(claims)), 64)

    def test_id_token_is_rejected(self):
        with self.assertRaises(IdentityError):
            self.resolve({**BASE, "token_use": "id"})

    def test_missing_token_use_is_rejected(self):
        claims = {key: value for key, value in BASE.items() if key != "token_use"}
        with self.assertRaises(IdentityError):
            self.resolve(claims)

    def test_wrong_cognito_client_id_is_rejected(self):
        claims = {key: value for key, value in BASE.items() if key != "aud"}
        claims["client_id"] = "another-app"
        with self.assertRaises(IdentityError):
            self.resolve(claims)

    def test_present_wrong_audience_does_not_fall_back_to_client_id(self):
        claims = {**BASE, "aud": ["wrong"], "client_id": "solaceo-api"}
        with self.assertRaises(IdentityError):
            self.resolve(claims)

    def test_expired_token_rejected(self):
        with self.assertRaises(IdentityError):
            self.resolve({**BASE, "exp": 1_799_999_999})

    def test_future_not_before_rejected(self):
        with self.assertRaises(IdentityError):
            self.resolve({**BASE, "nbf": 1_800_000_001})

    def test_missing_subject_rejected(self):
        with self.assertRaises(IdentityError):
            self.resolve({**BASE, "sub": ""})

    def test_malformed_expiry_rejected(self):
        with self.assertRaises(IdentityError):
            self.resolve({**BASE, "exp": True})

    def test_api_gateway_string_expiry_is_accepted(self):
        claims = {**BASE, "exp": str(BASE["exp"])}
        self.assertEqual(len(self.resolve(claims)), 64)

    def test_api_gateway_string_not_before_is_accepted(self):
        claims = {**BASE, "nbf": str(BASE["nbf"])}
        self.assertEqual(len(self.resolve(claims)), 64)

    def test_malformed_string_expiry_is_rejected(self):
        with self.assertRaises(IdentityError):
            self.resolve({**BASE, "exp": "not-a-timestamp"})

    def test_wrong_claim_container_rejected(self):
        with self.assertRaises(IdentityError):
            self.resolve([])

    def test_different_subjects_have_different_keys(self):
        self.assertNotEqual(self.resolve(), self.resolve({**BASE, "sub": "another"}))


if __name__ == "__main__":
    unittest.main()
