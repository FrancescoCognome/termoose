"""One-shot TAB intake, local-policy planning and explicit claim lifecycle.

This layer never executes checks or starts Goose. Claiming is an explicit
caller action and is bound to the exact task digest that was planned.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace
import os
import re
from pathlib import Path
import stat
from typing import Any

from .core import StateStore
from .git_adapter import GitAdapterError, GitTransport, RemoteTask
from .orchestrator import PlanningError, plan_digest, plan_task
from .policy import LocalPolicy
from .report import CheckResult, ReportError, report_from_blocked_task, report_from_plan, write_report
from .workspace import WorkspaceError, WorkspaceReceipt, create_workspace


class OrchestrationError(RuntimeError):
    """One-shot TAB orchestration could not safely continue."""


@dataclass(frozen=True, slots=True)
class ClaimReceipt:
    task_id: str
    task_sha256: str
    policy_id: str
    plan_sha256: str
    task_commit: str
    claim_commit: str
    state_path: str
    execution: str = "not-performed"
    goose: str = "not-invoked"
    polling: str = "not-started"
    publication: str = "not-authorized"
    base_ref: str = "main"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def plan_pending_tasks(transport: GitTransport, *, policy: LocalPolicy,
                       task_ref: str = "main", task_id: str | None = None,
                       persist_reports: bool = False) -> list[dict[str, Any]]:
    """Fetch once and classify inbox tasks; optionally persist private local audit reports."""
    if type(persist_reports) is not bool:
        raise OrchestrationError("persist_reports must be a boolean")
    tasks = transport.fetch_tasks(task_ref)
    if task_id is not None:
        tasks = [item for item in tasks if item.task["task_id"] == task_id]
        if not tasks:
            raise OrchestrationError("requested task is not present exactly once in pending inbox")
    results = []
    for item in tasks:
        try:
            plan = plan_task(item.task, task_sha256=item.sha256, policy=policy)
        except PlanningError:
            result = {
                "task_id": item.task["task_id"],
                "task_sha256": item.sha256,
                "status": "blocked",
                "reason": "task is not permitted by local policy",
                "execution": "not-performed",
                "goose": "not-invoked",
            }
            if persist_reports:
                try:
                    report = report_from_blocked_task(
                        item.task, task_sha256=item.sha256, task_commit=item.commit, policy=policy
                    )
                    result["report_path"] = str(write_report(transport.repo, report))
                except ReportError as exc:
                    raise OrchestrationError("could not persist blocked-task audit report") from exc
            results.append(result)
            continue
        result = {
            "task_id": item.task["task_id"],
            "task_sha256": item.sha256,
            "task_commit": item.commit,
            "plan_sha256": plan_digest(plan),
            "base_ref": plan.base_ref,
            "approved_checks": list(plan.approved_checks),
            "status": "ready-to-claim",
            "execution": "not-performed",
            "goose": "not-invoked",
        }
        if persist_reports:
            try:
                report = report_from_plan(plan, task_commit=item.commit)
                result["report_path"] = str(write_report(transport.repo, report))
            except ReportError as exc:
                raise OrchestrationError("could not persist planned-task audit report") from exc
        results.append(result)
    return results


def _private_state_dir(transport: GitTransport) -> Path:
    git_dir = transport.repo / ".git"
    if git_dir.is_symlink() or not git_dir.is_dir():
        raise OrchestrationError("TAB requires a dedicated checkout with a real .git directory")
    git_info = git_dir.lstat()
    if not hasattr(os, "getuid") or git_info.st_uid != os.getuid():
        raise OrchestrationError("Git metadata directory must be owned by the current user")
    if git_info.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
        raise OrchestrationError("Git metadata directory must not be group/world writable")
    state_dir = git_dir / "tab-state"
    try:
        state_dir.mkdir(mode=0o700, exist_ok=True)
        info = state_dir.lstat()
    except OSError as exc:
        raise OrchestrationError("TAB local state directory is unavailable") from exc
    if not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode):
        raise OrchestrationError("TAB local state path must be a real directory")
    if not hasattr(os, "getuid") or info.st_uid != os.getuid():
        raise OrchestrationError("TAB local state directory must be owned by the current user")
    if info.st_mode & 0o077:
        raise OrchestrationError("TAB local state directory must have private permissions (0700)")
    return state_dir


def claim_task(transport: GitTransport, *, policy: LocalPolicy, task_id: str,
               task_ref: str = "main", expected_task_sha256: str | None = None,
               expected_plan_sha256: str | None = None) -> ClaimReceipt:
    """Plan, then explicitly claim one task; never executes or publishes it."""
    for digest in (expected_task_sha256, expected_plan_sha256):
        if digest is not None and (not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)):
            raise OrchestrationError("expected task/plan digest must be a full lowercase SHA-256")
    tasks = [item for item in transport.fetch_tasks(task_ref) if item.task["task_id"] == task_id]
    if len(tasks) != 1:
        raise OrchestrationError("task is not present exactly once in pending inbox")
    item: RemoteTask = tasks[0]
    if expected_task_sha256 is not None and item.sha256 != expected_task_sha256:
        raise OrchestrationError("task changed after preparation planning; no claim was attempted")
    try:
        plan = plan_task(item.task, task_sha256=item.sha256, policy=policy)
    except PlanningError as exc:
        raise OrchestrationError("task is blocked by local policy; no claim was attempted") from exc

    digest = plan_digest(plan)
    if expected_plan_sha256 is not None and digest != expected_plan_sha256:
        raise OrchestrationError("plan changed after preparation planning; no claim was attempted")
    state_dir = _private_state_dir(transport)
    state_path = state_dir / f"{task_id}.json"
    if state_path.exists() or state_path.is_symlink():
        raise OrchestrationError("local task state already exists; manual recovery required")

    try:
        claim_commit = transport.claim(
            task_id, task_ref, state_dir,
            expected_task_sha256=item.sha256,
        )
    except GitAdapterError as exc:
        raise OrchestrationError("remote claim failed or is uncertain; inspect it before retrying") from exc

    receipt = ClaimReceipt(
        task_id=task_id,
        task_sha256=item.sha256,
        policy_id=policy.policy_id,
        plan_sha256=digest,
        task_commit=item.commit,
        claim_commit=claim_commit,
        state_path=str(state_path),
        base_ref=plan.base_ref,
    )
    try:
        StateStore(state_path).write({
            **receipt.to_dict(),
            "status": "claimed",
        })
    except OSError as exc:
        raise OrchestrationError(
            "remote claim exists but local state persistence failed; manual recovery required"
        ) from exc
    return receipt


@dataclass(frozen=True, slots=True)
class PreparedTaskReceipt:
    claim: ClaimReceipt
    base_commit: str
    workspace: WorkspaceReceipt
    report_path: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "claim": self.claim.to_dict(),
            "base_commit": self.base_commit,
            "workspace": asdict(self.workspace),
            "report_path": self.report_path,
            "execution": "not-performed",
            "goose": "not-invoked",
            "polling": "not-started",
            "publication": "not-authorized",
        }


def prepare_task(transport: GitTransport, *, policy: LocalPolicy, task_id: str,
                 task_ref: str = "main") -> PreparedTaskReceipt:
    """Preflight base, then explicitly claim and prepare a private snapshot; never executes it."""
    try:
        planned_tasks = [
            item for item in transport.fetch_tasks(task_ref)
            if item.task["task_id"] == task_id
        ]
        if len(planned_tasks) != 1:
            raise OrchestrationError("task is not present exactly once in pending inbox")
        planned_item = planned_tasks[0]
        planned_plan = plan_task(
            planned_item.task, task_sha256=planned_item.sha256, policy=policy
        )
        planned_digest = plan_digest(planned_plan)
        # Resolve the approved base before claiming, so a missing base cannot orphan a claim.
        base_commit = transport.fetch_commit(planned_plan.base_ref)
    except (GitAdapterError, PlanningError, WorkspaceError, OSError) as exc:
        raise OrchestrationError("preparation preflight failed; no claim was attempted") from exc

    claim = claim_task(
        transport, policy=policy, task_id=task_id, task_ref=task_ref,
        expected_task_sha256=planned_item.sha256,
        expected_plan_sha256=planned_digest,
    )
    try:
        tasks = [item for item in transport.fetch_tasks(task_ref) if item.task["task_id"] == task_id]
        if len(tasks) != 1 or tasks[0].sha256 != claim.task_sha256:
            raise OrchestrationError("task changed after claim; manual recovery required")
        item = tasks[0]
        plan = plan_task(item.task, task_sha256=item.sha256, policy=policy)
        if plan_digest(plan) != claim.plan_sha256 or plan.base_ref != planned_plan.base_ref:
            raise OrchestrationError("local plan changed after claim; manual recovery required")
        workspace = create_workspace(
            transport.repo, task_id=task_id,
            source_commit=base_commit, expected_base=base_commit,
        )
        state_store = StateStore(claim.state_path)
        state = state_store.read()
        if not isinstance(state, dict) or state.get("task_sha256") != claim.task_sha256:
            raise OrchestrationError("claimed local state is missing or inconsistent")
        state.update({
            "base_ref": plan.base_ref,
            "base_commit": base_commit,
            "workspace_path": workspace.path,
            "workspace_manifest_path": workspace.manifest_path,
            "workspace_manifest_sha256": workspace.manifest_sha256,
            "workspace_file_count": workspace.file_count,
            "workspace_total_bytes": workspace.total_bytes,
            "workspace_prepared": True,
        })
        state_store.write(state)
        checks = tuple(
            CheckResult(check_id, "not-run", "Not run; Goose execution remains disabled")
            for check_id in plan.approved_checks
        )
        report = replace(
            report_from_plan(
                plan, task_commit=item.commit, status="claimed", checks=checks,
                base_commit=base_commit,
            ),
            phase="claimed",
        )
        report_path = write_report(transport.repo, report)
        return PreparedTaskReceipt(claim, base_commit, workspace, str(report_path))
    except (GitAdapterError, PlanningError, WorkspaceError, ReportError, OSError) as exc:
        raise OrchestrationError(
            "task is claimed but workspace preparation failed; inspect local/remote state manually"
        ) from exc
