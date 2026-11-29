"""Safe, non-executing source snapshots for TAB task workspaces.

The builder copies Git blob objects directly into a private directory outside the
checkout. It does not use checkout, archive attributes, smudge filters, hooks,
submodules, or task-controlled commands. This is filesystem hygiene, not a sandbox.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import tempfile
import threading
from typing import BinaryIO

_SHA = re.compile(r"^[0-9a-f]{40}(?:[0-9a-f]{24})?$")
_TASK_ID = re.compile(r"^TAB-[0-9]{8}-[0-9]{3}$")
_CHUNK = 64 * 1024


class WorkspaceError(RuntimeError):
    """Workspace could not be created without violating local invariants."""


@dataclass(frozen=True, slots=True)
class WorkspaceDiff:
    added: tuple[str, ...]
    modified: tuple[str, ...]
    deleted: tuple[str, ...]

    @property
    def changed_paths(self) -> tuple[str, ...]:
        return tuple(sorted((*self.added, *self.modified, *self.deleted)))


@dataclass(frozen=True, slots=True)
class WorkspaceReceipt:
    task_id: str
    source_commit: str
    expected_base: str
    path: str
    file_count: int
    total_bytes: int
    manifest_path: str
    manifest_sha256: str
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


def _git_bytes(repo: Path, *args: str, timeout: int) -> bytes:
    try:
        result = subprocess.run(
            ["git", "-c", "core.hooksPath=" + os.devnull,
             "-c", "protocol.ext.allow=never", "-C", str(repo), *args],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=timeout, env=_environment(), check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise WorkspaceError("local Git tree listing failed or timed out") from exc
    if result.returncode:
        raise WorkspaceError("local Git tree listing failed")
    return result.stdout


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


def _safe_member_path(name: str) -> tuple[str, ...]:
    if not isinstance(name, str) or not name or len(name) > 4096:
        raise WorkspaceError("Git tree contains an invalid path")
    if (name.startswith("/") or chr(92) in name or chr(0) in name
            or any(ord(char) < 32 or ord(char) == 127 for char in name)):
        raise WorkspaceError("Git tree contains an unsafe path")
    parts = tuple(name.split("/"))
    if any(part in {"", ".", "..", ".git"} for part in parts):
        raise WorkspaceError("Git tree contains traversal or Git metadata path")
    parsed = PurePosixPath(name)
    if parsed.is_absolute() or tuple(parsed.parts) != parts:
        raise WorkspaceError("Git tree path is not canonical")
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
            raise WorkspaceError("Git tree path collides with a non-directory")
    return current


def _write_blob(root: Path, path: str, source: BinaryIO, size: int,
                *, executable: bool) -> str:
    parts = _safe_member_path(path)
    parent = _ensure_directory(root, parts[:-1])
    destination = parent / parts[-1]
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(destination, flags, 0o700 if executable else 0o600)
    except OSError as exc:
        raise WorkspaceError("Git tree contains duplicate or unsafe file paths") from exc
    remaining = size
    digest = hashlib.sha256()
    try:
        with os.fdopen(descriptor, "wb") as stream:
            while remaining:
                chunk = source.read(min(_CHUNK, remaining))
                if not chunk:
                    raise WorkspaceError("Git blob ended before its declared size")
                stream.write(chunk)
                digest.update(chunk)
                remaining -= len(chunk)
            stream.flush()
            os.fsync(stream.fileno())
    except OSError as exc:
        raise WorkspaceError("could not safely write Git blob") from exc
    return digest.hexdigest()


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
    """Create a bounded, symlink-free snapshot descended from expected_base.

    Git tree/blob objects are read directly, avoiding checkout filters and
    export-ignore/export-subst attributes. The output has no .git directory.
    """
    if not isinstance(task_id, str) or not _TASK_ID.fullmatch(task_id):
        raise WorkspaceError("invalid task ID")
    if not isinstance(source_commit, str) or not _SHA.fullmatch(source_commit):
        raise WorkspaceError("source_commit must be a full Git object ID")
    if not isinstance(expected_base, str) or not _SHA.fullmatch(expected_base):
        raise WorkspaceError("expected_base must be a full Git object ID")
    if type(max_files) is not int or not 1 <= max_files <= 10000:
        raise WorkspaceError("max_files must be in 1..10000")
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
    try:
        ancestry = subprocess.run(
            ["git", "-c", "core.hooksPath=" + os.devnull, "-c", "protocol.ext.allow=never",
             "-C", str(repo), "merge-base", "--is-ancestor", expected_base, source_commit],
            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=timeout, env=_environment(), check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise WorkspaceError("Git ancestry check failed or timed out") from exc
    if ancestry.returncode:
        raise WorkspaceError("source commit is not descended from the expected base")

    raw_tree = _git_bytes(repo, "ls-tree", "-rz", "-r", "--full-tree", source_commit, timeout=timeout)
    if len(raw_tree) > max_files * 4200:
        raise WorkspaceError("Git tree listing exceeds the configured metadata bound")
    records = raw_tree.split(bytes([0]))
    if records and records[-1] == b"":
        records.pop()
    if not records or len(records) > max_files:
        raise WorkspaceError("Git tree is empty or exceeds the configured file-count limit")

    entries: list[tuple[str, str, bool]] = []
    object_ids: list[str] = []
    seen: set[str] = set()
    for record in records:
        try:
            metadata, raw_path = record.split(b"\t", 1)
            mode, object_type, object_id = metadata.decode("ascii").split(" ")
            path = raw_path.decode("utf-8", errors="strict")
        except (ValueError, UnicodeError) as exc:
            raise WorkspaceError("Git tree contains malformed metadata or a non-UTF-8 path") from exc
        if mode not in {"100644", "100755"} or object_type != "blob" or not re.fullmatch(r"[0-9a-f]{40,64}", object_id):
            raise WorkspaceError("source tree contains a symlink, submodule or unsupported Git object mode")
        _safe_member_path(path)
        if path in seen:
            raise WorkspaceError("Git tree contains duplicate paths")
        seen.add(path)
        entries.append((path, object_id, mode == "100755"))
        object_ids.append(object_id)

    check_input = b"".join(item.encode("ascii") + b"\n" for item in object_ids)
    try:
        checked = subprocess.run(
            ["git", "-c", "core.hooksPath=" + os.devnull, "-c", "protocol.ext.allow=never",
             "-C", str(repo), "cat-file", "--batch-check"],
            input=check_input, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=timeout, env=_environment(), check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise WorkspaceError("Git blob size verification failed or timed out") from exc
    if checked.returncode:
        raise WorkspaceError("Git blob size verification failed")
    sizes: list[int] = []
    try:
        lines = checked.stdout.splitlines()
        if len(lines) != len(entries):
            raise ValueError("blob count mismatch")
        for line, (_, object_id, _) in zip(lines, entries):
            found_id, object_type, size_text = line.decode("ascii").split(" ")
            size = int(size_text)
            if found_id != object_id or object_type != "blob" or size < 0:
                raise ValueError("invalid blob metadata")
            sizes.append(size)
    except (ValueError, UnicodeError) as exc:
        raise WorkspaceError("Git returned invalid blob metadata") from exc
    total_bytes = sum(sizes)
    if total_bytes > max_bytes:
        raise WorkspaceError("source tree exceeds the configured byte limit")

    workspace_root = git_dir / "tab-workspaces"
    _private_directory(workspace_root, create=True)
    workspace = Path(tempfile.mkdtemp(prefix=task_id + ".", dir=workspace_root))
    os.chmod(workspace, 0o700)
    process: subprocess.Popen[bytes] | None = None
    writer: threading.Thread | None = None
    timer: threading.Timer | None = None
    manifest_path: Path | None = None
    writer_errors: list[BaseException] = []
    manifest_files: list[dict[str, object]] = []
    try:
        process = subprocess.Popen(
            ["git", "-c", "core.hooksPath=" + os.devnull, "-c", "protocol.ext.allow=never",
             "-C", str(repo), "cat-file", "--batch"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            env=_environment(),
        )
        if process.stdin is None or process.stdout is None:
            raise WorkspaceError("Git blob stream pipes are unavailable")

        def kill_if_running() -> None:
            if process is not None and process.poll() is None:
                try:
                    process.kill()
                except OSError:
                    pass

        timer = threading.Timer(timeout, kill_if_running)
        timer.daemon = True
        timer.start()

        def feed_objects() -> None:
            try:
                process.stdin.write(check_input)
                process.stdin.close()
            except (BrokenPipeError, OSError) as exc:
                writer_errors.append(exc)

        writer = threading.Thread(target=feed_objects, name="tab-cat-file-input", daemon=True)
        writer.start()
        for (path, object_id, executable), size in zip(entries, sizes):
            header = process.stdout.readline(256)
            try:
                found_id, object_type, size_text = header.decode("ascii").rstrip("\n").split(" ")
                found_size = int(size_text)
            except (ValueError, UnicodeError) as exc:
                raise WorkspaceError("Git returned an invalid blob stream header") from exc
            if found_id != object_id or object_type != "blob" or found_size != size:
                raise WorkspaceError("Git blob stream does not match the verified tree")
            blob_sha256 = _write_blob(workspace, path, process.stdout, size, executable=executable)
            manifest_files.append({
                "path": path, "sha256": blob_sha256, "size": size, "executable": executable,
            })
            if process.stdout.read(1) != b"\n":
                raise WorkspaceError("Git blob stream separator is invalid")
        writer.join(timeout=timeout)
        if writer.is_alive() or writer_errors:
            raise WorkspaceError("Git blob input stream did not complete")
        try:
            return_code = process.wait(timeout=timeout)
        except subprocess.TimeoutExpired as exc:
            process.kill()
            process.wait()
            raise WorkspaceError("Git blob stream timed out") from exc
        if return_code:
            raise WorkspaceError("Git blob stream failed")
        manifest = {
            "schema": "TAB-workspace-manifest-v1",
            "task_id": task_id,
            "source_commit": source_commit,
            "expected_base": expected_base,
            "file_count": len(entries),
            "total_bytes": total_bytes,
            "files": manifest_files,
        }
        manifest_payload = (
            json.dumps(manifest, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + chr(10)
        ).encode("utf-8")
        manifest_path = workspace_root / (workspace.name + ".manifest.json")
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
        descriptor = os.open(manifest_path, flags, 0o600)
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(manifest_payload)
            stream.flush()
            os.fsync(stream.fileno())
        return WorkspaceReceipt(
            task_id=task_id, source_commit=source_commit, expected_base=expected_base,
            path=str(workspace), file_count=len(entries), total_bytes=total_bytes,
            manifest_path=str(manifest_path),
            manifest_sha256=hashlib.sha256(manifest_payload).hexdigest(),
        )
    except WorkspaceError:
        shutil.rmtree(workspace, ignore_errors=True)
        if manifest_path is not None:
            manifest_path.unlink(missing_ok=True)
        raise
    except (OSError, subprocess.SubprocessError) as exc:
        shutil.rmtree(workspace, ignore_errors=True)
        if manifest_path is not None:
            manifest_path.unlink(missing_ok=True)
        raise WorkspaceError("workspace could not be safely materialized") from exc
    except BaseException:
        shutil.rmtree(workspace, ignore_errors=True)
        if manifest_path is not None:
            manifest_path.unlink(missing_ok=True)
        raise
    finally:
        if timer is not None:
            timer.cancel()
        if process is not None and process.poll() is None:
            process.kill()
            process.wait()
        if process is not None and process.stdout is not None:
            process.stdout.close()
