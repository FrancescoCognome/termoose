"""Read-only CLI for the ChatGPT-led GitHub PR queue."""
from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

from .pr_queue import GitHubPrQueueClient, PrQueueError, read_dedicated_token


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Read-only TAB intake for ChatGPT-authored GitHub pull requests"
    )
    parser.add_argument("--repository", required=True, help="allowlisted owner/name")
    parser.add_argument("--token-file", required=True, type=Path,
                        help="private fine-grained PAT file below HOME; never pass the token itself")
    parser.add_argument("--base-ref", action="append", dest="base_refs",
                        help="allowlisted PR base branch; may be repeated (default: main)")
    parser.add_argument("--timeout-seconds", type=int, default=10)
    args = parser.parse_args(argv)

    try:
        if "/" not in args.repository:
            raise PrQueueError("repository must use owner/name form")
        owner, repo = args.repository.split("/", 1)
        if not owner or not repo or "/" in repo:
            raise PrQueueError("repository must use owner/name form")
        if type(args.timeout_seconds) is not int or not 1 <= args.timeout_seconds <= 30:
            raise PrQueueError("timeout-seconds must be an integer in 1..30")
        token = read_dedicated_token(args.token_file)
        client = GitHubPrQueueClient(
            owner=owner,
            repo=repo,
            token=token,
            timeout_seconds=args.timeout_seconds,
        )
        snapshot = client.list_ready(
            allowed_base_refs=tuple(args.base_refs or ["main"])
        )
        result = {
            "schema": "TAB-pr-queue-v1",
            "status": "blocked" if snapshot.truncated else "passed",
            "repository": snapshot.repository,
            "scanned": snapshot.scanned,
            "candidate_count": len(snapshot.candidates),
            "truncated": snapshot.truncated,
            "pull_requests": [asdict(item) for item in snapshot.candidates],
            "execution": "not-performed",
            "goose": "not-invoked",
            "github_mutations": "none",
        }
        print(json.dumps(result, ensure_ascii=False, sort_keys=True))
        return 2 if snapshot.truncated else 0
    except PrQueueError as exc:
        print(json.dumps({
            "schema": "TAB-pr-queue-v1",
            "status": "blocked",
            "error": str(exc),
            "execution": "not-performed",
            "goose": "not-invoked",
            "github_mutations": "none",
        }, ensure_ascii=False, sort_keys=True))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
