"""Pure builder for the local TAB PR-cluster receipt v1.

This module maps trusted stage results into the existing receipt contract. It
performs no I/O, clock access, UUID generation, persistence, network access,
authorization or dispatch. The caller supplies receipt metadata and schema
validators; the result remains self-reported and is not device attestation.
"""
from __future__ import annotations

import re
import uuid
from typing import Any

from .pr_cluster_audit_stage import (
    AUDIT_TRUSTED_SCHEMA,
    OPERATION_ID as AUDIT_OPERATION_ID,
    AuditTrustedResult,
)
from .pr_cluster_prepare import (
    OPERATION_ID as PREPARE_OPERATION_ID,
    PREPARE_AUDIT_SCHEMA,
    PrepareAuditResult,
)
from .pr_cluster_protocol import ProtocolError, correlate_request_receipt


_RECEIPT_CONTRACT = "tab.pr-cluster-receipt"
_RECEIPT_VERSION = "1.0"
_SHA_RE = re.compile(r"^[0-9a-f]{40}$")
_MAX_TREE_ENTRIES = 10000
_MAX_TREE_FILES = 5000
_MAX_TREE_FILE_BYTES = 5 * 1024 * 1024
_MAX_TREE_TOTAL_BYTES = 50 * 1024 * 1024
_MAX_TREE_PATH_DEPTH = 32


def _validate(document: dict[str, Any], validator: Any, label: str) -> None:
    if not isinstance(document, dict):
        raise ProtocolError(f"{label} must be an object")
    validate = getattr(validator, "validate", None)
    if not callable(validate):
        raise ProtocolError(f"{label} schema validator is required")
    try:
        validate(document)
    except Exception:
        raise ProtocolError(f"{label} does not match its JSON Schema") from None


def _canonical_uuid(value: Any, label: str) -> str:
    if not isinstance(value, str):
        raise ProtocolError(f"{label} must be a canonical UUID")
    try:
        parsed = uuid.UUID(value)
    except (ValueError, AttributeError):
        raise ProtocolError(f"{label} must be a canonical UUID") from None
    if str(parsed) != value:
        raise ProtocolError(f"{label} must be a lowercase canonical UUID")
    return value


def _request_identity(request: dict[str, Any]) -> tuple[str, int, int, str, str, str, str]:
    repository = request.get("repository")
    repository_id = request.get("repository_id")
    pull_request = request.get("pull_request")
    if not isinstance(repository, str) or type(repository_id) is not int:
        raise ProtocolError("request repository identity is invalid")
    if not isinstance(pull_request, dict):
        raise ProtocolError("request pull_request is invalid")
    number = pull_request.get("number")
    base = pull_request.get("base")
    head = pull_request.get("head")
    if type(number) is not int or not isinstance(base, dict) or not isinstance(head, dict):
        raise ProtocolError("request pull request identity is invalid")
    base_ref, base_sha = base.get("ref"), base.get("sha")
    head_ref, head_sha = head.get("ref"), head.get("sha")
    if not all(isinstance(item, str) and item for item in (base_ref, base_sha, head_ref, head_sha)):
        raise ProtocolError("request base/head identity is invalid")
    return repository, repository_id, number, base_ref, base_sha, head_ref, head_sha


def _validate_prepare_result(
    result: PrepareAuditResult,
    *,
    repository: str,
    repository_id: int,
    number: int,
    base_ref: str,
    base_sha: str,
    head_ref: str,
    head_sha: str,
) -> str:
    if not isinstance(result, PrepareAuditResult):
        raise ProtocolError("prepare result has an invalid type")
    if result.schema != PREPARE_AUDIT_SCHEMA or result.operation_id != PREPARE_OPERATION_ID:
        raise ProtocolError("prepare result contract identity does not match")
    if not isinstance(result.status, str) or result.status not in {"prepared", "blocked"}:
        raise ProtocolError("prepare result status is unsupported")
    if (result.repository != repository or result.repository_id != repository_id
            or result.pull_request_number != number
            or result.base_sha != base_sha or result.head_sha != head_sha):
        raise ProtocolError("prepare result does not match the request identity")
    if result.base_ref is not None and result.base_ref != base_ref:
        raise ProtocolError("prepare result base ref does not match the request")
    if result.head_ref is not None and result.head_ref != head_ref:
        raise ProtocolError("prepare result head ref does not match the request")
    if result.github_mutations != "none":
        raise ProtocolError("prepare result reports an unexpected GitHub mutation")
    if result.status == "blocked":
        if (not isinstance(result.auditor_preflight, str)
                or result.auditor_preflight not in {"not-run", "passed", "blocked"}
                or not isinstance(result.fetch_credential, str)
                or result.fetch_credential not in {"not-read", "discarded", "discarded-after-fetch"}):
            raise ProtocolError("blocked prepare result contains an unsupported state")
        return "blocked"
    if (result.base_ref != base_ref or result.head_ref != head_ref
            or result.auditor_preflight != "passed"
            or result.workspace_name != f"pr-{number}-{head_sha[:12]}"
            or result.workspace_head_sha != head_sha
            or result.workspace_detached is not True
            or result.workspace_private is not True
            or result.fetch_credential not in {"discarded-after-fetch", "not-read"}
            or result.reason is not None
            or not isinstance(result.tree_sha, str)
            or not _SHA_RE.fullmatch(result.tree_sha)
            or type(result.tree_entry_count) is not int
            or not 0 <= result.tree_entry_count <= _MAX_TREE_ENTRIES
            or type(result.tree_file_count) is not int
            or not 0 <= result.tree_file_count <= _MAX_TREE_FILES
            or type(result.tree_total_file_bytes) is not int
            or not 0 <= result.tree_total_file_bytes <= _MAX_TREE_TOTAL_BYTES
            or type(result.tree_max_file_bytes) is not int
            or not 0 <= result.tree_max_file_bytes <= _MAX_TREE_FILE_BYTES
            or type(result.tree_max_path_depth) is not int
            or not 0 <= result.tree_max_path_depth <= _MAX_TREE_PATH_DEPTH
            or result.tree_file_count > result.tree_entry_count
            or result.tree_max_file_bytes > result.tree_total_file_bytes):
        raise ProtocolError("prepared result is incomplete or inconsistent")
    return "succeeded"


def _validate_audit_result(
    result: AuditTrustedResult,
    *,
    prepare_result: PrepareAuditResult,
    repository: str,
    number: int,
    base_sha: str,
    head_sha: str,
) -> dict[str, str]:
    if not isinstance(result, AuditTrustedResult):
        raise ProtocolError("audit result has an invalid type")
    if result.schema != AUDIT_TRUSTED_SCHEMA or result.operation_id != AUDIT_OPERATION_ID:
        raise ProtocolError("audit result contract identity does not match")
    if (result.repository != repository or result.pull_request_number != number
            or result.base_sha != base_sha or result.head_sha != head_sha):
        raise ProtocolError("audit result does not match the request identity")
    if result.github_access != "none" or result.workspace_mutations != "none":
        raise ProtocolError("audit result reports an unexpected external or workspace effect")
    if result.workspace_name is not None and result.workspace_name != prepare_result.workspace_name:
        raise ProtocolError("audit result workspace does not match prepare result")
    if (isinstance(result.status, str) and result.status == "blocked"
            and isinstance(result.audit_status, str) and result.audit_status == "blocked"):
        return {"status": "blocked", "audit_status": "blocked"}
    if (not isinstance(result.status, str)
            or result.status not in {"passed", "findings"}
            or not isinstance(result.audit_status, str)
            or result.audit_status != result.status
            or result.identity_matches is not True
            or result.workspace_name != prepare_result.workspace_name
            or result.auditor_preflight != "passed"
            or type(result.exit_code) is not int
            or result.reason is not None):
        raise ProtocolError("audit result is incomplete or inconsistent")
    return {
        "status": "succeeded",
        "audit_status": result.audit_status,
    }


def _aggregate_status(requested: list[str], outcomes: dict[str, dict[str, str]]) -> str:
    states = [item["status"] for item in outcomes.values()]
    if "in_doubt" in states:
        return "in_doubt"
    if "blocked" in states:
        return "blocked"
    if "failed" in states:
        if set(outcomes) != set(requested):
            raise ProtocolError("partial failed receipt is not permitted")
        return "failed"
    if set(outcomes) == set(requested) and all(state == "succeeded" for state in states):
        return "completed"
    raise ProtocolError("partial receipt has no blocked or in_doubt outcome")


def build_local_receipt(
    request: dict[str, Any],
    *,
    prepare_result: PrepareAuditResult,
    audit_result: AuditTrustedResult | None,
    receipt_id: str,
    reported_at: str,
    request_validator: Any,
    receipt_validator: Any,
) -> dict[str, Any]:
    """Build and validate one local receipt v1 from trusted stage results.

    The integrated audit-only path consists of prepare followed by audit.
    Prepare already performs the pinned PR snapshot, so this builder rejects a
    separate snapshot operation ID rather than claiming an unperformed stage.
    If prepare blocks, the audit outcome is omitted and the partial receipt is
    explicitly blocked. A successful prepare requires an audit result when the
    request includes the audit operation.
    """
    _validate(request, request_validator, "request")
    request_id = _canonical_uuid(request.get("request_id"), "request_id")
    receipt_id = _canonical_uuid(receipt_id, "receipt_id")
    identity = _request_identity(request)
    repository, repository_id, number, base_ref, base_sha, head_ref, head_sha = identity

    requested = request.get("operation_ids")
    if (not isinstance(requested, list) or requested not in (
            [PREPARE_OPERATION_ID],
            [PREPARE_OPERATION_ID, AUDIT_OPERATION_ID],
    )):
        raise ProtocolError(
            "integrated audit-only request must contain prepare, optionally followed by audit"
        )

    prepare_status = _validate_prepare_result(
        prepare_result,
        repository=repository,
        repository_id=repository_id,
        number=number,
        base_ref=base_ref,
        base_sha=base_sha,
        head_ref=head_ref,
        head_sha=head_sha,
    )
    outcomes: dict[str, dict[str, str]] = {
        PREPARE_OPERATION_ID: {"status": prepare_status},
    }

    audit_requested = AUDIT_OPERATION_ID in requested
    if prepare_status == "blocked":
        if audit_result is not None:
            raise ProtocolError("audit result cannot follow a blocked prepare stage")
    elif audit_requested:
        if audit_result is None:
            raise ProtocolError("successful prepare requires the requested audit result")
        outcomes[AUDIT_OPERATION_ID] = _validate_audit_result(
            audit_result,
            prepare_result=prepare_result,
            repository=repository,
            number=number,
            base_sha=base_sha,
            head_sha=head_sha,
        )
    elif audit_result is not None:
        raise ProtocolError("audit result was supplied but audit was not requested")

    receipt = {
        "contract": _RECEIPT_CONTRACT,
        "contract_version": _RECEIPT_VERSION,
        "receipt_id": receipt_id,
        "request_id": request_id,
        "reported_at": reported_at,
        "repository": repository,
        "repository_id": repository_id,
        "pull_request": {
            "number": number,
            "base_sha": base_sha,
            "head_sha": head_sha,
        },
        "provenance": "self-reported",
        "status": _aggregate_status(requested, outcomes),
        "outcomes": outcomes,
    }
    _validate(receipt, receipt_validator, "receipt")
    correlate_request_receipt(request, receipt)
    return receipt
