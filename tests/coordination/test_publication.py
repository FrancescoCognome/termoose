from __future__ import annotations

from dataclasses import replace
from pathlib import Path
import subprocess
import tempfile
import unittest

from coordination.worker.orchestrator import plan_task
from coordination.worker.policy import LocalPolicy
from coordination.worker.publication import PublicationGateError, build_publication_plan
from coordination.worker.static_checks import run_static_checks
from coordination.worker.workspace import create_workspace


def run(*args, cwd):
    return subprocess.run(args, cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


class PublicationPreflightTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        run("git", "init", "--initial-branch=main", str(self.repo), cwd=self.root)
        run("git", "config", "user.name", "TAB publication tests", cwd=self.repo)
        run("git", "config", "user.email", "tab-publication-tests@localhost", cwd=self.repo)
        (self.repo / "docs").mkdir()
        (self.repo / "docs" / "base.md").write_text("trusted base\n", encoding="utf-8")
        run("git", "add", ".", cwd=self.repo)
        run("git", "commit", "-m", "publication baseline", cwd=self.repo)
        self.base = run("git", "rev-parse", "HEAD", cwd=self.repo)
        self.task = {
            "schema_version": "1.0",
            "task_id": "TAB-20261129-001",
            "status": "pending",
            "created_at": "2026-11-29T08:00:00+01:00",
            "created_by": "chatgpt",
            "assigned_to": "goose",
            "priority": "normal",
            "title": "Publication preflight fixture",
            "objective": "Verify a non-mutating publication gate.",
            "scope": {"include": ["docs/**"], "exclude": ["docs/private/**"]},
            "acceptance_criteria": ["Only approved changes pass."],
            "constraints": [],
            "requested_checks": ["python-syntax", "json-syntax"],
            "publication": "pull_request",
            "runtime_changes": False,
        }
        self.policy = LocalPolicy(
            "publication-test-v1",
            ("workspace-integrity", "path-scope", "secret-scan", "python-syntax", "json-syntax"),
            ("docs/**",),
            ("workspace-integrity", "path-scope", "secret-scan"),
            ("docs/private/**",),
        )
        self.plan = plan_task(self.task, task_sha256="a" * 64, policy=self.policy)
        self.workspace = create_workspace(
            self.repo, task_id=self.task["task_id"],
            source_commit=self.base, expected_base=self.base,
        )
        self.root_path = Path(self.workspace.path)

    def tearDown(self):
        self.tmp.cleanup()

    def checked(self):
        return run_static_checks(
            self.repo, self.workspace, plan=self.plan, policy=self.policy,
            task=self.task, task_commit=self.base,
        )

    def test_builds_candidate_without_authorizing_mutation(self):
        changed = self.root_path / "docs" / "base.md"
        changed.write_text("reviewed change\n", encoding="utf-8")
        changed.chmod(0o600)
        checks = self.checked()
        result = build_publication_plan(
            task=self.task, plan=self.plan, policy=self.policy,
            checks=checks, expected_base_commit=self.base,
        )
        self.assertEqual(result.status, "preflight-passed")
        self.assertEqual(result.base_ref, self.plan.base_ref)
        self.assertEqual(result.to_dict()["base_ref"], self.plan.base_ref)
        self.assertEqual(result.candidate_branch, "agent/goose/TAB-20261129-001")
        self.assertEqual(result.changed_paths, ("docs/base.md",))
        self.assertFalse(result.commit_created)
        self.assertFalse(result.push_performed)
        self.assertFalse(result.pull_request_created)
        self.assertEqual(result.publication, "not-authorized")
        self.assertEqual(result.execution, "not-performed")
        self.assertEqual(result.goose, "not-invoked")

    def test_rejects_empty_diff(self):
        with self.assertRaises(PublicationGateError):
            build_publication_plan(
                task=self.task, plan=self.plan, policy=self.policy,
                checks=self.checked(), expected_base_commit=self.base,
            )

    def test_rejects_secret_finding(self):
        changed = self.root_path / "docs" / "base.md"
        changed.write_text('TOKEN = "ghp_' + "A" * 36 + '"\n', encoding="utf-8")
        changed.chmod(0o600)
        checks = self.checked()
        self.assertEqual(checks.report.status, "failed")
        with self.assertRaises(PublicationGateError):
            build_publication_plan(
                task=self.task, plan=self.plan, policy=self.policy,
                checks=checks, expected_base_commit=self.base,
            )

    def test_rejects_wrong_base_commit(self):
        changed = self.root_path / "docs" / "base.md"
        changed.write_text("reviewed change\n", encoding="utf-8")
        changed.chmod(0o600)
        with self.assertRaises(PublicationGateError):
            build_publication_plan(
                task=self.task, plan=self.plan, policy=self.policy,
                checks=self.checked(), expected_base_commit="f" * 40,
            )

    def test_rejects_out_of_scope_diff(self):
        changed = self.root_path / "README.md"
        changed.write_text("outside scope\n", encoding="utf-8")
        changed.chmod(0o600)
        checks = self.checked()
        with self.assertRaises(PublicationGateError):
            build_publication_plan(
                task=self.task, plan=self.plan, policy=self.policy,
                checks=checks, expected_base_commit=self.base,
            )


if __name__ == "__main__":
    unittest.main()
