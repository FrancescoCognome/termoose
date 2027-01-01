from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
import subprocess
import tempfile
import unittest

from coordination.worker.orchestrator import plan_task
from coordination.worker.policy import LocalPolicy
from coordination.worker.static_checks import (
    StaticCheckError, run_static_checks, scan_secret_payloads, triage_high_entropy_payloads,
)
from coordination.worker.workspace import create_workspace


def run(*args, cwd):
    return subprocess.run(args, cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def make_task(requested=None):
    return {
        "schema_version": "1.0",
        "task_id": "TAB-20261129-001",
        "status": "pending",
        "created_at": "2026-11-29T08:00:00+01:00",
        "created_by": "chatgpt",
        "assigned_to": "goose",
        "priority": "normal",
        "title": "Static check fixture",
        "objective": "Verify bounded trusted static checks.",
        "scope": {"include": ["src/**"], "exclude": ["src/private/**"]},
        "acceptance_criteria": ["Only static checks run."],
        "constraints": [],
        "requested_checks": requested if requested is not None else ["python-syntax", "json-syntax"],
        "publication": "pull_request",
        "runtime_changes": False,
    }


def make_policy(extra=()):
    checks = ("workspace-integrity", "path-scope", "secret-scan", "python-syntax", "json-syntax", *extra)
    return LocalPolicy(
        "static-test-v1", checks, ("src/**",),
        ("workspace-integrity", "path-scope", "secret-scan"),
        ("src/private/**",),
    )


class StaticCheckTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.repo = self.root / "repo"
        self.repo.mkdir()
        run("git", "init", "--initial-branch=main", str(self.repo), cwd=self.root)
        run("git", "config", "user.name", "TAB static tests", cwd=self.repo)
        run("git", "config", "user.email", "tab-static-tests@localhost", cwd=self.repo)
        (self.repo / "src").mkdir()
        (self.repo / "src" / "main.py").write_text("VALUE = 1\n", encoding="utf-8")
        (self.repo / "src" / "config.json").write_text('{"value": 1}\n', encoding="utf-8")
        (self.repo / "README.md").write_text("fixture\n", encoding="utf-8")
        run("git", "add", ".", cwd=self.repo)
        run("git", "commit", "-m", "static baseline", cwd=self.repo)
        self.base = run("git", "rev-parse", "HEAD", cwd=self.repo)
        self.task = make_task()
        self.policy = make_policy()
        self.plan = plan_task(self.task, task_sha256="a" * 64, policy=self.policy)
        self.workspace = create_workspace(
            self.repo, task_id=self.task["task_id"],
            source_commit=self.base, expected_base=self.base,
        )
        self.root_path = Path(self.workspace.path)

    def tearDown(self):
        self.tmp.cleanup()

    def test_clean_workspace_passes_scope_and_empty_secret_scan(self):
        result = run_static_checks(
            self.repo, self.workspace, plan=self.plan, policy=self.policy,
            task=self.task, task_commit=self.base,
        )
        statuses = {item.check_id: item.status for item in result.report.approved_checks}
        self.assertEqual(result.report.status, "passed")
        self.assertEqual(statuses["workspace-integrity"], "passed")
        self.assertEqual(statuses["path-scope"], "passed")
        self.assertEqual(statuses["secret-scan"], "passed")
        self.assertEqual(result.diff.changed_paths, ())
        self.assertEqual(result.secret_findings, ())

    def test_runs_only_static_parsers_and_persists_report(self):
        sentinel = self.root_path / "sentinel.txt"
        (self.root_path / "src" / "main.py").write_text(
            f"from pathlib import Path\nPath({str(sentinel)!r}).write_text('executed')\n",
            encoding="utf-8",
        )
        (self.root_path / "src" / "config.json").write_text('{"value": 2}\n', encoding="utf-8")
        result = run_static_checks(
            self.repo, self.workspace, plan=self.plan, policy=self.policy,
            task=self.task, task_commit=self.base, persist_report=True,
        )
        self.assertEqual(result.report.status, "passed")
        self.assertEqual([x.status for x in result.report.approved_checks],
                         ["passed", "passed", "passed", "passed", "passed"])
        self.assertFalse(sentinel.exists(), "static syntax validation must never execute source")
        self.assertTrue(Path(result.report_path).is_file())
        saved = json.loads(Path(result.report_path).read_text(encoding="utf-8"))
        self.assertEqual(saved["phase"], "checks")
        self.assertEqual(saved["execution"], "not-performed")
        self.assertEqual(saved["goose"], "not-invoked")

    def test_invalid_python_and_duplicate_json_fail(self):
        (self.root_path / "src" / "main.py").write_text("def broken(:\n", encoding="utf-8")
        (self.root_path / "src" / "config.json").write_text('{"x": 1, "x": 2}\n', encoding="utf-8")
        result = run_static_checks(
            self.repo, self.workspace, plan=self.plan, policy=self.policy,
            task=self.task, task_commit=self.base,
        )
        statuses = {item.check_id: item.status for item in result.report.approved_checks}
        self.assertEqual(result.report.status, "failed")
        self.assertEqual(statuses["workspace-integrity"], "passed")
        self.assertEqual(statuses["path-scope"], "passed")
        self.assertEqual(statuses["python-syntax"], "failed")
        self.assertEqual(statuses["json-syntax"], "failed")

    def test_out_of_scope_change_blocks_syntax_checks(self):
        (self.root_path / "README.md").write_text("outside scope\n", encoding="utf-8")
        result = run_static_checks(
            self.repo, self.workspace, plan=self.plan, policy=self.policy,
            task=self.task, task_commit=self.base,
        )
        statuses = {item.check_id: item.status for item in result.report.approved_checks}
        self.assertEqual(result.report.status, "failed")
        self.assertEqual(statuses["path-scope"], "failed")
        self.assertEqual(statuses["secret-scan"], "skipped")
        self.assertEqual(statuses["python-syntax"], "skipped")
        self.assertEqual(statuses["json-syntax"], "skipped")

    def test_unimplemented_check_is_blocked_not_executed(self):
        policy = make_policy(extra=("repository-validation",))
        task = make_task(requested=["repository-validation"])
        plan = plan_task(task, task_sha256="b" * 64, policy=policy)
        result = run_static_checks(
            self.repo, self.workspace, plan=plan, policy=policy,
            task=task, task_commit=self.base,
        )
        statuses = {item.check_id: item.status for item in result.report.approved_checks}
        self.assertEqual(result.report.status, "blocked")
        self.assertEqual(statuses["repository-validation"], "blocked")

    def test_receipt_commit_identity_must_match_manifest(self):
        forged = replace(self.workspace, source_commit="d" * 40)
        result = run_static_checks(
            self.repo, forged, plan=self.plan, policy=self.policy,
            task=self.task, task_commit=self.base,
        )
        statuses = {item.check_id: item.status for item in result.report.approved_checks}
        self.assertEqual(result.report.status, "failed")
        self.assertEqual(statuses["workspace-integrity"], "failed")
        self.assertEqual(statuses["path-scope"], "skipped")

    def test_secret_scan_redacts_detected_values(self):
        token = "ghp_" + "A" * 36
        pem_header = "-" * 5 + "BEGIN PRIVATE KEY" + "-" * 5
        pem_footer = "-" * 5 + "END PRIVATE KEY" + "-" * 5
        (self.root_path / "src" / "main.py").write_text(
            f'TOKEN = "{token}"\n',
            encoding="utf-8",
        )
        pem_file = self.root_path / "src" / "key.txt"
        pem_file.write_text(
            pem_header + "\n" + "A" * 40 + "\n" + pem_footer + "\n",
            encoding="ascii",
        )
        pem_file.chmod(0o600)
        result = run_static_checks(
            self.repo, self.workspace, plan=self.plan, policy=self.policy,
            task=self.task, task_commit=self.base,
        )
        findings = {(item.path, item.rule_id) for item in result.secret_findings}
        self.assertIn(("src/main.py", "github-token"), findings)
        self.assertIn(("src/key.txt", "private-key"), findings)
        self.assertEqual(result.report.status, "failed")
        serialized = json.dumps(result.report.to_dict())
        self.assertNotIn(token, serialized)
        self.assertNotIn(pem_header, serialized)

    def test_secret_scan_ignores_placeholder_credentials(self):
        (self.root_path / "src" / "main.py").write_text(
            'API_KEY = "YOUR_API_KEY_EXAMPLE"\n',
            encoding="utf-8",
        )
        result = run_static_checks(
            self.repo, self.workspace, plan=self.plan, policy=self.policy,
            task=self.task, task_commit=self.base,
        )
        self.assertEqual(result.report.status, "passed")
        self.assertEqual(result.secret_findings, ())

    def test_consumer_secret_scanner_keeps_entropy_heuristics_enabled_by_default(self):
        candidate = ("aB3dE5fG7hJ9kL2m" "N4pQ6rS8tU0vW1xY" "3zA5bC7dE9fG")
        payloads = [("src/random.txt", candidate.encode("ascii"))]
        self.assertIn("high-entropy-token", {item.rule_id for item in scan_secret_payloads(payloads)})
        self.assertEqual(scan_secret_payloads(payloads, include_entropy=False), ())

    def test_secret_triage_reports_only_redacted_context_metadata(self):
        credential = ''.join(("aB3dE5fG7hJ9kL2m", "N4pQ6rS8tU0vW1xY", "3zA5bC7dE9fG"))
        documentation = ''.join(("Z8yX6wV4uT2sR0qP", "9nM7kJ5hG3fD1cB8", "aE6iL4oQ2pW"))
        payloads = [
            ("config.py", f'API_TOKEN = "{credential}"\n'.encode("ascii")),
            ("docs.txt", f'sample_digest = "{documentation}"\n'.encode("ascii")),
        ]
        candidates = triage_high_entropy_payloads(payloads)
        self.assertEqual(len(candidates), 2)
        self.assertEqual(candidates[0].classification, "credential-context")
        self.assertTrue(candidates[0].credential_context)
        self.assertEqual(candidates[1].classification, "documentation-or-fixture-context")
        self.assertTrue(candidates[1].documentation_context)
        serialized = repr(candidates)
        self.assertNotIn(credential, serialized)
        self.assertNotIn(documentation, serialized)
        self.assertEqual(candidates[0].length, len(credential))
        self.assertGreaterEqual(candidates[0].entropy_bits, 4.3)

    def test_policy_must_require_mandatory_workspace_checks(self):
        policy = LocalPolicy(
            "bad-policy-v1", ("python-syntax",), ("src/**",), ("python-syntax",)
        )
        task = make_task(requested=["python-syntax"])
        plan = plan_task(task, task_sha256="c" * 64, policy=policy)
        with self.assertRaises(StaticCheckError):
            run_static_checks(
                self.repo, self.workspace, plan=plan, policy=policy,
                task=task, task_commit=self.base,
            )


if __name__ == "__main__":
    unittest.main()
