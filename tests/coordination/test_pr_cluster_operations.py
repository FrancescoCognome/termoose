"""Offline tests for the inert TAB PR-cluster operation metadata catalog."""
from __future__ import annotations

from dataclasses import FrozenInstanceError
import unittest

from coordination.worker.pr_cluster_operations import (
    OPERATION_SPECS,
    REGISTERED_OPERATION_IDS,
    OperationRegistryError,
    get_operation_spec,
    validate_grantable_operations,
    validate_registered_operations,
)


class PrClusterOperationCatalogTests(unittest.TestCase):
    def test_catalog_registers_pr_cluster_and_manual_source_capabilities(self):
        self.assertEqual(
            REGISTERED_OPERATION_IDS,
            (
                "tab.pr.snapshot.v1",
                "tab.pr.prepare_audit.v1",
                "tab.pr.audit_trusted.v1",
                "tab.pr.publish_receipt.v1",
                "tab.pr.reconcile_receipt.v1",
                "tab.source.acquire.v1",
                "tab.source.inspect.v1",
            ),
        )

    def test_every_registered_entry_is_not_dispatchable_and_status_is_real(self):
        for spec in OPERATION_SPECS.values():
            with self.subTest(operation=spec.operation_id):
                self.assertFalse(spec.dispatch_enabled)
                self.assertTrue(spec.description)
                self.assertTrue(spec.effects)
                self.assertTrue(spec.preconditions)
        self.assertEqual(
            get_operation_spec("tab.pr.snapshot.v1").implementation_status,
            "metadata_only",
        )
        from coordination.worker import pr_cluster_snapshot
        self.assertEqual(
            pr_cluster_snapshot.OPERATION_ID,
            get_operation_spec("tab.pr.snapshot.v1").operation_id,
        )
        self.assertEqual(
            get_operation_spec("tab.pr.audit_trusted.v1").implementation_status,
            "implemented_readonly_local",
        )
        self.assertEqual(
            get_operation_spec("tab.pr.prepare_audit.v1").implementation_status,
            "implemented_readonly_local",
        )
        self.assertEqual(
            get_operation_spec("tab.pr.publish_receipt.v1").implementation_status,
            "implemented_mutating_local",
        )

    def test_prepare_audit_status_matches_the_implemented_local_stage(self):
        spec = get_operation_spec("tab.pr.prepare_audit.v1")
        self.assertEqual(spec.implementation_status, "implemented_readonly_local")
        self.assertFalse(spec.dispatch_enabled)
        from coordination.worker import pr_cluster_prepare
        self.assertEqual(pr_cluster_prepare.OPERATION_ID, spec.operation_id)
        self.assertTrue(callable(pr_cluster_prepare.prepare_audit_workspace))

    def test_audit_metadata_discloses_private_report_and_full_preflight_writes(self):
        spec = get_operation_spec("tab.pr.audit_trusted.v1")
        self.assertEqual(spec.effect_class, "local_read_with_private_report_write_and_home_lock")
        effects = " ".join(spec.effects)
        self.assertIn("full synthetic self-test", effects)
        self.assertIn("private report-store round-trip", effects)
        self.assertIn("Persist the redacted full audit report", effects)

    def test_audit_trusted_status_matches_the_implemented_local_stage(self):
        spec = get_operation_spec("tab.pr.audit_trusted.v1")
        self.assertEqual(spec.implementation_status, "implemented_readonly_local")
        self.assertFalse(spec.dispatch_enabled)
        from coordination.worker import pr_cluster_audit_stage
        self.assertEqual(pr_cluster_audit_stage.OPERATION_ID, spec.operation_id)
        self.assertTrue(callable(pr_cluster_audit_stage.audit_trusted_workspace))

    def test_prepare_metadata_covers_existing_bounded_preflight(self):
        spec = get_operation_spec("tab.pr.prepare_audit.v1")
        effects = " ".join(spec.effects)
        preconditions = " ".join(spec.preconditions)
        self.assertIn("recursive tree snapshot", effects)
        self.assertIn("doctor (audit-only) and full synthetic self-test", effects)
        self.assertIn("private report-store round-trip", effects)
        self.assertIn("dedicated READ token", effects)
        self.assertIn("full private report-store self-test must pass", preconditions)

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

    def test_receipt_publisher_is_one_grantable_non_dispatchable_capability(self):
        spec = get_operation_spec("tab.pr.publish_receipt.v1")
        self.assertFalse(spec.dispatch_enabled)
        self.assertTrue(spec.grant_eligible)
        self.assertEqual(spec.effect_class, "single_github_comment_write")
        self.assertIn("one POST", " ".join(spec.effects))
        self.assertIn("No DELETE or POST label endpoint", " ".join(spec.effects))
        self.assertIn("repository-wide Issues: write", " ".join(spec.preconditions))
        self.assertIn("repository-wide", " ".join(spec.credentials_involved))
        self.assertEqual(
            tuple(item.operation_id for item in validate_grantable_operations([
                "tab.pr.publish_receipt.v1",
            ])),
            ("tab.pr.publish_receipt.v1",),
        )
        with self.assertRaises(OperationRegistryError):
            validate_grantable_operations([
                "tab.pr.prepare_audit.v1",
                "tab.pr.publish_receipt.v1",
            ])

    def test_receipt_readback_is_registered_but_not_dispatchable(self):
        spec = get_operation_spec("tab.pr.reconcile_receipt.v1")
        self.assertEqual(
            spec.implementation_status,
            "implemented_local_get_only_with_append_only_journal",
        )
        self.assertFalse(spec.dispatch_enabled)
        self.assertFalse(spec.grant_eligible)
        self.assertEqual(spec.effect_class, "github_read_with_local_append_only_evidence_write")
        effects = " ".join(spec.effects)
        self.assertIn("append validated evidence", effects)
        self.assertIn("original IN_DOUBT run", effects)
        self.assertIn("self-reported provenance", effects)
        self.assertIn("No global session recovery", effects)
        from coordination.worker import pr_cluster_receipt_readback
        self.assertEqual(pr_cluster_receipt_readback.OPERATION_ID, spec.operation_id)
        self.assertTrue(callable(pr_cluster_receipt_readback.readback_receipt))

    def test_only_implemented_local_stages_are_grant_eligible(self):
        grantable = validate_grantable_operations([
            "tab.pr.prepare_audit.v1",
            "tab.pr.audit_trusted.v1",
        ])
        self.assertTrue(all(spec.grant_eligible for spec in grantable))
        self.assertTrue(all(not spec.dispatch_enabled for spec in grantable))
        for operation_id in ("tab.pr.snapshot.v1", "tab.pr.reconcile_receipt.v1"):
            with self.subTest(operation=operation_id), self.assertRaises(OperationRegistryError):
                validate_grantable_operations([operation_id])
        with self.assertRaises(OperationRegistryError):
            validate_grantable_operations([
                "tab.pr.audit_trusted.v1",
                "tab.pr.prepare_audit.v1",
            ])

    def test_source_acquisition_is_manual_local_only_and_never_grantable(self):
        spec = get_operation_spec("tab.source.acquire.v1")
        self.assertEqual(spec.implementation_status, "implemented_manual_local")
        self.assertFalse(spec.dispatch_enabled)
        self.assertFalse(spec.grant_eligible)
        self.assertIn("foreground TTY", " ".join(spec.effects))
        self.assertIn("test-fixture", " ".join(spec.effects))
        self.assertIn("does not install or integrate Mercury", " ".join(spec.effects))
        self.assertIn("No credentials", " ".join(spec.effects))
        self.assertIn("not eligible for remote dispatch", " ".join(spec.preconditions))
        from coordination.worker import source_acquire
        self.assertEqual(source_acquire.OPERATION_ID, spec.operation_id)
        self.assertTrue(callable(source_acquire.acquire_pinned_source))
        with self.assertRaises(OperationRegistryError):
            validate_grantable_operations(["tab.source.acquire.v1"])

    def test_source_inspection_is_read_only_local_and_never_grantable(self):
        spec = get_operation_spec("tab.source.inspect.v1")
        self.assertEqual(spec.implementation_status, "implemented_readonly_local")
        self.assertEqual(spec.effect_class, "local_read_only")
        self.assertFalse(spec.dispatch_enabled)
        self.assertFalse(spec.grant_eligible)
        effects = " ".join(spec.effects)
        self.assertIn("every materialized Git blob SHA-1", effects)
        self.assertIn("No network access", effects)
        from coordination.worker import source_inspect
        self.assertEqual(source_inspect.OPERATION_ID, spec.operation_id)
        self.assertTrue(callable(source_inspect.inspect_acquired_source))
        with self.assertRaises(OperationRegistryError):
            validate_grantable_operations(["tab.source.inspect.v1"])

    def test_deferred_mutating_operations_are_not_registered(self):
        for operation_id in (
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
