from __future__ import annotations

import os
import subprocess
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from coordination.worker import bridge_smoke_cli as smoke
from coordination.worker.pr_worktree import PrWorktreeError


APPROVED = b'import sys\\nprint("TERMOOSE_SMOKE_OK", sys.argv[1], sys.platform)\\n'
NONCE = "a" * 32
HEAD = "b" * 40


class FakeManager:
    def __init__(self, content):
        self.content = content
        self.calls = []

    def _git(self, *args):
        self.calls.append(args)
        return self.content


class ApprovedSmokeBlobTests(unittest.TestCase):
    def test_reads_only_fixed_path_from_exact_commit_and_checks_git_blob_sha(self):
        manager = FakeManager(APPROVED)
        self.assertEqual(smoke.read_approved_smoke_blob(manager, HEAD), APPROVED)
        self.assertEqual(manager.calls, [("show", f"{HEAD}:tests/bridge_smoke/smoke.py")])

    def test_modified_blob_is_rejected(self):
        manager = FakeManager(APPROVED + b"# changed\\n")
        with self.assertRaisesRegex(smoke.SmokeError, "approved bytes"):
            smoke.read_approved_smoke_blob(manager, HEAD)

    def test_missing_blob_is_blocked(self):
        manager = FakeManager(None)
        manager._git = lambda *args: (_ for _ in ()).throw(PrWorktreeError("missing"))
        with self.assertRaisesRegex(smoke.SmokeError, "unavailable"):
            smoke.read_approved_smoke_blob(manager, HEAD)


class SmokeExecutionTests(unittest.TestCase):
    def _result(self, stdout, *, returncode=0, stderr=b""):
        return SimpleNamespace(stdout=stdout, stderr=stderr, returncode=returncode)

    def test_executes_exact_bytes_with_isolated_python_and_no_credentials(self):
        expected = f"TERMOOSE_SMOKE_OK {NONCE} {sys.platform}\\n".encode("ascii")
        with patch.object(smoke.subprocess, "run", return_value=self._result(expected)) as run:
            result = smoke.run_approved_smoke(APPROVED, nonce=NONCE)
        self.assertEqual(result["status"], "passed")
        self.assertIn(result["platform"], {"android", "linux"})
        args, kwargs = run.call_args
        self.assertEqual(args[0][1:4], ["-I", "-S", "-"])
        self.assertEqual(args[0][4], NONCE)
        self.assertEqual(kwargs["input"], APPROVED)
        self.assertNotIn("GITHUB_TOKEN", kwargs["env"])
        self.assertNotIn("KAI_ROUTER_KEY", kwargs["env"])
        self.assertNotIn("GROQ_API_KEY", kwargs["env"])
        self.assertEqual(kwargs["timeout"], 5)
        self.assertEqual(kwargs["cwd"], kwargs["env"]["HOME"])

    def test_altered_bytes_never_reach_subprocess(self):
        with patch.object(smoke.subprocess, "run") as run:
            with self.assertRaisesRegex(smoke.SmokeError, "outside the approved"):
                smoke.run_approved_smoke(APPROVED + b"# changed\\n", nonce=NONCE)
        run.assert_not_called()

    def test_timeout_is_blocked(self):
        with patch.object(
            smoke.subprocess, "run",
            side_effect=subprocess.TimeoutExpired("python", 5),
        ):
            with self.assertRaisesRegex(smoke.SmokeError, "five-second timeout"):
                smoke.run_approved_smoke(APPROVED, nonce=NONCE)

    def test_unexpected_output_is_blocked(self):
        with patch.object(
            smoke.subprocess, "run",
            return_value=self._result(b"unexpected\\n"),
        ):
            with self.assertRaisesRegex(smoke.SmokeError, "exact nonce/platform"):
                smoke.run_approved_smoke(APPROVED, nonce=NONCE)

    def test_nonzero_exit_or_stderr_is_blocked(self):
        expected = f"TERMOOSE_SMOKE_OK {NONCE} {sys.platform}\\n".encode("ascii")
        with patch.object(
            smoke.subprocess, "run",
            return_value=self._result(expected, returncode=1),
        ):
            with self.assertRaises(smoke.SmokeError):
                smoke.run_approved_smoke(APPROVED, nonce=NONCE)
        with patch.object(
            smoke.subprocess, "run",
            return_value=self._result(expected, stderr=b"warning"),
        ):
            with self.assertRaises(smoke.SmokeError):
                smoke.run_approved_smoke(APPROVED, nonce=NONCE)

    def test_output_over_256_bytes_is_blocked(self):
        with patch.object(
            smoke.subprocess, "run",
            return_value=self._result(b"x" * 257),
        ):
            with self.assertRaises(smoke.SmokeError):
                smoke.run_approved_smoke(APPROVED, nonce=NONCE)


if __name__ == "__main__":
    unittest.main()
