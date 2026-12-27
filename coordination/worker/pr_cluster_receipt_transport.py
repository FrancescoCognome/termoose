"""Pure, offline helpers for the TAB PR-cluster receipt comment envelope."""
from __future__ import annotations

import json
import re
import uuid
from typing import Any, Iterable

from .pr_cluster_protocol import (
    ProtocolError,
    correlate_request_receipt,
    parse_json_without_duplicate_keys,
)

MAX_RECEIPT_COMMENT_BYTES = 16_384
_MARKER_PREFIX = "<!-- termoose-tab-receipt-v1 request="
_UUID_PATTERN = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
_FENCE = chr(96) * 3
_ENVELOPE_RE = re.compile(
    r"\A<!-- termoose-tab-receipt-v1 request=(?P<request_id>"
    + _UUID_PATTERN
    + r") -->\n" + _FENCE + r"json\n(?P<payload>[^\r\n]+)\n" + _FENCE + r"\Z"
)


def _require_canonical_uuid(value: Any, label: str) -> str:
    if not isinstance(value, str) or not re.fullmatch(_UUID_PATTERN, value):
        raise ProtocolError(f"{label} must be a lowercase canonical UUID")
    try:
        if str(uuid.UUID(value)) != value:
            raise ValueError("non-canonical UUID")
    except (ValueError, AttributeError):
        raise ProtocolError(f"{label} must be a lowercase canonical UUID") from None
    return value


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


def _canonical_json(document: dict[str, Any]) -> str:
    try:
        return json.dumps(
            document, ensure_ascii=False, sort_keys=True,
            separators=(",", ":"), allow_nan=False,
        )
    except (TypeError, ValueError, UnicodeEncodeError):
        raise ProtocolError("receipt cannot be represented as canonical JSON") from None


def _check_comment_size(comment: str) -> None:
    try:
        size = len(comment.encode("utf-8", errors="strict"))
    except UnicodeEncodeError:
        raise ProtocolError("receipt comment is not valid UTF-8 text") from None
    if size > MAX_RECEIPT_COMMENT_BYTES:
        raise ProtocolError("receipt comment exceeds the 16384-byte limit")


def _marker(request_id: str) -> str:
    return f"{_MARKER_PREFIX}{request_id} -->"


def serialize_receipt_comment(
    request: dict[str, Any],
    receipt: dict[str, Any],
    *,
    request_validator: Any,
    receipt_validator: Any,
) -> str:
    """Validate and serialize one exact, canonical GitHub comment envelope."""
    _validate(request, request_validator, "request")
    _validate(receipt, receipt_validator, "receipt")
    request_id = _require_canonical_uuid(request.get("request_id"), "request_id")
    receipt_request_id = _require_canonical_uuid(
        receipt.get("request_id"), "receipt.request_id"
    )
    if request_id != receipt_request_id:
        raise ProtocolError("marker/request receipt identity mismatch")
    correlate_request_receipt(request, receipt)
    payload = _canonical_json(receipt)
    comment = f"{_marker(request_id)}\n{_FENCE}json\n{payload}\n{_FENCE}"
    _check_comment_size(comment)
    return comment


def parse_receipt_comment(
    comment: str,
    request: dict[str, Any],
    *,
    request_validator: Any,
    receipt_validator: Any,
) -> dict[str, Any]:
    """Parse one exact envelope, validate both schemas and correlate identities."""
    if not isinstance(comment, str):
        raise ProtocolError("receipt comment must be text")
    _check_comment_size(comment)
    _validate(request, request_validator, "request")
    request_id = _require_canonical_uuid(request.get("request_id"), "request_id")
    match = _ENVELOPE_RE.fullmatch(comment)
    if match is None:
        raise ProtocolError("receipt comment envelope is malformed or contains extra content")
    marker_request_id = match.group("request_id")
    if marker_request_id != request_id:
        raise ProtocolError("receipt marker does not match the request")
    payload = match.group("payload")
    receipt = parse_json_without_duplicate_keys(payload)
    if _canonical_json(receipt) != payload:
        raise ProtocolError("receipt JSON is not in canonical form")
    _validate(receipt, receipt_validator, "receipt")
    receipt_request_id = _require_canonical_uuid(
        receipt.get("request_id"), "receipt.request_id"
    )
    if marker_request_id != receipt_request_id:
        raise ProtocolError("receipt marker does not match receipt.request_id")
    correlate_request_receipt(request, receipt)
    return receipt


def find_receipt_comment(
    comment_bodies: Iterable[str],
    request_id: str,
) -> str | None:
    """Select a unique exact marker from an already bounded set of comment bodies."""
    canonical_id = _require_canonical_uuid(request_id, "request_id")
    marker = _marker(canonical_id)
    selected: str | None = None
    matches = 0
    for body in comment_bodies:
        if not isinstance(body, str):
            raise ProtocolError("comment body collection contains a non-text value")
        occurrences = body.count(marker)
        if occurrences:
            matches += occurrences
            if matches > 1:
                raise ProtocolError("multiple receipt markers found for one request")
            selected = body
    return selected
