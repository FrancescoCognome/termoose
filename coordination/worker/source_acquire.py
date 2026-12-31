"""Manual, pinned, non-executing source acquisition for approved public repositories.

This is a foreground acquisition seam, not a dispatcher. The initial target
catalog contains one immutable Mercury Agent release. It fetches with the
trusted local Git binary, verifies the annotated tag object, commit and tree,
rejects symlinks/submodules and materializes bounded regular files only.
No repository-controlled code, hooks, filters, scripts or build steps run.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import resource
import shutil
import stat
import subprocess
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from typing import Callable, Mapping
from types import MappingProxyType

from .trusted_git import TrustedGit, TrustedGitError, load_trusted_git_config

OPERATION_ID = "tab.source.acquire.v1"
RESULT_SCHEMA = "TAB-source-acquire-v1"
_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
_MAX_TREE_ENTRIES = 10000
_MAX_FILES = 5000
_MAX_FILE_BYTES = 5 * 1024 * 1024
_MAX_TOTAL_BYTES = 80 * 1024 * 1024
_MAX_PATH_DEPTH = 32
_MAX_PATH_BYTES = 1024
_MAX_GIT_OUTPUT_BYTES = 96 * 1024 * 1024
_MAX_PACK_FILE_BYTES = 128 * 1024 * 1024
_MAX_GIT_CPU_SECONDS = 120
_MIN_FREE_DISK_RESERVE = 256 * 1024 * 1024
_MAX_TIMEOUT_SECONDS = 150


class SourceAcquireError(RuntimeError):
    """Pinned source acquisition failed closed."""


@dataclass(frozen=True, slots=True)
class SourceTarget:
    target_id: str
    repository: str
    repository_id: int
    tag: str
    tag_object_sha: str
    commit_sha: str
    tree_sha: str
    tag_signature: str = "unsigned"
    max_tree_entries: int = _MAX_TREE_ENTRIES
    max_files: int = _MAX_FILES
    max_file_bytes: int = _MAX_FILE_BYTES
    max_total_bytes: int = _MAX_TOTAL_BYTES

    def validate(self) -> None:
        if not re.fullmatch(r"[a-z0-9][a-z0-9.-]{0,80}", self.target_id):
            raise SourceAcquireError("source target identifier is invalid")
        if self.repository != "cosmicstack-labs/mercury-agent":
            raise SourceAcquireError("source repository is not in the local target catalog")
        if self.repository_id != 1215974868:
            raise SourceAcquireError("source repository identity does not match the local catalog")
        if self.tag != "v1.5.7":
            raise SourceAcquireError("source tag is not in the local target catalog")
        if not all(_SHA_RE.fullmatch(x) for x in (
            self.tag_object_sha, self.commit_sha, self.tree_sha
        )):
            raise SourceAcquireError("source tag, commit or tree pin is invalid")
        if self.tag_signature != "unsigned":
            raise SourceAcquireError("source tag signature state is not recognized")
        if self != MERCURY_157:
            raise SourceAcquireError("source pin differs from the immutable local catalog entry")
        if (type(self.max_tree_entries) is not int or not 1 <= self.max_tree_entries <= 10000
                or type(self.max_files) is not int or not 1 <= self.max_files <= 5000
                or type(self.max_file_bytes) is not int or not 1 <= self.max_file_bytes <= 5 * 1024 * 1024
                or type(self.max_total_bytes) is not int or not 1 <= self.max_total_bytes <= 80 * 1024 * 1024):
            raise SourceAcquireError("source tree budgets are invalid")


MERCURY_157 = SourceTarget(
    target_id="mercury-agent-v1.5.7",
    repository="cosmicstack-labs/mercury-agent",
    repository_id=1215974868,
    tag="v1.5.7",
    tag_object_sha="a298c68e6d15289287938995cf46f2fceffb1ebf",
    commit_sha="1c583868048e1c200630c69be36fca48139d56cd",
    tree_sha="b2bd11392e499c4fe0264d49e9640937862de543",
)
SOURCE_TARGETS: Mapping[str, SourceTarget] = MappingProxyType({
    MERCURY_157.target_id: MERCURY_157,
})


@dataclass(frozen=True, slots=True)
class SourceAcquireResult:
    schema: str
    operation_id: str
    status: str
    target_id: str
    repository: str
    repository_id: int
    tag: str
    tag_object_sha: str
    tag_signature: str
    commit_sha: str
    tree_sha: str
    tree_entry_count: int
    file_count: int
    total_file_bytes: int
    workspace_name: str
    execution: str
    github_mutations: str
    credentials: str


def _apply_git_limits() -> None:
    def lower(kind: int, maximum: int) -> None:
        soft, hard = resource.getrlimit(kind)
        new_hard = maximum if hard == resource.RLIM_INFINITY else min(hard, maximum)
        new_soft = maximum if soft == resource.RLIM_INFINITY else min(soft, maximum)
        resource.setrlimit(kind, (min(new_soft, new_hard), new_hard))

    lower(resource.RLIMIT_CPU, _MAX_GIT_CPU_SECONDS)
    lower(resource.RLIMIT_FSIZE, _MAX_PACK_FILE_BYTES)
    if hasattr(resource, "RLIMIT_NOFILE"):
        lower(resource.RLIMIT_NOFILE, 64)
    if hasattr(resource, "RLIMIT_CORE"):
        lower(resource.RLIMIT_CORE, 0)


def _private_directory(path: Path, *, uid: int, create: bool) -> None:
    if create:
        try:
            path.mkdir(mode=0o700)
        except FileExistsError:
            pass
        except OSError:
            raise SourceAcquireError("private source directory could not be created") from None
    try:
        info = path.lstat()
    except OSError:
        raise SourceAcquireError("private source directory is unavailable") from None
    if (not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode)
            or info.st_uid != uid or info.st_mode & 0o077):
        raise SourceAcquireError("private source directory failed owner/type/mode checks")


def _source_root(home: Path) -> Path:
    if not home.is_absolute() or ".." in home.parts:
        raise SourceAcquireError("HOME must be absolute and traversal-free")
    uid = os.getuid()
    _private_directory(home, uid=uid, create=False)
    current = home
    for part in (".local", "share", "termoose", "tab", "sources"):
        current = current / part
        _private_directory(current, uid=uid, create=True)
        _fsync_directory(current.parent)
    return current


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _verify_repository_identity(target: SourceTarget) -> None:
    """Verify the fixed GitHub repository ID and public state using one bounded GET."""
    request = Request(
        f"https://api.github.com/repos/{target.repository}",
        headers={
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "Segretar-IA-TAB-source-acquire/1",
        },
        method="GET",
    )
    try:
        with build_opener(ProxyHandler({}), _NoRedirect).open(request, timeout=10) as response:
            if response.status != 200:
                raise SourceAcquireError("GitHub repository identity preflight returned an unexpected status")
            raw = response.read(65537)
    except SourceAcquireError:
        raise
    except (HTTPError, URLError, OSError):
        raise SourceAcquireError("GitHub repository identity preflight failed; no local claim was created") from None
    if len(raw) > 65536:
        raise SourceAcquireError("GitHub repository identity response exceeded its byte limit")
    try:
        metadata = json.loads(raw.decode("utf-8", "strict"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise SourceAcquireError("GitHub repository identity response is invalid") from None
    if (
        not isinstance(metadata, dict)
        or metadata.get("id") != target.repository_id
        or metadata.get("full_name") != target.repository
        or metadata.get("private") is not False
        or metadata.get("visibility") != "public"
        or metadata.get("archived") is not False
        or metadata.get("disabled") is not False
    ):
        raise SourceAcquireError("GitHub repository identity or public state differs from the local pin")


def _git_env(home: Path) -> dict[str, str]:
    env = {
        "HOME": str(home),
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_OPTIONAL_LOCKS": "0",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_ATTR_NOSYSTEM": "1",
        "GIT_ALLOW_PROTOCOL": "https",
        "GIT_NO_LAZY_FETCH": "1",
    }
    # Match the existing trusted PR-worktree environment contract.
    for key in ("PATH", "TMPDIR", "LANG", "LC_ALL"):
        value = os.environ.get(key)
        if value:
            env[key] = value
    return env


def _run_git(
    trusted_git: TrustedGit,
    home: Path,
    args: tuple[str, ...],
    *,
    git_dir: Path | None = None,
    timeout_seconds: int = _MAX_TIMEOUT_SECONDS,
    input_bytes: bytes | None = None,
    output_limit: int = _MAX_GIT_OUTPUT_BYTES,
) -> bytes:
    if not isinstance(trusted_git, TrustedGit):
        raise SourceAcquireError("trusted Git configuration is invalid")
    command = [trusted_git.executable]
    if git_dir is not None:
        command.extend(["--git-dir", str(git_dir)])
    command.extend([
        "-c", "protocol.ext.allow=never",
        "-c", "core.hooksPath=/dev/null",
        "-c", "credential.helper=",
        "-c", "http.followRedirects=false",
        "-c", "http.sslVerify=true",
        *args,
    ])
    try:
        result = subprocess.run(
            command,
            input=input_bytes,
            stdin=None if input_bytes is not None else subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=_git_env(home),
            timeout=timeout_seconds,
            check=False,
            shell=False,
            preexec_fn=_apply_git_limits,
        )
    except subprocess.TimeoutExpired:
        raise SourceAcquireError("trusted Git operation exceeded its time budget") from None
    except (OSError, subprocess.SubprocessError):
        raise SourceAcquireError("trusted Git operation could not be started") from None
    if len(result.stdout) > output_limit or len(result.stderr) > 8192:
        raise SourceAcquireError("trusted Git output exceeded its local budget")
    if result.returncode != 0:
        raise SourceAcquireError("trusted Git operation failed; no automatic retry was attempted")
    return result.stdout


def _validate_tree(raw: bytes, target: SourceTarget) -> list[tuple[str, str, int]]:
    if not isinstance(raw, bytes) or len(raw) > 2 * 1024 * 1024:
        raise SourceAcquireError("Git tree listing is invalid or oversized")
    records = raw.split(b"\0")
    if records and records[-1] == b"":
        records.pop()
    files: list[tuple[str, str, int]] = []
    directories: set[str] = set()
    for record in records:
        if not record or b"\t" not in record:
            raise SourceAcquireError("Git tree listing contains an invalid entry")
        metadata, raw_path = record.split(b"\t", 1)
        fields = metadata.split(b" ")
        if len(fields) != 3:
            raise SourceAcquireError("Git tree entry metadata is invalid")
        mode, object_type, object_sha = fields
        if mode not in {b"100644", b"100755"} or object_type != b"blob":
            raise SourceAcquireError("source contains a symlink, submodule or unsupported Git entry")
        if not _SHA_RE.fullmatch(object_sha.decode("ascii", "strict")):
            raise SourceAcquireError("source contains an invalid blob identity")
        try:
            path = raw_path.decode("utf-8", "strict")
        except UnicodeDecodeError:
            raise SourceAcquireError("source contains a non-UTF-8 path") from None
        parts = path.split("/")
        if (not path or path.startswith("/") or "\\" in path or "\x00" in path
                or len(raw_path) > _MAX_PATH_BYTES or len(parts) > _MAX_PATH_DEPTH
                or any(part in {"", ".", ".."} for part in parts)
                or any(ord(char) < 32 or ord(char) == 127 for char in path)
                or ".git" in parts):
            raise SourceAcquireError("source contains an unsafe path")
        for index in range(1, len(parts)):
            directories.add("/".join(parts[:index]))
        files.append((path, object_sha.decode("ascii"), int(mode, 8)))
        if len(files) > target.max_files or len(files) + len(directories) > target.max_tree_entries:
            raise SourceAcquireError("source tree exceeds its entry or file-count budget")
    if not files:
        raise SourceAcquireError("source tree is empty")
    return files


def _blob_sizes(
    raw: bytes,
    files: list[tuple[str, str, int]],
    target: SourceTarget,
) -> tuple[list[int], int]:
    lines = raw.splitlines()
    if len(lines) != len(files):
        raise SourceAcquireError("Git blob-size response is incomplete")
    sizes: list[int] = []
    total = 0
    for line, (_, expected_sha, _) in zip(lines, files):
        fields = line.split(b" ")
        if len(fields) != 3 or fields[0].decode("ascii", "ignore") != expected_sha or fields[1] != b"blob":
            raise SourceAcquireError("Git blob-size response does not match the pinned tree")
        try:
            size = int(fields[2])
        except ValueError:
            raise SourceAcquireError("Git blob-size response is invalid") from None
        if not 0 <= size <= target.max_file_bytes:
            raise SourceAcquireError("source file exceeds the per-file size budget")
        total += size
        if total > target.max_total_bytes:
            raise SourceAcquireError("source tree exceeds the total file-size budget")
        sizes.append(size)
    return sizes, total


def _fsync_directory(path: Path) -> None:
    flags = os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, flags)
    except OSError:
        raise SourceAcquireError("source directory could not be opened for durable synchronization") from None
    try:
        info = os.fstat(fd)
        if not stat.S_ISDIR(info.st_mode):
            raise SourceAcquireError("source directory changed type before synchronization")
        os.fsync(fd)
    except OSError:
        raise SourceAcquireError("source directory synchronization failed") from None
    finally:
        os.close(fd)


def _write_private_file(path: Path, content: bytes) -> None:
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_CLOEXEC", 0)
    try:
        fd = os.open(path, flags, 0o600)
    except OSError:
        raise SourceAcquireError("source file could not be created safely") from None
    try:
        with os.fdopen(fd, "wb", closefd=False) as stream:
            stream.write(content)
            stream.flush()
            os.fsync(fd)
    except OSError:
        os.close(fd)
        raise SourceAcquireError("source file could not be written safely") from None
    os.close(fd)


def _materialize_blobs(
    raw: bytes,
    files: list[tuple[str, str, int]],
    sizes: list[int],
    root: Path,
) -> None:
    offset = 0
    directories = {root}
    for (path_text, expected_sha, _mode), expected_size in zip(files, sizes):
        end = raw.find(b"\n", offset)
        if end < 0:
            raise SourceAcquireError("Git blob response header is incomplete")
        header = raw[offset:end].split(b" ")
        if len(header) != 3:
            raise SourceAcquireError("Git blob response header is invalid")
        if (header[0].decode("ascii", "ignore") != expected_sha or header[1] != b"blob"
                or header[2] != str(expected_size).encode("ascii")):
            raise SourceAcquireError("Git blob response does not match the pinned tree")
        start = end + 1
        finish = start + expected_size
        if finish >= len(raw) or raw[finish:finish + 1] != b"\n":
            raise SourceAcquireError("Git blob response content is truncated")
        content = raw[start:finish]
        object_header = b"blob " + str(expected_size).encode("ascii") + b"\0"
        if hashlib.sha1(object_header + content).hexdigest() != expected_sha:
            raise SourceAcquireError("Git blob content failed its object SHA-1 check")
        path = root.joinpath(*PurePosixPath(path_text).parts)
        current = root
        for part in PurePosixPath(path_text).parts[:-1]:
            current = current / part
            try:
                current.mkdir(mode=0o700)
            except FileExistsError:
                pass
            except OSError:
                raise SourceAcquireError("source directory could not be created safely") from None
            info = current.lstat()
            if not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode) or info.st_mode & 0o077:
                raise SourceAcquireError("source directory failed private type/mode checks")
            directories.add(current)
        _write_private_file(path, content)
        offset = finish + 1
    if offset != len(raw):
        raise SourceAcquireError("Git blob response contains unexpected trailing data")
    for directory in sorted(directories, key=lambda item: len(item.parts), reverse=True):
        _fsync_directory(directory)


def acquire_pinned_source(
    *,
    target_id: str,
    home: str | Path,
    trusted_git_loader: Callable[[Path], TrustedGit] = load_trusted_git_config,
) -> SourceAcquireResult:
    """Acquire one catalogued release after the caller has confirmed in a TTY.

    A bounded anonymous repository-identity GET runs before local writes. A
    deterministic staging claim is then created before Git fetch. If the
    process is interrupted after the claim, future calls block rather than
    replaying or resuming an uncertain acquisition.
    """
    target = SOURCE_TARGETS.get(target_id)
    if target is None:
        raise SourceAcquireError("source target is not in the local allowlist")
    target.validate()
    home_path = Path(home).expanduser()
    if not home_path.is_absolute() or ".." in home_path.parts:
        raise SourceAcquireError("HOME must be absolute and traversal-free")
    _private_directory(home_path, uid=os.getuid(), create=False)
    try:
        trusted_git = trusted_git_loader(home_path)
    except (OSError, TrustedGitError):
        raise SourceAcquireError("trusted Git preflight failed; no acquisition claim was created") from None
    if not isinstance(trusted_git, TrustedGit):
        raise SourceAcquireError("trusted Git preflight returned an invalid executable")
    _verify_repository_identity(target)
    root = _source_root(home_path)
    workspace_name = f"{target.target_id}-{target.commit_sha[:12]}"
    final_path = root / workspace_name
    staging_path = root / f".staging-{target.target_id}"
    if final_path.exists() or final_path.is_symlink():
        raise SourceAcquireError("pinned source already exists; overwrite is never automatic")
    required_free = _MAX_PACK_FILE_BYTES + target.max_total_bytes + _MIN_FREE_DISK_RESERVE
    try:
        free_bytes = shutil.disk_usage(root).free
    except OSError:
        raise SourceAcquireError("available disk space could not be checked") from None
    if free_bytes < required_free:
        raise SourceAcquireError("insufficient free disk space for the bounded source acquisition")
    if staging_path.exists() or staging_path.is_symlink():
        raise SourceAcquireError("an earlier acquisition claim exists; inspect it manually, no replay attempted")
    try:
        staging_path.mkdir(mode=0o700)
        _fsync_directory(root)
    except FileExistsError:
        raise SourceAcquireError("an earlier acquisition claim exists; inspect it manually, no replay attempted") from None
    except OSError:
        raise SourceAcquireError("private acquisition claim could not be created") from None

    claim = {
        "schema": RESULT_SCHEMA,
        "status": "claimed",
        "target_id": target.target_id,
        "repository": target.repository,
        "tag": target.tag,
        "tag_object_sha": target.tag_object_sha,
        "commit_sha": target.commit_sha,
        "tree_sha": target.tree_sha,
    }
    _write_private_file(staging_path / "claim.json", json.dumps(claim, sort_keys=True).encode("utf-8"))
    _fsync_directory(staging_path)
    try:
        bare = staging_path / "repository.git"
        bare.mkdir(mode=0o700)
        _run_git(trusted_git, home_path, ("init", "--bare", "--template=/dev/null", str(bare)), timeout_seconds=15)
        remote = f"https://github.com/{target.repository}.git"
        refspec = f"+refs/tags/{target.tag}:refs/tags/{target.tag}"
        _run_git(
            trusted_git, home_path,
            ("fetch", "--depth=1", "--no-tags", "--no-recurse-submodules", remote, refspec),
            git_dir=bare,
        )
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
        if (tag_sha != target.tag_object_sha or commit_sha != target.commit_sha
                or tree_sha != target.tree_sha):
            raise SourceAcquireError("fetched tag, commit or tree does not match the local immutable pin")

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
        source_root = staging_path / "source"
        source_root.mkdir(mode=0o700)
        _fsync_directory(staging_path)
        blob_output = _run_git(
            trusted_git, home_path, ("cat-file", "--batch"),
            git_dir=bare, timeout_seconds=60, input_bytes=size_input,
            output_limit=_MAX_GIT_OUTPUT_BYTES,
        )
        _materialize_blobs(blob_output, files, sizes, source_root)
        manifest = {
            "schema": RESULT_SCHEMA,
            "status": "completed",
            "target_id": target.target_id,
            "repository": target.repository,
            "repository_id": target.repository_id,
            "tag": target.tag,
            "tag_object_sha": target.tag_object_sha,
            "tag_signature": target.tag_signature,
            "commit_sha": target.commit_sha,
            "tree_sha": target.tree_sha,
            "tree_entry_count": len(files) + len({
                "/".join(path.split("/")[:index])
                for path, _, _ in files
                for index in range(1, len(path.split("/")))
            }),
            "file_count": len(files),
            "total_file_bytes": total,
            "execution": "none",
            "github_mutations": "none",
            "credentials": "none",
        }
        _write_private_file(staging_path / "manifest.json", json.dumps(manifest, sort_keys=True, indent=2).encode("utf-8"))
        (staging_path / "claim.json").unlink()
        _fsync_directory(staging_path)
        os.replace(staging_path, final_path)
        _fsync_directory(root)
        return SourceAcquireResult(
            schema=RESULT_SCHEMA, operation_id=OPERATION_ID, status="completed",
            target_id=target.target_id, repository=target.repository,
            repository_id=target.repository_id, tag=target.tag,
            tag_object_sha=target.tag_object_sha, tag_signature=target.tag_signature,
            commit_sha=target.commit_sha, tree_sha=target.tree_sha,
            tree_entry_count=manifest["tree_entry_count"], file_count=len(files),
            total_file_bytes=total, workspace_name=workspace_name,
            execution="none", github_mutations="none", credentials="none",
        )
    except SourceAcquireError:
        raise
    except (OSError, UnicodeError, ValueError, subprocess.SubprocessError, TrustedGitError):
        raise SourceAcquireError("source acquisition failed closed; staging claim retained and no retry attempted") from None


def result_json(result: SourceAcquireResult) -> str:
    """Return the sanitized structured outcome; never includes local paths."""
    return json.dumps(asdict(result), ensure_ascii=False, sort_keys=True, indent=2)
