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
from coordination.worker.pr_report_publisher import PrPublishResult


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

    def invoke(self, *, snapshot=None, audit=None, max_prs="1",
               publish=False, publication=None):
        output = io.StringIO()
        env_home = os.environ.get("HOME")
        os.environ["HOME"] = str(self.home)
        try:
            with patch.object(pr_verifier_cli, "read_dedicated_token", return_value="secret-token"), \
                 patch.object(pr_verifier_cli, "GitHubPrQueueClient") as client_type, \
                 patch.object(pr_verifier_cli, "PrWorktreeManager") as manager_type, \
                 patch.object(pr_verifier_cli, "run_trusted_readonly_audit") as audit_call, \
                 patch.object(pr_verifier_cli, "GitHubPrReportPublisher") as publisher_type, \
                 redirect_stdout(output):
                client_type.return_value.list_ready.return_value = snapshot or self.snapshot
                manager_type.return_value.prepare.return_value = self.worktree
                audit_call.return_value = audit or PrAuditResult(
                    status="completed", exit_code=0, duration_ms=20,
                    output_bytes=100,
                    report={"schema": "TAB-repository-audit-v1", "status": "passed"},
                )
                publisher_type.return_value.publish.return_value = publication or PrPublishResult(
                    status="published",
                    comment_url="https://github.com/FrancescoCognome/termoose/pull/12#issuecomment-99",
                    ready_label_removed=True,
                )
                args = [
                    "--repository", "FrancescoCognome/termoose",
                    "--token-file", str(self.home / ".config/token"),
                    "--max-prs", max_prs,
                ]
                if publish:
                    args.append("--publish-report")
                status = pr_verifier_cli.main(args)
        finally:
            if env_home is None:
                os.environ.pop("HOME", None)
            else:
                os.environ["HOME"] = env_home
        return status, json.loads(output.getvalue()), manager_type, audit_call, publisher_type

    def test_runs_read_only_audit_without_publishing_by_default(self):
        status, result, manager_type, audit_call, publisher_type = self.invoke()
        self.assertEqual(status, 0)
        self.assertEqual(result["schema"], "TAB-pr-verifier-v1")
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["results"][0]["worktree_head_sha"], "a" * 40)
        self.assertEqual(result["execution"], "read-only-audit")
        self.assertEqual(result["source_code_execution"], "not-performed")
        self.assertEqual(result["goose"], "not-invoked")
        self.assertEqual(result["github_mutations"], "none")
        self.assertFalse(result["report_publication_enabled"])
        self.assertTrue(result["local_worktrees_retained"])
        self.assertNotIn("secret-token", json.dumps(result))
        manager_type.return_value.prepare.assert_called_once()
        audit_call.assert_called_once()
        publisher_type.assert_not_called()

    def test_explicit_publish_flag_posts_report_and_removes_ready_label(self):
        status, result, _, _, publisher_type = self.invoke(publish=True)
        self.assertEqual(status, 0)
        self.assertTrue(result["report_publication_enabled"])
        self.assertEqual(result["github_mutations"], "PR report comment and tab:ready label removal")
        self.assertEqual(result["results"][0]["publication"]["status"], "published")
        publisher_type.assert_called_once_with(
            owner="FrancescoCognome", repo="termoose",
            token="secret-token", timeout_seconds=10,
        )
        publisher_type.return_value.publish.assert_called_once_with(
            number=12,
            head_ref=self.candidate.head_ref,
            head_sha=self.candidate.head_sha,
            base_ref="main",
            base_sha=self.candidate.base_sha,
            report={"schema": "TAB-repository-audit-v1", "status": "passed"},
            auditor_version="2026.12.11-r3.5.2",
        )

    def test_partial_publication_is_blocked_not_passed(self):
        partial = PrPublishResult(
            status="partial",
            comment_url="https://github.com/FrancescoCognome/termoose/pull/12#issuecomment-99",
            ready_label_removed=False,
            error="head changed",
        )
        status, result, _, _, _ = self.invoke(publish=True, publication=partial)
        self.assertEqual(status, 1)
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["results"][0]["publication"]["status"], "partial")

    def test_audit_findings_are_not_reported_as_passed(self):
        audit = PrAuditResult(
            status="completed", exit_code=1, duration_ms=10,
            output_bytes=50, report={"schema": "TAB-repository-audit-v1", "status": "findings"},
        )
        status, result, _, _, _ = self.invoke(audit=audit)
        self.assertEqual(status, 1)
        self.assertEqual(result["status"], "findings")

    def test_blocked_audit_is_not_published(self):
        audit = PrAuditResult(
            status="blocked", exit_code=2, duration_ms=10,
            output_bytes=0, report=None, error="timeout",
        )
        status, result, _, _, publisher_type = self.invoke(audit=audit, publish=True)
        self.assertEqual(status, 1)
        self.assertEqual(result["status"], "blocked")
        publisher_type.return_value.publish.assert_not_called()

    def test_truncated_queue_stops_before_worktree(self):
        snapshot = PrQueueSnapshot(
            repository="FrancescoCognome/termoose",
            candidates=(self.candidate,),
            scanned=100,
            truncated=True,
        )
        status, result, manager_type, audit_call, publisher_type = self.invoke(snapshot=snapshot)
        self.assertEqual(status, 2)
        self.assertEqual(result["status"], "blocked")
        manager_type.return_value.prepare.assert_not_called()
        audit_call.assert_not_called()
        publisher_type.assert_not_called()

    def test_candidate_budget_excess_stops_before_worktree(self):
        snapshot = PrQueueSnapshot(
            repository="FrancescoCognome/termoose",
            candidates=(self.candidate, self.candidate),
            scanned=2,
            truncated=False,
        )
        status, result, manager_type, audit_call, publisher_type = self.invoke(snapshot=snapshot, max_prs="1")
        self.assertEqual(status, 2)
        self.assertEqual(result["status"], "blocked")
        manager_type.return_value.prepare.assert_not_called()
        audit_call.assert_not_called()
        publisher_type.assert_not_called()

    def test_rejects_repository_outside_local_allowlist(self):
        output = io.StringIO()
        with patch.object(pr_verifier_cli, "read_dedicated_token") as token_reader, redirect_stdout(output):
            status = pr_verifier_cli.main([
                "--repository", "attacker/other-repo",
                "--token-file", str(self.home / ".config/token"),
            ])
        result = json.loads(output.getvalue())
        self.assertEqual(status, 2)
        self.assertEqual(result["status"], "blocked")
        token_reader.assert_not_called()

    def test_empty_queue_is_idle(self):
        snapshot = PrQueueSnapshot(
            repository="FrancescoCognome/termoose",
            candidates=(),
            scanned=0,
            truncated=False,
        )
        status, result, manager_type, audit_call, publisher_type = self.invoke(snapshot=snapshot)
        self.assertEqual(status, 0)
        self.assertEqual(result["status"], "idle")
        manager_type.assert_not_called()
        audit_call.assert_not_called()
        publisher_type.assert_not_called()


if __name__ == "__main__":
    unittest.main()
