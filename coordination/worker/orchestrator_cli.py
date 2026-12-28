"""Explicit one-shot TAB CLI; task execution is separately policy-gated and never polled."""
from __future__ import annotations

import argparse
from dataclasses import asdict
import json
import sys
from pathlib import Path

from .git_adapter import GitAdapterError, GitHubCliPullRequestProvider, GitOperationControl, GitTransport
from .execution import TaskExecutionError, execute_task_once
from .goose_executor import GooseExecutionError, require_goose_execution_gate
from .lifecycle import OrchestrationError, check_prepared_task, claim_task, plan_pending_tasks, prepare_task
from .policy_store import PolicyLoadError, load_local_policy
from .orchestrator import PlanningError, plan_task
from .publication import PublicationGateError, build_publication_plan
from .pipeline import PipelineError, run_task_once
from .polling import PollingError, poll_tasks_bounded, poll_tasks_once
from .publisher import PublicationError, publish_prepared_task
from .recovery import RecoveryInspectionError, inspect_claim_recovery


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="TAB Git-only orchestrator; Goose remains hard-disabled pending security gate")
    parser.add_argument("--repo", required=True, type=Path, help="dedicated local Git checkout")
    parser.add_argument("--policy", required=False, type=Path, help="absolute local policy file outside checkout (not read by inspect-recovery)")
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
    poll = sub.add_parser(
        "poll-once",
        help="scan the inbox once; read-only unless one task is explicitly selected for preparation",
    )
    poll.add_argument("--prepare-task-id", help="explicitly claim and prepare this exact eligible task")
    poll.add_argument("--budget-seconds", type=int, default=120)
    poll.add_argument("--git-timeout-seconds", type=int, default=15)
    poll.add_argument("--max-tasks", type=int, default=100)
    poll.add_argument("--stop-file", type=Path, help="absolute external file whose presence stops the operation")
    poll.add_argument(
        "--anonymous-fetch", action="store_true",
        help="poll only the public allowlisted repository without Git credential helpers or SSH agent",
    )
    bounded = sub.add_parser(
        "poll-bounded",
        help="opt-in bounded foreground polling; read-only, no task preparation or background service",
    )
    bounded.add_argument("--enable-scheduler", action="store_true", required=True,
                         help="explicitly enable this bounded foreground loop")
    bounded.add_argument("--max-cycles", type=int, required=True)
    bounded.add_argument("--interval-seconds", type=int, required=True)
    bounded.add_argument("--budget-seconds", type=int, required=True)
    bounded.add_argument("--git-timeout-seconds", type=int, required=True)
    bounded.add_argument("--max-tasks", type=int, default=100)
    bounded.add_argument("--stop-file", type=Path, required=True,
                         help="absolute stop file outside the checkout; presence stops the loop")
    inspect_recovery = sub.add_parser(
        "inspect-recovery",
        help="read local claim receipt and remote claim ref without changing either",
    )
    inspect_recovery.add_argument("task_id")
    execute = sub.add_parser("execute", help="HARD-DISABLED until the security gate and separate supervisor authorization pass")
    execute.add_argument("task_id")
    execute.add_argument("--goose-bin", required=True, type=Path, help="absolute path to the Goose executable")
    execute.add_argument("--authorize-goose-execution", action="store_true", help="one-shot supervisor authorization; ineffective while the code gate is closed")
    execute.add_argument("--acknowledge-unconfined-risk", action="store_true", help="explicitly acknowledge same-UID access risk; ineffective while the code gate is closed")
    execute.add_argument("--publish", action="store_true", help="also publish a draft PR; requires the separate local publication grant")
    args = parser.parse_args(argv)

    if args.command == "poll-once" and args.anonymous_fetch:
        if args.prepare_task_id is not None:
            print(
                "TAB ERROR: --anonymous-fetch is read-only and cannot be combined with --prepare-task-id",
                file=sys.stderr,
            )
            return 2
        if args.task_ref != "main":
            print(
                "TAB ERROR: --anonymous-fetch is restricted to the main inbox ref",
                file=sys.stderr,
            )
            return 2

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

    if args.command == "execute":
        try:
            require_goose_execution_gate(
                supervisor_authorized=args.authorize_goose_execution,
                acknowledge_unconfined_risk=args.acknowledge_unconfined_risk,
            )
        except GooseExecutionError as exc:
            print(f"TAB ERROR: {exc}", file=sys.stderr)
            return 2

    try:
        if args.command == "poll-once" and args.anonymous_fetch and (
            type(args.max_tasks) is not int or not 1 <= args.max_tasks <= 100
        ):
            raise PollingError("max-tasks for anonymous poll-once must be an integer in 1..100")
        if args.command == "poll-bounded":
            if type(args.max_cycles) is not int or not 1 <= args.max_cycles <= 10:
                raise PollingError("max-cycles must be an integer in 1..10")
            if type(args.interval_seconds) is not int or not 1 <= args.interval_seconds <= 300:
                raise PollingError("interval-seconds must be an integer in 1..300")
            if type(args.max_tasks) is not int or not 1 <= args.max_tasks <= 100:
                raise PollingError("max-tasks for poll-bounded must be an integer in 1..100")
            if type(args.budget_seconds) is not int or not 1 <= args.budget_seconds <= 600:
                raise PollingError("budget-seconds must be an integer in 1..600")
            if type(args.git_timeout_seconds) is not int or not 1 <= args.git_timeout_seconds <= 30:
                raise PollingError("git-timeout-seconds must be an integer in 1..30")
            if not args.stop_file.is_absolute():
                raise PollingError("stop-file must use an absolute path")
        if args.command == "inspect-recovery":
            policy = None
        else:
            if args.policy is None:
                raise PolicyLoadError("a local --policy file is required for this command")
            policy = load_local_policy(args.policy, repository_root=args.repo)
        if args.command in {"poll-once", "poll-bounded"}:
            if type(args.git_timeout_seconds) is not int or not 1 <= args.git_timeout_seconds <= 30:
                raise PollingError("git-timeout-seconds must be an integer in 1..30")
            control = GitOperationControl(
                budget_seconds=args.budget_seconds,
                max_tasks=args.max_tasks,
                stop_file=args.stop_file,
            )
            transport_options = {}
            if args.command == "poll-once" and args.anonymous_fetch:
                transport_options["anonymous_fetch"] = True
            transport = GitTransport(
                args.repo,
                args.remote,
                timeout=args.git_timeout_seconds,
                control=control,
                **transport_options,
            )
        else:
            transport = GitTransport(args.repo, args.remote)
        if args.command == "inspect-recovery":
            result = inspect_claim_recovery(transport, task_id=args.task_id)
        elif args.command == "poll-once":
            result = poll_tasks_once(
                transport,
                policy=policy,
                task_ref=args.task_ref,
                prepare_task_id=args.prepare_task_id,
            )
        elif args.command == "poll-bounded":
            result = poll_tasks_bounded(
                transport,
                policy=policy,
                task_ref=args.task_ref,
                enabled=args.enable_scheduler,
                max_cycles=args.max_cycles,
                interval_seconds=args.interval_seconds,
            )
        elif args.command == "execute":
            result = execute_task_once(
                transport, policy=policy, policy_path=args.policy,
                task_id=args.task_id, goose_bin=args.goose_bin,
                task_ref=args.task_ref, publish=args.publish,
                supervisor_authorized=args.authorize_goose_execution,
                acknowledge_unconfined_risk=args.acknowledge_unconfined_risk,
            )
        elif args.command == "plan":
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
        if args.command == "poll-once" and args.anonymous_fetch:
            result["authentication"] = "anonymous"
            result["credential_sources"] = "disabled"
        print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
        if args.command == "inspect-recovery":
            return 1 if result.get("action_required") else 0
        if args.command == "poll-once":
            if result.get("status") == "selected-task-blocked":
                return 1
            pipeline_status = result.get("pipeline", {}).get("status")
            if pipeline_status in {"blocked", "checks-failed", "checks-blocked"}:
                return 1
            return 0
        if args.command == "poll-bounded":
            if result.get("stop_reason") in {
                "budget-exhausted", "budget-insufficient-for-next-cycle", "control-error"
            }:
                return 1
            return 0
        if args.command in {"check", "publish-plan", "run"} and result.get("status") not in {"passed", "preflight-passed"}:
            return 1
        if args.command == "publish" and result.get("status") != "published":
            return 1
        if args.command == "execute" and result.get("status") not in {"execution-checked", "published"}:
            return 1
        return 0
    except (GitAdapterError, PolicyLoadError, OrchestrationError, RecoveryInspectionError, PublicationGateError, PlanningError, PipelineError, PollingError, PublicationError, TaskExecutionError, OSError) as exc:
        print(f"TAB ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
