from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from coordination.worker.git_adapter import GitHubCliPullRequestProvider
from coordination.worker.pr_cluster_grant import GrantPolicy
from coordination.worker.task_pr_audit_cli import main


def _publication():
    return {
        "status": "published",
        "task_id": "TAB-20261229-001",
        "branch": "agent/goose/TAB-20261229-001",
        "base_commit": "a" * 40,
        "commit_sha": "b" * 40,
        "pull_request_url": "https://github.com/FrancescoCognome/termoose/pull/456",
        "publication": "draft-pr-created",
        "execution": "not-performed",
        "goose": "not-invoked",
        "polling": "not-started",
    }


def _pipeline_result(*, base_ref="main"):
    return {
        "status": "preflight-passed",
        "publication_plan": {
            "task_id": "TAB-20261229-001",
            "status": "preflight-passed",
            "base_ref": base_ref,
            "candidate_branch": "agent/goose/TAB-20261229-001",
            "publication": "not-authorized",
            "execution": "not-performed",
            "goose": "not-invoked",
            "commit_created": False,
            "push_performed": False,
            "pull_request_created": False,
            "base_commit": "a" * 40,
        },
    }


def _handoff(status="completed"):
    consumer = SimpleNamespace(
        prepare_result=SimpleNamespace(status="prepared"),
        audit_result=SimpleNamespace(status="findings"),
        receipt={"status": "completed", "provenance": "self-reported"},
    )
    return SimpleNamespace(
        status=status,
        task_id="TAB-20261229-001",
        pull_request_number=456,
        base_sha="a" * 40,
        head_sha="b" * 40,
        consumer_result=consumer,
    )


class TaskPrAuditCliTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        self.policy_path = self.root / "policy.json"
        self.policy_path.write_text("{}", encoding="utf-8")
        self.home = self.root / "home"
        self.home.mkdir(mode=0o700)
        self.argv = [
            "--repo", str(self.repo),
            "--policy", str(self.policy_path),
            "--publish-draft",
            "TAB-20261229-001",
        ]
        self.policy = SimpleNamespace(
            allow_publication=True,
            allow_goose_execution=False,
        )

    def tearDown(self):
        self.temp.cleanup()

    def _tty(self):
        return (
            patch("sys.stdin", SimpleNamespace(isatty=lambda: True)),
            patch("sys.stdout", SimpleNamespace(isatty=lambda: True)),
        )

    def test_runs_pipeline_publish_then_anonymous_v1a_and_emits_sanitized_summary(self):
        output = []
        stdin_patch, stdout_patch = self._tty()
        with (
            patch.dict(os.environ, {"HOME": str(self.home)}),
            stdin_patch,
            stdout_patch,
            patch("coordination.worker.task_pr_audit_cli.load_local_policy", return_value=self.policy),
            patch("coordination.worker.task_pr_audit_cli.GitTransport") as transport,
            patch("coordination.worker.task_pr_audit_cli.run_task_once", return_value=_pipeline_result()) as pipeline,
            patch("coordination.worker.task_pr_audit_cli.publish_prepared_task", return_value=_publication()) as publisher,
            patch("coordination.worker.task_pr_audit_cli.GitHubCliPullRequestProvider") as provider,
            patch("coordination.worker.task_pr_audit_cli.GitHubPrQueueClient") as client,
            patch("coordination.worker.task_pr_audit_cli._load_contract_validator", return_value=object()),
            patch("coordination.worker.task_pr_audit_cli._fixed_grant_policy", return_value=GrantPolicy("test", "c" * 64)),
            patch("coordination.worker.task_pr_audit_cli._fixed_component_digest", return_value="d" * 64) as digest,
            patch("coordination.worker.task_pr_audit_cli.RunGrantLedger"),
            patch("coordination.worker.task_pr_audit_cli.audit_published_task_pr_once", return_value=_handoff()) as adapter,
        ):
            code = main(self.argv, emit=output.append)

        self.assertEqual(code, 0)
        transport.assert_called_once_with(
            self.repo, "origin",
            allowed_remote_url="https://github.com/FrancescoCognome/termoose.git",
        )
        pipeline.assert_called_once()
        publisher.assert_called_once()
        provider.assert_called_once_with(
            self.repo, repository="FrancescoCognome/termoose"
        )
        adapter.assert_called_once()
        self.assertEqual(digest.call_args.args, ("anonymous", "disabled"))
        self.assertIsNone(client.call_args.kwargs.get("token"))
        payload = json.loads(output[0])
        self.assertEqual(payload["status"], "completed")
        self.assertEqual(payload["audit_status"], "findings")
        self.assertEqual(payload["receipt_publication"], "not-performed")
        self.assertEqual(payload["goose"], "not-invoked")
        self.assertEqual(payload["dispatch"], "none")
        self.assertNotIn("publication_report_paths", payload)
        self.assertNotIn("workspace_path", payload)

    def test_requires_tty_before_policy_or_task_claim(self):
        output = []
        with (
            patch.dict(os.environ, {"HOME": str(self.home)}),
            patch("sys.stdin", SimpleNamespace(isatty=lambda: False)),
            patch("sys.stdout", SimpleNamespace(isatty=lambda: True)),
            patch("coordination.worker.task_pr_audit_cli.load_local_policy") as loader,
            patch("coordination.worker.task_pr_audit_cli.run_task_once") as pipeline,
        ):
            code = main(self.argv, emit=output.append)
        self.assertEqual(code, 2)
        loader.assert_not_called()
        pipeline.assert_not_called()
        self.assertEqual(json.loads(output[0])["phase"], "local-preflight")

    def test_local_policy_must_allow_publication_and_keep_goose_disabled(self):
        for policy in (
            SimpleNamespace(allow_publication=False, allow_goose_execution=False),
            SimpleNamespace(allow_publication=True, allow_goose_execution=True),
        ):
            output = []
            stdin_patch, stdout_patch = self._tty()
            with (
                patch.dict(os.environ, {"HOME": str(self.home)}),
                stdin_patch,
                stdout_patch,
                patch("coordination.worker.task_pr_audit_cli.load_local_policy", return_value=policy),
                patch("coordination.worker.task_pr_audit_cli.run_task_once") as pipeline,
            ):
                code = main(self.argv, emit=output.append)
            self.assertEqual(code, 2)
            pipeline.assert_not_called()
            self.assertEqual(json.loads(output[0])["phase"], "policy")

    def test_pipeline_block_prevents_publication_and_audit(self):
        output = []
        stdin_patch, stdout_patch = self._tty()
        with (
            patch.dict(os.environ, {"HOME": str(self.home)}),
            stdin_patch,
            stdout_patch,
            patch("coordination.worker.task_pr_audit_cli.load_local_policy", return_value=self.policy),
            patch("coordination.worker.task_pr_audit_cli.GitTransport"),
            patch("coordination.worker.task_pr_audit_cli.run_task_once", return_value={"status": "checks-failed"}),
            patch("coordination.worker.task_pr_audit_cli.publish_prepared_task") as publisher,
            patch("coordination.worker.task_pr_audit_cli.audit_published_task_pr_once") as adapter,
        ):
            code = main(self.argv, emit=output.append)
        self.assertEqual(code, 1)
        publisher.assert_not_called()
        adapter.assert_not_called()
        payload = json.loads(output[0])
        self.assertEqual(payload["publication"], "not-attempted")
        self.assertEqual(payload["audit"], "not-attempted")

    def test_non_main_publication_plan_blocks_before_draft_push(self):
        output = []
        stdin_patch, stdout_patch = self._tty()
        with (
            patch.dict(os.environ, {"HOME": str(self.home)}),
            stdin_patch,
            stdout_patch,
            patch("coordination.worker.task_pr_audit_cli.load_local_policy", return_value=self.policy),
            patch("coordination.worker.task_pr_audit_cli.GitTransport"),
            patch("coordination.worker.task_pr_audit_cli.run_task_once", return_value=_pipeline_result(base_ref="release")),
            patch("coordination.worker.task_pr_audit_cli.publish_prepared_task") as publisher,
            patch("coordination.worker.task_pr_audit_cli.audit_published_task_pr_once") as adapter,
        ):
            code = main(self.argv, emit=output.append)
        self.assertEqual(code, 2)
        publisher.assert_not_called()
        adapter.assert_not_called()
        self.assertEqual(json.loads(output[0])["phase"], "publication-preflight")

    def test_published_task_identity_must_match_preflight_plan(self):
        for changed in (
            {"task_id": "TAB-20261229-002"},
            {"branch": "agent/goose/TAB-20261229-002"},
            {"base_commit": "c" * 40},
        ):
            output = []
            published = _publication()
            published.update(changed)
            stdin_patch, stdout_patch = self._tty()
            with (
                patch.dict(os.environ, {"HOME": str(self.home)}),
                stdin_patch,
                stdout_patch,
                patch("coordination.worker.task_pr_audit_cli.load_local_policy", return_value=self.policy),
                patch("coordination.worker.task_pr_audit_cli.GitTransport"),
                patch("coordination.worker.task_pr_audit_cli.run_task_once", return_value=_pipeline_result()),
                patch("coordination.worker.task_pr_audit_cli.publish_prepared_task", return_value=published),
                patch("coordination.worker.task_pr_audit_cli.audit_published_task_pr_once") as adapter,
            ):
                code = main(self.argv, emit=output.append)
            self.assertEqual(code, 2)
            adapter.assert_not_called()
            self.assertEqual(json.loads(output[0])["phase"], "publication-reconciliation")

    def test_publication_exception_is_not_retried_or_followed_by_audit(self):
        output = []
        stdin_patch, stdout_patch = self._tty()
        with (
            patch.dict(os.environ, {"HOME": str(self.home)}),
            stdin_patch,
            stdout_patch,
            patch("coordination.worker.task_pr_audit_cli.load_local_policy", return_value=self.policy),
            patch("coordination.worker.task_pr_audit_cli.GitTransport"),
            patch("coordination.worker.task_pr_audit_cli.run_task_once", return_value=_pipeline_result()),
            patch("coordination.worker.task_pr_audit_cli.publish_prepared_task", side_effect=RuntimeError("ambiguous push")),
            patch("coordination.worker.task_pr_audit_cli.audit_published_task_pr_once") as adapter,
        ):
            code = main(self.argv, emit=output.append)
        self.assertEqual(code, 2)
        adapter.assert_not_called()
        self.assertEqual(json.loads(output[0])["retry"], "not-automatic")

    def test_blocked_audit_result_is_returned_as_nonzero_without_receipt_publish(self):
        output = []
        stdin_patch, stdout_patch = self._tty()
        with (
            patch.dict(os.environ, {"HOME": str(self.home)}),
            stdin_patch,
            stdout_patch,
            patch("coordination.worker.task_pr_audit_cli.load_local_policy", return_value=self.policy),
            patch("coordination.worker.task_pr_audit_cli.GitTransport"),
            patch("coordination.worker.task_pr_audit_cli.run_task_once", return_value=_pipeline_result()),
            patch("coordination.worker.task_pr_audit_cli.publish_prepared_task", return_value=_publication()),
            patch("coordination.worker.task_pr_audit_cli.GitHubCliPullRequestProvider"),
            patch("coordination.worker.task_pr_audit_cli.GitHubPrQueueClient"),
            patch("coordination.worker.task_pr_audit_cli._load_contract_validator", return_value=object()),
            patch("coordination.worker.task_pr_audit_cli._fixed_grant_policy", return_value=GrantPolicy("test", "c" * 64)),
            patch("coordination.worker.task_pr_audit_cli._fixed_component_digest", return_value="d" * 64),
            patch("coordination.worker.task_pr_audit_cli.RunGrantLedger"),
            patch("coordination.worker.task_pr_audit_cli.audit_published_task_pr_once", return_value=_handoff("blocked")),
        ):
            code = main(self.argv, emit=output.append)
        self.assertEqual(code, 1)
        payload = json.loads(output[0])
        self.assertEqual(payload["status"], "blocked")
        self.assertEqual(payload["receipt_publication"], "not-performed")

    def test_provider_pins_repository_for_list_create_and_readback(self):
        url = "https://github.com/FrancescoCognome/termoose/pull/456"
        branch = "agent/goose/TAB-20261229-001"
        responses = [
            subprocess.CompletedProcess(["gh"], 0, "[]", ""),
            subprocess.CompletedProcess(["gh"], 0, url + "\\n", ""),
            subprocess.CompletedProcess(["gh"], 0, json.dumps({
                "url": url, "state": "OPEN", "isDraft": True,
                "baseRefName": "main", "headRefName": branch,
            }), ""),
        ]
        with patch("coordination.worker.git_adapter.subprocess.run", side_effect=responses) as run:
            provider = GitHubCliPullRequestProvider(
                self.repo, repository="FrancescoCognome/termoose"
            )
            result = provider.create_draft_verified(branch, "main", "title", "body")
        self.assertEqual(result, url)
        self.assertEqual(run.call_count, 3)
        for call in run.call_args_list:
            self.assertEqual(call.args[0][-2:], ["--repo", "FrancescoCognome/termoose"])


if __name__ == "__main__":
    unittest.main()
