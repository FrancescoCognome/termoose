from __future__ import annotations

from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from coordination.worker import pr_token_setup


TOKEN = "github_pat_" + "A" * 40


class PrTokenSetupTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name) / "home"
        self.home.mkdir()
        self.home.chmod(0o700)
        self.old_home = os.environ.get("HOME")
        os.environ["HOME"] = str(self.home)

    def tearDown(self):
        if self.old_home is None:
            os.environ.pop("HOME", None)
        else:
            os.environ["HOME"] = self.old_home
        self.temp.cleanup()

    def run_cli(self, *args, token=TOKEN, tty=True):
        output = io.StringIO()
        with patch.object(pr_token_setup.getpass, "getpass", return_value=token) as prompt, \
             patch.object(sys.stdin, "isatty", return_value=tty), \
             patch.object(sys.stderr, "isatty", return_value=tty), \
             redirect_stdout(output):
            status = pr_token_setup.main(list(args))
        return status, json.loads(output.getvalue()), prompt

    def test_installs_hidden_token_in_private_non_overwriting_file(self):
        status, result, prompt = self.run_cli()
        token_path = self.home / ".config" / "termoose" / "github-pr-verifier.token"
        self.assertEqual(status, 0)
        self.assertEqual(result["status"], "installed")
        self.assertFalse(result["token_displayed"])
        self.assertNotIn(TOKEN, json.dumps(result))
        self.assertEqual(token_path.read_text(encoding="ascii"), TOKEN + "\n")
        self.assertEqual(token_path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(token_path.parent.stat().st_mode & 0o777, 0o700)
        self.assertEqual(token_path.parent.parent.stat().st_mode & 0o777, 0o700)
        prompt.assert_called_once()

    def test_publisher_purpose_uses_distinct_private_file_and_check_mode(self):
        status, result, prompt = self.run_cli("--purpose", "publisher")
        token_path = self.home / ".config" / "termoose" / "github-pr-publisher.token"
        self.assertEqual(status, 0)
        self.assertEqual(result["status"], "installed")
        self.assertEqual(result["purpose"], "publisher")
        self.assertEqual(token_path.read_text(encoding="ascii"), TOKEN + "\\n")
        self.assertEqual(token_path.stat().st_mode & 0o777, 0o600)
        prompt.assert_called_once()
        status, checked, check_prompt = self.run_cli("--check", "--purpose", "publisher")
        self.assertEqual(status, 0)
        self.assertEqual(checked["purpose"], "publisher")
        check_prompt.assert_not_called()

    def test_refuses_to_overwrite_existing_token(self):
        first, _, _ = self.run_cli()
        self.assertEqual(first, 0)
        second, result, prompt = self.run_cli(token="github_pat_" + "B" * 40)
        self.assertEqual(second, 2)
        self.assertEqual(result["status"], "blocked")
        self.assertIn("refusing to overwrite", result["error"])
        prompt.assert_not_called()

    def test_check_mode_is_read_only_and_does_not_prompt(self):
        installed, _, _ = self.run_cli()
        self.assertEqual(installed, 0)
        status, result, prompt = self.run_cli("--check")
        self.assertEqual(status, 0)
        self.assertEqual(result["status"], "passed")
        self.assertFalse(result["token_displayed"])
        prompt.assert_not_called()

    def test_check_mode_does_not_create_missing_directories(self):
        status, result, prompt = self.run_cli("--check")
        self.assertEqual(status, 2)
        self.assertEqual(result["status"], "blocked")
        self.assertFalse((self.home / ".config").exists())
        prompt.assert_not_called()

    def test_hidden_input_requires_interactive_terminal(self):
        status, result, prompt = self.run_cli(tty=False)
        self.assertEqual(status, 2)
        self.assertEqual(result["status"], "blocked")
        self.assertFalse((self.home / ".config").exists())
        prompt.assert_not_called()

    def test_invalid_token_is_not_written(self):
        status, result, _ = self.run_cli(token="not-a-token")
        self.assertEqual(status, 2)
        self.assertEqual(result["status"], "blocked")
        self.assertFalse((self.home / ".config" / "termoose" / "github-pr-verifier.token").exists())


if __name__ == "__main__":
    unittest.main()
