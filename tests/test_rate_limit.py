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
        self.assertEqual(
            key, rate_limit.principal_key("arn:aws:iam::123456789012:user/alice")
        )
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
        allowed = rate_limit.consume_quota(
            "arn:aws:iam::123456789012:user/alice", now=1_800_000_000
        )
        self.assertTrue(allowed)
        table.meta.client.transact_write_items.assert_called_once()
        items = table.meta.client.transact_write_items.call_args.kwargs["TransactItems"]
        self.assertEqual(len(items), 2)
        keys = [item["Update"]["Key"]["quota_key"] for item in items]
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
        table.meta.client.transact_write_items.side_effect = ClientError(
            {
                "Error": {"Code": "TransactionCanceledException", "Message": "quota"},
                "CancellationReasons": [
                    {"Code": "None"},
                    {"Code": "ConditionalCheckFailed"},
                ],
            },
            "TransactWriteItems",
        )
        resource.return_value.Table.return_value = table
        self.assertFalse(
            rate_limit.consume_quota(
                "arn:aws:iam::123456789012:user/alice", now=1_800_000_000
            )
        )
        table.meta.client.transact_write_items.assert_called_once()

    @patch.object(rate_limit, "TABLE_NAME", "quota-table")
    @patch.object(rate_limit.boto3, "resource")
    def test_unknown_transaction_failure_raises_for_fail_closed_handler(self, resource):
        table = self.make_table()
        table.meta.client.transact_write_items.side_effect = ClientError(
            {"Error": {"Code": "TransactionCanceledException", "Message": "conflict"}},
            "TransactWriteItems",
        )
        resource.return_value.Table.return_value = table
        with self.assertRaises(ClientError):
            rate_limit.consume_quota(
                "arn:aws:iam::123456789012:user/alice", now=1_800_000_000
            )

    @patch.object(rate_limit, "TABLE_NAME", "")
    def test_missing_table_configuration_fails_closed(self):
        with self.assertRaises(RuntimeError):
            rate_limit.consume_quota("arn:aws:iam::123456789012:user/alice", table=None)

    @patch.object(rate_limit, "TABLE_NAME", "quota-table")
    @patch.object(rate_limit.boto3, "resource")
    def test_reserves_turn_before_inference_with_hashed_token_and_short_lease(
        self, resource
    ):
        table = self.make_table()
        resource.return_value.Table.return_value = table
        result = rate_limit.reserve_session_turn(
            "verified-principal",
            "session-secret",
            2,
            "reservation-token-value-123456",
            now=1000,
        )
        self.assertTrue(result)
        args = table.meta.client.update_item.call_args.kwargs
        key = args["Key"]["quota_key"]
        self.assertNotIn("verified-principal", key)
        self.assertNotIn("session-secret", key)
        self.assertEqual(args["ExpressionAttributeValues"][":lease"], 1025)
        self.assertEqual(args["ExpressionAttributeValues"][":ttl"], 8200)
        self.assertNotEqual(
            args["ExpressionAttributeValues"][":token"],
            "reservation-token-value-123456",
        )
        self.assertIn("pending_until <= :now", args["ConditionExpression"])
        self.assertIn("session_version = :expected", args["ConditionExpression"])

    @patch.object(rate_limit, "TABLE_NAME", "quota-table")
    @patch.object(rate_limit.boto3, "resource")
    def test_active_turn_lease_rejects_concurrent_request(self, resource):
        table = self.make_table()
        table.meta.client.update_item.side_effect = ClientError(
            {
                "Error": {
                    "Code": "ConditionalCheckFailedException",
                    "Message": "pending",
                }
            },
            "UpdateItem",
        )
        resource.return_value.Table.return_value = table
        self.assertFalse(
            rate_limit.reserve_session_turn(
                "verified-principal",
                "session-secret",
                2,
                "another-reservation-token-123456",
                now=1000,
            )
        )

    @patch.object(rate_limit, "TABLE_NAME", "quota-table")
    @patch.object(rate_limit.boto3, "resource")
    def test_commit_advances_version_only_for_live_reservation_owner(self, resource):
        table = self.make_table()
        resource.return_value.Table.return_value = table
        self.assertTrue(
            rate_limit.commit_session_turn(
                "verified-principal",
                "session-secret",
                2,
                "reservation-token-value-123456",
                now=1010,
            )
        )
        args = table.meta.client.update_item.call_args.kwargs
        self.assertIn("pending_token = :token", args["ConditionExpression"])
        self.assertIn("pending_until > :now", args["ConditionExpression"])
        self.assertEqual(args["ExpressionAttributeValues"][":next"], 3)
        self.assertIn("REMOVE pending_token, pending_until", args["UpdateExpression"])

    @patch.object(rate_limit, "TABLE_NAME", "quota-table")
    @patch.object(rate_limit.boto3, "resource")
    def test_failed_request_can_release_its_own_lease_without_advancing_version(
        self, resource
    ):
        table = self.make_table()
        resource.return_value.Table.return_value = table
        self.assertTrue(
            rate_limit.release_session_turn(
                "verified-principal",
                "session-secret",
                2,
                "reservation-token-value-123456",
            )
        )
        args = table.meta.client.update_item.call_args.kwargs
        self.assertIn("session_version = :expected", args["ConditionExpression"])
        self.assertIn("pending_token = :token", args["ConditionExpression"])
        self.assertEqual(
            args["UpdateExpression"], "REMOVE pending_token, pending_until"
        )

    def test_reservation_lease_is_bounded(self):
        with self.assertRaises(ValueError):
            rate_limit.reserve_session_turn(
                "verified-principal",
                "session-secret",
                0,
                "reservation-token-value-123456",
                lease_seconds=31,
                table=self.make_table(),
            )
        with self.assertRaises(ValueError):
            rate_limit.reserve_session_turn(
                "verified-principal",
                "session-secret",
                0,
                "reservation-token-value-123456",
                lease_seconds=True,
                table=self.make_table(),
            )

    def test_commit_rejects_invalid_version_or_short_owner_token(self):
        table = self.make_table()
        for version, token in (
            (True, "reservation-token-value-123456"),
            (-1, "reservation-token-value-123456"),
            (1, "short"),
        ):
            with self.subTest(version=version, token=token):
                with self.assertRaises(ValueError):
                    rate_limit.commit_session_turn(
                        "verified-principal",
                        "session-secret",
                        version,
                        token,
                        table=table,
                    )
        table.meta.client.update_item.assert_not_called()

    def test_release_rejects_invalid_version_or_short_owner_token(self):
        table = self.make_table()
        for version, token in (
            (True, "reservation-token-value-123456"),
            (-1, "reservation-token-value-123456"),
            (1, "short"),
        ):
            with self.subTest(version=version, token=token):
                with self.assertRaises(ValueError):
                    rate_limit.release_session_turn(
                        "verified-principal",
                        "session-secret",
                        version,
                        token,
                        table=table,
                    )
        table.meta.client.update_item.assert_not_called()

    def test_session_key_and_reservation_digest_reject_malformed_inputs(self):
        for session_id in ("", "x" * 129):
            with self.subTest(session_length=len(session_id)):
                with self.assertRaises(ValueError):
                    rate_limit._session_item_key("principal", session_id)
        for version, token in (
            (True, "reservation-token-value-123456"),
            (-1, "reservation-token-value-123456"),
            (0, "short"),
        ):
            with self.subTest(version=version, token=token):
                with self.assertRaises(ValueError):
                    rate_limit._reservation_token_digest(version, token)

    @patch.object(rate_limit, "TABLE_NAME", "quota-table")
    @patch.object(rate_limit.boto3, "resource")
    def test_initial_session_reservation_uses_uninitialized_version_condition(
        self, resource
    ):
        table = self.make_table()
        resource.return_value.Table.return_value = table
        self.assertTrue(
            rate_limit.reserve_session_turn(
                "verified-principal",
                "session-secret",
                0,
                "reservation-token-value-123456",
                now=1000,
            )
        )
        condition = table.meta.client.update_item.call_args.kwargs[
            "ConditionExpression"
        ]
        self.assertIn("attribute_not_exists(session_version)", condition)
        self.assertIn("session_version = :zero", condition)

    @patch.object(rate_limit, "TABLE_NAME", "quota-table")
    @patch.object(rate_limit.boto3, "resource")
    def test_nonconditional_reservation_storage_failure_propagates(self, resource):
        table = self.make_table()
        table.meta.client.update_item.side_effect = ClientError(
            {"Error": {"Code": "InternalServerError", "Message": "unavailable"}},
            "UpdateItem",
        )
        resource.return_value.Table.return_value = table
        with self.assertRaises(ClientError):
            rate_limit.reserve_session_turn(
                "verified-principal",
                "session-secret",
                1,
                "reservation-token-value-123456",
                table=table,
            )

    @patch.object(rate_limit, "TABLE_NAME", "quota-table")
    def test_commit_and_release_conditional_mismatches_return_false(self):
        table = self.make_table()
        table.meta.client.update_item.side_effect = ClientError(
            {
                "Error": {
                    "Code": "ConditionalCheckFailedException",
                    "Message": "stale owner",
                }
            },
            "UpdateItem",
        )
        self.assertFalse(
            rate_limit.commit_session_turn(
                "verified-principal",
                "session-secret",
                1,
                "reservation-token-value-123456",
                table=table,
            )
        )
        self.assertFalse(
            rate_limit.release_session_turn(
                "verified-principal",
                "session-secret",
                1,
                "reservation-token-value-123456",
                table=table,
            )
        )
        self.assertEqual(table.meta.client.update_item.call_count, 2)

    @patch.object(rate_limit, "TABLE_NAME", "")
    def test_missing_table_configuration_fails_closed_for_all_store_operations(self):
        for operation in (
            lambda: rate_limit.reserve_session_turn(
                "principal", "session", 0, "reservation-token-value-123456"
            ),
            lambda: rate_limit.commit_session_turn(
                "principal", "session", 0, "reservation-token-value-123456"
            ),
            lambda: rate_limit.release_session_turn(
                "principal", "session", 0, "reservation-token-value-123456"
            ),
        ):
            with self.assertRaises(RuntimeError):
                operation()


if __name__ == "__main__":
    unittest.main()
