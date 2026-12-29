from __future__ import annotations

import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from coordination.worker.core import StateStore
from coordination.worker.git_adapter import GitAdapterError, GitTransport
from coordination.worker.lifecycle import check_prepared_task, prepare_task
from coordination.worker.policy import LocalPolicy
from coordination.worker.pipeline import run_task_once
from coordination.worker.publisher import PublicationError, publish_prepared_task
from coordination.worker.pr_cluster_grant import GrantPolicy
from coordination.worker.task_pr_audit_cli import main as task_pr_audit_main


TASK_ID = "TAB-20261130-091"


def git(*args, cwd):
    result = subprocess.run(("git", *args), cwd=cwd, check=True, capture_output=True, text=True)
    return result.stdout.strip()


def task_value():
    return {
        "schema_version": "1.0",
        "task_id": TASK_ID,
        "status": "pending",
        "created_at": "2026-11-30T08:00:00+01:00",
        "created_by": "chatgpt",
        "assigned_to": "goose",
        "priority": "normal",
        "title": "Publisher snapshot fixture",
        "objective": "Verify supervised snapshot publication without executing task code.",
        "scope": {"include": ["docs/**"], "exclude": ["docs/private/**"]},
        "acceptance_criteria": ["Only checked documentation paths are published."],
        "constraints": ["Do not execute task code or Goose."],
        "requested_checks": [],
        "publication": "pull_request",
        "runtime_changes": False,
    }


def policy_value(allow_publication=True):
    return {
        "policy_id": "publisher-test-v1",
        "allowed_checks": ["workspace-integrity", "path-scope", "secret-scan"],
        "allowed_include": ["docs/**"],
        "required_checks": ["workspace-integrity", "path-scope", "secret-scan"],
        "denied_paths": ["docs/private/**"],
        "allow_publication": allow_publication,
    }


class FakeProvider:
    def __init__(self):
        self.preflight = []
        self.created = []

    def ensure_no_existing(self, branch):
        self.preflight.append(branch)

    def create_draft_verified(self, branch, base, title, body):
        self.created.append((branch, base, title, body))
        return "https://github.com/example/termoose/pull/1"


class PublisherTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.remote = self.root / "remote.git"
        self.seed = self.root / "seed"
        self.repo = self.root / "worker"
        self.policy_path = self.root / "tab-policy.json"

        git("init", "--bare", "--initial-branch=main", str(self.remote), cwd=self.root)
        self.seed.mkdir()
        git("init", "--initial-branch=main", str(self.seed), cwd=self.root)
        git("config", "user.name", "TAB publisher tests", cwd=self.seed)
        git("config", "user.email", "tab-publisher-tests@localhost", cwd=self.seed)
        (self.seed / "docs").mkdir()
        (self.seed / "docs" / "base.md").write_text("base\n", encoding="utf-8")
        git("add", ".", cwd=self.seed)
        git("commit", "-m", "baseline", cwd=self.seed)
        git("remote", "add", "origin", str(self.remote), cwd=self.seed)
        git("push", "-u", "origin", "main", cwd=self.seed)

        inbox = self.seed / "coordination" / "inbox"
        inbox.mkdir(parents=True)
        (inbox / f"{TASK_ID}.json").write_text(
            json.dumps(task_value(), sort_keys=True) + "\n", encoding="utf-8"
        )
        git("add", ".", cwd=self.seed)
        git("commit", "-m", "add synthetic task", cwd=self.seed)
        git("push", "origin", "main", cwd=self.seed)
        self.base_commit = git("rev-parse", "HEAD", cwd=self.seed)

        git("clone", str(self.remote), str(self.repo), cwd=self.root)
        git("config", "user.name", "TAB publisher worker", cwd=self.repo)
        git("config", "user.email", "tab-publisher-worker@localhost", cwd=self.repo)
        self.policy = LocalPolicy(
            "publisher-test-v1",
            ("workspace-integrity", "path-scope", "secret-scan"),
            ("docs/**",),
            ("workspace-integrity", "path-scope", "secret-scan"),
            ("docs/private/**",),
            allow_publication=True,
        )
        self.write_policy(True)
        self.transport = GitTransport(self.repo)
        prepared = prepare_task(
            self.transport, policy=self.policy, task_id=TASK_ID, task_ref="main"
        )
        self.workspace = Path(prepared.workspace.path)
        (self.workspace / "docs" / "base.md").write_text("reviewed change\n", encoding="utf-8")
        (self.workspace / "docs" / "base.md").chmod(0o600)
        check_prepared_task(
            self.transport, policy=self.policy, task_id=TASK_ID, task_ref="main"
        )

    def tearDown(self):
        self.tmp.cleanup()

    def write_policy(self, allow):
        self.policy_path.write_text(json.dumps(policy_value(allow), sort_keys=True), encoding="utf-8")
        self.policy_path.chmod(0o600)

    def test_publishes_one_snapshot_branch_and_verified_draft(self):
        provider = FakeProvider()
        result = publish_prepared_task(
            self.transport, policy=self.policy, policy_path=self.policy_path,
            task_id=TASK_ID, task_ref="main", pr_provider=provider,
        )
        self.assertEqual(result["status"], "published")
        self.assertEqual(result["publication"], "draft-pr-created")
        self.assertEqual(result["base_ref"], "main")
        self.assertEqual(result["execution"], "not-performed")
        self.assertEqual(result["goose"], "not-invoked")
        self.assertEqual(result["polling"], "not-started")
        self.assertEqual(provider.preflight, [f"agent/goose/{TASK_ID}"])
        self.assertEqual(len(provider.created), 1)
        branch = f"refs/heads/agent/goose/{TASK_ID}"
        remote_sha = git("ls-remote", "--heads", str(self.remote), branch, cwd=self.root).split()[0]
        self.assertEqual(remote_sha, result["commit_sha"])
        parents = git("rev-list", "--parents", "-n", "1", remote_sha, cwd=self.repo).split()
        self.assertEqual(parents, [remote_sha, self.base_commit])
        main_sha = git("ls-remote", "--heads", str(self.remote), "refs/heads/main", cwd=self.root).split()[0]
        self.assertEqual(main_sha, self.base_commit)
        for path in result["publication_report_paths"]:
            self.assertTrue(Path(path).is_file())

    def test_required_base_ref_blocks_before_remote_mutation(self):
        provider = FakeProvider()
        with self.assertRaisesRegex(PublicationError, "differs from the required publication base"):
            publish_prepared_task(
                self.transport, policy=self.policy, policy_path=self.policy_path,
                task_id=TASK_ID, task_ref="main", pr_provider=provider,
                required_base_ref="release",
            )
        self.assertEqual(provider.preflight, [])
        self.assertEqual(provider.created, [])
        branch = f"refs/heads/agent/goose/{TASK_ID}"
        self.assertEqual(git("ls-remote", "--heads", str(self.remote), branch, cwd=self.root), "")

    def test_task_pr_audit_cli_publishes_existing_prepared_workspace(self):
        home = self.root / "home"
        home.mkdir(mode=0o700)
        consumer = SimpleNamespace(
            prepare_result=SimpleNamespace(status="prepared"),
            audit_result=SimpleNamespace(status="findings"),
            receipt={"status": "completed", "provenance": "self-reported"},
        )
        handoff = SimpleNamespace(
            status="completed",
            task_id=TASK_ID,
            pull_request_number=456,
            base_sha=self.base_commit,
            head_sha="b" * 40,
            consumer_result=consumer,
        )
        provider = FakeProvider()

        def create_canonical_draft(branch, base, title, body):
            provider.created.append((branch, base, title, body))
            return "https://github.com/FrancescoCognome/termoose/pull/456"

        provider.create_draft_verified = create_canonical_draft
        output = []
        with (
            patch.dict("os.environ", {"HOME": str(home)}),
            patch("sys.stdin", SimpleNamespace(isatty=lambda: True)),
            patch("sys.stdout", SimpleNamespace(isatty=lambda: True)),
            patch("coordination.worker.task_pr_audit_cli.GitTransport", return_value=self.transport) as transport_factory,
            patch("coordination.worker.task_pr_audit_cli.GitHubCliPullRequestProvider", return_value=provider),
            patch("coordination.worker.task_pr_audit_cli.GitHubPrQueueClient"),
            patch("coordination.worker.task_pr_audit_cli._load_contract_validator", return_value=object()),
            patch("coordination.worker.task_pr_audit_cli._fixed_grant_policy", return_value=GrantPolicy("test", "c" * 64)),
            patch("coordination.worker.task_pr_audit_cli._fixed_component_digest", return_value="d" * 64),
            patch("coordination.worker.task_pr_audit_cli.RunGrantLedger"),
            patch("coordination.worker.task_pr_audit_cli.audit_published_task_pr_once", return_value=handoff) as adapter,
        ):
            code = task_pr_audit_main([
                "--repo", str(self.repo),
                "--policy", str(self.policy_path),
                "--publish-draft",
                TASK_ID,
            ], emit=output.append)

        self.assertEqual(code, 0)
        transport_factory.assert_called_once_with(
            self.repo, "origin",
            allowed_remote_url="https://github.com/FrancescoCognome/termoose.git",
        )
        self.assertEqual(provider.preflight, [f"agent/goose/{TASK_ID}"])
        self.assertEqual(len(provider.created), 1)
        self.assertEqual(provider.created[0][1], "main")
        publication = adapter.call_args.args[0]
        self.assertEqual(publication["task_id"], TASK_ID)
        self.assertEqual(publication["base_ref"], "main")
        self.assertEqual(publication["publication"], "draft-pr-created")
        remote_branch = f"refs/heads/agent/goose/{TASK_ID}"
        remote_sha = git("ls-remote", "--heads", str(self.remote), remote_branch, cwd=self.root).split()[0]
        self.assertEqual(remote_sha, publication["commit_sha"])
        payload = json.loads(output[0])
        self.assertEqual(payload["prepared_task_status"], "revalidated")
        self.assertEqual(payload["goose"], "not-invoked")
        self.assertEqual(payload["receipt_publication"], "not-performed")

    def test_publication_is_disabled_by_default_and_does_not_push(self):
        self.write_policy(False)
        disabled = LocalPolicy(
            "publisher-test-v1",
            ("workspace-integrity", "path-scope", "secret-scan"),
            ("docs/**",),
            ("workspace-integrity", "path-scope", "secret-scan"),
            ("docs/private/**",),
        )
        with self.assertRaises(PublicationError):
            publish_prepared_task(
                self.transport, policy=disabled, policy_path=self.policy_path,
                task_id=TASK_ID, task_ref="main", pr_provider=FakeProvider(),
            )
        branch = f"refs/heads/agent/goose/{TASK_ID}"
        self.assertEqual(git("ls-remote", "--heads", str(self.remote), branch, cwd=self.root), "")

    def test_failed_or_uncertain_goose_execution_blocks_publication(self):
        state_path = self.repo / ".git" / "tab-state" / f"{TASK_ID}.json"
        state = StateStore(state_path).read()
        state["goose_execution_status"] = "failed"
        state["goose_execution_receipt"] = {"exit_code": 1}
        StateStore(state_path).write(state)
        with self.assertRaisesRegex(PublicationError, "failed; manual recovery"):
            publish_prepared_task(
                self.transport, policy=self.policy, policy_path=self.policy_path,
                task_id=TASK_ID, task_ref="main", pr_provider=FakeProvider(),
            )

    def test_local_policy_rejects_non_primary_user_for_goose_execution(self):
        with self.assertRaisesRegex(ValueError, "expected_android_user_id must be 0"):
            LocalPolicy(
                "publisher-test-v1",
                ("workspace-integrity", "path-scope", "secret-scan"),
                ("docs/**",),
                ("workspace-integrity", "path-scope", "secret-scan"),
                ("docs/private/**",),
                allow_publication=True,
                allow_goose_execution=True,
                expected_android_user_id=10,
            )

    def test_existing_remote_branch_is_never_overwritten(self):
        branch = f"agent/goose/{TASK_ID}"
        git("push", str(self.remote), f"{self.base_commit}:refs/heads/{branch}", cwd=self.repo)
        before = git("ls-remote", "--heads", str(self.remote), f"refs/heads/{branch}", cwd=self.root)
        with self.assertRaises(GitAdapterError):
            publish_prepared_task(
                self.transport, policy=self.policy, policy_path=self.policy_path,
                task_id=TASK_ID, task_ref="main", pr_provider=FakeProvider(),
            )
        after = git("ls-remote", "--heads", str(self.remote), f"refs/heads/{branch}", cwd=self.root)
        self.assertEqual(after, before)



class PipelinePublisherIntegrationTests(unittest.TestCase):
    """Exercise the Git-only pipeline through a fake draft-PR provider."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.remote = self.root / "remote.git"
        self.seed = self.root / "seed"
        self.repo = self.root / "worker"
        self.policy_path = self.root / "tab-policy.json"

        git("init", "--bare", "--initial-branch=main", str(self.remote), cwd=self.root)
        self.seed.mkdir()
        git("init", "--initial-branch=main", str(self.seed), cwd=self.root)
        git("config", "user.name", "TAB pipeline tests", cwd=self.seed)
        git("config", "user.email", "tab-pipeline-tests@localhost", cwd=self.seed)
        (self.seed / "docs").mkdir()
        (self.seed / "docs" / "base.md").write_text("base\n", encoding="utf-8")
        git("add", ".", cwd=self.seed)
        git("commit", "-m", "baseline", cwd=self.seed)
        git("remote", "add", "origin", str(self.remote), cwd=self.seed)
        git("push", "-u", "origin", "main", cwd=self.seed)

        inbox = self.seed / "coordination" / "inbox"
        inbox.mkdir(parents=True)
        (inbox / f"{TASK_ID}.json").write_text(
            json.dumps(task_value(), sort_keys=True) + "\n", encoding="utf-8"
        )
        git("add", ".", cwd=self.seed)
        git("commit", "-m", "add synthetic TAB task", cwd=self.seed)
        git("push", "origin", "main", cwd=self.seed)
        self.base_commit = git("rev-parse", "HEAD", cwd=self.seed)

        git("clone", str(self.remote), str(self.repo), cwd=self.root)
        git("config", "user.name", "TAB pipeline worker", cwd=self.repo)
        git("config", "user.email", "tab-pipeline-worker@localhost", cwd=self.repo)
        self.policy = LocalPolicy(
            "publisher-test-v1",
            ("workspace-integrity", "path-scope", "secret-scan"),
            ("docs/**",),
            ("workspace-integrity", "path-scope", "secret-scan"),
            ("docs/private/**",),
            allow_publication=True,
        )
        self.write_policy(True)
        self.transport = GitTransport(self.repo)

    def tearDown(self):
        self.tmp.cleanup()

    def write_policy(self, allow):
        self.policy_path.write_text(
            json.dumps(policy_value(allow), sort_keys=True), encoding="utf-8"
        )
        self.policy_path.chmod(0o600)

    def test_one_shot_pipeline_to_verified_draft_pr_without_goose(self):
        real_prepare = prepare_task

        def prepare_with_synthetic_fixture_change(transport, **kwargs):
            receipt = real_prepare(transport, **kwargs)
            workspace = Path(receipt.workspace.path)
            changed = workspace / "docs" / "audit-result.md"
            changed.write_text(
                "Synthetic fixture change only; no task code or Goose execution.\n",
                encoding="utf-8",
            )
            changed.chmod(0o600)
            return receipt

        provider = FakeProvider()
        with (
            patch(
                "coordination.worker.pipeline.prepare_task",
                side_effect=prepare_with_synthetic_fixture_change,
            ),
            patch("coordination.worker.execution.execute_goose") as goose_execute,
        ):
            pipeline = run_task_once(
                self.transport, policy=self.policy, task_id=TASK_ID, task_ref="main"
            )

            self.assertEqual(pipeline["status"], "preflight-passed")
            self.assertEqual(pipeline["execution"], "not-performed")
            self.assertEqual(pipeline["goose"], "not-invoked")
            self.assertEqual(pipeline["polling"], "not-started")
            self.assertEqual(pipeline["publication"], "not-authorized")
            self.assertEqual(pipeline["publication_plan"]["status"], "preflight-passed")
            self.assertTrue(Path(pipeline["checks"]["report_path"]).is_file())

            published = publish_prepared_task(
                self.transport,
                policy=self.policy,
                policy_path=self.policy_path,
                task_id=TASK_ID,
                task_ref="main",
                pr_provider=provider,
            )
            goose_execute.assert_not_called()

        self.assertEqual(published["status"], "published")
        self.assertEqual(published["execution"], "not-performed")
        self.assertEqual(published["goose"], "not-invoked")
        self.assertEqual(published["polling"], "not-started")
        self.assertEqual(published["publication"], "draft-pr-created")
        self.assertEqual(
            published["pull_request_url"], "https://github.com/example/termoose/pull/1"
        )
        self.assertEqual(provider.preflight, [f"agent/goose/{TASK_ID}"])
        self.assertEqual(len(provider.created), 1)

        remote_branch = f"refs/heads/agent/goose/{TASK_ID}"
        remote_sha = git(
            "ls-remote", "--heads", str(self.remote), remote_branch, cwd=self.root
        ).split()[0]
        self.assertEqual(remote_sha, published["commit_sha"])
        parents = git(
            "rev-list", "--parents", "-n", "1", remote_sha, cwd=self.repo
        ).split()
        self.assertEqual(parents, [remote_sha, self.base_commit])

        main_sha = git(
            "ls-remote", "--heads", str(self.remote), "refs/heads/main", cwd=self.root
        ).split()[0]
        self.assertEqual(main_sha, self.base_commit)

        final_report = json.loads(
            Path(published["publication_report_paths"][-1]).read_text(encoding="utf-8")
        )
        self.assertEqual(final_report["status"], "draft-pr-created")
        self.assertEqual(final_report["execution"], "not-performed")
        self.assertEqual(final_report["goose"], "not-invoked")
        self.assertTrue(Path(published["publication_report_paths"][-1]).is_file())

if __name__ == "__main__":
    unittest.main()
