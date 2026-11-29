from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
import unittest

from coordination.worker.orchestrator import ExecutionPlan
from coordination.worker.report import (
    CheckResult,
    ReportError,
    report_from_plan,
    write_report,
)


class AuditReportTests(unittest.TestCase):
    def make_plan(self) -> ExecutionPlan:
        return ExecutionPlan(
            task_id="TAB-20261129-001",
            task_sha256="a" * 64,
            policy_id="termux-local-v1",
            approved_checks=("diff_paths", "git_diff_check"),
            local_include_constraints=("coordination/**", "docs/**"),
            task_include_constraints=("coordination/worker/**",),
            denied_path_constraints=("coordination/inbox/**",),
            max_changed_files=20,
            max_runtime_seconds=120,
            max_output_bytes=65536,
        )

    def test_report_is_bounded_and_explicitly_non_executing(self):
        report = report_from_plan(
            self.make_plan(),
            task_commit="b" * 40,
            checks=(CheckResult("diff_paths", "not-run", "No workspace diff has been inspected"),),
        )
        value = report.to_dict()
        self.assertEqual(value["schema"], "TAB-audit-report-v1")
        self.assertEqual(value["execution"], "not-performed")
        self.assertEqual(value["goose"], "not-invoked")
        self.assertEqual(value["polling"], "not-started")
        self.assertEqual(value["publication"], "not-authorized")
        self.assertNotIn("stdout", value)
        self.assertNotIn("stderr", value)
        self.assertNotIn("secrets", value)
        self.assertEqual(value["approved_checks"][0]["status"], "not-run")

    def test_report_marks_all_approved_checks_not_run_by_default(self):
        report = report_from_plan(self.make_plan(), task_commit="b" * 40)
        self.assertEqual(
            [item["check_id"] for item in report.to_dict()["approved_checks"]],
            ["diff_paths", "git_diff_check"],
        )
        self.assertTrue(all(
            item["status"] == "not-run"
            for item in report.to_dict()["approved_checks"]
        ))

    def test_report_records_plan_base_ref(self):
        report = report_from_plan(self.make_plan(), task_commit="b" * 40)
        self.assertEqual(report.to_dict()["base_ref"], "main")

    def test_write_report_uses_private_append_only_file(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / ".git").mkdir(mode=0o700)
            os.chmod(root / ".git", 0o700)
            report = report_from_plan(self.make_plan(), task_commit="b" * 40)
            path = write_report(root, report)
            self.assertTrue(path.is_file())
            self.assertEqual(path.parent, root / ".git" / "tab-reports")
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(path.parent.stat().st_mode & 0o777, 0o700)
            loaded = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(loaded["task_id"], "TAB-20261129-001")
            self.assertEqual(loaded["plan_sha256"], report.plan_sha256)
            with self.assertRaises(ReportError):
                write_report(root, report)

    def test_report_rejects_execution_claims_and_unbounded_summary(self):
        with self.assertRaises(ReportError):
            CheckResult("diff_paths", "passed", "x" * 241)
        with self.assertRaises(ReportError):
            CheckResult("diff_paths", "passed", "bad" + chr(0))
        report = report_from_plan(self.make_plan(), task_commit="b" * 40)
        from dataclasses import replace
        with self.assertRaises(ReportError):
            replace(report, goose="invoked")
        with self.assertRaises(ReportError):
            replace(report, report_id="../outside")
        with self.assertRaises(ReportError):
            replace(report, local_include_constraints=("../outside",))

    def test_report_rejects_symlink_git_directory(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            target = root / "target"
            target.mkdir()
            (root / ".git").symlink_to(target, target_is_directory=True)
            report = report_from_plan(self.make_plan(), task_commit="b" * 40)
            with self.assertRaises(ReportError):
                write_report(root, report)


if __name__ == "__main__":
    unittest.main()
