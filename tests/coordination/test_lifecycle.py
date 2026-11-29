from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path

from coordination.worker.git_adapter import RemoteTask
from coordination.worker.lifecycle import OrchestrationError, claim_task, plan_pending_tasks
from coordination.worker.policy import LocalPolicy


def task(task_id="TAB-20261129-001", requested=None):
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
    }


def policy():
    return LocalPolicy(
        "test-policy-v1",
        ("repository-validation",),
        ("docs/**",),
        ("repository-validation",),
        ("docs/credentials/**",),
    )


class FakeTransport:
    def __init__(self, repo, items):
        self.repo = Path(repo)
        self.items = items
        self.claim_calls = []

    def fetch_tasks(self, task_ref):
        return list(self.items)

    def claim(self, task_id, task_ref, state_dir, expected_task_sha256=None):
        self.claim_calls.append((task_id, task_ref, expected_task_sha256))
        return "c" * 40


class LifecycleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name) / "checkout"
        (self.repo / ".git").mkdir(parents=True)
        self.item = RemoteTask(task(), "a" * 64, "b" * 40, "coordination/inbox/TAB-20261129-001.json")
        self.transport = FakeTransport(self.repo, [self.item])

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
        (self.repo / ".git").rmdir()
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
