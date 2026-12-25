"""Single-invocation lock for TAB PR operations sharing one HOME.

The lock coordinates processes that share the same HOME and the same local
mirror/worktree state. It is not a distributed lock and provides no
exactly-once guarantee across devices; cluster policy remains single-session.
"""
from __future__ import annotations

from contextlib import contextmanager
import fcntl
import os
import stat
from pathlib import Path
from typing import Iterator

from .pr_queue import PrQueueError


@contextmanager
def pr_cluster_lock(home: Path) -> Iterator[None]:
    """Serialize TAB PR operations for processes sharing this HOME."""
    uid = os.getuid()
    try:
        home_info = home.lstat()
    except OSError:
        raise PrQueueError("HOME is unavailable for verifier lock") from None
    if (not home.is_absolute() or not stat.S_ISDIR(home_info.st_mode)
            or os.path.islink(home) or home_info.st_uid != uid
            or home_info.st_mode & 0o022):
        raise PrQueueError("HOME failed verifier lock owner/type/permission checks")

    current = home
    for part in (".config", "termoose"):
        current = current / part
        try:
            current.mkdir(mode=0o700)
        except FileExistsError:
            pass
        except OSError:
            raise PrQueueError("verifier lock directory could not be created") from None
        try:
            info = current.lstat()
        except OSError:
            raise PrQueueError("verifier lock directory is unavailable") from None
        if (not stat.S_ISDIR(info.st_mode) or os.path.islink(current)
                or info.st_uid != uid or info.st_mode & 0o077):
            raise PrQueueError("verifier lock directory failed private owner/type/mode checks")

    lock_path = current / "pr-verifier.lock"
    nofollow = getattr(os, "O_NOFOLLOW", None)
    if nofollow is None:
        raise PrQueueError("platform does not expose O_NOFOLLOW for verifier lock")
    flags = os.O_CREAT | os.O_RDWR | nofollow | getattr(os, "O_CLOEXEC", 0)
    try:
        fd = os.open(lock_path, flags, 0o600)
    except OSError:
        raise PrQueueError("verifier lock file could not be opened safely") from None
    try:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != uid
                or info.st_mode & 0o077 or info.st_nlink != 1):
            raise PrQueueError("verifier lock file failed private owner/type/mode checks")
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise PrQueueError("another PR verifier invocation is already active for this HOME") from None
        yield
    finally:
        os.close(fd)
