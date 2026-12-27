"""Explicit one-shot CLI for fixed Termux PR test profiles."""
from __future__ import annotations

import argparse
from dataclasses import asdict
import json
import os
from pathlib import Path

from .tab_devtools import DevtoolsError, available_profiles, run_profile


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run a fixed Termoose test profile; explicit --execute-checks required"
    )
    parser.add_argument("--list-profiles", action="store_true")
    parser.add_argument("--pr-number", type=int)
    parser.add_argument("--head-sha")
    parser.add_argument("--profile", choices=tuple(available_profiles()))
    parser.add_argument("--execute-checks", action="store_true",
                        help="explicitly authorize repository test/build code execution under the Termux UID")
    parser.add_argument("--timeout-seconds", type=int, default=300)
    parser.add_argument("--max-output-bytes", type=int, default=2 * 1024 * 1024)
    args = parser.parse_args(argv)

    if args.list_profiles:
        print(json.dumps({
            "schema": "TAB-devtools-catalog-v1",
            "profiles": {key: list(value) for key, value in available_profiles().items()},
            "execution": "not-performed",
            "goose": "not-invoked",
        }, sort_keys=True))
        return 0

    if not args.execute_checks:
        print(json.dumps({
            "schema": "TAB-devtools-v1",
            "status": "blocked",
            "error": "explicit --execute-checks is required",
            "execution": "not-performed",
            "goose": "not-invoked",
        }, sort_keys=True))
        return 2
    if args.pr_number is None or args.pr_number < 1 or not args.head_sha or not args.profile:
        print(json.dumps({
            "schema": "TAB-devtools-v1",
            "status": "blocked",
            "error": "PR number, exact head SHA and fixed profile are required",
            "execution": "not-performed",
            "goose": "not-invoked",
        }, sort_keys=True))
        return 2

    home = Path(os.environ.get("HOME", "")).expanduser()
    if not home.is_absolute():
        print(json.dumps({
            "schema": "TAB-devtools-v1",
            "status": "blocked",
            "error": "HOME must be absolute",
            "execution": "not-performed",
            "goose": "not-invoked",
        }, sort_keys=True))
        return 2
    worktree = (
        home / ".local" / "share" / "termoose" / "tab" / "worktrees"
        / f"pr-{args.pr_number}-{args.head_sha[:12]}"
    )
    try:
        result = run_profile(
            worktree=worktree,
            expected_head_sha=args.head_sha,
            profile_id=args.profile,
            timeout_seconds=args.timeout_seconds,
            max_output_bytes=args.max_output_bytes,
            execution_authorized=True,
        )
    except DevtoolsError as exc:
        print(json.dumps({
            "schema": "TAB-devtools-v1",
            "status": "blocked",
            "error": str(exc),
            "execution": "not-performed",
            "goose": "not-invoked",
        }, sort_keys=True))
        return 2

    print(json.dumps(asdict(result), ensure_ascii=False, sort_keys=True))
    return 0 if result.status == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
