from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import json
from io import StringIO
from pathlib import Path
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


    def test_run_command_dispatches_one_shot_pipeline_without_execution(self):
        task_id = "TAB-20261130-001"
        policy_value = object()
        transport = SimpleNamespace()
        expected = {
            "task_id": task_id,
            "status": "preflight-passed",
            "execution": "not-performed",
            "goose": "not-invoked",
            "polling": "not-started",
            "publication": "not-authorized",
        }
        output = StringIO()
        with (
            patch("coordination.worker.orchestrator_cli.load_local_policy", return_value=policy_value),
            patch("coordination.worker.orchestrator_cli.GitTransport", return_value=transport),
            patch("coordination.worker.orchestrator_cli.run_task_once", return_value=expected) as run_pipeline,
            redirect_stdout(output),
        ):
            result = main([
                "--repo", "/unused/repo",
                "--policy", "/unused/policy.json",
                "run", task_id,
            ])

        self.assertEqual(result, 0)
        run_pipeline.assert_called_once_with(
            transport, policy=policy_value, task_id=task_id, task_ref="main"
        )
        self.assertEqual(json.loads(output.getvalue()), expected)
        self.assertEqual(expected["goose"], "not-invoked")
        self.assertEqual(expected["publication"], "not-authorized")


    def test_execute_command_dispatches_with_explicit_goose_binary(self):
        task_id = "TAB-20261202-001"
        policy_value = object()
        transport = SimpleNamespace()
        expected = {"task_id": task_id, "status": "execution-checked", "goose": "invoked"}
        output = StringIO()
        with (
            patch("coordination.worker.orchestrator_cli.load_local_policy", return_value=policy_value),
            patch("coordination.worker.orchestrator_cli.GitTransport", return_value=transport),
            patch("coordination.worker.orchestrator_cli.execute_task_once", return_value=expected) as execute,
            redirect_stdout(output),
        ):
            result = main([
                "--repo", "/unused/repo", "--policy", "/unused/policy.json",
                "execute", task_id, "--goose-bin", "/termux/usr/bin/goose",
            ])
        self.assertEqual(result, 0)
        execute.assert_called_once_with(
            transport, policy=policy_value, policy_path=Path("/unused/policy.json"),
            task_id=task_id, goose_bin=Path("/termux/usr/bin/goose"),
            task_ref="main", publish=False,
        )
        self.assertEqual(json.loads(output.getvalue()), expected)



class OrchestratorCliGooseGateTests(unittest.TestCase):
    def test_execute_rejects_before_policy_or_repository_access_even_with_flags(self):
        stderr = StringIO()
        with (
            patch("coordination.worker.orchestrator_cli.load_local_policy") as load_policy,
            patch("coordination.worker.orchestrator_cli.GitTransport") as transport,
            redirect_stderr(stderr),
        ):
            result = main([
                "--repo", "/tmp/termoose",
                "--policy", "/tmp/tab-policy.json",
                "execute", "TAB-20261203-001",
                "--goose-bin", "/termux/usr/bin/goose",
                "--authorize-goose-execution",
                "--acknowledge-unconfined-risk",
            ])
        self.assertEqual(result, 2)
        load_policy.assert_not_called()
        transport.assert_not_called()
        self.assertIn("security gate is not passed", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
