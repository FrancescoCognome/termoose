"""Foreground one-shot prepared-task publication -> draft PR -> PR-cluster V1-A handoff.

This command is a local coordinator, not a remote dispatcher. It requires an
explicit task ID, an explicit --publish-draft opt-in, a private local policy
that already allows publication, and an interactive TTY before it starts.
Goose, receipt publication, label lifecycle, polling and dispatch are excluded.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import sys
from typing import Any

from .git_adapter import GitHubCliPullRequestProvider, GitTransport
from .policy_store import load_local_policy
from .publisher import publish_prepared_task
from .pr_cluster_audit_cli import (
    _TRUSTED_AUDITOR_VERSIONS,
    _fixed_component_digest,
    _fixed_grant_policy,
    _load_contract_validator,
)
from .pr_cluster_grant import RunGrantLedger
from .pr_queue import GitHubPrQueueClient
from .pr_task_audit_adapter import audit_published_task_pr_once

_OWNER = "FrancescoCognome"
_REPO = "termoose"
_SCHEMA = "TAB-task-pr-audit-handoff-v1"


class TaskPrAuditCliError(RuntimeError):
    """The local one-shot task-to-audit coordinator failed closed."""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Publish an already-prepared local task workspace as a Draft PR, then run PR-pinned V1-A; "
            "no Goose, receipt POST, polling or remote dispatch"
        )
    )
    parser.add_argument("--repo", required=True, type=Path, help="dedicated local Git checkout")
    parser.add_argument("--policy", required=True, type=Path, help="absolute local policy file outside the checkout")
    parser.add_argument("--remote", default="origin")
    parser.add_argument("--task-ref", default="main")
    parser.add_argument("--auditor-version", choices=_TRUSTED_AUDITOR_VERSIONS,
                        default="2026.12.28-r3.5.5")
    parser.add_argument("--api-timeout-seconds", type=int, default=10)
    parser.add_argument("--grant-ttl-seconds", type=int, default=1200)
    parser.add_argument(
        "--publish-draft", action="store_true", required=True,
        help="explicitly authorize this invocation to push the task snapshot and create its Draft PR",
    )
    parser.add_argument("task_id", help="exact task ID with an existing prepared, modified local workspace")
    return parser


def _emit(payload: dict[str, Any], emit) -> None:
    emit(json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2))


def _audit_summary(handoff) -> dict[str, Any]:
    consumer = handoff.consumer_result
    prepare = consumer.prepare_result
    audit = consumer.audit_result
    receipt = consumer.receipt if isinstance(consumer.receipt, dict) else None
    return {
        "schema": _SCHEMA,
        "status": handoff.status,
        "task_id": handoff.task_id,
        "pull_request_number": handoff.pull_request_number,
        "base_sha": handoff.base_sha,
        "head_sha": handoff.head_sha,
        "prepared_task_status": "revalidated",
        "publication": "draft-pr-created",
        "prepare_status": getattr(prepare, "status", None),
        "audit_status": getattr(audit, "status", None),
        "receipt_status": receipt.get("status") if receipt else None,
        "receipt_provenance": receipt.get("provenance") if receipt else None,
        "fetch_auth_mode": "anonymous",
        "report_persistence": "disabled",
        "github_mutations": "task-branch-and-draft-pr",
        "audit_github_access": "anonymous-get-only",
        "audit_workspace_mutations": "none",
        "receipt_publication": "not-performed",
        "label_operations": "none",
        "dispatch": "none",
        "polling": "not-started",
        "execution": "not-performed",
        "goose": "not-invoked",
    }


def main(argv: list[str] | None = None, *, emit=print) -> int:
    args = build_parser().parse_args(argv)
    phase = "local-preflight"
    try:
        if not args.repo.is_absolute() or not args.repo.is_dir():
            raise TaskPrAuditCliError("repository checkout must be an existing absolute directory")
        if not args.policy.is_absolute():
            raise TaskPrAuditCliError("local policy path must be absolute")
        if type(args.api_timeout_seconds) is not int or not 1 <= args.api_timeout_seconds <= 30:
            raise TaskPrAuditCliError("API timeout must be in 1..30 seconds")
        if type(args.grant_ttl_seconds) is not int or not 1200 <= args.grant_ttl_seconds <= 7200:
            raise TaskPrAuditCliError("grant TTL must be in 1200..7200 seconds")
        if not sys.stdin.isatty() or not sys.stdout.isatty():
            raise TaskPrAuditCliError("foreground stdin/stdout TTY is required before publication and local grant confirmation")
        home = Path(os.environ.get("HOME", "")).expanduser()
        if not home.is_absolute():
            raise TaskPrAuditCliError("HOME must be absolute")

        phase = "policy"
        policy = load_local_policy(args.policy, repository_root=args.repo)
        if policy.allow_publication is not True:
            raise TaskPrAuditCliError("local policy does not allow draft publication")
        if policy.allow_goose_execution is not False:
            raise TaskPrAuditCliError("this coordinator requires Goose execution to remain disabled")

        phase = "prepared-task-publication"
        transport = GitTransport(
            args.repo,
            args.remote,
            allowed_remote_url="https://github.com/FrancescoCognome/termoose.git",
        )
        # The task must already have been prepared and its workspace edited by
        # a trusted local workflow. The publisher revalidates the task, policy,
        # workspace manifest, non-empty diff, static checks and base before any
        # push. This CLI deliberately does not create a fresh empty workspace.
        publication = publish_prepared_task(
            transport,
            policy=policy,
            policy_path=args.policy,
            task_id=args.task_id,
            task_ref=args.task_ref,
            pr_provider=GitHubCliPullRequestProvider(
                args.repo, repository=f"{_OWNER}/{_REPO}"
            ),
            required_base_ref="main",
        )
        phase = "publication-reconciliation"
        if (
            not isinstance(publication, dict)
            or publication.get("status") != "published"
            or publication.get("task_id") != args.task_id
            or publication.get("branch") != f"agent/goose/{args.task_id}"
            or publication.get("base_ref") != "main"
            or publication.get("publication") != "draft-pr-created"
            or publication.get("execution") != "not-performed"
            or publication.get("goose") != "not-invoked"
            or publication.get("polling") != "not-started"
        ):
            raise TaskPrAuditCliError(
                "publisher result does not match the fixed prepared-task publication contract"
            )

        phase = "audit-handoff"
        client = GitHubPrQueueClient(
            owner=_OWNER,
            repo=_REPO,
            timeout_seconds=args.api_timeout_seconds,
        )
        request_validator = _load_contract_validator("tab-pr-cluster-request")
        receipt_validator = _load_contract_validator("tab-pr-cluster-receipt")
        auditor_root = home / ".local" / "opt" / "termoose-auditor" / args.auditor_version
        handoff = audit_published_task_pr_once(
            publication,
            home=home,
            trusted_auditor_root=auditor_root,
            client=client,
            grant_ledger=RunGrantLedger(home),
            grant_policy=_fixed_grant_policy(),
            component_digest=_fixed_component_digest("anonymous", "disabled"),
            request_validator=request_validator,
            receipt_validator=receipt_validator,
            requested_ttl_seconds=args.grant_ttl_seconds,
        )
        _emit(_audit_summary(handoff), emit)
        return 0 if handoff.status == "completed" else 1

    except Exception:
        reasons = {
            "local-preflight": "local preflight failed before task processing",
            "policy": "local policy blocked the operation",
            "prepared-task-publication": "prepared task publication failed or is uncertain; inspect local publication reports and remote branch/PR before retry",
            "publication-reconciliation": "published PR identity differs from the fixed publication contract; preserve the PR and reconcile manually before retry",
            "audit-handoff": "V1-A handoff failed or is uncertain; preserve local state and inspect before retry",
        }
        _emit({
            "schema": _SCHEMA,
            "status": "blocked",
            "phase": phase,
            "reason": reasons.get(phase, "operation failed closed"),
            "retry": "not-automatic",
            "receipt_publication": "not-performed",
            "label_operations": "none",
            "dispatch": "none",
            "polling": "not-started",
            "execution": "not-performed",
            "goose": "not-invoked",
        }, emit)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
