"""Supervised one-shot inbox polling; no scheduler or task-code execution."""
from __future__ import annotations

from typing import Any

from .git_adapter import GitTransport
from .orchestrator import PlanningError, plan_task
from .pipeline import run_task_once
from .policy import LocalPolicy


class PollingError(RuntimeError):
    """The one-shot inbox scan could not preserve task provenance."""


def poll_tasks_once(
    transport: GitTransport,
    *,
    policy: LocalPolicy,
    task_ref: str = "main",
    prepare_task_id: str | None = None,
) -> dict[str, Any]:
    """Scan once; optionally prepare exactly one task explicitly selected by the caller.

    A plain poll is read-only apart from Git fetch. Supplying prepare_task_id
    explicitly opts into the existing supervised claim/workspace/static-check
    lifecycle for that exact task. The first poll's digest and commit are bound
    into the second intake so a changed task is rejected before claim.
    """
    tasks = sorted(transport.fetch_tasks(task_ref), key=lambda item: item.task["task_id"])
    summaries: list[dict[str, Any]] = []
    by_id = {}
    for item in tasks:
        try:
            plan = plan_task(item.task, task_sha256=item.sha256, policy=policy)
        except PlanningError:
            summary = {
                "task_id": item.task["task_id"],
                "title": item.task["title"],
                "task_sha256": item.sha256,
                "task_commit": item.commit,
                "status": "blocked",
                "reason": "task is not permitted by local policy",
            }
        else:
            summary = {
                "task_id": item.task["task_id"],
                "title": item.task["title"],
                "task_sha256": item.sha256,
                "task_commit": item.commit,
                "status": "ready-to-claim",
                "base_ref": plan.base_ref,
                "approved_checks": list(plan.approved_checks),
            }
        summaries.append(summary)
        by_id[item.task["task_id"]] = (item, summary)

    result: dict[str, Any] = {
        "status": "scanned" if tasks else "no-pending-tasks",
        "task_ref": task_ref,
        "task_count": len(tasks),
        "ready_count": sum(item["status"] == "ready-to-claim" for item in summaries),
        "blocked_count": sum(item["status"] == "blocked" for item in summaries),
        "tasks": summaries,
        "selected_task_id": None,
        "claim": "not-attempted",
        "execution": "not-performed",
        "goose": "not-invoked",
        "polling": "one-shot-complete",
        "scheduler": "disabled",
        "publication": "not-authorized",
    }
    if prepare_task_id is None:
        return result

    selected = by_id.get(prepare_task_id)
    if selected is None:
        raise PollingError("selected task is not present exactly once in the pending inbox")
    item, summary = selected
    result["selected_task_id"] = prepare_task_id
    if summary["status"] != "ready-to-claim":
        result["status"] = "selected-task-blocked"
        return result

    pipeline = run_task_once(
        transport,
        policy=policy,
        task_id=prepare_task_id,
        task_ref=task_ref,
        expected_task_sha256=item.sha256,
        expected_task_commit=item.commit,
    )
    result["status"] = "processed"
    result["pipeline"] = pipeline
    result["claim"] = "created" if pipeline.get("prepared") is not None else "not-created"
    result["publication"] = pipeline.get("publication", "not-authorized")
    return result
