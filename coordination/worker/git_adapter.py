"""Git-native TAB transport. Uses argv-only subprocess calls; never invokes a shell."""
from __future__ import annotations

import json
import hashlib
import fnmatch
import os
import re
import selectors
import signal
import stat
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from .core import TaskValidationError, WorkerLock, WorkerLockError, _no_duplicate_pairs, validate_task

def _controlled_env(
    *, github_cli: bool = False, anonymous_fetch: bool = False, remote_name: str | None = None
) -> dict[str, str]:
    """Build a minimal subprocess environment; never inherit arbitrary task/worker vars."""
    if type(github_cli) is not bool or type(anonymous_fetch) is not bool:
        raise GitAdapterError("subprocess environment modes must be booleans")
    if github_cli and anonymous_fetch:
        raise GitAdapterError("GitHub CLI and anonymous Git fetch modes cannot be combined")
    allowed = ("PATH", "HOME", "TMPDIR", "LANG", "LC_ALL")
    if not anonymous_fetch:
        allowed = (*allowed, "SSH_AUTH_SOCK")
    env = {key: os.environ[key] for key in allowed if os.environ.get(key)}
    env["GIT_TERMINAL_PROMPT"] = "0"
    env["GIT_OPTIONAL_LOCKS"] = "0"
    env["GIT_CONFIG_NOSYSTEM"] = "1"
    if anonymous_fetch:
        if not isinstance(remote_name, str) or not re.fullmatch(r"[A-Za-z0-9._-]{1,40}", remote_name):
            raise GitAdapterError("anonymous fetch requires a validated remote name")
        # Remove inherited/global credentials here. Command-line overrides in
        # _git_config_args() also clear repository-local and URL-specific auth
        # settings, which environment-only config cannot reliably supersede.
        env["GIT_CONFIG_GLOBAL"] = os.devnull
        env["GIT_CONFIG_SYSTEM"] = os.devnull
        env["GIT_ALLOW_PROTOCOL"] = "https"
        env["GIT_ASKPASS"] = "false"
    if github_cli:
        env["GH_PROMPT_DISABLED"] = "1"
    return env


_SECRET_PATTERNS = (
    re.compile(rb"-----BEGIN (?:RSA |OPENSSH |EC |DSA )?PRIVATE KEY-----"),
    re.compile(rb"gh[pousr]_[A-Za-z0-9]{20,}"),
    re.compile(rb"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(rb"AKIA[0-9A-Z]{16}"),
    re.compile(rb"xox[baprs]-[A-Za-z0-9-]{10,}"),
)


TASK_RE = re.compile(r"^TAB-[0-9]{8}-[0-9]{3}$")
BRANCH_RE = re.compile(r"^(?:agent/goose|tab/claims)/TAB-[0-9]{8}-[0-9]{3}$")


class GitAdapterError(RuntimeError):
    """Transport or repository invariant failure."""


class ClaimNotCreatedError(GitAdapterError):
    """Claim was rejected before this worker created a remote claim ref."""


class ClaimResultUncertainError(GitAdapterError):
    """Remote claim mutation may have succeeded; preserve recovery artifacts."""


class PublishResultUncertainError(GitAdapterError):
    """Remote branch publication may have succeeded; never retry automatically."""


@dataclass(frozen=True)
class RemoteTask:
    task: dict[str, Any]
    sha256: str
    commit: str
    path: str


class GitOperationControl:
    """Bound a one-shot Git-only operation by deadline and an external stop file."""

    def __init__(
        self,
        *,
        budget_seconds: int = 120,
        max_tasks: int = 100,
        stop_file: str | Path | None = None,
    ):
        if type(budget_seconds) is not int or not 1 <= budget_seconds <= 600:
            raise GitAdapterError("budget_seconds must be an integer in 1..600")
        if type(max_tasks) is not int or not 1 <= max_tasks <= 1000:
            raise GitAdapterError("max_tasks must be an integer in 1..1000")
        self.deadline = time.monotonic() + budget_seconds
        self.max_tasks = max_tasks
        self.stop_file = Path(stop_file).expanduser() if stop_file is not None else None
        if self.stop_file is not None and not self.stop_file.is_absolute():
            raise GitAdapterError("stop file must use an absolute path")

    def check(self) -> float:
        if self.stop_file is not None:
            try:
                self.stop_file.lstat()
            except FileNotFoundError:
                pass
            except OSError as exc:
                raise GitAdapterError("stop-file state is unavailable; operation stopped") from exc
            else:
                raise GitAdapterError("one-shot operation stopped by stop file")
        remaining = self.deadline - time.monotonic()
        if remaining <= 0:
            raise GitAdapterError("one-shot operation budget exhausted")
        return remaining

    def timeout(self, configured: int | float) -> float:
        if type(configured) not in {int, float} or configured <= 0:
            raise GitAdapterError("Git command timeout must be positive")
        return min(float(configured), self.check())


def _prepare_anonymous_clone_config(repo: Path, remote: str) -> None:
    """Sanitize only the documented private, shallow, disposable poll-once clone."""
    canonical_url = "https://github.com/FrancescoCognome/termoose.git"
    if not isinstance(remote, str) or not re.fullmatch(r"[A-Za-z0-9._-]{1,40}", remote):
        raise GitAdapterError("anonymous fetch requires a validated remote name")

    supplied = Path(repo).expanduser()
    try:
        home_value = os.environ.get("HOME")
        if not home_value:
            raise OSError("HOME is unavailable")
        home = Path(home_value).resolve(strict=True)
        cache = home / ".cache"
        cache_stat = cache.lstat()
        if (stat.S_ISLNK(cache_stat.st_mode) or not stat.S_ISDIR(cache_stat.st_mode)
                or cache_stat.st_uid != os.getuid()):
            raise OSError("private cache directory is unavailable")
        if (not supplied.is_absolute() or supplied.parent != cache
                or not supplied.name.startswith("segretar-tab-pollonce.")
                or supplied.is_symlink()):
            raise OSError("checkout is not the documented disposable clone")
        repo_stat = supplied.lstat()
        if (not stat.S_ISDIR(repo_stat.st_mode) or repo_stat.st_uid != os.getuid()
                or stat.S_IMODE(repo_stat.st_mode) & 0o077
                or supplied.resolve(strict=True) != supplied):
            raise OSError("checkout is not a private local directory")

        git_dir = supplied / ".git"
        git_stat = git_dir.lstat()
        if not stat.S_ISDIR(git_stat.st_mode) or stat.S_ISLNK(git_stat.st_mode) or git_stat.st_uid != os.getuid():
            raise OSError("checkout does not contain a local Git directory")
        objects = git_dir / "objects"
        objects_stat = objects.lstat()
        if (not stat.S_ISDIR(objects_stat.st_mode) or stat.S_ISLNK(objects_stat.st_mode)
                or objects_stat.st_uid != os.getuid()):
            raise OSError("checkout object database is not a local directory")
        config = git_dir / "config"
        config_stat = config.lstat()
        if (not stat.S_ISREG(config_stat.st_mode) or stat.S_ISLNK(config_stat.st_mode)
                or config_stat.st_uid != os.getuid() or config_stat.st_nlink != 1):
            raise OSError("checkout Git config is not a private regular file")
        if (git_dir / "config.lock").exists() or (git_dir / "config.lock").is_symlink():
            raise OSError("checkout Git config is locked")
        shallow = git_dir / "shallow"
        shallow_stat = shallow.lstat()
        if (not stat.S_ISREG(shallow_stat.st_mode) or stat.S_ISLNK(shallow_stat.st_mode)
                or shallow_stat.st_uid != os.getuid() or shallow_stat.st_nlink != 1):
            raise OSError("checkout is not a shallow clone")
        with shallow.open("rb") as stream:
            shallow_data = stream.read(4097)
        shallow_lines = shallow_data.splitlines()
        if (not shallow_lines or len(shallow_data) > 4096
                or any(not re.fullmatch(rb"[0-9a-f]{40,64}", line) for line in shallow_lines)):
            raise OSError("checkout shallow boundary is invalid")
        head_path = git_dir / "HEAD"
        head_stat = head_path.lstat()
        if (not stat.S_ISREG(head_stat.st_mode) or stat.S_ISLNK(head_stat.st_mode)
                or head_stat.st_uid != os.getuid()):
            raise OSError("checkout HEAD is not a local regular file")
        head = head_path.read_text(encoding="ascii").strip()
        if head != "ref: refs/heads/main":
            raise OSError("checkout is not pinned to the main branch")

        env = _controlled_env(anonymous_fetch=True, remote_name=remote)
        url_result = subprocess.run(
            ["git", "config", "--file", str(config), "--no-includes", "--get-all", f"remote.{remote}.url"],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=5, env=env, check=False,
        )
        if url_result.returncode != 0 or url_result.stdout.splitlines() != [canonical_url]:
            raise GitAdapterError(
                "anonymous fetch is restricted to https://github.com/FrancescoCognome/termoose.git"
            )
        push_result = subprocess.run(
            ["git", "config", "--file", str(config), "--no-includes", "--get-all", f"remote.{remote}.pushurl"],
            stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=5, env=env, check=False,
        )
        if push_result.returncode not in {0, 1} or (
            push_result.returncode == 0 and push_result.stdout.splitlines() != [canonical_url]
        ):
            raise GitAdapterError("remote must have exactly one identical fetch and push URL")

        # Replace the disposable clone's entire local config atomically. This
        # removes URL-matched credential/HTTP settings and include directives
        # without touching the user's persistent checkout or external files.
        clean_config = (
            "[core]\n"
            "\trepositoryformatversion = 0\n"
            "\tfilemode = true\n"
            "\tbare = false\n"
            "\tlogallrefupdates = true\n"
            f'\n[remote "{remote}"]\n'
            f"\turl = {canonical_url}\n"
            f"\tfetch = +refs/heads/main:refs/remotes/{remote}/main\n"
        )
        fd = None
        temporary = None
        try:
            fd, temporary = tempfile.mkstemp(prefix=".tab-anonymous-config.", dir=git_dir)
            os.fchmod(fd, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
                fd = None
                stream.write(clean_config)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, config)
            temporary = None
        finally:
            if fd is not None:
                os.close(fd)
            if temporary is not None:
                try:
                    os.unlink(temporary)
                except FileNotFoundError:
                    pass
    except (OSError, subprocess.SubprocessError, UnicodeError) as exc:
        raise GitAdapterError(
            "anonymous fetch requires a private shallow clone under HOME/.cache/segretar-tab-pollonce.* "
            "with the canonical public remote"
        ) from exc


class GitTransport:
    """Small Git CLI adapter for a pre-provisioned, dedicated checkout.

    Normal mode delegates authentication to the user's configured SSH agent
    or Git credential helper. Opt-in anonymous mode is limited to the public
    Segretar IA HTTPS remote and disables credential helpers and auth headers.
    Credentials must never be embedded in remote URLs.
    """

    def __init__(
        self,
        repo: str | Path,
        remote: str = "origin",
        timeout: int = 30,
        control: GitOperationControl | None = None,
        anonymous_fetch: bool = False,
        allowed_remote_url: str | None = None,
    ):
        supplied_repo = Path(repo).expanduser()
        self.repo = supplied_repo.resolve()
        self.remote = remote
        self.timeout = timeout
        self.anonymous_fetch = anonymous_fetch
        if type(self.anonymous_fetch) is not bool:
            raise GitAdapterError("anonymous_fetch must be a boolean")
        if control is not None and not isinstance(control, GitOperationControl):
            raise GitAdapterError("invalid Git operation control")
        self.control = control
        if control is not None and control.stop_file is not None:
            stop_path = control.stop_file.resolve(strict=False)
            if stop_path == self.repo or self.repo in stop_path.parents:
                raise GitAdapterError("stop file must be outside the repository checkout")
        if not self.repo.is_dir():
            raise GitAdapterError("repository directory does not exist")
        if not re.fullmatch(r"[A-Za-z0-9._-]{1,40}", remote):
            raise GitAdapterError("invalid remote name")
        if self.anonymous_fetch:
            _prepare_anonymous_clone_config(supplied_repo, remote)
        self._git("rev-parse", "--is-inside-work-tree")
        fetch_urls = self._git("remote", "get-url", "--all", remote).stdout.splitlines()
        push_urls = self._git("remote", "get-url", "--push", "--all", remote).stdout.splitlines()
        if len(fetch_urls) != 1 or len(push_urls) != 1 or fetch_urls[0] != push_urls[0]:
            raise GitAdapterError("remote must have exactly one identical fetch and push URL")
        url = fetch_urls[0].strip()
        if allowed_remote_url is not None and (
            not isinstance(allowed_remote_url, str) or not allowed_remote_url
            or url != allowed_remote_url
        ):
            raise GitAdapterError("selected Git remote does not match the fixed publication repository")
        parsed = urlsplit(url)
        if self.anonymous_fetch and (
            parsed.scheme != "https"
            or parsed.netloc != "github.com"
            or parsed.path != "/FrancescoCognome/termoose.git"
            or parsed.query
            or parsed.fragment
            or parsed.username is not None
            or parsed.password is not None
        ):
            raise GitAdapterError(
                "anonymous fetch is restricted to https://github.com/FrancescoCognome/termoose.git"
            )
        if not url or chr(10) in url:
            raise GitAdapterError("invalid remote URL")
        if parsed.scheme in {"http", "https"}:
            if not parsed.hostname or parsed.username or parsed.password:
                raise GitAdapterError("invalid HTTPS remote; embedded credentials are forbidden")
        elif parsed.scheme == "ssh":
            if not parsed.hostname or parsed.username is None:
                raise GitAdapterError("invalid SSH remote")
        elif parsed.scheme == "file":
            if not Path(parsed.path).is_absolute():
                raise GitAdapterError("file remote must use an absolute path")
        elif parsed.scheme:
            raise GitAdapterError("unsupported Git remote protocol")
        elif not Path(url).is_absolute() and not re.fullmatch(
            r"(?:[A-Za-z0-9._-]+@)?[A-Za-z0-9.-]+:[A-Za-z0-9._/-]+", url
        ):
            raise GitAdapterError("unsupported Git remote URL form")

    def _git_env(self) -> dict[str, str]:
        return _controlled_env(
            anonymous_fetch=self.anonymous_fetch,
            remote_name=self.remote,
        )

    def _git_config_args(self) -> list[str]:
        args = [
            "-c", "core.hooksPath=/dev/null",
            "-c", "protocol.ext.allow=never",
        ]
        if self.anonymous_fetch:
            host = "https://github.com/"
            repository = "https://github.com/FrancescoCognome/termoose.git"
            overrides = (
                ("credential.helper", ""),
                ("http.extraHeader", ""),
                (f"http.{host}.extraHeader", ""),
                (f"http.{repository}.extraHeader", ""),
                ("http.proxy", ""),
                (f"http.{host}.proxy", ""),
                (f"http.{repository}.proxy", ""),
                ("http.sslVerify", "true"),
                (f"http.{host}.sslVerify", "true"),
                (f"http.{repository}.sslVerify", "true"),
                ("http.sslCAPath", ""),
                (f"http.{host}.sslCAPath", ""),
                (f"http.{repository}.sslCAPath", ""),
                ("http.followRedirects", "false"),
                (f"http.{host}.followRedirects", "false"),
                (f"http.{repository}.followRedirects", "false"),
                ("http.netrc", "false"),
                (f"http.{host}.netrc", "false"),
                (f"http.{repository}.netrc", "false"),
                ("http.cookieFile", ""),
                (f"http.{host}.cookieFile", ""),
                (f"http.{repository}.cookieFile", ""),
                ("http.saveCookies", "false"),
                (f"http.{host}.saveCookies", "false"),
                (f"http.{repository}.saveCookies", "false"),
                ("http.sslKey", ""),
                (f"http.{host}.sslKey", ""),
                (f"http.{repository}.sslKey", ""),
                ("credential.interactive", "false"),
                (f"remote.{self.remote}.proxy", ""),
            )
            for key, value in overrides:
                args.extend(["-c", f"{key}={value}"])
        return args

    def _git_bytes(self, *args: str) -> bytes:
        env = self._git_env()
        timeout = self.control.timeout(self.timeout) if self.control is not None else self.timeout
        try:
            result = subprocess.run(
                ["git", *self._git_config_args(), "-C", str(self.repo), *args], stdin=subprocess.DEVNULL,
                capture_output=True, timeout=timeout, env=env, check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise GitAdapterError("git object read unavailable or timed out") from exc
        if self.control is not None:
            self.control.check()
        if result.returncode:
            raise GitAdapterError("git object read failed")
        return result.stdout

    def _git_bytes_bounded(self, *args: str, max_output_bytes: int) -> bytes:
        """Read bounded Git stdout and terminate the whole process session on failure."""
        if type(max_output_bytes) is not int or max_output_bytes < 1:
            raise GitAdapterError("Git output limit must be a positive integer")
        env = self._git_env()
        timeout = self.control.timeout(self.timeout) if self.control is not None else self.timeout
        try:
            process = subprocess.Popen(
                ["git", *self._git_config_args(), "-C", str(self.repo), *args],
                stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                env=env, close_fds=True, shell=False, start_new_session=True,
            )
        except OSError as exc:
            raise GitAdapterError("bounded Git listing could not be started") from exc

        output = bytearray()
        selector = selectors.DefaultSelector()
        completed = False
        try:
            assert process.stdout is not None
            selector.register(process.stdout, selectors.EVENT_READ)
            deadline = time.monotonic() + timeout
            while selector.get_map():
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise GitAdapterError("bounded Git listing timed out")
                for key, _ in selector.select(min(0.2, remaining)):
                    chunk = os.read(
                        key.fileobj.fileno(),
                        min(65536, max_output_bytes + 1 - len(output)),
                    )
                    if not chunk:
                        selector.unregister(key.fileobj)
                        continue
                    output.extend(chunk)
                    if len(output) > max_output_bytes:
                        raise GitAdapterError("inbox tree listing exceeds the local output limit")
                if self.control is not None:
                    self.control.check()
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise GitAdapterError("bounded Git listing timed out")
            return_code = process.wait(timeout=remaining)
            completed = True
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise GitAdapterError("bounded Git listing unavailable or timed out") from exc
        finally:
            selector.close()
            # A Git wrapper/helper may exit while a descendant still holds
            # stdout open. Incomplete reads always terminate the whole session.
            if not completed:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError, OSError):
                    try:
                        process.kill()
                    except OSError:
                        pass
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except (ProcessLookupError, PermissionError, OSError):
                        try:
                            process.kill()
                        except OSError:
                            pass
                    try:
                        process.wait(timeout=2)
                    except subprocess.TimeoutExpired as exc:
                        raise GitAdapterError("bounded Git process group could not be reaped") from exc
            if process.stdout is not None:
                process.stdout.close()
        if return_code != 0:
            raise GitAdapterError("bounded Git listing failed")
        if self.control is not None:
            self.control.check()
        return bytes(output)

    def _git(self, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
        env = self._git_env()
        timeout = self.control.timeout(self.timeout) if self.control is not None else self.timeout
        try:
            result = subprocess.run(
                ["git", *self._git_config_args(), "-C", str(self.repo), *args],
                stdin=subprocess.DEVNULL,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                env=env,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise GitAdapterError(f"git operation unavailable or timed out: {args[0]}") from exc
        if self.control is not None:
            self.control.check()
        if check and result.returncode:
            # Git output can contain remote diagnostics; do not copy it into reports.
            raise GitAdapterError(f"git operation failed: {args[0]} (exit {result.returncode})")
        return result

    @staticmethod
    def _validate_ref(ref: str) -> str:
        if (not isinstance(ref, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._/-]{0,119}", ref)
                or any(part in {"", ".", ".."} for part in ref.split("/"))):
            raise GitAdapterError("invalid Git ref")
        return ref

    def _fetch_commit_unlocked(self, ref: str) -> str:
        self._git("fetch", "--no-tags", "--no-recurse-submodules", self.remote, ref)
        commit = self._git("rev-parse", "--verify", "FETCH_HEAD^{commit}").stdout.strip()
        if not re.fullmatch(r"[0-9a-f]{40,64}", commit):
            raise GitAdapterError("fetched base ref did not resolve to a full commit SHA")
        return commit

    def fetch_commit(self, ref: str) -> str:
        """Fetch one locally approved ref while holding the shared FETCH_HEAD lock."""
        ref = self._validate_ref(ref)
        try:
            with WorkerLock(self._worker_lock_path(), f"fetch-commit:{ref}"):
                return self._fetch_commit_unlocked(ref)
        except WorkerLockError as exc:
            raise GitAdapterError("another TAB Git operation is in progress; base fetch was not attempted") from exc

    def _worker_lock_path(self) -> Path:
        git_dir = self.repo / ".git"
        if git_dir.is_symlink() or not git_dir.is_dir():
            raise GitAdapterError("TAB requires a dedicated checkout with a real .git directory")
        return git_dir / "tab-worker.lock"

    def _fetch_tasks_unlocked(self, task_ref: str) -> list[RemoteTask]:
        task_ref = self._validate_ref(task_ref)
        self._git("fetch", "--no-tags", "--no-recurse-submodules", self.remote, task_ref)
        commit = self._git("rev-parse", "FETCH_HEAD").stdout.strip()
        max_entries = self.control.max_tasks if self.control is not None else 1000
        listing_limit = min(4 * 1024 * 1024, max(65536, max_entries * 4096))
        listing = self._git_bytes_bounded(
            "ls-tree", "-r", "-z", "--name-only", "FETCH_HEAD", "coordination/inbox",
            max_output_bytes=listing_limit,
        )
        if listing and not listing.endswith(b"\0"):
            raise GitAdapterError("inbox tree listing is incomplete")
        raw_names = listing.split(b"\0") if listing else []
        if raw_names and raw_names[-1] == b"":
            raw_names.pop()
        if len(raw_names) > max_entries:
            raise GitAdapterError("inbox exceeds the local one-shot entry limit")
        task_paths = [
            path.decode("ascii")
            for path in raw_names
            if re.fullmatch(rb"coordination/inbox/TAB-[0-9]{8}-[0-9]{3}\.json", path)
        ]
        tasks: list[RemoteTask] = []
        for path in task_paths:
            if self.control is not None:
                self.control.check()
            size_text = self._git("cat-file", "-s", f"FETCH_HEAD:{path}").stdout.strip()
            if not size_text.isdigit() or int(size_text) > 65536:
                raise GitAdapterError(f"task exceeds 64 KiB local policy limit: {Path(path).name}")
            encoded = self._git_bytes("show", f"FETCH_HEAD:{path}")
            try:
                raw = encoded.decode("utf-8", errors="strict")
                task = json.loads(raw, object_pairs_hook=_no_duplicate_pairs)
                validate_task(task)
            except (UnicodeError, json.JSONDecodeError, TaskValidationError) as exc:
                raise GitAdapterError(f"invalid task in inbox: {Path(path).name}") from exc
            if path != f"coordination/inbox/{task['task_id']}.json" or task["status"] != "pending":
                raise GitAdapterError(f"inbox task path/status mismatch: {Path(path).name}")
            tasks.append(RemoteTask(task, hashlib.sha256(encoded).hexdigest(), commit, path))
        return sorted(tasks, key=lambda item: item.task["task_id"])

    def fetch_tasks(self, task_ref: str = "main") -> list[RemoteTask]:
        task_ref = self._validate_ref(task_ref)
        try:
            with WorkerLock(self._worker_lock_path(), f"fetch-tasks:{task_ref}"):
                return self._fetch_tasks_unlocked(task_ref)
        except WorkerLockError as exc:
            raise GitAdapterError("another TAB Git operation is in progress; fetch was not attempted") from exc

    def inspect_claim_ref(self, task_id: str) -> str | None:
        """Read a claim ref without mutating refs or FETCH_HEAD."""
        if not isinstance(task_id, str) or not TASK_RE.fullmatch(task_id):
            raise GitAdapterError("invalid task ID")
        ref = f"refs/heads/tab/claims/{task_id}"
        result = self._git("ls-remote", "--heads", self.remote, ref, check=False)
        if result.returncode:
            raise GitAdapterError("remote claim inspection failed")
        lines = [line for line in result.stdout.splitlines() if line]
        if not lines:
            return None
        if len(lines) != 1:
            raise GitAdapterError("remote claim inspection returned an ambiguous result")
        fields = lines[0].split("\t")
        if (len(fields) != 2 or fields[1] != ref
                or not re.fullmatch(r"[0-9a-f]{40,64}", fields[0])):
            raise GitAdapterError("remote claim inspection returned an invalid ref")
        return fields[0]

    def claim(
        self, task_id: str, task_ref: str = "main", state_dir: str | Path | None = None,
        expected_task_sha256: str | None = None,
        expected_task_commit: str | None = None,
    ) -> str:
        """Create a claim ref and classify pre-mutation vs uncertain outcomes."""
        if self.anonymous_fetch:
            raise GitAdapterError("anonymous Git transport is read-only")
        mutation_started = False
        try:
            if not TASK_RE.fullmatch(task_id):
                raise GitAdapterError("invalid task ID")
            if expected_task_sha256 is not None and (
                not isinstance(expected_task_sha256, str)
                or not re.fullmatch(r"[0-9a-f]{64}", expected_task_sha256)
            ):
                raise GitAdapterError("expected task digest must be a full lowercase SHA-256")
            if expected_task_commit is not None and (
                not isinstance(expected_task_commit, str)
                or not re.fullmatch(r"[0-9a-f]{40,64}", expected_task_commit)
            ):
                raise GitAdapterError("expected task commit must be a full Git commit SHA")
            lock_path = self._worker_lock_path()
            legacy_lock_path = Path(state_dir or self.repo / ".git") / "tab-worker.lock"
            if legacy_lock_path != lock_path and (legacy_lock_path.exists() or legacy_lock_path.is_symlink()):
                raise GitAdapterError("legacy claim lock exists; manual recovery required")
            with WorkerLock(lock_path, f"claim:{task_id}"):
                matches = [item for item in self._fetch_tasks_unlocked(task_ref) if item.task["task_id"] == task_id]
                if len(matches) != 1:
                    raise GitAdapterError("task not found uniquely in pending inbox")
                task = matches[0]
                if expected_task_sha256 is not None and task.sha256 != expected_task_sha256:
                    raise GitAdapterError("task changed after policy planning; no claim was created")
                if expected_task_commit is not None and task.commit != expected_task_commit:
                    raise GitAdapterError("task inbox commit changed after policy planning; no claim was created")
                tree = self._git("rev-parse", f"{task.commit}^{{tree}}").stdout.strip()
                import secrets
                claim = {
                    "protocol": "TAB-claim-v1",
                    "task_id": task_id,
                    "task_sha256": task.sha256,
                    "task_commit": task.commit,
                    "claim_nonce": secrets.token_hex(16),
                }
                message = json.dumps(claim, sort_keys=True, separators=(",", ":"))
                commit = self._git(
                    "-c", "user.name=TAB Worker",
                    "-c", "user.email=tab-worker@localhost",
                    "commit-tree", tree, "-p", task.commit, "-m", message,
                ).stdout.strip()
                ref = f"refs/heads/tab/claims/{task_id}"
                # From this point onward, a transport error can no longer prove
                # that the remote ref was not created.
                mutation_started = True
                pushed = self._git(
                    "push", f"--force-with-lease={ref}:", self.remote,
                    f"{commit}:{ref}", check=False,
                )
                remote = self._git("ls-remote", "--heads", self.remote, ref, check=False)
                if remote.returncode:
                    raise ClaimResultUncertainError(
                        "claim result uncertain; stop and inspect remote manually"
                    )
                remote_sha = remote.stdout.split()[0] if remote.stdout.split() else ""
                if not remote_sha:
                    # An empty read-back is not proof of rejection: even a
                    # successful push followed by an empty ls-remote is
                    # contradictory and must be recovered manually.
                    raise ClaimResultUncertainError(
                        "claim push/read-back did not confirm a remote claim ref"
                    )
                if remote_sha != commit:
                    raise ClaimNotCreatedError(
                        "task already claimed by another worker; no takeover attempted"
                    )
                return commit
        except (ClaimNotCreatedError, ClaimResultUncertainError):
            raise
        except (WorkerLockError, OSError) as exc:
            if mutation_started:
                raise ClaimResultUncertainError(
                    "claim operation failed after mutation began; preserve artifacts and inspect remote manually"
                ) from exc
            raise ClaimNotCreatedError(
                "claim lock or local preflight failed; no remote mutation was attempted"
            ) from exc
        except GitAdapterError as exc:
            if mutation_started:
                raise ClaimResultUncertainError(
                    "claim mutation outcome is uncertain; preserve artifacts and inspect remote manually"
                ) from exc
            raise ClaimNotCreatedError(
                "claim was not created; no remote mutation was attempted"
            ) from exc

    def push_snapshot_commit(self, branch: str, expected_base: str, commit_sha: str) -> str:
        """Create a remote task branch only when absent, then verify its exact SHA.

        The empty force-with-lease is a create-if-absent compare-and-swap. It
        cannot update or overwrite an existing remote ref; no force update is
        permitted. Any uncertain post-push result requires manual recovery.
        """
        if self.anonymous_fetch:
            raise GitAdapterError("anonymous Git transport is read-only")
        if not BRANCH_RE.fullmatch(branch) or not branch.startswith("agent/goose/"):
            raise GitAdapterError("only agent/goose/TAB-... branches may be published")
        if not re.fullmatch(r"[0-9a-f]{40,64}", expected_base):
            raise GitAdapterError("expected base must be a full commit SHA")
        if not re.fullmatch(r"[0-9a-f]{40,64}", commit_sha):
            raise GitAdapterError("snapshot commit must be a full commit SHA")
        mutation_started = False
        try:
            with WorkerLock(self._worker_lock_path(), f"publish:{branch}"):
                self._git("cat-file", "-e", f"{commit_sha}^{{commit}}")
                parents = self._git("rev-list", "--parents", "-n", "1", commit_sha).stdout.strip().split()
                if parents != [commit_sha, expected_base]:
                    raise GitAdapterError("publication requires one snapshot commit parented directly to the approved base")
                ancestor = self._git("merge-base", "--is-ancestor", expected_base, commit_sha, check=False)
                if ancestor.returncode:
                    raise GitAdapterError("snapshot is not descended from the approved base")
                raw_paths = self._git_bytes("diff", "--name-only", "-z", f"{expected_base}...{commit_sha}", "--")
                paths = [item.decode("utf-8", "strict") for item in raw_paths.split(bytes([0])) if item]
                if not paths:
                    raise GitAdapterError("refusing to publish an empty task snapshot")
                for path in paths:
                    if (path.startswith("/") or chr(92) in path
                            or any(part in {"", ".", "..", ".git"} for part in path.split("/"))
                            or any(ord(char) < 32 or ord(char) == 127 for char in path)):
                        raise GitAdapterError("snapshot contains an unsafe repository path")
                diff = self._git_bytes(
                    "diff", "--no-ext-diff", "--binary", f"{expected_base}...{commit_sha}", "--"
                )
                if any(pattern.search(diff) for pattern in _SECRET_PATTERNS):
                    raise GitAdapterError("secret pattern detected in snapshot diff; publication blocked")

                ref = f"refs/heads/{branch}"
                before = self._git("ls-remote", "--heads", self.remote, ref, check=False)
                if before.returncode:
                    raise GitAdapterError("could not verify remote task branch absence; no push attempted")
                if before.stdout.strip():
                    raise GitAdapterError("remote task branch already exists; manual recovery required")

                mutation_started = True
                pushed = self._git(
                    "push", f"--force-with-lease={ref}:", self.remote,
                    f"{commit_sha}:{ref}", check=False,
                )
                readback = self._git("ls-remote", "--heads", self.remote, ref, check=False)
                lines = readback.stdout.splitlines()
                if (pushed.returncode != 0 or readback.returncode != 0
                        or len(lines) != 1 or lines[0].split() != [commit_sha, ref]):
                    raise PublishResultUncertainError(
                        "task branch push/read-back is uncertain; preserve artifacts and inspect the remote manually"
                    )
                return commit_sha
        except PublishResultUncertainError:
            raise
        except (WorkerLockError, OSError) as exc:
            if mutation_started:
                raise PublishResultUncertainError(
                    "task branch publication outcome is uncertain; inspect the remote manually"
                ) from exc
            raise GitAdapterError("task branch publication could not be completed safely") from exc

    def push_task_branch(
        self, branch: str, expected_base: str, include: list[str], exclude: list[str] | None = None
    ) -> str:
        """Publish only a clean, base-anchored branch whose diff stays in task scope."""
        if self.anonymous_fetch:
            raise GitAdapterError("anonymous Git transport is read-only")
        if not BRANCH_RE.fullmatch(branch) or not branch.startswith("agent/goose/"):
            raise GitAdapterError("only agent/goose/TAB-... branches may be published")
        if not re.fullmatch(r"[0-9a-f]{40,64}", expected_base):
            raise GitAdapterError("expected base must be a full commit SHA")
        if not isinstance(include, list) or not include:
            raise GitAdapterError("a non-empty local scope.include is required")
        if exclude is not None and not isinstance(exclude, list):
            raise GitAdapterError("scope.exclude must be a list")
        exclude = [] if exclude is None else exclude
        for pattern in [*include, *exclude]:
            if (
                not isinstance(pattern, str) or not pattern or len(pattern) > 240
                or pattern.startswith(("/", "-", chr(92))) or chr(92) in pattern
                or ".." in pattern.split("/")
            ):
                raise GitAdapterError("invalid repository-relative scope pattern")
        self._git("show-ref", "--verify", f"refs/heads/{branch}")
        head_sha = self._git("rev-parse", branch).stdout.strip()
        if self._git("rev-parse", "HEAD").stdout.strip() != head_sha:
            raise GitAdapterError("checkout HEAD must match the task branch being published")
        status = self._git("status", "--porcelain", "--untracked-files=all").stdout
        if status:
            raise GitAdapterError("refusing publication from a dirty checkout")
        ancestor = self._git("merge-base", "--is-ancestor", expected_base, head_sha, check=False)
        if ancestor.returncode:
            raise GitAdapterError("branch is not descended from the expected base")
        # A final-tree diff does not reveal blobs introduced and then deleted
        # by intermediate commits. Require a single snapshot commit directly
        # on the approved base so every newly reachable file is in that tree diff.
        commit_line = self._git("rev-list", "--parents", "-n", "1", head_sha).stdout.strip().split()
        if len(commit_line) != 2 or commit_line[1] != expected_base:
            raise GitAdapterError(
                "task branch must be a single snapshot commit directly on the expected base"
            )
        paths_raw = self._git_bytes("diff", "--name-only", "-z", f"{expected_base}...{head_sha}", "--")
        paths = [item.decode("utf-8", "strict") for item in paths_raw.split(bytes([0])) if item]
        if not paths:
            raise GitAdapterError("refusing to publish an empty task diff")
        for path in paths:
            if not any(fnmatch.fnmatchcase(path, pattern) for pattern in include):
                raise GitAdapterError("task diff contains a path outside scope.include")
            if any(fnmatch.fnmatchcase(path, pattern) for pattern in exclude):
                raise GitAdapterError("task diff contains a path covered by scope.exclude")
        diff = self._git_bytes("diff", "--no-ext-diff", "--binary", f"{expected_base}...{head_sha}", "--")
        if any(pattern.search(diff) for pattern in _SECRET_PATTERNS):
            raise GitAdapterError("secret pattern detected in task diff; publication blocked")
        self._git("push", self.remote, f"{head_sha}:refs/heads/{branch}")
        return head_sha


class GitHubCliPullRequestProvider:
    """GitHub/GHE PR adapter; gh owns authentication and never receives a token argument."""

    def __init__(
        self, repo: str | Path, timeout: int = 45, *, repository: str | None = None
    ):
        self.repo = Path(repo).expanduser().resolve()
        self.timeout = timeout
        if repository is not None and not re.fullmatch(r"[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}", repository):
            raise GitAdapterError("invalid explicit GitHub repository selector")
        self.repository = repository

    def _gh_json(self, *args: str) -> Any:
        env = _controlled_env(github_cli=True)
        try:
            result = subprocess.run(
                ["gh", *args, *( ["--repo", self.repository] if self.repository is not None else [] )],
                cwd=self.repo, stdin=subprocess.DEVNULL,
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=self.timeout, env=env, check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise GitAdapterError("GitHub CLI read-back unavailable or timed out") from exc
        if result.returncode:
            raise GitAdapterError("GitHub CLI read-back failed")
        try:
            return json.loads(result.stdout)
        except (json.JSONDecodeError, TypeError) as exc:
            raise GitAdapterError("GitHub CLI returned invalid JSON") from exc

    def ensure_no_existing(self, branch: str) -> None:
        if not BRANCH_RE.fullmatch(branch) or not branch.startswith("agent/goose/"):
            raise GitAdapterError("invalid task branch")
        existing = self._gh_json(
            "pr", "list", "--head", branch, "--state", "all",
            "--json", "url,state,isDraft,baseRefName,headRefName",
        )
        if not isinstance(existing, list):
            raise GitAdapterError("GitHub PR listing returned an invalid shape")
        if existing:
            raise GitAdapterError("a pull request already exists for this task branch; manual recovery required")

    def create_draft_verified(self, branch: str, base: str, title: str, body: str) -> str:
        """Create one draft PR and verify its server-side state before reporting success."""
        self.ensure_no_existing(branch)
        url = self.create_draft(branch, base, title, body)
        value = self._gh_json(
            "pr", "view", url, "--json",
            "url,state,isDraft,baseRefName,headRefName",
        )
        if not isinstance(value, dict):
            raise GitAdapterError("draft PR read-back returned an invalid shape")
        if (value.get("url") != url or str(value.get("state", "")).lower() != "open"
                or value.get("isDraft") is not True
                or value.get("baseRefName") != base
                or value.get("headRefName") != branch):
            raise GitAdapterError("draft PR read-back does not match the requested branch/base/state")
        return url

    def create_draft(self, branch: str, base: str, title: str, body: str) -> str:
        if not BRANCH_RE.fullmatch(branch) or not branch.startswith("agent/goose/"):
            raise GitAdapterError("invalid task branch")
        if not re.fullmatch(r"[A-Za-z0-9._/-]{1,120}", base) or base.startswith("-") or ".." in base:
            raise GitAdapterError("invalid PR base")
        if not title.strip() or len(title) > 200 or len(body) > 20000:
            raise GitAdapterError("invalid PR title/body")
        env = _controlled_env(github_cli=True)
        try:
            command = ["gh", "pr", "create", "--draft", "--base", base, "--head", branch,
                       "--title", title, "--body", body]
            if self.repository is not None:
                command.extend(["--repo", self.repository])
            result = subprocess.run(
                command,
                cwd=self.repo, stdin=subprocess.DEVNULL, capture_output=True,
                text=True, encoding="utf-8", errors="replace",
                timeout=self.timeout, env=env, check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise GitAdapterError("GitHub CLI unavailable or timed out") from exc
        if result.returncode:
            raise GitAdapterError("draft PR creation failed; inspect gh auth and repository state")
        url = result.stdout.strip().splitlines()[-1] if result.stdout.strip() else ""
        parsed = urlsplit(url)
        if parsed.scheme != "https" or not parsed.netloc or parsed.username or parsed.password:
            raise GitAdapterError("GitHub CLI returned no verifiable HTTPS PR URL")
        return url
