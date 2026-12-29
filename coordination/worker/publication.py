"""Non-mutating publication readiness gate for checked TAB workspaces.

This module produces a reviewable publication candidate only. It never creates
Git commits, pushes refs, opens pull requests, starts a runner or invokes Goose.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
import re
from typing import Any

from .orchestrator import ExecutionPlan, PlanningError, plan_digest, validate_changed_paths
from .policy import LocalPolicy
from .static_checks import StaticCheckReceipt


class PublicationGateError(ValueError):
    """A workspace does not satisfy the non-mutating publication preflight."""


@dataclass(frozen=True, slots=True)
class PublicationPlan:
    task_id: str
    policy_id: str
    plan_sha256: str
    base_commit: str
    candidate_branch: str
    changed_paths: tuple[str, ...]
    diff_sha256: str
    check_report_id: str
    check_report_sha256: str
    status: str = "preflight-passed"
    commit_created: bool = False
    push_performed: bool = False
    pull_request_created: bool = False
    publication: str = "not-authorized"
    execution: str = "not-performed"
    goose: str = "not-invoked"
    base_ref: str = "main"

    def to_dict(self) -> dict[str, Any]:
        value = asdict(self)
        value["changed_paths"] = list(self.changed_paths)
        return value


def build_publication_plan(
    *,
    task: dict[str, Any],
    plan: ExecutionPlan,
    policy: LocalPolicy,
    checks: StaticCheckReceipt,
    expected_base_commit: str,
) -> PublicationPlan:
    """Validate all current local evidence and return a non-authorizing candidate."""
    if not isinstance(task, dict) or task.get("task_id") != plan.task_id:
        raise PublicationGateError("task identity does not match the approved plan")
    if plan.policy_id != policy.policy_id or plan_digest(plan) != checks.report.plan_sha256:
        raise PublicationGateError("policy or plan digest does not match the check receipt")
    if checks.report.task_id != plan.task_id or checks.report.task_sha256 != plan.task_sha256:
        raise PublicationGateError("check report is bound to a different task")
    if checks.report.policy_id != policy.policy_id:
        raise PublicationGateError("check report is bound to a different local policy")
    if checks.report.phase != "checks" or checks.report.status != "passed":
        raise PublicationGateError("only a fully passed static-check report is eligible")
    if checks.report.execution != "not-performed" or checks.report.goose != "not-invoked":
        raise PublicationGateError("unexpected execution state in check report")
    if checks.report.publication != "not-authorized":
        raise PublicationGateError("check report must not authorize publication")
    if not isinstance(expected_base_commit, str) or not re.fullmatch(r"[0-9a-f]{40,64}", expected_base_commit):
        raise PublicationGateError("expected base must be a full commit SHA")
    if checks.report.base_commit != expected_base_commit:
        raise PublicationGateError("check report base commit differs from the expected publication base")
    if checks.diff is None:
        raise PublicationGateError("workspace diff is unavailable")
    changed = tuple(checks.diff.changed_paths)
    if not changed:
        raise PublicationGateError("empty workspace diff cannot be published")
    if len(changed) > policy.max_changed_files:
        raise PublicationGateError("workspace diff exceeds the local changed-file limit")
    try:
        validate_changed_paths(
            list(changed), plan=plan, policy=policy,
            task=task, task_sha256=plan.task_sha256,
        )
    except PlanningError as exc:
        raise PublicationGateError("workspace diff no longer satisfies the approved path scope") from exc

    statuses = {item.check_id: item.status for item in checks.report.approved_checks}
    if any(statuses.get(check_id) != "passed" for check_id in policy.required_checks):
        raise PublicationGateError("one or more mandatory local checks did not pass")
    if checks.secret_findings:
        raise PublicationGateError("secret-scan findings block publication preflight")
    if statuses.get("secret-scan") != "passed":
        raise PublicationGateError("mandatory secret-scan did not pass")

    diff_payload = json.dumps(
        list(checks.diff.changed_file_sha256), ensure_ascii=False,
        separators=(",", ":"), sort_keys=False,
    ).encode("utf-8")
    report_payload = json.dumps(
        checks.report.to_dict(), ensure_ascii=False,
        separators=(",", ":"), sort_keys=True,
    ).encode("utf-8")
    title = task.get("title")
    if not isinstance(title, str) or not title.strip() or len(title) > 200:
        raise PublicationGateError("task title is invalid")
    return PublicationPlan(
        task_id=plan.task_id,
        policy_id=policy.policy_id,
        plan_sha256=plan_digest(plan),
        base_commit=expected_base_commit,
        base_ref=plan.base_ref,
        candidate_branch=f"agent/goose/{plan.task_id}",
        changed_paths=changed,
        diff_sha256=hashlib.sha256(diff_payload).hexdigest(),
        check_report_id=checks.report.report_id,
        check_report_sha256=hashlib.sha256(report_payload).hexdigest(),
    )
