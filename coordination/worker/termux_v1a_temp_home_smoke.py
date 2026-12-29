"""Run one anonymous V1-A Termux smoke in a disposable HOME.

Only the trusted R3.5.5 auditor bundle and pinned Git metadata are copied.
No token is read or copied. A non-completed run preserves its temporary HOME
for inspection; this command never retries, publishes, mutates labels or
executes PR-controlled code.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import uuid
from typing import Any

_REPOSITORY = "FrancescoCognome/termoose"
_AUDITOR_VERSION = "2026.12.28-r3.5.5"
_AUDITOR_RELATIVE = Path(".local/opt/termoose-auditor") / _AUDITOR_VERSION
_TRUSTED_GIT_RELATIVE = Path(".config/termoose/trusted-git.json")
_TERMUX_PREFIX = "/data/data/com.termux/files/usr"
_TERMUX_HOME = Path("/data/data/com.termux/files/home")
_FIXTURE_PR = 311
_FIXTURE_BASE_SHA = "234876d52b7fbe07e646afa2970bca07af6efbc8"
_FIXTURE_HEAD_SHA = "d05ed8d114da14ec2c9c731075436d2f263971f5"
_FIXTURE_HEAD_REF = "chore/v1a-termux-runtime-fixture-20261228-r4"
_MARKER_NAME = ".tab-v1a-temp-home-smoke"
_RECEIPT_DIRECTORY = Path(".local/state/termoose/tab-v1a-smoke-receipts")
_RECEIPT_SCHEMA = "TAB-v1a-smoke-receipt-v1"
_MARKER_VALUE = b"Segretar-IA-TAB-V1A-temp-home-smoke-v1\\n"
_ALLOWED_ENV = ("LANG", "LC_ALL", "TERM", "COLORTERM", "TZ")


class SmokeError(RuntimeError):
    """A fixed local precondition for the temporary-HOME smoke failed."""


def _lstat(path: Path, label: str) -> os.stat_result:
    try:
        info = path.lstat()
    except OSError as exc:
        raise SmokeError(f"{label} is unavailable") from exc
    if stat.S_ISLNK(info.st_mode):
        raise SmokeError(f"{label} must not be a symbolic link")
    return info


def _verify_directory(path: Path, *, uid: int, private: bool, label: str) -> None:
    info = _lstat(path, label)
    if (not stat.S_ISDIR(info.st_mode) or info.st_uid != uid
            or info.st_mode & 0o022
            or (private and stat.S_IMODE(info.st_mode) != 0o700)):
        raise SmokeError(f"{label} must be a user-owned private directory")


def _verify_private_file(path: Path, *, uid: int, label: str) -> None:
    info = _lstat(path, label)
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != uid
            or stat.S_IMODE(info.st_mode) != 0o600):
        raise SmokeError(f"{label} must be a user-owned mode-0600 regular file")


def _ensure_receipt_directory(original_home: Path, *, uid: int) -> Path:
    current = original_home
    for part in Path(".local/state/termoose").parts:
        current = current / part
        try:
            current.lstat()
        except FileNotFoundError:
            current.mkdir(mode=0o700)
        _verify_directory(
            current, uid=uid, private=False, label="local smoke receipt parent",
        )
    receipt_directory = current / "tab-v1a-smoke-receipts"
    try:
        receipt_directory.lstat()
    except FileNotFoundError:
        receipt_directory.mkdir(mode=0o700)
    _verify_directory(
        receipt_directory, uid=uid, private=True, label="local smoke receipt directory",
    )
    return receipt_directory


def _write_attempt_receipt(
    original_home: Path, *, uid: int, attempt_id: str,
    payload: dict[str, Any], create: bool,
) -> Path:
    directory = _ensure_receipt_directory(original_home, uid=uid)
    target = directory / f"{attempt_id}.json"
    encoded = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
    ).encode("utf-8")

    if create:
        # O_CREAT|O_EXCL is the no-clobber operation: it fails for an existing
        # file or symlink without following or replacing that path. The CLI is
        # not started until the complete file and its directory entry are fsynced.
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
        try:
            descriptor = os.open(target, flags, 0o600)
        except FileExistsError as exc:
            raise SmokeError("smoke receipt identifier already exists") from exc

        identity: tuple[int, int] | None = None
        try:
            opened = os.fstat(descriptor)
            identity = (opened.st_dev, opened.st_ino)
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(encoded)
                stream.flush()
                os.fsync(stream.fileno())
            _verify_private_file(target, uid=uid, label="written smoke receipt")
            directory_fd = os.open(
                directory, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
            )
            try:
                os.fsync(directory_fd)
            finally:
                os.close(directory_fd)
        except BaseException:
            try:
                os.close(descriptor)
            except OSError:
                pass
            # Remove only the inode created by this invocation. The receipt
            # directory is private; the identity check also avoids unlinking a
            # path that was unexpectedly substituted after creation.
            try:
                current = target.lstat()
                if (identity is not None
                        and (current.st_dev, current.st_ino) == identity
                        and stat.S_ISREG(current.st_mode)
                        and current.st_uid == uid):
                    target.unlink()
                    cleanup_fd = os.open(
                        directory, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
                    )
                    try:
                        os.fsync(cleanup_fd)
                    finally:
                        os.close(cleanup_fd)
            except OSError:
                # The caller must block CLI invocation even if cleanup cannot
                # be confirmed; any residue is diagnostic, never authorization.
                pass
            raise
        return target

    _verify_private_file(target, uid=uid, label="existing smoke receipt")
    temporary = directory / f".{attempt_id}.{uuid.uuid4().hex}.tmp"
    descriptor = os.open(
        temporary,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
        0o600,
    )
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(encoded)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, target)
        directory_fd = os.open(
            directory, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0)
        )
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
    finally:
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass
    _verify_private_file(target, uid=uid, label="written smoke receipt")
    return target

def _receipt_time() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _verify_bundle_tree(root: Path, *, uid: int) -> None:
    _verify_directory(root, uid=uid, private=True, label="trusted auditor bundle")
    for current, directories, files in os.walk(root, topdown=True, followlinks=False):
        current_path = Path(current)
        for name in list(directories):
            child = current_path / name
            if name == "__pycache__":
                info = _lstat(child, "trusted auditor bytecode cache")
                if (not stat.S_ISDIR(info.st_mode) or info.st_uid != uid
                        or info.st_mode & 0o077):
                    raise SmokeError("trusted auditor bytecode cache must be private")
                directories.remove(name)
                continue
            # The installer creates some intermediate package parents
            # with the process umask (commonly 0755); accept readable,
            # non-writable parents while still requiring ownership and
            # rejecting group/world-writable directories. The bundle root
            # and bytecode caches retain their stricter private-mode checks.
            _verify_directory(
                child, uid=uid, private=False,
                label="trusted auditor bundle directory",
            )
        for name in files:
            _verify_private_file(
                current_path / name, uid=uid, label="trusted auditor bundle file",
            )


def _verify_directory_chain(
    base: Path, relative: Path, *, uid: int, private: bool, label: str
) -> None:
    current = base
    for part in relative.parts:
        current = current / part
        _verify_directory(current, uid=uid, private=private, label=label)


def _make_private_directory_chain(root: Path, relative: Path) -> Path:
    current = root
    for part in relative.parts:
        current = current / part
        current.mkdir(mode=0o700, exist_ok=True)
        info = _lstat(current, "temporary HOME directory")
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid():
            raise SmokeError("temporary HOME path component is not a user-owned directory")
        os.chmod(current, 0o700)
    return current


def _copy_trusted_inputs(original_home: Path, temporary_home: Path, *, uid: int) -> None:
    source_bundle = original_home / _AUDITOR_RELATIVE
    source_git = original_home / _TRUSTED_GIT_RELATIVE
    _verify_directory_chain(
        original_home, _AUDITOR_RELATIVE.parent, uid=uid, private=False,
        label="trusted auditor parent directory",
    )
    _verify_directory_chain(
        original_home, _TRUSTED_GIT_RELATIVE.parent, uid=uid, private=False,
        label="trusted Git configuration parent directory",
    )
    _verify_bundle_tree(source_bundle, uid=uid)
    _verify_directory(
        source_git.parent, uid=uid, private=True,
        label="trusted Git configuration directory",
    )
    _verify_private_file(source_git, uid=uid, label="trusted Git configuration")

    destination_bundle = temporary_home / _AUDITOR_RELATIVE
    _make_private_directory_chain(temporary_home, _AUDITOR_RELATIVE.parent)
    shutil.copytree(
        source_bundle, destination_bundle, copy_function=shutil.copy2,
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    # copy2/copytree preserve source directory modes. The installed bundle may
    # legitimately contain 0755 intermediate package parents, but the trusted
    # auditor requires every package directory in its HOME to be private.
    # Tighten only the disposable copy; never chmod the installed source tree.
    for current, directories, _files in os.walk(
        destination_bundle, topdown=True, followlinks=False,
    ):
        current_path = Path(current)
        for name in directories:
            child = current_path / name
            info = _lstat(child, "copied trusted auditor directory")
            if not stat.S_ISDIR(info.st_mode) or info.st_uid != uid:
                raise SmokeError("copied trusted auditor directory failed type or owner checks")
            os.chmod(child, 0o700)
    os.chmod(destination_bundle, 0o700)

    destination_git = temporary_home / _TRUSTED_GIT_RELATIVE
    _make_private_directory_chain(temporary_home, _TRUSTED_GIT_RELATIVE.parent)
    shutil.copy2(source_git, destination_git)
    os.chmod(destination_git, 0o600)

    _verify_bundle_tree(destination_bundle, uid=uid)
    _verify_directory(
        destination_git.parent, uid=uid, private=True,
        label="temporary trusted Git configuration directory",
    )
    _verify_private_file(
        destination_git, uid=uid, label="temporary trusted Git configuration",
    )


def _make_temporary_home(original_home: Path, *, uid: int) -> Path:
    temporary_home = Path(tempfile.mkdtemp(prefix=".tab-v1a-smoke-", dir=original_home))
    try:
        os.chmod(temporary_home, 0o700)
        _verify_directory(temporary_home, uid=uid, private=True, label="temporary HOME")
        marker = temporary_home / _MARKER_NAME
        descriptor = os.open(
            marker,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0),
            0o600,
        )
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(_MARKER_VALUE)
            stream.flush()
            os.fsync(stream.fileno())
        return temporary_home
    except BaseException:
        try:
            info = temporary_home.lstat()
            if (temporary_home.parent == original_home
                    and stat.S_ISDIR(info.st_mode) and not stat.S_ISLNK(info.st_mode)
                    and info.st_uid == uid and stat.S_IMODE(info.st_mode) == 0o700):
                shutil.rmtree(temporary_home)
        except OSError:
            pass
        raise


def _cleanup_temporary_home(original_home: Path, temporary_home: Path, *, uid: int) -> None:
    if (temporary_home.parent != original_home
            or not temporary_home.name.startswith(".tab-v1a-smoke-")):
        raise SmokeError("temporary HOME is outside the expected disposable location")
    _verify_directory(
        temporary_home, uid=uid, private=True, label="temporary HOME cleanup target",
    )
    marker = temporary_home / _MARKER_NAME
    _verify_private_file(marker, uid=uid, label="temporary HOME marker")
    try:
        if marker.read_bytes() != _MARKER_VALUE:
            raise SmokeError("temporary HOME marker does not match")
    except OSError as exc:
        raise SmokeError("temporary HOME marker cannot be verified") from exc
    shutil.rmtree(temporary_home)


def _build_command(python_executable: str) -> list[str]:
    return [
        python_executable, "-B", "-m", "coordination.worker.pr_cluster_audit_cli",
        "--repository", _REPOSITORY,
        "--pr-number", str(_FIXTURE_PR),
        "--expected-head-ref", _FIXTURE_HEAD_REF,
        "--expected-base-sha", _FIXTURE_BASE_SHA,
        "--expected-head-sha", _FIXTURE_HEAD_SHA,
        "--anonymous-fetch", "--no-report-persistence",
        "--auditor-version", _AUDITOR_VERSION,
    ]


def _isolated_environment(source: dict[str, str], temporary_home: Path) -> dict[str, str]:
    # Start from a small runtime allowlist rather than inheriting arbitrary
    # credentials, application settings, proxy URLs or Python import paths.
    result = {key: source[key] for key in _ALLOWED_ENV if source.get(key)}
    result["HOME"] = str(temporary_home)
    result["PREFIX"] = _TERMUX_PREFIX
    result["PATH"] = f"{_TERMUX_PREFIX}/bin:/system/bin"
    result["LD_LIBRARY_PATH"] = f"{_TERMUX_PREFIX}/lib"
    xdg_paths = {
        "TMPDIR": "tmp",
        "TEMP": "tmp",
        "TMP": "tmp",
        "XDG_CACHE_HOME": ".cache",
        "XDG_CONFIG_HOME": ".config",
        "XDG_DATA_HOME": ".local/share",
        "XDG_STATE_HOME": ".local/state",
    }
    for key, relative in xdg_paths.items():
        target = _make_private_directory_chain(temporary_home, Path(relative))
        result[key] = str(target)
    result["PYTHONDONTWRITEBYTECODE"] = "1"
    result["PYTHONPYCACHEPREFIX"] = str(temporary_home / ".cache/pycache")
    result["GIT_CONFIG_NOSYSTEM"] = "1"
    result["GIT_CONFIG_GLOBAL"] = os.devnull
    result["GIT_CONFIG_SYSTEM"] = os.devnull
    result["GIT_ASKPASS"] = "false"
    result["GIT_ALLOW_PROTOCOL"] = "https"
    result["GIT_TERMINAL_PROMPT"] = "0"
    return result


def main(
    argv: list[str] | None = None,
    *,
    environment: dict[str, str] | None = None,
    stdin: Any = None,
    stdout: Any = None,
    runner: Any = subprocess.run,
) -> int:
    """Run the pinned anonymous fixture once; preserve uncertain state."""
    arguments = [] if argv is None else argv
    source_env = dict(os.environ if environment is None else environment)
    input_stream = sys.stdin if stdin is None else stdin
    output_stream = sys.stdout if stdout is None else stdout

    if arguments:
        print("TAB V1-A smoke blocked: this fixed test accepts no command-line options.", file=output_stream)
        return 2
    if not callable(getattr(input_stream, "isatty", None)) or not input_stream.isatty():
        print("TAB V1-A smoke blocked: an interactive terminal is required.", file=output_stream)
        return 2
    if not callable(getattr(output_stream, "isatty", None)) or not output_stream.isatty():
        print("TAB V1-A smoke blocked: terminal output must remain interactive.", file=output_stream)
        return 2
    if source_env.get("PREFIX") != _TERMUX_PREFIX:
        print("TAB V1-A smoke blocked: run this command inside the expected Termux app.", file=output_stream)
        return 2

    original_home = Path(source_env.get("HOME", "")).expanduser()
    if not original_home.is_absolute() or original_home != _TERMUX_HOME:
        print("TAB V1-A smoke blocked: Termux HOME does not match the fixed local target.", file=output_stream)
        return 2

    uid = os.getuid()
    temporary_home: Path | None = None
    try:
        _verify_directory(original_home, uid=uid, private=False, label="Termux HOME")
        repo_root = Path(__file__).resolve().parents[2]
        if not (repo_root / "coordination/worker/pr_cluster_audit_cli.py").is_file():
            raise SmokeError("repository root does not contain the PR-cluster CLI")
        temporary_home = _make_temporary_home(original_home, uid=uid)
        try:
            _copy_trusted_inputs(original_home, temporary_home, uid=uid)
        except BaseException:
            _cleanup_temporary_home(original_home, temporary_home, uid=uid)
            raise

        attempt_id = uuid.uuid4().hex
        receipt = {
            "schema": _RECEIPT_SCHEMA,
            "attempt_id": attempt_id,
            "status": "in_progress",
            "started_at": _receipt_time(),
            "fixture": {
                "repository": _REPOSITORY,
                "pr_number": _FIXTURE_PR,
                "base_sha": _FIXTURE_BASE_SHA,
                "head_sha": _FIXTURE_HEAD_SHA,
                "auditor_version": _AUDITOR_VERSION,
            },
        }
        try:
            _write_attempt_receipt(
                original_home, uid=uid, attempt_id=attempt_id,
                payload=receipt, create=True,
            )
        except (OSError, SmokeError):
            try:
                _cleanup_temporary_home(original_home, temporary_home, uid=uid)
            except (OSError, SmokeError):
                pass
            print(
                "TAB V1-A smoke blocked: the durable local attempt receipt could not be created; "
                "the CLI was not invoked.",
                file=output_stream,
            )
            return 2
        except BaseException:
            # Unexpected failures before the child starts must not strand a
            # disposable HOME or be mistaken for an audit in progress.
            try:
                _cleanup_temporary_home(original_home, temporary_home, uid=uid)
            except (OSError, SmokeError):
                pass
            raise

        print(
            "Starting one anonymous V1-A audit of fixed Draft fixture PR #311. "
            "No token, publisher, label operation, task execution or Goose is enabled. "
            f"Local attempt receipt: {attempt_id}.",
            file=output_stream,
        )
        try:
            completed = runner(
                _build_command(sys.executable),
                cwd=repo_root,
                env=_isolated_environment(source_env, temporary_home),
                stdin=None, stdout=None, stderr=None, shell=False, check=False,
            )
        except KeyboardInterrupt:
            receipt.update({"status": "in_doubt", "finished_at": _receipt_time(),
                            "reason": "child_interrupted"})
            try:
                _write_attempt_receipt(
                    original_home, uid=uid, attempt_id=attempt_id,
                    payload=receipt, create=False,
                )
            except (OSError, SmokeError):
                pass
            print(
                "TAB V1-A smoke interrupted. Temporary HOME retained; receipt remains "
                "in_doubt/in_progress. Inspect before any retry.",
                file=output_stream,
            )
            return 130
        except OSError:
            receipt.update({"status": "in_doubt", "finished_at": _receipt_time(),
                            "reason": "child_start_or_wait_error"})
            try:
                _write_attempt_receipt(
                    original_home, uid=uid, attempt_id=attempt_id,
                    payload=receipt, create=False,
                )
            except (OSError, SmokeError):
                pass
            print(
                "TAB V1-A smoke could not start or complete. Temporary HOME retained; "
                "receipt remains in_doubt/in_progress.",
                file=output_stream,
            )
            return 2

        if completed.returncode != 0:
            receipt.update({"status": "in_doubt", "finished_at": _receipt_time(),
                            "cli_exit_code": completed.returncode})
            try:
                _write_attempt_receipt(
                    original_home, uid=uid, attempt_id=attempt_id,
                    payload=receipt, create=False,
                )
            except (OSError, SmokeError):
                pass
            print(
                f"TAB V1-A smoke did not complete (CLI exit {completed.returncode}). "
                "Temporary HOME retained; receipt remains in_doubt/in_progress. "
                "Inspect before any retry.",
                file=output_stream,
            )
            return 1
        try:
            _cleanup_temporary_home(original_home, temporary_home, uid=uid)
        except (SmokeError, OSError):
            receipt.update({"status": "in_doubt", "finished_at": _receipt_time(),
                            "cli_exit_code": 0, "reason": "cleanup_unverified"})
            try:
                _write_attempt_receipt(
                    original_home, uid=uid, attempt_id=attempt_id,
                    payload=receipt, create=False,
                )
            except (OSError, SmokeError):
                pass
            print(
                "TAB V1-A audit completed, but temporary HOME cleanup was not verified. "
                "Receipt remains in_doubt/in_progress; inspect manually.",
                file=output_stream,
            )
            return 1
        receipt.update({"status": "completed", "finished_at": _receipt_time(),
                        "cli_exit_code": 0, "temporary_home_removed": True})
        try:
            _write_attempt_receipt(
                original_home, uid=uid, attempt_id=attempt_id,
                payload=receipt, create=False,
            )
        except (OSError, SmokeError):
            print(
                "TAB V1-A CLI and cleanup completed, but receipt durability could not be "
                "confirmed; treat the attempt as IN_DOUBT even if the visible receipt says completed.",
                file=output_stream,
            )
            return 1
        print(
            "TAB V1-A TEMP-HOME SMOKE PASSED. The CLI completed; audit findings remain "
            "distinct from execution errors. Temporary HOME removed; local receipt completed. "
            "No dispatch or PR-code execution.",
            file=output_stream,
        )
        return 0
    except SmokeError as exc:
        print(f"TAB V1-A smoke blocked: {exc}", file=output_stream)
        return 2
    except OSError:
        print(
            "TAB V1-A smoke blocked by a local filesystem error; no automatic retry was attempted.",
            file=output_stream,
        )
        return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
