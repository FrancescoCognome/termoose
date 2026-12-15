from __future__ import annotations

import unittest
from types import SimpleNamespace
from unittest.mock import patch

from coordination.worker.git_adapter import RemoteTask
from coordination.worker.pipeline import PipelineError, run_task_once
from coordination.worker.policy import LocalPolicy
from coordination.worker.workspace import WorkspaceDiff


TASK_ID = "TAB-20261130-001"
TASK_SHA = "a" * 64
TASK_COMMIT = "b" * 40
BASE_COMMIT = "c" * 40


def task():
    return {
        "schema_version": "1.0",
        "task_id": TASK_ID,
        "status": "pending",
        "created_at": "2026-11-30T08:00:00+01:00",
        "created_by": "chatgpt",
        "assigned_to": "goose",
        "priority": "normal",
        "title": "Pipeline fixture",
        "objective": "Exercise the supervised one-shot pipeline.",
        "scope": {"include": ["docs/**"], "exclude": []},
        "acceptance_criteria": ["Only trusted static checks run."],
        "constraints": [],
        "requested_checks": [],
        "publication": "pull_request",
        "runtime_changes": False,
    }


def policy():
    return LocalPolicy(
        "pipeline-test-v1",
        ("workspace-integrity", "path-scope", "secret-scan"),
        ("docs/**",),
        ("workspace-integrity", "path-scope", "secret-scan"),
    )


def prepared_receipt():
    claim = SimpleNamespace(task_sha256=TASK_SHA, task_commit=TASK_COMMIT)
    return SimpleNamespace(
        claim=claim,
        to_dict=lambda: {"claim": {"task_sha256": TASK_SHA, "task_commit": TASK_COMMIT}},
    )


def check_receipt(status="passed", *, task_commit=TASK_COMMIT):
    report = SimpleNamespace(
        status=status,
        task_id=TASK_ID,
        task_sha256=TASK_SHA,
        task_commit=task_commit,
        base_commit=BASE_COMMIT,
        to_dict=lambda: {
            "status": status,
            "task_sha256": TASK_SHA,
            "task_commit": task_commit,
            "base_commit": BASE_COMMIT,
        },
    )
    diff = WorkspaceDiff(
        added=("docs/result.md",),
        modified=(),
        deleted=(),
        changed_file_sha256=(("docs/result.md", "d" * 64),),
    )
    return SimpleNamespace(
        report=report,
        report_path="/private/report.json",
        diff=diff,
        secret_findings=(),
    )


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.transport = SimpleNamespace(
            fetch_tasks=lambda _ref: [
                RemoteTask(
                    task(),
                    TASK_SHA,
                    TASK_COMMIT,
                    f"coordination/inbox/{TASK_ID}.json",
                )
            ]
        )

    def test_blocked_intake_stops_before_claim_or_workspace(self):
        blocked = {
            "task_id": TASK_ID,
            "task_sha256": TASK_SHA,
            "status": "blocked",
            "report_path": "/private/blocked-report.json",
        }
        with (
            patch("coordination.worker.pipeline.plan_pending_tasks", return_value=[blocked]),
            patch("coordination.worker.pipeline.prepare_task") as prepare,
            patch("coordination.worker.pipeline.check_prepared_task") as check,
        ):
            result = run_task_once(
                self.transport, policy=policy(), task_id=TASK_ID
            )

        self.assertEqual(result["status"], "blocked")
        self.assertEqual(result["publication"], "not-authorized")
        self.assertEqual(result["goose"], "not-invoked")
        prepare.assert_not_called()
        check.assert_not_called()

    def test_successful_pipeline_stops_at_non_mutating_publication_preflight(self):
        intake = {
            "task_id": TASK_ID,
            "task_sha256": TASK_SHA,
            "task_commit": TASK_COMMIT,
            "status": "ready-to-claim",
            "report_path": "/private/intake-report.json",
        }
        candidate = SimpleNamespace(
            to_dict=lambda: {
                "status": "preflight-passed",
                "candidate_branch": f"agent/goose/{TASK_ID}",
                "publication": "not-authorized",
            }
        )
        with (
            patch("coordination.worker.pipeline.plan_pending_tasks", return_value=[intake]),
            patch(
                "coordination.worker.pipeline.prepare_task",
                return_value=prepared_receipt(),
            ) as prepare,
            patch(
                "coordination.worker.pipeline.check_prepared_task",
                return_value=check_receipt(),
            ),
            patch("coordination.worker.pipeline.plan_task", return_value=object()),
            patch(
                "coordination.worker.pipeline.build_publication_plan",
                return_value=candidate,
            ) as build,
        ):
            result = run_task_once(
                self.transport, policy=policy(), task_id=TASK_ID
            )

        self.assertEqual(result["status"], "preflight-passed")
        self.assertEqual(result["execution"], "not-performed")
        self.assertEqual(result["goose"], "not-invoked")
        self.assertEqual(result["polling"], "not-started")
        self.assertEqual(result["publication"], "not-authorized")
        self.assertEqual(result["publication_plan"]["status"], "preflight-passed")
        prepare.assert_called_once()
        self.assertEqual(prepare.call_args.kwargs["expected_task_sha256"], TASK_SHA)
        self.assertEqual(prepare.call_args.kwargs["expected_task_commit"], TASK_COMMIT)
        build.assert_called_once()

    def test_failed_static_checks_do_not_build_publication_candidate(self):
        intake = {
            "task_id": TASK_ID,
            "task_sha256": TASK_SHA,
            "task_commit": TASK_COMMIT,
            "status": "ready-to-claim",
        }
        with (
            patch("coordination.worker.pipeline.plan_pending_tasks", return_value=[intake]),
            patch(
                "coordination.worker.pipeline.prepare_task",
                return_value=prepared_receipt(),
            ),
            patch(
                "coordination.worker.pipeline.check_prepared_task",
                return_value=check_receipt("failed"),
            ),
            patch("coordination.worker.pipeline.build_publication_plan") as build,
        ):
            result = run_task_once(
                self.transport, policy=policy(), task_id=TASK_ID
            )

        self.assertEqual(result["status"], "checks-failed")
        self.assertIsNone(result["publication_plan"])
        self.assertEqual(result["publication"], "not-authorized")
        build.assert_not_called()

    def test_inbox_recommit_after_checks_blocks_publication_preflight(self):
        intake = {
            "task_id": TASK_ID,
            "task_sha256": TASK_SHA,
            "task_commit": TASK_COMMIT,
            "status": "ready-to-claim",
        }
        changed_transport = SimpleNamespace(
            fetch_tasks=lambda _ref: [
                RemoteTask(
                    task(),
                    TASK_SHA,
                    "d" * 40,
                    f"coordination/inbox/{TASK_ID}.json",
                )
            ]
        )
        with (
            patch("coordination.worker.pipeline.plan_pending_tasks", return_value=[intake]),
            patch(
                "coordination.worker.pipeline.prepare_task",
                return_value=prepared_receipt(),
            ),
            patch(
                "coordination.worker.pipeline.check_prepared_task",
                return_value=check_receipt(),
            ),
            patch("coordination.worker.pipeline.build_publication_plan") as build,
        ):
            with self.assertRaises(PipelineError):
                run_task_once(
                    changed_transport, policy=policy(), task_id=TASK_ID
                )

        build.assert_not_called()

    def test_poll_snapshot_digest_mismatch_blocks_before_claim(self):
        changed_intake = {
            "task_id": TASK_ID,
            "task_sha256": "f" * 64,
            "task_commit": TASK_COMMIT,
            "status": "ready-to-claim",
        }
        with (
            patch("coordination.worker.pipeline.plan_pending_tasks", return_value=[changed_intake]),
            patch("coordination.worker.pipeline.prepare_task") as prepare,
        ):
            with self.assertRaisesRegex(PipelineError, "changed after one-shot poll"):
                run_task_once(
                    self.transport,
                    policy=policy(),
                    task_id=TASK_ID,
                    expected_task_sha256=TASK_SHA,
                    expected_task_commit=TASK_COMMIT,
                )
        prepare.assert_not_called()


if __name__ == "__main__":
    unittest.main()
