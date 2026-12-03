import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = (ROOT / "template.yaml").read_text(encoding="utf-8")


class DeploymentConfigurationTests(unittest.TestCase):
    def test_lambda_selects_bedrock_adapter_and_model_parameter(self):
        self.assertIn("SOLACEO_PROVIDER: bedrock", TEMPLATE)
        self.assertIn("BEDROCK_MODEL_ID: !Ref BedrockModelId", TEMPLATE)
        self.assertIn("BedrockModelId:", TEMPLATE)

    def test_bedrock_permission_is_scoped_to_selected_model_and_stack_region(self):
        self.assertIn('!Sub "arn:${AWS::Partition}:bedrock:${AWS::Region}::foundation-model/${BedrockModelId}"', TEMPLATE)
        self.assertNotIn("ap-southeast-2::foundation-model/amazon.nova-lite-v1:0", TEMPLATE)


if __name__ == "__main__":
    unittest.main()
