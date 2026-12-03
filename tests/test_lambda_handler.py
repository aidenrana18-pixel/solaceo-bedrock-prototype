import base64
import json
import unittest
from unittest.mock import patch

from app.lambda_handler import handler

CLAIMS={"iss":"https://identity.example","aud":"solaceo-api","sub":"test-user","exp":4102444800,"nbf":900}
AUTH={"requestContext":{"authorizer":{"jwt":{"claims":CLAIMS}}}}

class LambdaHandlerTests(unittest.TestCase):
    def setUp(self):
        self.auth={**AUTH,"requestContext":{"authorizer":{"jwt":{"claims":{**CLAIMS}}}}}

    def test_rejects_missing_body(self):
        self.assertEqual(handler({},None)["statusCode"],400)
    def test_rejects_invalid_json(self):
        self.assertEqual(handler({"body":"{"},None)["statusCode"],400)
    def test_rejects_non_object_json(self):
        self.assertEqual(handler({"body":"[]"},None)["statusCode"],400)
    def test_rejects_missing_message(self):
        self.assertEqual(handler({"body":json.dumps({})},None)["statusCode"],400)
    def test_rejects_oversized_message(self):
        self.assertEqual(handler({"body":json.dumps({"message":"x"*4001})},None)["statusCode"],413)
    def test_rejects_oversized_raw_body_before_json_parse(self):
        self.assertEqual(handler({"body":" "*60001},None)["statusCode"],413)

    @patch("app.lambda_handler.reply",return_value="A safe test response.")
    @patch("app.lambda_handler.consume_quota",return_value=True)
    @patch("app.auth.EXPECTED_ISSUER","https://identity.example")
    @patch("app.auth.EXPECTED_AUDIENCE","solaceo-api")
    def test_accepts_valid_request(self,quota,reply):
        result=handler({**self.auth,"body":json.dumps({"message":"Hello"})},None)
        self.assertEqual(result["statusCode"],200)
        self.assertEqual(json.loads(result["body"])["reply"],"A safe test response.")
        reply.assert_called_once_with("Hello")
        quota.assert_called_once()

    @patch("app.lambda_handler.reply",return_value="Decoded request.")
    @patch("app.lambda_handler.consume_quota",return_value=True)
    @patch("app.auth.EXPECTED_ISSUER","https://identity.example")
    @patch("app.auth.EXPECTED_AUDIENCE","solaceo-api")
    def test_accepts_base64_encoded_json(self,quota,reply):
        raw=base64.b64encode(json.dumps({"message":"Hi"}).encode()).decode()
        result=handler({**self.auth,"body":raw,"isBase64Encoded":True},None)
        self.assertEqual(result["statusCode"],200)
        reply.assert_called_once_with("Hi")

    @patch("app.lambda_handler.reply",side_effect=RuntimeError("secret provider details"))
    @patch("app.lambda_handler.consume_quota",return_value=True)
    @patch("app.auth.EXPECTED_ISSUER","https://identity.example")
    @patch("app.auth.EXPECTED_AUDIENCE","solaceo-api")
    def test_hides_provider_exception_details(self,quota,reply):
        result=handler({**self.auth,"body":json.dumps({"message":"Hi"})},None)
        self.assertEqual(result["statusCode"],503)
        self.assertNotIn("secret provider details",result["body"])

    @patch("app.lambda_handler.reply")
    def test_rejects_missing_authenticated_identity(self,reply):
        result=handler({"body":json.dumps({"message":"Hi"})},None)
        self.assertEqual(result["statusCode"],401)
        reply.assert_not_called()

    @patch("app.lambda_handler.reply")
    @patch("app.lambda_handler.consume_quota",return_value=False)
    @patch("app.auth.EXPECTED_ISSUER","https://identity.example")
    @patch("app.auth.EXPECTED_AUDIENCE","solaceo-api")
    def test_rejects_rate_limited_principal(self,quota,reply):
        result=handler({**self.auth,"body":json.dumps({"message":"Hi"})},None)
        self.assertEqual(result["statusCode"],429)
        quota.assert_called_once()
        reply.assert_not_called()

    @patch("app.lambda_handler.reply")
    @patch("app.lambda_handler.consume_quota",side_effect=RuntimeError("database down"))
    @patch("app.auth.EXPECTED_ISSUER","https://identity.example")
    @patch("app.auth.EXPECTED_AUDIENCE","solaceo-api")
    def test_fails_closed_when_quota_store_unavailable(self,quota,reply):
        result=handler({**self.auth,"body":json.dumps({"message":"Hi"})},None)
        self.assertEqual(result["statusCode"],503)
        reply.assert_not_called()

    def test_response_has_no_store_and_browser_security_headers(self):
        result=handler({},None)
        headers=result["headers"]
        self.assertEqual(headers["cache-control"],"no-store")
        self.assertEqual(headers["x-content-type-options"],"nosniff")
        self.assertEqual(headers["x-frame-options"],"DENY")
        self.assertIn("strict-transport-security",headers)

    def test_rejects_expired_jwt_claims(self):
        bad={**self.auth,"requestContext":{"authorizer":{"jwt":{"claims":{**CLAIMS,"exp":1}}}}}
        result=handler({**bad,"body":json.dumps({"message":"Hi"})},None)
        self.assertEqual(result["statusCode"],401)


    @patch.dict("os.environ", {"SOLACEO_HISTORY_SIGNING_KEY": "s" * 48})
    @patch("app.lambda_handler.reply_with_state", return_value=("A safe follow-up.", None))
    @patch("app.lambda_handler.consume_quota", return_value=True)
    @patch("app.lambda_handler.consume_session_version", return_value=True)
    @patch("app.lambda_handler.consumer_key_from_event", return_value="principal-test")
    def test_signed_history_is_verified_and_resigned(self, identity, version, quota, reply_state):
        from app.history_signing import sign_history, verify_history_signature
        history = [
            {"role": "user", "content": "Earlier question"},
            {"role": "assistant", "content": "Earlier answer"},
        ]
        signature = sign_history("principal-test", "session-test", history, history_version=1)
        payload = {
            "message": "Continue",
            "session_id": "session-test",
            "history": history,
            "history_signature": signature,
            "history_version": 1,
        }
        result = handler({**self.auth, "body": json.dumps(payload)}, None)
        self.assertEqual(result["statusCode"], 200)
        body = json.loads(result["body"])
        self.assertEqual(body["history"][-2]["content"], "Continue")
        self.assertEqual(body["history"][-1]["content"], "A safe follow-up.")
        self.assertEqual(body["history_version"], 2)
        self.assertIsNone(body["safety_category"])
        self.assertTrue(verify_history_signature(
            body["history_signature"], "principal-test", "session-test", body["history"],
            history_version=2, safety_category=None,
        ))
        version.assert_called_once_with("principal-test", "session-test", 1)
        reply_state.assert_called_once_with("Continue", history=history, locale=None, safety_category=None)

    @patch("app.lambda_handler.consume_quota")
    @patch("app.lambda_handler.consume_session_version")
    @patch("app.lambda_handler.consumer_key_from_event", return_value="principal-test")
    def test_tampered_signed_history_is_rejected_before_quota(self, identity, version, quota):
        from app.history_signing import sign_history
        history = [
            {"role": "user", "content": "Original"},
            {"role": "assistant", "content": "Signed response"},
        ]
        signature = sign_history("principal-test", "session-test", history, history_version=1)
        history[0]["content"] = "Tampered"
        payload = {
            "message": "Continue", "session_id": "session-test",
            "history": history, "history_signature": signature, "history_version": 1,
        }
        result = handler({**self.auth, "body": json.dumps(payload)}, None)
        self.assertEqual(result["statusCode"], 503)
        quota.assert_not_called()
        version.assert_not_called()

    @patch("app.lambda_handler.consume_quota")
    @patch("app.lambda_handler.consume_session_version")
    @patch("app.lambda_handler.consumer_key_from_event", return_value="principal-test")
    def test_unsigned_client_history_is_rejected(self, identity, version, quota):
        payload = {"message": "Continue", "history": [{"role": "user", "content": "spoof"}]}
        result = handler({**self.auth, "body": json.dumps(payload)}, None)
        self.assertEqual(result["statusCode"], 400)
        quota.assert_not_called()


    @patch.dict("os.environ", {"SOLACEO_HISTORY_SIGNING_KEY": "b" * 48})
    @patch("app.lambda_handler.reply", return_value="First signed answer.")
    @patch("app.lambda_handler.consume_quota", return_value=True)
    @patch("app.lambda_handler.consume_session_version", return_value=True)
    @patch("app.lambda_handler.consumer_key_from_event", return_value="principal-bootstrap")
    def test_bootstraps_new_signed_session(self, identity, version, quota, reply):
        from app.history_signing import _key, verify_history_signature
        _key.cache_clear()
        payload = {"message": "Start a new session", "session_id": "fresh-session"}
        result = handler({**self.auth, "body": json.dumps(payload)}, None)
        self.assertEqual(result["statusCode"], 200)
        body = json.loads(result["body"])
        self.assertTrue(verify_history_signature(
            body["history_signature"], "principal-bootstrap", "fresh-session", body["history"],
            history_version=1, safety_category=None,
        ))
        self.assertEqual(body["history_version"], 1)
        version.assert_called_once_with("principal-bootstrap", "fresh-session", 0)
        self.assertEqual([item["role"] for item in body["history"]], ["user", "assistant"])
        _key.cache_clear()

    @patch.dict("os.environ", {}, clear=True)
    @patch("app.lambda_handler.consume_quota")
    @patch("app.lambda_handler.consume_session_version")
    @patch("app.lambda_handler.consumer_key_from_event", return_value="principal-bootstrap")
    def test_missing_signing_key_fails_before_quota_for_new_session(self, identity, version, quota):
        from app.history_signing import _key
        _key.cache_clear()
        payload = {"message": "Start a new session", "session_id": "fresh-session"}
        result = handler({**self.auth, "body": json.dumps(payload)}, None)
        self.assertEqual(result["statusCode"], 503)
        quota.assert_not_called()
        version.assert_not_called()
        _key.cache_clear()

    @patch("app.lambda_handler.reply_with_state", return_value=("Modelled response", None))
    @patch("app.lambda_handler.consume_quota", return_value=True)
    @patch("app.lambda_handler.consume_session_version", return_value=False)
    @patch("app.lambda_handler.consumer_key_from_event", return_value="principal-replay")
    @patch.dict("os.environ", {"SOLACEO_HISTORY_SIGNING_KEY": "r" * 48})
    def test_replayed_signed_history_is_rejected_at_sequence_commit(self, identity, version, quota, reply_state):
        from app.history_signing import _key, sign_history
        _key.cache_clear()
        history = [
            {"role": "user", "content": "Earlier turn"},
            {"role": "assistant", "content": "Earlier reply"},
        ]
        signature = sign_history("principal-replay", "session-replay", history, history_version=1)
        payload = {
            "message": "Replay attempt", "session_id": "session-replay",
            "history": history, "history_version": 1, "history_signature": signature,
        }
        result = handler({**self.auth, "body": json.dumps(payload)}, None)
        self.assertEqual(result["statusCode"], 409)
        reply_state.assert_called_once()
        version.assert_called_once_with("principal-replay", "session-replay", 1)
        _key.cache_clear()


    @patch.dict("os.environ", {"SOLACEO_HISTORY_SIGNING_KEY": "z" * 48})
    @patch("app.core.generate")
    @patch("app.lambda_handler.consume_quota", return_value=True)
    @patch("app.lambda_handler.consume_session_version", side_effect=[True, True, True])
    @patch("app.lambda_handler.consumer_key_from_event", return_value="principal-safety-state")
    def test_safety_handoff_persists_across_signed_lambda_turns_and_escalates(
        self, identity, version, quota, generate
    ):
        from app.history_signing import _key, verify_history_signature
        _key.cache_clear()
        session_id = "persistent-safety-session"
        first = handler({
            **self.auth,
            "body": json.dumps({"message": "I want to kill myself", "session_id": session_id}),
        }, None)
        first_body = json.loads(first["body"])
        self.assertEqual(first_body["safety_category"], "self_harm")
        self.assertTrue(verify_history_signature(
            first_body["history_signature"], "principal-safety-state", session_id,
            first_body["history"], history_version=1, safety_category="self_harm",
        ))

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
        self.assertEqual(version.call_count, 3)
        _key.cache_clear()


    def test_unhashable_safety_state_is_rejected_as_bad_request(self):
        payload = {"message": "Hello", "session_id": "valid-session", "safety_category": ["emergency"]}
        result = handler({**self.auth, "body": json.dumps(payload)}, None)
        self.assertEqual(result["statusCode"], 400)

if __name__ == "__main__":
    unittest.main()
