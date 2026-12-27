"""Local-only coordinator for the first TAB PR-cluster audit path.

This module composes explicit pinned preflight and workspace materialization,
pure handoff, trusted audit, the local receipt builder and a durable one-run
grant claim. It is an explicit in-process API, not a CLI, dispatcher, poller,
publisher, or remote capability.
The request is untrusted declarative input and must be supplied by a trusted
local caller together with local repository selection and schema validators.

Effects are limited to those already documented by the stages: anonymous
GitHub GETs, a dedicated READ credential used only by the trusted fetch,
bounded private workspace creation, trusted local audit, and a temporary
synthetic auditor fixture. No GitHub mutation or PR-controlled code execution.
"""

from __future__ import annotations

from contextlib import AbstractContextManager
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
import re
from typing import Any, Callable

from .pr_cluster_audit_stage import (
    AUDIT_TRUSTED_SCHEMA,
    OPERATION_ID as AUDIT_OPERATION_ID,
    AuditTrustedResult,
    audit_trusted_workspace,
)
from .pr_cluster_handoff import prepared_worktree_from_result
from .pr_cluster_lock import PrClusterLockLease, pr_cluster_session_lock
from .pr_queue import PrQueueError
from .pr_cluster_prepare import (
    OPERATION_ID as PREPARE_OPERATION_ID,
    PinnedPrPreflightResult,
    PrepareAuditResult,
    blocked_prepare_result_from_preflight,
    materialize_prepared_workspace,
    preflight_pinned_request,
)
from .pr_cluster_protocol import ProtocolError
from .pr_cluster_receipt import build_local_receipt
from .pr_cluster_confirmation import GrantConfirmationError, confirm_grant_interactively
from .pr_cluster_grant import GrantLedgerError, GrantPolicy, RunGrantLedger, preview_grant


_REPOSITORY_ID = 1473002773
_REPOSITORY = "FrancescoCognome/termoose"
_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
_OWNER_RE = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")
_REPO_RE = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")
_MAX_REASON_CHARS = 240


class PrClusterConsumerError(ValueError):
    """The local request or consumer configuration is invalid."""


@dataclass(frozen=True, slots=True)
class PrClusterConsumerResult:
    """Sanitized in-memory outcome; no persistence or local path is included."""

    status: str
    prepare_result: PrepareAuditResult | None
    audit_result: AuditTrustedResult | None
    receipt: dict[str, Any] | None
    reason: str | None


def _validate_document(document: Any, validator: Any, label: str) -> None:
    if not isinstance(document, dict):
        raise PrClusterConsumerError(f"{label} must be an object")
    validate = getattr(validator, "validate", None)
    if not callable(validate):
        raise PrClusterConsumerError(f"{label} schema validator is required")
    try:
        validate(document)
    except Exception:
        raise PrClusterConsumerError(f"{label} does not match its JSON Schema") from None


def _request_selection(
    request: dict[str, Any],
    *,
    owner: str,
    repo: str,
    repository_id: int,
) -> tuple[int, str, str, str, str, bool]:
    if not isinstance(owner, str) or not _OWNER_RE.fullmatch(owner):
        raise PrClusterConsumerError("local repository owner is invalid")
    if not isinstance(repo, str) or not _REPO_RE.fullmatch(repo):
        raise PrClusterConsumerError("local repository name is invalid")
    if type(repository_id) is not int or repository_id != _REPOSITORY_ID:
        raise PrClusterConsumerError("local repository ID is not allowlisted")
    if f"{owner}/{repo}" != _REPOSITORY:
        raise PrClusterConsumerError("local repository selector is not allowlisted")

    if request.get("repository") != _REPOSITORY or request.get("repository_id") != _REPOSITORY_ID:
        raise PrClusterConsumerError("request repository identity does not match local configuration")
    pull_request = request.get("pull_request")
    if not isinstance(pull_request, dict):
        raise PrClusterConsumerError("request pull_request is invalid")
    number = pull_request.get("number")
    base = pull_request.get("base")
    head = pull_request.get("head")
    if type(number) is not int or number < 1:
        raise PrClusterConsumerError("request pull request number is invalid")
    if not isinstance(base, dict) or not isinstance(head, dict):
        raise PrClusterConsumerError("request base/head identity is invalid")
    base_ref, base_sha = base.get("ref"), base.get("sha")
    head_ref, head_sha = head.get("ref"), head.get("sha")
    if base_ref != "main":
        raise PrClusterConsumerError("request base ref is not the fixed main branch")
    if (not isinstance(base_sha, str) or not _SHA_RE.fullmatch(base_sha)
            or not isinstance(head_ref, str) or not isinstance(head_sha, str)
            or not _SHA_RE.fullmatch(head_sha)):
        raise PrClusterConsumerError("request base/head identity is invalid")
    requested = request.get("operation_ids")
    if requested == [PREPARE_OPERATION_ID]:
        audit_requested = False
    elif requested == [PREPARE_OPERATION_ID, AUDIT_OPERATION_ID]:
        audit_requested = True
    else:
        raise PrClusterConsumerError(
            "cluster-1 consumer accepts prepare, optionally followed by audit, in canonical order"
        )
    return number, base_ref, base_sha, head_ref, head_sha, audit_requested


def _blocked_audit(
    *,
    repository: str,
    number: int,
    base_sha: str,
    head_sha: str,
    workspace_name: str | None,
    report_persistence: str = "private",
) -> AuditTrustedResult:
    """Represent a local handoff/audit exception without leaking its details."""
    return AuditTrustedResult(
        schema=AUDIT_TRUSTED_SCHEMA,
        operation_id=AUDIT_OPERATION_ID,
        status="blocked",
        repository=repository,
        pull_request_number=number,
        base_sha=base_sha,
        head_sha=head_sha,
        workspace_name=workspace_name,
        auditor_preflight="not-run",
        audit_status="blocked",
        exit_code=None,
        duration_ms=None,
        output_bytes=None,
        identity_matches=False,
        findings_count=None,
        checks_count=None,
        github_access="none",
        workspace_mutations="none",
        reason="local cluster handoff or audit stage failed",
        report_persistence=report_persistence,
    )


def run_audit_only_cluster(
    request: dict[str, Any],
    *,
    home: str | Path,
    owner: str,
    repo: str,
    repository_id: int,
    client: Any,
    trusted_auditor_root: str | Path,
    token_file: str | Path | None,
    receipt_id: str,
    reported_at: str,
    request_validator: Any,
    receipt_validator: Any,
    grant_ledger: RunGrantLedger,
    grant_policy: GrantPolicy,
    component_digest: str,
    confirm_grant: Callable[[dict[str, Any]], bool] = confirm_grant_interactively,
    requested_ttl_seconds: int | None = None,
    fetch_auth_mode: str = "token",
    report_persistence: str = "private",
    preflight_runner: Callable[..., PinnedPrPreflightResult] = preflight_pinned_request,
    materialize_runner: Callable[..., PrepareAuditResult] = materialize_prepared_workspace,
    handoff_builder: Callable[..., Any] = prepared_worktree_from_result,
    audit_runner: Callable[..., AuditTrustedResult] = audit_trusted_workspace,
    session_lock: Callable[[str | Path], AbstractContextManager[PrClusterLockLease]] = pr_cluster_session_lock,
    token_reader: Callable[[str | Path], str] | None = None,
    trusted_git_loader: Callable[[str | Path], Any] | None = None,
    auditor_preflight_runner: Callable[..., Any] | None = None,
    worktree_manager_factory: Callable[..., Any] | None = None,
    audit_runner_impl: Callable[..., Any] | None = None,
) -> PrClusterConsumerResult:
    """Run one explicit audit-only request under a single HOME lock lease.

    The default terminal confirmation displays the complete preview and
    requires the exact response CONFERMA. A trusted local caller may replace
    that callback. Preflight, preview, confirmation, grant issuance, claim and
    all stage outcomes share one HOME lease/session. No request is queued,
    dispatched or polled.
    """
    prepare_result: PrepareAuditResult | None = None
    audit_result: AuditTrustedResult | None = None
    run_id: str | None = None
    phase = "request validation"
    try:
        _validate_document(request, request_validator, "request")
        number, base_ref, base_sha, head_ref, head_sha, audit_requested = _request_selection(
            request, owner=owner, repo=repo, repository_id=repository_id
        )
        phase = "client and grant validation"
        if getattr(client, "token", None) is not None:
            raise PrClusterConsumerError("consumer requires an anonymous read-only GitHub client")
        if fetch_auth_mode not in {"token", "anonymous"}:
            raise PrClusterConsumerError("fetch authentication mode is invalid")
        if (not isinstance(report_persistence, str)
                or report_persistence not in {"private", "disabled"}):
            raise PrClusterConsumerError("report persistence selection is invalid")
        if (fetch_auth_mode == "token" and token_file is None) or (
            fetch_auth_mode == "anonymous" and token_file is not None
        ):
            raise PrClusterConsumerError("fetch authentication mode and token-file selection do not match")
        if not isinstance(grant_ledger, RunGrantLedger) or not isinstance(grant_policy, GrantPolicy):
            raise PrClusterConsumerError("a trusted local grant ledger and policy are required")
        if not callable(confirm_grant):
            raise PrClusterConsumerError("a trusted local grant-confirmation callback is required")
        if Path(grant_ledger.home).expanduser() != Path(home).expanduser():
            raise PrClusterConsumerError("grant ledger belongs to a different HOME")

        phase = "HOME lease acquisition"
        with session_lock(home) as lease:
            phase = "HOME lease validation"
            lease.assert_active(home)
            phase = "ledger initialization"
            grant_ledger.initialize(lock_lease=lease)
            phase = "ledger recovery"
            grant_ledger.recover_abandoned_runs(lock_lease=lease)
            phase = "pinned GitHub preflight"
            preflight_kwargs: dict[str, Any] = {
                "client": client,
                "home": home,
                "owner": owner,
                "repo": repo,
                "repository_id": repository_id,
                "number": number,
                "expected_base_sha": base_sha,
                "expected_head_sha": head_sha,
                "allowed_base_refs": (base_ref,),
                "trusted_auditor_root": trusted_auditor_root,
                "lock_lease": lease,
                "report_store_required": report_persistence == "private",
            }
            if trusted_git_loader is not None:
                preflight_kwargs["trusted_git_loader"] = trusted_git_loader
            if auditor_preflight_runner is not None:
                preflight_kwargs["auditor_preflight_runner"] = auditor_preflight_runner
            preflight_result = preflight_runner(**preflight_kwargs)
            lease.assert_active(home)
            if not isinstance(preflight_result, PinnedPrPreflightResult):
                raise PrClusterConsumerError("preflight stage returned an invalid result type")
            if preflight_result.status == "passed":
                phase = "grant preview"
                preview = preview_grant(
                    request, policy=grant_policy, component_digest=component_digest,
                    requested_ttl_seconds=requested_ttl_seconds,
                    fetch_auth_mode=fetch_auth_mode,
                    report_persistence=report_persistence,
                )
                lease.assert_active(home)
                approved_digest = preview["summary_digest"]
                phase = "grant confirmation"
                try:
                    confirmed = confirm_grant(deepcopy(preview))
                except GrantConfirmationError:
                    raise PrClusterConsumerError("local grant preview could not be validated") from None
                except UnicodeError:
                    raise PrClusterConsumerError("terminal output encoding failed during grant confirmation") from None
                except OSError:
                    raise PrClusterConsumerError("terminal I/O failed during grant confirmation") from None
                except Exception:
                    raise PrClusterConsumerError("local grant confirmation failed unexpectedly") from None
                if confirmed is not True:
                    raise PrClusterConsumerError("local operator did not confirm the complete grant preview")
                try:
                    lease.assert_active(home)
                except PrQueueError:
                    raise PrClusterConsumerError("HOME lease validation failed after grant confirmation") from None
                phase = "grant issuance"
                grant_id = grant_ledger.issue_grant(
                    request, policy=grant_policy, component_digest=component_digest,
                    requested_ttl_seconds=requested_ttl_seconds,
                    fetch_auth_mode=fetch_auth_mode,
                    report_persistence=report_persistence,
                    confirmed=True, confirmation_digest=approved_digest, lock_lease=lease,
                )
                phase = "durable run claim"
                run_id = grant_ledger.claim_run(
                    grant_id, request, policy=grant_policy, component_digest=component_digest,
                    lock_lease=lease,
                )
                materialize_kwargs: dict[str, Any] = {
                    "home": home,
                    "owner": owner,
                    "repo": repo,
                    "repository_id": repository_id,
                    "number": number,
                    "expected_base_sha": base_sha,
                    "expected_head_sha": head_sha,
                    "allowed_base_refs": (base_ref,),
                    "token_file": token_file,
                    "lock_lease": lease,
                }
                if token_reader is not None:
                    materialize_kwargs["token_reader"] = token_reader
                if worktree_manager_factory is not None:
                    materialize_kwargs["worktree_manager_factory"] = worktree_manager_factory
                phase = "prepare materialization"
                try:
                    prepare_result = materialize_runner(preflight_result, **materialize_kwargs)
                except Exception:
                    grant_ledger.record_stage_outcome(run_id, PREPARE_OPERATION_ID, "in_doubt", lock_lease=lease)
                    raise
            elif preflight_result.status == "blocked":
                prepare_result = blocked_prepare_result_from_preflight(
                    preflight_result,
                    owner=owner,
                    repo=repo,
                    repository_id=repository_id,
                    number=number,
                    expected_base_sha=base_sha,
                    expected_head_sha=head_sha,
                )
            else:
                raise PrClusterConsumerError("preflight stage returned an unsupported status")
            lease.assert_active(home)

            phase = "prepare outcome validation"
            if not isinstance(prepare_result, PrepareAuditResult):
                if run_id is not None:
                    grant_ledger.record_stage_outcome(run_id, PREPARE_OPERATION_ID, "in_doubt", lock_lease=lease)
                raise PrClusterConsumerError("prepare stage returned an invalid result type")
            if run_id is not None:
                grant_ledger.record_stage_outcome(
                    run_id, PREPARE_OPERATION_ID,
                    "succeeded" if prepare_result.status == "prepared" else "blocked",
                    lock_lease=lease,
                )
            if prepare_result.status == "prepared" and audit_requested:
                phase = "audit handoff"
                try:
                    prepared_worktree = handoff_builder(
                        prepare_result,
                        home=home,
                        owner=owner,
                        repo=repo,
                        repository_id=repository_id,
                        number=number,
                        base_ref=base_ref,
                        base_sha=base_sha,
                        head_ref=head_ref,
                        head_sha=head_sha,
                    )
                except Exception:
                    audit_result = _blocked_audit(
                        repository=_REPOSITORY,
                        number=number,
                        base_sha=base_sha,
                        head_sha=head_sha,
                        workspace_name=prepare_result.workspace_name,
                        report_persistence=report_persistence,
                    )
                else:
                    audit_kwargs: dict[str, Any] = {
                        "prepared_worktree": prepared_worktree,
                        "home": home,
                        "owner": owner,
                        "repo": repo,
                        "number": number,
                        "base_ref": base_ref,
                        "head_ref": head_ref,
                        "base_sha": base_sha,
                        "head_sha": head_sha,
                        "trusted_auditor_root": trusted_auditor_root,
                        "lock_lease": lease,
                        "report_persistence": report_persistence,
                    }
                    if trusted_git_loader is not None:
                        audit_kwargs["trusted_git_loader"] = trusted_git_loader
                    if auditor_preflight_runner is not None:
                        audit_kwargs["auditor_preflight_runner"] = auditor_preflight_runner
                    if audit_runner_impl is not None:
                        audit_kwargs["audit_runner"] = audit_runner_impl
                    if worktree_manager_factory is not None:
                        audit_kwargs["worktree_manager_factory"] = worktree_manager_factory
                    phase = "trusted audit"
                    try:
                        audit_result = audit_runner(**audit_kwargs)
                    except Exception:
                        audit_result = None
                    if not isinstance(audit_result, AuditTrustedResult):
                        audit_result = _blocked_audit(
                            repository=_REPOSITORY,
                            number=number,
                            base_sha=base_sha,
                            head_sha=head_sha,
                            workspace_name=prepare_result.workspace_name,
                        )
            elif prepare_result.status == "prepared" and not audit_requested:
                audit_result = None
            elif prepare_result.status == "blocked":
                audit_result = None
                if run_id is not None and audit_requested:
                    grant_ledger.record_stage_outcome(run_id, AUDIT_OPERATION_ID, "blocked", lock_lease=lease)
            else:
                raise PrClusterConsumerError("prepare stage returned an unsupported status")

            if run_id is not None and audit_requested and prepare_result.status == "prepared":
                audit_state = (
                    "succeeded"
                    if isinstance(audit_result, AuditTrustedResult)
                    and audit_result.status in {"passed", "findings"}
                    else "blocked"
                )
                grant_ledger.record_stage_outcome(run_id, AUDIT_OPERATION_ID, audit_state, lock_lease=lease)

            phase = "final HOME lease validation"
            lease.assert_active(home)

        phase = "receipt construction"
        receipt = build_local_receipt(
            request,
            prepare_result=prepare_result,
            audit_result=audit_result,
            receipt_id=receipt_id,
            reported_at=reported_at,
            request_validator=request_validator,
            receipt_validator=receipt_validator,
        )
        return PrClusterConsumerResult(
            status=receipt["status"],
            prepare_result=prepare_result,
            audit_result=audit_result,
            receipt=receipt,
            reason=None,
        )
    except Exception as exc:
        # If a claimed run exits unexpectedly, the next HOME session's recovery
        # marks it IN_DOUBT. Never write after the lease has been released.
        # Never echo arbitrary exception text: injected/local dependencies may
        # include credentials or absolute paths in their messages.
        if isinstance(exc, (PrClusterConsumerError, GrantLedgerError)):
            reason = str(exc)[:_MAX_REASON_CHARS]
        elif isinstance(exc, ProtocolError):
            reason = str(exc)[:_MAX_REASON_CHARS]
        else:
            reason = f"cluster-1 consumer blocked during {phase}"
        return PrClusterConsumerResult(
            status="blocked",
            prepare_result=prepare_result,
            audit_result=audit_result,
            receipt=None,
            reason=reason,
        )
