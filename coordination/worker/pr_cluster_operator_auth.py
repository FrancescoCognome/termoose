"""Local weekly operator-presence gate for sensitive TAB entrypoints.

This is an accidental-use guard, not a security boundary against a process
running as the same Android/Termux UID. It never grants an operation: the
existing HOME lease, grant preview, explicit confirmation and one-use ledger
remain mandatory.
"""
from __future__ import annotations

import base64
import getpass
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import secrets
import stat
import sys
import time
import warnings
from typing import Any, Callable

_SCHEMA_CREDENTIAL = "tab-operator-credential-v1"
_SCHEMA_SESSION = "tab-operator-session-v1"
_TTL_SECONDS = 7 * 24 * 60 * 60
_SCRYPT_N = 1 << 15
_SCRYPT_R = 8
_SCRYPT_P = 1
_SCRYPT_DKLEN = 32
_SCRYPT_MAXMEM = 64 * 1024 * 1024
_MAX_FILE_BYTES = 16 * 1024
_MIN_PASSWORD_CHARS = 12
_MAX_PASSWORD_BYTES = 1024
_BOOT_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")


class OperatorAuthError(RuntimeError):
    """The local operator authentication check failed closed."""


def _clock_boottime_ns() -> int:
    clock_id = getattr(time, "CLOCK_BOOTTIME", None)
    if clock_id is None:
        raise OperatorAuthError("CLOCK_BOOTTIME is unavailable")
    try:
        value = time.clock_gettime_ns(clock_id)
    except (OSError, ValueError, AttributeError):
        raise OperatorAuthError("CLOCK_BOOTTIME could not be read") from None
    if type(value) is not int or value < 0:
        raise OperatorAuthError("CLOCK_BOOTTIME returned an invalid value")
    return value


def _boot_id() -> str:
    try:
        value = Path("/proc/sys/kernel/random/boot_id").read_text(encoding="ascii").strip()
    except (OSError, UnicodeError):
        raise OperatorAuthError("kernel boot identity is unavailable") from None
    if not _BOOT_RE.fullmatch(value):
        raise OperatorAuthError("kernel boot identity is invalid")
    return value


def _paths(home: str | Path) -> tuple[Path, Path, Path, Path]:
    root = Path(home).expanduser()
    if not root.is_absolute():
        raise OperatorAuthError("HOME must be an absolute path")
    return (
        root,
        root / ".config" / "termoose",
        root / ".config" / "termoose" / "operator-auth.json",
        root / ".local" / "state" / "termoose" / "tab",
    )


def _ensure_private_dir(path: Path, *, uid: int, create: bool) -> None:
    if create:
        try:
            path.mkdir(mode=0o700)
        except FileExistsError:
            pass
        except OSError:
            raise OperatorAuthError("private authentication directory could not be created") from None
    try:
        info = path.lstat()
    except OSError:
        raise OperatorAuthError("private authentication directory is unavailable") from None
    if (
        not stat.S_ISDIR(info.st_mode)
        or stat.S_ISLNK(info.st_mode)
        or info.st_uid != uid
        or stat.S_IMODE(info.st_mode) != 0o700
    ):
        raise OperatorAuthError("private authentication directory failed owner/type/mode checks")


def _prepare_dirs(home: Path, config_dir: Path, state_dir: Path, *, create: bool = True) -> None:
    try:
        info = home.lstat()
    except OSError:
        raise OperatorAuthError("HOME is unavailable") from None
    if (
        not stat.S_ISDIR(info.st_mode)
        or stat.S_ISLNK(info.st_mode)
        or info.st_uid != os.getuid()
        or stat.S_IMODE(info.st_mode) != 0o700
    ):
        raise OperatorAuthError("HOME failed private owner/type/mode checks")
    current = home
    for part in (".config", "termoose"):
        current = current / part
        _ensure_private_dir(current, uid=os.getuid(), create=create)
    current = home
    for part in (".local", "state", "termoose", "tab"):
        current = current / part
        _ensure_private_dir(current, uid=os.getuid(), create=create)
    if config_dir != home / ".config" / "termoose" or state_dir != home / ".local" / "state" / "termoose" / "tab":
        raise OperatorAuthError("authentication paths are not canonical")


def _read_private_file(path: Path) -> bytes:
    nofollow = getattr(os, "O_NOFOLLOW", None)
    if nofollow is None:
        raise OperatorAuthError("O_NOFOLLOW is unavailable")
    try:
        before = path.lstat()
    except OSError:
        raise OperatorAuthError("authentication file is unavailable") from None
    if (
        not stat.S_ISREG(before.st_mode)
        or stat.S_ISLNK(before.st_mode)
        or before.st_uid != os.getuid()
        or before.st_nlink != 1
        or stat.S_IMODE(before.st_mode) != 0o600
        or before.st_size > _MAX_FILE_BYTES
    ):
        raise OperatorAuthError("authentication file failed owner/type/mode/link/size checks")
    try:
        fd = os.open(path, os.O_RDONLY | nofollow | getattr(os, "O_CLOEXEC", 0))
    except OSError:
        raise OperatorAuthError("authentication file could not be opened safely") from None
    try:
        after = os.fstat(fd)
        if (
            not stat.S_ISREG(after.st_mode)
            or after.st_uid != os.getuid()
            or after.st_nlink != 1
            or stat.S_IMODE(after.st_mode) != 0o600
            or (after.st_dev, after.st_ino) != (before.st_dev, before.st_ino)
        ):
            raise OperatorAuthError("authentication file changed during safe open")
        chunks: list[bytes] = []
        total = 0
        while True:
            chunk = os.read(fd, min(4096, _MAX_FILE_BYTES + 1 - total))
            if not chunk:
                break
            chunks.append(chunk)
            total += len(chunk)
            if total > _MAX_FILE_BYTES:
                raise OperatorAuthError("authentication file exceeds the size limit")
        return b"".join(chunks)
    finally:
        os.close(fd)


def _strict_object(raw: bytes) -> dict[str, Any]:
    def pairs(items: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in items:
            if key in result:
                raise ValueError("duplicate key")
            result[key] = value
        return result
    try:
        value = json.loads(raw.decode("utf-8"), object_pairs_hook=pairs)
    except (UnicodeError, ValueError, TypeError):
        raise OperatorAuthError("authentication record is malformed") from None
    if not isinstance(value, dict):
        raise OperatorAuthError("authentication record must be an object")
    return value


def _write_new_private_file(path: Path, payload: bytes) -> None:
    nofollow = getattr(os, "O_NOFOLLOW", None)
    if nofollow is None:
        raise OperatorAuthError("O_NOFOLLOW is unavailable")
    try:
        fd = os.open(
            path,
            os.O_CREAT | os.O_EXCL | os.O_WRONLY | nofollow | getattr(os, "O_CLOEXEC", 0),
            0o600,
        )
    except FileExistsError:
        raise OperatorAuthError("operator password is already configured; refusing to overwrite it") from None
    except OSError:
        raise OperatorAuthError("authentication record could not be created safely") from None
    try:
        os.fchmod(fd, 0o600)
        view = memoryview(payload)
        while view:
            written = os.write(fd, view)
            if written <= 0:
                raise OperatorAuthError("authentication record write was incomplete")
            view = view[written:]
        os.fsync(fd)
        info = os.fstat(fd)
        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.getuid()
            or info.st_nlink != 1
            or stat.S_IMODE(info.st_mode) != 0o600
        ):
            raise OperatorAuthError("new authentication record failed private-file checks")
    except Exception:
        os.close(fd)
        try:
            path.unlink()
        except OSError:
            pass
        raise
    else:
        os.close(fd)
    try:
        dir_fd = os.open(path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
    except OSError:
        raise OperatorAuthError("authentication directory durability could not be verified") from None


def _atomic_replace_private_file(path: Path, payload: bytes) -> None:
    nofollow = getattr(os, "O_NOFOLLOW", None)
    if nofollow is None:
        raise OperatorAuthError("O_NOFOLLOW is unavailable")
    temporary = path.with_name(f".{path.name}.{secrets.token_hex(12)}.tmp")
    try:
        fd = os.open(
            temporary,
            os.O_CREAT | os.O_EXCL | os.O_WRONLY | nofollow | getattr(os, "O_CLOEXEC", 0),
            0o600,
        )
    except OSError:
        raise OperatorAuthError("temporary authentication state could not be created") from None
    try:
        os.fchmod(fd, 0o600)
        view = memoryview(payload)
        while view:
            written = os.write(fd, view)
            if written <= 0:
                raise OperatorAuthError("temporary authentication state write was incomplete")
            view = view[written:]
        os.fsync(fd)
    except Exception:
        os.close(fd)
        try:
            temporary.unlink()
        except OSError:
            pass
        raise
    else:
        os.close(fd)
    try:
        os.replace(temporary, path)
        dir_fd = os.open(path.parent, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0))
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
    except OSError:
        try:
            temporary.unlink()
        except OSError:
            pass
        raise OperatorAuthError("weekly login state could not be committed safely") from None


def _password_bytes(password: str) -> bytes:
    if not isinstance(password, str) or len(password) < _MIN_PASSWORD_CHARS:
        raise OperatorAuthError("password must contain at least 12 characters")
    try:
        value = password.encode("utf-8")
    except UnicodeError:
        raise OperatorAuthError("password encoding is invalid") from None
    if not 12 <= len(value) <= _MAX_PASSWORD_BYTES or "\x00" in password:
        raise OperatorAuthError("password length or characters are invalid")
    return value


def _derive(password: bytes, salt: bytes) -> bytes:
    try:
        return hashlib.scrypt(
            password=password,
            salt=salt,
            n=_SCRYPT_N,
            r=_SCRYPT_R,
            p=_SCRYPT_P,
            dklen=_SCRYPT_DKLEN,
            maxmem=_SCRYPT_MAXMEM,
        )
    except (ValueError, MemoryError):
        raise OperatorAuthError("scrypt password verification is unavailable") from None


def _credential_record(path: Path) -> dict[str, Any]:
    record = _strict_object(_read_private_file(path))
    expected = {"schema", "kdf", "n", "r", "p", "salt", "verifier"}
    if (
        set(record) != expected
        or record.get("schema") != _SCHEMA_CREDENTIAL
        or record.get("kdf") != "scrypt"
        or record.get("n") != _SCRYPT_N
        or record.get("r") != _SCRYPT_R
        or type(record.get("n")) is not int
        or type(record.get("r")) is not int
        or type(record.get("p")) is not int
        or record.get("p") != _SCRYPT_P
    ):
        raise OperatorAuthError("operator credential schema or KDF parameters are unsupported")
    try:
        salt = base64.b64decode(record["salt"], validate=True)
        verifier = base64.b64decode(record["verifier"], validate=True)
    except (ValueError, TypeError):
        raise OperatorAuthError("operator credential encoding is invalid") from None
    if len(salt) != 16 or len(verifier) != _SCRYPT_DKLEN:
        raise OperatorAuthError("operator credential lengths are invalid")
    return {"salt": salt, "verifier": verifier}


def _session_status(path: Path, *, boot_id_reader: Callable[[], str], clock_ns: Callable[[], int]) -> tuple[bool, int]:
    try:
        raw = _read_private_file(path)
    except OperatorAuthError as exc:
        if "unavailable" in str(exc):
            return False, 0
        raise
    record = _strict_object(raw)
    if set(record) != {"schema", "boot_id", "authenticated_ns", "expires_ns"} or record.get("schema") != _SCHEMA_SESSION:
        raise OperatorAuthError("weekly login record schema is invalid")
    boot = boot_id_reader()
    now = clock_ns()
    issued = record.get("authenticated_ns")
    expires = record.get("expires_ns")
    if (
        not isinstance(boot, str)
        or not _BOOT_RE.fullmatch(boot)
        or record.get("boot_id") != boot
        or type(issued) is not int
        or type(expires) is not int
        or issued < 0
        or expires - issued != _TTL_SECONDS * 1_000_000_000
        or now < issued
        or now >= expires
    ):
        return False, 0
    return True, max(0, (expires - now) // 1_000_000_000)


def _save_session(
    state_dir: Path,
    *,
    boot_id_reader: Callable[[], str],
    clock_ns: Callable[[], int],
) -> None:
    boot = boot_id_reader()
    now = clock_ns()
    if not isinstance(boot, str) or not _BOOT_RE.fullmatch(boot) or type(now) is not int or now < 0:
        raise OperatorAuthError("boot identity or CLOCK_BOOTTIME is invalid")
    record = {
        "schema": _SCHEMA_SESSION,
        "boot_id": boot,
        "authenticated_ns": now,
        "expires_ns": now + _TTL_SECONDS * 1_000_000_000,
    }
    payload = json.dumps(record, sort_keys=True, separators=(",", ":")).encode("utf-8")
    _atomic_replace_private_file(state_dir / "operator-auth-session.json", payload)


def setup_operator_password(
    home: str | Path,
    password: str,
    confirmation: str,
    *,
    boot_id_reader: Callable[[], str] = _boot_id,
    clock_ns: Callable[[], int] = _clock_boottime_ns,
) -> None:
    """Enroll a local password once; the plaintext is never persisted."""
    root, config_dir, credential_path, state_dir = _paths(home)
    _prepare_dirs(root, config_dir, state_dir)
    password_raw = _password_bytes(password)
    confirmation_raw = _password_bytes(confirmation)
    if not hmac.compare_digest(password_raw, confirmation_raw):
        raise OperatorAuthError("password confirmation does not match")
    salt = secrets.token_bytes(16)
    verifier = _derive(password_raw, salt)
    record = {
        "schema": _SCHEMA_CREDENTIAL,
        "kdf": "scrypt",
        "n": _SCRYPT_N,
        "r": _SCRYPT_R,
        "p": _SCRYPT_P,
        "salt": base64.b64encode(salt).decode("ascii"),
        "verifier": base64.b64encode(verifier).decode("ascii"),
    }
    payload = json.dumps(record, sort_keys=True, separators=(",", ":")).encode("utf-8")
    _write_new_private_file(credential_path, payload)
    _save_session(state_dir, boot_id_reader=boot_id_reader, clock_ns=clock_ns)


def login_operator_password(
    home: str | Path,
    password: str,
    *,
    boot_id_reader: Callable[[], str] = _boot_id,
    clock_ns: Callable[[], int] = _clock_boottime_ns,
) -> None:
    """Verify one password attempt and renew the seven-day same-boot session."""
    root, config_dir, credential_path, state_dir = _paths(home)
    _prepare_dirs(root, config_dir, state_dir)
    try:
        credential = _credential_record(credential_path)
    except OperatorAuthError as exc:
        if "unavailable" in str(exc):
            raise OperatorAuthError("operator password is not configured; run the local setup command") from None
        raise
    candidate = _derive(_password_bytes(password), credential["salt"])
    if not hmac.compare_digest(candidate, credential["verifier"]):
        raise OperatorAuthError("password is incorrect")
    _save_session(state_dir, boot_id_reader=boot_id_reader, clock_ns=clock_ns)


def weekly_login_status(
    home: str | Path,
    *,
    boot_id_reader: Callable[[], str] = _boot_id,
    clock_ns: Callable[[], int] = _clock_boottime_ns,
) -> tuple[str, int]:
    root, config_dir, credential_path, state_dir = _paths(home)
    try:
        _prepare_dirs(root, config_dir, state_dir, create=False)
    except OperatorAuthError as exc:
        if "unavailable" in str(exc):
            try:
                credential_path.lstat()
            except FileNotFoundError:
                return "unconfigured", 0
            except OSError:
                raise OperatorAuthError("operator credential could not be inspected") from None
            return "login-required", 0
        raise
    try:
        _credential_record(credential_path)
    except OperatorAuthError as exc:
        if "unavailable" in str(exc):
            return "unconfigured", 0
        raise
    valid, remaining = _session_status(
        state_dir / "operator-auth-session.json",
        boot_id_reader=boot_id_reader,
        clock_ns=clock_ns,
    )
    return ("valid", remaining) if valid else ("login-required", 0)


def _read_hidden_password(prompt: str) -> str:
    """Fail closed if getpass cannot guarantee that terminal echo is disabled."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            return getpass.getpass(prompt)
    except getpass.GetPassWarning:
        raise OperatorAuthError(
            "terminal cannot hide password input; refusing to read the password"
        ) from None


def require_weekly_login(
    home: str | Path,
    *,
    password_reader: Callable[[], str] | None = None,
    boot_id_reader: Callable[[], str] = _boot_id,
    clock_ns: Callable[[], int] = _clock_boottime_ns,
) -> None:
    """Require a valid local weekly login before a sensitive bridge entrypoint."""
    status, _remaining = weekly_login_status(
        home, boot_id_reader=boot_id_reader, clock_ns=clock_ns,
    )
    if status == "unconfigured":
        raise OperatorAuthError(
            "weekly operator login is not configured; run: python -m coordination.worker.pr_cluster_operator_auth_cli setup"
        )
    if status == "valid":
        return
    if password_reader is None:
        if not sys.stdin.isatty() or not sys.stdout.isatty():
            raise OperatorAuthError("weekly login is required and a terminal is not available")
        password_reader = lambda: _read_hidden_password("Password locale TAB: ")
    try:
        password = password_reader()
    except EOFError:
        raise OperatorAuthError("weekly login cancelled") from None
    login_operator_password(
        home, password, boot_id_reader=boot_id_reader, clock_ns=clock_ns,
    )


def interactive_setup(home: str | Path) -> None:
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise OperatorAuthError("password setup requires an interactive terminal")
    try:
        first = _read_hidden_password("Nuova password locale TAB (minimo 12 caratteri): ")
        second = _read_hidden_password("Ripeti la password: ")
    except EOFError:
        raise OperatorAuthError("password setup cancelled") from None
    setup_operator_password(home, first, second)


def interactive_login(home: str | Path) -> None:
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise OperatorAuthError("weekly login requires an interactive terminal")
    try:
        password = _read_hidden_password("Password locale TAB: ")
    except EOFError:
        raise OperatorAuthError("weekly login cancelled") from None
    login_operator_password(home, password)
