"""Create a private, non-overwriting file for a role-specific GitHub fine-grained PAT."""
from __future__ import annotations

import argparse
import getpass
import json
import os
from pathlib import Path
import stat
import sys

from .pr_queue import TokenFileError, read_dedicated_token, _TOKEN_RE


def _ensure_private_dir(path: Path, *, uid: int) -> None:
    try:
        path.mkdir(mode=0o700)
    except FileExistsError:
        pass
    except OSError:
        raise TokenFileError("private credential directory could not be created") from None
    try:
        info = path.lstat()
    except OSError:
        raise TokenFileError("private credential directory is unavailable") from None
    if (not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode)
            or info.st_uid != uid or info.st_mode & 0o077):
        raise TokenFileError("private credential directory failed owner/type/mode checks")


def _verify_private_dir(path: Path, *, uid: int) -> None:
    try:
        info = path.lstat()
    except OSError:
        raise TokenFileError("private credential directory is unavailable") from None
    if (not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode)
            or info.st_uid != uid or info.st_mode & 0o077):
        raise TokenFileError("private credential directory failed owner/type/mode checks")


def _unlink_if_same(path: Path, original: os.stat_result) -> None:
    try:
        current = path.lstat()
        if (stat.S_ISREG(current.st_mode) and not stat.S_ISLNK(current.st_mode)
                and current.st_uid == os.getuid() and current.st_nlink == 1
                and current.st_dev == original.st_dev and current.st_ino == original.st_ino):
            path.unlink()
    except OSError:
        pass


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Store a fine-grained Termoose GitHub PAT locally without displaying it"
    )
    parser.add_argument("--purpose", choices=("read", "publisher"), default="read",
                        help="credential role: read/fetch or publisher-only write")
    parser.add_argument("--check", action="store_true",
                        help="verify the existing token file without prompting or changing it")
    args = parser.parse_args(argv)
    token_name = ("github-pr-verifier.token" if args.purpose == "read"
                  else "github-pr-publisher.token")

    home = Path(os.environ.get("HOME", "")).expanduser()
    if not home.is_absolute():
        print(json.dumps({"schema": "TAB-pr-token-setup-v1", "status": "blocked",
                          "error": "HOME must be absolute"}))
        return 2
    uid = os.getuid()
    try:
        _verify_private_dir(home, uid=uid)
        config = home / ".config"
        termoose = config / "termoose"
        if args.check:
            _verify_private_dir(config, uid=uid)
            _verify_private_dir(termoose, uid=uid)
            token_path = termoose / token_name
            read_dedicated_token(token_path, home=home)
            print(json.dumps({
                "schema": "TAB-pr-token-setup-v1",
                "status": "passed",
                "purpose": args.purpose,
                "path": str(token_path),
                "directory_mode": "0700",
                "file_mode": "0600",
                "token_displayed": False,
                "network": "not-used",
            }, sort_keys=True))
            return 0

        if not sys.stdin.isatty() or not sys.stderr.isatty():
            raise TokenFileError("hidden token input requires an interactive terminal")
        _ensure_private_dir(config, uid=uid)
        _ensure_private_dir(termoose, uid=uid)
        token_path = termoose / token_name
        if token_path.exists() or token_path.is_symlink():
            raise TokenFileError("token file already exists; refusing to overwrite or rotate it")
        nofollow = getattr(os, "O_NOFOLLOW", None)
        if nofollow is None:
            raise TokenFileError("platform does not expose O_NOFOLLOW")

        token = getpass.getpass(f"Fine-grained GitHub PAT for {args.purpose} role (input hidden): ")
        if not isinstance(token, str) or not _TOKEN_RE.fullmatch(token):
            raise TokenFileError("input does not match the fine-grained PAT format")
        payload = (token + "\n").encode("ascii")
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | nofollow | getattr(os, "O_CLOEXEC", 0)
        fd = os.open(token_path, flags, 0o600)
        info = os.fstat(fd)
        try:
            if (not stat.S_ISREG(info.st_mode) or info.st_uid != uid
                    or info.st_mode & 0o077 or info.st_nlink != 1):
                raise TokenFileError("new token file failed private-file validation")
            written = 0
            while written < len(payload):
                count = os.write(fd, payload[written:])
                if count <= 0:
                    raise TokenFileError("token file write did not complete")
                written += count
            os.fsync(fd)
        except Exception:
            os.close(fd)
            _unlink_if_same(token_path, info)
            raise
        else:
            os.close(fd)

        try:
            read_dedicated_token(token_path, home=home)
        except TokenFileError:
            _unlink_if_same(token_path, info)
            raise
        print(json.dumps({
            "schema": "TAB-pr-token-setup-v1",
            "status": "installed",
            "purpose": args.purpose,
            "path": str(token_path),
            "directory_mode": "0700",
            "file_mode": "0600",
            "token_displayed": False,
            "network": "not-used",
            "overwrite": "not-performed",
        }, sort_keys=True))
        return 0
    except (TokenFileError, OSError) as exc:
        print(json.dumps({
            "schema": "TAB-pr-token-setup-v1",
            "status": "blocked",
            "purpose": args.purpose,
            "error": str(exc),
            "token_displayed": False,
            "network": "not-used",
            "overwrite": "not-performed",
        }, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
