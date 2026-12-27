from __future__ import annotations

from contextlib import redirect_stderr, redirect_stdout
import json
from io import StringIO
from pathlib import Path
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from coordination.worker.orchestrator_cli import main
from coordination.worker.pr_cluster_operator_auth import OperatorAuthError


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
            patch("coordination.worker.orchestrator_cli.require_weekly_login") as login,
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
        login.assert_not_called()
        self.assertIn("task inbox commit or digest changed", error.getvalue())
        plan_task.assert_not_called()
        build_plan.assert_not_called()

    def test_claim_only_mode_fails_before_policy_or_repository_access(self):
        error = StringIO()
        with (
            patch("coordination.worker.orchestrator_cli.require_weekly_login") as login,
            redirect_stderr(error),
        ):
            result = main([
                "--repo", "/path/that/must/not/be-opened",
                "--policy", "/policy/that/must/not/be-read.json",
                "claim", "TAB-20261129-001",
            ])
        self.assertEqual(result, 2)
        login.assert_not_called()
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
            patch("coordination.worker.orchestrator_cli.require_weekly_login") as login,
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
        login.assert_called_once()
        run_pipeline.assert_called_once_with(
            transport, policy=policy_value, task_id=task_id, task_ref="main"
        )
        self.assertEqual(json.loads(output.getvalue()), expected)
        self.assertEqual(expected["goose"], "not-invoked")
        self.assertEqual(expected["publication"], "not-authorized")



class OrchestratorCliWeeklyLoginTests(unittest.TestCase):
    def test_sensitive_commands_require_login_before_policy_or_remote_access(self):
        protected = [
            ["prepare", "TAB-20261227-001"],
            ["run", "TAB-20261227-001"],
            ["publish", "TAB-20261227-001"],
            ["poll-once", "--prepare-task-id", "TAB-20261227-001"],
        ]
        for command_args in protected:
            with self.subTest(command=command_args[0]):
                error = StringIO()
                with (
                    patch(
                        "coordination.worker.orchestrator_cli.require_weekly_login",
                        side_effect=OperatorAuthError("weekly login required"),
                    ) as login,
                    patch("coordination.worker.orchestrator_cli.load_local_policy") as load_policy,
                    patch("coordination.worker.orchestrator_cli.GitTransport") as transport,
                    redirect_stderr(error),
                ):
                    result = main([
                        "--repo", "/must-not-be-opened",
                        "--policy", "/must-not-be-read.json",
                        *command_args,
                    ])
                self.assertEqual(result, 2)
                login.assert_called_once()
                load_policy.assert_not_called()
                transport.assert_not_called()
                self.assertIn("weekly login required", error.getvalue())

    def test_successful_login_preserves_prepare_publish_and_selected_poll_dispatch(self):
        task_id = "TAB-20261227-002"
        policy = object()
        transport = object()
        expected = {"task_id": task_id, "status": "prepared"}
        prepared = SimpleNamespace(to_dict=lambda: expected)
        output = StringIO()
        with (
            patch("coordination.worker.orchestrator_cli.require_weekly_login") as login,
            patch("coordination.worker.orchestrator_cli.load_local_policy", return_value=policy),
            patch("coordination.worker.orchestrator_cli.GitTransport", return_value=transport),
            patch("coordination.worker.orchestrator_cli.prepare_task", return_value=prepared) as prepare_task,
            redirect_stdout(output),
        ):
            result = main([
                "--repo", "/unused/repo", "--policy", "/unused/policy.json",
                "prepare", task_id,
            ])
        self.assertEqual(result, 0)
        login.assert_called_once()
        prepare_task.assert_called_once_with(
            transport, policy=policy, task_id=task_id, task_ref="main"
        )
        self.assertEqual(json.loads(output.getvalue()), expected)

        publish_expected = {"task_id": task_id, "status": "published"}
        output = StringIO()
        with (
            patch("coordination.worker.orchestrator_cli.require_weekly_login") as login,
            patch("coordination.worker.orchestrator_cli.load_local_policy", return_value=policy),
            patch("coordination.worker.orchestrator_cli.GitTransport", return_value=transport),
            patch("coordination.worker.orchestrator_cli.GitHubCliPullRequestProvider"),
            patch("coordination.worker.orchestrator_cli.publish_prepared_task", return_value=publish_expected) as publish_task,
            redirect_stdout(output),
        ):
            result = main([
                "--repo", "/unused/repo", "--policy", "/unused/policy.json",
                "publish", task_id,
            ])
        self.assertEqual(result, 0)
        login.assert_called_once()
        publish_task.assert_called_once()
        self.assertEqual(json.loads(output.getvalue()), publish_expected)

        output = StringIO()
        poll_result = {"status": "selected-task-prepared", "pipeline": {"status": "prepared"}}
        with (
            patch("coordination.worker.orchestrator_cli.require_weekly_login") as login,
            patch("coordination.worker.orchestrator_cli.load_local_policy", return_value=policy),
            patch("coordination.worker.orchestrator_cli.GitOperationControl"),
            patch("coordination.worker.orchestrator_cli.GitTransport", return_value=transport),
            patch("coordination.worker.orchestrator_cli.poll_tasks_once", return_value=poll_result) as poll_once,
            redirect_stdout(output),
        ):
            result = main([
                "--repo", "/unused/repo", "--policy", "/unused/policy.json",
                "poll-once", "--prepare-task-id", task_id,
            ])
        self.assertEqual(result, 0)
        login.assert_called_once()
        poll_once.assert_called_once_with(
            transport, policy=policy, task_ref="main", prepare_task_id=task_id
        )
        self.assertEqual(json.loads(output.getvalue()), poll_result)

    def test_plan_remains_available_without_weekly_login(self):
        output = StringIO()
        with (
            patch("coordination.worker.orchestrator_cli.require_weekly_login") as login,
            patch("coordination.worker.orchestrator_cli.load_local_policy", return_value=object()),
            patch("coordination.worker.orchestrator_cli.GitTransport"),
            patch("coordination.worker.orchestrator_cli.plan_pending_tasks", return_value=[]),
            redirect_stdout(output),
        ):
            result = main([
                "--repo", "/unused/repo", "--policy", "/unused/policy.json", "plan",
            ])
        self.assertEqual(result, 0)
        login.assert_not_called()
        self.assertEqual(json.loads(output.getvalue())["tasks"], [])

    def test_read_only_poll_once_does_not_require_weekly_login(self):
        transport = object()
        expected = {"status": "scanned", "execution": "not-performed", "goose": "not-invoked"}
        output = StringIO()
        with (
            patch("coordination.worker.orchestrator_cli.require_weekly_login") as login,
            patch("coordination.worker.orchestrator_cli.load_local_policy", return_value=object()),
            patch("coordination.worker.orchestrator_cli.GitTransport", return_value=transport),
            patch("coordination.worker.orchestrator_cli.poll_tasks_once", return_value=expected),
            redirect_stdout(output),
        ):
            result = main([
                "--repo", "/unused/repo", "--policy", "/unused/policy.json",
                "poll-once",
            ])
        self.assertEqual(result, 0)
        login.assert_not_called()
        self.assertEqual(json.loads(output.getvalue()), expected)

    def test_check_remains_available_without_weekly_login(self):
        task_id = "TAB-20261227-003"
        checked = SimpleNamespace(
            report=SimpleNamespace(status="passed", to_dict=lambda: {"status": "passed"}),
            report_path="/private/report.json", diff=None, secret_findings=[],
        )
        output = StringIO()
        with (
            patch("coordination.worker.orchestrator_cli.require_weekly_login") as login,
            patch("coordination.worker.orchestrator_cli.load_local_policy", return_value=object()),
            patch("coordination.worker.orchestrator_cli.GitTransport"),
            patch("coordination.worker.orchestrator_cli.check_prepared_task", return_value=checked),
            redirect_stdout(output),
        ):
            result = main([
                "--repo", "/unused/repo", "--policy", "/unused/policy.json",
                "check", task_id,
            ])
        self.assertEqual(result, 0)
        login.assert_not_called()
        self.assertEqual(json.loads(output.getvalue())["status"], "passed")

    def test_plan_and_diagnostics_do_not_require_weekly_login(self):
        with (
            patch("coordination.worker.orchestrator_cli.require_weekly_login") as login,
            patch("coordination.worker.orchestrator_cli.inspect_claim_recovery", return_value={"status": "clear"}),
            patch("coordination.worker.orchestrator_cli.GitTransport"),
            redirect_stdout(StringIO()),
        ):
            result = main([
                "--repo", "/unused/repo", "inspect-recovery", "TAB-20261227-001",
            ])
        self.assertEqual(result, 0)
        login.assert_not_called()


class OrchestratorCliGooseGateTests(unittest.TestCase):
    def test_execute_rejects_before_policy_or_repository_access_even_with_flags(self):
        stderr = StringIO()
        with (
            patch("coordination.worker.orchestrator_cli.require_weekly_login") as login,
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
        login.assert_not_called()
        load_policy.assert_not_called()
        transport.assert_not_called()
        self.assertIn("security gate is not passed", stderr.getvalue())


class OrchestratorCliBoundedPollingTests(unittest.TestCase):
    def test_poll_bounded_requires_explicit_scheduler_flag_before_policy_read(self):
        error = StringIO()
        with (
            patch("coordination.worker.orchestrator_cli.load_local_policy") as load_policy,
            redirect_stderr(error),
        ):
            with self.assertRaises(SystemExit) as raised:
                main([
                    "--repo", "/unused/repo",
                    "--policy", "/unused/policy.json",
                    "poll-bounded",
                    "--max-cycles", "2",
                    "--interval-seconds", "1",
                    "--budget-seconds", "30",
                    "--git-timeout-seconds", "5",
                    "--stop-file", "/tmp/TAB-STOP",
                ])
        self.assertEqual(raised.exception.code, 2)
        load_policy.assert_not_called()

    def test_poll_bounded_rejects_invalid_budget_before_policy_read(self):
        error = StringIO()
        with (
            patch("coordination.worker.orchestrator_cli.load_local_policy") as load_policy,
            redirect_stderr(error),
        ):
            result = main([
                "--repo", "/unused/repo",
                "--policy", "/unused/policy.json",
                "poll-bounded",
                "--enable-scheduler",
                "--max-cycles", "2",
                "--interval-seconds", "1",
                "--budget-seconds", "30",
                "--git-timeout-seconds", "5",
                "--max-tasks", "101",
                "--stop-file", "/tmp/TAB-STOP",
            ])
        self.assertEqual(result, 2)
        self.assertIn("max-tasks for poll-bounded", error.getvalue())
        load_policy.assert_not_called()

    def test_poll_bounded_dispatches_only_with_explicit_bounded_controls(self):
        policy_value = object()
        control = object()
        transport = object()
        expected = {
            "status": "bounded-complete",
            "stop_reason": "max-cycles",
            "execution": "not-performed",
            "goose": "not-invoked",
        }
        output = StringIO()
        with (
            patch("coordination.worker.orchestrator_cli.require_weekly_login") as login,
            patch("coordination.worker.orchestrator_cli.load_local_policy", return_value=policy_value),
            patch("coordination.worker.orchestrator_cli.GitOperationControl", return_value=control) as make_control,
            patch("coordination.worker.orchestrator_cli.GitTransport", return_value=transport) as make_transport,
            patch("coordination.worker.orchestrator_cli.poll_tasks_bounded", return_value=expected) as bounded,
            redirect_stdout(output),
        ):
            result = main([
                "--repo", "/unused/repo",
                "--policy", "/unused/policy.json",
                "poll-bounded",
                "--enable-scheduler",
                "--max-cycles", "2",
                "--interval-seconds", "1",
                "--budget-seconds", "30",
                "--git-timeout-seconds", "5",
                "--max-tasks", "20",
                "--stop-file", "/tmp/TAB-STOP",
            ])
        self.assertEqual(result, 0)
        login.assert_not_called()
        make_control.assert_called_once_with(
            budget_seconds=30, max_tasks=20, stop_file=Path("/tmp/TAB-STOP")
        )
        make_transport.assert_called_once_with(
            Path("/unused/repo"), "origin", timeout=5, control=control
        )
        bounded.assert_called_once_with(
            transport, policy=policy_value, task_ref="main",
            enabled=True, max_cycles=2, interval_seconds=1,
        )
        self.assertEqual(json.loads(output.getvalue()), expected)

if __name__ == "__main__":
    unittest.main()
