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
        ])
        transport._git_bytes_bounded = Mock(return_value=(
            f"coordination/inbox/{TASK_ONE}.json\0"
            f"coordination/inbox/{TASK_TWO}.json\0"
        ).encode())
        transport._git_bytes = Mock()
        with self.assertRaisesRegex(GitAdapterError, "inbox exceeds"):
            transport._fetch_tasks_unlocked("main")
        transport._git_bytes_bounded.assert_called_once()
        transport._git_bytes.assert_not_called()


    def test_bounded_poll_is_foreground_read_only_and_respects_cycle_limit(self):
        class Control:
            stop_file = Path("/tmp/TAB-STOP")
            max_tasks = 100

            def check(self):
                return 600.0

        transport = SimpleNamespace(control=Control(), fetch_tasks=Mock(return_value=[]))
        clock = [0.0]

        def advance(seconds):
            clock[0] += seconds

        with (
            patch("coordination.worker.polling.time.monotonic", side_effect=lambda: clock[0]),
            patch("coordination.worker.polling.time.sleep", side_effect=advance) as sleep,
            patch("coordination.worker.polling.run_task_once") as execute,
        ):
            result = poll_tasks_bounded(
                transport, policy=policy(), enabled=True,
                max_cycles=2, interval_seconds=1,
            )
        self.assertEqual(result["status"], "bounded-complete")
        self.assertEqual(result["cycle_count"], 2)
        self.assertEqual(result["stop_reason"], "max-cycles")
        self.assertEqual(result["claim"], "not-attempted")
        self.assertEqual(result["execution"], "not-performed")
        self.assertEqual(result["goose"], "not-invoked")
        self.assertEqual(result["scheduler"], "bounded-opt-in")
        self.assertEqual(transport.fetch_tasks.call_count, 2)
        sleep.assert_called_once_with(1)
        execute.assert_not_called()

    def test_bounded_poll_notices_stop_file_created_during_wait(self):
        class Control:
            stop_file = Path("/tmp/TAB-STOP")
            max_tasks = 100

            def __init__(self):
                self.stop_requested = False

            def check(self):
                if self.stop_requested:
                    raise GitAdapterError("one-shot operation stopped by stop file")
                return 600.0

        clock = [0.0]
        control = Control()

        def create_stop_file(seconds):
            clock[0] += seconds
            control.stop_requested = True

        transport = SimpleNamespace(control=control, fetch_tasks=Mock(return_value=[]))
        with (
            patch("coordination.worker.polling.time.monotonic", side_effect=lambda: clock[0]),
            patch("coordination.worker.polling.time.sleep", side_effect=create_stop_file) as sleep,
        ):
            result = poll_tasks_bounded(
                transport, policy=policy(), enabled=True,
                max_cycles=3, interval_seconds=10,
            )

        self.assertEqual(result["status"], "stopped")
        self.assertEqual(result["cycle_count"], 1)
        self.assertEqual(result["stop_reason"], "stop-file")
        self.assertEqual(transport.fetch_tasks.call_count, 1)
        sleep.assert_called_once_with(1.0)

    def test_bounded_poll_notices_budget_expiry_during_wait(self):
        class Control:
            stop_file = Path("/tmp/TAB-STOP")
            max_tasks = 100

            def __init__(self):
                self.calls = 0

            def check(self):
                self.calls += 1
                if self.calls >= 4:
                    raise GitAdapterError("one-shot operation budget exhausted")
                return 0.5 if self.calls == 3 else 600.0

        clock = [0.0]

        def advance(seconds):
            clock[0] += seconds

        control = Control()
        transport = SimpleNamespace(control=control, fetch_tasks=Mock(return_value=[]))
        with (
            patch("coordination.worker.polling.time.monotonic", side_effect=lambda: clock[0]),
            patch("coordination.worker.polling.time.sleep", side_effect=advance) as sleep,
        ):
            result = poll_tasks_bounded(
                transport, policy=policy(), enabled=True,
                max_cycles=3, interval_seconds=10,
            )

        self.assertEqual(result["status"], "stopped")
        self.assertEqual(result["cycle_count"], 1)
        self.assertEqual(result["stop_reason"], "budget-exhausted")
        self.assertEqual(transport.fetch_tasks.call_count, 1)
        sleep.assert_called_once_with(0.5)

    def test_bounded_poll_honors_stop_file_before_first_fetch(self):
        class Control:
            stop_file = Path("/tmp/TAB-STOP")
            max_tasks = 100

            def check(self):
                raise GitAdapterError("one-shot operation stopped by stop file")

        transport = SimpleNamespace(control=Control(), fetch_tasks=Mock(return_value=[]))
        result = poll_tasks_bounded(
            transport, policy=policy(), enabled=True,
            max_cycles=3, interval_seconds=1,
        )
        self.assertEqual(result["status"], "stopped")
        self.assertEqual(result["cycle_count"], 0)
        self.assertEqual(result["stop_reason"], "stop-file")
        transport.fetch_tasks.assert_not_called()

    def test_bounded_poll_rejects_more_than_ten_cycles(self):
        class Control:
            stop_file = Path("/tmp/TAB-STOP")
            max_tasks = 100

            def check(self):
                return 600.0

        transport = SimpleNamespace(control=Control(), fetch_tasks=Mock(return_value=[]))
        with self.assertRaisesRegex(PollingError, "1..10"):
            poll_tasks_bounded(
                transport, policy=policy(), enabled=True,
                max_cycles=11, interval_seconds=1,
            )

if __name__ == "__main__":
    unittest.main()
