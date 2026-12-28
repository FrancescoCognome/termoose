"""Manual TTY entry point for the fixed, non-dispatchable source acquisition."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
from typing import Callable, Sequence

from .source_acquire import (
    OPERATION_ID,
    SOURCE_TARGETS,
    SourceAcquireError,
    acquire_pinned_source,
    result_json,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Acquire one locally allowlisted source release into a private workspace. "
            "Foreground TTY confirmation is mandatory; no source code is executed."
        )
    )
    parser.add_argument("--target", required=True, choices=tuple(SOURCE_TARGETS))
    return parser


def main(
    argv: Sequence[str] | None = None,
    *,
    is_tty: bool | None = None,
    input_fn: Callable[[str], str] = input,
    emit: Callable[[str], object] = print,
    acquire_fn=None,
) -> int:
    args = build_parser().parse_args(argv)
    tty = sys.stdin.isatty() if is_tty is None else is_tty
    if tty is not True:
        emit("TAB ERROR: source acquisition requires an interactive TTY; no operation performed")
        return 2
    home_raw = os.environ.get("HOME", "")
    home = Path(home_raw).expanduser()
    if not home.is_absolute():
        emit("TAB ERROR: HOME must be absolute; no operation performed")
        return 2

    target = SOURCE_TARGETS[args.target]
    preview = {
        "operation_id": OPERATION_ID,
        "target_id": target.target_id,
        "repository": target.repository,
        "repository_id": target.repository_id,
        "tag": target.tag,
        "tag_object_sha": target.tag_object_sha,
        "tag_signature": target.tag_signature,
        "commit_sha": target.commit_sha,
        "tree_sha": target.tree_sha,
        "maximum_files": target.max_files,
        "maximum_file_bytes": target.max_file_bytes,
        "maximum_total_bytes": target.max_total_bytes,
        "effects": [
            "Anonymous GitHub API GET verifies the fixed numeric repository ID and public, non-archived state without redirects.",
            "Fetch the exact locally pinned public Git tag using the trusted local Git executable with redirects disabled.",
            "Verify tag object, commit and tree identities before materializing source files.",
            "Write regular files only under a new private HOME workspace.",
        ],
        "not_performed": [
            "No credential read.",
            "No GitHub mutation.",
            "No shell, hook, filter, script, build, test or repository code execution.",
            "No installation, service activation, polling, dispatch or Goose invocation.",
        ],
    }
    emit(json.dumps(preview, ensure_ascii=False, sort_keys=True, indent=2))
    confirmation = f"ACQUIRE {target.target_id}"
    try:
        answer = input_fn(f"Type exactly '{confirmation}' to continue: ")
    except (EOFError, OSError):
        emit("TAB: confirmation unavailable; operation cancelled")
        return 2
    if answer != confirmation:
        emit("TAB: confirmation did not match; operation cancelled")
        return 2
    try:
        runner = acquire_pinned_source if acquire_fn is None else acquire_fn
        result = runner(target_id=target.target_id, home=home)
    except (SourceAcquireError, OSError) as exc:
        emit(f"TAB ERROR: {exc}")
        return 2
    emit(result_json(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
