"""Foreground setup/login/status commands for the local TAB weekly password."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys

from .pr_cluster_operator_auth import (
    OperatorAuthError,
    interactive_login,
    interactive_setup,
    weekly_login_status,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Configure or inspect the local weekly TAB operator login"
    )
    parser.add_argument("action", choices=("setup", "login", "status"))
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    home = Path(os.environ.get("HOME", "")).expanduser()
    try:
        if not home.is_absolute():
            raise OperatorAuthError("HOME must be an absolute path")
        if args.action == "setup":
            interactive_setup(home)
            status, remaining = weekly_login_status(home)
            result = {
                "status": "configured",
                "weekly_login": status,
                "remaining_seconds": remaining,
                "valid_until_reboot": True,
                "plaintext_password_stored": False,
            }
        elif args.action == "login":
            interactive_login(home)
            status, remaining = weekly_login_status(home)
            result = {
                "status": "authenticated",
                "weekly_login": status,
                "remaining_seconds": remaining,
                "valid_until_reboot": True,
                "plaintext_password_stored": False,
            }
        else:
            status, remaining = weekly_login_status(home)
            result = {
                "status": status,
                "remaining_seconds": remaining,
                "valid_until_reboot": True,
                "plaintext_password_stored": False,
            }
        print(json.dumps(result, sort_keys=True))
        return 0
    except (OperatorAuthError, OSError) as exc:
        print(f"TAB AUTH ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
