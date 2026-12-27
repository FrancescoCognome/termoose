from __future__ import annotations

import hashlib
import json
import os
import re
import resource
import shutil
import stat
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .pr_queue import PrQueueError

_SCHEMA = "TAB-trusted-git-v1"
_MAX_CONFIG_BYTES = 4096
_MAX_BINARY_BYTES = 100 * 1024 * 1024
_MAX_VERSION_OUTPUT = 512
_SHA256_RE = re.compile(r"[0-9a-f]{64}\Z")
_VERSION_RE = re.compile(r"git version [A-Za-z0-9][A-Za-z0-9._+-]{0,80}\Z")


class TrustedGitError(PrQueueError):
    """The local Git executable is not pinned to trusted local configuration."""


@dataclass(frozen=True)
class TrustedGit:
    executable: str
    sha256: str
    version: str


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise TrustedGitError("trusted Git config contains duplicate keys")
        result[key] = value
    return result


def _lower_limit(kind: int, maximum: int) -> None:
    soft, hard = resource.getrlimit(kind)
    new_hard = maximum if hard == resource.RLIM_INFINITY else min(hard, maximum)
    new_soft = maximum if soft == resource.RLIM_INFINITY else min(soft, maximum)
    resource.setrlimit(kind, (min(new_soft, new_hard), new_hard))


def _apply_probe_limits() -> None:
    _lower_limit(resource.RLIMIT_CPU, 2)
    _lower_limit(resource.RLIMIT_FSIZE, 1024 * 1024)
    if hasattr(resource, "RLIMIT_CORE"):
        _lower_limit(resource.RLIMIT_CORE, 0)
    # Android Bionic can abort while mapping CFI shadow memory when RLIMIT_AS
    # is constrained. Keep the address-space cap on other platforms.
    if sys.platform != "android":
        if not hasattr(resource, "RLIMIT_AS"):
            raise OSError("address-space resource limit is unavailable")
        _lower_limit(resource.RLIMIT_AS, 256 * 1024 * 1024)


def _private_directory(path: Path, owner_uid: int) -> None:
    try:
        info = path.lstat()
    except OSError:
        raise TrustedGitError("trusted Git config directory is unavailable") from None
    if (not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode)
            or info.st_uid != owner_uid or info.st_mode & 0o077):
        raise TrustedGitError("trusted Git config directory failed owner/type/mode checks")


def _read_config(path: Path, owner_uid: int) -> dict[str, Any]:
    flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, flags)
    except OSError:
        raise TrustedGitError("trusted Git config file could not be opened safely") from None
    try:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != owner_uid
                or info.st_mode & 0o077 or info.st_nlink != 1
                or not 1 <= info.st_size <= _MAX_CONFIG_BYTES):
            raise TrustedGitError("trusted Git config file failed owner/type/mode/size checks")
        raw = os.read(fd, _MAX_CONFIG_BYTES + 1)
        if len(raw) != info.st_size or len(raw) > _MAX_CONFIG_BYTES:
            raise TrustedGitError("trusted Git config file changed or exceeded its read limit")
    finally:
        os.close(fd)
    try:
        value = json.loads(raw.decode("utf-8", "strict"), object_pairs_hook=_unique_object)
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise TrustedGitError("trusted Git config is not valid UTF-8 JSON") from None
    if not isinstance(value, dict) or set(value) != {"schema", "executable", "sha256", "version"}:
        raise TrustedGitError("trusted Git config schema or fields are invalid")
    return value


def _validate_binary_file(path: Path, owner_uid: int) -> Path:
    try:
        resolved = path.resolve(strict=True)
        info = path.lstat()
    except OSError:
        raise TrustedGitError("trusted Git executable is unavailable") from None
    if resolved != path or stat.S_ISLNK(info.st_mode) or not stat.S_ISREG(info.st_mode):
        raise TrustedGitError("trusted Git executable must be a regular non-symlink file")
    if (info.st_uid not in {0, owner_uid} or info.st_mode & 0o022
            or info.st_mode & (stat.S_ISUID | stat.S_ISGID)
            or not info.st_mode & 0o111 or info.st_nlink != 1
            or not 1 <= info.st_size <= _MAX_BINARY_BYTES):
        raise TrustedGitError("trusted Git executable failed owner/mode/link/size checks")
    return path


def _validate_binary_parent_directory(path: Path, owner_uid: int) -> None:
    try:
        info = path.lstat()
    except OSError:
        raise TrustedGitError("trusted Git executable parent directory is unavailable") from None
    trusted_parent_owner = info.st_uid in {0, 1000, owner_uid}
    trusted_owner_group_pair = (
        (info.st_uid, info.st_gid) in {
            (0, 0), (1000, 1000), (owner_uid, owner_uid),
        }
    )
    world_writable = bool(info.st_mode & 0o002)
    group_writable_by_untrusted_group = (
        bool(info.st_mode & 0o020) and not trusted_owner_group_pair
    )
    if (not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode)
            or not trusted_parent_owner or world_writable
            or group_writable_by_untrusted_group):
        raise TrustedGitError("trusted Git executable parent directory is writable or unsafe")


def _validate_binary_path(raw_path: Any, owner_uid: int) -> Path:
    if (not isinstance(raw_path, str) or not raw_path or len(raw_path) > 4096
            or "\x00" in raw_path
            or any(ord(char) < 32 or ord(char) == 127 for char in raw_path)):
        raise TrustedGitError("trusted Git executable path is invalid")
    path = Path(raw_path)
    if not path.is_absolute() or str(path) != raw_path or path.name != "git":
        raise TrustedGitError("trusted Git executable path must be absolute, canonical and named git")
    _validate_binary_file(path, owner_uid)
    current = Path("/")
    for part in path.parts[1:-1]:
        current = current / part
        _validate_binary_parent_directory(current, owner_uid)
    return path


def _sha256_file(path: Path) -> str:
    flags = os.O_RDONLY | getattr(os, "O_CLOEXEC", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        fd = os.open(path, flags)
    except OSError:
        raise TrustedGitError("trusted Git executable could not be opened safely") from None
    digest = hashlib.sha256()
    try:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_nlink != 1
                or not 1 <= info.st_size <= _MAX_BINARY_BYTES):
            raise TrustedGitError("trusted Git executable changed during verification")
        total = 0
        while True:
            chunk = os.read(fd, 1024 * 1024)
            if not chunk:
                break
            total += len(chunk)
            if total > _MAX_BINARY_BYTES:
                raise TrustedGitError("trusted Git executable exceeded its hash limit")
            digest.update(chunk)
        if total != info.st_size:
            raise TrustedGitError("trusted Git executable changed during hashing")
    finally:
        os.close(fd)
    return digest.hexdigest()


def _read_version(path: Path, home: Path) -> str:
    env = {
        "HOME": str(home),
        "PATH": os.defpath,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_OPTIONAL_LOCKS": "0",
        "LC_ALL": "C",
        "LANG": "C",
    }
    try:
        result = subprocess.run(
            [str(path), "--version"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env=env,
            timeout=5,
            check=False,
            shell=False,
            preexec_fn=_apply_probe_limits,
        )
    except (OSError, subprocess.SubprocessError):
        raise TrustedGitError("trusted Git version probe failed") from None
    if result.returncode != 0 or len(result.stdout) > _MAX_VERSION_OUTPUT:
        raise TrustedGitError("trusted Git version probe returned an invalid result")
    try:
        actual = result.stdout.decode("ascii", "strict").strip()
    except UnicodeDecodeError:
        raise TrustedGitError("trusted Git version output is not ASCII") from None
    if not _VERSION_RE.fullmatch(actual):
        raise TrustedGitError("trusted Git version output is invalid")
    return actual


def _verify_version(path: Path, expected: str, home: Path) -> None:
    if _read_version(path, home) != expected:
        raise TrustedGitError("trusted Git version does not match local configuration")


def probe_git_candidate() -> TrustedGit:
    """Read-only probe for preparing local trusted-git.json; writes no files."""
    candidate = shutil.which("git")
    if candidate is None:
        raise TrustedGitError("Git was not found on the local PATH")
    try:
        path = Path(candidate).resolve(strict=True)
    except OSError:
        raise TrustedGitError("PATH Git candidate is unavailable") from None
    path = _validate_binary_path(str(path), os.getuid())
    digest = _sha256_file(path)
    version = _read_version(path, Path.home())
    return TrustedGit(executable=str(path), sha256=digest, version=version)


def load_trusted_git_config(home: str | Path) -> TrustedGit:
    """Load and verify the owner-controlled trusted Git path, SHA-256 and version."""
    home_path = Path(home)
    if not home_path.is_absolute():
        raise TrustedGitError("HOME must be absolute for trusted Git verification")
    owner_uid = os.getuid()
    config_root = home_path / ".config"
    config_dir = config_root / "termoose"
    _private_directory(home_path, owner_uid)
    _private_directory(config_root, owner_uid)
    _private_directory(config_dir, owner_uid)
    config_path = config_dir / "trusted-git.json"
    config = _read_config(config_path, owner_uid)
    if config.get("schema") != _SCHEMA:
        raise TrustedGitError("trusted Git config schema is unsupported")
    executable = _validate_binary_path(config.get("executable"), owner_uid)
    expected_sha = config.get("sha256")
    expected_version = config.get("version")
    if not isinstance(expected_sha, str) or not _SHA256_RE.fullmatch(expected_sha):
        raise TrustedGitError("trusted Git SHA-256 is invalid")
    if (not isinstance(expected_version, str) or len(expected_version) > 128
            or not _VERSION_RE.fullmatch(expected_version)):
        raise TrustedGitError("trusted Git version string is invalid")
    actual_sha = _sha256_file(executable)
    if actual_sha != expected_sha:
        raise TrustedGitError("trusted Git SHA-256 does not match local configuration")
    _verify_version(executable, expected_version, home_path)
    if _sha256_file(executable) != actual_sha:
        raise TrustedGitError("trusted Git executable changed during version verification")
    return TrustedGit(executable=str(executable), sha256=actual_sha, version=expected_version)
