import unittest

from tools.evaluation.run_dynamodb_integration import validate_local_endpoint


class DynamoDBIntegrationRunnerGuardTests(unittest.TestCase):
    def test_accepts_loopback_dynamodb_local_endpoint(self):
        validate_local_endpoint("http://127.0.0.1:8000")
        validate_local_endpoint("http://localhost:8000")

    def test_rejects_remote_aws_endpoint_in_local_mode(self):
        with self.assertRaises(ValueError):
            validate_local_endpoint("https://dynamodb.ap-southeast-2.amazonaws.com")

    def test_rejects_https_and_missing_port(self):
        with self.assertRaises(ValueError):
            validate_local_endpoint("https://localhost:8000")
        with self.assertRaises(ValueError):
            validate_local_endpoint("http://localhost")


if __name__ == "__main__":
    unittest.main()
