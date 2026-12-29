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
from coordination.worker.pr_queue import PrTreeSnapshot, ReadyPullRequest
from coordination.worker.trusted_git import TrustedGit, TrustedGitError
from coordination.worker.pr_worktree import PreparedPrWorktree
from coordination.worker.pr_audit import AuditorPreflightResult, PrAuditResult
from coordination.worker.pr_report_publisher import PrPublishResult
from coordination.worker.tab_devtools import CheckResult, DevtoolsResult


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
        self.worktree = PreparedPrWorktree(
            number=12,
            path=self.home / ".local/share/termoose/tab/worktrees/pr-12-aaaaaaaaaaaa",
            head_sha="a" * 40,
            base_sha="b" * 40,
            head_ref=self.candidate.head_ref,
            base_ref="main",
        )
        self.devtools = DevtoolsResult(
            schema="TAB-devtools-v1",
            status="passed",
            profile_id="ci-all",
            run_id="c" * 32,
            commit_sha="a" * 40,
            checks=(CheckResult(
                check_id="repo-validate", status="passed", exit_code=0,
                duration_ms=10, output_bytes=0, output_truncated=False,
                log_path="/private/tab/logs/test.log",
            ),),
            credentials_passed="none",
            source_code_execution="repository validation/tests executed",
            goose="not-invoked",
            note="same UID; no OS sandbox",
        )

    def tearDown(self):
        self.temp.cleanup()

    def invoke(self, *, audit=None,
               publish=False, publication=None, check_profile=None,
               execute_checks=False, execution_gate=False, publisher_token_error=False,
               worktrees=None, devtools=None, preflight=None, trusted_git_error=None,
               auditor_version=None):
        output = io.StringIO()
        env_home = os.environ.get("HOME")
        os.environ["HOME"] = str(self.home)
        try:
            def read_token(path):
                if Path(path).name == "github-pr-publisher.token":
                    if publisher_token_error:
                        raise pr_verifier_cli.PrQueueError("publisher token unavailable")
                    return "publisher-token"
                return "secret-token"
            with patch.object(pr_verifier_cli, "read_dedicated_token", side_effect=read_token) as token_reader, \
                 patch.object(
                     pr_verifier_cli, "load_trusted_git_config",
                     return_value=TrustedGit("/trusted/bin/git", "a" * 64, "git version 2.56.1"),
                     side_effect=trusted_git_error,
                 ) as trusted_git_loader, \
                 patch.object(pr_verifier_cli, "GitHubPrQueueClient") as client_type, \
                 patch.object(pr_verifier_cli, "PrWorktreeManager") as manager_type, \
                 patch.object(pr_verifier_cli, "run_trusted_readonly_audit") as audit_call, \
                 patch.object(pr_verifier_cli, "run_trusted_auditor_preflight") as preflight_call, \
                 patch.object(pr_verifier_cli, "run_profile") as devtools_call, \
                 patch.object(pr_verifier_cli, "TAB_DEVTOOLS_EXECUTION_GATE_PASSED", execution_gate), \
                 patch.object(pr_verifier_cli, "GitHubPrReportPublisher") as publisher_type, \
                 redirect_stdout(output):
                self.token_reader = token_reader
                self.trusted_git_loader = trusted_git_loader
                self.preflight_call = preflight_call
                self.client_type = client_type
                client_type.return_value.get_pinned_pr.return_value = self.candidate
                client_type.return_value.get_tree_snapshot.return_value = PrTreeSnapshot(
                    commit_sha=self.candidate.head_sha,
                    tree_sha="d" * 40,
                    entry_count=3,
                    file_count=2,
                    total_file_bytes=128,
                    max_file_bytes=96,
                    max_path_depth=2,
                )
                manager_type.return_value.prepare.return_value = self.worktree
                if worktrees is not None:
                    manager_type.return_value.prepare.side_effect = worktrees
                audit_call.return_value = audit or PrAuditResult(
                    status="completed", exit_code=0, duration_ms=20,
                    output_bytes=100,
                    report={
                        "schema": "TAB-repository-audit-v1", "status": "passed",
                        "repository": {"head": self.candidate.head_sha},
                        "pr_diff": {
                            "base_sha": self.candidate.base_sha,
                            "head_sha": self.candidate.head_sha,
                            "whitespace_check": "passed",
                        },
                    },
                )
                preflight_call.return_value = preflight or AuditorPreflightResult(
                    status="passed",
                    doctor=PrAuditResult(status="completed", exit_code=0, duration_ms=5,
                        output_bytes=80, report={"schema": "TAB-auditor-doctor-v1", "profile": "audit-only", "status": "passed"}),
                    self_test=PrAuditResult(status="completed", exit_code=0, duration_ms=10,
                        output_bytes=90, report={"schema": "TAB-auditor-self-test-v1", "profile": "audit-only", "status": "passed"}),
                )
                devtools_call.return_value = devtools or self.devtools
                publisher_type.return_value.publish.return_value = publication or PrPublishResult(
                    status="published",
                    comment_url="https://github.com/FrancescoCognome/termoose/pull/12#issuecomment-99",
                    ready_label_removed=True,
                )
                args = [
                    "--repository", "FrancescoCognome/termoose",
                    "--token-file", str(self.home / ".config/token"),
                    "--pr-number", str(self.candidate.number),
                    "--expected-base-sha", self.candidate.base_sha,
                    "--expected-head-sha", self.candidate.head_sha,
                ]
                if auditor_version is not None:
                    args.extend(["--auditor-version", auditor_version])
                if publish:
                    args.append("--publish-report")
                if check_profile:
                    args.extend(["--check-profile", check_profile])
                if execute_checks:
                    args.append("--execute-checks")
                status = pr_verifier_cli.main(args)
        finally:
            if env_home is None:
                os.environ.pop("HOME", None)
            else:
                os.environ["HOME"] = env_home
        return status, json.loads(output.getvalue()), manager_type, audit_call, devtools_call, publisher_type

    def test_cli_requires_explicit_pr_number_and_expected_shas(self):
        output = io.StringIO()
        env_home = os.environ.get("HOME")
        os.environ["HOME"] = str(self.home)
        try:
            with redirect_stdout(output):
                with self.assertRaises(SystemExit):
                    pr_verifier_cli.main([
                        "--repository", "FrancescoCognome/termoose",
                        "--token-file", str(self.home / ".config/token"),
                    ])
        finally:
            if env_home is None:
                os.environ.pop("HOME", None)
            else:
                os.environ["HOME"] = env_home

    def test_verifier_lock_serializes_same_home_invocations(self):
        with pr_verifier_cli._verifier_lock(self.home):
            with self.assertRaisesRegex(pr_verifier_cli.PrQueueError, "already active"):
                with pr_verifier_cli._verifier_lock(self.home):
                    pass

    def test_verifier_lock_rejects_symlink_lock_file(self):
        config_dir = self.home / ".config"
        config_dir.mkdir(mode=0o700)
        config_dir.chmod(0o700)
        lock_dir = config_dir / "termoose"
        lock_dir.mkdir(mode=0o700)
        outside = Path(self.temp.name) / "outside-lock"
        outside.write_text("x", encoding="ascii")
        (lock_dir / "pr-verifier.lock").symlink_to(outside)
        with self.assertRaises(pr_verifier_cli.PrQueueError):
            with pr_verifier_cli._verifier_lock(self.home):
                pass

    def test_runs_read_only_audit_without_publishing_by_default(self):
        status, result, manager_type, audit_call, devtools_call, publisher_type = self.invoke()
        self.assertEqual(status, 0)
        self.assertEqual(result["schema"], "TAB-pr-verifier-v1")
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["auditor_preflight"]["status"], "passed")
        self.assertEqual(result["auditor_preflight"]["doctor"]["report"]["profile"], "audit-only")
        self.assertEqual(result["auditor_preflight"]["self_test"]["report"]["profile"], "audit-only")
        self.assertEqual(result["results"][0]["worktree_head_sha"], "a" * 40)
        self.assertEqual(result["execution"], "read-only-audit")
        self.assertEqual(result["source_code_execution"], "not-performed")
        self.assertEqual(result["goose"], "not-invoked")
        self.assertEqual(result["github_mutations"], "none")
        self.assertFalse(result["report_publication_enabled"])
        self.assertTrue(result["local_worktrees_retained"])
        self.assertNotIn("secret-token", json.dumps(result))
        manager_type.return_value.prepare.assert_called_once_with(
            number=12,
            head_ref=self.candidate.head_ref,
            head_sha=self.candidate.head_sha,
            base_ref="main",
            base_sha=self.candidate.base_sha,
            tree_snapshot=self.client_type.return_value.get_tree_snapshot.return_value,
        )
        audit_call.assert_called_once_with(
            worktree=self.worktree.path,
            trusted_auditor_root=self.home / ".local" / "opt" / "termoose-auditor" / "2026.12.14-r3.5.4",
            base_sha=self.candidate.base_sha,
            timeout_seconds=300,
            git_executable="/trusted/bin/git",
        )
        devtools_call.assert_not_called()
        publisher_type.assert_not_called()
        self.assertEqual(self.token_reader.call_count, 1)
        self.client_type.assert_called_once_with(
            owner="FrancescoCognome", repo="termoose", timeout_seconds=10,
        )
        manager_type.assert_called_once_with(
            home=self.home,
            owner="FrancescoCognome",
            repo="termoose",
            timeout_seconds=30,
            allowed_base_refs=("main",),
            fetch_token="secret-token",
            git_executable="/trusted/bin/git",
        )

    def test_explicit_r3555_uses_its_versioned_trusted_installation(self):
        version = "2026.12.28-r3.5.5"
        status, result, _, audit_call, devtools_call, publisher_type = self.invoke(
            auditor_version=version,
        )
        self.assertEqual(status, 0)
        self.assertEqual(result["status"], "passed")
        self.assertEqual(result["auditor_version"], version)
        expected_root = self.home / ".local" / "opt" / "termoose-auditor" / version
        self.preflight_call.assert_called_once_with(
            trusted_auditor_root=expected_root,
            timeout_seconds=300,
            git_executable="/trusted/bin/git",
        )
        audit_call.assert_called_once_with(
            worktree=self.worktree.path,
            trusted_auditor_root=expected_root,
            base_sha=self.candidate.base_sha,
            timeout_seconds=300,
            git_executable="/trusted/bin/git",
        )
        devtools_call.assert_not_called()
        publisher_type.assert_not_called()

    def test_unverified_r356_remains_rejected(self):
        output = io.StringIO()
        error = io.StringIO()
        env_home = os.environ.get("HOME")
        os.environ["HOME"] = str(self.home)
        try:
            with redirect_stdout(output), patch("sys.stderr", error):
                with self.assertRaises(SystemExit):
                    pr_verifier_cli.main([
                        "--repository", "FrancescoCognome/termoose",
                        "--token-file", str(self.home / ".config/token"),
                        "--pr-number", str(self.candidate.number),
                        "--expected-base-sha", self.candidate.base_sha,
                        "--expected-head-sha", self.candidate.head_sha,
                        "--auditor-version", "2026.12.28-r3.5.6",
                    ])
        finally:
            if env_home is None:
                os.environ.pop("HOME", None)
            else:
                os.environ["HOME"] = env_home
        self.assertIn("invalid choice", error.getvalue())

    def test_explicit_publish_flag_posts_report_and_removes_ready_label(self):
        status, result, _, _, _, publisher_type = self.invoke(publish=True)
        self.assertEqual(status, 0)
        self.assertTrue(result["report_publication_enabled"])
        self.assertEqual(result["github_mutations"], "conditional PR report comment and tab:ready label removal")
        self.assertEqual(result["results"][0]["publication"]["status"], "published")
        publisher_type.assert_called_once_with(
            owner="FrancescoCognome", repo="termoose",
            token="publisher-token", timeout_seconds=10,
        )
        self.assertEqual(self.token_reader.call_count, 2)
        self.assertEqual(Path(self.token_reader.call_args_list[0].args[0]).name, "token")
        self.assertEqual(Path(self.token_reader.call_args_list[1].args[0]).name, "github-pr-publisher.token")
        publisher_type.return_value.publish.assert_called_once_with(
            number=12,
            head_ref=self.candidate.head_ref,
            head_sha=self.candidate.head_sha,
            base_ref="main",
            base_sha=self.candidate.base_sha,
            report={
                "schema": "TAB-repository-audit-v1", "status": "passed",
                "repository": {"head": self.candidate.head_sha},
                "pr_diff": {
                    "base_sha": self.candidate.base_sha,
                    "head_sha": self.candidate.head_sha,
                    "whitespace_check": "passed",
                },
            },
            auditor_version="2026.12.14-r3.5.4",
            devtools_result=None,
        )

    def test_missing_publisher_token_blocks_publication_after_checks(self):
        status, result, _, audit_call, _, publisher_type = self.invoke(
            publish=True, publisher_token_error=True,
        )
        self.assertEqual(status, 1)
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["results"][0]["publication"]["status"], "blocked")
        self.assertIn("publisher token unavailable", result["results"][0]["publication"]["error"])
        self.client_type.assert_called_once()
        audit_call.assert_called_once()
        self.assertEqual(self.token_reader.call_count, 2)
        publisher_type.assert_not_called()

    def test_failed_auditor_preflight_blocks_before_worktree_or_audit(self):
        failed = AuditorPreflightResult(
            status="blocked",
            doctor=PrAuditResult(status="completed", exit_code=2, duration_ms=5,
                output_bytes=80, report={"schema": "TAB-auditor-doctor-v1", "profile": "audit-only", "status": "blocked"}),
            self_test=PrAuditResult(status="not-run", exit_code=2, duration_ms=0,
                output_bytes=0, report=None, error="doctor did not pass"),
        )
        status, result, manager_type, audit_call, devtools_call, publisher_type = self.invoke(preflight=failed)
        self.assertEqual(status, 2)
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["auditor_preflight"]["status"], "blocked")
        manager_type.assert_not_called()
        audit_call.assert_not_called()
        devtools_call.assert_not_called()
        publisher_type.assert_not_called()
        self.assertEqual(self.token_reader.call_count, 0)

    def test_static_execution_gate_blocks_before_github_intake(self):
        status, result, manager_type, audit_call, devtools_call, publisher_type = self.invoke(
            check_profile="ci-all", execute_checks=True, execution_gate=False,
        )
        self.assertEqual(status, 2)
        self.assertEqual(result["status"], "blocked")
        self.assertIn("OS isolation and egress", result["error"])
        manager_type.assert_not_called()
        audit_call.assert_not_called()
        devtools_call.assert_not_called()
        publisher_type.assert_not_called()
        self.assertEqual(self.token_reader.call_count, 0)

    def test_uses_one_explicitly_pinned_pr_and_clears_read_token(self):
        status, result, manager_type, audit_call, _, publisher_type = self.invoke()
        self.assertEqual(status, 0)
        self.assertEqual(result["candidate_count"], 1)
        self.client_type.return_value.get_pinned_pr.assert_called_once_with(
            number=12,
            repository_id=1473002773,
            expected_base_sha="b" * 40,
            expected_head_sha="a" * 40,
            allowed_base_refs=("main",),
        )
        self.client_type.return_value.list_ready.assert_not_called()
        manager_type.assert_called_once()
        manager_type.return_value.prepare.assert_called_once()
        audit_call.assert_called_once()
        self.assertIsNone(self.client_type.return_value.token)
        self.assertEqual(self.token_reader.call_count, 1)
        self.client_type.assert_called_once_with(
            owner="FrancescoCognome", repo="termoose", timeout_seconds=10,
        )
        manager_type.assert_called_once_with(
            home=self.home,
            owner="FrancescoCognome",
            repo="termoose",
            git_executable="/trusted/bin/git",
            timeout_seconds=30,
            allowed_base_refs=("main",),
            fetch_token="secret-token",
        )
        self.assertEqual(
            self.preflight_call.call_args.kwargs["git_executable"],
            "/trusted/bin/git",
        )
        publisher_type.assert_not_called()

    def test_tree_preflight_failure_blocks_before_worktree(self):
        output = io.StringIO()
        env_home = os.environ.get("HOME")
        os.environ["HOME"] = str(self.home)
        try:
            with patch.object(pr_verifier_cli, "read_dedicated_token", return_value="secret-token") as token_reader, \
                 patch.object(
                     pr_verifier_cli, "load_trusted_git_config",
                     return_value=TrustedGit("/trusted/bin/git", "a" * 64, "git version 2.56.1"),
                 ), \
                 patch.object(pr_verifier_cli, "GitHubPrQueueClient") as client_type, \
                 patch.object(pr_verifier_cli, "PrWorktreeManager") as manager_type, \
                 redirect_stdout(output):
                client_type.return_value.get_pinned_pr.return_value = self.candidate
                client_type.return_value.get_tree_snapshot.side_effect = pr_verifier_cli.PrQueueError(
                    "GitHub tree exceeds the aggregate file-count or byte limit"
                )
                status = pr_verifier_cli.main([
                    "--repository", "FrancescoCognome/termoose",
                    "--token-file", str(self.home / ".config/token"),
                    "--pr-number", "12",
                    "--expected-base-sha", "b" * 40,
                    "--expected-head-sha", "a" * 40,
                ])
        finally:
            if env_home is None:
                os.environ.pop("HOME", None)
            else:
                os.environ["HOME"] = env_home
        result = json.loads(output.getvalue())
        self.assertEqual(status, 2)
        self.assertEqual(result["status"], "blocked")
        client_type.return_value.get_tree_snapshot.assert_called_once()
        manager_type.assert_not_called()
        self.assertEqual(token_reader.call_count, 0)

    def test_missing_trusted_git_config_blocks_before_read_token_or_api(self):
        status, result, manager_type, audit_call, devtools_call, publisher_type = self.invoke(
            trusted_git_error=TrustedGitError("missing trusted Git config"),
        )
        self.assertEqual(status, 2)
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(self.token_reader.call_count, 0)
        self.client_type.assert_not_called()
        manager_type.assert_not_called()
        audit_call.assert_not_called()
        devtools_call.assert_not_called()
        publisher_type.assert_not_called()

    def test_pinned_pr_identity_mismatch_blocks_before_worktree(self):
        output = io.StringIO()
        env_home = os.environ.get("HOME")
        os.environ["HOME"] = str(self.home)
        try:
            with patch.object(pr_verifier_cli, "read_dedicated_token", return_value="secret-token") as token_reader, \
                 patch.object(
                     pr_verifier_cli, "load_trusted_git_config",
                     return_value=TrustedGit("/trusted/bin/git", "a" * 64, "git version 2.56.1"),
                 ), \
                 patch.object(pr_verifier_cli, "GitHubPrQueueClient") as client_type, \
                 patch.object(pr_verifier_cli, "PrWorktreeManager") as manager_type, \
                 redirect_stdout(output):
                client_type.return_value.get_pinned_pr.side_effect = pr_verifier_cli.PrQueueError(
                    "live PR base/head SHA does not match the explicit pinned identity"
                )
                status = pr_verifier_cli.main([
                    "--repository", "FrancescoCognome/termoose",
                    "--token-file", str(self.home / ".config/token"),
                    "--pr-number", "12",
                    "--expected-base-sha", "b" * 40,
                    "--expected-head-sha", "a" * 40,
                ])
        finally:
            if env_home is None:
                os.environ.pop("HOME", None)
            else:
                os.environ["HOME"] = env_home
        result = json.loads(output.getvalue())
        self.assertEqual(status, 2)
        self.assertEqual(result["status"], "blocked")
        manager_type.assert_not_called()
        self.assertEqual(token_reader.call_count, 0)

    def test_check_profile_requires_explicit_execution_flag(self):
        status, result, manager_type, audit_call, devtools_call, publisher_type = self.invoke(
            check_profile="ci-all",
        )
        self.assertEqual(status, 2)
        self.assertEqual(result["status"], "blocked")
        manager_type.return_value.prepare.assert_not_called()
        audit_call.assert_not_called()
        devtools_call.assert_not_called()
        publisher_type.assert_not_called()

    def test_explicit_check_profile_runs_and_publishes_redacted_summary(self):
        status, result, _, _, devtools_call, publisher_type = self.invoke(
            publish=True, check_profile="ci-all", execute_checks=True, execution_gate=True,
        )
        self.assertEqual(status, 0)
        self.assertEqual(result["execution"], "audit-and-fixed-checks")
        self.assertEqual(result["source_code_execution"], "repository validation/tests executed")
        self.assertEqual(result["results"][0]["devtools"]["status"], "passed")
        devtools_call.assert_called_once_with(
            worktree=self.worktree.path,
            expected_head_sha=self.candidate.head_sha,
            profile_id="ci-all",
            timeout_seconds=300,
            execution_authorized=True,
        )
        published_devtools = publisher_type.return_value.publish.call_args.kwargs["devtools_result"]
        self.assertEqual(published_devtools["profile_id"], "ci-all")
        self.assertIn("/private/tab/logs/test.log", json.dumps(published_devtools))

    def test_partial_publication_is_blocked_not_passed(self):
        partial = PrPublishResult(
            status="partial",
            comment_url="https://github.com/FrancescoCognome/termoose/pull/12#issuecomment-99",
            ready_label_removed=False,
            error="head changed",
        )
        status, result, _, _, _, _ = self.invoke(publish=True, publication=partial)
        self.assertEqual(status, 1)
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["results"][0]["publication"]["status"], "partial")

    def test_audit_findings_are_not_reported_as_passed(self):
        audit = PrAuditResult(
            status="completed", exit_code=1, duration_ms=10,
            output_bytes=50,
            report={
                "schema": "TAB-repository-audit-v1", "status": "findings",
                "repository": {"head": self.candidate.head_sha},
                "pr_diff": {
                    "base_sha": self.candidate.base_sha,
                    "head_sha": self.candidate.head_sha,
                    "whitespace_check": "passed",
                },
            },
        )
        status, result, _, _, devtools_call, _ = self.invoke(audit=audit)
        self.assertEqual(status, 1)
        self.assertEqual(result["status"], "findings")
        devtools_call.assert_not_called()

    def test_blocked_audit_is_not_published_or_tested(self):
        audit = PrAuditResult(
            status="blocked", exit_code=2, duration_ms=10,
            output_bytes=0, report=None, error="timeout",
        )
        status, result, _, _, devtools_call, publisher_type = self.invoke(
            audit=audit, publish=True, check_profile="ci-all", execute_checks=True, execution_gate=True,
        )
        self.assertEqual(status, 1)
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(self.token_reader.call_count, 1)
        devtools_call.assert_not_called()
        publisher_type.return_value.publish.assert_not_called()

    def test_auditor_report_for_different_head_blocks_checks_and_publication(self):
        mismatched = PrAuditResult(
            status="completed", exit_code=0, duration_ms=10,
            output_bytes=50,
            report={
                "schema": "TAB-repository-audit-v1", "status": "passed",
                "repository": {"head": "f" * 40},
                "pr_diff": {
                    "base_sha": self.candidate.base_sha,
                    "head_sha": "f" * 40,
                    "whitespace_check": "passed",
                },
            },
        )
        status, result, _, _, devtools_call, publisher_type = self.invoke(
            audit=mismatched,
            publish=True,
            check_profile="ci-all",
            execute_checks=True,
            execution_gate=True,
        )
        self.assertEqual(status, 1)
        self.assertEqual(result["status"], "blocked")
        self.assertFalse(result["results"][0]["audit"]["identity_matches"])
        self.assertIn("identity does not match", result["results"][0]["audit"]["error"])
        devtools_call.assert_not_called()
        publisher_type.return_value.publish.assert_not_called()

    def test_report_exit_code_mismatch_blocks_checks_and_publication(self):
        mismatched = PrAuditResult(
            status="completed", exit_code=1, duration_ms=10,
            output_bytes=50,
            report={
                "schema": "TAB-repository-audit-v1", "status": "passed",
                "repository": {"head": self.candidate.head_sha},
                "pr_diff": {
                    "base_sha": self.candidate.base_sha,
                    "head_sha": self.candidate.head_sha,
                    "whitespace_check": "passed",
                },
            },
        )
        status, result, _, _, devtools_call, publisher_type = self.invoke(
            audit=mismatched,
            publish=True,
            check_profile="ci-all",
            execute_checks=True,
            execution_gate=True,
        )
        self.assertEqual(status, 1)
        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["results"][0]["audit"]["exit_code"], 1)
        self.assertEqual(self.token_reader.call_count, 1)
        devtools_call.assert_not_called()
        publisher_type.return_value.publish.assert_not_called()


if __name__ == "__main__":
    unittest.main()
