"""Explicit metadata-only Goose CLI preflight; never fetches or executes TAB tasks."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .goose_executor import GooseExecutionError, preflight_goose_metadata


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run only the hash-pinned Goose --version and run --help probes."
    )
    parser.add_argument(
        "--goose-bin",
        required=True,
        type=Path,
        help="exact staged official Goose v1.60.2 executable",
    )
    args = parser.parse_args(argv)
    try:
        version, help_output = preflight_goose_metadata(
            goose_bin=args.goose_bin,
            expected_android_user_id=0,
        )
    except (GooseExecutionError, OSError) as exc:
        print(f"GOOSE METADATA PREFLIGHT ERROR: {exc}", file=sys.stderr)
        return 2

    print(version)
    print(help_output, end="" if help_output.endswith("\n") else "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
