"""Read-only CLI for inspecting one locally allowlisted acquired source."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
from typing import Callable, Sequence

from .source_acquire import SOURCE_TARGETS
from .source_inspect import (
    SourceInspectError,
    inspect_acquired_source,
    result_json,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Verify one locally allowlisted acquired source against its pinned Git tree. "
            "Read-only: no TTY confirmation, network, writes or source execution."
        )
    )
    parser.add_argument("--target", required=True, choices=tuple(SOURCE_TARGETS))
    return parser


def main(
    argv: Sequence[str] | None = None,
    *,
    inspect_fn: Callable[..., object] | None = None,
    emit: Callable[[str], object] = print,
) -> int:
    args = build_parser().parse_args(argv)
    home_raw = os.environ.get("HOME", "")
    home = Path(home_raw).expanduser()
    if not home.is_absolute():
        emit("TAB ERROR: HOME must be absolute; no operation performed")
        return 2
    try:
        inspector = inspect_acquired_source if inspect_fn is None else inspect_fn
        result = inspector(target_id=args.target, home=home)
    except (SourceInspectError, OSError) as exc:
        emit(f"TAB ERROR: {exc}")
        return 2
    emit(result_json(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
