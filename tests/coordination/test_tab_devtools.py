from __future__ import annotations

import os
from pathlib import Path
import stat
import sys
import tempfile
import unittest
from unittest.mock import patch

from coordination.worker import tab_devtools
from coordination.worker.pr_worktree import PrWorktreeError


class TabDevtoolsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.home = self.root / "home"
        self.home.mkdir()
        self.home.chmod(0o700)
        self.worktree_root = self.home / ".local" / "share" / "termoose" / "tab" / "worktrees"
        self.worktree_root.mkdir(parents=True, mode=0o700)
        current = self.home
        for part in (".local", "share", "termoose", "tab", "worktrees"):
            current = current / part
            current.chmod(0o700)
        self.worktree = self.worktree_root / f"pr-12-{'a' * 12}"
        self.worktree.mkdir(mode=0o700)
        self.old_home = os.environ.get("HOME")
        os.environ["HOME"] = str(self.home)
        # Unit tests explicitly open the in-process gate to exercise the bounded
        # runner with synthetic commands; production defaults remain hard-disabled.
        self.execution_gate_patch = patch.object(
            tab_devtools, "TAB_DEVTOOLS_EXECUTION_GATE_PASSED", True
        )
        self.execution_gate_patch.start()

    def tearDown(self):
        self.execution_gate_patch.stop()
        if self.old_home is None:
            os.environ.pop("HOME", None)
        else:
            os.environ["HOME"] = self.old_home
        self.temp.cleanup()

    def test_profiles_expose_only_fixed_ci_commands(self):
        profiles = tab_devtools.available_profiles()
        self.assertEqual(
            profiles,
            {
                "repo-validation": ("repo-validate",),
                "router-regression": ("router-tests",),
                "tab-worker-regression": ("tab-worker-tests",),
                "ci-all": ("repo-validate", "router-tests", "tab-worker-tests"),
            },
        )
        specs = tab_devtools._check_specs()
        self.assertEqual(set(specs), {"repo-validate", "router-tests", "tab-worker-tests"})
        self.assertTrue(all(isinstance(spec.command, tuple) for spec in specs.values()))
        self.assertTrue(all(spec.command[0] == sys.executable for spec in specs.values()))

    def test_test_environment_does_not_inherit_credentials_or_proxy(self):
        with patch.dict(os.environ, {
            "GH_TOKEN": "secret-a",
            "GITHUB_TOKEN": "secret-b",
            "KAI_ROUTER_KEY": "secret-c",
            "OPENAI_API_KEY": "secret-d",
            "HTTPS_PROXY": "http://proxy.invalid",
        }, clear=False):
            env = tab_devtools._private_test_environment(self.home / "temp-home", self.home / "temp-tmp")
        for key in ("GH_TOKEN", "GITHUB_TOKEN", "KAI_ROUTER_KEY", "OPENAI_API_KEY", "HTTPS_PROXY"):
            self.assertNotIn(key, env)
        self.assertEqual(env["GIT_ALLOW_PROTOCOL"], "file")
        self.assertEqual(env["PYTHONNOUSERSITE"], "1")
        self.assertEqual(env["PYTHONDONTWRITEBYTECODE"], "1")

    def test_bounded_runner_captures_success_and_failure(self):
        success = tab_devtools._run_bounded(
            (sys.executable, "-c", "print('ok')"),
            cwd=self.root, env={"PATH": os.environ.get("PATH", "")},
            timeout_seconds=5, max_output_bytes=1024,
        )
        self.assertEqual(success[0], "passed")
        self.assertEqual(success[1], 0)
        self.assertIn(b"ok", success[3])

        failure = tab_devtools._run_bounded(
            (sys.executable, "-c", "raise SystemExit(7)"),
            cwd=self.root, env={"PATH": os.environ.get("PATH", "")},
            timeout_seconds=5, max_output_bytes=1024,
        )
        self.assertEqual(failure[0], "failed")
        self.assertEqual(failure[1], 7)

    def test_bounded_runner_kills_timeout_and_output_overflow(self):
        timeout = tab_devtools._run_bounded(
            (sys.executable, "-c", "import time; time.sleep(5)"),
            cwd=self.root, env={"PATH": os.environ.get("PATH", "")},
            timeout_seconds=1, max_output_bytes=1024,
        )
        self.assertEqual(timeout[0], "blocked")
        self.assertIn("timed out", timeout[5])

        overflow = tab_devtools._run_bounded(
            (sys.executable, "-c", "print('x' * 10000)"),
            cwd=self.root, env={"PATH": os.environ.get("PATH", "")},
            timeout_seconds=5, max_output_bytes=1024,
        )
        self.assertEqual(overflow[0], "blocked")
        self.assertTrue(overflow[4])
        self.assertIn("output exceeded", overflow[5])

    def test_run_profile_uses_fixed_profile_and_private_logs(self):
        with patch.object(tab_devtools.PrWorktreeManager, "_verify_existing_worktree"), \
             patch.object(tab_devtools, "_run_bounded",
                          return_value=("passed", 0, 12, b"success output", False, None)) as runner:
            result = tab_devtools.run_profile(
                worktree=self.worktree,
                expected_head_sha="a" * 40,
                profile_id="repo-validation", execution_authorized=True,
            )
        self.assertEqual(result.status, "passed")
        self.assertEqual(result.profile_id, "repo-validation")
        self.assertEqual(len(result.checks), 1)
        self.assertEqual(result.checks[0].check_id, "repo-validate")
        self.assertEqual(result.credentials_passed, "none")
        self.assertEqual(result.goose, "not-invoked")
        self.assertEqual(result.source_code_execution, "repository validation/tests executed")
        log = Path(result.checks[0].log_path)
        self.assertEqual(log.read_bytes(), b"success output")
        self.assertEqual(stat.S_IMODE(log.stat().st_mode), 0o600)
        runner.assert_called_once()

    def test_failed_check_stops_profile(self):
        with patch.object(tab_devtools.PrWorktreeManager, "_verify_existing_worktree"), \
             patch.object(tab_devtools, "_run_bounded",
                          return_value=("failed", 1, 10, b"failure", False, None)) as runner:
            result = tab_devtools.run_profile(
                worktree=self.worktree,
                expected_head_sha="a" * 40,
                profile_id="ci-all", execution_authorized=True,
            )
        self.assertEqual(result.status, "failed")
        self.assertEqual(len(result.checks), 1)
        runner.assert_called_once()

    def test_failed_check_still_verifies_worktree_integrity(self):
        with patch.object(
            tab_devtools.PrWorktreeManager,
            "_verify_existing_worktree",
            side_effect=[None, PrWorktreeError("dirty worktree")],
        ), patch.object(
            tab_devtools, "_run_bounded",
            return_value=("failed", 1, 10, b"failure", False, None),
        ):
            result = tab_devtools.run_profile(
                worktree=self.worktree,
                expected_head_sha="a" * 40,
                profile_id="repo-validation", execution_authorized=True,
            )
        self.assertEqual(result.status, "blocked")
        self.assertEqual([item.check_id for item in result.checks],
                         ["repo-validate", "worktree-integrity"])
        self.assertEqual(result.checks[1].status, "blocked")

    def test_worktree_mutation_after_check_blocks_profile(self):

        with patch.object(
            tab_devtools.PrWorktreeManager,
            "_verify_existing_worktree",
            side_effect=[None, PrWorktreeError("dirty worktree")],
        ), patch.object(
            tab_devtools, "_run_bounded",
            return_value=("passed", 0, 10, b"ok", False, None),
        ):
            result = tab_devtools.run_profile(
                worktree=self.worktree,
                expected_head_sha="a" * 40,
                profile_id="repo-validation", execution_authorized=True,
            )
        self.assertEqual(result.status, "blocked")

    def test_execution_is_hard_disabled_until_os_and_egress_gate_pass(self):
        with patch.object(tab_devtools, "TAB_DEVTOOLS_EXECUTION_GATE_PASSED", False):
            with self.assertRaisesRegex(tab_devtools.DevtoolsError, "OS isolation and egress"):
                tab_devtools.run_profile(
                    worktree=self.worktree, expected_head_sha="a" * 40,
                    profile_id="repo-validation", execution_authorized=True,
                )

    def test_execution_is_blocked_without_explicit_authorization(self):
        with self.assertRaisesRegex(tab_devtools.DevtoolsError, "explicit authorization"):
            tab_devtools.run_profile(
                worktree=self.worktree, expected_head_sha="a" * 40,
                profile_id="repo-validation",
            )

    def test_rejects_unknown_profile_wrong_repo_and_external_worktree(self):
        with self.assertRaises(tab_devtools.DevtoolsError):
            tab_devtools.run_profile(
                worktree=self.worktree, expected_head_sha="a" * 40,
                profile_id="arbitrary-shell", execution_authorized=True,
            )
        with self.assertRaises(tab_devtools.DevtoolsError):
            tab_devtools.run_profile(
                worktree=self.worktree, expected_head_sha="a" * 40,
                profile_id="repo-validation", owner="attacker", execution_authorized=True,
            )
        with self.assertRaises(tab_devtools.DevtoolsError):
            tab_devtools.run_profile(
                worktree=self.root / "outside", expected_head_sha="a" * 40,
                profile_id="repo-validation", execution_authorized=True,
            )


if __name__ == "__main__":
    unittest.main()
