"""Single-HOME lock and explicit lease for TAB PR-cluster stages.

The lock coordinates processes sharing one HOME; it is not distributed and
provides no exactly-once guarantee across devices. A lease lets a trusted local
coordinator keep one lock held across multiple stages without nested flock
acquisition. A lease is process- and thread-bound and expires on context exit.
"""
from __future__ import annotations

from contextlib import contextmanager
import fcntl
import os
import stat
from pathlib import Path
import threading
import uuid
from typing import Iterator

from .pr_queue import PrQueueError


_LEASE_TOKEN = object()


class PrClusterLockLease:
    """Opaque proof that this process/thread currently owns one HOME lock."""

    __slots__ = ("_home", "_lock_path", "_fd", "_pid", "_thread_id", "_active", "_session_id")

    def __init__(
        self,
        *,
        home: Path,
        lock_path: Path,
        fd: int,
        _token: object,
    ) -> None:
        if _token is not _LEASE_TOKEN:
            raise TypeError("PR cluster lock leases are created only by the lock context")
        self._home = home
        self._lock_path = lock_path
        self._fd = fd
        self._pid = os.getpid()
        self._thread_id = threading.get_ident()
        self._session_id = str(uuid.uuid4())
        self._active = True

    @property
    def session_id(self) -> str:
        """Unique opaque identity for this one lock acquisition."""
        return self._session_id

    def assert_active(self, home: str | Path) -> None:
        """Fail closed unless this exact HOME lock is still owned here."""
        requested_home = Path(home).expanduser()
        if not self._active:
            raise PrQueueError("PR cluster lock lease is no longer active")
        if self._pid != os.getpid() or self._thread_id != threading.get_ident():
            raise PrQueueError("PR cluster lock lease cannot cross process or thread boundaries")
        if requested_home != self._home:
            raise PrQueueError("PR cluster lock lease belongs to a different HOME")

        uid = os.getuid()
        _verify_home_and_lock_directories(self._home, uid=uid, create=False)
        try:
            fd_info = os.fstat(self._fd)
            path_info = self._lock_path.lstat()
        except OSError:
            raise PrQueueError("PR cluster lock lease backing file is unavailable") from None
        if (
            not stat.S_ISREG(fd_info.st_mode)
            or not stat.S_ISREG(path_info.st_mode)
            or stat.S_ISLNK(path_info.st_mode)
            or fd_info.st_uid != uid
            or path_info.st_uid != uid
            or fd_info.st_mode & 0o077
            or path_info.st_mode & 0o077
            or fd_info.st_nlink != 1
            or path_info.st_nlink != 1
            or fd_info.st_dev != path_info.st_dev
            or fd_info.st_ino != path_info.st_ino
        ):
            raise PrQueueError("PR cluster lock lease backing file changed or failed safety checks")

    def _deactivate(self) -> None:
        self._active = False


def _verify_home_and_lock_directories(
    home: Path,
    *,
    uid: int,
    create: bool,
) -> Path:
    try:
        home_info = home.lstat()
    except OSError:
        raise PrQueueError("HOME is unavailable for verifier lock") from None
    if (
        not home.is_absolute()
        or not stat.S_ISDIR(home_info.st_mode)
        or stat.S_ISLNK(home_info.st_mode)
        or home_info.st_uid != uid
        or home_info.st_mode & 0o022
    ):
        raise PrQueueError("HOME failed verifier lock owner/type/permission checks")

    current = home
    for part in (".config", "termoose"):
        current = current / part
        if create:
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
        if (
            not stat.S_ISDIR(info.st_mode)
            or stat.S_ISLNK(info.st_mode)
            or info.st_uid != uid
            or info.st_mode & 0o077
        ):
            raise PrQueueError("verifier lock directory failed private owner/type/mode checks")
    return current / "pr-verifier.lock"


@contextmanager
def pr_cluster_session_lock(home: str | Path) -> Iterator[PrClusterLockLease]:
    """Acquire one HOME lock and yield a lease reusable by sequential stages."""
    home_path = Path(home).expanduser()
    lock_path = _verify_home_and_lock_directories(
        home_path,
        uid=os.getuid(),
        create=True,
    )
    nofollow = getattr(os, "O_NOFOLLOW", None)
    if nofollow is None:
        raise PrQueueError("platform does not expose O_NOFOLLOW for verifier lock")
    flags = os.O_CREAT | os.O_RDWR | nofollow | getattr(os, "O_CLOEXEC", 0)
    try:
        fd = os.open(lock_path, flags, 0o600)
    except OSError:
        raise PrQueueError("verifier lock file could not be opened safely") from None

    lease: PrClusterLockLease | None = None
    try:
        info = os.fstat(fd)
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.getuid()
            or info.st_mode & 0o077
            or info.st_nlink != 1
        ):
            raise PrQueueError("verifier lock file failed private owner/type/mode checks")
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise PrQueueError("another PR verifier invocation is already active for this HOME") from None
        lease = PrClusterLockLease(
            home=home_path,
            lock_path=lock_path,
            fd=fd,
            _token=_LEASE_TOKEN,
        )
        yield lease
    finally:
        if lease is not None:
            lease._deactivate()
        os.close(fd)


@contextmanager
def use_pr_cluster_lock_lease(
    lease: PrClusterLockLease,
    home: str | Path,
) -> Iterator[None]:
    """Borrow an already-held lease without acquiring a nested flock."""
    if not isinstance(lease, PrClusterLockLease):
        raise PrQueueError("PR cluster lock lease has an invalid type")
    lease.assert_active(home)
    yield
    lease.assert_active(home)


@contextmanager
def pr_cluster_lock(home: str | Path) -> Iterator[None]:
    """Backward-compatible one-stage lock context."""
    with pr_cluster_session_lock(home):
        yield
