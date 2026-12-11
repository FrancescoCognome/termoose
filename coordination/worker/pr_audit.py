"""Run the trusted installed TAB auditor against an untrusted PR worktree.

The auditor is loaded from a separately pinned local installation, never from
the PR checkout. PR source files are inspected as data and are not imported.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import selectors
import signal
import stat
import subprocess
import sys
import time
from typing import Any


_MAX_AUDIT_OUTPUT = 2 * 1024 * 1024
_READ_CHUNK = 64 * 1024


class PrAuditError(RuntimeError):
    """Trusted read-only audit could not complete safely."""


@dataclass(frozen=True)
class PrAuditResult:
    status: str
    exit_code: int
    duration_ms: int
    output_bytes: int
    report: dict[str, Any] | None
    error: str | None = None


def _verify_private_directory(path: Path, *, owner_uid: int) -> None:
    try:
        info = path.lstat()
    except OSError as exc:
        raise PrAuditError("trusted auditor directory is unavailable") from exc
    if (not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode)
            or info.st_uid != owner_uid or info.st_mode & 0o077):
        raise PrAuditError("trusted auditor directory failed owner, type or mode checks")


def _terminate_process_group(process: subprocess.Popen[bytes]) -> None:
    if process.poll() is not None:
        return
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    try:
        process.wait(timeout=1)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            pass


def run_trusted_readonly_audit(
    *,
    worktree: str | Path,
    trusted_auditor_root: str | Path,
    timeout_seconds: int = 300,
    max_output_bytes: int = _MAX_AUDIT_OUTPUT,
    python_executable: str | None = None,
) -> PrAuditResult:
    """Run the pinned auditor module, with bounded output/time and no PR code execution."""
    repo_path = Path(worktree).expanduser()
    trusted_root = Path(trusted_auditor_root).expanduser()
    if not repo_path.is_absolute() or not trusted_root.is_absolute():
        raise PrAuditError("worktree and trusted auditor paths must be absolute")
    if type(timeout_seconds) is not int or not 1 <= timeout_seconds <= 600:
        raise PrAuditError("timeout_seconds must be in 1..600")
    if type(max_output_bytes) is not int or not 1024 <= max_output_bytes <= _MAX_AUDIT_OUTPUT:
        raise PrAuditError("max_output_bytes must be in 1024..2 MiB")
    if python_executable is not None and (
        not isinstance(python_executable, str) or not Path(python_executable).is_absolute()
    ):
        raise PrAuditError("python_executable must be an absolute interpreter path")

    uid = os.getuid()
    _verify_private_directory(trusted_root, owner_uid=uid)
    _verify_private_directory(repo_path, owner_uid=uid)
    module_path = trusted_root / "coordination" / "worker" / "readonly_auditor.py"
    for parent in (trusted_root / "coordination", trusted_root / "coordination" / "worker"):
        _verify_private_directory(parent, owner_uid=uid)
    try:
        module_info = module_path.lstat()
    except OSError as exc:
        raise PrAuditError("trusted auditor module is unavailable") from exc
    if (not stat.S_ISREG(module_info.st_mode) or stat.S_ISLNK(module_info.st_mode)
            or module_info.st_uid != uid or module_info.st_mode & 0o077
            or module_info.st_size < 1 or module_info.st_size > 512 * 1024):
        raise PrAuditError("trusted auditor module failed private-file validation")

    interpreter = python_executable or sys.executable
    bootstrap = (
        "import runpy,sys;"
        "trusted_root=sys.argv[1];repo_path=sys.argv[2];"
        "sys.path.insert(0,trusted_root);"
        "sys.argv=['readonly_auditor','--repo',repo_path];"
        "runpy.run_module('coordination.worker.readonly_auditor',run_name='__main__')"
    )
    command = [interpreter, "-I", "-c", bootstrap, str(trusted_root), str(repo_path)]
    env = {"HOME": os.environ.get("HOME", str(trusted_root.parent)),
           "GIT_TERMINAL_PROMPT": "0", "GIT_OPTIONAL_LOCKS": "0",
           "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
           "PYTHONDONTWRITEBYTECODE": "1", "PYTHONNOUSERSITE": "1"}
    for key in ("PATH", "TMPDIR", "LANG", "LC_ALL"):
        value = os.environ.get(key)
        if value:
            env[key] = value

    started = time.monotonic()
    try:
        process = subprocess.Popen(
            command,
            cwd=trusted_root,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            close_fds=True,
            start_new_session=True,
        )
    except OSError:
        return PrAuditResult(
            status="blocked", exit_code=2, duration_ms=0, output_bytes=0,
            report=None, error="trusted auditor process could not be started",
        )

    assert process.stdout is not None
    selector = selectors.DefaultSelector()
    os.set_blocking(process.stdout.fileno(), False)
    selector.register(process.stdout, selectors.EVENT_READ)
    chunks: list[bytes] = []
    output_size = 0
    blocked_reason: str | None = None
    eof = False

    try:
        deadline = started + timeout_seconds
        while not eof:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                blocked_reason = "trusted auditor timed out"
                break
            events = selector.select(min(remaining, 0.25))
            if not events and process.poll() is not None:
                # A child retaining stdout is not allowed to keep the worker alive.
                if time.monotonic() + 0.25 >= deadline:
                    blocked_reason = "trusted auditor output stream did not close"
                    break
            for key, _ in events:
                try:
                    chunk = os.read(key.fileobj.fileno(), _READ_CHUNK)
                except BlockingIOError:
                    continue
                if not chunk:
                    selector.unregister(key.fileobj)
                    eof = True
                    break
                output_size += len(chunk)
                if output_size > max_output_bytes:
                    blocked_reason = "trusted auditor output exceeded the local limit"
                    break
                chunks.append(chunk)
            if blocked_reason:
                break
    finally:
        selector.close()

    if blocked_reason:
        _terminate_process_group(process)
        return PrAuditResult(
            status="blocked", exit_code=2,
            duration_ms=int((time.monotonic() - started) * 1000),
            output_bytes=output_size, report=None, error=blocked_reason,
        )

    try:
        exit_code = process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        _terminate_process_group(process)
        return PrAuditResult(
            status="blocked", exit_code=2,
            duration_ms=int((time.monotonic() - started) * 1000),
            output_bytes=output_size, report=None,
            error="trusted auditor process did not terminate",
        )

    raw = b"".join(chunks)
    try:
        report = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return PrAuditResult(
            status="blocked", exit_code=2,
            duration_ms=int((time.monotonic() - started) * 1000),
            output_bytes=output_size, report=None,
            error="trusted auditor returned invalid bounded JSON",
        )
    if not isinstance(report, dict) or report.get("schema") != "TAB-repository-audit-v1":
        return PrAuditResult(
            status="blocked", exit_code=2,
            duration_ms=int((time.monotonic() - started) * 1000),
            output_bytes=output_size, report=None,
            error="trusted auditor returned an unexpected report schema",
        )
    return PrAuditResult(
        status="completed",
        exit_code=exit_code,
        duration_ms=int((time.monotonic() - started) * 1000),
        output_bytes=output_size,
        report=report,
    )
