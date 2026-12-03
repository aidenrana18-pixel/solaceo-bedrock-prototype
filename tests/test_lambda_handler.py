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
        self.assertEqual(handler({"body":" "*20001},None)["statusCode"],413)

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

if __name__=="__main__": unittest.main()
