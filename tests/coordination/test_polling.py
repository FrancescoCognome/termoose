from __future__ import annotations

from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from coordination.worker.git_adapter import GitAdapterError, GitOperationControl, RemoteTask, GitTransport
from coordination.worker.polling import PollingError, poll_tasks_bounded, poll_tasks_once
from coordination.worker.policy import LocalPolicy


TASK_ONE = "TAB-20261202-001"
TASK_TWO = "TAB-20261202-002"
TASK_SHA = "a" * 64
TASK_COMMIT = "b" * 40


def task(task_id=TASK_ONE, *, include=("docs/**",)):
    return {
        "schema_version": "1.0",
        "task_id": task_id,
        "status": "pending",
        "created_at": "2026-12-02T03:00:00+01:00",
        "created_by": "chatgpt",
        "assigned_to": "goose",
        "priority": "normal",
        "title": "One-shot poll fixture",
        "objective": "Validate one-shot polling without executing task code.",
        "scope": {"include": list(include), "exclude": []},
        "acceptance_criteria": ["Only local trusted checks may run."],
        "constraints": [],
        "requested_checks": [],
        "publication": "pull_request",
        "runtime_changes": False,
    }


def policy():
    return LocalPolicy(
        "poll-test-v1",
        ("workspace-integrity", "path-scope", "secret-scan"),
        ("docs/**",),
        ("workspace-integrity", "path-scope", "secret-scan"),
    )


def remote_task(task_id, *, include=("docs/**",), sha=TASK_SHA, commit=TASK_COMMIT):
    value = task(task_id, include=include)
    return RemoteTask(
        value,
        sha,
        commit,
        f"coordination/inbox/{task_id}.json",
    )


class PollingTests(unittest.TestCase):
    def test_plain_poll_is_read_only_and_returns_deterministic_candidates(self):
        transport = SimpleNamespace(
            fetch_tasks=lambda ref: [
                remote_task(TASK_TWO, sha="c" * 64, commit="d" * 40),
                remote_task(TASK_ONE),
            ]
        )
        with patch("coordination.worker.polling.run_task_once") as run:
            result = poll_tasks_once(transport, policy=policy())

        self.assertEqual(result["status"], "scanned")
        self.assertEqual(result["polling"], "one-shot-complete")
        self.assertEqual(result["scheduler"], "disabled")
        self.assertEqual(result["claim"], "not-attempted")
        self.assertEqual(
            [item["task_id"] for item in result["tasks"]],
            [TASK_ONE, TASK_TWO],
        )
        self.assertEqual(result["ready_count"], 2)
        self.assertNotIn("title", result["tasks"][0])
        run.assert_not_called()

    def test_explicit_prepare_binds_original_poll_digest_and_commit(self):
        transport = SimpleNamespace(fetch_tasks=lambda ref: [remote_task(TASK_ONE)])
        policy_value = policy()
        expected = {
            "status": "preflight-passed",
            "prepared": {"claim": {"task_id": TASK_ONE}},
            "publication": "not-authorized",
            "execution": "not-performed",
            "goose": "not-invoked",
        }
        with patch(
            "coordination.worker.polling.run_task_once", return_value=expected
        ) as run:
            result = poll_tasks_once(
                transport,
                policy=policy_value,
                task_ref="main",
                prepare_task_id=TASK_ONE,
            )

        self.assertEqual(result["status"], "processed")
        self.assertEqual(result["claim"], "created")
        run.assert_called_once_with(
            transport,
            policy=policy_value,
            task_id=TASK_ONE,
            task_ref="main",
            expected_task_sha256=TASK_SHA,
            expected_task_commit=TASK_COMMIT,
        )

    def test_disjoint_task_scope_is_never_claimed(self):
        transport = SimpleNamespace(
            fetch_tasks=lambda ref: [remote_task(TASK_ONE, include=("src/**",))]
        )
        with patch("coordination.worker.polling.run_task_once") as run:
            result = poll_tasks_once(
                transport,
                policy=policy(),
                prepare_task_id=TASK_ONE,
            )
        self.assertEqual(result["status"], "selected-task-blocked")
        self.assertEqual(result["claim"], "not-attempted")
        run.assert_not_called()

    def test_unknown_selected_task_fails_closed(self):
        transport = SimpleNamespace(fetch_tasks=lambda ref: [remote_task(TASK_ONE)])
        with patch("coordination.worker.polling.run_task_once") as run:
            with self.assertRaises(PollingError):
                poll_tasks_once(
                    transport,
                    policy=policy(),
                    prepare_task_id=TASK_TWO,
                )
        run.assert_not_called()

    def test_stop_file_stops_before_git_operation(self):
        with tempfile.TemporaryDirectory() as directory:
            stop = Path(directory) / "STOP"
            stop.touch()
            control = GitOperationControl(
                budget_seconds=30,
                max_tasks=10,
                stop_file=stop,
            )
            with self.assertRaisesRegex(GitAdapterError, "stopped by stop file"):
                control.check()

    def test_expired_budget_fails_closed(self):
        with patch(
            "coordination.worker.git_adapter.time.monotonic",
            side_effect=[100.0, 102.0],
        ):
            control = GitOperationControl(budget_seconds=1, max_tasks=10)
            with self.assertRaisesRegex(GitAdapterError, "budget exhausted"):
                control.check()

    def test_inbox_limit_is_checked_before_blob_reads(self):
        control = GitOperationControl(budget_seconds=30, max_tasks=1)
        transport = object.__new__(GitTransport)
        transport.control = control
        transport.remote = "origin"
        transport._git = Mock(side_effect=[
            SimpleNamespace(stdout=""),
            SimpleNamespace(stdout="e" * 40),
            SimpleNamespace(stdout=(
                f"coordination/inbox/{TASK_ONE}.json\n"
                f"coordination/inbox/{TASK_TWO}.json\n"
            )),
        ])
        transport._git_bytes = Mock()
        with self.assertRaisesRegex(GitAdapterError, "inbox exceeds"):
            transport._fetch_tasks_unlocked("main")
        transport._git_bytes.assert_not_called()


    def test_bounded_scheduler_requires_explicit_opt_in_and_external_stop_file(self):
        transport = SimpleNamespace(control=None)
        with self.assertRaisesRegex(PollingError, "explicit enable flag"):
            poll_tasks_bounded(
                transport, policy=policy(), enabled=False,
                max_cycles=2, interval_seconds=1,
            )
        with self.assertRaisesRegex(PollingError, "external stop file"):
            poll_tasks_bounded(
                transport, policy=policy(), enabled=True,
                max_cycles=2, interval_seconds=1,
            )

    def test_bounded_scheduler_runs_finite_read_only_cycles(self):
        with tempfile.TemporaryDirectory() as directory:
            control = GitOperationControl(
                budget_seconds=30,
                max_tasks=10,
                stop_file=Path(directory) / "STOP",
            )
            transport = SimpleNamespace(control=control)
            scanned = {
                "status": "scanned",
                "task_count": 2,
                "ready_count": 1,
                "blocked_count": 1,
            }
            with (
                patch("coordination.worker.polling.poll_tasks_once", side_effect=[scanned, scanned]) as poll,
                patch("coordination.worker.polling.time.sleep") as sleep,
                patch("coordination.worker.polling.run_task_once") as run,
            ):
                result = poll_tasks_bounded(
                    transport, policy=policy(), enabled=True,
                    max_cycles=2, interval_seconds=1,
                )

        self.assertEqual(result["status"], "bounded-complete")
        self.assertEqual(result["cycle_count"], 2)
        self.assertEqual(result["stop_reason"], "max-cycles")
        self.assertEqual(result["scheduler"], "bounded-opt-in")
        self.assertEqual(result["claim"], "not-attempted")
        self.assertEqual(result["execution"], "not-performed")
        self.assertEqual(result["goose"], "not-invoked")
        self.assertEqual([item["task_count"] for item in result["cycles"]], [2, 2])
        self.assertEqual(poll.call_count, 2)
        self.assertTrue(all("prepare_task_id" not in call.kwargs for call in poll.call_args_list))
        sleep.assert_called_once_with(1)
        run.assert_not_called()

    def test_bounded_scheduler_honors_stop_file_before_first_cycle(self):
        with tempfile.TemporaryDirectory() as directory:
            stop = Path(directory) / "STOP"
            stop.touch()
            control = GitOperationControl(
                budget_seconds=30, max_tasks=10, stop_file=stop,
            )
            transport = SimpleNamespace(control=control)
            with patch("coordination.worker.polling.poll_tasks_once") as poll:
                result = poll_tasks_bounded(
                    transport, policy=policy(), enabled=True,
                    max_cycles=3, interval_seconds=1,
                )
        self.assertEqual(result["status"], "stopped")
        self.assertEqual(result["stop_reason"], "stop-file")
        self.assertEqual(result["cycle_count"], 0)
        poll.assert_not_called()

    def test_bounded_scheduler_honors_stop_file_between_cycles(self):
        with tempfile.TemporaryDirectory() as directory:
            stop = Path(directory) / "STOP"
            control = GitOperationControl(
                budget_seconds=30, max_tasks=10, stop_file=stop,
            )
            transport = SimpleNamespace(control=control)
            scanned = {"status": "scanned", "task_count": 0, "ready_count": 0, "blocked_count": 0}

            def request_stop(_seconds):
                stop.touch()

            with (
                patch("coordination.worker.polling.poll_tasks_once", return_value=scanned) as poll,
                patch("coordination.worker.polling.time.sleep", side_effect=request_stop),
            ):
                result = poll_tasks_bounded(
                    transport, policy=policy(), enabled=True,
                    max_cycles=3, interval_seconds=1,
                )
        self.assertEqual(result["status"], "stopped")
        self.assertEqual(result["stop_reason"], "stop-file")
        self.assertEqual(result["cycle_count"], 1)
        poll.assert_called_once()

    def test_bounded_scheduler_stops_when_budget_cannot_cover_next_interval(self):
        control = SimpleNamespace(
            stop_file=Path("/tmp/TAB-STOP"),
            max_tasks=10,
            check=Mock(side_effect=[10.0, 0.5]),
        )
        transport = SimpleNamespace(control=control)
        scanned = {"status": "scanned", "task_count": 0, "ready_count": 0, "blocked_count": 0}
        with (
            patch("coordination.worker.polling.poll_tasks_once", return_value=scanned) as poll,
            patch("coordination.worker.polling.time.sleep") as sleep,
        ):
            result = poll_tasks_bounded(
                transport, policy=policy(), enabled=True,
                max_cycles=3, interval_seconds=1,
            )
        self.assertEqual(result["status"], "stopped")
        self.assertEqual(result["stop_reason"], "budget-insufficient-for-next-cycle")
        self.assertEqual(result["cycle_count"], 1)
        poll.assert_called_once()
        sleep.assert_not_called()

    def test_bounded_scheduler_rejects_task_budget_above_hard_limit(self):
        control = SimpleNamespace(
            stop_file=Path("/tmp/TAB-STOP"),
            max_tasks=101,
            check=lambda: 10.0,
        )
        with self.assertRaisesRegex(PollingError, "max_tasks"):
            poll_tasks_bounded(
                SimpleNamespace(control=control), policy=policy(), enabled=True,
                max_cycles=2, interval_seconds=1,
            )

    def test_bounded_scheduler_rejects_unbounded_parameters(self):
        transport = SimpleNamespace(
            control=SimpleNamespace(stop_file=Path("/tmp/TAB-STOP"), check=lambda: 10.0)
        )
        with self.assertRaisesRegex(PollingError, "max_cycles"):
            poll_tasks_bounded(
                transport, policy=policy(), enabled=True,
                max_cycles=11, interval_seconds=1,
            )
        with self.assertRaisesRegex(PollingError, "interval_seconds"):
            poll_tasks_bounded(
                transport, policy=policy(), enabled=True,
                max_cycles=2, interval_seconds=0,
            )


if __name__ == "__main__":
    unittest.main()
