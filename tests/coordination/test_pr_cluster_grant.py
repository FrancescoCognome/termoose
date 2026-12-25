from __future__ import annotations

import hashlib
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from coordination.worker.pr_cluster_grant import (
    GrantLedgerError, GrantPolicy, RunGrantLedger, identity_from_request, preview_grant,
)
from coordination.worker.pr_cluster_prepare import OPERATION_ID as PREPARE_ID
from coordination.worker.pr_cluster_audit_stage import OPERATION_ID as AUDIT_ID
from coordination.worker.pr_cluster_lock import pr_cluster_session_lock

BOOT_A = "11111111-1111-4111-8111-111111111111"
BOOT_B = "22222222-2222-4222-8222-222222222222"
DIGEST = hashlib.sha256(b"test").hexdigest()
REQUEST = {
    "request_id": "11111111-1111-4111-8111-111111111111",
    "repository": "FrancescoCognome/termoose",
    "repository_id": 1473002773,
    "pull_request": {
        "number": 216,
        "base": {"ref": "main", "sha": "a" * 40},
        "head": {"ref": "feature", "sha": "b" * 40},
    },
    "operation_ids": [PREPARE_ID, AUDIT_ID],
}


class FakeClock:
    def __init__(self):
        self.now, self.boot = 10_000_000_000, BOOT_A

    def clock(self):
        return self.now

    def boot_id(self):
        return self.boot


class GrantLedgerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name) / "home"
        self.home.mkdir(mode=0o700)
        self.home.chmod(0o700)
        self.clock = FakeClock()
        self.policy = GrantPolicy("test-v1", DIGEST, 1200, 7200)
        self.ledger = self.make_ledger()

    def tearDown(self):
        self.temp.cleanup()

    def make_ledger(self):
        return RunGrantLedger(self.home, clock_ns=self.clock.clock, boot_id_reader=self.clock.boot_id)

    def issue(self, *, ttl=None, request=None, confirmed=True):
        selected = REQUEST if request is None else request
        preview = preview_grant(
            selected, policy=self.policy, component_digest=DIGEST,
            requested_ttl_seconds=ttl,
        )
        return self.ledger.issue_grant(
            selected, policy=self.policy, component_digest=DIGEST,
            requested_ttl_seconds=ttl, confirmed=confirmed,
            confirmation_digest=preview["summary_digest"],
        )

    def claim(self, grant_id, *, request=None):
        return self.ledger.claim_run(
            grant_id, REQUEST if request is None else request, policy=self.policy, component_digest=DIGEST,
        )

    def test_preview_shows_effective_ttl_and_confirmation_is_bound_to_summary(self):
        preview = preview_grant(REQUEST, policy=self.policy, component_digest=DIGEST, requested_ttl_seconds=3600)
        self.assertEqual(preview["effective_ttl_seconds"], 3600)
        self.assertEqual(preview["policy_version"], self.policy.version)
        with self.assertRaises(GrantLedgerError):
            self.ledger.issue_grant(
                REQUEST, policy=self.policy, component_digest=DIGEST,
                requested_ttl_seconds=3600, confirmed=True,
                confirmation_digest="0" * 64,
            )
        self.assertTrue(self.issue(ttl=3600))
        changed_request = {**REQUEST, "request_id": "different"}
        with self.assertRaises(GrantLedgerError):
            self.ledger.issue_grant(
                changed_request, policy=self.policy, component_digest=DIGEST,
                requested_ttl_seconds=3600, confirmed=True,
                confirmation_digest=preview["summary_digest"],
            )

    def test_explicit_confirmation_and_private_database(self):
        with self.assertRaises(GrantLedgerError):
            self.issue(confirmed=False)
        grant_id = self.issue()
        self.assertEqual(self.ledger.path.stat().st_mode & 0o777, 0o600)
        with self.ledger._db() as db:
            row = db.execute(
                "SELECT policy_version,ttl_seconds,confirmation_digest,status FROM grants WHERE grant_id=?",
                (grant_id,),
            ).fetchone()
        self.assertEqual(row["policy_version"], self.policy.version)
        self.assertEqual(row["ttl_seconds"], 1200)
        self.assertEqual(row["status"], "available")
        self.assertRegex(row["confirmation_digest"], r"^[0-9a-f]{64}$")
        self.assertEqual(self.ledger.directory.stat().st_mode & 0o777, 0o700)
        with self.ledger._db() as db:
            self.assertEqual(str(db.execute("PRAGMA journal_mode").fetchone()[0]).lower(), "wal")
            self.assertEqual(db.execute("PRAGMA synchronous").fetchone()[0], 2)

    def test_policy_cannot_silently_change_the_approved_default(self):
        changed = GrantPolicy("test-v2", DIGEST, 600, 7200)
        with self.assertRaises(GrantLedgerError):
            changed.validate()

    def test_ttl_override_is_positive_and_policy_bounded(self):
        self.issue(ttl=7200)
        for value in (0, -1, 7201, True, "1200"):
            with self.subTest(value=value), self.assertRaises(GrantLedgerError):
                self.issue(ttl=value)

    def test_preflight_failure_does_not_consume_grant(self):
        grant = self.issue()
        with self.assertRaises(GrantLedgerError):
            self.claim(grant, request={**REQUEST, "request_id": "different"})
        run = self.claim(grant)
        self.assertEqual(self.ledger.get_run(run)["status"], "claimed")

    def test_claim_creates_one_run_with_ordered_pending_stages(self):
        run = self.ledger.get_run(self.claim(self.issue()))
        self.assertEqual(run["status"], "claimed")
        self.assertEqual([x["operation_id"] for x in run["stages"]], [PREPARE_ID, AUDIT_ID])
        self.assertEqual([x["status"] for x in run["stages"]], ["pending", "pending"])

    def test_second_claim_and_second_stage_outcome_are_rejected(self):
        grant = self.issue()
        run = self.claim(grant)
        with self.assertRaises(GrantLedgerError):
            self.claim(grant)
        self.assertEqual(self.ledger.record_stage_outcome(run, PREPARE_ID, "succeeded"), "claimed")
        with self.assertRaises(GrantLedgerError):
            self.ledger.record_stage_outcome(run, PREPARE_ID, "succeeded")

    def test_stage_outcomes_are_monotonic_and_aggregate(self):
        run = self.claim(self.issue())
        self.assertEqual(self.ledger.record_stage_outcome(run, PREPARE_ID, "succeeded"), "claimed")
        self.assertEqual(self.ledger.record_stage_outcome(run, AUDIT_ID, "succeeded"), "completed")
        self.assertEqual(self.ledger.get_run(run)["status"], "completed")

    def test_in_doubt_stage_marks_remaining_stages_and_prevents_replay(self):
        run = self.claim(self.issue())
        self.assertEqual(self.ledger.record_stage_outcome(run, PREPARE_ID, "in_doubt"), "in_doubt")
        self.assertEqual([x["status"] for x in self.ledger.get_run(run)["stages"]], ["in_doubt", "in_doubt"])
        with self.assertRaises(GrantLedgerError):
            self.ledger.record_stage_outcome(run, AUDIT_ID, "succeeded")

    def test_new_ledger_session_marks_unfinished_run_in_doubt_even_same_boot(self):
        run = self.claim(self.issue())
        self.ledger = self.make_ledger()
        with self.assertRaises(GrantLedgerError):
            self.ledger.recover_abandoned_runs(lock_lease=None)
        with pr_cluster_session_lock(self.home) as lease:
            self.ledger.recover_abandoned_runs(lock_lease=lease)
        result = self.ledger.get_run(run)
        self.assertEqual(result["status"], "in_doubt")
        self.assertEqual([x["status"] for x in result["stages"]], ["in_doubt", "in_doubt"])

    def test_boot_change_expires_unclaimed_grants_and_marks_run_in_doubt(self):
        unused, active = self.issue(), self.issue()
        run = self.claim(active)
        self.ledger.record_stage_outcome(run, PREPARE_ID, "succeeded")
        self.clock.boot = BOOT_B
        self.ledger = self.make_ledger()
        with pr_cluster_session_lock(self.home) as lease:
            self.ledger.recover_abandoned_runs(lock_lease=lease)
        with self.assertRaises(GrantLedgerError):
            self.claim(unused)
        result = self.ledger.get_run(run)
        self.assertEqual(result["status"], "in_doubt")
        self.assertEqual([x["status"] for x in result["stages"]], ["succeeded", "in_doubt"])

    def test_expired_grant_cannot_be_claimed(self):
        grant = self.issue(ttl=1)
        self.clock.now += 1_000_000_000
        with self.assertRaises(GrantLedgerError):
            self.claim(grant)

    def test_ttl_expiry_does_not_cancel_a_run_already_claimed(self):
        grant = self.issue(ttl=1)
        self.clock.now += 500_000_000
        run = self.claim(grant)
        self.clock.now += 2_000_000_000
        self.assertEqual(self.ledger.record_stage_outcome(run, PREPARE_ID, "succeeded"), "claimed")
        self.assertEqual(self.ledger.record_stage_outcome(run, AUDIT_ID, "succeeded"), "completed")

    def test_policy_request_and_component_changes_invalidate_grant(self):
        grant = self.issue()
        changed_policy = GrantPolicy("test-v2", hashlib.sha256(b"changed").hexdigest(), 1200, 7200)
        with self.assertRaises(GrantLedgerError):
            self.ledger.claim_run(grant, REQUEST, policy=changed_policy, component_digest=DIGEST)
        changed = {**REQUEST, "pull_request": {**REQUEST["pull_request"], "head": {"ref": "feature", "sha": "c" * 40}}}
        with self.assertRaises(GrantLedgerError):
            self.claim(grant, request=changed)
        with self.assertRaises(GrantLedgerError):
            self.ledger.claim_run(grant, REQUEST, policy=self.policy, component_digest=hashlib.sha256(b"other").hexdigest())

    def test_concurrent_claims_have_exactly_one_winner(self):
        grant = self.issue()
        barrier = threading.Barrier(2)
        def attempt():
            barrier.wait()
            try:
                return self.claim(grant)
            except GrantLedgerError:
                return None
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: attempt(), range(2)))
        self.assertEqual(sum(value is not None for value in results), 1)

    def test_unknown_operation_and_invalid_digest_are_rejected(self):
        with self.assertRaises(GrantLedgerError):
            identity_from_request({**REQUEST, "operation_ids": ["tab.pr.unknown.v1"]}, component_digest=DIGEST)
        with self.assertRaises(GrantLedgerError):
            identity_from_request(REQUEST, component_digest="invalid")

    def test_database_symlink_is_rejected(self):
        path = self.ledger.path
        path.unlink()
        target = self.home / "outside.sqlite3"
        target.write_bytes(b"not a database")
        path.symlink_to(target)
        with self.assertRaises(GrantLedgerError):
            self.make_ledger()


if __name__ == "__main__":
    unittest.main()
