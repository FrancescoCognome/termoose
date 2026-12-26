"""Session-bound local consumer for the separate receipt-only publisher capability.

The publisher uses one dedicated local grant, one fixed comment POST and
anonymous bounded GET read-back. The local enablement policy defaults closed.
This module has no dispatcher, polling, queue-label or Goose capability.
"""
from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import re
from typing import Any, Callable

from .pr_cluster_confirmation import confirm_grant_interactively
from .pr_cluster_grant import GrantLedgerError, GrantPolicy, RunGrantLedger, preview_grant
from .pr_cluster_lock import PrClusterLockLease, pr_cluster_session_lock
from .pr_cluster_protocol import ProtocolError
from .pr_cluster_receipt_publisher import (
    OPERATION_ID as PUBLISH_OPERATION_ID,
    GitHubReceiptCommentPublisher,
    ReceiptPostResult,
)
from .pr_cluster_receipt_readback import (
    GitHubReceiptReadbackClient,
    ReceiptReadbackResult,
    readback_receipt,
)
from .pr_cluster_receipt_transport import serialize_receipt_comment
from .pr_cluster_snapshot import snapshot_pinned_pr
from .pr_cluster_prepare import OPERATION_ID as PREPARE_OPERATION_ID
from .pr_cluster_audit_stage import OPERATION_ID as AUDIT_OPERATION_ID
from .pr_cluster_snapshot import OPERATION_ID as SNAPSHOT_OPERATION_ID
from .pr_queue import ReadyPullRequest, read_dedicated_token

_REPOSITORY = "FrancescoCognome/termoose"
_REPOSITORY_ID = 1473002773
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


class ReceiptPublishConsumerError(ValueError):
    """The local receipt publication flow failed closed."""


@dataclass(frozen=True, slots=True)
class ReceiptPublisherPolicy:
    """Trusted local gate for the repo-wide Issues: write publisher credential."""

    version: str
    digest: str
    allow_receipt_post: bool = False
    owner_accepted_repo_wide_issues_write: bool = False

    def validate(self) -> None:
        if not isinstance(self.version, str) or not self.version or len(self.version) > 128:
            raise ReceiptPublishConsumerError("receipt publisher policy version is invalid")
        if not isinstance(self.digest, str) or not _SHA256_RE.fullmatch(self.digest):
            raise ReceiptPublishConsumerError("receipt publisher policy digest is invalid")
        if type(self.allow_receipt_post) is not bool or type(self.owner_accepted_repo_wide_issues_write) is not bool:
            raise ReceiptPublishConsumerError("receipt publisher policy flags are invalid")
        if self.allow_receipt_post and not self.owner_accepted_repo_wide_issues_write:
            raise ReceiptPublishConsumerError("repo-wide Issues: write risk has not been accepted by the local owner policy")


@dataclass(frozen=True, slots=True)
class ReceiptPublishConsumerResult:
    """Sanitized result of one explicit local receipt publication attempt."""

    schema: str
    operation_id: str
    status: str
    repository: str
    pull_request_number: int
    request_id: str
    run_id: str | None
    post_status: str | None
    readback_status: str | None
    comment_url: str | None
    github_mutations: str
    label_operations: str
    reason: str | None


def _result(
    *,
    status: str,
    number: int,
    request_id: str,
    run_id: str | None = None,
    post_status: str | None = None,
    readback_status: str | None = None,
    comment_url: str | None = None,
    github_mutations: str = "none",
    reason: str | None = None,
) -> ReceiptPublishConsumerResult:
    return ReceiptPublishConsumerResult(
        schema="TAB-pr-receipt-publish-consumer-v1",
        operation_id=PUBLISH_OPERATION_ID,
        status=status,
        repository=_REPOSITORY,
        pull_request_number=number,
        request_id=request_id,
        run_id=run_id,
        post_status=post_status,
        readback_status=readback_status,
        comment_url=comment_url,
        github_mutations=github_mutations,
        label_operations="none",
        reason=reason,
    )


def _validate_document(document: Any, validator: Any, label: str) -> None:
    if not isinstance(document, dict):
        raise ReceiptPublishConsumerError(f"{label} document is invalid")
    validate = getattr(validator, "validate", None)
    if not callable(validate):
        raise ReceiptPublishConsumerError(f"{label} schema validator is unavailable")
    try:
        validate(document)
    except Exception:
        raise ReceiptPublishConsumerError(f"{label} document does not match its schema") from None


def _canonical_digest(document: dict[str, Any]) -> str:
    try:
        raw = json.dumps(
            document, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False, allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError, UnicodeError):
        raise ReceiptPublishConsumerError("receipt result cannot be canonically digested") from None
    return hashlib.sha256(raw).hexdigest()


def _same_receipt(left: Any, right: dict[str, Any]) -> bool:
    if not isinstance(left, dict):
        return False
    try:
        return json.dumps(
            left, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False, allow_nan=False,
        ) == json.dumps(
            right, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False, allow_nan=False,
        )
    except (TypeError, ValueError, UnicodeError):
        return False


def _blocked_readback(reason: str, *, number: int, request_id: str) -> ReceiptReadbackResult:
    return ReceiptReadbackResult(
        schema="TAB-pr-receipt-readback-v1",
        operation_id="tab.pr.reconcile_receipt.v1",
        status="blocked",
        repository=_REPOSITORY,
        pull_request_number=number,
        request_id=request_id,
        pages_scanned=0,
        comments_scanned=0,
        response_bytes=0,
        provenance="self-reported",
        receipt=None,
        reason=reason,
    )


def _snapshot_matches(
    result: Any, *, number: int, base: dict[str, Any], head: dict[str, Any],
) -> bool:
    return (
        isinstance(result, ReadyPullRequest)
        and result.number == number
        and result.base_ref == base.get("ref")
        and result.base_sha == base.get("sha")
        and result.head_ref == head.get("ref")
        and result.head_sha == head.get("sha")
    )


def _valid_readback(
    result: Any, *, number: int, request_id: str,
) -> bool:
    return (
        isinstance(result, ReceiptReadbackResult)
        and result.schema == "TAB-pr-receipt-readback-v1"
        and result.operation_id == "tab.pr.reconcile_receipt.v1"
        and result.repository == _REPOSITORY
        and result.pull_request_number == number
        and result.request_id == request_id
        and result.provenance == "self-reported"
        and result.status in {"found", "missing", "conflict", "incomplete", "blocked"}
    )


def publish_receipt_only(
    *,
    request: dict[str, Any],
    receipt: dict[str, Any],
    home: str | Path,
    snapshot_client: Any,
    readback_client: GitHubReceiptReadbackClient,
    request_validator: Any,
    receipt_validator: Any,
    grant_ledger: RunGrantLedger,
    grant_policy: GrantPolicy,
    publisher_policy: ReceiptPublisherPolicy,
    component_digest: str,
    token_reader: Callable[[str | Path], str] | None = None,
    publisher_factory: Callable[..., Any] = GitHubReceiptCommentPublisher,
    confirm_grant: Callable[[dict[str, Any]], bool] = confirm_grant_interactively,
    requested_ttl_seconds: int | None = None,
    timeout_seconds: int = 10,
    snapshot_runner: Callable[..., Any] = snapshot_pinned_pr,
    readback_runner: Callable[..., ReceiptReadbackResult] = readback_receipt,
) -> ReceiptPublishConsumerResult:
    """Publish one receipt under a separate, one-use local grant.

    The default policy is disabled. Even when enabled, the operation requires
    a fresh local terminal confirmation. The publisher token path is derived
    from the trusted HOME, never from request data. Initial PR/receipt preflight is GET-only;
    after the durable claim, both PR identity and receipt absence are checked
    again before the token is read. The token is used for exactly one fixed-endpoint
    POST. A bounded anonymous GET read-back reconciles both
    successful and ambiguous POST outcomes. No retry or label operation exists.
    """
    number = 0
    request_id = ""
    run_id: str | None = None
    post_result: ReceiptPostResult | None = None
    readback_after: ReceiptReadbackResult | None = None
    publisher: Any | None = None
    token: str | None = None
    lease: PrClusterLockLease | None = None
    post_attempted = False

    try:
        # Freeze caller-owned mappings before validation, preview or network use.
        request = deepcopy(request)
        receipt = deepcopy(receipt)
        _validate_document(request, request_validator, "request")
        _validate_document(receipt, receipt_validator, "receipt")
        request_id = request.get("request_id")
        pull = request.get("pull_request")
        if not isinstance(request_id, str) or not isinstance(pull, dict):
            raise ReceiptPublishConsumerError("request identity is incomplete")
        number = pull.get("number")
        base = pull.get("base")
        head = pull.get("head")
        if type(number) is not int or number < 1 or not isinstance(base, dict) or not isinstance(head, dict):
            raise ReceiptPublishConsumerError("pinned PR identity is invalid")
        if request.get("repository") != _REPOSITORY or request.get("repository_id") != _REPOSITORY_ID:
            raise ReceiptPublishConsumerError("request repository is outside the local allowlist")
        if (
            not isinstance(base.get("sha"), str) or not re.fullmatch(r"[0-9a-f]{40}", base["sha"])
            or not isinstance(head.get("sha"), str) or not re.fullmatch(r"[0-9a-f]{40}", head["sha"])
        ):
            raise ReceiptPublishConsumerError("pinned PR SHAs are invalid")
        if not isinstance(grant_ledger, RunGrantLedger) or not isinstance(grant_policy, GrantPolicy):
            raise ReceiptPublishConsumerError("trusted local grant ledger and policy are required")
        if Path(grant_ledger.home).expanduser() != Path(home).expanduser():
            raise ReceiptPublishConsumerError("grant ledger belongs to a different HOME")
        if (
            not callable(confirm_grant)
            or (token_reader is not None and not callable(token_reader))
            or not callable(publisher_factory)
        ):
            raise ReceiptPublishConsumerError("trusted local publisher callbacks are invalid")
        if not isinstance(component_digest, str) or not _SHA256_RE.fullmatch(component_digest):
            raise ReceiptPublishConsumerError("publisher component digest is invalid")
        if request.get("operation_ids") not in (
            [PREPARE_OPERATION_ID],
            [PREPARE_OPERATION_ID, AUDIT_OPERATION_ID],
            [SNAPSHOT_OPERATION_ID, PREPARE_OPERATION_ID],
            [SNAPSHOT_OPERATION_ID, PREPARE_OPERATION_ID, AUDIT_OPERATION_ID],
        ):
            raise ReceiptPublishConsumerError("receipt must describe the completed snapshot/prepare/audit cluster in canonical order")
        if type(timeout_seconds) is not int or not 1 <= timeout_seconds <= 30:
            raise ReceiptPublishConsumerError("publisher timeout must be in 1..30 seconds")
        if not isinstance(publisher_policy, ReceiptPublisherPolicy):
            raise ReceiptPublishConsumerError("trusted local receipt publisher policy is required")
        if not callable(getattr(snapshot_client, "get_pinned_pr", None)):
            raise ReceiptPublishConsumerError("anonymous pinned-PR snapshot client is invalid")
        publisher_policy.validate()
        if publisher_policy.allow_receipt_post is not True:
            return _result(
                status="blocked", number=number, request_id=request_id,
                reason="receipt publication is disabled by the trusted local publisher policy",
            )
        if publisher_policy.owner_accepted_repo_wide_issues_write is not True:
            return _result(
                status="blocked", number=number, request_id=request_id,
                reason="repo-wide Issues: write risk has not been accepted by local policy",
            )
        if getattr(snapshot_client, "token", None) is not None:
            raise ReceiptPublishConsumerError("PR snapshot preflight client must be anonymous")
        if not isinstance(readback_client, GitHubReceiptReadbackClient):
            raise ReceiptPublishConsumerError("receipt read-back client is invalid")
        if readback_client.repository != _REPOSITORY or getattr(readback_client, "token", None) is not None:
            raise ReceiptPublishConsumerError("receipt read-back client must be anonymous and locally pinned")

        # Validate and size-bound the exact comment before any grant or credential read.
        serialize_receipt_comment(
            request, receipt,
            request_validator=request_validator,
            receipt_validator=receipt_validator,
        )
        receipt_digest = _canonical_digest(receipt)
        effective_component_digest = hashlib.sha256(
            json.dumps({
                "component_digest": component_digest,
                "receipt_digest": receipt_digest,
                "publisher_policy_version": publisher_policy.version,
                "publisher_policy_digest": publisher_policy.digest,
                "allow_receipt_post": publisher_policy.allow_receipt_post,
                "owner_accepted_repo_wide_issues_write": publisher_policy.owner_accepted_repo_wide_issues_write,
            }, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False).encode("utf-8")
        ).hexdigest()

        with pr_cluster_session_lock(home) as active_lease:
            lease = active_lease
            lease.assert_active(home)
            grant_ledger.initialize(lock_lease=lease)
            grant_ledger.recover_abandoned_runs(lock_lease=lease)

            snapshot = snapshot_runner(
                client=snapshot_client,
                number=number,
                repository_id=_REPOSITORY_ID,
                expected_base_sha=base["sha"],
                expected_head_sha=head["sha"],
                allowed_base_refs=("main",),
            )
            if not _snapshot_matches(snapshot, number=number, base=base, head=head):
                raise ReceiptPublishConsumerError("live PR snapshot did not match the pinned request")
            initial_readback = readback_runner(
                client=readback_client,
                owner="FrancescoCognome",
                repo="termoose",
                number=number,
                request=request,
                request_validator=request_validator,
                receipt_validator=receipt_validator,
            )
            if not _valid_readback(initial_readback, number=number, request_id=request_id):
                return _result(
                    status="blocked", number=number, request_id=request_id,
                    reason="initial receipt read-back returned an invalid or mismatched result",
                )
            if initial_readback.status == "found":
                if _same_receipt(initial_readback.receipt, receipt):
                    return _result(
                        status="already_published", number=number, request_id=request_id,
                        readback_status="found",
                        reason="the exact receipt already exists; no POST was issued",
                    )
                return _result(
                    status="conflict", number=number, request_id=request_id,
                    readback_status="conflict",
                    reason="a receipt marker exists but its contents differ from the requested receipt",
                )
            if initial_readback.status != "missing":
                return _result(
                    status="blocked", number=number, request_id=request_id,
                    readback_status=initial_readback.status,
                    reason="initial receipt reconciliation was not complete and missing",
                )

            grant_request = deepcopy(request)
            grant_request["operation_ids"] = [PUBLISH_OPERATION_ID]
            _validate_document(grant_request, request_validator, "local publisher grant request")
            preview = preview_grant(
                grant_request,
                policy=grant_policy,
                component_digest=effective_component_digest,
                requested_ttl_seconds=requested_ttl_seconds,
                artifact_digest=receipt_digest,
            )
            lease.assert_active(home)
            approved_digest = preview["summary_digest"]
            if confirm_grant(deepcopy(preview)) is not True:
                return _result(
                    status="blocked", number=number, request_id=request_id,
                    readback_status="missing",
                    reason="local operator did not confirm the receipt publication preview",
                )
            lease.assert_active(home)
            grant_id = grant_ledger.issue_grant(
                grant_request,
                policy=grant_policy,
                component_digest=effective_component_digest,
                requested_ttl_seconds=requested_ttl_seconds,
                artifact_digest=receipt_digest,
                confirmed=True,
                confirmation_digest=approved_digest,
                lock_lease=lease,
            )
            run_id = grant_ledger.claim_run(
                grant_id,
                grant_request,
                policy=grant_policy,
                component_digest=effective_component_digest,
                lock_lease=lease,
            )

            # Recheck receipt absence first, then recheck the pinned PR as the
            # final network preflight immediately before reading the token.
            try:
                fresh_readback = readback_runner(
                    client=readback_client,
                    owner="FrancescoCognome",
                    repo="termoose",
                    number=number,
                    request=request,
                    request_validator=request_validator,
                    receipt_validator=receipt_validator,
                )
                if not _valid_readback(fresh_readback, number=number, request_id=request_id):
                    raise ReceiptPublishConsumerError("post-claim receipt read-back identity is invalid")
                if fresh_readback.status not in {"found", "missing"}:
                    grant_ledger.record_stage_outcome(
                        run_id, PUBLISH_OPERATION_ID, "blocked",
                        result_digest=_canonical_digest({"status": "blocked", "stage": "post-claim-receipt-readback"}),
                        lock_lease=lease,
                    )
                    return _result(
                        status="blocked", number=number, request_id=request_id, run_id=run_id,
                        readback_status=fresh_readback.status,
                        reason="post-claim receipt reconciliation was not complete and missing; no POST was issued",
                    )
                fresh_snapshot = snapshot_runner(
                    client=snapshot_client,
                    number=number,
                    repository_id=_REPOSITORY_ID,
                    expected_base_sha=base["sha"],
                    expected_head_sha=head["sha"],
                    allowed_base_refs=("main",),
                )
                if not _snapshot_matches(fresh_snapshot, number=number, base=base, head=head):
                    grant_ledger.record_stage_outcome(
                        run_id, PUBLISH_OPERATION_ID, "blocked",
                        result_digest=_canonical_digest({"status": "blocked", "stage": "post-claim-pr-snapshot"}),
                        lock_lease=lease,
                    )
                    return _result(
                        status="blocked", number=number, request_id=request_id, run_id=run_id,
                        readback_status=fresh_readback.status,
                        reason="the PR changed after confirmation; no publisher credential was read and no POST was attempted",
                    )
                if fresh_readback.status == "found":
                    if _same_receipt(fresh_readback.receipt, receipt):
                        grant_ledger.record_stage_outcome(
                            run_id, PUBLISH_OPERATION_ID, "succeeded",
                            result_digest=_canonical_digest({"status": "already-published", "receipt_id": receipt.get("receipt_id")}),
                            lock_lease=lease,
                        )
                        return _result(
                            status="already_published", number=number, request_id=request_id, run_id=run_id,
                            readback_status="found",
                            reason="the exact receipt appeared after confirmation; no POST was issued",
                        )
                    grant_ledger.record_stage_outcome(
                        run_id, PUBLISH_OPERATION_ID, "blocked",
                        result_digest=_canonical_digest({"status": "blocked", "stage": "post-claim-receipt-conflict"}),
                        lock_lease=lease,
                    )
                    return _result(
                        status="conflict", number=number, request_id=request_id, run_id=run_id,
                        readback_status="conflict",
                        reason="a conflicting receipt appeared after confirmation; no POST was issued",
                    )
            except Exception:
                grant_ledger.record_stage_outcome(
                    run_id, PUBLISH_OPERATION_ID, "blocked",
                    result_digest=_canonical_digest({"status": "blocked", "stage": "post-claim-preflight"}),
                    lock_lease=lease,
                )
                return _result(
                    status="blocked", number=number, request_id=request_id, run_id=run_id,
                    reason="post-claim preflight failed; no publisher credential was read and no POST was attempted",
                )

            try:
                lease.assert_active(home)
                token_path = (
                    Path(home).expanduser()
                    / ".config" / "termoose" / "github-pr-publisher.token"
                )
                token = (
                    read_dedicated_token(token_path, home=home)
                    if token_reader is None else token_reader(token_path)
                )
                if not isinstance(token, str) or not token:
                    raise ReceiptPublishConsumerError("publisher token reader returned an invalid credential")
                publisher = publisher_factory(
                    owner="FrancescoCognome",
                    repo="termoose",
                    token=token,
                    timeout_seconds=timeout_seconds,
                )
                if (
                    not callable(getattr(publisher, "post_receipt", None))
                    or not callable(getattr(publisher, "discard_credentials", None))
                ):
                    raise ReceiptPublishConsumerError("publisher client does not expose the fixed one-shot receipt contract")
                lease.assert_active(home)
            except Exception:
                token = None
                run_status = grant_ledger.record_stage_outcome(
                    run_id, PUBLISH_OPERATION_ID, "failed",
                    result_digest=_canonical_digest({"status": "failed", "stage": "credential-load"}),
                    lock_lease=lease,
                )
                return _result(
                    status="failed", number=number, request_id=request_id, run_id=run_id,
                    readback_status="missing",
                    reason="publisher credential could not be loaded safely; no POST was attempted",
                )
            finally:
                # The publisher client owns the only retained token reference.
                token = None

            lease.assert_active(home)
            post_attempted = True
            try:
                post_result = publisher.post_receipt(
                    request=request,
                    receipt=receipt,
                    request_validator=request_validator,
                    receipt_validator=receipt_validator,
                )
            except Exception:
                post_result = ReceiptPostResult(
                    schema="TAB-pr-receipt-publish-v1",
                    operation_id=PUBLISH_OPERATION_ID,
                    status="uncertain",
                    pull_request_number=number,
                    http_status=None,
                    comment_url=None,
                    reason="publisher POST raised an unexpected error; outcome is ambiguous",
                )
            finally:
                discard = getattr(publisher, "discard_credentials", None)
                if callable(discard):
                    try:
                        discard()
                    except Exception:
                        pass
                publisher = None

            try:
                readback_after = readback_runner(
                    client=readback_client,
                    owner="FrancescoCognome",
                    repo="termoose",
                    number=number,
                    request=request,
                    request_validator=request_validator,
                    receipt_validator=receipt_validator,
                )
            except Exception:
                readback_after = _blocked_readback(
                    "post-publication read-back failed",
                    number=number,
                    request_id=request_id,
                )

            if (
                not isinstance(post_result, ReceiptPostResult)
                or post_result.schema != "TAB-pr-receipt-publish-v1"
                or post_result.operation_id != PUBLISH_OPERATION_ID
                or post_result.pull_request_number != number
                or post_result.status not in {"accepted", "rejected", "uncertain"}
            ):
                post_result = ReceiptPostResult(
                    schema="TAB-pr-receipt-publish-v1",
                    operation_id=PUBLISH_OPERATION_ID,
                    status="uncertain",
                    pull_request_number=number,
                    http_status=None,
                    comment_url=None,
                    reason="publisher returned an invalid result; outcome is ambiguous",
                )
            if not _valid_readback(readback_after, number=number, request_id=request_id):
                readback_after = _blocked_readback(
                    "post-publication read-back returned an invalid or mismatched result",
                    number=number,
                    request_id=request_id,
                )
            exact_found = (
                readback_after.status == "found"
                and _same_receipt(readback_after.receipt, receipt)
            )
            if exact_found:
                stage_status = "succeeded"
                result_status = "published"
            elif post_result.status == "rejected":
                stage_status = "failed"
                result_status = "failed"
            else:
                stage_status = "in_doubt"
                result_status = "in_doubt"

            run_status = grant_ledger.record_stage_outcome(
                run_id,
                PUBLISH_OPERATION_ID,
                stage_status,
                result_digest=_canonical_digest({
                    "post_status": post_result.status,
                    "readback_status": readback_after.status,
                    "stage_status": stage_status,
                    "receipt_id": receipt.get("receipt_id"),
                }),
                lock_lease=lease,
            )
            return _result(
                status=result_status,
                number=number,
                request_id=request_id,
                run_id=run_id,
                post_status=post_result.status,
                readback_status=readback_after.status,
                comment_url=post_result.comment_url if exact_found else None,
                github_mutations="one-comment-post" if post_result.status in {"accepted", "uncertain"} else "none-or-rejected",
                reason=(
                    "receipt POST was read back and matched the exact local receipt"
                    if exact_found else
                    "receipt POST was definitively rejected and no exact receipt was confirmed; no retry was attempted"
                    if result_status == "failed" else
                    "receipt publication outcome is ambiguous; no retry was attempted"
                ),
            )
    except Exception:
        return _result(
            status="blocked",
            number=number,
            request_id=request_id,
            run_id=run_id,
            post_status=post_result.status if post_result is not None else None,
            readback_status=readback_after.status if readback_after is not None else None,
            github_mutations="one-comment-post-may-have-been-attempted" if post_attempted else "none",
            reason="receipt publication blocked by local validation, policy, grant or transport error",
        )
    finally:
        if publisher is not None:
            discard = getattr(publisher, "discard_credentials", None)
            if callable(discard):
                try:
                    discard()
                except Exception:
                    pass
        token = None
