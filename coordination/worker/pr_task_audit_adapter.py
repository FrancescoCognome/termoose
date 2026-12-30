"""Manual handoff from the existing task publisher to the PR-cluster V1-A consumer.

This adapter accepts only the trusted local result returned by
publish_prepared_task. It re-reads the exact draft PR through the existing
anonymous, bounded GitHub client, binds the request to the publication's base
and commit SHAs, then invokes the existing local grant/claim consumer.

It does not run the task pipeline, publish a PR, publish a receipt, mutate
GitHub, select a queue item, dispatch remotely, poll, or execute PR code.
The caller must invoke it explicitly in the foreground. V1-A uses anonymous
fetch and disables report persistence; the consumer still requires its full
local TTY preview and session-bound grant.
"""
from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import re
from typing import Any
from urllib.parse import urlsplit
import uuid

from .git_adapter import BRANCH_RE, TASK_RE
from .pr_cluster_audit_stage import OPERATION_ID as AUDIT_OPERATION_ID
from .pr_cluster_consumer import PrClusterConsumerResult
from .pr_cluster_dispatcher import dispatch_local_pr_cluster_audit
from .pr_cluster_grant import GrantPolicy, RunGrantLedger
from .pr_cluster_prepare import OPERATION_ID as PREPARE_OPERATION_ID
from .pr_queue import ReadyPullRequest

_REPOSITORY = "FrancescoCognome/termoose"
_REPOSITORY_ID = 1473002773
_OWNER = "FrancescoCognome"
_REPO = "termoose"
_BASE_REF = "main"
_GIT_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
_DIGEST_RE = re.compile(r"^[0-9a-f]{64}$")
_PR_PATH_RE = re.compile(r"^/FrancescoCognome/termoose/pull/([1-9][0-9]*)$")


class PrTaskAuditAdapterError(ValueError):
    """The local publication-to-audit handoff failed closed."""


@dataclass(frozen=True, slots=True)
class PrTaskAuditHandoffResult:
    """Sanitized identity and the existing V1-A consumer result."""

    status: str
    task_id: str
    pull_request_number: int
    base_sha: str
    head_sha: str
    consumer_result: PrClusterConsumerResult


def _published_identity(value: Any) -> tuple[str, str, str, str, int]:
    if not isinstance(value, Mapping):
        raise PrTaskAuditAdapterError("publication result must be a mapping")
    task_id = value.get("task_id")
    branch = value.get("branch")
    base_sha = value.get("base_commit")
    head_sha = value.get("commit_sha")
    pull_request_url = value.get("pull_request_url")
    base_ref = value.get("base_ref")
    if (
        value.get("status") != "published"
        or value.get("publication") != "draft-pr-created"
        or value.get("execution") != "not-performed"
        or value.get("goose") != "not-invoked"
        or value.get("polling") != "not-started"
        or base_ref != _BASE_REF
    ):
        raise PrTaskAuditAdapterError("publication result is not a completed non-executing draft-PR publication")
    if not isinstance(task_id, str) or not TASK_RE.fullmatch(task_id):
        raise PrTaskAuditAdapterError("publication task identity is invalid")
    if (
        not isinstance(branch, str)
        or not BRANCH_RE.fullmatch(branch)
        or branch != f"agent/goose/{task_id}"
    ):
        raise PrTaskAuditAdapterError("published branch does not match the fixed task-publisher branch identity")
    if not isinstance(base_sha, str) or not _GIT_SHA_RE.fullmatch(base_sha):
        raise PrTaskAuditAdapterError("publication base commit is invalid")
    if not isinstance(head_sha, str) or not _GIT_SHA_RE.fullmatch(head_sha):
        raise PrTaskAuditAdapterError("publication commit is invalid")
    if not isinstance(pull_request_url, str):
        raise PrTaskAuditAdapterError("published pull request URL is invalid")
    try:
        parsed = urlsplit(pull_request_url)
        port = parsed.port
    except ValueError:
        raise PrTaskAuditAdapterError("published pull request URL is invalid") from None
    match = _PR_PATH_RE.fullmatch(parsed.path)
    if (
        parsed.scheme != "https"
        or parsed.hostname != "github.com"
        or parsed.username is not None
        or parsed.password is not None
        or port is not None
        or parsed.query
        or parsed.fragment
        or match is None
        or parsed.netloc != "github.com"
    ):
        raise PrTaskAuditAdapterError("published pull request URL is outside the fixed repository")
    number = int(match.group(1))
    if pull_request_url != f"https://github.com/{_REPOSITORY}/pull/{number}":
        raise PrTaskAuditAdapterError("published pull request URL is not canonical")
    return task_id, branch, base_sha, head_sha, number


def audit_published_task_pr_once(
    publication_result: Mapping[str, Any],
    *,
    home: str | Path,
    trusted_auditor_root: str | Path,
    client: Any,
    grant_ledger: RunGrantLedger,
    grant_policy: GrantPolicy,
    component_digest: str,
    request_validator: Any,
    receipt_validator: Any,
    requested_ttl_seconds: int | None = None,
) -> PrTaskAuditHandoffResult:
    """Audit the exact draft PR returned by publish_prepared_task.

    The publication result is not treated as proof of a live PR. Its canonical
    URL and fixed fields are validated, then the anonymous GitHub client must
    return an open, same-repository draft PR whose base/head SHAs and branch
    match the publication. The existing consumer performs its own pinned
    preflight again before displaying the local grant preview.

    Only the non-mutating V1-A sequence is reachable here:
    prepare_audit then audit_trusted. Fetch is anonymous and report
    persistence is disabled. Receipt publication, label lifecycle, polling,
    dispatch and Goose are not exposed by this adapter. The consumer's default
    TTY confirmation callback is retained; callers cannot replace it here.
    """
    task_id, branch, base_sha, head_sha, number = _published_identity(publication_result)

    home_path = Path(home).expanduser()
    auditor_path = Path(trusted_auditor_root).expanduser()
    if (
        not home_path.is_absolute()
        or ".." in home_path.parts
        or not auditor_path.is_absolute()
        or ".." in auditor_path.parts
    ):
        raise PrTaskAuditAdapterError("trusted HOME and auditor paths must be absolute and traversal-free")
    if not hasattr(client, "token") or client.token is not None:
        raise PrTaskAuditAdapterError("handoff requires the anonymous read-only GitHub client")
    if getattr(client, "owner", None) != _OWNER or getattr(client, "repo", None) != _REPO:
        raise PrTaskAuditAdapterError("GitHub client repository is not the fixed local allowlist")
    if not callable(getattr(client, "get_pinned_pr", None)):
        raise PrTaskAuditAdapterError("GitHub client does not expose the pinned PR read")
    if not isinstance(grant_ledger, RunGrantLedger) or not isinstance(grant_policy, GrantPolicy):
        raise PrTaskAuditAdapterError("trusted local grant ledger and policy are required")
    if not isinstance(component_digest, str) or not _DIGEST_RE.fullmatch(component_digest):
        raise PrTaskAuditAdapterError("trusted component digest is invalid")
    if not callable(getattr(request_validator, "validate", None)):
        raise PrTaskAuditAdapterError("request schema validator is required")
    if not callable(getattr(receipt_validator, "validate", None)):
        raise PrTaskAuditAdapterError("receipt schema validator is required")

    try:
        snapshot = client.get_pinned_pr(
            number=number,
            repository_id=_REPOSITORY_ID,
            expected_base_sha=base_sha,
            expected_head_sha=head_sha,
            allowed_base_refs=(_BASE_REF,),
        )
    except Exception:
        raise PrTaskAuditAdapterError("published PR could not be revalidated against its exact pinned identity") from None
    if (
        not isinstance(snapshot, ReadyPullRequest)
        or snapshot.number != number
        or snapshot.url != f"https://github.com/{_REPOSITORY}/pull/{number}"
        or snapshot.base_ref != _BASE_REF
        or snapshot.base_sha != base_sha
        or snapshot.head_ref != branch
        or snapshot.head_sha != head_sha
    ):
        raise PrTaskAuditAdapterError("live draft PR does not match the local publication result")

    request = {
        "contract": "tab.pr-cluster-request",
        "contract_version": "1.0",
        "request_id": str(uuid.uuid4()),
        "requested_at": datetime.now(timezone.utc).isoformat(),
        "repository": _REPOSITORY,
        "repository_id": _REPOSITORY_ID,
        "pull_request": {
            "number": snapshot.number,
            "base": {"ref": snapshot.base_ref, "sha": snapshot.base_sha},
            "head": {"ref": snapshot.head_ref, "sha": snapshot.head_sha},
        },
        "operation_ids": [PREPARE_OPERATION_ID, AUDIT_OPERATION_ID],
    }
    try:
        request_validator.validate(request)
    except Exception:
        raise PrTaskAuditAdapterError("locally built PR-cluster request failed schema validation") from None

    try:
        result = dispatch_local_pr_cluster_audit(
            request,
            home=home_path,
            owner=_OWNER,
            repo=_REPO,
            repository_id=_REPOSITORY_ID,
            client=client,
            trusted_auditor_root=auditor_path,
            token_file=None,
            receipt_id=str(uuid.uuid4()),
            reported_at=datetime.now(timezone.utc).isoformat(),
            request_validator=request_validator,
            receipt_validator=receipt_validator,
            grant_ledger=grant_ledger,
            grant_policy=grant_policy,
            component_digest=component_digest,
            requested_ttl_seconds=requested_ttl_seconds,
            fetch_auth_mode="anonymous",
            report_persistence="disabled",
        )
    except Exception:
        raise PrTaskAuditAdapterError("existing V1-A consumer failed without a recoverable result") from None
    if not isinstance(result, PrClusterConsumerResult):
        raise PrTaskAuditAdapterError("existing V1-A consumer returned an invalid result type")

    return PrTaskAuditHandoffResult(
        status=result.status,
        task_id=task_id,
        pull_request_number=number,
        base_sha=base_sha,
        head_sha=head_sha,
        consumer_result=result,
    )
