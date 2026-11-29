"""Explicit one-shot TAB CLI; no polling, task execution or Goose invocation."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .git_adapter import GitAdapterError, GitTransport
from .lifecycle import OrchestrationError, claim_task, plan_pending_tasks, prepare_task
from .policy_store import PolicyLoadError, load_local_policy


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="TAB one-shot planner/claimer (never executes tasks)")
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
    args = parser.parse_args(argv)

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
        else:
            result = prepare_task(
                transport, policy=policy, task_id=args.task_id, task_ref=args.task_ref
            ).to_dict()
        print(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2))
        return 0
    except (GitAdapterError, PolicyLoadError, OrchestrationError, OSError) as exc:
        print(f"TAB ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
