"""Create exact-commit, private Git worktrees for read-only PR verification."""
from __future__ import annotations

import base64
import errno
from dataclasses import dataclass
import os
from pathlib import Path
import re
import resource
import shutil
import signal
import stat
import subprocess
import sys
import time

from .pr_queue import PrTreeSnapshot, _TOKEN_RE


_OWNER_RE = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")
_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")
_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
_BRANCH_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,119}$")
_MAX_GIT_OUTPUT = 4096
_MAX_FETCH_PACK_BYTES = 64 * 1024 * 1024
_MAX_GIT_FILE_BYTES = 5 * 1024 * 1024
_MAX_OBJECT_DB_BYTES = 128 * 1024 * 1024
_MAX_GIT_OBJECTS = 50000
_MAX_GIT_PACKS = 16
_MAX_HISTORY_DEPTH = 128
_MAX_DISK_FREE_RESERVE = 256 * 1024 * 1024
_MAX_GIT_CPU_SECONDS = 60
_MAX_GIT_ADDRESS_SPACE = 1024 * 1024 * 1024
_MAX_WORKTREE_TOTAL_BYTES = 50 * 1024 * 1024
_MAX_WORKTREE_FILES = 5000
_MAX_OBJECT_DB_FILES = 100000
_MONITOR_INTERVAL_SECONDS = 0.2


class PrWorktreeError(RuntimeError):
    """PR worktree preparation failed closed."""


@dataclass(frozen=True)
class PreparedPrWorktree:
    number: int
    path: Path
    head_sha: str
    base_sha: str
    head_ref: str
    base_ref: str


def _apply_child_resource_limits(max_file_bytes: int) -> None:
    """Apply inherited per-process Git limits; never raise an existing OS limit."""
    if type(max_file_bytes) is not int or not 1 <= max_file_bytes <= _MAX_FETCH_PACK_BYTES:
        raise OSError("invalid child file-size limit")

    def lower_limit(kind: int, maximum: int) -> None:
        soft, hard = resource.getrlimit(kind)
        new_hard = maximum if hard == resource.RLIM_INFINITY else min(hard, maximum)
        new_soft = maximum if soft == resource.RLIM_INFINITY else min(soft, maximum)
        resource.setrlimit(kind, (min(new_soft, new_hard), new_hard))

    lower_limit(resource.RLIMIT_FSIZE, max_file_bytes)
    lower_limit(resource.RLIMIT_CPU, _MAX_GIT_CPU_SECONDS)
    if hasattr(resource, "RLIMIT_NOFILE"):
        lower_limit(resource.RLIMIT_NOFILE, 64)
    if hasattr(resource, "RLIMIT_CORE"):
        lower_limit(resource.RLIMIT_CORE, 0)
    # Bionic's dynamic linker can abort when RLIMIT_AS is lowered before exec.
    # Android retains the other per-process and aggregate-tree resource bounds.
    if hasattr(sys, "getandroidapilevel"):
        return
    if not hasattr(resource, "RLIMIT_AS"):
        raise OSError("address-space resource limit is unavailable")
    lower_limit(resource.RLIMIT_AS, _MAX_GIT_ADDRESS_SPACE)


def _safe_ref(value: str) -> bool:
    if not isinstance(value, str) or not _BRANCH_RE.fullmatch(value):
        return False
    parts = value.split("/")
    return not (
        any(part in {"", ".", ".."} or part.startswith(".")
            or part.endswith(".") or part.endswith(".lock") for part in parts)
        or ".." in value or "//" in value or "@{" in value
    )


def _ensure_private_dir(path: Path, *, owner_uid: int) -> None:
    try:
        path.mkdir(mode=0o700)
    except FileExistsError:
        pass
    except OSError as exc:
        raise PrWorktreeError("private TAB directory could not be created") from exc
    try:
        info = path.lstat()
    except OSError as exc:
        raise PrWorktreeError("private TAB directory is unavailable") from exc
    if (not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode)
            or info.st_uid != owner_uid or info.st_mode & 0o077):
        raise PrWorktreeError("private TAB directory failed owner, type or mode checks")


class PrWorktreeManager:
    """Fetch one PR ref into a dedicated bare mirror and create a detached worktree."""

    def __init__(
        self,
        *,
        home: str | Path,
        owner: str,
        repo: str,
        git_executable: str = "git",
        timeout_seconds: int = 30,
        allowed_base_refs: tuple[str, ...] = ("main",),
        allowed_head_prefixes: tuple[str, ...] = ("feat/", "feature/", "fix/", "docs/", "chore/"),
        fetch_token: str | None = None,
    ):
        self.home = Path(home).expanduser()
        if (not self.home.is_absolute() or not isinstance(owner, str) or not _OWNER_RE.fullmatch(owner)
                or not isinstance(repo, str) or not _REPO_RE.fullmatch(repo)):
            raise PrWorktreeError("invalid HOME or repository selector")
        if type(timeout_seconds) is not int or not 1 <= timeout_seconds <= 60:
            raise PrWorktreeError("timeout_seconds must be in 1..60")
        if (not isinstance(git_executable, str) or not git_executable
                or (git_executable != "git" and not Path(git_executable).is_absolute())):
            raise PrWorktreeError("git executable must be the legacy name or an absolute trusted path")
        self.owner = owner
        self.repo = repo
        self.repository = f"{owner}/{repo}"
        self.git_executable = git_executable
        if (not isinstance(allowed_base_refs, tuple) or not allowed_base_refs
                or any(not _safe_ref(item) for item in allowed_base_refs)):
            raise PrWorktreeError("allowed_base_refs must be a non-empty tuple of safe refs")
        if (not isinstance(allowed_head_prefixes, tuple) or not allowed_head_prefixes
                or any(not isinstance(item, str) or not item.endswith("/") for item in allowed_head_prefixes)):
            raise PrWorktreeError("allowed_head_prefixes must be a non-empty tuple of branch prefixes")
        if fetch_token is not None and (not isinstance(fetch_token, str) or not _TOKEN_RE.fullmatch(fetch_token)):
            raise PrWorktreeError("fetch token is not a valid fine-grained PAT")
        self.fetch_token = fetch_token
        self.allowed_base_refs = allowed_base_refs
        self.allowed_head_prefixes = allowed_head_prefixes
        self.timeout_seconds = timeout_seconds
        self.uid = os.getuid()
        self.root = self.home / ".local" / "share" / "termoose" / "tab"
        self.mirror = self.root / "mirror.git"
        self.worktrees = self.root / "worktrees"

    def _ensure_layout(self) -> None:
        _ensure_private_dir(self.home, owner_uid=self.uid)
        current = self.home
        for part in (".local", "share", "termoose", "tab", "worktrees"):
            current = current / part
            _ensure_private_dir(current, owner_uid=self.uid)

    def _env(self) -> dict[str, str]:
        env = {
            "HOME": str(self.home),
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_OPTIONAL_LOCKS": "0",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_ATTR_NOSYSTEM": "1",
            "GIT_ALLOW_PROTOCOL": "https",
        }
        for key in ("PATH", "TMPDIR", "LANG", "LC_ALL"):
            value = os.environ.get(key)
            if value:
                env[key] = value
        return env

    def _git(self, *args: str, git_dir: bool = True, include_fetch_token: bool = False,
             file_size_limit: int = _MAX_GIT_FILE_BYTES, monitor: str | None = None,
             monitor_path: Path | None = None) -> bytes:
        prefix = [self.git_executable]
        if git_dir:
            prefix.extend(["--git-dir", str(self.mirror)])
        prefix.extend(["-c", "protocol.ext.allow=never",
                       "-c", "core.hooksPath=/dev/null",
                       "-c", "credential.helper="])
        env = self._env()
        if include_fetch_token and self.fetch_token is not None:
            env["GIT_CONFIG_COUNT"] = "1"
            env["GIT_CONFIG_KEY_0"] = "http.https://github.com/.extraheader"
            basic_payload = base64.b64encode(
                f"x-access-token:{self.fetch_token}".encode("ascii")
            ).decode("ascii")
            env["GIT_CONFIG_VALUE_0"] = f"AUTHORIZATION: Basic {basic_payload}"
        command = [*prefix, *args]
        if monitor is not None:
            if monitor_path is None or monitor not in {"objects", "worktree"}:
                raise PrWorktreeError("monitored Git operation has an invalid local monitor")
            max_bytes = _MAX_OBJECT_DB_BYTES if monitor == "objects" else _MAX_WORKTREE_TOTAL_BYTES
            max_files = _MAX_OBJECT_DB_FILES if monitor == "objects" else _MAX_WORKTREE_FILES
            self._run_monitored_git(
                command, env=env, file_size_limit=file_size_limit,
                monitor_path=monitor_path, max_bytes=max_bytes,
                max_files=max_files, ignore_git_marker=monitor == "worktree",
            )
            return b""
        try:
            result = subprocess.run(
                command,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                env=env,
                timeout=self.timeout_seconds,
                check=False,
                preexec_fn=lambda: _apply_child_resource_limits(file_size_limit),
            )
        except (OSError, subprocess.SubprocessError, subprocess.TimeoutExpired):
            raise PrWorktreeError("bounded Git operation failed or timed out") from None
        if result.returncode != 0:
            raise PrWorktreeError("bounded Git operation returned a failure status")
        if len(result.stdout) > _MAX_GIT_OUTPUT:
            raise PrWorktreeError("Git output exceeded the local bound")
        return result.stdout

    def _directory_usage(
        self,
        path: Path,
        *,
        max_bytes: int,
        max_files: int,
        ignore_git_marker: bool = False,
        allow_transient_missing: bool = False,
    ) -> tuple[int, int]:
        try:
            root_info = path.lstat()
        except FileNotFoundError:
            if allow_transient_missing:
                return 0, 0
            raise PrWorktreeError("monitored directory could not be inspected") from None
        except OSError:
            raise PrWorktreeError("monitored directory could not be inspected") from None
        if not stat.S_ISDIR(root_info.st_mode) or stat.S_ISLNK(root_info.st_mode) or root_info.st_uid != self.uid:
            raise PrWorktreeError("monitored path is not a trusted local directory")
        total_bytes = 0
        file_count = 0
        def walk_error(error: OSError) -> None:
            # Git may atomically create/remove object or checkout directories
            # while the bounded monitor samples the tree. A transient ENOENT
            # is tolerated only during those live samples; the final scan
            # after Git exits remains strict.
            if allow_transient_missing and error.errno == errno.ENOENT:
                return
            raise PrWorktreeError("monitored tree could not be enumerated")

        for root, dirs, files in os.walk(
            path, topdown=True, followlinks=False, onerror=walk_error,
        ):
            root_path = Path(root)
            relative_root = root_path.relative_to(path)
            for name in list(dirs):
                if ignore_git_marker and relative_root == Path(".") and name == ".git":
                    raise PrWorktreeError("worktree Git marker must be a regular file, not a directory")
                item = root_path / name
                try:
                    info = item.lstat()
                except FileNotFoundError:
                    if allow_transient_missing:
                        dirs.remove(name)
                        continue
                    raise PrWorktreeError("monitored directory entry could not be inspected") from None
                except OSError:
                    raise PrWorktreeError("monitored directory entry could not be inspected") from None
                if not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode) or info.st_uid != self.uid:
                    raise PrWorktreeError("monitored tree contains a symlink or untrusted directory")
            for name in files:
                if ignore_git_marker and relative_root == Path(".") and name == ".git":
                    continue
                item = root_path / name
                try:
                    info = item.lstat()
                except FileNotFoundError:
                    if allow_transient_missing:
                        continue
                    raise PrWorktreeError("monitored file entry could not be inspected") from None
                except OSError:
                    raise PrWorktreeError("monitored file entry could not be inspected") from None
                if (not stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode)
                        or info.st_uid != self.uid or info.st_nlink != 1):
                    raise PrWorktreeError("monitored tree contains a symlink, special or untrusted file")
                total_bytes += info.st_size
                file_count += 1
                if total_bytes > max_bytes or file_count > max_files:
                    raise PrWorktreeError("monitored tree exceeded its aggregate byte or file-count budget")
        return total_bytes, file_count

    @staticmethod
    def _terminate_process_group(process: subprocess.Popen[bytes]) -> None:
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            return
        try:
            process.wait(timeout=1)
        except subprocess.TimeoutExpired:
            pass
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            pass

    def _run_monitored_git(
        self,
        command: list[str],
        *,
        env: dict[str, str],
        file_size_limit: int,
        monitor_path: Path,
        max_bytes: int,
        max_files: int,
        ignore_git_marker: bool = False,
    ) -> None:
        try:
            process = subprocess.Popen(
                command,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                env=env,
                close_fds=True,
                start_new_session=True,
                preexec_fn=lambda: _apply_child_resource_limits(file_size_limit),
            )
        except (OSError, subprocess.SubprocessError):
            raise PrWorktreeError("monitored Git operation could not start") from None
        deadline = time.monotonic() + self.timeout_seconds
        blocked_reason: str | None = None
        try:
            while process.poll() is None:
                if time.monotonic() >= deadline:
                    blocked_reason = "monitored Git operation timed out"
                    break
                total_bytes, file_count = self._directory_usage(
                    monitor_path, max_bytes=max_bytes, max_files=max_files,
                    ignore_git_marker=ignore_git_marker,
                    allow_transient_missing=True,
                )
                if total_bytes > max_bytes or file_count > max_files:
                    blocked_reason = "monitored Git operation exceeded its aggregate resource budget"
                    break
                time.sleep(_MONITOR_INTERVAL_SECONDS)
            if blocked_reason:
                self._terminate_process_group(process)
                raise PrWorktreeError(blocked_reason)
            return_code = process.wait(timeout=2)
        except PrWorktreeError:
            self._terminate_process_group(process)
            raise
        except (OSError, subprocess.SubprocessError):
            self._terminate_process_group(process)
            raise PrWorktreeError("monitored Git operation failed or timed out") from None
        total_bytes, file_count = self._directory_usage(
            monitor_path, max_bytes=max_bytes, max_files=max_files,
            ignore_git_marker=ignore_git_marker,
        )
        if total_bytes > max_bytes or file_count > max_files:
            raise PrWorktreeError("monitored Git operation exceeded its final resource budget")
        if return_code != 0:
            raise PrWorktreeError("monitored Git operation returned a failure status")

    def _object_database_metrics(self) -> tuple[int, int, int]:
        output = self._git("count-objects", "-v").decode("ascii", "strict")
        values: dict[str, int] = {}
        for line in output.splitlines():
            key, separator, raw = line.partition(":")
            if separator and key in {"count", "size", "in-pack", "packs", "size-pack"}:
                value = raw.strip()
                if not value.isdigit():
                    raise PrWorktreeError("Git object database metrics are malformed")
                values[key] = int(value)
        required = {"count", "size", "in-pack", "packs", "size-pack"}
        if not required.issubset(values):
            raise PrWorktreeError("Git object database metrics are incomplete")
        objects = values["count"] + values["in-pack"]
        bytes_total = (values["size"] + values["size-pack"]) * 1024
        return objects, bytes_total, values["packs"]

    def _check_disk_reserve(self) -> None:
        try:
            free = shutil.disk_usage(self.root).free
        except OSError:
            raise PrWorktreeError("available disk space could not be checked") from None
        if free < _MAX_DISK_FREE_RESERVE:
            raise PrWorktreeError("free disk space is below the local verifier reserve")

    def _verify_tree_materialization(self, destination: Path, snapshot: PrTreeSnapshot) -> None:
        try:
            root_info = destination.lstat()
            marker_info = (destination / ".git").lstat()
        except OSError:
            raise PrWorktreeError("cached worktree root or Git marker is unavailable") from None
        if (not stat.S_ISDIR(root_info.st_mode) or stat.S_ISLNK(root_info.st_mode)
                or root_info.st_uid != self.uid or root_info.st_mode & 0o077):
            raise PrWorktreeError("cached worktree root failed owner/type/mode checks")
        if (not stat.S_ISREG(marker_info.st_mode) or stat.S_ISLNK(marker_info.st_mode)
                or marker_info.st_uid != self.uid or marker_info.st_nlink != 1):
            raise PrWorktreeError("cached worktree Git marker failed validation")
        entry_count = 0
        file_count = 0
        total_bytes = 0
        max_file_bytes = 0
        max_depth = 0
        def walk_error(_error: OSError) -> None:
            raise PrWorktreeError("materialized worktree could not be enumerated")

        for root, dirs, files in os.walk(
            destination, topdown=True, followlinks=False, onerror=walk_error,
        ):
            root_path = Path(root)
            relative_root = root_path.relative_to(destination)
            for name in list(dirs):
                if relative_root == Path(".") and name == ".git":
                    raise PrWorktreeError("materialized worktree Git marker must be a regular file")
                path = root_path / name
                try:
                    info = path.lstat()
                except OSError:
                    raise PrWorktreeError("materialized worktree directory could not be inspected") from None
                if (not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode)
                        or info.st_uid != self.uid):
                    raise PrWorktreeError("materialized worktree contains a symlink or special directory")
                entry_count += 1
                if entry_count > snapshot.entry_count:
                    raise PrWorktreeError("materialized worktree exceeded its preflight entry-count budget")
            for name in files:
                if relative_root == Path(".") and name == ".git":
                    continue
                path = root_path / name
                try:
                    info = path.lstat()
                except OSError:
                    raise PrWorktreeError("materialized worktree file could not be inspected") from None
                if (not stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode)
                        or info.st_uid != self.uid or info.st_nlink != 1
                        or info.st_size > _MAX_GIT_FILE_BYTES):
                    raise PrWorktreeError("materialized worktree contains a symlink, special or oversized file")
                entry_count += 1
                file_count += 1
                total_bytes += info.st_size
                max_file_bytes = max(max_file_bytes, info.st_size)
                depth = len((relative_root / name).parts)
                max_depth = max(max_depth, depth)
                if (entry_count > snapshot.entry_count or file_count > snapshot.file_count
                        or total_bytes > snapshot.total_file_bytes
                        or max_file_bytes > snapshot.max_file_bytes
                        or max_depth > snapshot.max_path_depth):
                    raise PrWorktreeError("materialized worktree exceeded its preflight tree budget")
        if (entry_count != snapshot.entry_count or file_count != snapshot.file_count
                or total_bytes != snapshot.total_file_bytes
                or max_file_bytes != snapshot.max_file_bytes):
            raise PrWorktreeError("materialized worktree does not match the preflight tree entries, counts and bytes")

    def _ensure_mirror(self) -> None:
        try:
            info = self.mirror.lstat()
        except FileNotFoundError:
            self._git("init", "--bare", str(self.mirror), git_dir=False)
            try:
                self.mirror.chmod(0o700)
                info = self.mirror.lstat()
            except OSError:
                raise PrWorktreeError("bare mirror could not be secured") from None
        except OSError:
            raise PrWorktreeError("bare mirror is unavailable") from None
        if (not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode)
                or info.st_uid != self.uid or info.st_mode & 0o077):
            raise PrWorktreeError("bare mirror failed owner, type or mode checks")

        objects_dir = self.mirror / "objects"
        try:
            objects_info = objects_dir.lstat()
        except OSError:
            raise PrWorktreeError("Git object directory is unavailable") from None
        if (not stat.S_ISDIR(objects_info.st_mode) or stat.S_ISLNK(objects_info.st_mode)
                or objects_info.st_uid != self.uid):
            raise PrWorktreeError("Git object directory failed owner/type checks")

        for alternate in (
            self.mirror / "objects" / "info" / "alternates",
            self.mirror / "objects" / "info" / "http-alternates",
        ):
            try:
                alternate.lstat()
            except FileNotFoundError:
                continue
            except OSError:
                raise PrWorktreeError("Git object alternate configuration could not be inspected") from None
            raise PrWorktreeError("Git object alternates are not permitted by the local fetch budget")

        self._directory_usage(
            self.mirror / "objects",
            max_bytes=_MAX_OBJECT_DB_BYTES,
            max_files=_MAX_OBJECT_DB_FILES,
        )
        bare = self._git("rev-parse", "--is-bare-repository").decode("ascii", "strict").strip()
        if bare != "true":
            raise PrWorktreeError("local mirror is not a bare repository")
        expected_url = f"https://github.com/{self.repository}.git"
        try:
            actual_url = self._git("remote", "get-url", "origin").decode("utf-8").strip()
        except PrWorktreeError:
            self._git("remote", "add", "origin", expected_url)
            actual_url = self._git("remote", "get-url", "origin").decode("utf-8").strip()
        if actual_url != expected_url:
            raise PrWorktreeError("bare mirror origin does not match the repository allowlist")

    def _verify_existing_worktree(self, destination: Path, expected_head: str) -> None:
        try:
            info = destination.lstat()
        except OSError:
            raise PrWorktreeError("PR worktree destination is unavailable") from None
        if (not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode)
                or info.st_uid != self.uid or info.st_mode & 0o077):
            raise PrWorktreeError("PR worktree failed owner, type or mode checks")
        git_marker = destination / ".git"
        try:
            marker_info = git_marker.lstat()
        except OSError:
            raise PrWorktreeError("PR worktree Git marker is unavailable") from None
        if (not stat.S_ISREG(marker_info.st_mode) or stat.S_ISLNK(marker_info.st_mode)
                or marker_info.st_uid != self.uid or marker_info.st_nlink != 1):
            raise PrWorktreeError("PR worktree Git marker failed validation")

        def run_git(*args: str, permitted_codes: tuple[int, ...] = (0,)) -> tuple[int, bytes]:
            try:
                result = subprocess.run(
                    [self.git_executable, "-C", str(destination), *args],
                    stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL, env=self._env(),
                    timeout=self.timeout_seconds, check=False,
                    preexec_fn=lambda: _apply_child_resource_limits(_MAX_GIT_FILE_BYTES),
                )
            except (OSError, subprocess.SubprocessError, subprocess.TimeoutExpired):
                raise PrWorktreeError("PR worktree verification failed or timed out") from None
            if result.returncode not in permitted_codes or len(result.stdout) > _MAX_GIT_OUTPUT:
                raise PrWorktreeError("PR worktree verification returned an invalid result")
            return result.returncode, result.stdout

        try:
            top = Path(run_git("rev-parse", "--show-toplevel")[1].decode("utf-8", "strict").strip()).resolve(strict=True)
            git_dir = Path(run_git("rev-parse", "--git-dir")[1].decode("utf-8", "strict").strip()).resolve(strict=True)
            head = run_git("rev-parse", "--verify", "HEAD")[1].decode("ascii", "strict").strip()
            # Detached HEAD is required: exit status 1 with no output means HEAD
            # is not attached to any movable branch.
            detached_code, detached_ref = run_git("symbolic-ref", "--quiet", "HEAD", permitted_codes=(0, 1))
            status = run_git("status", "--porcelain", "--untracked-files=all", "--ignored=matching")[1]
            expected_top = destination.resolve(strict=True)
            expected_git_root = self.mirror.resolve(strict=True)
            git_dir.relative_to(expected_git_root)
        except (OSError, UnicodeDecodeError, ValueError):
            raise PrWorktreeError("PR worktree identity could not be verified") from None
        if top != expected_top or head != expected_head:
            raise PrWorktreeError("PR worktree identity or HEAD does not match the requested commit")
        if detached_code != 1 or detached_ref.strip():
            raise PrWorktreeError("PR worktree HEAD is attached to a movable branch")
        if status:
            raise PrWorktreeError("PR worktree is not clean")

    def prepare(
        self,
        *,
        number: int,
        head_ref: str,
        head_sha: str,
        base_ref: str,
        base_sha: str,
        tree_snapshot: PrTreeSnapshot | None = None,
    ) -> PreparedPrWorktree:
        if type(number) is not int or number < 1:
            raise PrWorktreeError("invalid pull request number")
        if (not _safe_ref(head_ref) or not _safe_ref(base_ref)
                or base_ref not in self.allowed_base_refs
                or not any(head_ref.startswith(prefix) for prefix in self.allowed_head_prefixes)
                or not isinstance(head_sha, str) or not _SHA_RE.fullmatch(head_sha)
                or not isinstance(base_sha, str) or not _SHA_RE.fullmatch(base_sha)
                or (tree_snapshot is not None
                    and (not isinstance(tree_snapshot, PrTreeSnapshot)
                         or tree_snapshot.commit_sha != head_sha
                         or not _SHA_RE.fullmatch(tree_snapshot.tree_sha)
                         or type(tree_snapshot.entry_count) is not int
                         or not 0 <= tree_snapshot.entry_count <= 10000
                         or type(tree_snapshot.file_count) is not int
                         or not 0 <= tree_snapshot.file_count <= 5000
                         or type(tree_snapshot.total_file_bytes) is not int
                         or not 0 <= tree_snapshot.total_file_bytes <= 50 * 1024 * 1024
                         or type(tree_snapshot.max_file_bytes) is not int
                         or not 0 <= tree_snapshot.max_file_bytes <= _MAX_GIT_FILE_BYTES
                         or tree_snapshot.file_count > tree_snapshot.entry_count
                         or tree_snapshot.max_file_bytes > tree_snapshot.total_file_bytes
                         or type(tree_snapshot.max_path_depth) is not int
                         or not 0 <= tree_snapshot.max_path_depth <= 32))):
            raise PrWorktreeError("PR ref or commit SHA failed local allowlist validation")
        if head_ref in {"main", "master"}:
            raise PrWorktreeError("protected branch cannot be used as PR head")

        self._ensure_layout()
        self._ensure_mirror()
        self._check_disk_reserve()
        destination = self.worktrees / f"pr-{number}-{head_sha[:12]}"
        if (destination.exists() or destination.is_symlink()) and tree_snapshot is not None:
            self._verify_tree_materialization(destination, tree_snapshot)
        objects_before, bytes_before, packs_before = self._object_database_metrics()
        if (objects_before > _MAX_GIT_OBJECTS or bytes_before > _MAX_OBJECT_DB_BYTES
                or packs_before > _MAX_GIT_PACKS):
            raise PrWorktreeError("existing Git object database exceeds local resource budgets")

        head_target = f"refs/tab/pulls/{number}"
        base_target = f"refs/tab/bases/{base_ref}"
        shallow_state = self._git(
            "rev-parse", "--is-shallow-repository",
        ).decode("ascii", "strict").strip()
        if shallow_state not in {"true", "false"}:
            raise PrWorktreeError("Git mirror shallow state is invalid")
        history_limit = (
            f"--deepen={_MAX_HISTORY_DEPTH}"
            if shallow_state == "true"
            else f"--depth={_MAX_HISTORY_DEPTH}"
        )
        try:
            self._git(
                "fetch", "--quiet", "--no-tags", history_limit,
                "origin",
                f"+refs/pull/{number}/head:{head_target}",
                f"+refs/heads/{base_ref}:{base_target}",
                include_fetch_token=True,
                file_size_limit=_MAX_FETCH_PACK_BYTES,
                monitor="objects",
                monitor_path=self.mirror / "objects",
            )
        finally:
            # The fetch-only credential is not retained for checkout/audit commands.
            self.fetch_token = None
        self._check_disk_reserve()
        fetched_head = self._git("rev-parse", "--verify", f"{head_target}^{{commit}}").decode("ascii").strip()
        fetched_base = self._git("rev-parse", "--verify", f"{base_target}^{{commit}}").decode("ascii").strip()
        if fetched_head != head_sha:
            raise PrWorktreeError("GitHub PR head changed or did not match the fetched commit")
        # The PR's pinned base SHA may legitimately be behind the current base
        # branch tip. Accept only a fast-forward relationship: the exact pinned
        # base must remain an ancestor of the freshly fetched allowlisted base
        # ref. A force-push, rewrite, unrelated history, or insufficient bounded
        # history fails closed.
        try:
            fetched_base_ancestor = self._git(
                "merge-base", base_sha, fetched_base,
            ).decode("ascii", "strict").strip()
        except PrWorktreeError:
            raise PrWorktreeError(
                "pinned PR base is not an ancestor of the fetched base branch within the bounded fetch"
            ) from None
        if fetched_base_ancestor != base_sha:
            raise PrWorktreeError(
                "pinned PR base is not an ancestor of the fetched base branch within the bounded fetch"
            )
        try:
            merge_base = self._git(
                "merge-base", base_sha, head_sha,
            ).decode("ascii", "strict").strip()
        except PrWorktreeError:
            raise PrWorktreeError(
                "PR base/head have no common ancestor within the bounded fetch"
            ) from None
        if not _SHA_RE.fullmatch(merge_base):
            raise PrWorktreeError("PR base/head merge-base result is invalid")
        objects_after, bytes_after, packs_after = self._object_database_metrics()
        if (objects_after > _MAX_GIT_OBJECTS or bytes_after > _MAX_OBJECT_DB_BYTES
                or packs_after > _MAX_GIT_PACKS):
            raise PrWorktreeError("fetched Git object database exceeded local object/byte/pack budgets")
        if tree_snapshot is not None:
            fetched_tree = self._git(
                "rev-parse", "--verify", f"{head_sha}^{{tree}}",
            ).decode("ascii").strip()
            if fetched_tree != tree_snapshot.tree_sha:
                raise PrWorktreeError("fetched PR tree does not match the bounded GitHub tree snapshot")

        if destination.exists() or destination.is_symlink():
            if tree_snapshot is not None:
                self._verify_tree_materialization(destination, tree_snapshot)
            self._verify_existing_worktree(destination, head_sha)
        else:
            self._git(
                "worktree", "add", "--detach", "--quiet", str(destination), head_sha,
                monitor="worktree", monitor_path=destination,
            )
            try:
                destination.chmod(0o700)
            except OSError:
                raise PrWorktreeError("created PR worktree could not be secured") from None
            if tree_snapshot is not None:
                self._verify_tree_materialization(destination, tree_snapshot)
            self._verify_existing_worktree(destination, head_sha)

        self._check_disk_reserve()
        return PreparedPrWorktree(
            number=number,
            path=destination,
            head_sha=head_sha,
            base_sha=base_sha,
            head_ref=head_ref,
            base_ref=base_ref,
        )
