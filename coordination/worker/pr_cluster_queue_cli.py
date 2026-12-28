"""Manual one-shot bridge from the anonymous PR queue to the V1-A consumer.

The operator explicitly selects a PR number. The queue is only an untrusted
coordination hint: the existing V1-A consumer still performs pinned preflight,
local preview, TTY confirmation, durable grant/claim, prepare and trusted audit.
This CLI never publishes receipts, changes labels, polls, or executes PR code.
"""
from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from typing import Any, Callable, Sequence

from .pr_queue import GitHubPrQueueClient, PrQueueError, PrQueueSnapshot


_OWNER = "FrancescoCognome"
_REPO = "termoose"
_REPOSITORY = f"{_OWNER}/{_REPO}"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Manual anonymous TAB queue intake. Listing is read-only; audit requires "
            "an explicit PR number and then uses the existing V1-A local grant/TTY flow."
        )
    )
    sub = parser.add_subparsers(dest="command", required=True)
    list_parser = sub.add_parser("list", help="list bounded tab:ready draft PR candidates")
    list_parser.add_argument("--timeout-seconds", type=int, default=10)
    audit_parser = sub.add_parser(
        "audit",
        help="audit one explicitly selected queued PR through the existing V1-A consumer",
    )
    audit_parser.add_argument("--pr-number", type=int, required=True)
    audit_parser.add_argument("--timeout-seconds", type=int, default=10)
    return parser


def _render_intake(result: PrQueueSnapshot) -> dict[str, Any]:
    status = "blocked" if result.truncated else "ready" if result.candidates else "empty"
    return {
        "schema": "TAB-anonymous-pr-queue-intake-v1",
        "status": status,
        "repository": result.repository,
        "scanned": result.scanned,
        "candidate_count": len(result.candidates),
        "truncated": result.truncated,
        "candidates": [asdict(item) for item in result.candidates],
        "authentication": "anonymous",
        "github_mutations": "none",
        "execution": "not-performed",
        "dispatch": "none",
        "polling": "not-started",
        "goose": "not-invoked",
    }


def main(
    argv: Sequence[str] | None = None,
    *,
    intake_factory: Callable[..., Any] = GitHubPrQueueClient,
    audit_cli_runner: Callable[[list[str]], int] | None = None,
    emit: Callable[[str], None] = print,
) -> int:
    args = build_parser().parse_args(list(argv) if argv is not None else None)
    if type(args.timeout_seconds) is not int or not 1 <= args.timeout_seconds <= 30:
        emit(json.dumps({
            "schema": "TAB-anonymous-pr-queue-intake-v1",
            "status": "blocked",
            "reason": "timeout must be an integer in 1..30 seconds",
            "github_mutations": "none",
            "execution": "not-performed",
        }, sort_keys=True))
        return 2

    try:
        intake = intake_factory(
            owner=_OWNER, repo=_REPO, token=None, timeout_seconds=args.timeout_seconds
        )
        result = intake.list_ready_anonymous()
    except PrQueueError as exc:
        emit(json.dumps({
            "schema": "TAB-anonymous-pr-queue-intake-v1",
            "status": "blocked",
            "repository": _REPOSITORY,
            "reason": str(exc)[:240],
            "authentication": "anonymous",
            "github_mutations": "none",
            "execution": "not-performed",
            "dispatch": "none",
            "polling": "not-started",
            "goose": "not-invoked",
        }, ensure_ascii=False, sort_keys=True))
        return 2

    if args.command == "list":
        document = _render_intake(result)
        emit(json.dumps(document, ensure_ascii=False, sort_keys=True))
        return 2 if result.truncated else 0

    if result.truncated or not result.candidates:
        document = _render_intake(result)
        document["status"] = "blocked"
        document["reason"] = "queue is incomplete or contains no eligible draft PR"
        emit(json.dumps(document, ensure_ascii=False, sort_keys=True))
        return 2

    selected = [item for item in result.candidates if item.number == args.pr_number]
    if len(selected) != 1:
        document = _render_intake(result)
        document["status"] = "blocked"
        document["reason"] = (
            "selected PR is not present exactly once in the current complete tab:ready queue"
        )
        emit(json.dumps(document, ensure_ascii=False, sort_keys=True))
        return 2

    candidate = selected[0]
    cli_args = [
        "--repository", _REPOSITORY,
        "--pr-number", str(candidate.number),
        "--expected-head-ref", candidate.head_ref,
        "--expected-base-sha", candidate.base_sha,
        "--expected-head-sha", candidate.head_sha,
        "--anonymous-fetch",
        "--no-report-persistence",
        "--api-timeout-seconds", str(args.timeout_seconds),
    ]
    if audit_cli_runner is None:
        from .pr_cluster_audit_cli import main as audit_cli_runner
    return audit_cli_runner(cli_args)


if __name__ == "__main__":
    raise SystemExit(main())
