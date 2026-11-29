"""Safe, non-executing source snapshots for TAB task workspaces.

The builder materializes a commit tree as ordinary files under .git/tab-workspaces.
It deliberately creates no Git metadata, hooks, remotes, or executable processes.
This is filesystem hygiene, not an OS sandbox.
"""
from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import tarfile
import tempfile
from typing import BinaryIO

_SHA = re.compile(r"^[0-9a-f]{40}(?:[0-9a-f]{24})?$")
_TASK_ID = re.compile(r"^TAB-[0-9]{8}-[0-9]{3}$")
_CHUNK = 64 * 1024


class WorkspaceError(RuntimeError):
    """Workspace could not be created without violating local invariants."""


@dataclass(frozen=True, slots=True)
class WorkspaceReceipt:
    task_id: str
    source_commit: str
    expected_base: str
    path: str
    file_count: int
    total_bytes: int
    git_metadata: str = "absent"
    execution: str = "not-performed"
    goose: str = "not-invoked"


def _environment() -> dict[str, str]:
    env = {key: os.environ[key] for key in ("PATH", "HOME", "LANG", "LC_ALL") if os.environ.get(key)}
    env.update({
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_OPTIONAL_LOCKS": "0",
    })
    return env


def _git(repo: Path, *args: str, timeout: int) -> str:
    try:
        result = subprocess.run(
            ["git", "-c", "core.hooksPath=" + os.devnull,
             "-c", "protocol.ext.allow=never", "-C", str(repo), *args],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, encoding="ascii", errors="strict", timeout=timeout,
            env=_environment(), check=False,
        )
    except (OSError, UnicodeError, subprocess.TimeoutExpired) as exc:
        raise WorkspaceError("local Git metadata check failed or timed out") from exc
    if result.returncode:
        raise WorkspaceError("local Git metadata check failed")
    return result.stdout.strip()


def _private_directory(path: Path, *, create: bool) -> None:
    try:
        if create:
            path.mkdir(mode=0o700, exist_ok=True)
        info = path.lstat()
    except OSError as exc:
        raise WorkspaceError("private workspace directory is unavailable") from exc
    if (not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode)
            or not hasattr(os, "getuid") or info.st_uid != os.getuid()
            or info.st_mode & 0o077):
        raise WorkspaceError("workspace directories must be real, user-owned and mode 0700")


def _safe_member_path(name: str, *, is_directory: bool) -> tuple[str, ...]:
    if not isinstance(name, str) or not name or len(name) > 4096:
        raise WorkspaceError("archive contains an invalid path")
    if is_directory and name.endswith("/"):
        name = name[:-1]
    if (not name or name.startswith("/") or chr(92) in name or chr(0) in name
            or any(ord(char) < 32 or ord(char) == 127 for char in name)):
        raise WorkspaceError("archive contains an unsafe path")
    parts = tuple(name.split("/"))
    if any(part in {"", ".", "..", ".git"} for part in parts):
        raise WorkspaceError("archive contains traversal or Git metadata path")
    # PurePosixPath is used only as a second, platform-independent sanity check.
    parsed = PurePosixPath(name)
    if parsed.is_absolute() or tuple(parsed.parts) != parts:
        raise WorkspaceError("archive path is not canonical")
    return parts


def _ensure_directory(root: Path, parts: tuple[str, ...]) -> Path:
    current = root
    for part in parts:
        current = current / part
        try:
            current.mkdir(mode=0o700, exist_ok=True)
            info = current.lstat()
        except OSError as exc:
            raise WorkspaceError("could not create workspace directory") from exc
        if not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode):
            raise WorkspaceError("archive path collides with a non-directory")
    return current


def _write_member(root: Path, member: tarfile.TarInfo, source: BinaryIO,
                  parts: tuple[str, ...], *, remaining_bytes: int) -> int:
    if member.size < 0 or member.size > remaining_bytes:
        raise WorkspaceError("archive exceeds the configured byte limit")
    parent = _ensure_directory(root, parts[:-1])
    destination = parent / parts[-1]
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    mode = 0o700 if member.mode & 0o111 else 0o600
    try:
        descriptor = os.open(destination, flags, mode)
    except OSError as exc:
        raise WorkspaceError("archive contains duplicate or unsafe file paths") from exc
    written = 0
    try:
        with os.fdopen(descriptor, "wb") as stream:
            while written < member.size:
                chunk = source.read(min(_CHUNK, member.size - written))
                if not chunk:
                    raise WorkspaceError("archive file ended before its declared size")
                stream.write(chunk)
                written += len(chunk)
            stream.flush()
            os.fsync(stream.fileno())
    except (OSError, tarfile.TarError) as exc:
        raise WorkspaceError("could not safely write archive file") from exc
    if written != member.size:
        raise WorkspaceError("archive file size mismatch")
    return written


def create_workspace(
    repository: str | Path,
    *,
    task_id: str,
    source_commit: str,
    expected_base: str,
    max_files: int = 5000,
    max_bytes: int = 50 * 1024 * 1024,
    timeout: int = 60,
) -> WorkspaceReceipt:
    """Create a bounded, symlink-free snapshot of a commit descended from expected_base.

    The result is a plain directory outside the checkout, under its private .git
    metadata. No hooks, filters, submodules, Git config, or task commands are run.
    """
    if not isinstance(task_id, str) or not _TASK_ID.fullmatch(task_id):
        raise WorkspaceError("invalid task ID")
    if not isinstance(source_commit, str) or not _SHA.fullmatch(source_commit):
        raise WorkspaceError("source_commit must be a full Git object ID")
    if not isinstance(expected_base, str) or not _SHA.fullmatch(expected_base):
        raise WorkspaceError("expected_base must be a full Git object ID")
    if type(max_files) is not int or not 1 <= max_files <= 50000:
        raise WorkspaceError("max_files must be in 1..50000")
    if type(max_bytes) is not int or not 1 <= max_bytes <= 512 * 1024 * 1024:
        raise WorkspaceError("max_bytes must be in 1..512 MiB")
    if type(timeout) is not int or not 1 <= timeout <= 600:
        raise WorkspaceError("timeout must be in 1..600 seconds")

    try:
        repo = Path(repository).expanduser().resolve(strict=True)
        git_dir = repo / ".git"
        git_info = git_dir.lstat()
    except OSError as exc:
        raise WorkspaceError("repository must be an existing dedicated checkout") from exc
    if (not repo.is_dir() or stat.S_ISLNK(git_info.st_mode) or not stat.S_ISDIR(git_info.st_mode)
            or not hasattr(os, "getuid") or git_info.st_uid != os.getuid()
            or git_info.st_mode & (stat.S_IWGRP | stat.S_IWOTH)):
        raise WorkspaceError("repository .git must be a real, user-owned, non-group-writable directory")

    resolved_source = _git(repo, "rev-parse", "--verify", f"{source_commit}^{{commit}}", timeout=timeout)
    resolved_base = _git(repo, "rev-parse", "--verify", f"{expected_base}^{{commit}}", timeout=timeout)
    if resolved_source != source_commit or resolved_base != expected_base:
        raise WorkspaceError("commit identifiers did not resolve exactly")
    modes = _git(repo, "ls-tree", "-r", "--format=%(objectmode)", source_commit, timeout=timeout).splitlines()
    if any(mode not in {"100644", "100755"} for mode in modes):
        raise WorkspaceError("source tree contains a symlink, submodule or unsupported Git object mode")
    ancestry = subprocess.run(
        ["git", "-c", "core.hooksPath=" + os.devnull, "-c", "protocol.ext.allow=never",
         "-C", str(repo), "merge-base", "--is-ancestor", expected_base, source_commit],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        timeout=timeout, env=_environment(), check=False,
    )
    if ancestry.returncode:
        raise WorkspaceError("source commit is not descended from the expected base")

    workspace_root = git_dir / "tab-workspaces"
    _private_directory(workspace_root, create=True)
    workspace = Path(tempfile.mkdtemp(prefix=task_id + ".", dir=workspace_root))
    os.chmod(workspace, 0o700)
    file_count = 0
    total_bytes = 0
    seen: set[str] = set()
    process: subprocess.Popen[bytes] | None = None
    try:
        process = subprocess.Popen(
            ["git", "-c", "core.hooksPath=" + os.devnull,
             "-c", "protocol.ext.allow=never", "-C", str(repo),
             "archive", "--format=tar", source_commit],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            env=_environment(),
        )
        assert process.stdout is not None
        with tarfile.open(fileobj=process.stdout, mode="r|") as archive:
            entries = 0
            for member in archive:
                entries += 1
                if entries > max_files * 2 + 100:
                    raise WorkspaceError("archive contains too many entries")
                if member.pax_headers:
                    raise WorkspaceError("archive extended headers are not accepted")
                if member.isdir():
                    parts = _safe_member_path(member.name, is_directory=True)
                    key = "/".join(parts)
                    if key in seen:
                        raise WorkspaceError("archive contains duplicate paths")
                    seen.add(key)
                    _ensure_directory(workspace, parts)
                    continue
                if member.type not in (tarfile.REGTYPE, tarfile.AREGTYPE):
                    raise WorkspaceError("archive contains a symlink, hardlink or special file")
                parts = _safe_member_path(member.name, is_directory=False)
                key = "/".join(parts)
                if key in seen:
                    raise WorkspaceError("archive contains duplicate paths")
                seen.add(key)
                if file_count >= max_files:
                    raise WorkspaceError("archive exceeds the configured file-count limit")
                source = archive.extractfile(member)
                if source is None:
                    raise WorkspaceError("archive file content is unavailable")
                total_bytes += _write_member(
                    workspace, member, source, parts, remaining_bytes=max_bytes - total_bytes
                )
                file_count += 1
        process.stdout.close()
        try:
            return_code = process.wait(timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            process.kill()
            process.wait()
            raise WorkspaceError("git archive timed out") from exc
        if return_code:
            raise WorkspaceError("git archive failed")
        if file_count == 0:
            raise WorkspaceError("refusing to create an empty workspace")
        return WorkspaceReceipt(
            task_id=task_id, source_commit=source_commit, expected_base=expected_base,
            path=str(workspace), file_count=file_count, total_bytes=total_bytes,
        )
    except WorkspaceError:
        shutil.rmtree(workspace, ignore_errors=True)
        raise
    except (OSError, tarfile.TarError) as exc:
        shutil.rmtree(workspace, ignore_errors=True)
        raise WorkspaceError("workspace archive could not be safely materialized") from exc
    finally:
        if process is not None and process.poll() is None:
            process.kill()
            process.wait()
