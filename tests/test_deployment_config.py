import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = (ROOT / "template.yaml").read_text(encoding="utf-8")


class DeploymentConfigurationTests(unittest.TestCase):
    def test_lambda_selects_bedrock_adapter_and_model_parameter(self):
        self.assertIn("SOLACEO_PROVIDER: bedrock", TEMPLATE)
        self.assertIn("BEDROCK_MODEL_ID: !Ref BedrockModelId", TEMPLATE)
        self.assertIn("BedrockModelId:", TEMPLATE)

    def test_registration_is_admin_managed_but_chat_api_is_public(self):
        self.assertIn("Type: AWS::Cognito::UserPool", TEMPLATE)
        # Self sign-up exists but stays off unless AllowPublicSignUp is set to "true".
        self.assertIn(
            "AllowAdminCreateUserOnly: !If [PublicSignUp, false, true]", TEMPLATE
        )
        self.assertRegex(
            TEMPLATE, r'AllowPublicSignUp:\n(?:    .*\n)*?    Default: "false"'
        )
        self.assertIn("GenerateSecret: false", TEMPLATE)
        self.assertIn("ALLOW_USER_SRP_AUTH", TEMPLATE)
        self.assertIn("Type: AWS::SecretsManager::Secret", TEMPLATE)
        self.assertIn("PasswordLength: 64", TEMPLATE)
        self.assertIn(
            "SOLACEO_HISTORY_SIGNING_SECRET_ARN: !Ref HistorySigningSecret", TEMPLATE
        )
        self.assertNotIn("  HistorySigningSecretArn:\n    Type: String", TEMPLATE)
        self.assertNotIn("Authorizer: CognitoJwtAuthorizer", TEMPLATE)
        self.assertNotIn("DefaultAuthorizer:", TEMPLATE)
        self.assertNotIn("Authorizers:", TEMPLATE)
        self.assertNotIn("dynamodb:PutItem", TEMPLATE)
        self.assertNotIn("SOLACEO_PUBLIC_ACCESS", TEMPLATE)
        self.assertNotIn("OidcIssuer:", TEMPLATE)
        self.assertNotIn("AllowedWebOrigin:", TEMPLATE)
        self.assertIn("Default: 25", TEMPLATE)

    def test_bedrock_permission_is_scoped_to_selected_model_and_stack_region(self):
        self.assertIn(
            '!Sub "arn:${AWS::Partition}:bedrock:${AWS::Region}::foundation-model/${BedrockModelId}"',
            TEMPLATE,
        )
        self.assertNotIn(
            "ap-southeast-2::foundation-model/amazon.nova-lite-v1:0", TEMPLATE
        )

    def test_api_gateway_server_errors_trigger_content_free_alarm(self):
        self.assertIn("ApiGateway5xxAlarm:", TEMPLATE)
        self.assertIn("Namespace: AWS/ApiGateway", TEMPLATE)
        self.assertIn("MetricName: 5xx", TEMPLATE)
        self.assertIn("Value: !Ref SolaceoApi", TEMPLATE)
        self.assertIn("AlarmActions: [!Ref BudgetAlertsTopic]", TEMPLATE)


if __name__ == "__main__":
    unittest.main()
