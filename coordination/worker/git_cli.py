"""TAB V1-C Git adapter CLI. No Goose process is started by these commands."""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path
from .git_adapter import GitAdapterError, GitTransport


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="TAB V1-C Git transport (no Goose execution)")
    parser.add_argument("--repo", required=True, type=Path, help="dedicated local Git checkout")
    parser.add_argument("--remote", default="origin")
    parser.add_argument("--task-ref", default="main")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list", help="fetch and validate pending inbox tasks")
    claim = sub.add_parser("claim", help="atomically claim one task through a unique remote ref")
    claim.add_argument("task_id")
    sub.add_parser(
        "publish",
        help="disabled: publication must use the integrated V1-N preflight path",
    )
    args = parser.parse_args(argv)

    # Legacy V1-C mutations bypass the local-policy lifecycle. Keep their
    # command names only to fail closed for existing scripts; do this before
    # opening the checkout or contacting GitHub.
    if args.command == "claim":
        print(
            "TAB ERROR: direct claim is disabled; use the policy-bound "
            "orchestrator prepare command",
            file=sys.stderr,
        )
        return 2
    if args.command == "publish":
        print(
            "TAB ERROR: direct publish is disabled; run the V1-N publication "
            "preflight and use a separately reviewed publisher integration",
            file=sys.stderr,
        )
        return 2

    try:
        transport = GitTransport(args.repo, args.remote)
        if args.command == "list":
            tasks = transport.fetch_tasks(args.task_ref)
            print(json.dumps({
                "tasks": [
                    {"task_id": item.task["task_id"], "title": item.task["title"],
                     "sha256": item.sha256, "commit": item.commit}
                    for item in tasks
                ],
                "network": "used",
                "goose": "not-invoked",
            }, indent=2))
        elif args.command == "claim":
            commit = transport.claim(args.task_id, args.task_ref)
            print(json.dumps({
                "task_id": args.task_id,
                "claim_commit": commit,
                "goose": "not-invoked",
            }, indent=2))
        return 0
    except (GitAdapterError, OSError) as exc:
        print(f"TAB ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
