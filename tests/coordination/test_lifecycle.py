from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from coordination.worker.git_adapter import (ClaimNotCreatedError, ClaimResultUncertainError,
                                             GitAdapterError, RemoteTask)
from coordination.worker.lifecycle import (OrchestrationError, check_prepared_task,
                                           claim_task, load_prepared_task,
                                           plan_pending_tasks, prepare_task)
from coordination.worker.policy import LocalPolicy


def task(task_id="TAB-20261129-001", requested=None, base_ref=None):
    return {
        "schema_version": "1.0",
        "task_id": task_id,
        "status": "pending",
        "created_at": "2026-11-29T08:00:00+01:00",
        "created_by": "chatgpt",
        "assigned_to": "goose",
        "priority": "normal",
        "title": "Lifecycle test",
        "objective": "Verify one-shot planning and explicit claim.",
        "scope": {"include": ["docs/**"], "exclude": ["docs/private/**"]},
        "acceptance_criteria": ["Fail closed."],
        "constraints": [],
        "requested_checks": requested if requested is not None else ["repository-validation"],
        "publication": "pull_request",
        "runtime_changes": False,
        **({"base_ref": base_ref} if base_ref is not None else {}),
    }


def policy():
    return LocalPolicy(
        "test-policy-v1",
        ("repository-validation",),
        ("docs/**",),
        ("repository-validation",),
        ("docs/credentials/**",),
    )


def static_policy():
    return LocalPolicy(
        "test-static-policy-v1",
        ("workspace-integrity", "path-scope", "secret-scan", "python-syntax", "json-syntax"),
        ("docs/**",),
        ("workspace-integrity", "path-scope", "secret-scan"),
        ("docs/credentials/**",),
    )


class FakeTransport:
    def __init__(self, repo, items):
        self.repo = Path(repo)
        self.items = items
        self.claim_calls = []
        self.base_commit = None
        self.claim_error = None

    def fetch_tasks(self, task_ref):
        return list(self.items)

    def claim(self, task_id, task_ref, state_dir, expected_task_sha256=None, expected_task_commit=None):
        self.claim_calls.append((task_id, task_ref, expected_task_sha256, expected_task_commit))
        if self.claim_error is not None:
            raise self.claim_error
        return "c" * 40

    def fetch_commit(self, ref):
        if ref != "main" or self.base_commit is None:
            raise GitAdapterError("unapproved or unavailable base")
        return self.base_commit


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name) / "checkout"
        self.repo.mkdir()
        subprocess.run(["git", "init", "--initial-branch=main", str(self.repo)], check=True, capture_output=True)
        subprocess.run(["git", "config", "user.name", "TAB lifecycle tests"], cwd=self.repo, check=True)
        subprocess.run(["git", "config", "user.email", "tab-lifecycle@localhost"], cwd=self.repo, check=True)
        (self.repo / "docs").mkdir()
        (self.repo / "docs" / "base.md").write_text("trusted base\n", encoding="utf-8")
        subprocess.run(["git", "add", "."], cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-m", "base"], cwd=self.repo, check=True, capture_output=True)
        base_commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.repo, check=True, capture_output=True, text=True).stdout.strip()
        self.item = RemoteTask(task(), "a" * 64, "b" * 40, "coordination/inbox/TAB-20261129-001.json")
        self.transport = FakeTransport(self.repo, [self.item])
        self.transport.base_commit = base_commit

    def tearDown(self):
        self.tmp.cleanup()

    def test_plan_is_read_only_and_does_not_claim(self):
        result = plan_pending_tasks(self.transport, policy=policy())
        self.assertEqual(result[0]["status"], "ready-to-claim")
        self.assertEqual(self.transport.claim_calls, [])

    def test_plan_persists_private_audit_report_when_requested(self):
        result = plan_pending_tasks(self.transport, policy=policy(), persist_reports=True)
        report_path = Path(result[0]["report_path"])
        self.assertTrue(report_path.is_file())
        self.assertEqual(report_path.parent, self.repo / ".git" / "tab-reports")
        report = json.loads(report_path.read_text(encoding="utf-8"))
        self.assertEqual(report["status"], "ready-to-claim")
        self.assertEqual(report["execution"], "not-performed")
        self.assertEqual(report["goose"], "not-invoked")
        self.assertEqual(report["polling"], "not-started")
        self.assertEqual(report["publication"], "not-authorized")
        self.assertTrue(all(item["status"] == "not-run" for item in report["approved_checks"]))

    def test_blocked_plan_persists_audit_report_when_requested(self):
        blocked = RemoteTask(task(requested=["arbitrary-shell"]), "a" * 64, "b" * 40, "inbox.json")
        transport = FakeTransport(self.repo, [blocked])
        result = plan_pending_tasks(transport, policy=policy(), persist_reports=True)
        report = json.loads(Path(result[0]["report_path"]).read_text(encoding="utf-8"))
        self.assertEqual(result[0]["status"], "blocked")
        self.assertEqual(report["status"], "blocked")
        self.assertEqual(report["execution"], "not-performed")
        self.assertEqual(report["goose"], "not-invoked")
        self.assertEqual(transport.claim_calls, [])

    def test_policy_blocked_task_is_not_claimed(self):
        blocked = RemoteTask(task(requested=["arbitrary-shell"]), "a" * 64, "b" * 40, "inbox.json")
        transport = FakeTransport(self.repo, [blocked])
        result = plan_pending_tasks(transport, policy=policy())
        self.assertEqual(result[0]["status"], "blocked")
        self.assertEqual(transport.claim_calls, [])

    def test_claim_rejects_mismatched_preflight_digest_before_remote_claim(self):
        with self.assertRaises(OrchestrationError):
            claim_task(
                self.transport, policy=policy(), task_id="TAB-20261129-001",
                expected_task_sha256="a" * 64, expected_plan_sha256="0" * 64,
            )
        self.assertEqual(self.transport.claim_calls, [])

    def test_claim_rejects_same_content_recommit_before_remote_claim(self):
        with self.assertRaises(OrchestrationError):
            claim_task(
                self.transport, policy=policy(), task_id="TAB-20261129-001",
                expected_task_sha256=self.item.sha256, expected_task_commit="f" * 40,
            )
        self.assertEqual(self.transport.claim_calls, [])

    def test_explicit_claim_persists_minimal_state_without_execution(self):
        receipt = claim_task(
            self.transport, policy=policy(), task_id="TAB-20261129-001"
        )
        state_path = Path(receipt.state_path)
        value = json.loads(state_path.read_text(encoding="utf-8"))
        self.assertEqual(value["status"], "claimed")
        self.assertEqual(value["task_sha256"], "a" * 64)
        self.assertEqual(value["execution"], "not-performed")
        self.assertEqual(value["goose"], "not-invoked")
        self.assertEqual(len(self.transport.claim_calls), 1)
        self.assertEqual(self.transport.claim_calls[0][2], "a" * 64)

    def test_prepare_task_binds_claim_to_exact_intake_commit(self):
        calls = 0
        recommitted = RemoteTask(
            self.item.task, self.item.sha256, "f" * 40, self.item.path
        )

        def fetch_tasks(_task_ref):
            nonlocal calls
            calls += 1
            return [self.item] if calls == 1 else [recommitted]

        self.transport.fetch_tasks = fetch_tasks
        with self.assertRaises(OrchestrationError):
            prepare_task(
                self.transport, policy=policy(), task_id="TAB-20261129-001"
            )

        self.assertEqual(calls, 2)
        self.assertEqual(self.transport.claim_calls, [])
        workspace_root = self.repo / ".git" / "tab-workspaces"
        self.assertEqual(list(workspace_root.iterdir()) if workspace_root.exists() else [], [])

    def test_prepare_task_claims_and_creates_private_workspace_without_execution(self):
        receipt = prepare_task(
            self.transport, policy=policy(), task_id="TAB-20261129-001"
        )
        self.assertTrue(Path(receipt.workspace.path).is_dir())
        self.assertTrue(Path(receipt.workspace.manifest_path).is_file())
        self.assertTrue(Path(receipt.report_path).is_file())
        state = json.loads(Path(receipt.claim.state_path).read_text(encoding="utf-8"))
        self.assertTrue(state["workspace_prepared"])
        self.assertEqual(state["base_ref"], "main")
        self.assertEqual(state["base_commit"], self.transport.base_commit)
        self.assertEqual(state["execution"], "not-performed")
        report = json.loads(Path(receipt.report_path).read_text(encoding="utf-8"))
        self.assertEqual(report["phase"], "claimed")
        self.assertEqual(report["status"], "claimed")
        self.assertEqual(report["base_ref"], "main")
        self.assertEqual(report["base_commit"], self.transport.base_commit)
        self.assertTrue(all(item["status"] == "not-run" for item in report["approved_checks"]))
        self.assertEqual(len(self.transport.claim_calls), 1)

    def test_prepare_persists_inbox_ref_and_load_rejects_wrong_ref_explicitly(self):
        inbox_ref = "tab/inbox/TAB-20261129-001"
        prepared = prepare_task(
            self.transport, policy=policy(), task_id="TAB-20261129-001",
            task_ref=inbox_ref,
        )
        state = json.loads(Path(prepared.claim.state_path).read_text(encoding="utf-8"))
        self.assertEqual(state["task_ref"], inbox_ref)

        self.transport.fetch_tasks = lambda ref: [self.item] if ref == inbox_ref else []
        with self.assertRaisesRegex(
            OrchestrationError, "prepared task belongs to inbox ref.*--task-ref"
        ):
            load_prepared_task(
                self.transport, policy=policy(), task_id="TAB-20261129-001",
                task_ref="main",
            )

    def test_load_prepared_task_reports_missing_inbox_ref(self):
        prepared = prepare_task(
            self.transport, policy=policy(), task_id="TAB-20261129-001",
            task_ref="tab/inbox/TAB-20261129-001",
        )
        self.transport.fetch_tasks = lambda _ref: []
        with self.assertRaisesRegex(
            OrchestrationError, "task is not present in inbox ref.*--task-ref"
        ):
            load_prepared_task(
                self.transport, policy=policy(), task_id="TAB-20261129-001",
                task_ref="tab/inbox/TAB-20261129-001",
            )

    def test_check_command_runs_static_registry_and_updates_state(self):
        static_task = task(requested=["python-syntax", "json-syntax"])
        transport = FakeTransport(
            self.repo,
            [RemoteTask(static_task, "d" * 64, "b" * 40, "coordination/inbox/TAB-20261129-001.json")],
        )
        transport.base_commit = self.transport.base_commit
        prepared = prepare_task(
            transport, policy=static_policy(), task_id="TAB-20261129-001"
        )
        workspace_path = Path(prepared.workspace.path)
        (workspace_path / "docs" / "base.md").write_text("modified by fixture\n", encoding="utf-8")
        os.chmod(workspace_path / "docs" / "base.md", 0o600)
        checked = check_prepared_task(
            transport, policy=static_policy(), task_id="TAB-20261129-001"
        )
        self.assertEqual(checked.report.status, "passed")
        self.assertEqual(checked.report.phase, "checks")
        self.assertEqual(checked.report.base_commit, prepared.base_commit)
        self.assertTrue(any(item.check_id == "secret-scan" and item.status == "passed"
                            for item in checked.report.approved_checks))
        self.assertEqual(checked.diff.modified, ("docs/base.md",))
        self.assertTrue(Path(checked.report_path).is_file())
        state = json.loads(Path(prepared.claim.state_path).read_text(encoding="utf-8"))
        self.assertEqual(state["status"], "checks-passed")
        self.assertEqual(state["checks_report_path"], checked.report_path)
        self.assertEqual(state["execution"], "not-performed")
        self.assertEqual(state["goose"], "not-invoked")

    def test_check_command_reports_redacted_secret_findings(self):
        static_task = task(requested=["python-syntax", "json-syntax"])
        transport = FakeTransport(
            self.repo,
            [RemoteTask(static_task, "f" * 64, "b" * 40, "coordination/inbox/TAB-20261129-001.json")],
        )
        transport.base_commit = self.transport.base_commit
        prepared = prepare_task(
            transport, policy=static_policy(), task_id="TAB-20261129-001"
        )
        token = "ghp_" + "A" * 36
        pem_header = "-" * 5 + "BEGIN PRIVATE KEY" + "-" * 5
        pem_footer = "-" * 5 + "END PRIVATE KEY" + "-" * 5
        changed = Path(prepared.workspace.path) / "docs" / "base.md"
        changed.write_text(
            f'TOKEN = "{token}"\n' + pem_header + "\n" + "A" * 40 + "\n" + pem_footer + "\n",
            encoding="utf-8",
        )
        os.chmod(changed, 0o600)
        checked = check_prepared_task(
            transport, policy=static_policy(), task_id="TAB-20261129-001"
        )
        self.assertEqual(checked.report.status, "failed")
        self.assertTrue(any(item.rule_id == "github-token" for item in checked.secret_findings))
        self.assertTrue(any(item.rule_id == "private-key" for item in checked.secret_findings))
        report_text = Path(checked.report_path).read_text(encoding="utf-8")
        self.assertNotIn(token, report_text)
        self.assertNotIn(pem_header, report_text)
        state = json.loads(Path(prepared.claim.state_path).read_text(encoding="utf-8"))
        self.assertEqual(state["secret_findings_count"], len(checked.secret_findings))
        self.assertEqual(state["status"], "checks-failed")

    def test_check_command_fails_closed_on_out_of_scope_workspace_change(self):
        static_task = task(requested=["python-syntax", "json-syntax"])
        transport = FakeTransport(
            self.repo,
            [RemoteTask(static_task, "e" * 64, "b" * 40, "coordination/inbox/TAB-20261129-001.json")],
        )
        transport.base_commit = self.transport.base_commit
        prepared = prepare_task(
            transport, policy=static_policy(), task_id="TAB-20261129-001"
        )
        outside = Path(prepared.workspace.path) / "README.md"
        outside.write_text("outside scope\n", encoding="utf-8")
        os.chmod(outside, 0o600)
        checked = check_prepared_task(
            transport, policy=static_policy(), task_id="TAB-20261129-001"
        )
        statuses = {item.check_id: item.status for item in checked.report.approved_checks}
        self.assertEqual(checked.report.status, "failed")
        self.assertEqual(statuses["path-scope"], "failed")
        self.assertEqual(statuses["secret-scan"], "skipped")
        self.assertEqual(statuses["python-syntax"], "skipped")
        state = json.loads(Path(prepared.claim.state_path).read_text(encoding="utf-8"))
        self.assertEqual(state["status"], "checks-failed")

    def test_unmaterializable_base_tree_is_rejected_before_remote_claim(self):
        escape = self.repo / "docs" / "escape"
        escape.symlink_to("/etc/passwd")
        subprocess.run(["git", "add", "docs/escape"], cwd=self.repo, check=True)
        subprocess.run(["git", "commit", "-m", "unsupported symlink tree"], cwd=self.repo,
                       check=True, capture_output=True)
        self.transport.base_commit = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=self.repo, check=True,
            capture_output=True, text=True,
        ).stdout.strip()

        with self.assertRaises(OrchestrationError):
            prepare_task(self.transport, policy=policy(), task_id="TAB-20261129-001")

        self.assertEqual(self.transport.claim_calls, [])
        workspace_root = self.repo / ".git" / "tab-workspaces"
        self.assertEqual(list(workspace_root.iterdir()) if workspace_root.exists() else [], [])

    def test_prepare_task_cleans_workspace_when_local_state_blocks_claim(self):
        state_dir = self.repo / ".git" / "tab-state"
        state_dir.mkdir(mode=0o700)
        (state_dir / "TAB-20261129-001.json").write_text("{}\n", encoding="utf-8")
        os.chmod(state_dir, 0o700)

        with self.assertRaises(OrchestrationError):
            prepare_task(self.transport, policy=policy(), task_id="TAB-20261129-001")

        self.assertEqual(self.transport.claim_calls, [])
        workspace_root = self.repo / ".git" / "tab-workspaces"
        self.assertEqual(list(workspace_root.iterdir()) if workspace_root.exists() else [], [])

    def test_prepare_task_preserves_workspace_when_remote_claim_outcome_is_uncertain(self):
        self.transport.claim_error = ClaimResultUncertainError("simulated uncertain remote claim")

        with self.assertRaises(OrchestrationError):
            prepare_task(self.transport, policy=policy(), task_id="TAB-20261129-001")

        self.assertEqual(len(self.transport.claim_calls), 1)
        workspace_root = self.repo / ".git" / "tab-workspaces"
        snapshots = list(workspace_root.glob("TAB-20261129-001.*"))
        self.assertEqual(len(snapshots), 2)
        self.assertTrue(any(path.is_dir() for path in snapshots))
        self.assertTrue(any(path.is_file() for path in snapshots))

    def test_prepare_task_cleans_workspace_when_claim_was_definitely_not_created(self):
        self.transport.claim_error = ClaimNotCreatedError("task changed before remote claim")

        with self.assertRaises(OrchestrationError):
            prepare_task(self.transport, policy=policy(), task_id="TAB-20261129-001")

        self.assertEqual(len(self.transport.claim_calls), 1)
        workspace_root = self.repo / ".git" / "tab-workspaces"
        self.assertEqual(list(workspace_root.iterdir()), [])

    def test_unapproved_task_base_ref_is_blocked_before_claim(self):
        blocked_task = task(base_ref="feature/unapproved")
        transport = FakeTransport(
            self.repo,
            [RemoteTask(blocked_task, "d" * 64, "b" * 40, "coordination/inbox/TAB-20261129-001.json")],
        )
        transport.base_commit = self.transport.base_commit
        with self.assertRaises(OrchestrationError):
            prepare_task(transport, policy=policy(), task_id="TAB-20261129-001")
        self.assertEqual(transport.claim_calls, [])

    def test_missing_base_ref_fails_before_remote_claim(self):
        transport = FakeTransport(self.repo, [self.item])
        with self.assertRaises(OrchestrationError):
            prepare_task(transport, policy=policy(), task_id="TAB-20261129-001")
        self.assertEqual(transport.claim_calls, [])

    def test_existing_local_state_blocks_second_claim_attempt(self):
        state_dir = self.repo / ".git" / "tab-state"
        state_dir.mkdir(mode=0o700)
        state_path = state_dir / "TAB-20261129-001.json"
        state_path.write_text("{}", encoding="utf-8")
        os.chmod(state_dir, 0o700)
        with self.assertRaises(OrchestrationError):
            claim_task(self.transport, policy=policy(), task_id="TAB-20261129-001")
        self.assertEqual(self.transport.claim_calls, [])

    def test_claim_requires_real_git_directory(self):
        shutil.rmtree(self.repo / ".git")
        (self.repo / ".git").write_text("gitdir: elsewhere", encoding="utf-8")
        with self.assertRaises(OrchestrationError):
            claim_task(self.transport, policy=policy(), task_id="TAB-20261129-001")
        self.assertEqual(self.transport.claim_calls, [])

    def test_group_writable_git_metadata_blocks_claim(self):
        os.chmod(self.repo / ".git", 0o777)
        with self.assertRaises(OrchestrationError):
            claim_task(self.transport, policy=policy(), task_id="TAB-20261129-001")
        self.assertEqual(self.transport.claim_calls, [])

    def test_unknown_task_is_not_claimed(self):
        with self.assertRaises(OrchestrationError):
            claim_task(self.transport, policy=policy(), task_id="TAB-20261129-999")
        self.assertEqual(self.transport.claim_calls, [])


if __name__ == "__main__":
    unittest.main()
