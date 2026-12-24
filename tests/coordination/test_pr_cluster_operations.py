"""Offline tests for the inert TAB PR-cluster operation metadata catalog."""
from __future__ import annotations

from dataclasses import FrozenInstanceError
import unittest

from coordination.worker.pr_cluster_operations import (
    OPERATION_SPECS,
    REGISTERED_OPERATION_IDS,
    OperationRegistryError,
    get_operation_spec,
    validate_registered_operations,
)


class PrClusterOperationCatalogTests(unittest.TestCase):
    def test_only_first_three_non_mutating_operations_are_registered(self):
        self.assertEqual(
            REGISTERED_OPERATION_IDS,
            (
                "tab.pr.snapshot.v1",
                "tab.pr.prepare_audit.v1",
                "tab.pr.audit_trusted.v1",
            ),
        )

    def test_every_registered_entry_is_metadata_only_and_not_dispatchable(self):
        for spec in OPERATION_SPECS.values():
            with self.subTest(operation=spec.operation_id):
                self.assertEqual(spec.implementation_status, "metadata_only")
                self.assertFalse(spec.dispatch_enabled)
                self.assertTrue(spec.description)
                self.assertTrue(spec.effects)
                self.assertTrue(spec.preconditions)

    def test_prepare_metadata_covers_existing_bounded_preflight(self):
        spec = get_operation_spec("tab.pr.prepare_audit.v1")
        effects = " ".join(spec.effects)
        preconditions = " ".join(spec.preconditions)
        self.assertIn("recursive tree snapshot", effects)
        self.assertIn("doctor and synthetic self-test", effects)
        self.assertIn("dedicated READ token", effects)
        self.assertIn("audit-only preflight must pass", preconditions)

    def test_catalog_mapping_and_specs_are_immutable(self):
        spec = get_operation_spec("tab.pr.snapshot.v1")
        with self.assertRaises(TypeError):
            OPERATION_SPECS["tab.pr.publish_receipt.v1"] = spec
        with self.assertRaises(FrozenInstanceError):
            spec.dispatch_enabled = True

    def test_valid_operations_resolve_in_request_order(self):
        result = validate_registered_operations([
            "tab.pr.audit_trusted.v1",
            "tab.pr.snapshot.v1",
        ])
        self.assertEqual(
            tuple(item.operation_id for item in result),
            ("tab.pr.audit_trusted.v1", "tab.pr.snapshot.v1"),
        )

    def test_empty_or_non_sequence_input_is_rejected(self):
        for value in ([], (), "", b"tab.pr.snapshot.v1", None):
            with self.subTest(value=value):
                with self.assertRaises(OperationRegistryError):
                    validate_registered_operations(value)

    def test_duplicate_operation_ids_are_rejected(self):
        with self.assertRaises(OperationRegistryError):
            validate_registered_operations([
                "tab.pr.snapshot.v1", "tab.pr.snapshot.v1"
            ])

    def test_deferred_read_and_mutating_operations_are_not_registered(self):
        for operation_id in (
            "tab.pr.publish_receipt.v1",
            "tab.pr.reconcile_receipt.v1",
            "tab.pr.dequeue_ready.v1",
            "tab.pr.requeue_ready.v1",
            "tab.pr.execute_shell.v1",
        ):
            with self.subTest(operation=operation_id):
                with self.assertRaises(OperationRegistryError):
                    get_operation_spec(operation_id)

    def test_malformed_identifiers_are_rejected(self):
        for operation_id in ("", None, 7, True):
            with self.subTest(operation=operation_id):
                with self.assertRaises(OperationRegistryError):
                    get_operation_spec(operation_id)
        with self.assertRaises(OperationRegistryError):
            validate_registered_operations(["tab.pr.snapshot.v1", 7])


if __name__ == "__main__":
    unittest.main()
