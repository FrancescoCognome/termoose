"""Read-only integrity inspection for one locally allowlisted acquired source."""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
import os
from pathlib import Path
import stat
from typing import Callable

from .source_acquire import (
    SOURCE_TARGETS,
    SourceAcquireError,
    SourceTarget,
    _MAX_PATH_DEPTH,
    _blob_sizes,
    _run_git,
    _validate_tree,
)
from .trusted_git import TrustedGit, TrustedGitError, load_trusted_git_config

OPERATION_ID = "tab.source.inspect.v1"
RESULT_SCHEMA = "TAB-source-inspect-v1"
_MAX_MANIFEST_BYTES = 65536


class SourceInspectError(RuntimeError):
    """The local acquired source failed a read-only integrity inspection."""


@dataclass(frozen=True, slots=True)
class SourceInspectResult:
    schema: str
    operation_id: str
    status: str
    target_id: str
    repository: str
    repository_id: int
    tag: str
    tag_object_sha: str
    commit_sha: str
    tree_sha: str
    tree_entry_count: int
    file_count: int
    total_file_bytes: int
    manifest: str
    filesystem: str
    blob_integrity: str
    network: str
    execution: str
    github_mutations: str
    credentials: str


def _private_directory(path: Path, *, uid: int) -> os.stat_result:
    try:
        info = path.lstat()
    except OSError:
        raise SourceInspectError("acquired source directory is unavailable") from None
    if (
        not stat.S_ISDIR(info.st_mode)
        or stat.S_ISLNK(info.st_mode)
        or info.st_uid != uid
        or info.st_mode & 0o077
    ):
        raise SourceInspectError("acquired source directory failed owner/type/mode checks")
    return info


def _read_private_regular_file(
    path: Path,
    *,
    uid: int,
    maximum_bytes: int,
    expected_size: int | None = None,
) -> bytes:
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
    try:
        fd = os.open(path, flags)
    except OSError:
        raise SourceInspectError("acquired source file could not be opened safely") from None
    try:
        info = os.fstat(fd)
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != uid
            or info.st_mode & 0o077
            or info.st_mode & 0o111
            or info.st_nlink != 1
            or info.st_size < 0
            or info.st_size > maximum_bytes
            or (expected_size is not None and info.st_size != expected_size)
        ):
            raise SourceInspectError("acquired source file failed owner/type/mode/size checks")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            content = stream.read(maximum_bytes + 1)
        if len(content) != info.st_size or len(content) > maximum_bytes:
            raise SourceInspectError("acquired source file changed or exceeded its read budget")
        return content
    finally:
        os.close(fd)


def _source_root(home: Path, *, uid: int) -> Path:
    if not home.is_absolute() or ".." in home.parts:
        raise SourceInspectError("HOME must be absolute and traversal-free")
    _private_directory(home, uid=uid)
    current = home
    for part in (".local", "share", "termoose", "tab", "sources"):
        current = current / part
        _private_directory(current, uid=uid)
    return current


def _unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise SourceInspectError("source manifest contains duplicate keys")
        result[key] = value
    return result


def _tree_directories(files: list[tuple[str, str, int]]) -> set[str]:
    directories: set[str] = set()
    for path, _sha, _mode in files:
        parts = path.split("/")
        for index in range(1, len(parts)):
            directories.add("/".join(parts[:index]))
    return directories


def _scan_source_tree(
    root: Path,
    *,
    uid: int,
    target: SourceTarget,
) -> tuple[set[str], set[str]]:
    found_files: set[str] = set()
    found_directories: set[str] = set()
    total_bytes = 0
    entry_count = 0

    def walk(directory: Path, prefix: str) -> None:
        nonlocal total_bytes, entry_count
        try:
            with os.scandir(directory) as entries:
                for entry in entries:
                    entry_count += 1
                    if entry_count > target.max_tree_entries:
                        raise SourceInspectError("materialized source exceeds its tree-entry budget")
                    relative = f"{prefix}/{entry.name}" if prefix else entry.name
                    if len(relative.split("/")) > _MAX_PATH_DEPTH:
                        raise SourceInspectError("materialized source exceeds its path-depth budget")
                    try:
                        info = entry.stat(follow_symlinks=False)
                    except OSError:
                        raise SourceInspectError("source tree changed during inspection") from None
                    if stat.S_ISDIR(info.st_mode):
                        if info.st_uid != uid or info.st_mode & 0o077 or entry.is_symlink():
                            raise SourceInspectError("source tree directory failed owner/type/mode checks")
                        found_directories.add(relative)
                        walk(Path(entry.path), relative)
                    elif stat.S_ISREG(info.st_mode):
                        if (
                            info.st_uid != uid
                            or info.st_mode & 0o077
                            or info.st_mode & 0o111
                            or info.st_nlink != 1
                            or info.st_size < 0
                            or info.st_size > target.max_file_bytes
                        ):
                            raise SourceInspectError("source tree file failed owner/type/mode/size checks")
                        total_bytes += info.st_size
                        if total_bytes > target.max_total_bytes:
                            raise SourceInspectError("materialized source exceeds its total-size budget")
                        found_files.add(relative)
                        if len(found_files) > target.max_files:
                            raise SourceInspectError("materialized source exceeds its file-count budget")
                    else:
                        raise SourceInspectError("source tree contains a symlink or unsupported filesystem entry")
        except OSError:
            raise SourceInspectError("source tree directory could not be read") from None

    walk(root, "")
    return found_files, found_directories


def inspect_acquired_source(
    *,
    target_id: str,
    home: str | Path,
    trusted_git_loader: Callable[[Path], TrustedGit] = load_trusted_git_config,
) -> SourceInspectResult:
    """Verify the existing pinned source without network access or filesystem writes."""
    target = SOURCE_TARGETS.get(target_id)
    if target is None:
        raise SourceInspectError("source target is not in the local allowlist")
    try:
        target.validate()
    except SourceAcquireError:
        raise SourceInspectError("local source target catalog failed validation") from None

    home_path = Path(home).expanduser()
    uid = os.getuid()
    root = _source_root(home_path, uid=uid)
    workspace_name = f"{target.target_id}-{target.commit_sha[:12]}"
    workspace = root / workspace_name
    staging = root / f".staging-{target.target_id}"
    if os.path.lexists(staging):
        raise SourceInspectError("an incomplete acquisition staging claim exists; no recovery attempted")
    _private_directory(workspace, uid=uid)
    _private_directory(workspace / "repository.git", uid=uid)
    _private_directory(workspace / "source", uid=uid)

    try:
        with os.scandir(workspace) as entries:
            top_level = set()
            for entry in entries:
                top_level.add(entry.name)
                if len(top_level) > 3:
                    raise SourceInspectError("acquired source workspace contains unexpected entries")
    except OSError:
        raise SourceInspectError("acquired source workspace could not be enumerated") from None
    if top_level != {"repository.git", "source", "manifest.json"}:
        raise SourceInspectError("acquired source workspace contains missing or unexpected entries")

    manifest_raw = _read_private_regular_file(
        workspace / "manifest.json", uid=uid, maximum_bytes=_MAX_MANIFEST_BYTES,
    )
    try:
        manifest = json.loads(
            manifest_raw.decode("utf-8", "strict"),
            object_pairs_hook=_unique_object,
        )
    except SourceInspectError:
        raise
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError):
        raise SourceInspectError("acquired source manifest is invalid JSON") from None
    expected_manifest = {
        "schema", "status", "target_id", "repository", "repository_id", "tag",
        "tag_object_sha", "tag_signature", "commit_sha", "tree_sha",
        "tree_entry_count", "file_count", "total_file_bytes", "execution",
        "github_mutations", "credentials",
    }
    if not isinstance(manifest, dict) or set(manifest) != expected_manifest:
        raise SourceInspectError("acquired source manifest fields are invalid")
    expected_values = {
        "schema": "TAB-source-acquire-v1",
        "status": "completed",
        "target_id": target.target_id,
        "repository": target.repository,
        "repository_id": target.repository_id,
        "tag": target.tag,
        "tag_object_sha": target.tag_object_sha,
        "tag_signature": target.tag_signature,
        "commit_sha": target.commit_sha,
        "tree_sha": target.tree_sha,
        "execution": "none",
        "github_mutations": "none",
        "credentials": "none",
    }
    if any(manifest.get(key) != value for key, value in expected_values.items()):
        raise SourceInspectError("acquired source manifest does not match the immutable local pin")
    for key in ("tree_entry_count", "file_count", "total_file_bytes"):
        if type(manifest.get(key)) is not int or manifest[key] < 0:
            raise SourceInspectError("acquired source manifest counts are invalid")

    try:
        trusted_git = trusted_git_loader(home_path)
    except (OSError, TrustedGitError):
        raise SourceInspectError("trusted Git preflight failed") from None
    if not isinstance(trusted_git, TrustedGit):
        raise SourceInspectError("trusted Git preflight returned an invalid executable")

    bare = workspace / "repository.git"
    try:
        tag_sha = _run_git(
            trusted_git, home_path, ("rev-parse", f"refs/tags/{target.tag}"),
            git_dir=bare, timeout_seconds=10, output_limit=1024,
        ).decode("ascii", "strict").strip()
        commit_sha = _run_git(
            trusted_git, home_path, ("rev-parse", f"refs/tags/{target.tag}^{{commit}}"),
            git_dir=bare, timeout_seconds=10, output_limit=1024,
        ).decode("ascii", "strict").strip()
        tree_sha = _run_git(
            trusted_git, home_path, ("rev-parse", f"{target.commit_sha}^{{tree}}"),
            git_dir=bare, timeout_seconds=10, output_limit=1024,
        ).decode("ascii", "strict").strip()
        if (
            tag_sha != target.tag_object_sha
            or commit_sha != target.commit_sha
            or tree_sha != target.tree_sha
        ):
            raise SourceInspectError("local bare repository refs do not match the immutable source pin")
        raw_tree = _run_git(
            trusted_git, home_path,
            ("ls-tree", "-r", "-z", "--full-tree", target.commit_sha),
            git_dir=bare, timeout_seconds=30, output_limit=2 * 1024 * 1024,
        )
        files = _validate_tree(raw_tree, target)
        size_input = b"".join(sha.encode("ascii") + b"\n" for _, sha, _ in files)
        size_output = _run_git(
            trusted_git, home_path, ("cat-file", "--batch-check"),
            git_dir=bare, timeout_seconds=30, input_bytes=size_input,
            output_limit=2 * 1024 * 1024,
        )
        sizes, total = _blob_sizes(size_output, files, target)
    except SourceInspectError:
        raise
    except (SourceAcquireError, OSError, UnicodeError, ValueError):
        raise SourceInspectError("local Git objects failed pinned tree validation") from None

    directories = _tree_directories(files)
    expected_files = {path for path, _sha, _mode in files}
    found_files, found_directories = _scan_source_tree(
        workspace / "source", uid=uid, target=target,
    )
    if found_files != expected_files or found_directories != directories:
        raise SourceInspectError("materialized source paths differ from the pinned Git tree")
    if (
        manifest["tree_entry_count"] != len(files) + len(directories)
        or manifest["file_count"] != len(files)
        or manifest["total_file_bytes"] != total
    ):
        raise SourceInspectError("acquired source manifest counts differ from the pinned Git tree")

    for (relative, expected_sha, _mode), expected_size in zip(files, sizes):
        content = _read_private_regular_file(
            workspace / "source" / Path(*relative.split("/")),
            uid=uid,
            maximum_bytes=target.max_file_bytes,
            expected_size=expected_size,
        )
        object_header = b"blob " + str(expected_size).encode("ascii") + b"\0"
        if hashlib.sha1(object_header + content).hexdigest() != expected_sha:
            raise SourceInspectError("materialized source blob differs from its pinned Git object")

    return SourceInspectResult(
        schema=RESULT_SCHEMA,
        operation_id=OPERATION_ID,
        status="verified",
        target_id=target.target_id,
        repository=target.repository,
        repository_id=target.repository_id,
        tag=target.tag,
        tag_object_sha=target.tag_object_sha,
        commit_sha=target.commit_sha,
        tree_sha=target.tree_sha,
        tree_entry_count=len(files) + len(directories),
        file_count=len(files),
        total_file_bytes=total,
        manifest="verified",
        filesystem="private_regular_files",
        blob_integrity="verified",
        network="none",
        execution="none",
        github_mutations="none",
        credentials="none",
    )


def result_json(result: SourceInspectResult) -> str:
    """Return sanitized inspection evidence without local filesystem paths."""
    return json.dumps(asdict(result), ensure_ascii=False, sort_keys=True, indent=2)
