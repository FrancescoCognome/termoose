"""Trusted local foreground dispatcher for fixed PR-cluster workflows.

This module only routes validated operation sequences to statically imported
local consumers. It does not poll GitHub, create grants, execute PR code,
invoke a shell, or enable remote dispatch. Each consumer remains responsible
for its own local policy, preview, grant, lease and recovery checks.
"""
from __future__ import annotations

from typing import Any

from .pr_cluster_audit_stage import OPERATION_ID as AUDIT_OPERATION_ID
from .pr_cluster_consumer import PrClusterConsumerResult, run_audit_only_cluster
from .pr_cluster_operations import (
    OperationRegistryError,
    validate_grantable_operations,
)
from .pr_cluster_prepare import OPERATION_ID as PREPARE_OPERATION_ID
from .pr_cluster_publish_consumer import (
    ReceiptPublishConsumerResult,
    publish_receipt_only,
)
from .pr_cluster_receipt_publisher import (
    OPERATION_ID as PUBLISH_RECEIPT_OPERATION_ID,
)


class PrClusterDispatchError(ValueError):
    """The local dispatcher rejected an unsupported operation sequence."""


_V1A_AUDIT_SEQUENCE = (PREPARE_OPERATION_ID, AUDIT_OPERATION_ID)


def _validated_operation_ids(request: Any) -> tuple[str, ...]:
    """Resolve only registered, locally grantable, non-remote operation IDs."""
    if not isinstance(request, dict):
        raise PrClusterDispatchError("dispatch request must be an object")
    operation_ids = request.get("operation_ids")
    if (
        not isinstance(operation_ids, list)
        or not operation_ids
        or any(not isinstance(item, str) or not item for item in operation_ids)
    ):
        raise PrClusterDispatchError("dispatch operation_ids must be a non-empty string list")
    try:
        specs = validate_grantable_operations(operation_ids)
    except OperationRegistryError:
        raise PrClusterDispatchError(
            "dispatch request contains an unknown, non-grantable or unsupported operation sequence"
        ) from None
    if any(spec.dispatch_enabled for spec in specs):
        raise PrClusterDispatchError(
            "remote-dispatch-enabled operations are not accepted by the local dispatcher"
        )
    return tuple(spec.operation_id for spec in specs)


def dispatch_local_pr_cluster_audit(
    request: dict[str, Any],
    **trusted_local_context: Any,
) -> PrClusterConsumerResult:
    """Route the exact V1-A prepare→audit sequence to the existing consumer.

    The request is untrusted data. All additional context is supplied by the
    trusted local CLI; the consumer validates the request schema and enforces
    the existing grant, TTY confirmation, HOME lease, claim and recovery rules.
    """
    operation_ids = _validated_operation_ids(request)
    if operation_ids != _V1A_AUDIT_SEQUENCE:
        raise PrClusterDispatchError(
            "local V1-A dispatcher requires the exact prepare→audit operation sequence"
        )
    return run_audit_only_cluster(request, **trusted_local_context)


def dispatch_local_receipt_publish(
    request: dict[str, Any],
    **trusted_local_context: Any,
) -> ReceiptPublishConsumerResult:
    """Route an explicitly selected V1-B receipt operation to its consumer.

    The local CLI selects this route only after its explicit paired flags; the
    remote PR request does not select V1-B. The receipt consumer builds its own
    operation/grant preview and enforces a separate publisher policy, TTY
    confirmation, one POST and GET-only readback.
    """
    try:
        specs = validate_grantable_operations([PUBLISH_RECEIPT_OPERATION_ID])
    except OperationRegistryError:
        raise PrClusterDispatchError("local receipt-publish operation is not grantable") from None
    if (
        len(specs) != 1
        or specs[0].operation_id != PUBLISH_RECEIPT_OPERATION_ID
        or specs[0].dispatch_enabled
    ):
        raise PrClusterDispatchError("receipt-publish operation is not available to the local dispatcher")
    return publish_receipt_only(request=request, **trusted_local_context)
