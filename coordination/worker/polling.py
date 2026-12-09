"""Supervised one-shot inbox polling; no scheduler or task-code execution."""
from __future__ import annotations

import time
from typing import Any

from .git_adapter import GitAdapterError, GitTransport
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
                "task_sha256": item.sha256,
                "task_commit": item.commit,
                "status": "blocked",
                "reason": "task is not permitted by local policy",
            }
        else:
            summary = {
                "task_id": item.task["task_id"],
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


def _control_stop_reason(exc: GitAdapterError) -> str:
    message = str(exc).lower()
    if "stop file" in message:
        return "stop-file"
    if "budget" in message:
        return "budget-exhausted"
    return "control-error"


def _wait_for_next_cycle(control: Any, interval_seconds: int) -> str | None:
    """Wait in short slices so an external stop or budget expiry is noticed promptly."""
    deadline = time.monotonic() + interval_seconds
    while True:
        try:
            remaining_budget = control.check()
        except GitAdapterError as exc:
            return _control_stop_reason(exc)
        remaining_wait = deadline - time.monotonic()
        if remaining_wait <= 0:
            return None
        try:
            time.sleep(min(1.0, remaining_wait, remaining_budget))
        except KeyboardInterrupt:
            return "keyboard-interrupt"


def poll_tasks_bounded(
    transport: GitTransport,
    *,
    policy: LocalPolicy,
    task_ref: str = "main",
    enabled: bool,
    max_cycles: int,
    interval_seconds: int,
) -> dict[str, Any]:
    """Run a bounded foreground inbox scan; never claims or prepares tasks."""
    if type(enabled) is not bool or not enabled:
        raise PollingError("bounded scheduler requires the explicit enable flag")
    if type(max_cycles) is not int or not 1 <= max_cycles <= 10:
        raise PollingError("max_cycles must be an integer in 1..10")
    if type(interval_seconds) is not int or not 1 <= interval_seconds <= 300:
        raise PollingError("interval_seconds must be an integer in 1..300")

    control = getattr(transport, "control", None)
    if (control is None or getattr(control, "stop_file", None) is None
            or not callable(getattr(control, "check", None))):
        raise PollingError("bounded scheduler requires a budgeted Git control and an external stop file")
    max_tasks = getattr(control, "max_tasks", None)
    if type(max_tasks) is not int or not 1 <= max_tasks <= 100:
        raise PollingError("bounded scheduler max_tasks must be an integer in 1..100")

    cycles: list[dict[str, Any]] = []
    stop_reason = "max-cycles"
    for cycle_number in range(1, max_cycles + 1):
        try:
            control.check()
        except GitAdapterError as exc:
            stop_reason = _control_stop_reason(exc)
            break

        scanned = poll_tasks_once(transport, policy=policy, task_ref=task_ref)
        cycles.append({
            "cycle": cycle_number,
            "status": scanned.get("status"),
            "task_count": scanned.get("task_count", 0),
            "ready_count": scanned.get("ready_count", 0),
            "blocked_count": scanned.get("blocked_count", 0),
        })
        if cycle_number == max_cycles:
            break

        try:
            remaining = control.check()
        except GitAdapterError as exc:
            stop_reason = _control_stop_reason(exc)
            break
        if remaining <= interval_seconds:
            stop_reason = "budget-insufficient-for-next-cycle"
            break
        wait_stop_reason = _wait_for_next_cycle(control, interval_seconds)
        if wait_stop_reason is not None:
            stop_reason = wait_stop_reason
            break

    return {
        "status": "bounded-complete" if stop_reason == "max-cycles" else "stopped",
        "task_ref": task_ref,
        "cycle_count": len(cycles),
        "cycles": cycles,
        "stop_reason": stop_reason,
        "claim": "not-attempted",
        "execution": "not-performed",
        "goose": "not-invoked",
        "polling": "bounded-foreground",
        "scheduler": "bounded-opt-in",
        "publication": "not-authorized",
    }
