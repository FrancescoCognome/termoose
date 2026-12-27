"""Supervised one-shot TAB pipeline through non-mutating publication preflight.

The pipeline coordinates trusted local stages only. It never runs task code,
starts Goose, polls continuously, pushes a task branch, or opens a pull request.
"""
from __future__ import annotations

from dataclasses import asdict
import re
from typing import Any

from .git_adapter import GitTransport
from .lifecycle import (
    OrchestrationError,
    check_prepared_task,
    plan_pending_tasks,
    prepare_task,
)
from .orchestrator import PlanningError, plan_task
from .publication import PublicationGateError, build_publication_plan
from .policy import LocalPolicy


class PipelineError(RuntimeError):
    """The one-shot pipeline could not preserve its task/report provenance."""


def run_task_once(
    transport: GitTransport,
    *,
    policy: LocalPolicy,
    task_id: str,
    task_ref: str = "main",
    expected_task_sha256: str | None = None,
    expected_task_commit: str | None = None,
) -> dict[str, Any]:
    """Run intake, local-policy planning, claim, checks and publication preflight.

    Every stage is one-shot. The exact inbox commit and digest discovered during
    intake are passed into preparation, then checked again before the candidate
    publication plan is built. No task-controlled command is executed.
    """
    if expected_task_sha256 is not None and not re.fullmatch(r"[0-9a-f]{64}", expected_task_sha256):
        raise PipelineError("expected poll task digest must be a full lowercase SHA-256")
    if expected_task_commit is not None and not re.fullmatch(r"[0-9a-f]{40,64}", expected_task_commit):
        raise PipelineError("expected poll task commit must be a full Git commit SHA")

    planned = plan_pending_tasks(
        transport,
        policy=policy,
        task_ref=task_ref,
        task_id=task_id,
        persist_reports=True,
    )
    if len(planned) != 1:
        raise PipelineError("requested task was not returned exactly once by intake")
    intake = planned[0]
    if expected_task_sha256 is not None and intake.get("task_sha256") != expected_task_sha256:
        raise PipelineError("task digest changed after one-shot poll; no claim was attempted")
    if expected_task_commit is not None and intake.get("task_commit") != expected_task_commit:
        raise PipelineError("task inbox commit changed after one-shot poll; no claim was attempted")
    if intake.get("status") == "blocked":
        return {
            "task_id": task_id,
            "status": "blocked",
            "intake": intake,
            "prepared": None,
            "checks": None,
            "publication_plan": None,
            "execution": "not-performed",
            "goose": "not-invoked",
            "polling": "not-started",
            "publication": "not-authorized",
        }
    if intake.get("status") != "ready-to-claim":
        raise PipelineError("intake returned an unknown task state")

    task_sha256 = intake.get("task_sha256")
    task_commit = intake.get("task_commit")
    if not isinstance(task_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", task_sha256):
        raise PipelineError("intake did not return a full task digest")
    if not isinstance(task_commit, str) or not re.fullmatch(r"[0-9a-f]{40,64}", task_commit):
        raise PipelineError("intake did not return a full inbox commit")

    prepared = prepare_task(
        transport,
        policy=policy,
        task_id=task_id,
        task_ref=task_ref,
        expected_task_sha256=task_sha256,
        expected_task_commit=task_commit,
    )
    if (
        prepared.claim.task_sha256 != task_sha256
        or prepared.claim.task_commit != task_commit
    ):
        raise PipelineError(
            "prepared claim does not match the intake evidence; preserve artifacts for manual recovery"
        )

    checked = check_prepared_task(
        transport,
        policy=policy,
        task_id=task_id,
        task_ref=task_ref,
    )
    checks_payload = {
        "report": checked.report.to_dict(),
        "report_path": checked.report_path,
        "diff": asdict(checked.diff) if checked.diff is not None else None,
        "secret_findings": [asdict(item) for item in checked.secret_findings],
    }
    result: dict[str, Any] = {
        "task_id": task_id,
        "status": f"checks-{checked.report.status}",
        "intake": intake,
        "prepared": prepared.to_dict(),
        "checks": checks_payload,
        "publication_plan": None,
        "execution": "not-performed",
        "goose": "not-invoked",
        "polling": "not-started",
        "publication": "not-authorized",
    }
    if checked.report.status != "passed":
        return result

    # Bind the candidate to the exact inbox commit and digest used by the
    # successful static-check report; a re-commit requires a fresh check.
    matches = [
        item for item in transport.fetch_tasks(task_ref)
        if item.task["task_id"] == task_id
    ]
    if (
        len(matches) != 1
        or matches[0].commit != checked.report.task_commit
        or matches[0].sha256 != checked.report.task_sha256
        or matches[0].commit != prepared.claim.task_commit
        or matches[0].sha256 != prepared.claim.task_sha256
    ):
        raise PipelineError(
            "inbox task or commit changed after checks; publication preflight is blocked"
        )
    if checked.report.base_commit is None:
        raise PipelineError("successful check report has no recorded base commit")

    try:
        approved_plan = plan_task(
            matches[0].task,
            task_sha256=matches[0].sha256,
            policy=policy,
        )
        publication_plan = build_publication_plan(
            task=matches[0].task,
            plan=approved_plan,
            policy=policy,
            checks=checked,
            expected_base_commit=checked.report.base_commit,
        )
    except (PlanningError, PublicationGateError) as exc:
        raise PipelineError("publication preflight failed closed") from exc

    result["status"] = "preflight-passed"
    result["publication_plan"] = publication_plan.to_dict()
    return result
