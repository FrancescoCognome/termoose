"""One-shot foreground local CLI for the TAB PR-cluster workflow.

V1-A pinned prepare + trusted read-only audit is the default. With explicit
paired flags, the same local invocation may then call the separate receipt-only
V1-B consumer, which retains its own session-bound grant and TTY preview.

The CLI is a local foreground dispatcher entrypoint for fixed PR-cluster
workflows. It is not a background poller, label lifecycle or remote capability. It never routes through the legacy
``pr_verifier_cli --publish-report`` combined publisher path. V1-B remains
default-disabled; two separately authorized one-shot uses were exercised on
Termux on 28 December 2026: fixture PR #311 and documentation PR #323. Each
used one publisher-token read and one comment POST, later reconciled with
GET-only without retry. Both authorizations are consumed; the publisher remains
default-disabled and no further PAT use is authorized.
"""
from __future__ import annotations

import argparse
from dataclasses import asdict
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import uuid

from jsonschema import Draft202012Validator, FormatChecker

from .pr_cluster_audit_stage import OPERATION_ID as AUDIT_OPERATION_ID
from .pr_cluster_consumer import PrClusterConsumerError, PrClusterConsumerResult
from .pr_cluster_dispatcher import (
    PrClusterDispatchError,
    dispatch_local_pr_cluster_audit,
    dispatch_local_receipt_publish,
)
from .pr_cluster_grant import GrantLedgerError, GrantPolicy, RunGrantLedger
from .pr_cluster_prepare import OPERATION_ID as PREPARE_OPERATION_ID
from .pr_cluster_publish_consumer import (
    ReceiptPublishConsumerError,
    ReceiptPublishConsumerResult,
    ReceiptPublisherPolicy,
)
from .pr_cluster_receipt_readback import GitHubReceiptReadbackClient
from .pr_queue import GitHubPrQueueClient, PrQueueError

_REPOSITORY_ID = 1473002773
_REPOSITORY = "FrancescoCognome/termoose"
_OWNER = "FrancescoCognome"
_REPO = "termoose"
_TRUSTED_AUDITOR_VERSIONS = (
    "2026.12.13-r3.5.3",
    "2026.12.14-r3.5.4",
    "2026.12.28-r3.5.5",
)
_DEFAULT_AUDITOR_VERSION = "2026.12.14-r3.5.4"
_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
_GRANT_POLICY_VERSION = "tab-audit-cluster-policy-v1"
_GRANT_POLICY_DEFAULT_TTL_SECONDS = 1200
_GRANT_POLICY_MAX_TTL_SECONDS = 7200
_RECEIPT_PUBLISHER_POLICY_VERSION = "tab-receipt-publisher-policy-v1"
_RECEIPT_PUBLISH_GRANT_POLICY_VERSION = "tab-receipt-publish-grant-policy-v1"
_CONTRACTS_ROOT = Path(__file__).resolve().parents[2] / "packages" / "contracts" / "v1"
_OPERATION_IDS = (PREPARE_OPERATION_ID, AUDIT_OPERATION_ID)


class PrClusterAuditCliError(RuntimeError):
    """The local invocation or the fixed local configuration is invalid."""


def _fixed_grant_policy() -> GrantPolicy:
    """The fixed local grant policy for the audit-only cluster."""
    digest_input = json.dumps(
        {
            "version": _GRANT_POLICY_VERSION,
            "default_ttl_seconds": _GRANT_POLICY_DEFAULT_TTL_SECONDS,
            "max_ttl_seconds": _GRANT_POLICY_MAX_TTL_SECONDS,
        },
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return GrantPolicy(
        _GRANT_POLICY_VERSION,
        hashlib.sha256(digest_input).hexdigest(),
        _GRANT_POLICY_DEFAULT_TTL_SECONDS,
        _GRANT_POLICY_MAX_TTL_SECONDS,
    )


def _fixed_component_digest(
    fetch_auth_mode: str = "token", report_persistence: str = "private"
) -> str:
    """Digest fixed trusted components and both locally selected execution modes."""
    if fetch_auth_mode not in {"token", "anonymous"}:
        raise PrClusterAuditCliError("fetch authentication mode is invalid")
    if (not isinstance(report_persistence, str)
            or report_persistence not in {"private", "disabled"}):
        raise PrClusterAuditCliError("report persistence selection is invalid")
    payload_data = {
        "repository": _REPOSITORY,
        "repository_id": _REPOSITORY_ID,
        "operation_ids": list(_OPERATION_IDS),
        "grant_policy_version": _GRANT_POLICY_VERSION,
        "contract_version": "1.0",
        "audit_report_persistence": (
            "private-home-store-v1" if report_persistence == "private"
            else "disabled-local-only-v1"
        ),
        "report_persistence_selection": "local-mode-v1",
    }
    # The report-persistence selection is bound into every V1-A grant;
    # anonymous fetch remains a distinct, digest-bound configuration.
    if fetch_auth_mode == "anonymous":
        payload_data["fetch_auth_mode"] = "anonymous"
    payload = json.dumps(
        payload_data,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _fixed_receipt_publish_grant_policy() -> GrantPolicy:
    """Distinct session-bound grant policy for the receipt POST operation."""
    payload = {
        "version": _RECEIPT_PUBLISH_GRANT_POLICY_VERSION,
        "default_ttl_seconds": _GRANT_POLICY_DEFAULT_TTL_SECONDS,
        "max_ttl_seconds": _GRANT_POLICY_MAX_TTL_SECONDS,
    }
    canonical = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), allow_nan=False,
    ).encode("utf-8")
    digest = hashlib.sha256(canonical).hexdigest()
    return GrantPolicy(
        _RECEIPT_PUBLISH_GRANT_POLICY_VERSION, digest,
        _GRANT_POLICY_DEFAULT_TTL_SECONDS, _GRANT_POLICY_MAX_TTL_SECONDS,
    )


def _fixed_receipt_publisher_policy() -> ReceiptPublisherPolicy:
    """Explicit one-invocation opt-in for the repo-wide Issues: write risk."""
    payload = {
        "version": _RECEIPT_PUBLISHER_POLICY_VERSION,
        "allow_receipt_post": True,
        "owner_accepted_repo_wide_issues_write": True,
    }
    digest = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    ).hexdigest()
    return ReceiptPublisherPolicy(
        version=_RECEIPT_PUBLISHER_POLICY_VERSION, digest=digest,
        allow_receipt_post=True, owner_accepted_repo_wide_issues_write=True,
    )


def _validate_publisher_result(
    result: ReceiptPublishConsumerResult,
    *,
    request: dict[str, object],
    pull_request_number: int,
) -> None:
    """Reject any publisher result outside the fixed receipt-only contract."""
    if (
        result.schema != "TAB-pr-receipt-publish-consumer-v1"
        or result.operation_id != "tab.pr.publish_receipt.v1"
        or result.repository != _REPOSITORY
        or result.pull_request_number != pull_request_number
        or result.request_id != request.get("request_id")
        or result.status not in {
            "published", "already_published", "blocked", "conflict", "failed", "in_doubt",
        }
        or result.github_mutations not in {
            "none", "one-comment-post", "none-or-rejected",
            "one-comment-post-may-have-been-attempted",
        }
        or result.label_operations != "none"
    ):
        raise PrClusterAuditCliError("publisher result does not match the fixed receipt-only contract")
    if result.status == "published" and (
        result.readback_status != "found"
        or result.comment_url is None
        or result.github_mutations != "one-comment-post"
    ):
        raise PrClusterAuditCliError(
            "published result lacks exact receipt read-back evidence"
        )
    if result.status == "already_published" and (
        result.readback_status != "found" or result.github_mutations != "none"
    ):
        raise PrClusterAuditCliError(
            "already-published result lacks read-only receipt evidence"
        )


def _load_contract_validator(stem: str) -> Draft202012Validator:
    schema_path = _CONTRACTS_ROOT / f"{stem}-v1.schema.json"
    try:
        schema = json.loads(schema_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise PrClusterAuditCliError("local contract schema could not be loaded") from None
    return Draft202012Validator(schema, format_checker=FormatChecker())


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _build_request(
    *,
    number: int,
    head_ref: str,
    base_sha: str,
    head_sha: str,
) -> dict[str, object]:
    return {
        "contract": "tab.pr-cluster-request",
        "contract_version": "1.0",
        "request_id": str(uuid.uuid4()),
        "requested_at": _now_iso(),
        "repository": _REPOSITORY,
        "repository_id": _REPOSITORY_ID,
        "pull_request": {
            "number": number,
            "base": {"ref": "main", "sha": base_sha},
            "head": {"ref": head_ref, "sha": head_sha},
        },
        "operation_ids": list(_OPERATION_IDS),
    }


def build_parser() -> argparse.ArgumentParser:
    """Fixed local argument surface: optional receipt-only publish, no dispatch or remote command."""
    parser = argparse.ArgumentParser(
        description=(
            "One-shot TAB PR-cluster run: V1-A pinned prepare + trusted read-only audit "
            "is the default; optional receipt-only V1-B uses a separate local grant. "
            "No dispatch, polling or remote command execution."
        )
    )
    parser.add_argument("--repository", required=True, help="allowlisted owner/name")
    parser.add_argument(
        "--pr-number",
        type=int,
        default=None,
        help="one explicitly selected pull request number (omit with --discover-ready)",
    )
    parser.add_argument(
        "--discover-ready",
        action="store_true",
        help="discover exactly one tab:ready PR using anonymous bounded GETs; still requires the normal local TTY grant",
    )
    parser.add_argument(
        "--expected-head-ref",
        default=None,
        help="complete expected PR head branch (for example feat/my-branch)",
    )
    parser.add_argument(
        "--expected-base-sha",
        default=None,
        help="complete expected base commit SHA",
    )
    parser.add_argument(
        "--expected-head-sha",
        default=None,
        help="complete expected head commit SHA",
    )
    auth_group = parser.add_mutually_exclusive_group(required=True)
    auth_group.add_argument(
        "--token-file",
        type=Path,
        help="private READ fine-grained PAT file for the trusted Git fetch only",
    )
    auth_group.add_argument(
        "--anonymous-fetch",
        action="store_true",
        help="fetch the public allowlisted repository without credentials or authenticated fallback",
    )
    parser.add_argument(
        "--auditor-version",
        choices=_TRUSTED_AUDITOR_VERSIONS,
        default=_DEFAULT_AUDITOR_VERSION,
        help="trusted auditor release under ~/.local/opt/termoose-auditor",
    )
    parser.add_argument(
        "--no-report-persistence",
        action="store_true",
        help="opt in to a trusted audit without saving the full report; this mode is bound into the local grant",
    )
    parser.add_argument(
        "--publish-receipt",
        action="store_true",
        help="after a completed audit, invoke the separate one-comment receipt publisher with its own local grant",
    )
    parser.add_argument(
        "--accept-repo-wide-issues-write",
        action="store_true",
        help="explicitly accept that the publisher PAT has repository-wide Issues: write permission",
    )
    parser.add_argument("--api-timeout-seconds", type=int, default=10)
    return parser


def main(
    argv: list[str] | None = None,
    *,
    consumer_runner=dispatch_local_pr_cluster_audit,
    emit=print,
    publisher_runner=dispatch_local_receipt_publish,
) -> int:
    """Run one explicit audit and, only when requested, a separate receipt-only publish."""
    args = build_parser().parse_args(argv)

    try:
        if args.repository != _REPOSITORY:
            raise PrClusterAuditCliError("repository is not in the local allowlist")
        if type(args.api_timeout_seconds) is not int or not 1 <= args.api_timeout_seconds <= 30:
            raise PrClusterAuditCliError("api-timeout-seconds must be in 1..30")
        if args.publish_receipt != args.accept_repo_wide_issues_write:
            raise PrClusterAuditCliError(
                "--publish-receipt and --accept-repo-wide-issues-write must be supplied together"
            )
        if args.publish_receipt and not args.anonymous_fetch:
            raise PrClusterAuditCliError(
                "--publish-receipt requires --anonymous-fetch so the publisher credential "
                "is never reused for the V1-A read/fetch stage"
            )
        if args.publish_receipt and not callable(publisher_runner):
            raise PrClusterAuditCliError("trusted local receipt publisher is required")
        selection_mode = "explicit-pinned"
        if args.discover_ready:
            if (not args.anonymous_fetch or args.token_file is not None
                    or any(value is not None for value in (
                        args.pr_number, args.expected_head_ref,
                        args.expected_base_sha, args.expected_head_sha,
                    ))):
                raise PrClusterAuditCliError(
                    "--discover-ready requires anonymous fetch and no explicit PR pins; optional publishing still requires its separate flag pair and local grant"
                )
            discovery_client = GitHubPrQueueClient(
                owner=_OWNER, repo=_REPO, timeout_seconds=args.api_timeout_seconds,
            )
            discovery = discovery_client.list_ready_anonymous(repository_id=_REPOSITORY_ID)
            if discovery.truncated:
                raise PrClusterAuditCliError(
                    "anonymous PR discovery is incomplete or has more than four candidates; select one PR explicitly"
                )
            if len(discovery.candidates) != 1:
                raise PrClusterAuditCliError(
                    "anonymous PR discovery requires exactly one eligible tab:ready PR"
                )
            candidate = discovery.candidates[0]
            args.pr_number = candidate.number
            args.expected_head_ref = candidate.head_ref
            args.expected_base_sha = candidate.base_sha
            args.expected_head_sha = candidate.head_sha
            selection_mode = "anonymous-ready-pr-discovery"
        else:
            if (type(args.pr_number) is not int or args.pr_number < 1
                    or not isinstance(args.expected_head_ref, str) or not args.expected_head_ref
                    or not isinstance(args.expected_base_sha, str)
                    or not isinstance(args.expected_head_sha, str)):
                raise PrClusterAuditCliError(
                    "explicit mode requires PR number, expected head ref, base SHA and head SHA"
                )
        if args.publish_receipt:
            print(
                "ATTENZIONE: il publisher può eseguire un solo POST di commento sulla PR selezionata "
                "usando un PAT con permesso repo-wide Issues: write. Il codice non restringe lo scope "
                "del PAT. È previsto un secondo preview e grant TTY separato; nessuna label viene modificata.",
                file=sys.stderr,
            )
        if not _SHA_RE.fullmatch(args.expected_base_sha or ""):
            raise PrClusterAuditCliError("expected-base-sha must be a complete lowercase Git SHA")
        if not _SHA_RE.fullmatch(args.expected_head_sha or ""):
            raise PrClusterAuditCliError("expected-head-sha must be a complete lowercase Git SHA")

        home = Path(os.environ.get("HOME", "")).expanduser()
        if not home.is_absolute():
            raise PrClusterAuditCliError("HOME must be absolute")
        fetch_auth_mode = "anonymous" if args.anonymous_fetch else "token"
        report_persistence = "disabled" if args.no_report_persistence else "private"
        token_file = Path(args.token_file).expanduser() if args.token_file is not None else None
        if token_file is not None and not token_file.is_absolute():
            raise PrClusterAuditCliError("token file must be an absolute path")
        trusted_auditor_root = home / ".local" / "opt" / "termoose-auditor" / args.auditor_version

        request_validator = _load_contract_validator("tab-pr-cluster-request")
        receipt_validator = _load_contract_validator("tab-pr-cluster-receipt")
        request = _build_request(
            number=args.pr_number,
            head_ref=args.expected_head_ref,
            base_sha=args.expected_base_sha,
            head_sha=args.expected_head_sha,
        )
        try:
            request_validator.validate(request)
        except Exception:
            raise PrClusterAuditCliError(
                "built request does not match the local tab.pr-cluster-request v1 schema"
            ) from None

        ledger = RunGrantLedger(home)
        client = GitHubPrQueueClient(
            owner=_OWNER,
            repo=_REPO,
            timeout_seconds=args.api_timeout_seconds,
        )
        result = consumer_runner(
            request,
            home=home,
            owner=_OWNER,
            repo=_REPO,
            repository_id=_REPOSITORY_ID,
            client=client,
            trusted_auditor_root=trusted_auditor_root,
            token_file=token_file,
            receipt_id=str(uuid.uuid4()),
            reported_at=_now_iso(),
            request_validator=request_validator,
            receipt_validator=receipt_validator,
            grant_ledger=ledger,
            grant_policy=_fixed_grant_policy(),
            component_digest=_fixed_component_digest(fetch_auth_mode, report_persistence),
            fetch_auth_mode=fetch_auth_mode,
            report_persistence=report_persistence,
        )
        if not isinstance(result, PrClusterConsumerResult):
            raise PrClusterAuditCliError("consumer returned an invalid result type")
        publication: str | dict[str, object] = "not-performed"
        publisher_state = "not-invoked"
        final_status = result.status
        final_reason = result.reason
        if args.publish_receipt:
            if (
                result.status != "completed"
                or not isinstance(result.receipt, dict)
                or result.receipt.get("status") != "completed"
            ):
                publication = {"status": "not-performed", "reason": "audit did not produce a completed receipt"}
            else:
                publication_result = publisher_runner(
                    request=request, receipt=result.receipt, home=home,
                    snapshot_client=GitHubPrQueueClient(
                        owner=_OWNER, repo=_REPO,
                        timeout_seconds=args.api_timeout_seconds,
                    ),
                    readback_client=GitHubReceiptReadbackClient(
                        owner=_OWNER, repo=_REPO,
                        timeout_seconds=args.api_timeout_seconds,
                    ),
                    request_validator=request_validator, receipt_validator=receipt_validator,
                    grant_ledger=ledger, grant_policy=_fixed_receipt_publish_grant_policy(),
                    publisher_policy=_fixed_receipt_publisher_policy(),
                    component_digest=_fixed_component_digest(fetch_auth_mode),
                    timeout_seconds=args.api_timeout_seconds,
                )
                if not isinstance(publication_result, ReceiptPublishConsumerResult):
                    raise PrClusterAuditCliError("publisher returned an invalid result type")
                _validate_publisher_result(
                    publication_result,
                    request=request,
                    pull_request_number=args.pr_number,
                )
                publication = asdict(publication_result)
                publisher_state = publication_result.status
                final_status = (
                    "completed"
                    if publication_result.status in {"published", "already_published"}
                    else publication_result.status
                )
                if final_status != "completed":
                    final_reason = publication_result.reason
        audit_output = None
        if result.audit_result is not None:
            audit_output = asdict(result.audit_result)
            if report_persistence == "disabled":
                audit_output.pop("report_id", None)
            else:
                audit_output.pop("finding_summaries", None)
                audit_output.pop("finding_summaries_truncated", None)
            audit_output["report_persistence"] = report_persistence
        output = {
            "status": final_status,
            "selection": selection_mode,
            "audit_status": result.status,
            "reason": final_reason,
            "report_persistence": report_persistence,
            "receipt": result.receipt,
            "prepare": asdict(result.prepare_result) if result.prepare_result is not None else None,
            "audit": audit_output,
            "publication": publication,
            "publisher": publisher_state,
            "label_operations": "none",
            "polling": "not-started",
            "dispatch": "none",
            "goose": "not-invoked",
        }
        emit(json.dumps(output, ensure_ascii=False, sort_keys=True, indent=2))
        return 0 if final_status == "completed" else 1
    except (
        PrClusterAuditCliError,
        PrClusterConsumerError,
        PrClusterDispatchError,
        PrQueueError,
        ReceiptPublishConsumerError,
        GrantLedgerError,
        OSError,
    ) as exc:
        print(f"TAB ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
