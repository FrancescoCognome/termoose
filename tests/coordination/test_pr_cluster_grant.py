from __future__ import annotations

import hashlib
import json
import sqlite3
import tempfile
import unittest

from jsonschema import Draft202012Validator, FormatChecker
from pathlib import Path

from coordination.worker.pr_cluster_grant import (
    GrantLedgerError, GrantPolicy, RunGrantLedger, identity_from_request, preview_grant,
)
from coordination.worker.pr_cluster_prepare import OPERATION_ID as PREPARE_ID
from coordination.worker.pr_cluster_audit_stage import OPERATION_ID as AUDIT_ID
from coordination.worker.pr_cluster_lock import pr_cluster_session_lock
from coordination.worker.pr_cluster_receipt_readback import ReceiptReadbackResult

ROOT = Path(__file__).resolve().parents[2]
RECEIPT_SCHEMA = json.loads(
    (ROOT / "packages/contracts/v1/tab-pr-cluster-receipt-v1.schema.json").read_text(encoding="utf-8")
)
RECEIPT_VALIDATOR = Draft202012Validator(RECEIPT_SCHEMA, format_checker=FormatChecker())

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

    def issue(self, lease, *, ttl=None, request=None):
        selected = REQUEST if request is None else request
        preview = preview_grant(
            selected, policy=self.policy, component_digest=DIGEST,
            requested_ttl_seconds=ttl,
        )
        return self.ledger.issue_grant(
            selected, policy=self.policy, component_digest=DIGEST,
            requested_ttl_seconds=ttl, confirmed=True,
            confirmation_digest=preview["summary_digest"], lock_lease=lease,
        )

    def claim(self, lease, grant_id, *, request=None):
        return self.ledger.claim_run(
            grant_id, REQUEST if request is None else request,
            policy=self.policy, component_digest=DIGEST, lock_lease=lease,
        )

    def start_session(self):
        context = pr_cluster_session_lock(self.home)
        lease = context.__enter__()
        self.ledger.initialize(lock_lease=lease)
        self.ledger.recover_abandoned_runs(lock_lease=lease)
        return context, lease

    def test_ledger_constructor_does_not_create_persistent_state(self):
        self.assertFalse(self.ledger.directory.exists())
        self.assertFalse(self.ledger.path.exists())

    def test_preview_contains_full_effects_risk_credentials_and_ttl(self):
        preview = preview_grant(
            REQUEST, policy=self.policy, component_digest=DIGEST,
            requested_ttl_seconds=3600,
        )
        self.assertEqual(preview["effective_ttl_seconds"], 3600)
        self.assertEqual(preview["policy_version"], self.policy.version)
        self.assertEqual(len(preview["operations"]), 2)
        prepare = preview["operations"][0]
        self.assertEqual(prepare["operation_id"], PREPARE_ID)
        self.assertTrue(prepare["description"])
        self.assertTrue(prepare["effects"])
        self.assertTrue(prepare["preconditions"])
        self.assertTrue(prepare["risk_class"])
        self.assertTrue(prepare["credentials_involved"])
        self.assertFalse(prepare["dispatch_enabled"])
        self.assertTrue(prepare["grant_eligible"])
        self.assertEqual(preview["operations"][1]["operation_id"], AUDIT_ID)
        self.assertEqual(preview["operations"][1]["credentials_involved"], [])

    def test_explicit_token_mode_preserves_the_original_grant_preview(self):
        default_preview = preview_grant(
            REQUEST, policy=self.policy, component_digest=DIGEST,
        )
        explicit_token_preview = preview_grant(
            REQUEST, policy=self.policy, component_digest=DIGEST,
            fetch_auth_mode="token",
        )
        self.assertEqual(explicit_token_preview, default_preview)

    def test_anonymous_fetch_preview_binds_no_credentials_and_no_fallback(self):
        preview = preview_grant(
            REQUEST, policy=self.policy, component_digest=DIGEST,
            fetch_auth_mode="anonymous",
        )
        self.assertEqual(preview["fetch_auth_mode"], "anonymous")
        prepare = preview["operations"][0]
        self.assertEqual(prepare["credentials_involved"], [])
        self.assertTrue(any("anonymous HTTPS Git fetch" in effect for effect in prepare["effects"]))
        self.assertTrue(any("never falls back to credentials" in item for item in prepare["preconditions"]))
        self.assertEqual(preview["operations"][1]["credentials_involved"], [])

    def test_no_persistence_preview_binds_disabled_effects_and_preconditions(self):
        default_preview = preview_grant(
            REQUEST, policy=self.policy, component_digest=DIGEST,
        )
        preview = preview_grant(
            REQUEST, policy=self.policy, component_digest=DIGEST,
            report_persistence="disabled",
        )
        self.assertEqual(preview["report_persistence"], "disabled")
        self.assertNotEqual(preview["summary_digest"], default_preview["summary_digest"])
        prepare, audit = preview["operations"]
        self.assertTrue(any("audit-only synthetic self-test without report-store access" in item
                            for item in prepare["effects"]))
        self.assertFalse(any("private report-store round-trip" in item for item in prepare["effects"]))
        self.assertFalse(any(item.startswith("Persist the redacted full audit report")
                             for item in audit["effects"]))
        self.assertEqual(audit["effect_class"], "local_read_with_home_lock_no_report_write")
        self.assertEqual(audit["risk_class"], "local_read_with_home_lock")
        self.assertIn("without persisting", audit["description"])
        self.assertTrue(any("do not persist it" in item for item in audit["effects"]))
        self.assertTrue(any("No report-store read or write is permitted" in item
                            for item in audit["preconditions"]))

    def test_invalid_report_persistence_mode_is_rejected(self):
        with self.assertRaises(GrantLedgerError):
            preview_grant(
                REQUEST, policy=self.policy, component_digest=DIGEST,
                report_persistence="automatic",
            )

    def test_invalid_fetch_auth_mode_is_rejected(self):
        with self.assertRaises(GrantLedgerError):
            preview_grant(
                REQUEST, policy=self.policy, component_digest=DIGEST,
                fetch_auth_mode="automatic",
            )

    def test_no_persistence_grant_issuance_recomputes_the_same_selected_preview(self):
        context, lease = self.start_session()
        try:
            preview = preview_grant(
                REQUEST, policy=self.policy, component_digest=DIGEST,
                report_persistence="disabled",
            )
            grant_id = self.ledger.issue_grant(
                REQUEST, policy=self.policy, component_digest=DIGEST,
                report_persistence="disabled",
                confirmed=True, confirmation_digest=preview["summary_digest"],
                lock_lease=lease,
            )
            self.assertTrue(grant_id)
        finally:
            context.__exit__(None, None, None)

    def test_metadata_only_operations_are_not_grantable(self):
        with self.assertRaises(GrantLedgerError):
            identity_from_request(
                {**REQUEST, "operation_ids": ["tab.pr.snapshot.v1"]},
                component_digest=DIGEST,
            )
        with self.assertRaises(GrantLedgerError):
            identity_from_request(
                {**REQUEST, "operation_ids": ["tab.pr.reconcile_receipt.v1"]},
                component_digest=DIGEST,
            )
        with self.assertRaises(GrantLedgerError):
            identity_from_request(
                {**REQUEST, "operation_ids": [AUDIT_ID, PREPARE_ID]},
                component_digest=DIGEST,
            )

    def test_recovery_is_mandatory_before_any_grant_mutation(self):
        with pr_cluster_session_lock(self.home) as lease:
            self.ledger.initialize(lock_lease=lease)
            preview = preview_grant(REQUEST, policy=self.policy, component_digest=DIGEST)
            with self.assertRaises(GrantLedgerError):
                self.ledger.issue_grant(
                    REQUEST, policy=self.policy, component_digest=DIGEST,
                    confirmed=True, confirmation_digest=preview["summary_digest"],
                    lock_lease=lease,
                )
            self.ledger.recover_abandoned_runs(lock_lease=lease)
            self.assertTrue(self.issue(lease))

    def test_grant_issue_claim_and_outcomes_require_same_active_session(self):
        context, lease = self.start_session()
        try:
            grant = self.issue(lease)
            run = self.claim(lease, grant)
            self.assertEqual(self.ledger.get_run(run)["status"], "claimed")
            self.assertEqual(
                self.ledger.record_stage_outcome(run, PREPARE_ID, "succeeded", lock_lease=lease),
                "claimed",
            )
            self.assertEqual(
                self.ledger.record_stage_outcome(run, AUDIT_ID, "succeeded", lock_lease=lease),
                "completed",
            )
            with self.assertRaises(GrantLedgerError):
                self.claim(lease, grant)
        finally:
            context.__exit__(None, None, None)

    def test_available_grant_is_invalidated_by_new_session_on_same_boot(self):
        context_a, lease_a = self.start_session()
        grant = self.issue(lease_a)
        session_a = lease_a.session_id
        context_a.__exit__(None, None, None)

        context_b, lease_b = self.start_session()
        try:
            self.assertNotEqual(session_a, lease_b.session_id)
            with self.assertRaises(GrantLedgerError):
                self.claim(lease_b, grant)
            with self.ledger._db() as db:
                row = db.execute("SELECT status,session_id FROM grants WHERE grant_id=?", (grant,)).fetchone()
            self.assertEqual(row["status"], "expired")
            self.assertEqual(row["session_id"], session_a)
        finally:
            context_b.__exit__(None, None, None)

    def test_claimed_run_from_previous_session_becomes_in_doubt_same_boot(self):
        context_a, lease_a = self.start_session()
        grant = self.issue(lease_a)
        run = self.claim(lease_a, grant)
        context_a.__exit__(None, None, None)

        context_b, lease_b = self.start_session()
        try:
            result = self.ledger.get_run(run)
            self.assertEqual(result["status"], "in_doubt")
            self.assertEqual([x["status"] for x in result["stages"]], ["in_doubt", "in_doubt"])
        finally:
            context_b.__exit__(None, None, None)

    def test_writes_without_lease_or_after_lease_exit_are_rejected(self):
        context, lease = self.start_session()
        preview = preview_grant(REQUEST, policy=self.policy, component_digest=DIGEST)
        with self.assertRaises(TypeError):
            self.ledger.issue_grant(
                REQUEST, policy=self.policy, component_digest=DIGEST,
                confirmed=True, confirmation_digest=preview["summary_digest"],
            )
        grant = self.issue(lease)
        context.__exit__(None, None, None)
        with self.assertRaises(GrantLedgerError):
            self.ledger.claim_run(
                grant, REQUEST, policy=self.policy, component_digest=DIGEST,
                lock_lease=lease,
            )

    def test_boot_change_expires_grant_and_marks_claimed_run_in_doubt(self):
        context_a, lease_a = self.start_session()
        unused = self.issue(lease_a)
        active = self.issue(lease_a)
        run = self.claim(lease_a, active)
        self.ledger.record_stage_outcome(run, PREPARE_ID, "succeeded", lock_lease=lease_a)
        context_a.__exit__(None, None, None)

        self.clock.boot = BOOT_B
        context_b, lease_b = self.start_session()
        try:
            with self.assertRaises(GrantLedgerError):
                self.claim(lease_b, unused)
            result = self.ledger.get_run(run)
            self.assertEqual(result["status"], "in_doubt")
            self.assertEqual([x["status"] for x in result["stages"]], ["succeeded", "in_doubt"])
        finally:
            context_b.__exit__(None, None, None)

    def test_ttl_expiry_and_policy_binding(self):
        context, lease = self.start_session()
        try:
            grant = self.issue(lease, ttl=1)
            self.clock.now += 1_000_000_000
            with self.assertRaises(GrantLedgerError):
                self.claim(lease, grant)
        finally:
            context.__exit__(None, None, None)

    def test_ttl_expiry_does_not_cancel_a_run_already_claimed(self):
        context, lease = self.start_session()
        try:
            grant = self.issue(lease, ttl=1)
            self.clock.now += 500_000_000
            run = self.claim(lease, grant)
            self.clock.now += 2_000_000_000
            self.assertEqual(
                self.ledger.record_stage_outcome(run, PREPARE_ID, "succeeded", lock_lease=lease),
                "claimed",
            )
            self.assertEqual(
                self.ledger.record_stage_outcome(run, AUDIT_ID, "succeeded", lock_lease=lease),
                "completed",
            )
        finally:
            context.__exit__(None, None, None)

    def test_request_and_component_changes_do_not_claim_a_grant(self):
        context, lease = self.start_session()
        try:
            grant = self.issue(lease)
            changed_request = {**REQUEST, "request_id": "changed"}
            with self.assertRaises(GrantLedgerError):
                self.claim(lease, grant, request=changed_request)
            changed_digest = hashlib.sha256(b"changed").hexdigest()
            with self.assertRaises(GrantLedgerError):
                self.ledger.claim_run(
                    grant, REQUEST, policy=self.policy, component_digest=changed_digest,
                    lock_lease=lease,
                )
            changed_policy = GrantPolicy("test-v2", changed_digest, 1200, 7200)
            with self.assertRaises(GrantLedgerError):
                self.ledger.claim_run(
                    grant, REQUEST, policy=changed_policy, component_digest=DIGEST,
                    lock_lease=lease,
                )
            with self.ledger._db() as db:
                status = db.execute(
                    "SELECT status FROM grants WHERE grant_id=?", (grant,)
                ).fetchone()[0]
            self.assertEqual(status, "available")
        finally:
            context.__exit__(None, None, None)

    def test_confirmation_digest_ttl_and_policy_limits_remain_enforced(self):
        context, lease = self.start_session()
        try:
            preview = preview_grant(
                REQUEST, policy=self.policy, component_digest=DIGEST,
                requested_ttl_seconds=3600,
            )
            with self.assertRaises(GrantLedgerError):
                self.ledger.issue_grant(
                    REQUEST, policy=self.policy, component_digest=DIGEST,
                    requested_ttl_seconds=3600, confirmed=True,
                    confirmation_digest="0" * 64, lock_lease=lease,
                )
            grant = self.issue(lease, ttl=7200)
            self.assertTrue(grant)
            for value in (0, -1, 7201, True, "1200"):
                with self.subTest(value=value), self.assertRaises(GrantLedgerError):
                    preview_grant(
                        REQUEST, policy=self.policy, component_digest=DIGEST,
                        requested_ttl_seconds=value,
                    )
            changed = GrantPolicy("test-v2", DIGEST, 600, 7200)
            with self.assertRaises(GrantLedgerError):
                changed.validate()
        finally:
            context.__exit__(None, None, None)

    def test_stage_in_doubt_is_monotonic_and_blocks_remaining_stages(self):
        context, lease = self.start_session()
        try:
            run = self.claim(lease, self.issue(lease))
            self.assertEqual(
                self.ledger.record_stage_outcome(run, PREPARE_ID, "in_doubt", lock_lease=lease),
                "in_doubt",
            )
            self.assertEqual(
                [x["status"] for x in self.ledger.get_run(run)["stages"]],
                ["in_doubt", "in_doubt"],
            )
            with self.assertRaises(GrantLedgerError):
                self.ledger.record_stage_outcome(
                    run, AUDIT_ID, "succeeded", lock_lease=lease,
                )
        finally:
            context.__exit__(None, None, None)

    def test_stage_outcomes_must_follow_declared_operation_order(self):
        context, lease = self.start_session()
        try:
            run = self.claim(lease, self.issue(lease))
            with self.assertRaises(GrantLedgerError):
                self.ledger.record_stage_outcome(
                    run, AUDIT_ID, "succeeded", lock_lease=lease,
                )
            self.assertEqual(
                self.ledger.record_stage_outcome(
                    run, PREPARE_ID, "blocked", lock_lease=lease,
                ),
                "claimed",
            )
            with self.assertRaises(GrantLedgerError):
                self.ledger.record_stage_outcome(
                    run, AUDIT_ID, "succeeded", lock_lease=lease,
                )
            self.assertEqual(
                self.ledger.record_stage_outcome(
                    run, AUDIT_ID, "blocked", lock_lease=lease,
                ),
                "blocked",
            )
            self.assertEqual(
                [stage["status"] for stage in self.ledger.get_run(run)["stages"]],
                ["blocked", "blocked"],
            )
        finally:
            context.__exit__(None, None, None)

    def test_receipt_reconciliation_is_append_only_and_preserves_in_doubt(self):
        publish_request = {**REQUEST, "operation_ids": ["tab.pr.publish_receipt.v1"]}
        context_a, lease_a = self.start_session()
        preview = preview_grant(
            publish_request, policy=self.policy, component_digest=DIGEST,
            artifact_digest=DIGEST,
        )
        grant = self.ledger.issue_grant(
            publish_request, policy=self.policy, component_digest=DIGEST,
            artifact_digest=DIGEST, confirmed=True,
            confirmation_digest=preview["summary_digest"], lock_lease=lease_a,
        )
        unrelated_available_grant = self.issue(lease_a)
        unrelated_claimed_grant = self.issue(lease_a)
        unrelated_claimed_run = self.claim(lease_a, unrelated_claimed_grant)
        run = self.ledger.claim_run(
            grant, publish_request, policy=self.policy,
            component_digest=DIGEST, lock_lease=lease_a,
        )
        self.ledger.record_stage_outcome(
            run, "tab.pr.publish_receipt.v1", "in_doubt",
            result_digest=DIGEST, lock_lease=lease_a,
        )
        context_a.__exit__(None, None, None)

        receipt = {
            "contract": "tab.pr-cluster-receipt",
            "contract_version": "1.0",
            "status": "completed",
            "reported_at": "2026-12-30T00:00:00Z",
            "receipt_id": "33333333-3333-4333-8333-333333333333",
            "request_id": publish_request["request_id"],
            "repository": publish_request["repository"],
            "repository_id": publish_request["repository_id"],
            "pull_request": {
                "number": publish_request["pull_request"]["number"],
                "base_sha": publish_request["pull_request"]["base"]["sha"],
                "head_sha": publish_request["pull_request"]["head"]["sha"],
            },
            "provenance": "self-reported",
            "outcomes": {
                "tab.pr.prepare_audit.v1": {"status": "succeeded"},
                "tab.pr.audit_trusted.v1": {"status": "succeeded", "audit_status": "findings"},
            },
        }
        readback = ReceiptReadbackResult(
            schema="TAB-pr-receipt-readback-v1",
            operation_id="tab.pr.reconcile_receipt.v1",
            status="found",
            repository=publish_request["repository"],
            pull_request_number=publish_request["pull_request"]["number"],
            request_id=publish_request["request_id"],
            pages_scanned=1,
            comments_scanned=3,
            response_bytes=2048,
            provenance="self-reported",
            receipt=receipt,
            reason=None,
        )
        context_b = pr_cluster_session_lock(self.home)
        lease_b = context_b.__enter__()
        self.ledger.initialize(lock_lease=lease_b)
        try:
            recorded = self.ledger.record_receipt_reconciliation(
                run, receipt=receipt, readback=readback,
                receipt_validator=RECEIPT_VALIDATOR, lock_lease=lease_b,
            )
            self.assertFalse(recorded["already_recorded"])
            repeated = self.ledger.record_receipt_reconciliation(
                run, receipt=receipt, readback=readback,
                receipt_validator=RECEIPT_VALIDATOR, lock_lease=lease_b,
            )
            self.assertTrue(repeated["already_recorded"])
            with self.ledger._db() as db:
                unrelated = db.execute(
                    "SELECT status FROM grants WHERE grant_id=?",
                    (unrelated_available_grant,),
                ).fetchone()
            self.assertEqual(unrelated["status"], "available")
            unrelated_run_state = self.ledger.get_run(unrelated_claimed_run)
            self.assertEqual(unrelated_run_state["status"], "claimed")
            self.assertEqual(
                [stage["status"] for stage in unrelated_run_state["stages"]],
                ["pending", "pending"],
            )
            receipt["unexpected_field"] = "must be rejected"
            with self.assertRaises(GrantLedgerError):
                self.ledger.record_receipt_reconciliation(
                    run, receipt=receipt, readback=readback,
                    receipt_validator=RECEIPT_VALIDATOR, lock_lease=lease_b,
                )
            receipt.pop("unexpected_field")
            receipt["outcomes"]["tab.pr.audit_trusted.v1"]["audit_status"] = "blocked"
            with self.assertRaises(GrantLedgerError):
                self.ledger.record_receipt_reconciliation(
                    run, receipt=receipt, readback=readback,
                    receipt_validator=RECEIPT_VALIDATOR, lock_lease=lease_b,
                )
            receipt["outcomes"]["tab.pr.audit_trusted.v1"]["audit_status"] = "findings"
            state = self.ledger.get_run(run)
            self.assertEqual(state["status"], "in_doubt")
            self.assertEqual(state["stages"][0]["status"], "in_doubt")
            self.assertEqual(len(state["receipt_reconciliations"]), 1)
            evidence = state["receipt_reconciliations"][0]
            self.assertEqual(evidence["receipt_id"], receipt["receipt_id"])
            self.assertEqual(evidence["readback_status"], "found")
            self.assertEqual(evidence["provenance"], "self-reported")
            self.assertEqual(evidence["request_digest_verified"], 0)
            with self.ledger._db() as db:
                with self.assertRaises(sqlite3.IntegrityError):
                    db.execute(
                        "UPDATE receipt_reconciliations SET comments_scanned=99 WHERE run_id=?",
                        (run,),
                    )
                with self.assertRaises(sqlite3.IntegrityError):
                    db.execute(
                        "DELETE FROM receipt_reconciliations WHERE run_id=?",
                        (run,),
                    )
        finally:
            context_b.__exit__(None, None, None)

    def test_receipt_reconciliation_rejects_mismatched_pin(self):
        publish_request = {**REQUEST, "operation_ids": ["tab.pr.publish_receipt.v1"]}
        context_a, lease_a = self.start_session()
        preview = preview_grant(
            publish_request, policy=self.policy, component_digest=DIGEST,
            artifact_digest=DIGEST,
        )
        grant = self.ledger.issue_grant(
            publish_request, policy=self.policy, component_digest=DIGEST,
            artifact_digest=DIGEST, confirmed=True,
            confirmation_digest=preview["summary_digest"], lock_lease=lease_a,
        )
        run = self.ledger.claim_run(
            grant, publish_request, policy=self.policy,
            component_digest=DIGEST, lock_lease=lease_a,
        )
        self.ledger.record_stage_outcome(
            run, "tab.pr.publish_receipt.v1", "in_doubt",
            result_digest=DIGEST, lock_lease=lease_a,
        )
        context_a.__exit__(None, None, None)
        receipt = {
            "contract": "tab.pr-cluster-receipt",
            "contract_version": "1.0",
            "status": "completed",
            "reported_at": "2026-12-30T00:00:00Z",
            "receipt_id": "44444444-4444-4444-8444-444444444444",
            "request_id": publish_request["request_id"],
            "repository": publish_request["repository"],
            "repository_id": publish_request["repository_id"],
            "pull_request": {
                "number": publish_request["pull_request"]["number"],
                "base_sha": "c" * 40,
                "head_sha": publish_request["pull_request"]["head"]["sha"],
            },
            "provenance": "self-reported",
            "outcomes": {
                "tab.pr.prepare_audit.v1": {"status": "succeeded"},
                "tab.pr.audit_trusted.v1": {"status": "succeeded", "audit_status": "findings"},
            },
        }
        readback = ReceiptReadbackResult(
            schema="TAB-pr-receipt-readback-v1",
            operation_id="tab.pr.reconcile_receipt.v1",
            status="found",
            repository=publish_request["repository"],
            pull_request_number=publish_request["pull_request"]["number"],
            request_id=publish_request["request_id"],
            pages_scanned=1,
            comments_scanned=3,
            response_bytes=2048,
            provenance="self-reported",
            receipt=receipt,
            reason=None,
        )
        context_b = pr_cluster_session_lock(self.home)
        lease_b = context_b.__enter__()
        self.ledger.initialize(lock_lease=lease_b)
        try:
            with self.assertRaises(GrantLedgerError):
                self.ledger.record_receipt_reconciliation(
                    run, receipt=receipt, readback=readback,
                    receipt_validator=RECEIPT_VALIDATOR, lock_lease=lease_b,
                )
            self.assertEqual(self.ledger.get_run(run)["receipt_reconciliations"], [])
        finally:
            context_b.__exit__(None, None, None)

    def test_private_database_wal_and_full_synchronous_mode(self):
        context, lease = self.start_session()
        try:
            self.issue(lease)
            self.assertEqual(self.ledger.directory.stat().st_mode & 0o777, 0o700)
            self.assertEqual(self.ledger.path.stat().st_mode & 0o777, 0o600)
            with self.ledger._db() as db:
                self.assertEqual(str(db.execute("PRAGMA journal_mode").fetchone()[0]).lower(), "wal")
                self.assertEqual(db.execute("PRAGMA synchronous").fetchone()[0], 2)
                self.assertEqual(db.execute("PRAGMA foreign_keys").fetchone()[0], 1)
        finally:
            context.__exit__(None, None, None)

    def test_database_symlink_is_rejected_on_session_initialization(self):
        context, lease = self.start_session()
        context.__exit__(None, None, None)
        target = self.home / "outside.sqlite3"
        target.write_bytes(b"not a database")
        self.ledger.path.unlink()
        self.ledger.path.symlink_to(target)
        with pr_cluster_session_lock(self.home) as next_lease:
            with self.assertRaises(GrantLedgerError):
                self.ledger.initialize(lock_lease=next_lease)

    def test_reconciliation_rejects_preexisting_permissive_append_only_trigger(self):
        context, lease = self.start_session()
        context.__exit__(None, None, None)
        with self.ledger._db() as db:
            db.execute("DROP TRIGGER receipt_reconciliations_no_update")
            db.execute("""
                CREATE TRIGGER receipt_reconciliations_no_update
                BEFORE UPDATE ON receipt_reconciliations
                BEGIN SELECT 1; END
            """)
        context = pr_cluster_session_lock(self.home)
        lease = context.__enter__()
        try:
            with self.assertRaises(GrantLedgerError):
                self.ledger.initialize(lock_lease=lease)
        finally:
            context.__exit__(None, None, None)

    def test_schema_v2_migrates_to_v3_without_rewriting_in_doubt(self):
        self.ledger._prepare_directory()
        db = sqlite3.connect(self.ledger.path)
        db.executescript("""
            CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL);
            CREATE TABLE grants(
                grant_id TEXT PRIMARY KEY, identity_json TEXT NOT NULL,
                policy_version TEXT NOT NULL, policy_digest TEXT NOT NULL,
                ttl_seconds INTEGER NOT NULL, boot_id TEXT NOT NULL,
                issued_ns INTEGER NOT NULL, confirmation_digest TEXT NOT NULL,
                session_id TEXT, status TEXT NOT NULL
            );
            CREATE TABLE runs(
                run_id TEXT PRIMARY KEY, grant_id TEXT NOT NULL UNIQUE,
                status TEXT NOT NULL, boot_id TEXT NOT NULL,
                created_ns INTEGER NOT NULL, updated_ns INTEGER NOT NULL
            );
            CREATE TABLE stages(
                run_id TEXT NOT NULL, operation_id TEXT NOT NULL,
                ordinal INTEGER NOT NULL, status TEXT NOT NULL,
                result_digest TEXT, updated_ns INTEGER NOT NULL,
                PRIMARY KEY(run_id,operation_id), UNIQUE(run_id,ordinal)
            );
            INSERT INTO metadata VALUES('schema_version','2');
            INSERT INTO grants VALUES(
                'v2-grant','{}','v1','digest',1200,
                '11111111-1111-4111-8111-111111111111',1,'digest',
                'old-session','consumed'
            );
            INSERT INTO runs VALUES(
                '33333333-3333-4333-8333-333333333333','v2-grant','in_doubt',
                '11111111-1111-4111-8111-111111111111',1,2
            );
            INSERT INTO stages VALUES(
                '33333333-3333-4333-8333-333333333333',
                'tab.pr.publish_receipt.v1',0,'in_doubt','dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd',2
            );
        """)
        db.commit()
        db.close()

        context, lease = self.start_session()
        try:
            with self.ledger._db() as migrated:
                version = migrated.execute(
                    "SELECT value FROM metadata WHERE key='schema_version'"
                ).fetchone()[0]
                grant_status = migrated.execute(
                    "SELECT status FROM grants WHERE grant_id='v2-grant'"
                ).fetchone()[0]
                run_status = migrated.execute(
                    "SELECT status FROM runs WHERE run_id='33333333-3333-4333-8333-333333333333'"
                ).fetchone()[0]
                stage_status = migrated.execute(
                    "SELECT status FROM stages WHERE run_id='33333333-3333-4333-8333-333333333333'"
                ).fetchone()[0]
            self.assertEqual(version, "3")
            self.assertEqual(grant_status, "consumed")
            self.assertEqual(run_status, "in_doubt")
            self.assertEqual(stage_status, "in_doubt")
        finally:
            context.__exit__(None, None, None)

    def test_legacy_schema_migrates_fail_closed(self):
        self.ledger._prepare_directory()
        db = sqlite3.connect(self.ledger.path)
        db.executescript("""
            CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL);
            CREATE TABLE grants(
                grant_id TEXT PRIMARY KEY, identity_json TEXT NOT NULL,
                policy_version TEXT NOT NULL, policy_digest TEXT NOT NULL,
                ttl_seconds INTEGER NOT NULL, boot_id TEXT NOT NULL,
                issued_ns INTEGER NOT NULL, confirmation_digest TEXT NOT NULL,
                status TEXT NOT NULL
            );
            CREATE TABLE runs(
                run_id TEXT PRIMARY KEY, grant_id TEXT NOT NULL UNIQUE,
                status TEXT NOT NULL, boot_id TEXT NOT NULL,
                created_ns INTEGER NOT NULL, updated_ns INTEGER NOT NULL
            );
            CREATE TABLE stages(
                run_id TEXT NOT NULL, operation_id TEXT NOT NULL,
                ordinal INTEGER NOT NULL, status TEXT NOT NULL,
                result_digest TEXT, updated_ns INTEGER NOT NULL,
                PRIMARY KEY(run_id,operation_id), UNIQUE(run_id,ordinal)
            );
            INSERT INTO metadata VALUES('schema_version','1');
            INSERT INTO grants VALUES('legacy-available','{}','v1','digest',1200,'11111111-1111-4111-8111-111111111111',1,'digest','available');
            INSERT INTO grants VALUES('legacy-claimed','{}','v1','digest',1200,'11111111-1111-4111-8111-111111111111',1,'digest','claimed');
            INSERT INTO runs VALUES('legacy-run','legacy-claimed','claimed','11111111-1111-4111-8111-111111111111',1,1);
            INSERT INTO stages VALUES('legacy-run','tab.pr.prepare_audit.v1',0,'pending',NULL,1);
        """)
        db.commit()
        db.close()

        context = pr_cluster_session_lock(self.home)
        lease = context.__enter__()
        try:
            self.ledger.initialize(lock_lease=lease)
            with self.ledger._db() as migrated:
                version = migrated.execute("SELECT value FROM metadata WHERE key='schema_version'").fetchone()[0]
                available = migrated.execute("SELECT status FROM grants WHERE grant_id='legacy-available'").fetchone()[0]
                claimed = migrated.execute("SELECT status FROM grants WHERE grant_id='legacy-claimed'").fetchone()[0]
                run = migrated.execute("SELECT status FROM runs WHERE run_id='legacy-run'").fetchone()[0]
                stage = migrated.execute("SELECT status FROM stages WHERE run_id='legacy-run'").fetchone()[0]
            self.assertEqual(version, "3")
            self.assertEqual(available, "expired")
            self.assertEqual(claimed, "consumed")
            self.assertEqual(run, "in_doubt")
            self.assertEqual(stage, "in_doubt")
        finally:
            context.__exit__(None, None, None)


if __name__ == "__main__":
    unittest.main()
