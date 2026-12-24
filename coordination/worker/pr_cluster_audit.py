"""Pure validation of trusted audit results against a pinned pull request.

This module performs no I/O and does not authorize or execute any operation.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .pr_audit import PrAuditResult, report_exit_code_matches


@dataclass(frozen=True, slots=True)
class PinnedAuditValidation:
    report_status: str | None
    identity_matches: bool
    consistent: bool


def validate_pinned_audit_result(
    *,
    audit: PrAuditResult,
    expected_base_sha: str,
    expected_head_sha: str,
) -> PinnedAuditValidation:
    """Check report identity and process/report status consistency.

    A malformed report is never treated as a matching or consistent audit.
    """
    report = audit.report if isinstance(audit.report, dict) else None
    raw_status: Any = report.get("status") if report is not None else None
    report_status = raw_status if isinstance(raw_status, str) else None
    repository = report.get("repository") if report is not None else None
    pr_diff = report.get("pr_diff") if report is not None else None

    identity_matches = (
        isinstance(repository, dict)
        and repository.get("head") == expected_head_sha
        and isinstance(pr_diff, dict)
        and pr_diff.get("base_sha") == expected_base_sha
        and pr_diff.get("head_sha") == expected_head_sha
        and isinstance(pr_diff.get("whitespace_check"), str)
        and pr_diff.get("whitespace_check") in {"passed", "failed"}
    )
    consistent = (
        audit.status == "completed"
        and report is not None
        and identity_matches
        and report_status is not None
        and report_exit_code_matches("audit", report_status, audit.exit_code)
    )
    return PinnedAuditValidation(
        report_status=report_status,
        identity_matches=identity_matches,
        consistent=consistent,
    )
