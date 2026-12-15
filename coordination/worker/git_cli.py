"""TAB V1-C Git adapter CLI. No Goose process is started by these commands."""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path
from .git_adapter import GitAdapterError, GitHubCliPullRequestProvider, GitTransport


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="TAB V1-C Git transport (no Goose execution)")
    parser.add_argument("--repo", required=True, type=Path, help="dedicated local Git checkout")
    parser.add_argument("--remote", default="origin")
    parser.add_argument("--task-ref", default="main")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list", help="fetch and validate pending inbox tasks")
    claim = sub.add_parser("claim", help="atomically claim one task through a unique remote ref")
    claim.add_argument("task_id")
    publish = sub.add_parser("publish", help="push an existing task branch and open a draft PR")
    publish.add_argument("branch")
    publish.add_argument("--expected-base", required=True, help="full base commit SHA verified for this task")
    publish.add_argument("--include", action="append", required=True, help="locally approved scope pattern; repeat as needed")
    publish.add_argument("--exclude", action="append", default=[], help="locally approved exclusion pattern; repeat as needed")
    publish.add_argument("--base", default="main")
    publish.add_argument("--title", required=True)
    publish.add_argument("--body-file", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        transport = GitTransport(args.repo, args.remote)
        if args.command == "list":
            tasks = transport.fetch_tasks(args.task_ref)
            print(json.dumps({"tasks":[{"task_id":t.task["task_id"],"title":t.task["title"],"sha256":t.sha256,"commit":t.commit} for t in tasks],
                              "network":"used","goose":"not-invoked"}, indent=2))
        elif args.command == "claim":
            commit = transport.claim(args.task_id, args.task_ref)
            print(json.dumps({"task_id":args.task_id,"claim_commit":commit,"goose":"not-invoked"}, indent=2))
        else:
            body = args.body_file.read_text(encoding="utf-8")
            transport.push_task_branch(args.branch, args.expected_base, args.include, args.exclude)
            url = GitHubCliPullRequestProvider(args.repo).create_draft(args.branch,args.base,args.title,body)
            print(json.dumps({"branch":args.branch,"pull_request":url,"draft":True,"merge":"not-performed","goose":"not-invoked"}, indent=2))
        return 0
    except (GitAdapterError, OSError) as exc:
        print(f"TAB ERROR: {exc}", file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
