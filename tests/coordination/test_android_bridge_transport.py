import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from coordination.worker.android_bridge import (
    AndroidBridgeClient,
    AndroidBridgeProtocolError,
    AndroidBridgeTimeoutError,
    AndroidBridgeTransportError,
    PROTOCOL_VERSION,
)
from coordination.worker.android_bridge_transport import (
    TermuxActivityTransport,
    _ACTIVITY_ACTION,
    _ACTIVITY_COMPONENT,
    _AM_PATH,
    _run_bounded,
)



class FakeProcess:
    def __init__(self, command, returncode=0, *, stdout=b"Status: ok\n"):
        read_fd, write_fd = os.pipe()
        try:
            if stdout:
                os.write(write_fd, stdout)
        finally:
            os.close(write_fd)
        self.stdout = os.fdopen(read_fd, "rb", buffering=0)
        self.returncode = returncode

    def poll(self):
        return self.returncode

    def wait(self, timeout=None):
        return self.returncode

    def kill(self):
        self.returncode = -9


def make_request(operation="isolated_probe"):
    return {
        "protocol_version": PROTOCOL_VERSION,
        "request_id": "a" * 32,
        "nonce": "b" * 64,
        "operation": operation,
        "expires_at": int(time.time()) + 30,
    }


def write_private(path: Path, payload: bytes):
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        os.write(descriptor, payload)
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


class TermuxActivityTransportTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.home = Path(self.temporary.name)
        os.chmod(self.home, 0o700)
        self.boot_classpath_environment = patch.dict(os.environ, {
            "BOOTCLASSPATH": "/system/framework/core-oj.jar",
            "DEX2OATBOOTCLASSPATH": "/system/framework/core-oj.jar",
        })
        self.boot_classpath_environment.start()

    def tearDown(self):
        self.boot_classpath_environment.stop()
        self.temporary.cleanup()

    def _fake_success(self, command, **kwargs):
        self.assertEqual("/data/data/com.termux/files/usr/bin/am", _AM_PATH)
        self.assertEqual(_AM_PATH, command[0])
        self.assertEqual("start", command[1])
        self.assertIn("--user", command)
        self.assertIn("0", command)
        self.assertIn("-W", command)
        self.assertIn("-n", command)
        self.assertIn(_ACTIVITY_COMPONENT, command)
        self.assertEqual(
            "io.termoose.isolatedbridge.debug/io.termoose.isolatedbridge.TermuxRunCommandActivity",
            _ACTIVITY_COMPONENT,
        )
        self.assertIn("-a", command)
        self.assertIn(_ACTIVITY_ACTION, command)
        self.assertFalse(kwargs["shell"])
        self.assertEqual(subprocess.DEVNULL, kwargs["stdin"])
        self.assertEqual(subprocess.PIPE, kwargs["stdout"])
        self.assertEqual(subprocess.STDOUT, kwargs["stderr"])
        self.assertTrue(kwargs["close_fds"])
        self.assertTrue(kwargs["start_new_session"])
        self.assertEqual("/data/data/com.termux/files/usr/bin:/system/bin", kwargs["env"]["PATH"])
        # Preserve the Android boot classpaths required by ART/app_process.
        self.assertEqual(os.environ["BOOTCLASSPATH"], kwargs["env"]["BOOTCLASSPATH"])
        self.assertEqual(os.environ["DEX2OATBOOTCLASSPATH"], kwargs["env"]["DEX2OATBOOTCLASSPATH"])
        # Match TermuxAm wrapper: do not inherit linker overrides into app_process.
        self.assertNotIn("LD_LIBRARY_PATH", kwargs["env"])
        self.assertNotIn("LD_PRELOAD", kwargs["env"])

        def extra(name):
            index = command.index(name)
            return command[index + 1]

        request_id = extra("io.termoose.isolatedbridge.REQUEST_ID")
        nonce = extra("io.termoose.isolatedbridge.NONCE")
        operation = extra("io.termoose.isolatedbridge.OPERATION")
        result = (
            {"bridge_state": "ready"} if operation == "status"
            else {
                "isolated_uid": 99120,
                "isolated_pid": 31153,
                "service_protocol_version": PROTOCOL_VERSION,
            }
        )
        response = {
            "protocol_version": PROTOCOL_VERSION,
            "request_id": request_id,
            "nonce": nonce,
            "status": "ok",
            "result": result,
        }
        directory = self.home / ".cache/termoose/android-bridge/responses"
        write_private(directory / f"{request_id}.json", json.dumps(response).encode())
        return FakeProcess(command, 0, stdout=b"Status: ok\n")

    def test_exchange_launches_only_the_fixed_activity_and_reads_private_response(self):
        request = make_request()
        transport = TermuxActivityTransport(home=self.home)
        with patch("coordination.worker.android_bridge_transport.subprocess.Popen", side_effect=self._fake_success) as popen:
            response = transport.exchange(
                json.dumps(request).encode(), timeout_seconds=3.0
            )
        decoded = json.loads(response)
        self.assertEqual(request["request_id"], decoded["request_id"])
        self.assertEqual(request["nonce"], decoded["nonce"])
        self.assertEqual(1, popen.call_count)
        response_path = self.home / ".cache/termoose/android-bridge/responses" / f"{request['request_id']}.json"
        self.assertFalse(response_path.exists())

    def test_client_and_termux_activity_transport_complete_read_only_probe(self):
        transport = TermuxActivityTransport(home=self.home)
        with patch("coordination.worker.android_bridge_transport.subprocess.Popen", side_effect=self._fake_success) as popen:
            with patch("coordination.worker.android_bridge_transport._run_bounded", wraps=_run_bounded) as run:
                result = AndroidBridgeClient(transport, host_uid=10243).request("isolated_probe")
        self.assertEqual(10243, result.host_uid)
        self.assertEqual(99120, result.isolated_uid)
        self.assertEqual(31153, result.isolated_pid)
        self.assertEqual(1, popen.call_count)
        self.assertGreater(run.call_args.kwargs["timeout_seconds"], 10.0)
        self.assertLessEqual(run.call_args.kwargs["timeout_seconds"], 25.0)

    def test_missing_android_boot_classpath_is_rejected_before_launch(self):
        request = make_request()
        for variable in ("BOOTCLASSPATH", "DEX2OATBOOTCLASSPATH"):
            with self.subTest(variable=variable):
                with patch.dict(os.environ, {variable: ""}):
                    with patch("coordination.worker.android_bridge_transport.subprocess.Popen") as popen:
                        with self.assertRaisesRegex(AndroidBridgeTransportError, variable):
                            TermuxActivityTransport(home=self.home).exchange(
                                json.dumps(request).encode(), timeout_seconds=3.0
                            )
                    popen.assert_not_called()

    def test_invalid_operation_is_rejected_before_android_launch(self):
        request = make_request()
        request["operation"] = "execute"
        with patch("coordination.worker.android_bridge_transport.subprocess.Popen") as popen:
            with self.assertRaises(AndroidBridgeProtocolError):
                TermuxActivityTransport(home=self.home).exchange(
                    json.dumps(request).encode(), timeout_seconds=3.0
                )
        popen.assert_not_called()

    def test_invalid_request_fields_are_rejected(self):
        request = make_request()
        request["shell_command"] = "id"
        with patch("coordination.worker.android_bridge_transport.subprocess.Popen") as popen:
            with self.assertRaises(AndroidBridgeProtocolError):
                TermuxActivityTransport(home=self.home).exchange(
                    json.dumps(request).encode(), timeout_seconds=3.0
                )
        popen.assert_not_called()

    def test_expired_request_is_rejected_before_android_launch(self):
        request = make_request()
        request["expires_at"] = int(time.time()) - 1
        with patch("coordination.worker.android_bridge_transport.subprocess.Popen") as popen:
            with self.assertRaises(AndroidBridgeTimeoutError):
                TermuxActivityTransport(home=self.home).exchange(
                    json.dumps(request).encode(), timeout_seconds=3.0
                )
        popen.assert_not_called()

    def test_nonzero_activity_launch_reports_exit_code_and_diagnostic(self):
        completed = FakeProcess([], 7, stdout=b"denied")
        with patch("coordination.worker.android_bridge_transport.subprocess.Popen", return_value=completed):
            with self.assertRaisesRegex(AndroidBridgeTransportError, r"exit code 7.*denied"):
                TermuxActivityTransport(home=self.home).exchange(
                    json.dumps(make_request()).encode(), timeout_seconds=3.0
                )

    def test_nonzero_activity_launch_reports_exit_code_without_output(self):
        completed = FakeProcess([], 7, stdout=b"")
        with patch("coordination.worker.android_bridge_transport.subprocess.Popen", return_value=completed):
            with self.assertRaisesRegex(AndroidBridgeTransportError, r"exit code 7"):
                TermuxActivityTransport(home=self.home).exchange(
                    json.dumps(make_request()).encode(), timeout_seconds=3.0
                )

    def test_missing_activity_response_times_out_without_writer_marker(self):
        completed = FakeProcess([], 0, stdout=b"Status: ok")
        with patch("coordination.worker.android_bridge_transport.subprocess.Popen", return_value=completed):
            with self.assertRaisesRegex(AndroidBridgeTimeoutError, "no response-writer marker"):
                TermuxActivityTransport(home=self.home).exchange(
                    json.dumps(make_request()).encode(), timeout_seconds=0.05
                )

    def test_response_writer_marker_identifies_unpublished_response(self):
        request = make_request()

        def fake(command, **kwargs):
            directory = self.home / ".cache/termoose/android-bridge/responses"
            write_private(directory / f"{request['request_id']}.writer-started", b"payload_fsynced")
            return FakeProcess(command, 0, stdout=b"Status: ok")

        with patch("coordination.worker.android_bridge_transport.subprocess.Popen", side_effect=fake):
            with self.assertRaisesRegex(
                AndroidBridgeTimeoutError,
                "payload was written, but atomic publication did not complete",
            ):
                TermuxActivityTransport(home=self.home).exchange(
                    json.dumps(request).encode(), timeout_seconds=3.0
                )
        marker = self.home / ".cache/termoose/android-bridge/responses" / f"{request['request_id']}.writer-started"
        self.assertFalse(marker.exists())

    def test_response_writer_error_marker_reports_bounded_stage_and_errno(self):
        request = make_request()

        def fake(command, **kwargs):
            directory = self.home / ".cache/termoose/android-bridge/responses"
            write_private(
                directory / f"{request['request_id']}.writer-started",
                b"error:publish_link:FileExistsError:17",
            )
            return FakeProcess(command, 0, stdout=b"Status: ok")

        with patch("coordination.worker.android_bridge_transport.subprocess.Popen", side_effect=fake):
            with self.assertRaisesRegex(
                AndroidBridgeTimeoutError,
                r"failed at publish_link \(FileExistsError, errno 17\)",
            ):
                TermuxActivityTransport(home=self.home).exchange(
                    json.dumps(request).encode(), timeout_seconds=3.0
                )

    def test_symlink_response_is_rejected(self):
        request = make_request()
        outside = self.home / "outside.json"
        outside.write_text("{}", encoding="utf-8")
        os.chmod(outside, 0o600)

        def fake(command, **kwargs):
            directory = self.home / ".cache/termoose/android-bridge/responses"
            (directory / f"{request['request_id']}.json").symlink_to(outside)
            return FakeProcess(command, 0, stdout=b"Status: ok")

        with patch("coordination.worker.android_bridge_transport.subprocess.Popen", side_effect=fake):
            with self.assertRaises(AndroidBridgeTransportError):
                TermuxActivityTransport(home=self.home).exchange(
                    json.dumps(request).encode(), timeout_seconds=3.0
                )

    def test_oversized_response_file_is_rejected(self):
        request = make_request()

        def fake(command, **kwargs):
            directory = self.home / ".cache/termoose/android-bridge/responses"
            write_private(
                directory / f"{request['request_id']}.json",
                b"x" * 4097,
            )
            return FakeProcess(command, 0, stdout=b"Status: ok")

        with patch("coordination.worker.android_bridge_transport.subprocess.Popen", side_effect=fake):
            with self.assertRaises(AndroidBridgeTransportError):
                TermuxActivityTransport(home=self.home).exchange(
                    json.dumps(request).encode(), timeout_seconds=3.0
                )

    def test_non_private_response_file_is_rejected(self):
        request = make_request()

        def fake(command, **kwargs):
            directory = self.home / ".cache/termoose/android-bridge/responses"
            path = directory / f"{request['request_id']}.json"
            path.write_text("{}", encoding="utf-8")
            os.chmod(path, 0o644)
            return FakeProcess(command, 0, stdout=b"Status: ok")

        with patch("coordination.worker.android_bridge_transport.subprocess.Popen", side_effect=fake):
            with self.assertRaises(AndroidBridgeTransportError):
                TermuxActivityTransport(home=self.home).exchange(
                    json.dumps(request).encode(), timeout_seconds=3.0
                )

    def test_transport_lock_rejects_concurrent_request(self):
        bridge = self.home / ".cache/termoose/android-bridge"
        bridge.mkdir(mode=0o700, parents=True)
        lock_path = bridge / ".transport.lock"
        fd = os.open(lock_path, os.O_RDWR | os.O_CREAT, 0o600)
        try:
            import fcntl
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with patch("coordination.worker.android_bridge_transport.subprocess.Popen") as popen:
                with self.assertRaises(AndroidBridgeTransportError):
                    TermuxActivityTransport(home=self.home).exchange(
                        json.dumps(make_request()).encode(), timeout_seconds=3.0
                    )
            popen.assert_not_called()
        finally:
            os.close(fd)

    def test_symlink_home_is_rejected(self):
        link = self.home.parent / (self.home.name + "-link")
        link.symlink_to(self.home, target_is_directory=True)
        try:
            with self.assertRaises(ValueError):
                TermuxActivityTransport(home=link)
        finally:
            link.unlink()

    def test_bounded_launcher_accepts_output_at_the_exact_limit(self):
        command = [
            sys.executable,
            "-c",
            "import os; os.write(1, b'x' * 8192)",
        ]
        completed = _run_bounded(
            command, timeout_seconds=3.0, env=os.environ.copy()
        )
        self.assertEqual(0, completed.returncode)
        self.assertEqual(8192, len(completed.stdout))

    def test_bounded_launcher_rejects_output_over_the_limit_during_capture(self):
        command = [
            sys.executable,
            "-c",
            "import os; os.write(1, b'x' * 10000000)",
        ]
        with self.assertRaisesRegex(
            AndroidBridgeTransportError,
            "launcher output exceeds the limit",
        ):
            _run_bounded(command, timeout_seconds=3.0, env=os.environ.copy())

    def test_bounded_launcher_timeout_terminates_a_silent_process(self):
        command = [sys.executable, "-c", "import time; time.sleep(30)"]
        with self.assertRaises(subprocess.TimeoutExpired):
            _run_bounded(command, timeout_seconds=0.05, env=os.environ.copy())

    def test_bounded_launcher_timeout_terminates_descendants_holding_stdout(self):
        ready = self.home / "launcher-child-ready"
        survived = self.home / "launcher-child-survived"
        child_script = (
            "import time; from pathlib import Path; "
            f"Path({str(ready)!r}).write_text('ready', encoding='utf-8'); "
            "time.sleep(1.5); "
            f"Path({str(survived)!r}).write_text('survived', encoding='utf-8')"
        )
        parent_script = (
            "import subprocess, sys, time; from pathlib import Path\\n"
            f"ready = Path({str(ready)!r})\\n"
            f"subprocess.Popen([sys.executable, '-c', {child_script!r}])\\n"
            "deadline = time.monotonic() + 0.75\\n"
            "while not ready.exists() and time.monotonic() < deadline:\\n"
            "    time.sleep(0.01)\\n"
            "time.sleep(30)\\n"
        )
        command = [sys.executable, "-c", parent_script]
        with self.assertRaises(subprocess.TimeoutExpired):
            _run_bounded(command, timeout_seconds=1.0, env=os.environ.copy())
        self.assertTrue(ready.exists(), "descendant did not start before timeout")
        time.sleep(1.0)
        self.assertFalse(survived.exists(), "descendant outlived launcher timeout")


if __name__ == "__main__":
    unittest.main()
