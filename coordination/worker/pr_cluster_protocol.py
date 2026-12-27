"""Pure validation helpers for TAB PR-cluster request/receipt documents.

Callers must validate each document against its JSON Schema before correlation.
This module performs no I/O, network access, authorization, persistence or dispatch.
"""
from __future__ import annotations

import json
from typing import Any


class ProtocolError(ValueError):
    """A PR-cluster document or cross-document invariant is invalid."""


def _reject_duplicate_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ProtocolError("duplicate JSON object key")
        result[key] = value
    return result


def _reject_non_json_constant(value: str) -> None:
    raise ProtocolError("non-standard JSON constant is not allowed")


def parse_json_without_duplicate_keys(raw: str) -> dict[str, Any]:
    """Parse one JSON object, rejecting duplicate keys and non-JSON constants."""
    if not isinstance(raw, str):
        raise ProtocolError("contract JSON input must be text")
    try:
        value = json.loads(
            raw,
            object_pairs_hook=_reject_duplicate_pairs,
            parse_constant=_reject_non_json_constant,
        )
    except ProtocolError:
        raise
    except (json.JSONDecodeError, RecursionError, TypeError, ValueError):
        raise ProtocolError("contract JSON is invalid") from None
    if not isinstance(value, dict):
        raise ProtocolError("contract JSON root must be an object")
    return value


def _object_field(value: Any, field: str, label: str) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise ProtocolError(f"{label} must be an object")
    nested = value.get(field)
    if not isinstance(nested, dict):
        raise ProtocolError(f"{label}.{field} must be an object")
    return nested


def correlate_request_receipt(
    request: dict[str, Any],
    receipt: dict[str, Any],
) -> None:
    """Raise ProtocolError unless a schema-validated receipt matches its request.

    This checks identity, operation membership and aggregate outcome semantics.
    It does not authenticate the receipt producer or prove local execution.
    """
    if not isinstance(request, dict) or not isinstance(receipt, dict):
        raise ProtocolError("request and receipt must be objects")

    request_pr = _object_field(request, "pull_request", "request")
    receipt_pr = _object_field(receipt, "pull_request", "receipt")
    request_base = _object_field(request_pr, "base", "request.pull_request")
    request_head = _object_field(request_pr, "head", "request.pull_request")

    identity_pairs = (
        (request.get("request_id"), receipt.get("request_id")),
        (request.get("repository"), receipt.get("repository")),
        (request.get("repository_id"), receipt.get("repository_id")),
        (request_pr.get("number"), receipt_pr.get("number")),
        (request_base.get("sha"), receipt_pr.get("base_sha")),
        (request_head.get("sha"), receipt_pr.get("head_sha")),
    )
    if any(left != right for left, right in identity_pairs):
        raise ProtocolError("request/receipt identity mismatch")

    requested = request.get("operation_ids")
    if (
        not isinstance(requested, list)
        or not requested
        or any(not isinstance(item, str) or not item for item in requested)
        or len(requested) != len(set(requested))
    ):
        raise ProtocolError("request operation list is invalid")

    outcomes = receipt.get("outcomes")
    if not isinstance(outcomes, dict) or not outcomes:
        raise ProtocolError("receipt outcomes are missing")
    if any(not isinstance(operation, str) for operation in outcomes):
        raise ProtocolError("receipt operation identifier is invalid")
    requested_set = set(requested)
    outcome_set = set(outcomes)
    if not outcome_set.issubset(requested_set):
        raise ProtocolError("receipt contains an operation that was not requested")

    states: list[str] = []
    for item in outcomes.values():
        if not isinstance(item, dict):
            raise ProtocolError("receipt contains an invalid operation outcome")
        state = item.get("status")
        if not isinstance(state, str) or state not in {
            "succeeded", "failed", "blocked", "in_doubt"
        }:
            raise ProtocolError("receipt contains an invalid operation outcome")
        states.append(state)

    overall = receipt.get("status")
    complete = outcome_set == requested_set
    has_uncertain = "in_doubt" in states
    has_blocked = "blocked" in states
    has_failed = "failed" in states
    all_succeeded = complete and all(state == "succeeded" for state in states)

    if has_uncertain:
        expected = "in_doubt"
    elif has_blocked:
        expected = "blocked"
    elif complete and has_failed:
        expected = "failed"
    elif all_succeeded:
        expected = "completed"
    else:
        raise ProtocolError("partial receipt has no blocked/in_doubt outcome")
    if overall != expected:
        raise ProtocolError("receipt aggregate status is inconsistent")
