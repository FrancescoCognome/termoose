from __future__ import annotations

from contextlib import redirect_stderr
from io import StringIO
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from coordination.worker.orchestrator_cli import main


class OrchestratorCliClaimGateTests(unittest.TestCase):
    def test_publish_plan_rejects_inbox_commit_changed_after_checks(self):
        task_id = "TAB-20261129-001"
        transport = SimpleNamespace(fetch_tasks=lambda _ref: [
            SimpleNamespace(
                task={"task_id": task_id, "title": "Checked task"},
                sha256="b" * 64,
                commit="d" * 40,
            )
        ])
        checked = SimpleNamespace(report=SimpleNamespace(
            task_commit="c" * 40,
            task_sha256="b" * 64,
            base_commit="e" * 40,
        ))
        error = StringIO()
        with (
            patch("coordination.worker.orchestrator_cli.load_local_policy", return_value=object()),
            patch("coordination.worker.orchestrator_cli.GitTransport", return_value=transport),
            patch("coordination.worker.orchestrator_cli.check_prepared_task", return_value=checked),
            patch("coordination.worker.orchestrator_cli.plan_task") as plan_task,
            patch("coordination.worker.orchestrator_cli.build_publication_plan") as build_plan,
            redirect_stderr(error),
        ):
            result = main([
                "--repo", "/unused/repo",
                "--policy", "/unused/policy.json",
                "publish-plan", task_id,
            ])
        self.assertEqual(result, 2)
        self.assertIn("task inbox commit or digest changed", error.getvalue())
        plan_task.assert_not_called()
        build_plan.assert_not_called()

    def test_claim_only_mode_fails_before_policy_or_repository_access(self):
        error = StringIO()
        with redirect_stderr(error):
            result = main([
                "--repo", "/path/that/must/not/be-opened",
                "--policy", "/policy/that/must/not/be-read.json",
                "claim", "TAB-20261129-001",
            ])
        self.assertEqual(result, 2)
        self.assertIn("claim-only mode is disabled", error.getvalue())
        self.assertIn("prepare command", error.getvalue())


if __name__ == "__main__":
    unittest.main()
