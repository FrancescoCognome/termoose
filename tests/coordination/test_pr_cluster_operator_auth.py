from __future__ import annotations

import getpass
import json
import os
from pathlib import Path
import tempfile
import unittest
import warnings
from unittest import mock

from coordination.worker.pr_cluster_operator_auth import (
    OperatorAuthError,
    interactive_login,
    interactive_setup,
    login_operator_password,
    require_weekly_login,
    setup_operator_password,
    weekly_login_status,
)

BOOT_A = "11111111-1111-4111-8111-111111111111"
BOOT_B = "22222222-2222-4222-8222-222222222222"
PASSWORD = "correct horse battery staple"


class FakeClock:
    def __init__(self) -> None:
        self.now = 10_000_000_000
        self.boot = BOOT_A

    def clock(self) -> int:
        return self.now

    def boot_id(self) -> str:
        return self.boot


class OperatorAuthTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name) / "home"
        self.home.mkdir(mode=0o700)
        self.home.chmod(0o700)
        self.clock = FakeClock()

    def tearDown(self) -> None:
        self.temp.cleanup()

    def setup(self) -> None:
        setup_operator_password(
            self.home, PASSWORD, PASSWORD,
            boot_id_reader=self.clock.boot_id, clock_ns=self.clock.clock,
        )

    def status(self) -> tuple[str, int]:
        return weekly_login_status(
            self.home, boot_id_reader=self.clock.boot_id, clock_ns=self.clock.clock,
        )

    def login(self, password: str) -> None:
        login_operator_password(
            self.home, password,
            boot_id_reader=self.clock.boot_id, clock_ns=self.clock.clock,
        )

    def test_eof_cancels_interactive_setup_and_login_cleanly(self):
        with mock.patch(
            "coordination.worker.pr_cluster_operator_auth.sys.stdin"
        ) as stdin, mock.patch(
            "coordination.worker.pr_cluster_operator_auth.sys.stdout"
        ) as stdout, mock.patch(
            "coordination.worker.pr_cluster_operator_auth.getpass.getpass",
            side_effect=EOFError,
        ):
            stdin.isatty.return_value = True
            stdout.isatty.return_value = True
            with self.assertRaisesRegex(OperatorAuthError, "setup cancelled"):
                interactive_setup(self.home)
            with self.assertRaisesRegex(OperatorAuthError, "login cancelled"):
                interactive_login(self.home)

    def test_status_does_not_create_local_directories(self):
        self.assertEqual(self.status(), ("unconfigured", 0))
        self.assertFalse((self.home / ".config").exists())
        self.assertFalse((self.home / ".local").exists())

    def test_setup_stores_only_scrypt_verifier_and_private_files(self):
        self.setup()
        credential = self.home / ".config" / "termoose" / "operator-auth.json"
        session = self.home / ".local" / "state" / "termoose" / "tab" / "operator-auth-session.json"
        self.assertEqual(self.status(), ("valid", 7 * 24 * 60 * 60))
        record = json.loads(credential.read_text(encoding="utf-8"))
        self.assertEqual(record["schema"], "tab-operator-credential-v1")
        self.assertEqual(record["kdf"], "scrypt")
        self.assertNotIn(PASSWORD, credential.read_text(encoding="utf-8"))
        self.assertEqual(credential.stat().st_mode & 0o777, 0o600)
        self.assertEqual(session.stat().st_mode & 0o777, 0o600)
        self.assertEqual((credential.parent.stat().st_mode & 0o777), 0o700)
        self.assertEqual((session.parent.stat().st_mode & 0o777), 0o700)

    def test_password_confirmation_and_minimum_length_are_required(self):
        with self.assertRaises(OperatorAuthError):
            setup_operator_password(
                self.home, PASSWORD, "different password",
                boot_id_reader=self.clock.boot_id, clock_ns=self.clock.clock,
            )
        with self.assertRaises(OperatorAuthError):
            setup_operator_password(
                self.home, "short", "short",
                boot_id_reader=self.clock.boot_id, clock_ns=self.clock.clock,
            )
        self.assertEqual(self.status(), ("unconfigured", 0))

    def test_setup_refuses_to_replace_existing_credential(self):
        self.setup()
        credential = self.home / ".config" / "termoose" / "operator-auth.json"
        before = credential.read_bytes()
        with self.assertRaises(OperatorAuthError):
            setup_operator_password(
                self.home, "another sufficiently long password",
                "another sufficiently long password",
                boot_id_reader=self.clock.boot_id, clock_ns=self.clock.clock,
            )
        self.assertEqual(credential.read_bytes(), before)

    def test_weekly_session_survives_process_calls_until_seven_days(self):
        self.setup()
        self.clock.now += 6 * 24 * 60 * 60 * 1_000_000_000
        status, remaining = self.status()
        self.assertEqual(status, "valid")
        self.assertEqual(remaining, 24 * 60 * 60)
        require_weekly_login(
            self.home,
            password_reader=lambda: self.fail("valid session must not prompt again"),
            boot_id_reader=self.clock.boot_id,
            clock_ns=self.clock.clock,
        )
        self.clock.now += 24 * 60 * 60 * 1_000_000_000
        self.assertEqual(self.status(), ("login-required", 0))

    def test_device_reboot_invalidates_weekly_session_and_requires_login(self):
        self.setup()
        self.clock.boot = BOOT_B
        self.assertEqual(self.status(), ("login-required", 0))
        prompted: list[bool] = []
        require_weekly_login(
            self.home,
            password_reader=lambda: (prompted.append(True) or PASSWORD),
            boot_id_reader=self.clock.boot_id,
            clock_ns=self.clock.clock,
        )
        self.assertEqual(prompted, [True])
        self.assertEqual(self.status(), ("valid", 7 * 24 * 60 * 60))

    def test_wrong_password_does_not_create_a_valid_session(self):
        with self.assertRaises(OperatorAuthError):
            self.login("incorrect but sufficiently long")
        self.setup()
        self.clock.boot = BOOT_B
        with self.assertRaisesRegex(OperatorAuthError, "incorrect"):
            self.login("incorrect but sufficiently long")
        self.assertEqual(self.status(), ("login-required", 0))

    def test_expired_session_is_renewed_only_after_correct_password(self):
        self.setup()
        self.clock.now += 7 * 24 * 60 * 60 * 1_000_000_000
        with self.assertRaises(OperatorAuthError):
            require_weekly_login(
                self.home,
                password_reader=lambda: "incorrect but sufficiently long",
                boot_id_reader=self.clock.boot_id,
                clock_ns=self.clock.clock,
            )
        self.assertEqual(self.status(), ("login-required", 0))
        require_weekly_login(
            self.home,
            password_reader=lambda: PASSWORD,
            boot_id_reader=self.clock.boot_id,
            clock_ns=self.clock.clock,
        )
        self.assertEqual(self.status(), ("valid", 7 * 24 * 60 * 60))

    def test_missing_or_corrupt_session_fails_closed(self):
        self.setup()
        session = self.home / ".local" / "state" / "termoose" / "tab" / "operator-auth-session.json"
        session.write_text('{"schema":"wrong"}', encoding="utf-8")
        with self.assertRaises(OperatorAuthError):
            self.status()

    def test_insecure_credential_file_and_directory_modes_are_rejected(self):
        self.setup()
        credential = self.home / ".config" / "termoose" / "operator-auth.json"
        credential.chmod(0o644)
        with self.assertRaises(OperatorAuthError):
            self.status()
        credential.chmod(0o600)
        credential.parent.chmod(0o755)
        with self.assertRaises(OperatorAuthError):
            self.status()

    def test_symlinked_credential_is_rejected(self):
        self.setup()
        credential = self.home / ".config" / "termoose" / "operator-auth.json"
        target = self.home / "outside.json"
        target.write_text(credential.read_text(encoding="utf-8"), encoding="utf-8")
        credential.unlink()
        credential.symlink_to(target)
        with self.assertRaises(OperatorAuthError):
            self.status()

    def test_password_prompt_fails_closed_when_getpass_cannot_disable_echo(self):
        def warn_about_echo(_prompt: str) -> str:
            warnings.warn(
                "Can not control echo on the terminal.",
                getpass.GetPassWarning,
            )
            self.fail("password input must not continue after an echo-control warning")
            return PASSWORD

        with mock.patch(
            "coordination.worker.pr_cluster_operator_auth.sys.stdin"
        ) as stdin, mock.patch(
            "coordination.worker.pr_cluster_operator_auth.sys.stdout"
        ) as stdout, mock.patch(
            "coordination.worker.pr_cluster_operator_auth.getpass.getpass",
            side_effect=warn_about_echo,
        ) as prompt:
            stdin.isatty.return_value = True
            stdout.isatty.return_value = True

            with self.assertRaisesRegex(OperatorAuthError, "cannot hide password input"):
                interactive_setup(self.home)
            credential = self.home / ".config" / "termoose" / "operator-auth.json"
            self.assertFalse(credential.exists())

            self.setup()
            self.clock.boot = BOOT_B
            with self.assertRaisesRegex(OperatorAuthError, "cannot hide password input"):
                require_weekly_login(
                    self.home,
                    boot_id_reader=self.clock.boot_id,
                    clock_ns=self.clock.clock,
                )
            self.assertEqual(self.status(), ("login-required", 0))

            with self.assertRaisesRegex(OperatorAuthError, "cannot hide password input"):
                interactive_login(self.home)
            self.assertEqual(prompt.call_count, 3)

    def test_clock_rollback_invalidates_session(self):
        self.setup()
        self.clock.now -= 1
        self.assertEqual(self.status(), ("login-required", 0))


if __name__ == "__main__":
    unittest.main()
