"""Termux foreground-Activity transport for the read-only Android bridge.

This transport starts one explicit exported companion Activity and waits for
its bounded response file under the Termux user's private HOME. It never uses
a shell, accepts no arbitrary command/path, and is intended for foreground
Termux sessions only.
"""
from __future__ import annotations

import fcntl
import os
from pathlib import Path
import re
import selectors
import signal
import stat
import subprocess
import time
from .android_bridge import (
    AndroidBridgeProtocolError,
    AndroidBridgeTimeoutError,
    AndroidBridgeTransportError,
    MAX_REQUEST_BYTES,
    MAX_RESPONSE_BYTES,
    PROTOCOL_VERSION,
    _decode_object,
    _exact_keys,
)


_TERMUX_PREFIX = "/data/data/com.termux/files/usr"
_AM_PATH = f"{_TERMUX_PREFIX}/bin/am"
_ACTIVITY_COMPONENT = "io.termoose.isolatedbridge.debug/io.termoose.isolatedbridge.TermuxRunCommandActivity"
_ACTIVITY_ACTION = "io.termoose.isolatedbridge.BRIDGE_REQUEST"
_EXTRA_REQUEST_ID = "io.termoose.isolatedbridge.REQUEST_ID"
_EXTRA_NONCE = "io.termoose.isolatedbridge.NONCE"
_EXTRA_OPERATION = "io.termoose.isolatedbridge.OPERATION"
_EXTRA_EXPIRES_AT = "io.termoose.isolatedbridge.EXPIRES_AT"
_ALLOWED_OPERATIONS = frozenset({"status", "isolated_probe"})
_REQUEST_ID = re.compile(r"^[0-9a-f]{32}$")
_NONCE = re.compile(r"^[0-9a-f]{64}$")
_MAX_AM_OUTPUT_BYTES = 8192
_WRITER_ERROR = re.compile(rb"^error:(temporary_create|payload_write|publish_link|temporary_cleanup):([A-Za-z][A-Za-z0-9_]{0,40}):([0-9]{1,6})$")


def _run_bounded(
    command: list[str], *, timeout_seconds: float, env: dict[str, str]
) -> subprocess.CompletedProcess:
    """Capture launcher output incrementally and stop at the configured cap."""
    deadline = time.monotonic() + float(timeout_seconds)
    try:
        process = subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            close_fds=True,
            shell=False,
            start_new_session=True,
            env=env,
        )
    except OSError as exc:
        raise AndroidBridgeTransportError("Android Activity could not be launched") from exc

    output = bytearray()
    selector = selectors.DefaultSelector()
    try:
        stream = process.stdout
        if stream is None:
            raise AndroidBridgeTransportError("Android Activity launcher output is unavailable")
        os.set_blocking(stream.fileno(), False)
        selector.register(stream, selectors.EVENT_READ)

        while selector.get_map():
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise subprocess.TimeoutExpired(command, timeout_seconds)
            events = selector.select(remaining)
            if not events:
                raise subprocess.TimeoutExpired(command, timeout_seconds)
            for key, _ in events:
                capacity = _MAX_AM_OUTPUT_BYTES + 1 - len(output)
                chunk = os.read(key.fd, min(4096, capacity))
                if not chunk:
                    selector.unregister(key.fileobj)
                    continue
                output.extend(chunk)
                if len(output) > _MAX_AM_OUTPUT_BYTES:
                    raise AndroidBridgeTransportError(
                        "Android Activity launcher output exceeds the limit"
                    )

        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise subprocess.TimeoutExpired(command, timeout_seconds)
        try:
            returncode = process.wait(timeout=remaining)
        except subprocess.TimeoutExpired as exc:
            raise subprocess.TimeoutExpired(command, timeout_seconds) from exc
        return subprocess.CompletedProcess(command, returncode, stdout=bytes(output))
    except BaseException:
        # The launcher may leave descendants holding the pipe open. Give it a
        # dedicated session so timeout/overflow cleanup can terminate the full
        # process group rather than only the direct Popen child.
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except (AttributeError, OSError):
            try:
                if process.poll() is None:
                    process.kill()
            except OSError:
                pass
        try:
            process.wait(timeout=1.0)
        except (OSError, subprocess.TimeoutExpired):
            pass
        raise
    finally:
        selector.close()
        if process.stdout is not None:
            process.stdout.close()


def _private_directory(path: Path, *, uid: int, private: bool) -> None:
    try:
        path.mkdir(mode=0o700)
    except FileExistsError:
        pass
    except OSError as exc:
        raise AndroidBridgeTransportError("bridge IPC directory is unavailable") from exc
    try:
        info = path.lstat()
    except OSError as exc:
        raise AndroidBridgeTransportError("bridge IPC directory cannot be inspected") from exc
    if (not path.is_absolute() or not path.is_dir() or path.is_symlink()
            or info.st_uid != uid or info.st_mode & 0o022
            or (private and info.st_mode & 0o077)):
        raise AndroidBridgeTransportError("bridge IPC directory is not private and user-owned")


def _read_response(path: Path, *, uid: int) -> bytes:
    try:
        before = path.lstat()
    except FileNotFoundError:
        raise
    except OSError as exc:
        raise AndroidBridgeTransportError("bridge response cannot be inspected") from exc
    if (path.is_symlink() or not path.is_file() or before.st_uid != uid
            or before.st_mode & 0o077 or before.st_size > MAX_RESPONSE_BYTES):
        raise AndroidBridgeTransportError("bridge response file is not a bounded private regular file")

    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(path, flags)
    except OSError as exc:
        raise AndroidBridgeTransportError("bridge response could not be opened safely") from exc
    try:
        opened = os.fstat(descriptor)
        if (not stat.S_ISREG(opened.st_mode) or opened.st_dev != before.st_dev
                or opened.st_ino != before.st_ino or opened.st_uid != uid
                or opened.st_size > MAX_RESPONSE_BYTES):
            raise AndroidBridgeTransportError("bridge response changed while opening")
        chunks = bytearray()
        while len(chunks) <= MAX_RESPONSE_BYTES:
            chunk = os.read(descriptor, min(1024, MAX_RESPONSE_BYTES + 1 - len(chunks)))
            if not chunk:
                break
            chunks.extend(chunk)
        if len(chunks) > MAX_RESPONSE_BYTES:
            raise AndroidBridgeProtocolError("bridge response exceeds the size limit")
    finally:
        os.close(descriptor)

    try:
        current = path.lstat()
        if (current.st_dev, current.st_ino) == (before.st_dev, before.st_ino):
            path.unlink()
    except FileNotFoundError:
        pass
    except OSError as exc:
        raise AndroidBridgeTransportError("bridge response cleanup failed") from exc
    return bytes(chunks)


class TermuxActivityTransport:
    """Invoke only the companion's explicit read-only Activity request action."""

    def __init__(self, *, home: str | Path | None = None) -> None:
        raw_home = Path(home) if home is not None else Path(os.environ.get("HOME", ""))
        if not raw_home.is_absolute():
            raise ValueError("Termux HOME must be an absolute path")
        try:
            home_info = raw_home.lstat()
            resolved_home = raw_home.resolve(strict=True)
        except OSError as exc:
            raise ValueError("Termux HOME is unavailable") from exc
        if (raw_home.is_symlink() or not raw_home.is_dir()
                or home_info.st_uid != os.getuid()
                or home_info.st_mode & 0o022):
            raise ValueError("Termux HOME must be a real user-owned directory")
        self._home = resolved_home

    def _environment(self) -> dict[str, str]:
        required_boot_classpaths = ("BOOTCLASSPATH", "DEX2OATBOOTCLASSPATH")
        missing = [key for key in required_boot_classpaths if not os.environ.get(key)]
        if missing:
            names = ", ".join(missing)
            raise AndroidBridgeTransportError(
                f"Termux app_process environment is missing required Android variables: {names}"
            )
        allowed = (
            "ANDROID_ROOT", "ANDROID_DATA", "ANDROID_STORAGE", "ANDROID_ART_ROOT",
            "ANDROID_I18N_ROOT", "ANDROID_TZDATA_ROOT", "ANDROID_RUNTIME_ROOT",
            "BOOTCLASSPATH", "DEX2OATBOOTCLASSPATH",
            "TMPDIR", "LANG", "LC_ALL", "TERM",
        )
        environment = {key: os.environ[key] for key in allowed if key in os.environ}
        environment.update({
            "HOME": str(self._home),
            "PREFIX": _TERMUX_PREFIX,
            "PATH": f"{_TERMUX_PREFIX}/bin:/system/bin",
        })
        return environment

    def exchange(self, request: bytes, *, timeout_seconds: float) -> bytes:
        if (isinstance(timeout_seconds, bool) or not isinstance(timeout_seconds, (int, float))
                or not 0 < timeout_seconds <= 25):
            raise ValueError("timeout_seconds must be in the range (0, 25]")
        message = _decode_object(request, maximum=MAX_REQUEST_BYTES)
        _exact_keys(
            message,
            {"protocol_version", "request_id", "nonce", "operation", "expires_at"},
            "request",
        )
        if type(message["protocol_version"]) is not int or message["protocol_version"] != PROTOCOL_VERSION:
            raise AndroidBridgeProtocolError("unsupported bridge request version")
        request_id = message["request_id"]
        nonce = message["nonce"]
        operation = message["operation"]
        expires_at = message["expires_at"]
        if (not isinstance(request_id, str) or not _REQUEST_ID.fullmatch(request_id)
                or not isinstance(nonce, str) or not _NONCE.fullmatch(nonce)
                or not isinstance(operation, str) or operation not in _ALLOWED_OPERATIONS
                or type(expires_at) is not int):
            raise AndroidBridgeProtocolError("bridge request fields are invalid")
        now = int(time.time())
        if expires_at <= now or expires_at > now + 30:
            raise AndroidBridgeTimeoutError("bridge request is expired or has an invalid lifetime")

        uid = os.getuid()
        cache = self._home / ".cache"
        termoose = cache / "termoose"
        bridge = termoose / "android-bridge"
        responses = bridge / "responses"
        _private_directory(cache, uid=uid, private=False)
        _private_directory(termoose, uid=uid, private=False)
        _private_directory(bridge, uid=uid, private=True)
        _private_directory(responses, uid=uid, private=True)

        lock_path = bridge / ".transport.lock"
        try:
            lock_fd = os.open(
                lock_path,
                os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0),
                0o600,
            )
        except OSError as exc:
            raise AndroidBridgeTransportError("bridge transport lock is unavailable") from exc
        response_path = responses / f"{request_id}.json"
        writer_marker_path = responses / f"{request_id}.writer-started"
        try:
            lock_info = os.fstat(lock_fd)
            if (not stat.S_ISREG(lock_info.st_mode) or lock_info.st_uid != uid
                    or lock_info.st_mode & 0o077):
                raise AndroidBridgeTransportError("bridge transport lock is not private")
            try:
                fcntl.flock(lock_fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise AndroidBridgeTransportError("another Android bridge request is active") from exc
            try:
                response_path.lstat()
            except FileNotFoundError:
                pass
            else:
                raise AndroidBridgeTransportError("a response for this request ID already exists")
            try:
                writer_marker_path.lstat()
            except FileNotFoundError:
                pass
            else:
                raise AndroidBridgeTransportError("a response-writer marker for this request ID already exists")

            command = [
                _AM_PATH, "start", "--user", "0", "-W",
                "-n", _ACTIVITY_COMPONENT,
                "-a", _ACTIVITY_ACTION,
                "--es", _EXTRA_REQUEST_ID, request_id,
                "--es", _EXTRA_NONCE, nonce,
                "--es", _EXTRA_OPERATION, operation,
                "--ei", _EXTRA_EXPIRES_AT, str(expires_at),
            ]
            deadline = time.monotonic() + float(timeout_seconds)
            remaining = deadline - time.monotonic()
            try:
                completed = _run_bounded(
                    command,
                    timeout_seconds=remaining,
                    env=self._environment(),
                )
            except subprocess.TimeoutExpired as exc:
                raise AndroidBridgeTimeoutError("Android Activity launch timed out") from exc
            except OSError as exc:
                raise AndroidBridgeTransportError("Android Activity could not be launched") from exc
            output = completed.stdout or b""
            if len(output) > _MAX_AM_OUTPUT_BYTES:
                raise AndroidBridgeTransportError("Android Activity launcher output exceeds the limit")
            if completed.returncode != 0:
                detail = output.decode("utf-8", errors="replace").replace(chr(0), "")[:1000].strip()
                message = f"Android Activity launch failed (exit code {completed.returncode})"
                if detail:
                    message = f"{message}: {detail}"
                raise AndroidBridgeTransportError(message)

            while True:
                try:
                    return _read_response(response_path, uid=uid)
                except FileNotFoundError:
                    pass
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    try:
                        marker = _read_response(writer_marker_path, uid=uid)
                    except FileNotFoundError:
                        stage = "no response-writer marker was published"
                    else:
                        if marker == b"writer_started":
                            stage = "response writer started but did not reach temporary-file creation"
                        elif marker == b"temporary_created":
                            stage = "response writer created its temporary file but did not finish writing it"
                        elif marker == b"payload_fsynced":
                            stage = "response payload was written, but atomic publication did not complete"
                        elif marker == b"response_published":
                            stage = "response was published but was not visible to the transport"
                        else:
                            error_match = _WRITER_ERROR.fullmatch(marker)
                            if error_match is None:
                                raise AndroidBridgeProtocolError("response-writer marker is invalid")
                            failed_stage, error_type, error_number = error_match.groups()
                            stage = (
                                f"response writer failed at {failed_stage.decode('ascii')} "
                                f"({error_type.decode('ascii')}, errno {error_number.decode('ascii')})"
                            )
                    raise AndroidBridgeTimeoutError(f"Android bridge response timed out: {stage}")
                time.sleep(min(0.05, remaining))
        finally:
            os.close(lock_fd)
