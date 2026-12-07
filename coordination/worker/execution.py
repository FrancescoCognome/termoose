"""One-shot Goose execution path, enabled only by independent local policy."""
from __future__ import annotations

from typing import Any
import re
from pathlib import Path
import os

from .core import StateStore
from .git_adapter import GitHubCliPullRequestProvider, GitTransport
from .goose_executor import (
    GooseExecutionError,
    build_task_prompt,
    execute_goose,
    preflight_goose,
    require_goose_execution_gate,
)
from .lifecycle import (OrchestrationError, check_prepared_task,
                        load_prepared_task, plan_pending_tasks, prepare_task)
from .policy import LocalPolicy
from .orchestrator import PlanningError
from .publisher import PublicationError, publish_prepared_task


class TaskExecutionError(RuntimeError):
    """TAB could not execute a task while preserving its provenance."""


def _record_execution_state(
    prepared: dict[str, Any],
    *,
    task_id: str,
    status: str,
    receipt: dict[str, Any] | None = None,
    post_checks_status: str | None = None,
) -> None:
    claim = prepared.get("claim")
    state_path = claim.get("state_path") if isinstance(claim, dict) else None
    if not isinstance(state_path, str):
        raise TaskExecutionError("prepared state path is unavailable for execution audit")
    try:
        store = StateStore(state_path)
        state = store.read()
        if not isinstance(state, dict) or state.get("task_id") != task_id:
            raise TaskExecutionError("prepared state identity changed during Goose execution")
        state["goose_execution_status"] = status
        if receipt is not None:
            state["goose_execution_receipt"] = receipt
        if post_checks_status is not None:
            state["goose_post_checks_status"] = post_checks_status
        store.write(state)
    except (OSError, ValueError) as exc:
        raise TaskExecutionError("could not persist the local Goose execution audit state") from exc


def execute_task_once(
    transport: GitTransport,
    *,
    policy: LocalPolicy,
    policy_path: str | Path,
    task_id: str,
    goose_bin: str | Path,
    task_ref: str = "main",
    publish: bool = False,
    supervisor_authorized: bool = False,
    acknowledge_unconfined_risk: bool = False,
    provider_credential: str | None = None,
    provider_base_url: str | None = None,
    provider_model: str | None = None,
) -> dict[str, Any]:
    """Prepare, execute one Goose task, re-check the diff and optionally publish.

    Execution requires the static security gate, two one-shot supervisor flags
    and independent LocalPolicy grants. No polling, retry, merge, deployment,
    or runtime service is started by this function.
    """
    try:
        require_goose_execution_gate(
            supervisor_authorized=supervisor_authorized,
            acknowledge_unconfined_risk=acknowledge_unconfined_risk,
        )
    except GooseExecutionError as exc:
        raise TaskExecutionError(str(exc)) from exc
    if policy.allow_goose_execution is not True:
        raise TaskExecutionError("Goose execution is disabled by the independent local policy")
    if (not isinstance(provider_credential, str) or not provider_credential
            or not isinstance(provider_base_url, str) or not provider_base_url
            or not isinstance(provider_model, str) or not provider_model):
        raise TaskExecutionError("trusted in-memory Kai Router provider credentials are required")
    if policy.expected_android_user_id != 0:
        raise TaskExecutionError("local policy must explicitly pin the primary Android user ID 0")
    if type(publish) is not bool:
        raise TaskExecutionError("publish must be a boolean")
    if publish and policy.allow_publication is not True:
        raise TaskExecutionError("publication was requested but is disabled by local policy")

    # Fail before creating a permanent remote claim if the caller is not in
    # the primary Android user, Goose is unavailable, or the checkout is outside HOME.
    try:
        home = Path(os.environ["HOME"]).resolve(strict=True)
        repository_root = Path(transport.repo).resolve(strict=True)
        repository_root.relative_to(home)
        preflight_goose(
            goose_bin=goose_bin,
            expected_android_user_id=policy.expected_android_user_id,
            supervisor_authorized=supervisor_authorized,
            acknowledge_unconfined_risk=acknowledge_unconfined_risk,
        )
    except (KeyError, OSError, ValueError, GooseExecutionError) as exc:
        raise TaskExecutionError("Goose/profile preflight failed before task claim") from exc

    try:
        planned = plan_pending_tasks(
            transport, policy=policy, task_ref=task_ref,
            task_id=task_id, persist_reports=True,
        )
        if len(planned) != 1:
            raise TaskExecutionError("requested task was not returned exactly once by intake")
        intake = planned[0]
        if intake.get("status") == "blocked":
            return {
                "task_id": task_id, "status": "blocked", "intake": intake,
                "execution": "not-performed", "goose": "not-invoked",
                "publication": "not-authorized",
            }
        if intake.get("status") != "ready-to-claim":
            raise TaskExecutionError("intake returned an unknown task state")

        task_sha256 = intake.get("task_sha256")
        task_commit = intake.get("task_commit")
        if (not isinstance(task_sha256, str) or not re.fullmatch(r"[0-9a-f]{64}", task_sha256)
                or not isinstance(task_commit, str) or not re.fullmatch(r"[0-9a-f]{40,64}", task_commit)):
            raise TaskExecutionError("intake did not return trusted task provenance")

        prepared_receipt = load_prepared_task(
            transport, policy=policy, task_id=task_id, task_ref=task_ref,
        )
        if prepared_receipt is None:
            prepared_receipt = prepare_task(
                transport, policy=policy, task_id=task_id, task_ref=task_ref,
                expected_task_sha256=task_sha256,
                expected_task_commit=task_commit,
            )
        if (prepared_receipt.claim.task_sha256 != task_sha256
                or prepared_receipt.claim.task_commit != task_commit):
            raise TaskExecutionError("prepared claim does not match intake evidence; manual recovery required")
        prepared = prepared_receipt.to_dict()

        matches = [
            item for item in transport.fetch_tasks(task_ref)
            if item.task.get("task_id") == task_id
        ]
        if (len(matches) != 1 or matches[0].sha256 != task_sha256
                or matches[0].commit != task_commit):
            raise TaskExecutionError("task inbox provenance changed before Goose invocation")
        task = matches[0].task
    except (OrchestrationError, PlanningError) as exc:
        raise TaskExecutionError("TAB intake/preparation failed closed") from exc

    result: dict[str, Any] = {
        "task_id": task_id, "status": "executing", "intake": intake,
        "prepared": prepared, "execution": "not-performed",
        "goose": "not-invoked", "publication": "not-authorized",
    }
    workspace_path = prepared["workspace"].get("path")
    if not isinstance(workspace_path, str):
        raise TaskExecutionError("prepared workspace path is missing")

    try:
        receipt = execute_goose(
            goose_bin=goose_bin,
            workspace=workspace_path,
            prompt=build_task_prompt(task),
            expected_android_user_id=policy.expected_android_user_id,
            policy=policy,
            supervisor_authorized=supervisor_authorized,
            acknowledge_unconfined_risk=acknowledge_unconfined_risk,
            max_runtime_seconds=policy.max_runtime_seconds,
            max_output_bytes=policy.max_output_bytes,
            max_turns=policy.max_goose_turns,
            provider_credential=provider_credential,
            provider_base_url=provider_base_url,
            provider_model=provider_model,
            workspace_local_include=policy.allowed_include,
            workspace_task_include=tuple(task["scope"]["include"]),
            workspace_denied_paths=tuple(dict.fromkeys(
                (*policy.denied_paths, *task["scope"]["exclude"])
            )),
        )
    except GooseExecutionError as exc:
        _record_execution_state(
            prepared, task_id=task_id, status="uncertain"
        )
        raise TaskExecutionError(
            "Goose execution did not complete safely; inspect the workspace manually and do not retry automatically"
        ) from exc

    result["goose_receipt"] = receipt.to_dict()
    _record_execution_state(
        prepared, task_id=task_id, status=receipt.status,
        receipt=receipt.to_dict(),
    )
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
        _record_execution_state(
            prepared, task_id=task_id, status="completed",
            receipt=receipt.to_dict(), post_checks_status="uncertain",
        )
        raise TaskExecutionError(
            "Goose finished but post-execution checks could not be completed; do not publish"
        ) from exc
    _record_execution_state(
        prepared, task_id=task_id, status="completed",
        receipt=receipt.to_dict(), post_checks_status=checked.report.status,
    )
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
