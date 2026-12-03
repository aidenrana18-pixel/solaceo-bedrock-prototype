import unittest
from unittest.mock import MagicMock, patch
from botocore.exceptions import ClientError
from app import rate_limit


class RateLimitTests(unittest.TestCase):
    def make_table(self):
        table = MagicMock()
        table.name = "quota-table"
        return table

    def test_principal_key_is_stable_and_does_not_expose_identity(self):
        key = rate_limit.principal_key("arn:aws:iam::123456789012:user/alice")
        self.assertEqual(key, rate_limit.principal_key("arn:aws:iam::123456789012:user/alice"))
        self.assertNotIn("alice", key)
        self.assertEqual(len(key), 64)

    def test_missing_principal_is_rejected(self):
        with self.assertRaises(ValueError):
            rate_limit.principal_key("")

    @patch.object(rate_limit, "TABLE_NAME", "quota-table")
    @patch.object(rate_limit.boto3, "resource")
    def test_consumes_minute_and_daily_counters_in_one_transaction(self, resource):
        table = self.make_table()
        resource.return_value.Table.return_value = table
        allowed = rate_limit.consume_quota("arn:aws:iam::123456789012:user/alice", now=1_800_000_000)
        self.assertTrue(allowed)
        table.meta.client.transact_write_items.assert_called_once()
        items = table.meta.client.transact_write_items.call_args.kwargs["TransactItems"]
        self.assertEqual(len(items), 2)
        keys = [item["Update"]["Key"]["quota_key"]["S"] for item in items]
        self.assertTrue(any("#m#" in key for key in keys))
        self.assertTrue(any("#d#" in key for key in keys))
        self.assertNotIn("alice", "".join(keys))
        for item in items:
            self.assertIn("ConditionExpression", item["Update"])
            self.assertIn("request_count", item["Update"]["UpdateExpression"])

    @patch.object(rate_limit, "TABLE_NAME", "quota-table")
    @patch.object(rate_limit.boto3, "resource")
    def test_conditional_quota_failure_rejects_entire_transaction(self, resource):
        table = self.make_table()
        table.meta.client.transact_write_items.side_effect = ClientError({
            "Error": {"Code": "TransactionCanceledException", "Message": "quota"},
            "CancellationReasons": [
                {"Code": "None"}, {"Code": "ConditionalCheckFailed"}
            ],
        }, "TransactWriteItems")
        resource.return_value.Table.return_value = table
        self.assertFalse(rate_limit.consume_quota("arn:aws:iam::123456789012:user/alice", now=1_800_000_000))
        table.meta.client.transact_write_items.assert_called_once()

    @patch.object(rate_limit, "TABLE_NAME", "quota-table")
    @patch.object(rate_limit.boto3, "resource")
    def test_unknown_transaction_failure_raises_for_fail_closed_handler(self, resource):
        table = self.make_table()
        table.meta.client.transact_write_items.side_effect = ClientError({
            "Error": {"Code": "TransactionCanceledException", "Message": "conflict"}
        }, "TransactWriteItems")
        resource.return_value.Table.return_value = table
        with self.assertRaises(ClientError):
            rate_limit.consume_quota("arn:aws:iam::123456789012:user/alice", now=1_800_000_000)

    @patch.object(rate_limit, "TABLE_NAME", "")
    def test_missing_table_configuration_fails_closed(self):
        with self.assertRaises(RuntimeError):
            rate_limit.consume_quota("arn:aws:iam::123456789012:user/alice", table=None)


if __name__ == "__main__":
    unittest.main()
