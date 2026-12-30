from __future__ import annotations

import json
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from jsonschema import Draft202012Validator, FormatChecker

from coordination.worker.pr_cluster_reconcile_cli import _request_from_ledger, main


ROOT = Path(__file__).resolve().parents[2]


class ReceiptReconcileCliTests(unittest.TestCase):
    def test_request_selector_is_built_only_from_local_pins_and_validates(self):
        identity = {
            "request_id": "11111111-1111-4111-8111-111111111111",
            "repository": "FrancescoCognome/termoose",
            "repository_id": 1473002773,
            "pull_request_number": 216,
            "base_ref": "main",
            "base_sha": "a" * 40,
            "head_ref": "feature/branch",
            "head_sha": "b" * 40,
            "request_digest": "c" * 64,
        }
        request = _request_from_ledger(identity)
        schema = json.loads(
            (ROOT / "packages/contracts/v1/tab-pr-cluster-request-v1.schema.json").read_text(
                encoding="utf-8"
            )
        )
        Draft202012Validator(schema, format_checker=FormatChecker()).validate(request)
        self.assertEqual(request["request_id"], identity["request_id"])
        self.assertEqual(request["pull_request"]["base"]["sha"], identity["base_sha"])
        self.assertEqual(request["pull_request"]["head"]["sha"], identity["head_sha"])
        self.assertEqual(
            request["operation_ids"],
            ["tab.pr.prepare_audit.v1", "tab.pr.audit_trusted.v1"],
        )
        self.assertNotIn("request_digest", request)

    def test_record_flag_is_mandatory_before_any_ledger_or_network_access(self):
        with self.assertRaises(SystemExit) as caught:
            main(["--run-id", "11111111-1111-4111-8111-111111111111"])
        self.assertEqual(caught.exception.code, 2)

    def test_malformed_run_id_is_rejected_before_session_recovery(self):
        with patch("coordination.worker.pr_cluster_reconcile_cli.pr_cluster_session_lock") as lock:
            with self.assertRaises(SystemExit) as caught:
                main(["--run-id", "not-a-uuid", "--record"])
        self.assertEqual(caught.exception.code, 2)
        lock.assert_not_called()

    def test_cli_rejects_remote_repository_and_endpoint_arguments(self):
        with self.assertRaises(SystemExit) as caught:
            main([
                "--run-id", "11111111-1111-4111-8111-111111111111",
                "--record", "--repository", "attacker/repo",
            ])
        self.assertEqual(caught.exception.code, 2)

    def test_cli_does_not_recover_unrelated_sessions_before_recording(self):
        ledger = Mock()
        ledger.get_reconciliation_target.return_value = {
            "grant_status": "consumed",
            "identity": {
                "request_id": "22222222-2222-4222-8222-222222222222",
                "repository": "FrancescoCognome/termoose",
                "repository_id": 1473002773,
                "pull_request_number": 216,
                "base_ref": "main",
                "base_sha": "a" * 40,
                "head_ref": "feature/branch",
                "head_sha": "b" * 40,
                "request_digest": "c" * 64,
            },
        }
        ledger.record_receipt_reconciliation.return_value = {
            "receipt_id": "33333333-3333-4333-8333-333333333333",
            "receipt_digest": "d" * 64,
            "reconciliation_id": "44444444-4444-4444-8444-444444444444",
            "already_recorded": False,
            "request_digest_verified": 0,
        }
        ledger.get_run.return_value = {
            "status": "in_doubt",
            "stages": [{"status": "in_doubt"}],
        }
        readback = SimpleNamespace(
            status="found",
            receipt={"receipt_id": "33333333-3333-4333-8333-333333333333"},
            provenance="self-reported",
            pages_scanned=1,
            comments_scanned=1,
            response_bytes=256,
        )
        with (
            patch("coordination.worker.pr_cluster_reconcile_cli.RunGrantLedger", return_value=ledger),
            patch("coordination.worker.pr_cluster_reconcile_cli.pr_cluster_session_lock", return_value=nullcontext(object())),
            patch("coordination.worker.pr_cluster_reconcile_cli._validator", return_value=object()),
            patch("coordination.worker.pr_cluster_reconcile_cli.GitHubReceiptReadbackClient"),
            patch("coordination.worker.pr_cluster_reconcile_cli.readback_receipt", return_value=readback),
        ):
            self.assertEqual(
                main(["--run-id", "11111111-1111-4111-8111-111111111111", "--record"]),
                0,
            )
        ledger.initialize.assert_called_once()
        ledger.recover_abandoned_runs.assert_not_called()
        ledger.record_receipt_reconciliation.assert_called_once()


if __name__ == "__main__":
    unittest.main()
