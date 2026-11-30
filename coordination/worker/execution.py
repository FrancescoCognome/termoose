"""End-to-end one-shot execution of a policy-approved TAB task via Goose."""
from __future__ import annotations

from typing import Any
from pathlib import Path
import os

from .git_adapter import GitHubCliPullRequestProvider, GitTransport
from .goose_executor import GooseExecutionError, build_task_prompt, execute_goose, preflight_goose
from .lifecycle import OrchestrationError, check_prepared_task
from .pipeline import PipelineError, run_task_once
from .policy import LocalPolicy
from .publisher import PublicationError, publish_prepared_task


class TaskExecutionError(RuntimeError):
    """TAB could not execute a task while preserving its provenance."""


def execute_task_once(
    transport: GitTransport,
    *,
    policy: LocalPolicy,
    policy_path: str | Path,
    task_id: str,
    goose_bin: str | Path,
    task_ref: str = "main",
    publish: bool = False,
) -> dict[str, Any]:
    """Prepare, execute one Goose task, re-check the diff and optionally publish.

    Execution and publication require separate local policy grants. No polling,
    retry, merge, deployment, or runtime service is started by this function.
    """
    if policy.allow_goose_execution is not True:
        raise TaskExecutionError("Goose execution is disabled by the independent local policy")
    if policy.expected_android_user_id is None:
        raise TaskExecutionError("local policy must pin the dedicated Android user ID")
    if type(publish) is not bool:
        raise TaskExecutionError("publish must be a boolean")
    if publish and policy.allow_publication is not True:
        raise TaskExecutionError("publication was requested but is disabled by local policy")

    # Fail before creating a permanent remote claim if the caller is not in
    # Android user 10, Goose is unavailable, or the checkout is outside HOME.
    try:
        home = Path(os.environ["HOME"]).resolve(strict=True)
        repository_root = Path(transport.repo).resolve(strict=True)
        repository_root.relative_to(home)
        preflight_goose(
            goose_bin=goose_bin,
            expected_android_user_id=policy.expected_android_user_id,
        )
    except (KeyError, OSError, ValueError, GooseExecutionError) as exc:
        raise TaskExecutionError("Goose/profile preflight failed before task claim") from exc

    try:
        result = run_task_once(
            transport, policy=policy, task_id=task_id, task_ref=task_ref
        )
    except (OrchestrationError, PipelineError) as exc:
        raise TaskExecutionError("TAB intake/preparation/preflight failed closed") from exc
    if result.get("status") != "preflight-passed":
        result.update({
            "execution": "not-performed",
            "goose": "not-invoked",
            "publication": "not-authorized",
        })
        return result

    intake = result.get("intake")
    prepared = result.get("prepared")
    if not isinstance(intake, dict) or not isinstance(prepared, dict):
        raise TaskExecutionError("TAB pipeline did not return trusted preparation receipts")
    workspace = prepared.get("workspace")
    workspace_path = workspace.get("path") if isinstance(workspace, dict) else None
    if not isinstance(workspace_path, str):
        raise TaskExecutionError("prepared workspace path is missing")

    matches = [
        item for item in transport.fetch_tasks(task_ref)
        if item.task.get("task_id") == task_id
    ]
    if (len(matches) != 1
            or matches[0].sha256 != intake.get("task_sha256")
            or matches[0].commit != intake.get("task_commit")):
        raise TaskExecutionError("task inbox provenance changed before Goose invocation")
    task = matches[0].task

    try:
        receipt = execute_goose(
            goose_bin=goose_bin,
            workspace=workspace_path,
            prompt=build_task_prompt(task),
            expected_android_user_id=policy.expected_android_user_id,
            max_runtime_seconds=policy.max_runtime_seconds,
            max_output_bytes=policy.max_output_bytes,
            max_turns=policy.max_goose_turns,
        )
    except GooseExecutionError as exc:
        raise TaskExecutionError(
            "Goose execution did not complete safely; inspect the workspace manually and do not retry automatically"
        ) from exc

    result["goose_receipt"] = receipt.to_dict()
    result["goose"] = "invoked"
    result["execution"] = receipt.status
    if receipt.exit_code != 0:
        result["status"] = "goose-failed"
        result["publication"] = "not-authorized"
        return result

    try:
        checked = check_prepared_task(
            transport, policy=policy, task_id=task_id, task_ref=task_ref
        )
    except OrchestrationError as exc:
        raise TaskExecutionError(
            "Goose finished but post-execution checks could not be completed; do not publish"
        ) from exc
    result["post_execution_checks"] = {
        "status": checked.report.status,
        "report": checked.report.to_dict(),
        "report_path": checked.report_path,
        "secret_findings_count": len(checked.secret_findings),
    }
    if checked.report.status != "passed":
        result["status"] = "post-execution-checks-failed"
        result["publication"] = "not-authorized"
        return result

    result["status"] = "execution-checked"
    result["publication"] = "not-requested"
    if publish:
        try:
            published = publish_prepared_task(
                transport,
                policy=policy,
                policy_path=policy_path,
                task_id=task_id,
                task_ref=task_ref,
                pr_provider=GitHubCliPullRequestProvider(transport.repo),
            )
        except (PublicationError, OrchestrationError) as exc:
            raise TaskExecutionError(
                "post-execution checks passed but supervised publication failed; inspect remote state before retrying"
            ) from exc
        result["publication_result"] = published
        result["publication"] = "published"
        result["status"] = "published"
    return result
