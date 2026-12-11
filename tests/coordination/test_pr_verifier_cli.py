from __future__ import annotations

from contextlib import redirect_stdout
from pathlib import Path
import io
import json
import os
import tempfile
import unittest
from unittest.mock import patch

from coordination.worker import pr_verifier_cli
from coordination.worker.pr_queue import PrQueueSnapshot, ReadyPullRequest
from coordination.worker.pr_worktree import PreparedPrWorktree
from coordination.worker.pr_audit import PrAuditResult


class PrVerifierCliTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name) / "home"
        self.home.mkdir()
        self.candidate = ReadyPullRequest(
            number=12,
            title="Test feature",
            url="https://github.com/FrancescoCognome/termoose/pull/12",
            head_ref="feat/chatgpt/test-feature",
            head_sha="a" * 40,
            base_ref="main",
            base_sha="b" * 40,
            labels=("tab:ready",),
        )
        self.snapshot = PrQueueSnapshot(
            repository="FrancescoCognome/termoose",
            candidates=(self.candidate,),
            scanned=1,
            truncated=False,
        )
        self.worktree = PreparedPrWorktree(
            number=12,
            path=self.home / ".local/share/termoose/tab/worktrees/pr-12-aaaaaaaaaaaa",
            head_sha="a" * 40,
            base_sha="b" * 40,
            head_ref=self.candidate.head_ref,
            base_ref="main",
        )

    def tearDown(self):
        self.temp.cleanup()

    def invoke(self, *, snapshot=None, audit=None, max_prs="1"):
        output = io.StringIO()
        env_home = os.environ.get("HOME")
        os.environ["HOME"] = str(self.home)
        try:
            with patch.object(pr_verifier_cli, "read_dedicated_token", return_value="secret-token"), \
                 patch.object(pr_verifier_cli, "GitHubPrQueueClient") as client_type, \
                 patch.object(pr_verifier_cli, "PrWorktreeManager") as manager_type, \
                 patch.object(pr_verifier_cli, "run_trusted_readonly_audit") as audit_call, \
                 redirect_stdout(output):
                client_type.return_value.list_ready.return_value = snapshot or self.snapshot
                manager_type.return_value.prepare.return_value = self.worktree
                audit_call.return_value = audit or PrAuditResult(
                    status="completed", exit_code=0, duration_ms=20,
                    output_bytes=100, report={"schema": "TAB-repository-audit-v1", "status": "passed"},
                )
                status = pr_verifier_cli.main([
                    "--repository", "FrancescoCognome/termoose",
                    "--token-file", str(self.home / ".config/token"),
                    "--max-prs", max_prs,
                ])
        finally:
            if env_home is None:
                os.environ.pop("HOME", None)
            else:
                os.environ["HOME"] = env_home
        return status, json.loads(output.getvalue()), manager_type, audit_call

    def test_runs_one_read_only_audit_and_emits_report(self):
        status, result, manager_type, audit_call = self.invoke()
        self.assertEqual(status, 0)
        self.assertEqual(result["schema"], "TAB-pr-verifier-v1")
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["results"][0]["worktree_head_sha"], "a" * 40)
        self.assertEqual(result["execution"], "read-only-audit-only")
        self.assertEqual(result["goose"], "not-invoked")
        self.assertEqual(result["github_mutations"], "none")
        self.assertTrue(result["local_worktrees_retained"])
        self.assertNotIn("secret-token", json.dumps(result))
        manager_type.return_value.prepare.assert_called_once()
        audit_call.assert_called_once()

    def test_audit_findings_are_not_reported_as_passed(self):
        audit = PrAuditResult(
            status="completed", exit_code=1, duration_ms=10,
            output_bytes=50, report={"schema": "TAB-repository-audit-v1", "status": "findings"},
        )
        status, result, _, _ = self.invoke(audit=audit)
        self.assertEqual(status, 1)
        self.assertEqual(result["status"], "findings")

    def test_truncated_queue_stops_before_worktree(self):
        snapshot = PrQueueSnapshot(
            repository="FrancescoCognome/termoose",
            candidates=(self.candidate,),
            scanned=100,
            truncated=True,
        )
        status, result, manager_type, audit_call = self.invoke(snapshot=snapshot)
        self.assertEqual(status, 2)
        self.assertEqual(result["status"], "blocked")
        manager_type.return_value.prepare.assert_not_called()
        audit_call.assert_not_called()

    def test_candidate_budget_excess_stops_before_worktree(self):
        snapshot = PrQueueSnapshot(
            repository="FrancescoCognome/termoose",
            candidates=(self.candidate, self.candidate),
            scanned=2,
            truncated=False,
        )
        status, result, manager_type, audit_call = self.invoke(snapshot=snapshot, max_prs="1")
        self.assertEqual(status, 2)
        self.assertEqual(result["status"], "blocked")
        manager_type.return_value.prepare.assert_not_called()
        audit_call.assert_not_called()

    def test_empty_queue_is_idle(self):
        snapshot = PrQueueSnapshot(
            repository="FrancescoCognome/termoose",
            candidates=(),
            scanned=0,
            truncated=False,
        )
        status, result, manager_type, audit_call = self.invoke(snapshot=snapshot)
        self.assertEqual(status, 0)
        self.assertEqual(result["status"], "idle")
        manager_type.assert_not_called()
        audit_call.assert_not_called()


if __name__ == "__main__":
    unittest.main()
