from __future__ import annotations

import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from coordination.worker.pr_cluster_operator_auth_cli import main
from coordination.worker.pr_cluster_operator_auth import OperatorAuthError


class OperatorAuthCliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name) / "home"
        self.home.mkdir(mode=0o700)
        self.home.chmod(0o700)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def invoke(self, action: str) -> tuple[int, dict[str, object] | None]:
        output = io.StringIO()
        with mock.patch.dict(os.environ, {"HOME": str(self.home)}):
            with contextlib.redirect_stdout(output):
                code = main([action])
        lines = [line for line in output.getvalue().splitlines() if line.startswith("{")]
        return code, json.loads(lines[-1]) if lines else None

    def test_status_is_read_only_and_reports_unconfigured(self):
        code, result = self.invoke("status")
        self.assertEqual(code, 0)
        self.assertEqual(result["status"], "unconfigured")
        self.assertFalse(result["plaintext_password_stored"])

    def test_setup_and_login_commands_require_interactive_helpers(self):
        with mock.patch(
            "coordination.worker.pr_cluster_operator_auth_cli.weekly_login_status",
            return_value=("valid", 7 * 24 * 60 * 60),
        ):
            with mock.patch(
                "coordination.worker.pr_cluster_operator_auth_cli.interactive_setup"
            ) as setup:
                code, result = self.invoke("setup")
        self.assertEqual(code, 0)
        setup.assert_called_once_with(self.home)
        self.assertEqual(result["status"], "configured")
        self.assertEqual(result["weekly_login"], "valid")
        self.assertFalse(result["plaintext_password_stored"])

        with mock.patch(
            "coordination.worker.pr_cluster_operator_auth_cli.weekly_login_status",
            return_value=("valid", 7 * 24 * 60 * 60),
        ):
            with mock.patch(
                "coordination.worker.pr_cluster_operator_auth_cli.interactive_login"
            ) as login:
                code, result = self.invoke("login")
        self.assertEqual(code, 0)
        login.assert_called_once_with(self.home)
        self.assertEqual(result["status"], "authenticated")

    def test_authentication_errors_return_nonzero_without_secret_output(self):
        stderr = io.StringIO()
        with mock.patch.dict(os.environ, {"HOME": str(self.home)}):
            with mock.patch(
                "coordination.worker.pr_cluster_operator_auth_cli.interactive_login",
                side_effect=OperatorAuthError("test failure"),
            ):
                with contextlib.redirect_stderr(stderr):
                    code = main(["login"])
        self.assertEqual(code, 2)
        self.assertNotIn("password", stderr.getvalue().lower())


if __name__ == "__main__":
    unittest.main()
