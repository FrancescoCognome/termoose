"""Run the trusted installed TAB auditor against an untrusted PR worktree.

The auditor is loaded from a separately pinned local installation, never from
the PR checkout. PR source files are inspected as data and are not imported.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import resource
import selectors
import signal
import stat
import subprocess
import sys
import time
from typing import Any

from .audit_report_store import ReportStoreError, save_report


_MAX_AUDIT_OUTPUT = 2 * 1024 * 1024

_AUDITOR_CPU_SECONDS = 300
_AUDITOR_ADDRESS_SPACE = 1024 * 1024 * 1024
_AUDITOR_FILE_SIZE = 2 * 1024 * 1024
_AUDITOR_NOFILE = 64
_GIT_CHECK_CPU_SECONDS = 30
_GIT_CHECK_ADDRESS_SPACE = 512 * 1024 * 1024
_GIT_CHECK_FILE_SIZE = 1024 * 1024
_GIT_CHECK_NOFILE = 32


def _lower_resource_limit(kind: int, maximum: int) -> None:
    soft, hard = resource.getrlimit(kind)
    new_hard = maximum if hard == resource.RLIM_INFINITY else min(hard, maximum)
    new_soft = maximum if soft == resource.RLIM_INFINITY else min(soft, maximum)
    resource.setrlimit(kind, (min(new_soft, new_hard), new_hard))


def _apply_auditor_limits() -> None:
    _lower_resource_limit(resource.RLIMIT_CPU, _AUDITOR_CPU_SECONDS)
    _lower_resource_limit(resource.RLIMIT_FSIZE, _AUDITOR_FILE_SIZE)
    _lower_resource_limit(resource.RLIMIT_NOFILE, _AUDITOR_NOFILE)
    if hasattr(resource, "RLIMIT_CORE"):
        _lower_resource_limit(resource.RLIMIT_CORE, 0)
    # Android Bionic may abort while mapping CFI shadow memory when RLIMIT_AS
    # is constrained. Keep every other process limit and retain RLIMIT_AS elsewhere.
    if sys.platform != "android":
        if not hasattr(resource, "RLIMIT_AS"):
            raise OSError("address-space resource limit is unavailable")
        _lower_resource_limit(resource.RLIMIT_AS, _AUDITOR_ADDRESS_SPACE)


def _apply_git_check_limits() -> None:
    _lower_resource_limit(resource.RLIMIT_CPU, _GIT_CHECK_CPU_SECONDS)
    _lower_resource_limit(resource.RLIMIT_FSIZE, _GIT_CHECK_FILE_SIZE)
    _lower_resource_limit(resource.RLIMIT_NOFILE, _GIT_CHECK_NOFILE)
    if hasattr(resource, "RLIMIT_CORE"):
        _lower_resource_limit(resource.RLIMIT_CORE, 0)
    # Match the narrowly scoped Android Bionic exception used by trusted Git
    # version probing; do not remove the cap on non-Android platforms.
    if sys.platform != "android":
        if not hasattr(resource, "RLIMIT_AS"):
            raise OSError("address-space resource limit is unavailable")
        _lower_resource_limit(resource.RLIMIT_AS, _GIT_CHECK_ADDRESS_SPACE)
_READ_CHUNK = 64 * 1024

_EXPECTED_EXIT_CODES = {
    "audit": {"passed": 0, "findings": 1, "blocked": 2},
    "doctor": {"passed": 0, "findings": 2, "blocked": 2},
    "self-test": {"passed": 0, "findings": 2, "blocked": 2},
}


def report_exit_code_matches(operation: str, report_status: str | None, exit_code: int) -> bool:
    """Return whether a trusted report status has its required process exit code."""
    expected = _EXPECTED_EXIT_CODES.get(operation, {}).get(report_status)
    return type(exit_code) is int and expected is not None and exit_code == expected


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


@dataclass(frozen=True)
class AuditorPreflightResult:
    status: str
    doctor: PrAuditResult
    self_test: PrAuditResult


def _verify_private_directory(path: Path, *, owner_uid: int) -> None:
    try:
        info = path.lstat()
    except OSError as exc:
        raise PrAuditError("trusted auditor directory is unavailable") from exc
    if (not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode)
            or info.st_uid != owner_uid or info.st_mode & 0o077):
        raise PrAuditError("trusted auditor directory failed owner, type or mode checks")


def _verify_home_chain(path: Path, *, home: Path, required_parent: Path, owner_uid: int) -> None:
    try:
        path.relative_to(required_parent)
        required_parent.relative_to(home)
    except ValueError as exc:
        raise PrAuditError("audit paths are outside their fixed private HOME locations") from exc
    current = home
    _verify_private_directory(current, owner_uid=owner_uid)
    relative = required_parent.relative_to(home)
    for part in relative.parts:
        current = current / part
        _verify_private_directory(current, owner_uid=owner_uid)
    _verify_private_directory(path, owner_uid=owner_uid)


def _verify_trusted_package(root: Path, *, owner_uid: int) -> Path:
    coordination = root / "coordination"
    worker = coordination / "worker"
    _verify_private_directory(coordination, owner_uid=owner_uid)
    _verify_private_directory(worker, owner_uid=owner_uid)
    try:
        with os.scandir(coordination) as iterator:
            coordination_names = {entry.name for entry in iterator}
    except OSError as exc:
        raise PrAuditError("trusted coordination package could not be enumerated") from exc
    if not coordination_names.issubset({"worker", "__init__.py", "__pycache__"}) or "worker" not in coordination_names:
        raise PrAuditError("trusted coordination package contains unexpected entries")
    if "__pycache__" in coordination_names:
        _verify_private_directory(coordination / "__pycache__", owner_uid=owner_uid)
    total_bytes = 0
    file_count = 0
    package_files = [worker / "__init__.py"]
    optional_coordination_init = coordination / "__init__.py"
    if optional_coordination_init.exists() or optional_coordination_init.is_symlink():
        package_files.append(optional_coordination_init)
    for package_file in package_files:
        try:
            info = package_file.lstat()
        except OSError as exc:
            raise PrAuditError("trusted auditor package initializer is unavailable") from exc
        if (not stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode)
                or info.st_uid != owner_uid or info.st_mode & 0o077
                or info.st_nlink != 1 or info.st_size > 64 * 1024):
            raise PrAuditError("trusted auditor package initializer failed validation")
        total_bytes += info.st_size
        file_count += 1

    try:
        entries = []
        with os.scandir(worker) as iterator:
            for entry in iterator:
                entries.append(entry)
                if len(entries) > 100:
                    raise PrAuditError("trusted auditor package exceeded the module-count limit")
    except OSError as exc:
        raise PrAuditError("trusted auditor package could not be enumerated") from exc
    for entry in entries:
        try:
            info = entry.stat(follow_symlinks=False)
        except OSError as exc:
            raise PrAuditError("trusted auditor package entry could not be inspected") from exc
        if entry.name == "__pycache__":
            # Existing bytecode is never trusted or loaded: the child interpreter
            # redirects its cache prefix to os.devnull before importing this package.
            if (not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode)
                    or info.st_uid != owner_uid or info.st_mode & 0o077):
                raise PrAuditError("trusted auditor bytecode cache directory failed validation")
            continue
        if (not stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode)
                or not entry.name.endswith(".py") or info.st_uid != owner_uid
                or info.st_mode & 0o077 or info.st_nlink != 1
                or info.st_size > 512 * 1024):
            raise PrAuditError("trusted auditor package contains an unsafe entry")
        total_bytes += info.st_size
        file_count += 1
        if total_bytes > 4 * 1024 * 1024 or file_count > 102:
            raise PrAuditError("trusted auditor package exceeded its size limit")
    module_path = worker / "readonly_auditor.py"
    try:
        module_info = module_path.lstat()
    except OSError as exc:
        raise PrAuditError("trusted auditor module is unavailable") from exc
    if (not stat.S_ISREG(module_info.st_mode) or stat.S_ISLNK(module_info.st_mode)
            or module_info.st_uid != owner_uid or module_info.st_mode & 0o077
            or module_info.st_nlink != 1 or not 1 <= module_info.st_size <= 512 * 1024):
        raise PrAuditError("trusted auditor module failed validation")
    return module_path


def _terminate_process_group(process: subprocess.Popen[bytes]) -> None:
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        return
    try:
        process.wait(timeout=1)
    except subprocess.TimeoutExpired:
        pass
    # The leader may have exited while a descendant still holds stdout.
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    try:
        process.wait(timeout=2)
    except subprocess.TimeoutExpired:
        pass


def _check_committed_pr_whitespace(
    worktree: Path, base_sha: str, *, timeout_seconds: int,
    git_executable: str | Path,
) -> bool:
    """Check committed PR changes, not merely the clean worktree/index diff."""
    if not re.fullmatch(r"[0-9a-f]{40,64}", base_sha):
        raise PrAuditError("PR base SHA is malformed")
    if not isinstance(git_executable, (str, Path)):
        raise PrAuditError("trusted Git executable is required for the committed PR diff check")
    git_path = Path(git_executable)
    try:
        resolved_git = git_path.resolve(strict=True)
        git_info = git_path.lstat()
    except OSError:
        raise PrAuditError("trusted Git executable is unavailable for the committed PR diff check") from None
    if (not git_path.is_absolute() or resolved_git != git_path
            or not stat.S_ISREG(git_info.st_mode) or stat.S_ISLNK(git_info.st_mode)
            or git_info.st_mode & 0o022 or not git_info.st_mode & 0o111):
        raise PrAuditError("trusted Git executable failed path/type/mode checks")
    git = str(git_path)
    env = {
        "PATH": str(Path(git).parent) + os.pathsep + os.defpath,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_OPTIONAL_LOCKS": "0",
        "GIT_PAGER": "cat",
        "GIT_ALLOW_PROTOCOL": "",
        "LC_ALL": "C",
        "LANG": "C",
    }
    prefix = [
        git, "-c", "core.hooksPath=" + os.devnull,
        "-c", "core.fsmonitor=false",
        "-c", "core.untrackedCache=false",
        "-C", str(worktree),
    ]
    timeout = min(timeout_seconds, 30)
    try:
        merge_base = subprocess.run(
            [*prefix, "merge-base", base_sha, "HEAD"],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, env=env, timeout=timeout,
            check=False, shell=False, preexec_fn=_apply_git_check_limits,
        )
        if (merge_base.returncode != 0
                or not re.fullmatch(r"[0-9a-f]{40,64}", merge_base.stdout.decode("ascii", "ignore").strip())):
            raise PrAuditError("verified PR base and worktree HEAD have no common ancestor")
        diff = subprocess.run(
            [*prefix, "diff", "--no-ext-diff", "--no-textconv", "--check",
             f"{base_sha}...HEAD"],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, env=env, timeout=timeout,
            check=False, shell=False, preexec_fn=_apply_git_check_limits,
        )
    except subprocess.TimeoutExpired as exc:
        raise PrAuditError("committed PR whitespace check timed out") from exc
    except (OSError, subprocess.SubprocessError) as exc:
        raise PrAuditError("committed PR whitespace check could not run") from exc
    return diff.returncode == 0


def _build_auditor_environment(
    *, home: str, git_executable: str | Path | None,
) -> dict[str, str]:
    """Build a minimal child environment; pin Git ahead of every fallback PATH entry."""
    env = {
        "HOME": home,
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_OPTIONAL_LOCKS": "0",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONNOUSERSITE": "1",
    }
    if git_executable is not None:
        raw_path = str(git_executable)
        git_path = Path(raw_path)
        try:
            resolved = git_path.resolve(strict=True)
            info = git_path.lstat()
        except OSError:
            raise PrAuditError("trusted Git executable is unavailable to the auditor") from None
        if (not git_path.is_absolute() or str(git_path) != raw_path
                or git_path.name != "git" or resolved != git_path
                or not stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode)
                or info.st_mode & 0o022 or not info.st_mode & 0o111
                or info.st_nlink != 1 or info.st_uid not in {0, os.getuid()}):
            raise PrAuditError("trusted Git executable failed auditor path/type/mode checks")
        # readonly_auditor resolves Git with shutil.which(); putting the verified
        # executable's directory first makes every auditor Git call use this pin.
        env["PATH"] = str(git_path.parent) + os.pathsep + os.defpath
    else:
        path = os.environ.get("PATH")
        if path:
            env["PATH"] = path
    for key in ("TMPDIR", "LANG", "LC_ALL"):
        value = os.environ.get(key)
        if value:
            env[key] = value
    return env


def run_trusted_readonly_audit(
    *,
    worktree: str | Path | None,
    trusted_auditor_root: str | Path,
    operation: str = "audit",
    base_sha: str | None = None,
    timeout_seconds: int = 300,
    max_output_bytes: int = _MAX_AUDIT_OUTPUT,
    git_executable: str | Path | None = None,
    persist_report: bool = False,
) -> PrAuditResult:
    """Run one fixed trusted auditor operation; optionally store its final redacted report."""
    repo_path = Path(worktree).expanduser() if worktree is not None else None
    trusted_root = Path(trusted_auditor_root).expanduser()
    if operation not in {"audit", "doctor", "self-test"}:
        raise PrAuditError("unsupported trusted auditor operation")
    if type(persist_report) is not bool or (persist_report and (operation != "audit" or repo_path is None)):
        raise PrAuditError("report persistence is valid only for an explicit repository audit")
    if base_sha is not None and operation != "audit":
        raise PrAuditError("base_sha is valid only for repository audit")
    if base_sha is not None and git_executable is None:
        raise PrAuditError("pinned Git executable is required for PR audit")
    if not trusted_root.is_absolute() or (operation == "audit" and (repo_path is None or not repo_path.is_absolute())):
        raise PrAuditError("worktree and trusted auditor paths must be absolute")
    if type(timeout_seconds) is not int or not 1 <= timeout_seconds <= 600:
        raise PrAuditError("timeout_seconds must be in 1..600")
    if type(max_output_bytes) is not int or not 1024 <= max_output_bytes <= _MAX_AUDIT_OUTPUT:
        raise PrAuditError("max_output_bytes must be in 1024..2 MiB")
    uid = os.getuid()
    home = Path(os.environ.get("HOME", "")).expanduser()
    if not home.is_absolute():
        raise PrAuditError("HOME must be absolute")
    worktree_root = home / ".local" / "share" / "termoose" / "tab" / "worktrees"
    trusted_root_parent = home / ".local" / "opt" / "termoose-auditor"
    if repo_path is not None:
        _verify_home_chain(repo_path, home=home, required_parent=worktree_root, owner_uid=uid)
    _verify_home_chain(trusted_root, home=home, required_parent=trusted_root_parent, owner_uid=uid)
    _verify_trusted_package(trusted_root, owner_uid=uid)

    interpreter = sys.executable
    if not Path(interpreter).is_absolute():
        raise PrAuditError("current Python interpreter path is not absolute")
    if operation == "audit":
        operation_args = ["--repo", str(repo_path)]
    elif operation == "doctor":
        operation_args = ["--doctor", "--profile", "audit-only"]
    else:
        operation_args = ["--self-test", "--profile", "audit-only"]
    bootstrap = (
        "import os,runpy,sys;sys.pycache_prefix=os.devnull;sys.dont_write_bytecode=True;"
        "trusted_root=sys.argv[1];operation_args=sys.argv[2:];"
        "sys.path.insert(0,trusted_root);"
        "sys.argv=['readonly_auditor']+operation_args;"
        "runpy.run_module('coordination.worker.readonly_auditor',run_name='__main__')"
    )
    command = [interpreter, "-I", "-c", bootstrap, str(trusted_root), *operation_args]
    env = _build_auditor_environment(
        home=os.environ.get("HOME", str(trusted_root.parent)),
        git_executable=git_executable,
    )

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
            preexec_fn=_apply_auditor_limits,
        )
    except (OSError, subprocess.SubprocessError):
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
            try:
                events = selector.select(min(remaining, 0.25))
            except OSError:
                blocked_reason = "trusted auditor output selector failed"
                break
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
                except OSError:
                    blocked_reason = "trusted auditor output could not be read"
                    break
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
        process.stdout.close()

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
    if not isinstance(report, dict):
        return PrAuditResult(
            status="blocked", exit_code=2,
            duration_ms=int((time.monotonic() - started) * 1000),
            output_bytes=output_size, report=None,
            error="trusted auditor returned a non-object JSON report",
        )
    if operation == "audit" and base_sha is not None and (
        not isinstance(report.get("checks"), list)
        or not isinstance(report.get("findings"), list)
        or not isinstance(report.get("repository"), dict)
    ):
        return PrAuditResult(
            status="blocked", exit_code=2,
            duration_ms=int((time.monotonic() - started) * 1000),
            output_bytes=output_size, report=None,
            error="trusted auditor report lacks the required PR audit fields",
        )
    if operation == "audit" and base_sha is not None and report.get("status") in {"passed", "findings"}:
        whitespace_passed = _check_committed_pr_whitespace(
            repo_path, base_sha, timeout_seconds=timeout_seconds,
            git_executable=git_executable,
        )
        report.setdefault("checks", []).append({
            "check_id": "pr-diff-check",
            "status": "passed" if whitespace_passed else "failed",
            "detail": "git diff --check <verified-base>...HEAD",
        })
        report["pr_diff"] = {
            "base_sha": base_sha,
            "head_sha": report.get("repository", {}).get("head"),
            "whitespace_check": "passed" if whitespace_passed else "failed",
        }
        if not whitespace_passed:
            report.setdefault("findings", []).append({
                "check_id": "pr-diff-check",
                "status": "failed",
                "rule_id": "committed-whitespace",
                "detail": "committed PR diff contains whitespace errors",
            })
            if report.get("status") == "passed":
                report["status"] = "findings"
        if report.get("status") == "findings":
            exit_code = 1
        elif report.get("status") == "passed":
            exit_code = 0

    expected_schemas = {
        "audit": "TAB-repository-audit-v1",
        "doctor": "TAB-auditor-doctor-v1",
        "self-test": "TAB-auditor-self-test-v1",
    }
    if (not isinstance(report, dict) or report.get("schema") != expected_schemas[operation]
            or report.get("status") not in {"passed", "findings", "blocked"}
            or (operation != "audit" and report.get("profile") != "audit-only")):
        return PrAuditResult(
            status="blocked", exit_code=2,
            duration_ms=int((time.monotonic() - started) * 1000),
            output_bytes=output_size, report=None,
            error="trusted auditor returned an unexpected report schema or profile",
        )
    if not report_exit_code_matches(operation, report["status"], exit_code):
        return PrAuditResult(
            status="blocked",
            exit_code=exit_code,
            duration_ms=int((time.monotonic() - started) * 1000),
            output_bytes=output_size,
            report=None,
            error="trusted auditor exit code does not match report status",
        )
    if persist_report:
        try:
            stored_path = save_report(report, repository=repo_path)
        except (ReportStoreError, OSError):
            return PrAuditResult(
                status="blocked", exit_code=2,
                duration_ms=int((time.monotonic() - started) * 1000),
                output_bytes=output_size, report=None,
                error="private audit report could not be persisted safely",
            )
        report["report_storage"] = {"status": "stored", "path": str(stored_path)}
    return PrAuditResult(
        status="completed",
        exit_code=exit_code,
        duration_ms=int((time.monotonic() - started) * 1000),
        output_bytes=output_size,
        report=report,
    )



def run_trusted_auditor_preflight(
    *, trusted_auditor_root: str | Path, git_executable: str | Path,
    timeout_seconds: int = 300,
) -> AuditorPreflightResult:
    """Require both fixed audit-only capability and synthetic self-test gates."""
    try:
        doctor = run_trusted_readonly_audit(
            worktree=None, trusted_auditor_root=trusted_auditor_root,
            operation="doctor", timeout_seconds=timeout_seconds,
            git_executable=git_executable,
        )
    except (PrAuditError, OSError, ValueError):
        doctor = PrAuditResult(status="blocked", exit_code=2, duration_ms=0,
                               output_bytes=0, report=None,
                               error="trusted auditor doctor preflight could not run")
    if (doctor.status != "completed" or doctor.exit_code != 0
            or doctor.report is None or doctor.report.get("status") != "passed"):
        return AuditorPreflightResult(status="blocked", doctor=doctor,
                                      self_test=PrAuditResult(
                                          status="not-run", exit_code=2, duration_ms=0,
                                          output_bytes=0, report=None,
                                          error="self-test skipped because audit-only doctor did not pass"))
    try:
        self_test = run_trusted_readonly_audit(
            worktree=None, trusted_auditor_root=trusted_auditor_root,
            operation="self-test", timeout_seconds=timeout_seconds,
            git_executable=git_executable,
        )
    except (PrAuditError, OSError, ValueError):
        self_test = PrAuditResult(status="blocked", exit_code=2, duration_ms=0,
                                  output_bytes=0, report=None,
                                  error="trusted auditor self-test preflight could not run")
    passed = (self_test.status == "completed" and self_test.exit_code == 0
              and self_test.report is not None and self_test.report.get("status") == "passed")
    return AuditorPreflightResult(status="passed" if passed else "blocked",
                                  doctor=doctor, self_test=self_test)
