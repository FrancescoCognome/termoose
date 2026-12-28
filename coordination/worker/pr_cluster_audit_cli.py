"""One-shot foreground local CLI for the audit-only TAB PR cluster (V1-A).

This is the minimal trusted local entrypoint identified in issue #255: it
loads fixed local configuration, accepts only an explicitly selected PR plus
exact base/head identity, builds and validates the canonical request, invokes
the existing ``run_audit_only_cluster()`` consumer directly, and prints only
the sanitized result/receipt. It is manual, foreground and one-shot. It adds
no new check: every security property remains in the consumer and its stages.
It is not a dispatcher, poller, queue intake, publisher, label operation or
remote capability, and it never routes through the legacy
``pr_verifier_cli --publish-report`` combined publisher path. Receipt
publication (V1-B) stays a separate, default-disabled capability pending the
owner's repo-wide ``Issues: write`` live-use decision.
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
from .pr_cluster_consumer import (
    PrClusterConsumerError,
    PrClusterConsumerResult,
    run_audit_only_cluster,
)
from .pr_cluster_grant import GrantLedgerError, GrantPolicy, RunGrantLedger
from .pr_cluster_prepare import OPERATION_ID as PREPARE_OPERATION_ID
from .pr_queue import GitHubPrQueueClient

_REPOSITORY_ID = 1473002773
_REPOSITORY = "FrancescoCognome/termoose"
_OWNER = "FrancescoCognome"
_REPO = "termoose"
_TRUSTED_AUDITOR_VERSIONS = ("2026.12.13-r3.5.3", "2026.12.14-r3.5.4")
_DEFAULT_AUDITOR_VERSION = "2026.12.14-r3.5.4"
_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
_GRANT_POLICY_VERSION = "tab-audit-cluster-policy-v1"
_GRANT_POLICY_DEFAULT_TTL_SECONDS = 1200
_GRANT_POLICY_MAX_TTL_SECONDS = 7200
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
    """The fixed argument surface; no publisher, dispatch or remote-command flag exists."""
    parser = argparse.ArgumentParser(
        description=(
            "One-shot TAB PR-cluster audit run (V1-A): pinned PR prepare + trusted "
            "read-only audit under one session-bound local grant; prints only the "
            "sanitized result/receipt; no dispatch, polling or publication"
        )
    )
    parser.add_argument("--repository", required=True, help="allowlisted owner/name")
    parser.add_argument(
        "--pr-number",
        type=int,
        required=True,
        help="one explicitly selected pull request number",
    )
    parser.add_argument(
        "--expected-head-ref",
        required=True,
        help="complete expected PR head branch (for example feat/my-branch)",
    )
    parser.add_argument(
        "--expected-base-sha",
        required=True,
        help="complete expected base commit SHA",
    )
    parser.add_argument(
        "--expected-head-sha",
        required=True,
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
    parser.add_argument("--api-timeout-seconds", type=int, default=10)
    return parser


def main(
    argv: list[str] | None = None,
    *,
    consumer_runner=run_audit_only_cluster,
    emit=print,
) -> int:
    """Run one explicit audit-only cluster invocation; never dispatch or publish."""
    args = build_parser().parse_args(argv)

    try:
        if args.repository != _REPOSITORY:
            raise PrClusterAuditCliError("repository is not in the local allowlist")
        if type(args.pr_number) is not int or args.pr_number < 1:
            raise PrClusterAuditCliError("pr-number must be a positive integer")
        if type(args.api_timeout_seconds) is not int or not 1 <= args.api_timeout_seconds <= 30:
            raise PrClusterAuditCliError("api-timeout-seconds must be in 1..30")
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
            "status": result.status,
            "reason": result.reason,
            "report_persistence": report_persistence,
            "receipt": result.receipt,
            "prepare": asdict(result.prepare_result) if result.prepare_result is not None else None,
            "audit": audit_output,
            "publication": "not-performed",
            "publisher": "not-invoked",
            "label_operations": "none",
            "polling": "not-started",
            "dispatch": "none",
            "goose": "not-invoked",
        }
        emit(json.dumps(output, ensure_ascii=False, sort_keys=True, indent=2))
        return 0 if result.status == "completed" else 1
    except (PrClusterAuditCliError, PrClusterConsumerError, GrantLedgerError, OSError) as exc:
        print(f"TAB ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
