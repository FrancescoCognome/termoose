from __future__ import annotations

from contextlib import redirect_stdout
from pathlib import Path
import io
import json
import os
import tempfile
import unittest
from unittest.mock import patch

from coordination.worker import tab_devtools_cli
from coordination.worker.tab_devtools import CheckResult, DevtoolsResult


class TabDevtoolsCliTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name) / "home"
        self.home.mkdir()
        self.old_home = os.environ.get("HOME")
        os.environ["HOME"] = str(self.home)

    def tearDown(self):
        if self.old_home is None:
            os.environ.pop("HOME", None)
        else:
            os.environ["HOME"] = self.old_home
        self.temp.cleanup()

    def test_list_profiles_is_read_only(self):
        output = io.StringIO()
        with patch.object(tab_devtools_cli, "run_profile") as runner, redirect_stdout(output):
            status = tab_devtools_cli.main(["--list-profiles"])
        result = json.loads(output.getvalue())
        self.assertEqual(status, 0)
        self.assertIn("ci-all", result["profiles"])
        self.assertEqual(result["execution"], "not-performed")
        runner.assert_not_called()

    def test_requires_explicit_execute_flag(self):
        output = io.StringIO()
        with patch.object(tab_devtools_cli, "run_profile") as runner, redirect_stdout(output):
            status = tab_devtools_cli.main([
                "--pr-number", "12", "--head-sha", "a" * 40,
                "--profile", "ci-all",
            ])
        result = json.loads(output.getvalue())
        self.assertEqual(status, 2)
        self.assertEqual(result["status"], "blocked")
        runner.assert_not_called()

    def test_explicit_run_uses_fixed_worktree_and_profile(self):
        output = io.StringIO()
        expected = DevtoolsResult(
            schema="TAB-devtools-v1",
            status="passed",
            profile_id="ci-all",
            run_id="c" * 32,
            commit_sha="a" * 40,
            checks=(CheckResult(
                check_id="repo-validate", status="passed", exit_code=0,
                duration_ms=10, output_bytes=0, output_truncated=False,
                log_path=str(self.home / "private.log"),
            ),),
            credentials_passed="none",
            source_code_execution="repository validation/tests executed",
            goose="not-invoked",
            note="same UID; no OS sandbox",
        )
        with patch.object(tab_devtools_cli, "run_profile", return_value=expected) as runner, \
             redirect_stdout(output):
            status = tab_devtools_cli.main([
                "--pr-number", "12", "--head-sha", "a" * 40,
                "--profile", "ci-all", "--execute-checks",
            ])
        result = json.loads(output.getvalue())
        self.assertEqual(status, 0)
        self.assertEqual(result["status"], "passed")
        kwargs = runner.call_args.kwargs
        self.assertEqual(kwargs["worktree"], self.home / ".local/share/termoose/tab/worktrees/pr-12-aaaaaaaaaaaa")
        self.assertEqual(kwargs["profile_id"], "ci-all")
        self.assertTrue(kwargs["execution_authorized"])

    def test_missing_pr_identity_blocks_even_with_execute_flag(self):
        output = io.StringIO()
        with patch.object(tab_devtools_cli, "run_profile") as runner, redirect_stdout(output):
            status = tab_devtools_cli.main(["--execute-checks"])
        result = json.loads(output.getvalue())
        self.assertEqual(status, 2)
        self.assertEqual(result["status"], "blocked")
        runner.assert_not_called()


if __name__ == "__main__":
    unittest.main()
