"""One-shot TAB intake, local-policy planning and explicit claim lifecycle.

This layer never executes checks or starts Goose. Claiming is an explicit
caller action and is bound to the exact task digest that was planned.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from datetime import datetime, timezone
import os
import re
from pathlib import Path
import stat
from typing import Any

from .core import StateStore
from .git_adapter import (ClaimNotCreatedError, ClaimResultUncertainError,
                         GitAdapterError, GitTransport, RemoteTask)
from .orchestrator import PlanningError, plan_digest, plan_task
from .policy import LocalPolicy
from .report import CheckResult, ReportError, report_from_blocked_task, report_from_plan, write_report
from .static_checks import StaticCheckError, StaticCheckReceipt, run_static_checks
from .workspace import (WorkspaceError, WorkspaceReceipt, create_workspace,
                        discard_preclaim_workspace, inspect_workspace_changes)


class OrchestrationError(RuntimeError):
    """One-shot TAB orchestration could not safely continue."""


class ClaimOutcomeUncertainError(OrchestrationError):
    """Remote claim may exist; preserve artifacts for supervised recovery."""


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
            raise OrchestrationError(
                f"requested task is not present in inbox ref {task_ref!r}; "
                "verify the --task-ref value (the default is 'main')"
            )
        if len(tasks) > 1:
            raise OrchestrationError(
                f"requested task appears more than once in inbox ref {task_ref!r}"
            )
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
               expected_task_commit: str | None = None,
               expected_plan_sha256: str | None = None) -> ClaimReceipt:
    """Plan, then explicitly claim one task; never executes or publishes it."""
    for digest in (expected_task_sha256, expected_plan_sha256):
        if digest is not None and (not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)):
            raise OrchestrationError("expected task/plan digest must be a full lowercase SHA-256")
    if expected_task_commit is not None and (
        not isinstance(expected_task_commit, str)
        or not re.fullmatch(r"[0-9a-f]{40,64}", expected_task_commit)
    ):
        raise OrchestrationError("expected task commit must be a full Git commit SHA")
    tasks = [item for item in transport.fetch_tasks(task_ref) if item.task["task_id"] == task_id]
    if len(tasks) != 1:
        raise OrchestrationError("task is not present exactly once in pending inbox")
    item: RemoteTask = tasks[0]
    if expected_task_sha256 is not None and item.sha256 != expected_task_sha256:
        raise OrchestrationError("task changed after preparation planning; no claim was attempted")
    if expected_task_commit is not None and item.commit != expected_task_commit:
        raise OrchestrationError("task inbox commit changed after preparation planning; no claim was attempted")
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
            expected_task_commit=item.commit,
        )
    except ClaimResultUncertainError as exc:
        raise ClaimOutcomeUncertainError(
            "remote claim may exist; preserve workspace and inspect remote manually"
        ) from exc
    except ClaimNotCreatedError as exc:
        raise OrchestrationError(
            "remote claim was not created; pre-claim workspace may be cleaned up"
        ) from exc
    except GitAdapterError as exc:
        # Unknown adapter failures remain conservative: do not discard the
        # only local recovery snapshot unless non-mutation is proven.
        raise ClaimOutcomeUncertainError(
            "remote claim outcome is unknown; preserve workspace and inspect remote manually"
        ) from exc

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
        raise ClaimOutcomeUncertainError(
            "remote claim exists but local state persistence failed; preserve workspace for manual recovery"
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
                 task_ref: str = "main", expected_task_sha256: str | None = None,
                 expected_task_commit: str | None = None) -> PreparedTaskReceipt:
    """Preflight base, then explicitly claim and prepare a private snapshot; never executes it."""
    if expected_task_sha256 is not None and (
        not isinstance(expected_task_sha256, str)
        or not re.fullmatch(r"[0-9a-f]{64}", expected_task_sha256)
    ):
        raise OrchestrationError("expected task digest must be a full lowercase SHA-256")
    if expected_task_commit is not None and (
        not isinstance(expected_task_commit, str)
        or not re.fullmatch(r"[0-9a-f]{40,64}", expected_task_commit)
    ):
        raise OrchestrationError("expected task commit must be a full Git commit SHA")
    try:
        planned_tasks = [
            item for item in transport.fetch_tasks(task_ref)
            if item.task["task_id"] == task_id
        ]
        if len(planned_tasks) != 1:
            raise OrchestrationError("task is not present exactly once in pending inbox")
        planned_item = planned_tasks[0]
        if expected_task_sha256 is not None and planned_item.sha256 != expected_task_sha256:
            raise OrchestrationError("task changed after intake; no claim was attempted")
        if expected_task_commit is not None and planned_item.commit != expected_task_commit:
            raise OrchestrationError("task inbox commit changed after intake; no claim was attempted")
        planned_plan = plan_task(
            planned_item.task, task_sha256=planned_item.sha256, policy=policy
        )
        planned_digest = plan_digest(planned_plan)
        # Resolve and fully materialize the approved base before the remote claim.
        # Tree/path/size failures are deterministic local failures and must not
        # leave a permanent remote claim that requires manual recovery.
        base_commit = transport.fetch_commit(planned_plan.base_ref)
        workspace = create_workspace(
            transport.repo, task_id=task_id,
            source_commit=base_commit, expected_base=base_commit,
        )
    except (GitAdapterError, PlanningError, WorkspaceError, OSError) as exc:
        raise OrchestrationError("preparation preflight failed; no claim was attempted") from exc

    try:
        claim = claim_task(
            transport, policy=policy, task_id=task_id, task_ref=task_ref,
            expected_task_sha256=planned_item.sha256,
            expected_task_commit=planned_item.commit,
            expected_plan_sha256=planned_digest,
        )
    except ClaimOutcomeUncertainError:
        # A claim may have reached the remote. Keep the snapshot for supervised
        # recovery; deleting it could destroy the only local recovery artifact.
        raise
    except OrchestrationError:
        # All other claim_task failures occur before the remote mutation.
        try:
            discard_preclaim_workspace(transport.repo, workspace)
        except WorkspaceError as cleanup_exc:
            raise OrchestrationError(
                "claim was not created, but pre-claim workspace cleanup failed; inspect local artifacts"
            ) from cleanup_exc
        raise
    try:
        tasks = [item for item in transport.fetch_tasks(task_ref) if item.task["task_id"] == task_id]
        if (len(tasks) != 1 or tasks[0].sha256 != claim.task_sha256
                or tasks[0].commit != claim.task_commit):
            raise OrchestrationError("task or inbox commit changed after claim; manual recovery required")
        item = tasks[0]
        plan = plan_task(item.task, task_sha256=item.sha256, policy=policy)
        if plan_digest(plan) != claim.plan_sha256 or plan.base_ref != planned_plan.base_ref:
            raise OrchestrationError("local plan changed after claim; manual recovery required")
        state_store = StateStore(claim.state_path)
        state = state_store.read()
        if not isinstance(state, dict) or state.get("task_sha256") != claim.task_sha256:
            raise OrchestrationError("claimed local state is missing or inconsistent")
        state.update({
            "base_ref": plan.base_ref,
            "task_ref": task_ref,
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



def load_prepared_task(transport: GitTransport, *, policy: LocalPolicy, task_id: str,
                       task_ref: str = "main") -> PreparedTaskReceipt | None:
    """Load an existing clean claim/workspace for Goose without claiming it again.

    Returns None only when no local state file exists. Any malformed, stale,
    modified, or uncertain state fails closed and requires manual recovery.
    """
    if not isinstance(task_id, str) or not re.fullmatch(r"TAB-[0-9]{8}-[0-9]{3}", task_id):
        raise OrchestrationError("invalid task ID")
    state_dir = _private_state_dir(transport)
    state_path = state_dir / f"{task_id}.json"
    try:
        info = state_path.lstat()
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise OrchestrationError("prepared task state is unavailable") from exc
    if (not stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode)
            or info.st_uid != os.getuid() or info.st_nlink != 1 or info.st_mode & 0o077):
        raise OrchestrationError("prepared task state must be a private regular file")
    try:
        state = StateStore(state_path).read()
    except (OSError, ValueError) as exc:
        raise OrchestrationError("prepared task state is corrupt or unreadable") from exc
    if (not isinstance(state, dict) or state.get("status") != "claimed"
            or state.get("task_id") != task_id or state.get("policy_id") != policy.policy_id):
        raise OrchestrationError("existing task state is not an unused claim under the current policy")
    if state.get("goose_execution_status") is not None:
        raise OrchestrationError("Goose execution was already attempted; manual recovery required")

    recorded_task_ref = state.get("task_ref")
    if recorded_task_ref is not None and recorded_task_ref != task_ref:
        raise OrchestrationError(
            f"prepared task belongs to inbox ref {recorded_task_ref!r}, "
            f"not {task_ref!r}; rerun with --task-ref {recorded_task_ref}"
        )
    tasks = [item for item in transport.fetch_tasks(task_ref)
             if item.task.get("task_id") == task_id]
    if not tasks:
        raise OrchestrationError(
            f"task is not present in inbox ref {task_ref!r}; "
            "verify --task-ref (default: 'main') and use the ref recorded during prepare"
        )
    if len(tasks) > 1:
        raise OrchestrationError(
            f"task appears more than once in inbox ref {task_ref!r}; manual recovery required"
        )
    item = tasks[0]
    if item.sha256 != state.get("task_sha256"):
        raise OrchestrationError("inbox task content digest changed; manual recovery required")
    if item.commit != state.get("task_commit"):
        raise OrchestrationError("inbox task commit changed; manual recovery required")
    try:
        plan = plan_task(item.task, task_sha256=item.sha256, policy=policy)
    except PlanningError as exc:
        raise OrchestrationError("task is no longer permitted by the current local policy") from exc
    if (plan_digest(plan) != state.get("plan_sha256")
            or plan.base_ref != state.get("base_ref")):
        raise OrchestrationError("prepared plan no longer matches task/policy; manual recovery required")

    base_commit = state.get("base_commit")
    workspace_path = state.get("workspace_path")
    manifest_path = state.get("workspace_manifest_path")
    manifest_sha256 = state.get("workspace_manifest_sha256")
    file_count = state.get("workspace_file_count")
    total_bytes = state.get("workspace_total_bytes")
    claim_commit = state.get("claim_commit")
    if (not isinstance(base_commit, str) or not re.fullmatch(r"[0-9a-f]{40,64}", base_commit)
            or not isinstance(workspace_path, str) or not isinstance(manifest_path, str)
            or not isinstance(manifest_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", manifest_sha256)
            or type(file_count) is not int or file_count < 1
            or type(total_bytes) is not int or total_bytes < 0
            or not isinstance(claim_commit, str) or not re.fullmatch(r"[0-9a-f]{40,64}", claim_commit)
            or state.get("workspace_prepared") is not True):
        raise OrchestrationError("prepared workspace receipt is incomplete")
    workspace = WorkspaceReceipt(
        task_id=task_id, source_commit=base_commit, expected_base=base_commit,
        path=workspace_path, file_count=file_count, total_bytes=total_bytes,
        manifest_path=manifest_path, manifest_sha256=manifest_sha256,
    )
    try:
        diff = inspect_workspace_changes(
            workspace.path, workspace.manifest_path,
            expected_manifest_sha256=workspace.manifest_sha256,
            expected_task_id=task_id, expected_source_commit=base_commit,
            expected_base=base_commit,
        )
    except WorkspaceError as exc:
        raise OrchestrationError("prepared workspace integrity verification failed") from exc
    if diff.changed_paths:
        raise OrchestrationError("prepared workspace is not clean before Goose execution; manual recovery required")

    claim = ClaimReceipt(
        task_id=task_id, task_sha256=item.sha256, policy_id=policy.policy_id,
        plan_sha256=plan_digest(plan), task_commit=item.commit,
        claim_commit=claim_commit, state_path=str(state_path), base_ref=plan.base_ref,
    )
    return PreparedTaskReceipt(
        claim=claim, base_commit=base_commit, workspace=workspace,
        report_path="",
    )


def check_prepared_task(transport: GitTransport, *, policy: LocalPolicy, task_id: str,
                        task_ref: str = "main") -> StaticCheckReceipt:
    """Run only the trusted static registry against an existing claimed workspace."""
    if not isinstance(task_id, str) or not re.fullmatch(r"TAB-[0-9]{8}-[0-9]{3}", task_id):
        raise OrchestrationError("invalid task ID")
    state_dir = _private_state_dir(transport)
    state_path = state_dir / f"{task_id}.json"
    try:
        info = state_path.lstat()
    except OSError as exc:
        raise OrchestrationError("prepared task state is unavailable") from exc
    if (not stat.S_ISREG(info.st_mode) or stat.S_ISLNK(info.st_mode)
            or info.st_uid != os.getuid() or info.st_mode & 0o077):
        raise OrchestrationError("prepared task state must be a private regular file")
    try:
        state = StateStore(state_path).read()
    except (OSError, ValueError) as exc:
        raise OrchestrationError("prepared task state is corrupt or unreadable") from exc
    if not isinstance(state, dict) or state.get("status") not in {
        "claimed", "checks-passed", "checks-failed", "checks-blocked"
    }:
        raise OrchestrationError("task is not in a checkable claimed state")
    if state.get("policy_id") != policy.policy_id or state.get("task_id") != task_id:
        raise OrchestrationError("prepared task state does not match the current local policy/task")
    recorded_task_ref = state.get("task_ref")
    if recorded_task_ref is not None and recorded_task_ref != task_ref:
        raise OrchestrationError(
            f"prepared task belongs to inbox ref {recorded_task_ref!r}, "
            f"not {task_ref!r}; rerun with --task-ref {recorded_task_ref}"
        )
    tasks = [item for item in transport.fetch_tasks(task_ref) if item.task["task_id"] == task_id]
    if not tasks:
        raise OrchestrationError(
            f"task is not present in inbox ref {task_ref!r}; "
            "verify --task-ref (default: 'main') and use the ref recorded during prepare"
        )
    if len(tasks) > 1:
        raise OrchestrationError(
            f"task appears more than once in inbox ref {task_ref!r}; manual recovery required"
        )
    item = tasks[0]
    if item.sha256 != state.get("task_sha256"):
        raise OrchestrationError("inbox task content digest changed; manual recovery required")
    if item.commit != state.get("task_commit"):
        raise OrchestrationError("inbox task commit changed; manual recovery required")
    try:
        plan = plan_task(item.task, task_sha256=item.sha256, policy=policy)
    except PlanningError as exc:
        raise OrchestrationError("task is no longer permitted by the current local policy") from exc
    if plan_digest(plan) != state.get("plan_sha256") or plan.base_ref != state.get("base_ref"):
        raise OrchestrationError("prepared plan no longer matches task/policy; manual recovery required")
    base_commit = state.get("base_commit")
    workspace_path = state.get("workspace_path")
    manifest_path = state.get("workspace_manifest_path")
    manifest_sha256 = state.get("workspace_manifest_sha256")
    file_count = state.get("workspace_file_count")
    total_bytes = state.get("workspace_total_bytes")
    if (not isinstance(base_commit, str) or not re.fullmatch(r"[0-9a-f]{40,64}", base_commit)
            or not isinstance(workspace_path, str) or not isinstance(manifest_path, str)
            or not isinstance(manifest_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", manifest_sha256)
            or type(file_count) is not int or type(total_bytes) is not int
            or state.get("workspace_prepared") is not True):
        raise OrchestrationError("prepared workspace receipt is incomplete")
    workspace = WorkspaceReceipt(
        task_id=task_id,
        source_commit=base_commit,
        expected_base=base_commit,
        path=workspace_path,
        file_count=file_count,
        total_bytes=total_bytes,
        manifest_path=manifest_path,
        manifest_sha256=manifest_sha256,
    )
    try:
        result = run_static_checks(
            transport.repo, workspace, plan=plan, policy=policy,
            task=item.task, task_commit=item.commit, persist_report=True,
        )
        state.update({
            "status": {
                "passed": "checks-passed",
                "failed": "checks-failed",
                "blocked": "checks-blocked",
            }[result.report.status],
            "checks_report_path": result.report_path,
            "secret_findings_count": len(result.secret_findings),
            "checks_completed_at": datetime.now(timezone.utc).isoformat(),
        })
        StateStore(state_path).write(state)
        return result
    except (StaticCheckError, ReportError, OSError) as exc:
        raise OrchestrationError("static checks or local audit-state persistence failed") from exc
