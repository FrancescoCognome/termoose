from __future__ import annotations

import os
import stat
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

from coordination.worker.pr_audit import AuditorPreflightResult, PrAuditResult
from coordination.worker.pr_cluster_audit_stage import (
    AUDIT_TRUSTED_SCHEMA,
    audit_trusted_workspace,
)
from coordination.worker.pr_cluster_handoff import prepared_worktree_from_result
from coordination.worker.pr_cluster_lock import pr_cluster_session_lock
from coordination.worker.pr_cluster_prepare import (
    OPERATION_ID as PREPARE_OPERATION_ID,
    PREPARE_AUDIT_SCHEMA,
    PrepareAuditResult,
)
from coordination.worker.pr_worktree import PreparedPrWorktree
from coordination.worker.trusted_git import TrustedGit


class FakeManager:
    def __init__(self, *, mirror: Path):
        self.mirror = mirror
        self.uid = os.getuid()
        self.verify_calls = []
        self.worktrees = mirror.parent / "worktrees"
        self.repository = "FrancescoCognome/termoose"
        self.git_executable = "/usr/bin/git"
        self.fetch_token = None
        self.environment = {"HOME": "/tmp/test-home"}

    def _env(self):
        return dict(self.environment)

    def _git(self, *args):
        if args == ("rev-parse", "--is-bare-repository"):
            return b"true"
        if args == ("remote", "get-url", "origin"):
            return b"https://github.com/FrancescoCognome/termoose.git"
        if len(args) == 3 and args[0] == "rev-parse" and args[1] == "--verify":
            return b"b" * 40
        raise AssertionError(f"unexpected Git read: {args}")

    def _verify_existing_worktree(self, destination, expected_head):
        self.verify_calls.append((destination, expected_head))


class AuditTrustedStageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name) / "home"
        self.home.mkdir(mode=0o700)
        self.root = self.home / ".local" / "share" / "termoose" / "tab"
        self.worktrees = self.root / "worktrees"
        self.worktrees.mkdir(parents=True, mode=0o700)
        for path in (self.home / ".local", self.home / ".local/share",
                     self.home / ".local/share/termoose", self.root, self.worktrees):
            path.chmod(0o700)
        self.mirror = self.root / "mirror.git"
        self.mirror.mkdir(mode=0o700)
        (self.mirror / "objects").mkdir(mode=0o700)
        self.destination = self.worktrees / ("pr-12-" + "a" * 12)
        self.destination.mkdir(mode=0o700)
        (self.destination / ".git").write_text("gitdir: ../mirror.git/worktrees/pr-12\n", encoding="utf-8")
        (self.destination / ".git").chmod(0o600)
        self.prepared = PreparedPrWorktree(
            number=12, path=self.destination, head_sha="a" * 40, base_sha="b" * 40,
            head_ref="feat/chatgpt/test", base_ref="main",
        )
        self.manager = FakeManager(mirror=self.mirror)
        self.preflight = AuditorPreflightResult(
            status="passed",
            doctor=PrAuditResult("completed", 0, 1, 1, {"status": "passed", "profile": "audit-only"}),
            self_test=PrAuditResult("completed", 0, 1, 1, {"status": "passed", "profile": "full"}),
        )
        self.home_patch = patch(
            "coordination.worker.audit_report_store.Path.home", return_value=self.home
        )
        self.home_patch.start()
        self.addCleanup(self.home_patch.stop)
        self.report_id = "d" * 32
        self.audit_report = {
            "schema": "TAB-repository-audit-v1",
            "report_id": self.report_id,
            "status": "passed",
            "repository": {"head": "a" * 40},
            "pr_diff": {
                "base_sha": "b" * 40, "head_sha": "a" * 40,
                "whitespace_check": "passed",
            },
            "findings": [],
            "checks": [{"id": "sample", "status": "passed"}],
            "local_path": str(self.home / "private"),
        }
        self.audit = PrAuditResult("completed", 0, 10, 128, self.audit_report)
        self.loader_calls = []
        self.preflight_calls = []
        self.audit_calls = []

    def tearDown(self):
        self.temp.cleanup()

    def invoke(self, **overrides):
        args = {
            "prepared_worktree": self.prepared,
            "home": self.home,
            "owner": "FrancescoCognome",
            "repo": "termoose",
            "number": 12,
            "base_ref": "main",
            "head_ref": "feat/chatgpt/test",
            "base_sha": "b" * 40,
            "head_sha": "a" * 40,
            "trusted_auditor_root": self.home / ".local/opt/termoose-auditor/r3",
            "trusted_git_loader": lambda home: self.loader_calls.append(home) or TrustedGit(executable="/usr/bin/git", sha256="0" * 64, version="git version 2.0"),
            "worktree_manager_factory": lambda **kwargs: self.manager,
            "auditor_preflight_runner": lambda **kwargs: self.preflight_calls.append(kwargs) or self.preflight,
            "audit_runner": lambda **kwargs: self.audit_calls.append(kwargs) or self.audit,
            "invocation_lock": lambda home: nullcontext(),
        }
        args.update(overrides)
        return audit_trusted_workspace(**args)

    def test_passes_only_after_pinned_workspace_and_report_validation(self):
        result = self.invoke()
        self.assertEqual(result.status, "passed")
        self.assertEqual(result.schema, AUDIT_TRUSTED_SCHEMA)
        self.assertEqual(result.operation_id, "tab.pr.audit_trusted.v1")
        self.assertTrue(result.identity_matches)
        self.assertEqual(result.findings_count, 0)
        self.assertEqual(result.checks_count, 1)
        self.assertTrue(self.preflight_calls[0]["report_store_required"])
        self.assertEqual(result.report_id, self.report_id)
        report_path = self.home / ".termoose" / "audits" / f"{self.report_id}.json"
        self.assertEqual(report_path.stat().st_mode & 0o777, 0o600)
        from coordination.worker.audit_report_store import load_report
        self.assertEqual(load_report(self.report_id), self.audit.report)
        self.assertEqual(result.github_access, "none")
        self.assertEqual(result.workspace_mutations, "none")
        self.assertEqual(len(self.manager.verify_calls), 1)
        self.assertEqual(self.manager.verify_calls[0], (self.destination, "a" * 40))
        self.assertEqual(len(self.audit_calls), 1)
        self.assertEqual(self.audit_calls[0]["operation"], "audit")
        self.assertEqual(self.audit_calls[0]["base_sha"], "b" * 40)
        git_env = self.manager._env()
        self.assertEqual(git_env["GIT_CONFIG_VALUE_0"], "false")
        self.assertEqual(git_env["GIT_CONFIG_VALUE_1"], os.devnull)
        self.assertEqual(git_env["GIT_CONFIG_VALUE_2"], "")
        self.assertEqual(git_env["GIT_CONFIG_VALUE_3"], "never")
        self.assertNotIn("token", self.audit_calls[0])

    def test_prepare_handoff_output_is_accepted_by_trusted_audit_stage(self):
        prepared_result = PrepareAuditResult(
            schema=PREPARE_AUDIT_SCHEMA,
            operation_id=PREPARE_OPERATION_ID,
            status="prepared",
            repository="FrancescoCognome/termoose",
            repository_id=1473002773,
            pull_request_number=12,
            base_ref="main",
            base_sha="b" * 40,
            head_ref="feat/chatgpt/test",
            head_sha="a" * 40,
            tree_sha="d" * 40,
            tree_entry_count=3,
            tree_file_count=2,
            tree_total_file_bytes=128,
            tree_max_file_bytes=96,
            tree_max_path_depth=2,
            auditor_preflight="passed",
            workspace_name="pr-12-" + "a" * 12,
            workspace_head_sha="a" * 40,
            workspace_detached=True,
            workspace_private=True,
            github_mutations="none",
            fetch_credential="discarded-after-fetch",
            reason=None,
        )
        prepared = prepared_worktree_from_result(
            prepared_result,
            home=self.home,
            owner="FrancescoCognome",
            repo="termoose",
            repository_id=1473002773,
            number=12,
            base_ref="main",
            base_sha="b" * 40,
            head_ref="feat/chatgpt/test",
            head_sha="a" * 40,
        )
        result = self.invoke(prepared_worktree=prepared)
        self.assertEqual(result.status, "passed")
        self.assertTrue(result.identity_matches)
        self.assertEqual(self.manager.verify_calls, [(self.destination, "a" * 40)])
        self.assertEqual(len(self.audit_calls), 1)

    def test_audit_stage_rejects_audit_only_self_test_for_report_store_gate(self):
        self.preflight = AuditorPreflightResult(
            status="passed",
            doctor=PrAuditResult(
                "completed", 0, 1, 1,
                {"status": "passed", "profile": "audit-only"},
            ),
            self_test=PrAuditResult(
                "completed", 0, 1, 1,
                {"status": "passed", "profile": "audit-only"},
            ),
        )
        result = self.invoke()
        self.assertEqual(result.status, "blocked")
        self.assertEqual(self.audit_calls, [])
        self.assertIn("report-store preflight", result.reason or "")

    def test_no_persistence_accepts_audit_only_preflight_and_never_touches_report_store(self):
        selected_preflight = AuditorPreflightResult(
            status="passed",
            doctor=self.preflight.doctor,
            self_test=PrAuditResult(
                "completed", 0, 1, 1,
                {"schema": "TAB-auditor-self-test-v1", "profile": "audit-only", "status": "passed"},
            ),
        )
        with (
            patch("coordination.worker.pr_cluster_audit_stage.save_report") as save_report,
            patch("coordination.worker.pr_cluster_audit_stage.load_report") as load_report,
        ):
            result = self.invoke(
                report_persistence="disabled",
                auditor_preflight_runner=lambda **kwargs: self.preflight_calls.append(kwargs) or selected_preflight,
            )
        self.assertEqual(result.status, "passed")
        self.assertIsNone(result.report_id)
        self.assertFalse(self.preflight_calls[0]["report_store_required"])
        save_report.assert_not_called()
        load_report.assert_not_called()
        self.assertFalse((self.home / ".termoose" / "audits").exists())

    def test_no_persistence_still_rejects_malformed_auditor_report_schema(self):
        selected_preflight = AuditorPreflightResult(
            status="passed",
            doctor=self.preflight.doctor,
            self_test=PrAuditResult(
                "completed", 0, 1, 1,
                {"schema": "TAB-auditor-self-test-v1", "profile": "audit-only", "status": "passed"},
            ),
        )
        malformed = PrAuditResult(
            "completed", 0, 10, 128,
            {**self.audit_report, "schema": "unexpected-report-schema"},
        )
        with patch("coordination.worker.pr_cluster_audit_stage.save_report") as save_report:
            result = self.invoke(
                report_persistence="disabled",
                auditor_preflight_runner=lambda **kwargs: selected_preflight,
                audit_runner=lambda **kwargs: malformed,
            )
        self.assertEqual(result.status, "blocked")
        save_report.assert_not_called()

    def test_findings_are_a_valid_non_blocked_outcome(self):
        report = dict(self.audit.report)
        report["status"] = "findings"
        report["findings"] = [{
            "check_id": "policy-paths", "status": "failed",
            "rule_id": "credential-shaped-path", "path": "docs/example.env",
            "detail": "must never be exposed",
        }]
        report["report_id"] = "e" * 32
        self.report_id = report["report_id"]
        self.audit = PrAuditResult("completed", 1, 10, 128, report)
        result = self.invoke()
        self.assertEqual(result.status, "findings")
        self.assertEqual(result.findings_count, 1)
        self.assertEqual(result.report_id, self.report_id)
        # Private persistence keeps the established result surface unchanged.
        self.assertEqual(result.finding_summaries, ())
        self.assertFalse(result.finding_summaries_truncated)

    def test_no_persistence_returns_bounded_sanitized_finding_summaries_only(self):
        selected_preflight = AuditorPreflightResult(
            status="passed",
            doctor=self.preflight.doctor,
            self_test=PrAuditResult(
                "completed", 0, 1, 1,
                {"schema": "TAB-auditor-self-test-v1", "profile": "audit-only", "status": "passed"},
            ),
        )
        findings = [{
            "check_id": "secret-scan", "status": "failed",
            "rule_id": "high-entropy", "path": f"src/file-{index}.py",
            "line": index + 1, "detail": "SENSITIVE_VALUE_MUST_NOT_LEAK",
        } for index in range(22)]
        findings.insert(1, {
            "check_id": "policy-paths", "status": "failed",
            "rule_id": "credential-shaped-path", "path": "../outside.env",
            "detail": "unsafe path must be omitted",
        })
        report = {
            **self.audit_report, "status": "findings", "findings": findings,
        }
        self.audit = PrAuditResult("completed", 1, 10, 128, report)
        with (
            patch("coordination.worker.pr_cluster_audit_stage.save_report") as save_report,
            patch("coordination.worker.pr_cluster_audit_stage.load_report") as load_report,
        ):
            result = self.invoke(
                report_persistence="disabled",
                auditor_preflight_runner=lambda **kwargs: self.preflight_calls.append(kwargs) or selected_preflight,
            )
        self.assertEqual(result.status, "findings")
        self.assertEqual(result.findings_count, 23)
        self.assertEqual(len(result.finding_summaries), 20)
        self.assertTrue(result.finding_summaries_truncated)
        self.assertIsNone(result.report_id)
        self.assertFalse(self.preflight_calls[0]["report_store_required"])
        save_report.assert_not_called()
        load_report.assert_not_called()
        rendered = repr(result.finding_summaries)
        self.assertNotIn("SENSITIVE_VALUE_MUST_NOT_LEAK", rendered)
        self.assertNotIn("outside.env", rendered)
        self.assertNotIn("detail", rendered)

    def test_finding_summary_rejects_windows_drive_and_unicode_format_paths(self):
        from coordination.worker.pr_cluster_audit_stage import _safe_finding_summaries

        for unsafe_path in ("C:/outside.env", "docs/safe\u202eenv.txt", "docs/line\u2028break.txt", "docs/surrogate\udcffname.txt"):
            with self.subTest(path=repr(unsafe_path)):
                findings = [{
                    "check_id": "policy-paths", "rule_id": "credential-shaped-path",
                    "status": "failed", "path": unsafe_path,
                }]
                summaries, truncated = _safe_finding_summaries(findings)
                self.assertEqual(summaries, ())
                self.assertTrue(truncated)

    def test_missing_report_identifier_blocks_private_persistence(self):
        report = dict(self.audit.report)
        report.pop("report_id")
        self.audit = PrAuditResult("completed", 0, 10, 128, report)
        result = self.invoke()
        self.assertEqual(result.status, "blocked")
        self.assertIsNone(result.report_id)
        self.assertIn("identifier", result.reason or "")

    def test_private_report_storage_failure_blocks_audit_stage(self):
        with patch(
            "coordination.worker.pr_cluster_audit_stage.save_report",
            side_effect=OSError("private store unavailable"),
        ):
            result = self.invoke()
        self.assertEqual(result.status, "blocked")
        self.assertIsNone(result.report_id)
        self.assertIn("stored and verified safely", result.reason or "")

    def test_missing_workspace_blocks_before_trusted_components(self):
        self.destination.rename(self.destination.with_name("moved"))
        result = self.invoke()
        self.assertEqual(result.status, "blocked")
        self.assertEqual(self.loader_calls, [])
        self.assertEqual(self.audit_calls, [])

    def test_non_deterministic_workspace_path_is_rejected(self):
        other = self.worktrees / "pr-12-other"
        self.prepared = PreparedPrWorktree(
            number=12, path=other, head_sha="a" * 40, base_sha="b" * 40,
            head_ref="feat/chatgpt/test", base_ref="main",
        )
        result = self.invoke()
        self.assertEqual(result.status, "blocked")
        self.assertEqual(self.manager.verify_calls, [])

    def test_symlinked_workspace_is_rejected(self):
        outside = Path(self.temp.name) / "outside"
        outside.mkdir()
        (self.destination / ".git").unlink()
        self.destination.rmdir()
        self.destination.symlink_to(outside, target_is_directory=True)
        result = self.invoke()
        self.assertEqual(result.status, "blocked")
        self.assertEqual(self.manager.verify_calls, [])

    def test_workspace_with_wrong_owner_is_rejected(self):
        real_lstat = Path.lstat

        def wrong_owner_lstat(path):
            info = real_lstat(path)
            if path == self.destination:
                return SimpleNamespace(st_mode=info.st_mode, st_uid=os.getuid() + 1)
            return info

        with patch.object(Path, "lstat", wrong_owner_lstat):
            result = self.invoke()
        self.assertEqual(result.status, "blocked")
        self.assertEqual(self.manager.verify_calls, [])

    def test_workspace_with_group_or_world_permissions_is_rejected(self):
        self.destination.chmod(0o755)
        result = self.invoke()
        self.assertEqual(result.status, "blocked")
        self.assertEqual(self.manager.verify_calls, [])

    def test_missing_workspace_blocks_before_preflight(self):
        self.destination.rename(self.destination.with_name("old"))
        result = self.invoke()
        self.assertEqual(result.status, "blocked")
        self.assertEqual(self.preflight_calls, [])

    def test_mirror_origin_mismatch_blocks(self):
        original = self.manager._git
        self.manager._git = lambda *args: (
            b"true" if args == ("rev-parse", "--is-bare-repository")
            else b"https://github.com/other/repo.git"
        )
        result = self.invoke()
        self.assertEqual(result.status, "blocked")
        self.assertEqual(self.manager.verify_calls, [])
        self.manager._git = original

    def test_base_commit_mismatch_in_mirror_blocks(self):
        original = self.manager._git
        self.manager._git = lambda *args: (
            b"c" * 40 if len(args) == 3 and args[0] == "rev-parse"
            else original(*args)
        )
        result = self.invoke()
        self.assertEqual(result.status, "blocked")
        self.assertEqual(self.manager.verify_calls, [])

    def test_manager_with_fetch_credential_is_rejected(self):
        self.manager.fetch_token = "unexpected"
        result = self.invoke()
        self.assertEqual(result.status, "blocked")
        self.assertEqual(self.manager.verify_calls, [])
        self.manager.fetch_token = None

    def test_existing_attached_or_dirty_workspace_is_rejected_by_shared_verifier(self):
        for reason in ("movable branch", "not clean"):
            with self.subTest(reason=reason):
                self.manager._verify_existing_worktree = lambda *args, _reason=reason: (_ for _ in ()).throw(
                    RuntimeError(_reason)
                )
                result = self.invoke()
                self.assertEqual(result.status, "blocked")
                self.assertEqual(self.audit_calls, [])
                self.manager._verify_existing_worktree = lambda destination, head: None
                self.audit_calls.clear()

    def test_missing_trusted_git_pin_blocks_before_audit(self):
        result = self.invoke(
            trusted_git_loader=lambda home: (_ for _ in ()).throw(RuntimeError("pin missing")),
        )
        self.assertEqual(result.status, "blocked")
        self.assertEqual(self.audit_calls, [])

    def test_object_alternates_are_rejected(self):
        info = self.mirror / "objects" / "info"
        info.mkdir()
        (info / "alternates").write_text("/outside/objects", encoding="utf-8")
        result = self.invoke()
        self.assertEqual(result.status, "blocked")
        self.assertEqual(self.manager.verify_calls, [])

    def test_mirror_symlink_is_rejected(self):
        real = self.mirror.with_name("mirror-real")
        self.mirror.rename(real)
        self.mirror.symlink_to(real, target_is_directory=True)
        result = self.invoke()
        self.assertEqual(result.status, "blocked")
        self.assertEqual(self.manager.verify_calls, [])

    def test_invocation_lock_is_held_for_the_audit(self):
        calls = []
        result = self.invoke(invocation_lock=lambda home: calls.append(home) or nullcontext())
        self.assertEqual(result.status, "passed")
        self.assertEqual(calls, [self.home])

    def test_audit_can_borrow_one_active_session_lock_without_nested_flock(self):
        with pr_cluster_session_lock(self.home) as lease:
            result = self.invoke(
                lock_lease=lease,
                invocation_lock=lambda home: (_ for _ in ()).throw(
                    AssertionError("borrowed lease must not acquire a second lock")
                ),
            )
            lease.assert_active(self.home)
        self.assertEqual(result.status, "passed")
        self.assertEqual(len(self.audit_calls), 1)

    def test_audit_rejects_a_lease_owned_by_another_home(self):
        other_home = Path(self.temp.name) / "other-home"
        other_home.mkdir(mode=0o700)
        with pr_cluster_session_lock(other_home) as lease:
            result = self.invoke(lock_lease=lease)
        self.assertEqual(result.status, "blocked")
        self.assertEqual(self.audit_calls, [])

    def test_lock_failure_blocks_before_audit(self):
        result = self.invoke(
            invocation_lock=lambda home: (_ for _ in ()).throw(RuntimeError("lock busy")),
        )
        self.assertEqual(result.status, "blocked")
        self.assertEqual(self.audit_calls, [])

    def test_preflight_failure_blocks_without_running_audit(self):
        self.preflight = AuditorPreflightResult(
            status="blocked",
            doctor=PrAuditResult("blocked", 2, 1, 0, None),
            self_test=PrAuditResult("not-run", 2, 0, 0, None),
        )
        result = self.invoke()
        self.assertEqual(result.status, "blocked")
        self.assertEqual(self.audit_calls, [])

    def test_report_sha_mismatch_is_blocked(self):
        report = dict(self.audit.report)
        report["repository"] = {"head": "c" * 40}
        self.audit = PrAuditResult("completed", 0, 10, 128, report)
        result = self.invoke()
        self.assertEqual(result.status, "blocked")
        self.assertFalse(result.identity_matches)

    def test_timeout_or_output_limit_result_is_blocked(self):
        self.audit = PrAuditResult("blocked", 2, 300000, 2 * 1024 * 1024, None,
                                   "trusted auditor timed out")
        result = self.invoke()
        self.assertEqual(result.status, "blocked")
        self.assertEqual(result.audit_status, "blocked")

    def test_malformed_report_schema_is_blocked(self):
        report = {
            "status": "passed",
            "repository": {"head": "a" * 40},
            "pr_diff": {
                "base_sha": "b" * 40, "head_sha": "a" * 40,
                "whitespace_check": "passed",
            },
        }
        self.audit = PrAuditResult("completed", 0, 10, 128, report)
        result = self.invoke()
        self.assertEqual(result.status, "blocked")
        self.assertIn("schema", result.reason or "")

    def test_exit_code_inconsistency_is_blocked(self):
        self.audit = PrAuditResult("completed", 1, 10, 128, self.audit.report)
        result = self.invoke()
        self.assertEqual(result.status, "blocked")

    def test_unexpected_error_is_returned_as_sanitized_blocked_result(self):
        result = self.invoke(
            trusted_git_loader=lambda home: (_ for _ in ()).throw(RuntimeError(str(self.home / "secret"))),
        )
        self.assertEqual(result.status, "blocked")
        self.assertNotIn(str(self.home), result.reason or "")
        self.assertNotIn("secret", result.reason or "")

    def test_receipt_never_contains_absolute_paths_or_raw_report(self):
        result = self.invoke()
        rendered = repr(result)
        self.assertNotIn(str(self.home), rendered)
        self.assertNotIn("local_path", rendered)
        self.assertNotIn("private", rendered)

    def test_pinned_input_mismatch_blocks(self):
        result = self.invoke(head_sha="c" * 40)
        self.assertEqual(result.status, "blocked")
        self.assertEqual(self.audit_calls, [])


if __name__ == "__main__":
    unittest.main()
