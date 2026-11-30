"""Explicit one-shot TAB CLI; task execution is separately policy-gated and never polled."""
from __future__ import annotations

import argparse
from dataclasses import asdict
import json
import sys
from pathlib import Path

from .git_adapter import GitAdapterError, GitHubCliPullRequestProvider, GitTransport
from .lifecycle import OrchestrationError, check_prepared_task, claim_task, plan_pending_tasks, prepare_task
from .policy_store import PolicyLoadError, load_local_policy
from .orchestrator import PlanningError, plan_task
from .publication import PublicationGateError, build_publication_plan
from .pipeline import PipelineError, run_task_once
from .publisher import PublicationError, publish_prepared_task
from .execution import TaskExecutionError, execute_task_once


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="TAB one-shot planner, Goose executor and supervised publisher")
    parser.add_argument("--repo", required=True, type=Path, help="dedicated local Git checkout")
    parser.add_argument("--policy", required=True, type=Path, help="absolute local policy file outside checkout")
    parser.add_argument("--remote", default="origin")
    parser.add_argument("--task-ref", default="main")
    sub = parser.add_subparsers(dest="command", required=True)
    plan = sub.add_parser("plan", help="fetch inbox and evaluate local policy without claiming")
    plan.add_argument("--task-id")
    claim = sub.add_parser("claim", help="explicitly claim one task after local policy validation")
    claim.add_argument("task_id")
    prepare = sub.add_parser("prepare", help="claim a task and create a private base workspace; never executes it")
    prepare.add_argument("task_id")
    check = sub.add_parser("check", help="run trusted static checks on an already prepared workspace")
    check.add_argument("task_id")
    publish_plan = sub.add_parser("publish-plan", help="validate publication readiness without creating commits or pushing")
    publish_plan.add_argument("task_id")
    run = sub.add_parser(
        "run",
        help="one-shot intake, prepare, static checks and publication preflight; never runs Goose or publishes",
    )
    run.add_argument("task_id")
    publish = sub.add_parser("publish", help="explicitly publish a checked task as one snapshot commit and one draft PR")
    publish.add_argument("task_id")
    execute = sub.add_parser("execute", help="execute one prepared task through Goose under local policy")
    execute.add_argument("task_id")
    execute.add_argument("--goose-bin", required=True, type=Path, help="absolute Goose CLI path in this Android user")
    execute.add_argument("--publish", action="store_true", help="also create a draft PR if local publication policy allows it")
    args = parser.parse_args(argv)

    # A claim-only operation leaves a permanent remote reservation without
    # the workspace required by the later check/prepare lifecycle. Keep the
    # legacy command name only to fail closed; use prepare for acquisition.
    if args.command == "claim":
        print(
            "TAB ERROR: claim-only mode is disabled; use the policy-bound "
            "prepare command to claim and materialize the workspace",
            file=sys.stderr,
        )
        return 2

    try:
        policy = load_local_policy(args.policy, repository_root=args.repo)
        transport = GitTransport(args.repo, args.remote)
        if args.command == "plan":
            result = {
                "tasks": plan_pending_tasks(
                    transport, policy=policy, task_ref=args.task_ref, task_id=args.task_id,
                    persist_reports=True,
                ),
                "network": "used",
                "execution": "not-performed",
                "goose": "not-invoked",
                "polling": "not-started",
                "audit_reports": "written-locally-under-.git/tab-reports",
            }
        elif args.command == "claim":
            result = claim_task(
                transport, policy=policy, task_id=args.task_id, task_ref=args.task_ref
            ).to_dict()
        elif args.command == "prepare":
            result = prepare_task(
                transport, policy=policy, task_id=args.task_id, task_ref=args.task_ref
            ).to_dict()
        elif args.command == "run":
            result = run_task_once(
                transport, policy=policy, task_id=args.task_id, task_ref=args.task_ref
            )
        elif args.command == "execute":
            result = execute_task_once(
                transport, policy=policy, policy_path=args.policy,
                task_id=args.task_id, task_ref=args.task_ref,
                goose_bin=args.goose_bin, publish=args.publish,
            )
        elif args.command == "publish":
            result = publish_prepared_task(
                transport, policy=policy, policy_path=args.policy,
                task_id=args.task_id, task_ref=args.task_ref,
                pr_provider=GitHubCliPullRequestProvider(args.repo),
            )
        elif args.command == "check":
            checked = check_prepared_task(
                transport, policy=policy, task_id=args.task_id, task_ref=args.task_ref
            )
            result = {
                "task_id": args.task_id,
                "status": checked.report.status,
                "report": checked.report.to_dict(),
                "report_path": checked.report_path,
                "diff": asdict(checked.diff) if checked.diff is not None else None,
                "secret_findings": [asdict(item) for item in checked.secret_findings],
                "execution": "not-performed",
                "goose": "not-invoked",
                "polling": "not-started",
                "publication": "not-authorized",
            }
        else:
            checked = check_prepared_task(
                transport, policy=policy, task_id=args.task_id, task_ref=args.task_ref
            )
            matches = [item for item in transport.fetch_tasks(args.task_ref)
                       if item.task["task_id"] == args.task_id]
            if len(matches) != 1:
                raise PublicationGateError("task is not present exactly once in the pending inbox")
            task_item = matches[0]
            # check_prepared_task fetched and validated a specific inbox commit.
            # Bind the publication preflight to that same commit and task digest;
            # otherwise a same-content re-commit between the two fetches could
            # produce a candidate from stale audit provenance.
            if (task_item.commit != checked.report.task_commit
                    or task_item.sha256 != checked.report.task_sha256):
                raise PublicationGateError(
                    "task inbox commit or digest changed after static checks; rerun checks"
                )
            approved_plan = plan_task(task_item.task, task_sha256=task_item.sha256, policy=policy)
            if checked.report.base_commit is None:
                raise PublicationGateError("checked workspace has no recorded base commit")
            result = build_publication_plan(
                task=task_item.task, plan=approved_plan, policy=policy,
                checks=checked, expected_base_commit=checked.report.base_commit,
            ).to_dict()
        print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
        if args.command in {"check", "publish-plan", "run"} and result.get("status") not in {"passed", "preflight-passed"}:
            return 1
        if args.command == "publish" and result.get("status") != "published":
            return 1
        if args.command == "execute" and result.get("status") not in {"execution-checked", "published"}:
            return 1
        return 0
    except (GitAdapterError, PolicyLoadError, OrchestrationError, PublicationGateError, PlanningError, PipelineError, PublicationError, TaskExecutionError, OSError) as exc:
        print(f"TAB ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
