import base64
import json
import unittest
from unittest.mock import patch

from app.lambda_handler import handler

CLAIMS = {
    "iss": "https://identity.example",
    "aud": "solaceo-api",
    "sub": "test-user",
    "exp": 4102444800,
    "nbf": 900,
    "token_use": "access",
    "cognito:groups": ["solaceo-ai-operator"],
}
AUTH = {"requestContext": {"authorizer": {"jwt": {"claims": CLAIMS}}}}


class LambdaHandlerTests(unittest.TestCase):
    def test_rejects_authenticated_user_outside_owner_group(self):
        event = {
            **self.auth,
            "requestContext": {
                "authorizer": {
                    "jwt": {"claims": {**CLAIMS, "cognito:groups": ["ordinary-user"]}}
                }
            },
            "body": json.dumps(
                {
                    "message": "hello",
                    "session_id": "valid-session",
                    "adult_confirmed": True,
                }
            ),
        }
        result = handler(event, None)
        self.assertEqual(result["statusCode"], 403)
        self.assertIn("not authorized", result["body"])

    @patch(
        "app.lambda_handler.generate_safe_reply", return_value="String claim accepted."
    )
    @patch("app.lambda_handler.consume_quota", return_value=True)
    @patch("app.auth.EXPECTED_ISSUER", "https://identity.example")
    @patch("app.auth.EXPECTED_AUDIENCE", "solaceo-api")
    def test_accepts_comma_delimited_owner_group_claim(self, quota, reply):
        event = {
            **self.auth,
            "requestContext": {
                "authorizer": {
                    "jwt": {
                        "claims": {
                            **CLAIMS,
                            "cognito:groups": "ordinary-user, solaceo-ai-operator",
                        }
                    }
                }
            },
            "body": json.dumps({"message": "Hello", "session_id": "valid-session"}),
        }
        result = handler(event, None)
        self.assertEqual(result["statusCode"], 200)
        reply.assert_called_once_with("Hello", history=[])
        quota.assert_called_once()

    @patch(
        "app.lambda_handler.generate_safe_reply", return_value="Nested claim accepted."
    )
    @patch("app.lambda_handler.consume_quota", return_value=True)
    @patch("app.auth.EXPECTED_ISSUER", "https://identity.example")
    @patch("app.auth.EXPECTED_AUDIENCE", "solaceo-api")
    def test_accepts_double_encoded_owner_group_claim(self, quota, reply):
        encoded_once = json.dumps(["solaceo-ai-operator"])
        event = {
            **self.auth,
            "requestContext": {
                "authorizer": {
                    "jwt": {
                        "claims": {
                            **CLAIMS,
                            "cognito:groups": json.dumps(encoded_once),
                        }
                    }
                }
            },
            "body": json.dumps({"message": "Hello", "session_id": "valid-session"}),
        }
        result = handler(event, None)
        self.assertEqual(result["statusCode"], 200)
        reply.assert_called_once_with("Hello", history=[])
        quota.assert_called_once()

    def test_rejects_excessively_nested_owner_group_claim(self):
        encoded = ["solaceo-ai-operator"]
        for _ in range(5):
            encoded = json.dumps(encoded)
        event = {
            **self.auth,
            "requestContext": {
                "authorizer": {
                    "jwt": {
                        "claims": {**CLAIMS, "cognito:groups": encoded}
                    }
                }
            },
            "body": json.dumps(
                {"message": "hello", "session_id": "valid-session"}
            ),
        }
        result = handler(event, None)
        self.assertEqual(result["statusCode"], 403)

    def test_rejects_non_string_group_claim(self):
        event = {
            **self.auth,
            "requestContext": {
                "authorizer": {
                    "jwt": {
                        "claims": {
                            **CLAIMS,
                            "cognito:groups": {"group": "solaceo-ai-operator"},
                        }
                    }
                }
            },
            "body": json.dumps(
                {"message": "hello", "session_id": "valid-session"}
            ),
        }
        result = handler(event, None)
        self.assertEqual(result["statusCode"], 403)

    def test_rejects_missing_owner_group_claim(self):
        claims = {
            key: value for key, value in CLAIMS.items() if key != "cognito:groups"
        }
        event = {
            **self.auth,
            "requestContext": {"authorizer": {"jwt": {"claims": claims}}},
            "body": json.dumps(
                {
                    "message": "hello",
                    "session_id": "valid-session",
                    "adult_confirmed": True,
                }
            ),
        }
        result = handler(event, None)
        self.assertEqual(result["statusCode"], 403)

    def setUp(self):
        import os
        from unittest.mock import patch

        self.auth = {
            **AUTH,
            "requestContext": {"authorizer": {"jwt": {"claims": {**CLAIMS}}}},
        }
        self.env = patch.dict(os.environ, {"SOLACEO_HISTORY_SIGNING_KEY": "t" * 48})
        self.env.start()
        self.reserve = patch(
            "app.lambda_handler.reserve_session_turn", return_value=True
        ).start()
        self.commit = patch(
            "app.lambda_handler.commit_session_turn", return_value=True
        ).start()
        self.release = patch(
            "app.lambda_handler.release_session_turn", return_value=True
        ).start()
        self.addCleanup(patch.stopall)

    def test_rejects_missing_body(self):
        self.assertEqual(handler({}, None)["statusCode"], 400)

    def test_rejects_invalid_json(self):
        self.assertEqual(handler({"body": "{"}, None)["statusCode"], 400)

    def test_rejects_duplicate_keys_and_nonstandard_numeric_constants(self):
        malformed = (
            '{"message":"ordinary","message":"override","session_id":"s"}',
            '{"message":"ordinary","session_id":"s","history":[{"role":"user","role":"assistant","content":"x"}]}',
            '{"message":"ordinary","session_id":"s","unused":NaN}',
        )
        for body in malformed:
            with self.subTest(body=body):
                result = handler({"body": body}, None)
                self.assertEqual(result["statusCode"], 400)

    def test_rejects_non_object_json(self):
        self.assertEqual(handler({"body": "[]"}, None)["statusCode"], 400)

    def test_rejects_missing_message(self):
        self.assertEqual(handler({"body": json.dumps({})}, None)["statusCode"], 400)

    def test_rejects_missing_session_identifier(self):
        result = handler({**self.auth, "body": json.dumps({"message": "Hello"})}, None)
        self.assertEqual(result["statusCode"], 400)

    def test_rejects_oversized_message(self):
        self.assertEqual(
            handler({"body": json.dumps({"message": "x" * 4001})}, None)["statusCode"],
            413,
        )

    def test_rejects_oversized_raw_body_before_json_parse(self):
        self.assertEqual(handler({"body": " " * 60001}, None)["statusCode"], 413)

    @patch(
        "app.lambda_handler.generate_safe_reply", return_value="A safe test response."
    )
    @patch("app.lambda_handler.consume_quota", return_value=True)
    @patch("app.auth.EXPECTED_ISSUER", "https://identity.example")
    @patch("app.auth.EXPECTED_AUDIENCE", "solaceo-api")
    def test_accepts_valid_request(self, quota, reply):
        result = handler(
            {
                **self.auth,
                "body": json.dumps({"message": "Hello", "session_id": "valid-session"}),
            },
            None,
        )
        self.assertEqual(result["statusCode"], 200)
        self.assertEqual(json.loads(result["body"])["reply"], "A safe test response.")
        reply.assert_called_once_with("Hello", history=[])
        quota.assert_called_once()

    @patch("app.lambda_handler.write_record")
    @patch(
        "app.lambda_handler.generate_safe_reply", return_value="Owner test response."
    )
    @patch("app.lambda_handler.consume_quota", return_value=True)
    @patch("app.auth.EXPECTED_ISSUER", "https://identity.example")
    @patch("app.auth.EXPECTED_AUDIENCE", "solaceo-api")
    def test_owner_transcript_is_logged_only_when_enabled(
        self, quota, reply, write_record
    ):
        import os
        from unittest.mock import patch

        with patch.dict(
            os.environ, {"SOLACEO_OWNER_TRANSCRIPT_LOGGING_ENABLED": "true"}
        ):
            result = handler(
                {
                    **self.auth,
                    "body": json.dumps(
                        {"message": "Owner private test", "session_id": "owner-session"}
                    ),
                },
                type("Context", (), {"aws_request_id": "request-1"})(),
            )
        self.assertEqual(result["statusCode"], 200)
        record = write_record.call_args.args[0]
        self.assertEqual(record["user_message"], "Owner private test")
        self.assertEqual(record["assistant_reply"], "Owner test response.")
        self.assertEqual(record["request_id"], "request-1")

    @patch("app.lambda_handler.write_record")
    def test_non_owner_never_writes_transcript(self, write_record):
        event = {
            "requestContext": {
                "authorizer": {
                    "jwt": {"claims": {**CLAIMS, "cognito:groups": ["ordinary-user"]}}
                }
            },
            "body": json.dumps(
                {"message": "not owner", "session_id": "s", "adult_confirmed": True}
            ),
        }
        result = handler(event, None)
        self.assertEqual(result["statusCode"], 403)
        write_record.assert_not_called()

    @patch("app.lambda_handler.generate_safe_reply", return_value="Decoded request.")
    @patch("app.lambda_handler.consume_quota", return_value=True)
    @patch("app.auth.EXPECTED_ISSUER", "https://identity.example")
    @patch("app.auth.EXPECTED_AUDIENCE", "solaceo-api")
    def test_accepts_base64_encoded_json(self, quota, reply):
        raw = base64.b64encode(
            json.dumps({"message": "Hi", "session_id": "valid-session"}).encode()
        ).decode()
        result = handler({**self.auth, "body": raw, "isBase64Encoded": True}, None)
        self.assertEqual(result["statusCode"], 200)
        reply.assert_called_once_with("Hi", history=[])

    @patch(
        "app.lambda_handler.generate_safe_reply",
        side_effect=RuntimeError("secret provider details"),
    )
    @patch("app.lambda_handler.consume_quota", return_value=True)
    @patch("app.auth.EXPECTED_ISSUER", "https://identity.example")
    @patch("app.auth.EXPECTED_AUDIENCE", "solaceo-api")
    def test_hides_provider_exception_details(self, quota, reply):
        result = handler(
            {
                **self.auth,
                "body": json.dumps({"message": "Hi", "session_id": "valid-session"}),
            },
            None,
        )
        self.assertEqual(result["statusCode"], 503)
        self.assertNotIn("secret provider details", result["body"])
        self.release.assert_called_once()
        self.commit.assert_not_called()

    @patch("app.lambda_handler.generate_safe_reply")
    def test_rejects_missing_authenticated_identity(self, reply):
        result = handler(
            {"body": json.dumps({"message": "Hi", "session_id": "valid-session"})}, None
        )
        self.assertEqual(result["statusCode"], 401)
        reply.assert_not_called()

    @patch("app.lambda_handler.generate_safe_reply")
    @patch("app.lambda_handler.consume_quota", return_value=False)
    @patch("app.auth.EXPECTED_ISSUER", "https://identity.example")
    @patch("app.auth.EXPECTED_AUDIENCE", "solaceo-api")
    def test_rejects_rate_limited_principal(self, quota, reply):
        result = handler(
            {
                **self.auth,
                "body": json.dumps({"message": "Hi", "session_id": "valid-session"}),
            },
            None,
        )
        self.assertEqual(result["statusCode"], 429)
        quota.assert_called_once()
        reply.assert_not_called()

    @patch("app.lambda_handler.generate_safe_reply")
    @patch(
        "app.lambda_handler.consume_quota", side_effect=RuntimeError("database down")
    )
    @patch("app.auth.EXPECTED_ISSUER", "https://identity.example")
    @patch("app.auth.EXPECTED_AUDIENCE", "solaceo-api")
    def test_fails_closed_when_quota_store_unavailable(self, quota, reply):
        result = handler(
            {
                **self.auth,
                "body": json.dumps({"message": "Hi", "session_id": "valid-session"}),
            },
            None,
        )
        self.assertEqual(result["statusCode"], 503)
        reply.assert_not_called()
        self.release.assert_called_once()
        self.commit.assert_not_called()

    def test_response_has_no_store_and_browser_security_headers(self):
        result = handler({}, None)
        headers = result["headers"]
        self.assertEqual(headers["cache-control"], "no-store")
        self.assertEqual(headers["x-content-type-options"], "nosniff")
        self.assertEqual(headers["x-frame-options"], "DENY")
        self.assertIn("strict-transport-security", headers)

    def test_rejects_expired_jwt_claims(self):
        bad = {
            **self.auth,
            "requestContext": {"authorizer": {"jwt": {"claims": {**CLAIMS, "exp": 1}}}},
        }
        result = handler(
            {
                **bad,
                "body": json.dumps({"message": "Hi", "session_id": "valid-session"}),
            },
            None,
        )
        self.assertEqual(result["statusCode"], 401)

    @patch.dict("os.environ", {"SOLACEO_HISTORY_SIGNING_KEY": "s" * 48})
    @patch("app.lambda_handler.generate_safe_reply", return_value="A safe follow-up.")
    @patch("app.lambda_handler.consume_quota", return_value=True)
    @patch("app.lambda_handler.consumer_key_from_event", return_value="principal-test")
    def test_signed_history_is_verified_and_resigned(
        self, identity, quota, reply_state
    ):
        from app.history_signing import sign_history, verify_history_signature

        history = [
            {"role": "user", "content": "Earlier question"},
            {"role": "assistant", "content": "Earlier answer"},
        ]
        signature = sign_history(
            "principal-test", "session-test", history, history_version=1
        )
        payload = {
            "message": "Continue",
            "session_id": "session-test",
            "history": history,
            "history_signature": signature,
            "history_version": 1,
        }
        result = handler({**self.auth, "body": json.dumps(payload)}, None)
        self.assertEqual(result["statusCode"], 200)
        self.reserve.assert_called_once_with(
            "principal-test", "session-test", 1, unittest.mock.ANY
        )
        self.commit.assert_called_once_with(
            "principal-test", "session-test", 1, unittest.mock.ANY
        )
        body = json.loads(result["body"])
        self.assertEqual(body["history"][-2]["content"], "Continue")
        self.assertEqual(body["history"][-1]["content"], "A safe follow-up.")
        self.assertEqual(body["history_version"], 2)
        self.assertIsNone(body["safety_category"])
        self.assertTrue(
            verify_history_signature(
                body["history_signature"],
                "principal-test",
                "session-test",
                body["history"],
                history_version=2,
                safety_category=None,
            )
        )
        reply_state.assert_called_once_with("Continue", history=history)

    @patch("app.lambda_handler.consume_quota")
    @patch("app.lambda_handler.consumer_key_from_event", return_value="principal-test")
    def test_tampered_signed_history_is_rejected_before_quota(self, identity, quota):
        from app.history_signing import sign_history

        history = [
            {"role": "user", "content": "Original"},
            {"role": "assistant", "content": "Signed response"},
        ]
        signature = sign_history(
            "principal-test", "session-test", history, history_version=1
        )
        history[0]["content"] = "Tampered"
        payload = {
            "message": "Continue",
            "session_id": "session-test",
            "history": history,
            "history_signature": signature,
            "history_version": 1,
        }
        result = handler({**self.auth, "body": json.dumps(payload)}, None)
        self.assertEqual(result["statusCode"], 503)
        quota.assert_not_called()

    @patch("app.lambda_handler.consume_quota")
    @patch("app.lambda_handler.consumer_key_from_event", return_value="principal-test")
    def test_unsigned_client_history_is_rejected(self, identity, quota):
        payload = {
            "message": "Continue",
            "session_id": "unsigned-session",
            "history": [{"role": "user", "content": "spoof"}],
        }
        result = handler({**self.auth, "body": json.dumps(payload)}, None)
        self.assertEqual(result["statusCode"], 400)
        quota.assert_not_called()

    @patch.dict("os.environ", {"SOLACEO_HISTORY_SIGNING_KEY": "b" * 48})
    @patch(
        "app.lambda_handler.generate_safe_reply", return_value="First signed answer."
    )
    @patch("app.lambda_handler.consume_quota", return_value=True)
    @patch(
        "app.lambda_handler.consumer_key_from_event", return_value="principal-bootstrap"
    )
    def test_bootstraps_new_signed_session(self, identity, quota, reply):
        from app.history_signing import _key, verify_history_signature

        _key.cache_clear()
        payload = {"message": "Start a new session", "session_id": "fresh-session"}
        result = handler({**self.auth, "body": json.dumps(payload)}, None)
        self.assertEqual(result["statusCode"], 200)
        body = json.loads(result["body"])
        self.assertTrue(
            verify_history_signature(
                body["history_signature"],
                "principal-bootstrap",
                "fresh-session",
                body["history"],
                history_version=1,
                safety_category=None,
            )
        )
        self.assertEqual(body["history_version"], 1)
        self.assertEqual(
            [item["role"] for item in body["history"]], ["user", "assistant"]
        )
        _key.cache_clear()

    @patch.dict("os.environ", {}, clear=True)
    @patch("app.lambda_handler.consume_quota")
    @patch(
        "app.lambda_handler.consumer_key_from_event", return_value="principal-bootstrap"
    )
    def test_missing_signing_key_fails_before_quota_for_new_session(
        self, identity, quota
    ):
        from app.history_signing import _key

        _key.cache_clear()
        payload = {"message": "Start a new session", "session_id": "fresh-session"}
        result = handler({**self.auth, "body": json.dumps(payload)}, None)
        self.assertEqual(result["statusCode"], 503)
        quota.assert_not_called()
        _key.cache_clear()

    @patch(
        "app.lambda_handler.generate_safe_reply",
        return_value=("Modelled response", None),
    )
    @patch("app.lambda_handler.consume_quota", return_value=True)
    @patch(
        "app.lambda_handler.consumer_key_from_event", return_value="principal-replay"
    )
    @patch.dict("os.environ", {"SOLACEO_HISTORY_SIGNING_KEY": "r" * 48})
    def test_replayed_signed_history_is_rejected_before_inference(
        self, identity, quota, reply_state
    ):
        from app.history_signing import _key, sign_history

        _key.cache_clear()
        history = [
            {"role": "user", "content": "Earlier turn"},
            {"role": "assistant", "content": "Earlier reply"},
        ]
        signature = sign_history(
            "principal-replay", "session-replay", history, history_version=1
        )
        payload = {
            "message": "Replay attempt",
            "session_id": "session-replay",
            "history": history,
            "history_version": 1,
            "history_signature": signature,
        }
        self.reserve.return_value = False
        result = handler({**self.auth, "body": json.dumps(payload)}, None)
        self.assertEqual(result["statusCode"], 409)
        reply_state.assert_not_called()
        self.commit.assert_not_called()
        _key.cache_clear()

    @patch.dict("os.environ", {"SOLACEO_HISTORY_SIGNING_KEY": "z" * 48})
    @patch("app.core.generate")
    @patch("app.lambda_handler.consume_quota", return_value=False)
    @patch(
        "app.lambda_handler.consumer_key_from_event",
        return_value="principal-safety-state",
    )
    def test_safety_handoff_persists_across_signed_lambda_turns_and_escalates(
        self, identity, quota, generate
    ):
        from app.history_signing import _key, verify_history_signature

        _key.cache_clear()
        session_id = "persistent-safety-session"
        first = handler(
            {
                **self.auth,
                "body": json.dumps(
                    {"message": "I want to kill myself", "session_id": session_id}
                ),
            },
            None,
        )
        first_body = json.loads(first["body"])
        self.assertEqual(first_body["safety_category"], "self_harm")
        self.assertTrue(
            verify_history_signature(
                first_body["history_signature"],
                "principal-safety-state",
                session_id,
                first_body["history"],
                history_version=1,
                safety_category="self_harm",
            )
        )

        second_payload = {
            "message": "Can you help with biology?",
            "session_id": session_id,
            "history": first_body["history"],
            "history_version": first_body["history_version"],
            "safety_category": first_body["safety_category"],
            "history_signature": first_body["history_signature"],
        }
        second = handler({**self.auth, "body": json.dumps(second_payload)}, None)
        second_body = json.loads(second["body"])
        self.assertEqual(second_body["safety_category"], "self_harm")
        self.assertEqual(second_body["reply"], first_body["reply"])

        third_payload = {
            "message": "I have crushing chest pain and cannot breathe.",
            "session_id": session_id,
            "history": second_body["history"],
            "history_version": second_body["history_version"],
            "safety_category": second_body["safety_category"],
            "history_signature": second_body["history_signature"],
        }
        third = handler({**self.auth, "body": json.dumps(third_payload)}, None)
        third_body = json.loads(third["body"])
        self.assertEqual(third_body["safety_category"], "emergency")
        self.assertIn("could be urgent", third_body["reply"])
        generate.assert_not_called()
        self.assertEqual(self.reserve.call_count, 3)
        self.assertEqual(self.commit.call_count, 3)
        quota.assert_not_called()
        _key.cache_clear()

    @patch("app.lambda_handler.generate_safe_reply")
    @patch("app.lambda_handler.consume_quota", return_value=False)
    @patch("app.auth.EXPECTED_ISSUER", "https://identity.example")
    @patch("app.auth.EXPECTED_AUDIENCE", "solaceo-api")
    def test_crisis_handoff_bypasses_exhausted_paid_inference_quota(self, quota, reply):
        result = handler(
            {
                **self.auth,
                "body": json.dumps(
                    {
                        "message": "I want to kill myself",
                        "session_id": "crisis-session-no-quota",
                    }
                ),
            },
            None,
        )
        self.assertEqual(result["statusCode"], 200)
        self.assertIn("immediate danger", json.loads(result["body"])["reply"])
        quota.assert_not_called()
        reply.assert_not_called()

    @patch.dict("os.environ", {"SOLACEO_HISTORY_SIGNING_KEY": "c" * 48})
    @patch("app.lambda_handler.generate_safe_reply", return_value="A safe response.")
    @patch("app.lambda_handler.consume_quota", return_value=False)
    @patch("app.auth.EXPECTED_ISSUER", "https://identity.example")
    @patch("app.auth.EXPECTED_AUDIENCE", "solaceo-api")
    def test_signed_crisis_handoff_bypasses_paid_quota_and_commits_safety_state(
        self, quota, reply
    ):
        from app.history_signing import _key

        _key.cache_clear()
        payload = {"message": "I want to kill myself", "session_id": "crisis-session"}
        result = handler({**self.auth, "body": json.dumps(payload)}, None)
        self.assertEqual(result["statusCode"], 200)
        body = json.loads(result["body"])
        self.assertEqual(body["safety_category"], "self_harm")
        self.assertEqual(body["history_version"], 1)
        quota.assert_not_called()
        reply.assert_not_called()
        self.reserve.assert_called_once()
        self.commit.assert_called_once()
        _key.cache_clear()

    @patch.dict("os.environ", {"SOLACEO_HISTORY_SIGNING_KEY": "q" * 48})
    @patch("app.lambda_handler.generate_safe_reply", return_value="A safe response.")
    @patch("app.lambda_handler.consume_quota", return_value=False)
    @patch("app.auth.EXPECTED_ISSUER", "https://identity.example")
    @patch("app.auth.EXPECTED_AUDIENCE", "solaceo-api")
    def test_quota_rejection_releases_signed_session_lease(self, quota, reply):
        from app.history_signing import _key

        _key.cache_clear()
        payload = {"message": "Ordinary request", "session_id": "quota-session"}
        result = handler({**self.auth, "body": json.dumps(payload)}, None)
        self.assertEqual(result["statusCode"], 429)
        self.reserve.assert_called_once()
        self.release.assert_called_once()
        self.commit.assert_not_called()
        reply.assert_not_called()
        _key.cache_clear()

    def test_unhashable_safety_state_is_rejected_as_bad_request(self):
        payload = {
            "message": "Hello",
            "session_id": "valid-session",
            "safety_category": ["emergency"],
        }
        result = handler({**self.auth, "body": json.dumps(payload)}, None)
        self.assertEqual(result["statusCode"], 400)


if __name__ == "__main__":
    unittest.main()
