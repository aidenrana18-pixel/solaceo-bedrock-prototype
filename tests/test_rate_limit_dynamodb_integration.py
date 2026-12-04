"""Real DynamoDB integration tests. Run only through run_dynamodb_integration.py."""

import os
import secrets
import unittest
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import boto3

from app import rate_limit


@unittest.skipUnless(
    os.getenv("SOLACEO_DDB_INTEGRATION_TABLE"),
    "Set up a disposable DynamoDB table with tools/evaluation/run_dynamodb_integration.py",
)
class DynamoDBReservationIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        endpoint = os.getenv("SOLACEO_DDB_INTEGRATION_ENDPOINT")
        region = os.getenv("AWS_REGION", "ap-southeast-2")
        kwargs = {"region_name": region}
        if endpoint:
            kwargs.update(aws_access_key_id="local", aws_secret_access_key="local")
            kwargs["endpoint_url"] = endpoint
        session = boto3.Session(
            profile_name=os.getenv("AWS_PROFILE") or None, region_name=region
        )
        cls.resource = session.resource("dynamodb", **kwargs)
        cls.table = cls.resource.Table(os.environ["SOLACEO_DDB_INTEGRATION_TABLE"])
        cls.table.load()

    def new_session(self):
        return f"integration-{secrets.token_urlsafe(18)}"

    def new_token(self):
        return secrets.token_urlsafe(32)

    def test_simultaneous_same_version_reservations_have_exactly_one_winner(self):
        principal = "integration-principal-concurrency"
        workers = 24
        rounds = 5
        for round_number in range(rounds):
            session_id = self.new_session()
            barrier = Barrier(workers)
            tokens = [self.new_token() for _ in range(workers)]

            def reserve(index, barrier=barrier, session_id=session_id, tokens=tokens):
                barrier.wait(timeout=10)
                return index, rate_limit.reserve_session_turn(
                    principal,
                    session_id,
                    0,
                    tokens[index],
                    now=10_000,
                    table=self.table,
                )

            with ThreadPoolExecutor(max_workers=workers) as pool:
                results = list(pool.map(reserve, range(workers)))
            winners = [index for index, accepted in results if accepted]
            self.assertEqual(
                len(winners),
                1,
                f"round {round_number}: expected one reservation winner, got {len(winners)}",
            )
            winner_token = tokens[winners[0]]
            self.assertTrue(
                rate_limit.commit_session_turn(
                    principal, session_id, 0, winner_token, now=10_001, table=self.table
                )
            )
            self.assertFalse(
                rate_limit.reserve_session_turn(
                    principal,
                    session_id,
                    0,
                    self.new_token(),
                    now=10_002,
                    table=self.table,
                )
            )

    def test_expired_lease_can_be_reclaimed_but_old_owner_cannot_commit(self):
        principal, session_id = "integration-expiry", self.new_session()
        old_token, new_token = self.new_token(), self.new_token()
        self.assertTrue(
            rate_limit.reserve_session_turn(
                principal,
                session_id,
                0,
                old_token,
                now=20_000,
                lease_seconds=25,
                table=self.table,
            )
        )
        self.assertTrue(
            rate_limit.reserve_session_turn(
                principal,
                session_id,
                0,
                new_token,
                now=20_025,
                lease_seconds=25,
                table=self.table,
            )
        )
        self.assertFalse(
            rate_limit.commit_session_turn(
                principal, session_id, 0, old_token, now=20_026, table=self.table
            )
        )
        self.assertTrue(
            rate_limit.commit_session_turn(
                principal, session_id, 0, new_token, now=20_026, table=self.table
            )
        )

    def test_release_is_owner_bound_and_does_not_advance_version(self):
        principal, session_id = "integration-release", self.new_session()
        owner, stranger = self.new_token(), self.new_token()
        self.assertTrue(
            rate_limit.reserve_session_turn(
                principal, session_id, 0, owner, now=30_000, table=self.table
            )
        )
        self.assertFalse(
            rate_limit.release_session_turn(
                principal, session_id, 0, stranger, table=self.table
            )
        )
        self.assertFalse(
            rate_limit.reserve_session_turn(
                principal, session_id, 0, self.new_token(), now=30_001, table=self.table
            )
        )
        self.assertTrue(
            rate_limit.release_session_turn(
                principal, session_id, 0, owner, table=self.table
            )
        )
        retry = self.new_token()
        self.assertTrue(
            rate_limit.reserve_session_turn(
                principal, session_id, 0, retry, now=30_002, table=self.table
            )
        )
        self.assertTrue(
            rate_limit.commit_session_turn(
                principal, session_id, 0, retry, now=30_003, table=self.table
            )
        )

    def test_session_isolation_is_bound_to_authenticated_principal(self):
        session_id = self.new_session()
        first, second = self.new_token(), self.new_token()
        self.assertTrue(
            rate_limit.reserve_session_turn(
                "integration-owner-a",
                session_id,
                0,
                first,
                now=40_000,
                table=self.table,
            )
        )
        self.assertTrue(
            rate_limit.reserve_session_turn(
                "integration-owner-b",
                session_id,
                0,
                second,
                now=40_000,
                table=self.table,
            )
        )

    def test_item_contains_only_hashed_identifiers_and_reservation_digest(self):
        principal, session_id, token = (
            "private-integration-principal",
            self.new_session(),
            self.new_token(),
        )
        self.assertTrue(
            rate_limit.reserve_session_turn(
                principal, session_id, 0, token, now=50_000, table=self.table
            )
        )
        key = rate_limit._session_item_key(principal, session_id)
        item = self.table.get_item(Key={"quota_key": key}, ConsistentRead=True)["Item"]
        self.assertEqual(
            set(item),
            {
                "quota_key",
                "session_version",
                "pending_token",
                "pending_until",
                "expires_at",
            },
        )
        self.assertNotIn(principal, str(item))
        self.assertNotIn(session_id, str(item))
        self.assertNotIn(token, str(item))
        self.assertEqual(len(item["pending_token"]), 64)


if __name__ == "__main__":
    unittest.main()
