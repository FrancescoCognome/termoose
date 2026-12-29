"""Offline tests for the disposable-HOME Termux V1-A smoke harness."""
from __future__ import annotations

import io
import json
import os
from pathlib import Path
import subprocess
import stat
import tempfile
import unittest
from unittest import mock

from coordination.worker import termux_v1a_temp_home_smoke as smoke


class _TTY(io.StringIO):
    def isatty(self) -> bool:
        return True


class TermuxV1ATempHomeSmokeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name) / "home"
        self.home.mkdir(mode=0o700)
        self.home.chmod(0o700)
        self._make_private_inputs()

    def tearDown(self) -> None:
        self.temp.cleanup()

    def _private_dir(self, path: Path) -> None:
        path.mkdir(mode=0o700, parents=True, exist_ok=True)
        current = path
        while current != self.home.parent:
            os.chmod(current, 0o700)
            if current == self.home:
                break
            current = current.parent

    def _private_file(self, path: Path, payload: bytes = b"fixture") -> None:
        self._private_dir(path.parent)
        path.write_bytes(payload)
        os.chmod(path, 0o600)

    def _make_private_inputs(self) -> None:
        bundle = self.home / smoke._AUDITOR_RELATIVE
        self._private_dir(bundle)
        self._private_file(bundle / "readonly_auditor.py")
        self._private_file(self.home / smoke._TRUSTED_GIT_RELATIVE, b'{"schema":"TAB-trusted-git-v1"}')
        self._private_file(self.home / ".config/termoose/github-pr-publisher.token", b"DO-NOT-COPY")

    def test_command_is_fixed_anonymous_and_never_enables_mutations(self):
        command = smoke._build_command("/usr/bin/python")
        self.assertIn("-B", command)
        self.assertIn("--anonymous-fetch", command)
        self.assertIn("--no-report-persistence", command)
        self.assertIn("311", command)
        self.assertIn(smoke._FIXTURE_HEAD_SHA, command)
        self.assertIn(smoke._AUDITOR_VERSION, command)
        for forbidden in (
            "--token-file", "--publish-receipt", "--publish-report",
            "--accept-repo-wide-issues-write", "--execute-checks",
            "--prepare-task-id", "--publish",
        ):
            self.assertNotIn(forbidden, command)

    def test_child_environment_uses_temporary_home_and_removes_credentials(self):
        temporary_home = self.home / "temporary"
        temporary_home.mkdir(mode=0o700)
        os.chmod(temporary_home, 0o700)
        env = smoke._isolated_environment({
            "HOME": str(self.home),
            "PREFIX": smoke._TERMUX_PREFIX,
            "GITHUB_TOKEN": "synthetic",
            "OPENAI_API_KEY": "synthetic",
            "GIT_CONFIG_KEY_0": "credential.helper",
            "GIT_CONFIG_VALUE_0": "store",
            "HTTPS_PROXY": "https://user:password@example.invalid:8443",
            "KAI_ROUTER_KEY": "synthetic",
            "MONGODB_URI": "mongodb://user:password@example.invalid/db",
            "DATABASE_URL": "postgres://user:password@example.invalid/db",
            "PYTHONPATH": "/untrusted/import/path",
            "SSL_CERT_FILE": "/untrusted/ca-bundle.pem",
            "LD_LIBRARY_PATH": "/untrusted/lib",
            "LANG": "C.UTF-8",
            "GIT_TERMINAL_PROMPT": "1",
            "PATH": "/untrusted/bin:/usr/bin",
        }, temporary_home)
        self.assertEqual(str(temporary_home), env["HOME"])
        self.assertEqual(str(temporary_home / "tmp"), env["TMPDIR"])
        self.assertEqual(str(temporary_home / ".cache"), env["XDG_CACHE_HOME"])
        self.assertEqual("1", env["PYTHONDONTWRITEBYTECODE"])
        self.assertEqual("0", env["GIT_TERMINAL_PROMPT"])
        self.assertEqual(f"{smoke._TERMUX_PREFIX}/bin:/system/bin", env["PATH"])
        self.assertEqual(f"{smoke._TERMUX_PREFIX}/lib", env["LD_LIBRARY_PATH"])
        self.assertEqual("C.UTF-8", env["LANG"])
        self.assertEqual("1", env["GIT_CONFIG_NOSYSTEM"])
        self.assertEqual(os.devnull, env["GIT_CONFIG_GLOBAL"])
        for key in (
            "GITHUB_TOKEN", "OPENAI_API_KEY", "GIT_CONFIG_KEY_0",
            "GIT_CONFIG_VALUE_0", "HTTPS_PROXY", "KAI_ROUTER_KEY",
            "MONGODB_URI", "DATABASE_URL", "PYTHONPATH", "SSL_CERT_FILE",
        ):
            self.assertNotIn(key, env)

    def test_temporary_xdg_symlink_is_rejected_without_chmod_target(self):
        temporary_home = self.home / "temporary"
        temporary_home.mkdir(mode=0o700)
        os.chmod(temporary_home, 0o700)
        outside = self.home / "outside"
        outside.mkdir(mode=0o755)
        os.chmod(outside, 0o755)
        (temporary_home / "tmp").mkdir(mode=0o700)
        (temporary_home / ".cache").symlink_to(outside, target_is_directory=True)
        with self.assertRaises(smoke.SmokeError):
            smoke._isolated_environment({}, temporary_home)
        self.assertEqual(0o755, os.stat(outside).st_mode & 0o777)

    def test_readable_but_not_writable_parent_directories_are_accepted(self):
        for relative in (
            ".local", ".local/opt", ".local/opt/termoose-auditor", ".config",
        ):
            path = self.home / relative
            os.chmod(path, 0o755)
        temporary_home = self.home / "temporary"
        temporary_home.mkdir(mode=0o700)
        os.chmod(temporary_home, 0o700)
        smoke._copy_trusted_inputs(self.home, temporary_home, uid=os.getuid())
        self.assertTrue((temporary_home / smoke._AUDITOR_RELATIVE).is_dir())

    def test_installed_bundle_intermediate_directory_mode_0755_is_accepted(self):
        bundle = self.home / smoke._AUDITOR_RELATIVE
        coordination = bundle / "coordination"
        worker = coordination / "worker"
        worker.mkdir(mode=0o700, parents=True)
        os.chmod(worker, 0o700)
        os.chmod(coordination, 0o755)

        smoke._verify_bundle_tree(bundle, uid=os.getuid())
        temporary_home = self.home / "temporary"
        temporary_home.mkdir(mode=0o700)
        os.chmod(temporary_home, 0o700)
        smoke._copy_trusted_inputs(self.home, temporary_home, uid=os.getuid())

        copied_coordination = temporary_home / smoke._AUDITOR_RELATIVE / "coordination"
        copied_worker = copied_coordination / "worker"
        self.assertEqual(0o700, copied_coordination.stat().st_mode & 0o777)
        self.assertEqual(0o700, copied_worker.stat().st_mode & 0o777)
        self.assertEqual(
            0o755, coordination.stat().st_mode & 0o777,
            "the installed source bundle must remain unchanged",
        )

    def test_only_auditor_bundle_and_trusted_git_config_are_copied(self):
        temporary_home = self.home / "temporary"
        temporary_home.mkdir(mode=0o700)
        os.chmod(temporary_home, 0o700)
        smoke._copy_trusted_inputs(self.home, temporary_home, uid=os.getuid())
        self.assertTrue((temporary_home / smoke._AUDITOR_RELATIVE / "readonly_auditor.py").is_file())
        self.assertTrue((temporary_home / smoke._TRUSTED_GIT_RELATIVE).is_file())
        self.assertFalse((temporary_home / ".config/termoose/github-pr-publisher.token").exists())

    def test_private_input_modes_must_be_exact(self):
        config = self.home / smoke._TRUSTED_GIT_RELATIVE
        os.chmod(config, 0o640)
        with self.assertRaises(smoke.SmokeError):
            smoke._verify_private_file(config, uid=os.getuid(), label="test config")
        os.chmod(config, 0o600)
        bundle = self.home / smoke._AUDITOR_RELATIVE
        os.chmod(bundle, 0o750)
        with self.assertRaises(smoke.SmokeError):
            smoke._verify_directory(bundle, uid=os.getuid(), private=True, label="test bundle")

    def test_private_bytecode_cache_is_ignored_and_not_copied(self):
        bundle = self.home / smoke._AUDITOR_RELATIVE
        cache = bundle / "coordination/worker/__pycache__"
        self._private_dir(cache)
        bytecode = cache / "readonly_auditor.cpython-314.pyc"
        bytecode.write_bytes(b"untrusted bytecode")
        os.chmod(bytecode, 0o644)
        smoke._verify_bundle_tree(bundle, uid=os.getuid())
        temporary_home = self.home / "temporary"
        temporary_home.mkdir(mode=0o700)
        os.chmod(temporary_home, 0o700)
        smoke._copy_trusted_inputs(self.home, temporary_home, uid=os.getuid())
        self.assertFalse(
            (temporary_home / smoke._AUDITOR_RELATIVE / "coordination/worker/__pycache__").exists()
        )

    def test_bundle_symlink_is_rejected(self):
        bundle = self.home / smoke._AUDITOR_RELATIVE
        target = self.home / "outside"
        self._private_file(target)
        link = bundle / "linked.py"
        link.symlink_to(target)
        with self.assertRaises(smoke.SmokeError):
            smoke._verify_bundle_tree(bundle, uid=os.getuid())

    def test_partial_temporary_home_creation_is_cleaned(self):
        temporary_home = self.home / ".tab-v1a-smoke-partial"
        temporary_home.mkdir(mode=0o700)
        os.chmod(temporary_home, 0o700)
        real_open = os.open
        first = True

        def fail_marker_open(*args, **kwargs):
            nonlocal first
            if first:
                first = False
                raise OSError("synthetic marker failure")
            return real_open(*args, **kwargs)

        with mock.patch.object(
            smoke.tempfile, "mkdtemp", return_value=str(temporary_home)
        ), mock.patch.object(smoke.os, "open", side_effect=fail_marker_open):
            with self.assertRaises(OSError):
                smoke._make_temporary_home(self.home, uid=os.getuid())
        self.assertFalse(temporary_home.exists())

    def test_cleanup_requires_our_private_marker(self):
        temporary_home = smoke._make_temporary_home(self.home, uid=os.getuid())
        (temporary_home / smoke._MARKER_NAME).write_bytes(b"wrong")
        os.chmod(temporary_home / smoke._MARKER_NAME, 0o600)
        with self.assertRaises(smoke.SmokeError):
            smoke._cleanup_temporary_home(self.home, temporary_home, uid=os.getuid())
        self.assertTrue(temporary_home.exists())

    def test_main_success_cleans_temporary_home_and_invokes_only_pinned_cli(self):
        env = {"HOME": str(self.home), "PREFIX": smoke._TERMUX_PREFIX, "GITHUB_TOKEN": "secret"}
        output = _TTY()
        created: list[Path] = []

        def runner(command, **kwargs):
            created.append(Path(kwargs["env"]["HOME"]))
            self.assertIn("--anonymous-fetch", command)
            self.assertNotIn("--token-file", command)
            self.assertNotIn("--publish-receipt", command)
            self.assertNotIn("GITHUB_TOKEN", kwargs["env"])
            self.assertIsNone(kwargs["stdin"])
            self.assertIsNone(kwargs["stdout"])
            return subprocess.CompletedProcess(command, 0)

        with mock.patch.object(smoke, "_TERMUX_HOME", self.home):
            result = smoke.main(
                environment=env, stdin=_TTY(), stdout=output, runner=runner,
            )
        self.assertEqual(0, result)
        self.assertEqual(1, len(created))
        self.assertFalse(created[0].exists())
        self.assertIn("TEMP-HOME SMOKE PASSED", output.getvalue())

    def test_initial_receipt_creation_does_not_require_os_link(self):
        payload = {"schema": smoke._RECEIPT_SCHEMA, "status": "in_progress"}
        with mock.patch.dict(smoke.os.__dict__, {}, clear=False):
            del smoke.os.link
            receipt = smoke._write_attempt_receipt(
                self.home, uid=os.getuid(), attempt_id="no-hardlink",
                payload=payload, create=True,
            )
        self.assertEqual(payload, json.loads(receipt.read_text()))
        self.assertEqual(0o600, receipt.stat().st_mode & 0o777)

    def test_initial_receipt_creation_never_overwrites_existing_target(self):
        payload = {"status": "in_progress"}
        receipt = smoke._write_attempt_receipt(
            self.home, uid=os.getuid(), attempt_id="collision",
            payload=payload, create=True,
        )
        original = receipt.read_bytes()
        with self.assertRaises(smoke.SmokeError):
            smoke._write_attempt_receipt(
                self.home, uid=os.getuid(), attempt_id="collision",
                payload={"status": "completed"}, create=True,
            )
        self.assertEqual(original, receipt.read_bytes())

    def test_initial_receipt_creation_rejects_symlink_target(self):
        outside = self.home.parent / "outside-receipt-target"
        outside.write_bytes(b"untouched")
        receipt_dir = self.home / smoke._RECEIPT_DIRECTORY
        receipt_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        target = receipt_dir / "symlink-target.json"
        target.symlink_to(outside)
        with self.assertRaises(smoke.SmokeError):
            smoke._write_attempt_receipt(
                self.home, uid=os.getuid(), attempt_id="symlink-target",
                payload={"status": "in_progress"}, create=True,
            )
        self.assertTrue(target.is_symlink())
        self.assertEqual(b"untouched", outside.read_bytes())

    def test_initial_receipt_write_failure_removes_partial_target(self):
        real_fsync = os.fsync
        calls = 0

        def fail_file_fsync_once(fd):
            nonlocal calls
            calls += 1
            if calls == 1:
                raise OSError("synthetic receipt file fsync failure")
            return real_fsync(fd)

        with mock.patch.object(smoke.os, "fsync", side_effect=fail_file_fsync_once):
            with self.assertRaises(OSError):
                smoke._write_attempt_receipt(
                    self.home, uid=os.getuid(), attempt_id="fsync-failure",
                    payload={"status": "in_progress"}, create=True,
                )
        receipt_dir = self.home / smoke._RECEIPT_DIRECTORY
        self.assertFalse((receipt_dir / "fsync-failure.json").exists())
        self.assertEqual([], list(receipt_dir.glob("*.tmp")))

    def test_receipt_is_private_sanitized_and_completed_only_after_cleanup(self):
        env = {"HOME": str(self.home), "PREFIX": smoke._TERMUX_PREFIX}
        output = _TTY()
        receipts: list[Path] = []

        def runner(command, **kwargs):
            receipt_dir = self.home / smoke._RECEIPT_DIRECTORY
            files = list(receipt_dir.glob("*.json"))
            self.assertEqual(1, len(files))
            payload = json.loads(files[0].read_text())
            self.assertEqual("in_progress", payload["status"])
            self.assertNotIn("token", files[0].read_text().lower())
            receipts.append(files[0])
            return subprocess.CompletedProcess(command, 0)

        with mock.patch.object(smoke, "_TERMUX_HOME", self.home):
            result = smoke.main(
                environment=env, stdin=_TTY(), stdout=output, runner=runner,
            )
        self.assertEqual(0, result)
        payload = __import__("json").loads(receipts[0].read_text())
        self.assertEqual("completed", payload["status"])
        self.assertTrue(payload["temporary_home_removed"])
        self.assertEqual(0o600, receipts[0].stat().st_mode & 0o777)
        self.assertEqual(0o700, receipts[0].parent.stat().st_mode & 0o777)

    def test_interrupted_child_leaves_durable_in_doubt_receipt_and_temp_home(self):
        env = {"HOME": str(self.home), "PREFIX": smoke._TERMUX_PREFIX}
        output = _TTY()
        temporary_homes: list[Path] = []

        def runner(command, **kwargs):
            temporary_homes.append(Path(kwargs["env"]["HOME"]))
            raise KeyboardInterrupt()

        with mock.patch.object(smoke, "_TERMUX_HOME", self.home):
            result = smoke.main(
                environment=env, stdin=_TTY(), stdout=output, runner=runner,
            )
        self.assertEqual(130, result)
        self.assertTrue(temporary_homes[0].exists())
        receipt_files = list((self.home / smoke._RECEIPT_DIRECTORY).glob("*.json"))
        self.assertEqual(1, len(receipt_files))
        payload = __import__("json").loads(receipt_files[0].read_text())
        self.assertEqual("in_doubt", payload["status"])
        smoke._cleanup_temporary_home(self.home, temporary_homes[0], uid=os.getuid())

    def test_receipt_creation_failure_prevents_cli_invocation(self):
        env = {"HOME": str(self.home), "PREFIX": smoke._TERMUX_PREFIX}
        with mock.patch.object(smoke, "_TERMUX_HOME", self.home), mock.patch.object(
            smoke, "_write_attempt_receipt", side_effect=OSError("synthetic receipt failure")
        ):
            result = smoke.main(
                environment=env, stdin=_TTY(), stdout=_TTY(),
                runner=lambda *args, **kwargs: self.fail("CLI must not run without durable receipt"),
            )
        self.assertEqual(2, result)
        self.assertEqual([], list(self.home.glob(".tab-v1a-smoke-*")))

    def test_abrupt_wrapper_exit_leaves_in_progress_receipt_and_temporary_home(self):
        env = {"HOME": str(self.home), "PREFIX": smoke._TERMUX_PREFIX}
        temporary_homes: list[Path] = []

        def runner(command, **kwargs):
            temporary_homes.append(Path(kwargs["env"]["HOME"]))
            raise SystemExit(137)

        with mock.patch.object(smoke, "_TERMUX_HOME", self.home):
            with self.assertRaises(SystemExit):
                smoke.main(
                    environment=env, stdin=_TTY(), stdout=_TTY(), runner=runner,
                )
        self.assertTrue(temporary_homes[0].exists())
        receipt_files = list((self.home / smoke._RECEIPT_DIRECTORY).glob("*.json"))
        self.assertEqual(1, len(receipt_files))
        self.assertEqual("in_progress", json.loads(receipt_files[0].read_text())["status"])
        smoke._cleanup_temporary_home(self.home, temporary_homes[0], uid=os.getuid())

    def test_final_receipt_failure_never_reports_completed(self):
        env = {"HOME": str(self.home), "PREFIX": smoke._TERMUX_PREFIX}
        output = _TTY()
        temporary_homes: list[Path] = []
        real_write = smoke._write_attempt_receipt

        def write_receipt(*args, create, **kwargs):
            if not create:
                raise OSError("synthetic final receipt failure")
            return real_write(*args, create=create, **kwargs)

        def runner(command, **kwargs):
            temporary_homes.append(Path(kwargs["env"]["HOME"]))
            return subprocess.CompletedProcess(command, 0)

        with mock.patch.object(smoke, "_TERMUX_HOME", self.home), mock.patch.object(
            smoke, "_write_attempt_receipt", side_effect=write_receipt
        ):
            result = smoke.main(
                environment=env, stdin=_TTY(), stdout=output, runner=runner,
            )
        self.assertEqual(1, result)
        self.assertFalse(temporary_homes[0].exists())
        receipt_files = list((self.home / smoke._RECEIPT_DIRECTORY).glob("*.json"))
        self.assertEqual(1, len(receipt_files))
        self.assertEqual("in_progress", json.loads(receipt_files[0].read_text())["status"])
        self.assertIn("IN_DOUBT", output.getvalue())

    def test_receipt_directory_fsync_failure_is_reported_as_in_doubt(self):
        env = {"HOME": str(self.home), "PREFIX": smoke._TERMUX_PREFIX}
        output = _TTY()
        real_fsync = os.fsync
        directory_fsyncs = 0

        def fail_final_directory_fsync(fd):
            nonlocal directory_fsyncs
            if stat.S_ISDIR(os.fstat(fd).st_mode):
                directory_fsyncs += 1
                if directory_fsyncs == 2:
                    raise OSError("synthetic directory fsync failure")
            return real_fsync(fd)

        with mock.patch.object(smoke, "_TERMUX_HOME", self.home), mock.patch.object(
            smoke.os, "fsync", side_effect=fail_final_directory_fsync
        ):
            result = smoke.main(
                environment=env, stdin=_TTY(), stdout=output,
                runner=lambda command, **kwargs: subprocess.CompletedProcess(command, 0),
            )
        self.assertEqual(1, result)
        self.assertIn("treat the attempt as IN_DOUBT", output.getvalue())
        receipt_files = list((self.home / smoke._RECEIPT_DIRECTORY).glob("*.json"))
        self.assertEqual(1, len(receipt_files))
        # The atomic rename may already be visible even though directory
        # durability could not be confirmed; callers must trust the wrapper
        # outcome (IN_DOUBT), not infer success from the visible JSON alone.
        self.assertEqual("completed", json.loads(receipt_files[0].read_text())["status"])

    def test_main_nonzero_preserves_temporary_home_without_retry(self):
        env = {"HOME": str(self.home), "PREFIX": smoke._TERMUX_PREFIX}
        output = _TTY()
        created: list[Path] = []

        def runner(command, **kwargs):
            created.append(Path(kwargs["env"]["HOME"]))
            return subprocess.CompletedProcess(command, 1)

        with mock.patch.object(smoke, "_TERMUX_HOME", self.home):
            result = smoke.main(
                environment=env, stdin=_TTY(), stdout=output, runner=runner,
            )
        self.assertEqual(1, result)
        self.assertTrue(created[0].exists())
        self.assertIn("inspect before any retry", output.getvalue().lower())
        receipt_files = list((self.home / smoke._RECEIPT_DIRECTORY).glob("*.json"))
        self.assertEqual(1, len(receipt_files))
        self.assertEqual("in_doubt", json.loads(receipt_files[0].read_text())["status"])
        smoke._cleanup_temporary_home(self.home, created[0], uid=os.getuid())

    def test_main_rejects_caller_options_before_creating_temporary_home(self):
        env = {"HOME": str(self.home), "PREFIX": smoke._TERMUX_PREFIX}
        with mock.patch.object(smoke, "_TERMUX_HOME", self.home), mock.patch.object(
            smoke.tempfile, "mkdtemp"
        ) as make_temp:
            result = smoke.main(
                argv=["--publish-receipt"], environment=env,
                stdin=_TTY(), stdout=_TTY(),
                runner=lambda *args, **kwargs: self.fail("runner must not be invoked"),
            )
        self.assertEqual(2, result)
        make_temp.assert_not_called()

    def test_main_rejects_non_tty_before_creating_temporary_home(self):
        env = {"HOME": str(self.home), "PREFIX": smoke._TERMUX_PREFIX}
        with mock.patch.object(smoke, "_TERMUX_HOME", self.home), mock.patch.object(
            smoke.tempfile, "mkdtemp"
        ) as make_temp:
            result = smoke.main(
                environment=env, stdin=io.StringIO(), stdout=_TTY(),
                runner=lambda *args, **kwargs: self.fail("runner must not be invoked"),
            )
        self.assertEqual(2, result)
        make_temp.assert_not_called()


if __name__ == "__main__":
    unittest.main()
