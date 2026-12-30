from __future__ import annotations

from types import SimpleNamespace
import unittest
from unittest.mock import patch

from coordination.worker.pr_cluster_audit_stage import OPERATION_ID as AUDIT_OPERATION_ID
from coordination.worker.pr_cluster_dispatcher import (
    PrClusterDispatchError,
    dispatch_local_pr_cluster_audit,
    dispatch_local_receipt_publish,
)
from coordination.worker.pr_cluster_prepare import OPERATION_ID as PREPARE_OPERATION_ID
from coordination.worker.pr_cluster_receipt_publisher import (
    OPERATION_ID as PUBLISH_RECEIPT_OPERATION_ID,
)


class PrClusterDispatcherTests(unittest.TestCase):
    def test_v1a_routes_only_the_exact_prepare_audit_sequence(self):
        request = {"operation_ids": [PREPARE_OPERATION_ID, AUDIT_OPERATION_ID]}
        sentinel = object()
        context = {"home": "/private/tab-home", "fetch_auth_mode": "anonymous"}

        with patch(
            "coordination.worker.pr_cluster_dispatcher.run_audit_only_cluster",
            return_value=sentinel,
        ) as consumer:
            result = dispatch_local_pr_cluster_audit(request, **context)

        self.assertIs(result, sentinel)
        consumer.assert_called_once_with(request, **context)

    def test_v1a_rejects_prepare_only_sequence_without_calling_consumer(self):
        request = {"operation_ids": [PREPARE_OPERATION_ID]}

        with patch("coordination.worker.pr_cluster_dispatcher.run_audit_only_cluster") as consumer:
            with self.assertRaises(PrClusterDispatchError):
                dispatch_local_pr_cluster_audit(request, home="/private/tab-home")

        consumer.assert_not_called()

    def test_v1a_rejects_receipt_publish_sequence(self):
        request = {"operation_ids": [PUBLISH_RECEIPT_OPERATION_ID]}

        with patch("coordination.worker.pr_cluster_dispatcher.run_audit_only_cluster") as consumer:
            with self.assertRaises(PrClusterDispatchError):
                dispatch_local_pr_cluster_audit(request, home="/private/tab-home")

        consumer.assert_not_called()

    def test_v1b_routes_separately_selected_publish_for_pr_request(self):
        request = {"operation_ids": [PREPARE_OPERATION_ID, AUDIT_OPERATION_ID]}
        sentinel = object()
        context = {"home": "/private/tab-home", "receipt": {"schema": "receipt-v1"}}

        def keyword_only_publisher(*, request, **kwargs):
            self.assertIs(request, expected_request)
            self.assertEqual(kwargs, context)
            return sentinel

        expected_request = request
        with patch(
            "coordination.worker.pr_cluster_dispatcher.publish_receipt_only",
            side_effect=keyword_only_publisher,
        ) as publisher:
            result = dispatch_local_receipt_publish(request, **context)

        self.assertIs(result, sentinel)
        publisher.assert_called_once_with(request=request, **context)

    def test_v1b_rejects_when_local_publish_operation_is_remote_enabled(self):
        request = {"operation_ids": [PREPARE_OPERATION_ID, AUDIT_OPERATION_ID]}
        remote_spec = SimpleNamespace(
            operation_id=PUBLISH_RECEIPT_OPERATION_ID,
            dispatch_enabled=True,
        )

        with patch(
            "coordination.worker.pr_cluster_dispatcher.validate_grantable_operations",
            return_value=(remote_spec,),
        ):
            with patch("coordination.worker.pr_cluster_dispatcher.publish_receipt_only") as publisher:
                with self.assertRaises(PrClusterDispatchError):
                    dispatch_local_receipt_publish(request, home="/private/tab-home")

        publisher.assert_not_called()

    def test_rejects_non_object_request(self):
        with self.assertRaises(PrClusterDispatchError):
            dispatch_local_pr_cluster_audit([], home="/private/tab-home")

    def test_rejects_malformed_or_duplicate_operation_ids(self):
        invalid_values = (
            None,
            "tab.pr.prepare_audit.v1",
            [],
            [PREPARE_OPERATION_ID, PREPARE_OPERATION_ID],
        )
        for operation_ids in invalid_values:
            with self.subTest(operation_ids=operation_ids):
                with self.assertRaises(PrClusterDispatchError):
                    dispatch_local_pr_cluster_audit(
                        {"operation_ids": operation_ids},
                        home="/private/tab-home",
                    )

    def test_rejects_unknown_operation_id_without_calling_consumer(self):
        request = {"operation_ids": ["tab.pr.run_arbitrary_command.v1"]}

        with patch("coordination.worker.pr_cluster_dispatcher.run_audit_only_cluster") as consumer:
            with self.assertRaises(PrClusterDispatchError):
                dispatch_local_pr_cluster_audit(request, home="/private/tab-home")

        consumer.assert_not_called()

    def test_rejects_remote_dispatch_enabled_operation(self):
        request = {"operation_ids": [PREPARE_OPERATION_ID, AUDIT_OPERATION_ID]}
        remote_spec = SimpleNamespace(
            operation_id=PREPARE_OPERATION_ID,
            dispatch_enabled=True,
        )

        with patch(
            "coordination.worker.pr_cluster_dispatcher.validate_grantable_operations",
            return_value=(remote_spec,),
        ):
            with self.assertRaises(PrClusterDispatchError):
                dispatch_local_pr_cluster_audit(request, home="/private/tab-home")


if __name__ == "__main__":
    unittest.main()
