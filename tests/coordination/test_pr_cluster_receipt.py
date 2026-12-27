from __future__ import annotations

import copy
import json
import unittest
from dataclasses import replace
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

from coordination.worker.pr_cluster_audit_stage import (
    AUDIT_TRUSTED_SCHEMA,
    OPERATION_ID as AUDIT_OPERATION_ID,
    AuditTrustedResult,
)
from coordination.worker.pr_cluster_prepare import (
    OPERATION_ID as PREPARE_OPERATION_ID,
    PREPARE_AUDIT_SCHEMA,
    PrepareAuditResult,
)
from coordination.worker.pr_cluster_protocol import ProtocolError
from coordination.worker.pr_cluster_receipt import build_local_receipt
from coordination.worker.pr_cluster_receipt_transport import (
    parse_receipt_comment,
    serialize_receipt_comment,
)

ROOT = Path(__file__).resolve().parents[2]
CONTRACTS = ROOT / "packages" / "contracts" / "v1"

_OWNER = "FrancescoCognome"
_REPO = "termoose"
_REPOSITORY = f"{_OWNER}/{_REPO}"
_REPOSITORY_ID = 1473002773
_NUMBER = 216
_BASE_REF = "main"
_BASE_SHA = "a" * 40
_HEAD_REF = "feat/tab-local-receipt-builder"
_HEAD_SHA = "b" * 40
_REQUEST_ID = "11111111-1111-4111-8111-111111111111"
_RECEIPT_ID = "22222222-2222-4222-8222-222222222222"
_REPORTED_AT = "2026-12-25T19:30:00+01:00"


def _validator(stem: str):
    schema = json.loads(
        (CONTRACTS / f"{stem}-v1.schema.json").read_text(encoding="utf-8")
    )
    return Draft202012Validator(schema, format_checker=FormatChecker())


def _request(operation_ids=None):
    return {
        "contract": "tab.pr-cluster-request",
        "contract_version": "1.0",
        "request_id": _REQUEST_ID,
        "requested_at": "2026-12-25T19:25:00+01:00",
        "repository": _REPOSITORY,
        "repository_id": _REPOSITORY_ID,
        "pull_request": {
            "number": _NUMBER,
            "base": {"ref": _BASE_REF, "sha": _BASE_SHA},
            "head": {"ref": _HEAD_REF, "sha": _HEAD_SHA},
        },
        "operation_ids": (
            [PREPARE_OPERATION_ID, AUDIT_OPERATION_ID]
            if operation_ids is None else operation_ids
        ),
    }


def _prepare_result(**changes):
    result = PrepareAuditResult(
        schema=PREPARE_AUDIT_SCHEMA,
        operation_id=PREPARE_OPERATION_ID,
        status="prepared",
        repository=_REPOSITORY,
        repository_id=_REPOSITORY_ID,
        pull_request_number=_NUMBER,
        base_ref=_BASE_REF,
        base_sha=_BASE_SHA,
        head_ref=_HEAD_REF,
        head_sha=_HEAD_SHA,
        tree_sha="c" * 40,
        tree_entry_count=3,
        tree_file_count=2,
        tree_total_file_bytes=128,
        tree_max_file_bytes=96,
        tree_max_path_depth=2,
        auditor_preflight="passed",
        workspace_name=f"pr-{_NUMBER}-{_HEAD_SHA[:12]}",
        workspace_head_sha=_HEAD_SHA,
        workspace_detached=True,
        workspace_private=True,
        github_mutations="none",
        fetch_credential="discarded-after-fetch",
        reason=None,
    )
    return replace(result, **changes)


def _audit_result(**changes):
    result = AuditTrustedResult(
        schema=AUDIT_TRUSTED_SCHEMA,
        operation_id=AUDIT_OPERATION_ID,
        status="passed",
        repository=_REPOSITORY,
        pull_request_number=_NUMBER,
        base_sha=_BASE_SHA,
        head_sha=_HEAD_SHA,
        workspace_name=f"pr-{_NUMBER}-{_HEAD_SHA[:12]}",
        auditor_preflight="passed",
        audit_status="passed",
        exit_code=0,
        duration_ms=25,
        output_bytes=512,
        identity_matches=True,
        findings_count=0,
        checks_count=8,
        github_access="none",
        workspace_mutations="none",
        reason=None,
    )
    return replace(result, **changes)


_DEFAULT_AUDIT = object()


class LocalReceiptBuilderTests(unittest.TestCase):
    def setUp(self):
        self.request_validator = _validator("tab-pr-cluster-request")
        self.receipt_validator = _validator("tab-pr-cluster-receipt")

    def build(self, request=None, prepare=None, audit=_DEFAULT_AUDIT, **overrides):
        args = {
            "request": _request() if request is None else request,
            "prepare_result": _prepare_result() if prepare is None else prepare,
            "audit_result": _audit_result() if audit is _DEFAULT_AUDIT else audit,
            "receipt_id": _RECEIPT_ID,
            "reported_at": _REPORTED_AT,
            "request_validator": self.request_validator,
            "receipt_validator": self.receipt_validator,
        }
        args.update(overrides)
        return build_local_receipt(**args)

    def test_passed_audit_builds_v1_receipt_and_round_trips_without_transformation(self):
        receipt = self.build()
        self.assertEqual(receipt["status"], "completed")
        self.assertEqual(
            receipt["outcomes"],
            {
                PREPARE_OPERATION_ID: {"status": "succeeded"},
                AUDIT_OPERATION_ID: {
                    "status": "succeeded",
                    "audit_status": "passed",
                },
            },
        )
        comment = serialize_receipt_comment(
            _request(),
            receipt,
            request_validator=self.request_validator,
            receipt_validator=self.receipt_validator,
        )
        parsed = parse_receipt_comment(
            comment,
            _request(),
            request_validator=self.request_validator,
            receipt_validator=self.receipt_validator,
        )
        self.assertEqual(parsed, receipt)

    def test_anonymous_fetch_result_builds_a_completed_receipt(self):
        receipt = self.build(prepare=_prepare_result(fetch_credential="not-read"))
        self.assertEqual(receipt["status"], "completed")
        self.assertEqual(
            receipt["outcomes"][PREPARE_OPERATION_ID],
            {"status": "succeeded"},
        )

    def test_findings_are_a_successful_execution_outcome_not_a_failed_operation(self):
        receipt = self.build(audit=_audit_result(
            status="findings", audit_status="findings",
            exit_code=1, findings_count=2,
        ))
        self.assertEqual(receipt["status"], "completed")
        self.assertEqual(
            receipt["outcomes"][AUDIT_OPERATION_ID],
            {"status": "succeeded", "audit_status": "findings"},
        )

    def test_blocked_prepare_produces_partial_blocked_receipt(self):
        request = _request()
        prepare = _prepare_result(
            status="blocked",
            base_ref=None,
            head_ref=None,
            auditor_preflight="not-run",
            workspace_name=None,
            workspace_head_sha=None,
            workspace_detached=False,
            workspace_private=False,
            fetch_credential="not-read",
            reason="pinned snapshot unavailable",
        )
        receipt = self.build(request=request, prepare=prepare, audit=None)
        self.assertEqual(receipt["status"], "blocked")
        self.assertEqual(
            receipt["outcomes"],
            {PREPARE_OPERATION_ID: {"status": "blocked"}},
        )

    def test_blocked_audit_is_reported_as_blocked_after_successful_prepare(self):
        receipt = self.build(audit=_audit_result(
            status="blocked",
            audit_status="blocked",
            exit_code=None,
            identity_matches=False,
            auditor_preflight="blocked",
            reason="workspace precondition failed",
        ))
        self.assertEqual(receipt["status"], "blocked")
        self.assertEqual(
            receipt["outcomes"][AUDIT_OPERATION_ID],
            {"status": "blocked", "audit_status": "blocked"},
        )

    def test_prepare_only_request_is_supported(self):
        request = _request([PREPARE_OPERATION_ID])
        receipt = self.build(request=request, audit=None)
        self.assertEqual(receipt["status"], "completed")
        self.assertEqual(
            receipt["outcomes"],
            {PREPARE_OPERATION_ID: {"status": "succeeded"}},
        )

    def test_snapshot_is_not_falsely_reported_as_a_separate_stage(self):
        request = _request([
            "tab.pr.snapshot.v1", PREPARE_OPERATION_ID, AUDIT_OPERATION_ID
        ])
        with self.assertRaises(ProtocolError):
            self.build(request=request)

    def test_rejects_reversed_or_unsupported_operation_order(self):
        request = _request([AUDIT_OPERATION_ID, PREPARE_OPERATION_ID])
        with self.assertRaises(ProtocolError):
            self.build(request=request)

    def test_rejects_prepare_identity_mismatch(self):
        with self.assertRaises(ProtocolError):
            self.build(prepare=_prepare_result(head_sha="d" * 40))

    def test_rejects_incomplete_or_over_budget_prepared_tree_metadata(self):
        for changes in (
            {"tree_sha": "short"},
            {"tree_entry_count": None},
            {"tree_file_count": 5001},
            {"tree_total_file_bytes": -1},
            {"tree_max_file_bytes": 6 * 1024 * 1024},
            {"tree_max_path_depth": 33},
        ):
            with self.subTest(changes=changes), self.assertRaises(ProtocolError):
                self.build(prepare=_prepare_result(**changes))

    def test_rejects_audit_identity_mismatch(self):
        with self.assertRaises(ProtocolError):
            self.build(audit=_audit_result(base_sha="d" * 40))

    def test_rejects_audit_workspace_mismatch(self):
        with self.assertRaises(ProtocolError):
            self.build(audit=_audit_result(workspace_name="other-workspace"))

    def test_successful_prepare_requires_requested_audit_result(self):
        with self.assertRaises(ProtocolError):
            self.build(audit=None)

    def test_rejects_audit_result_when_audit_was_not_requested(self):
        request = _request([PREPARE_OPERATION_ID])
        with self.assertRaises(ProtocolError):
            self.build(request=request, audit=_audit_result())

    def test_rejects_audit_after_blocked_prepare(self):
        prepare = _prepare_result(status="blocked", reason="blocked")
        with self.assertRaises(ProtocolError):
            self.build(prepare=prepare, audit=_audit_result())

    def test_rejects_unexpected_effects_in_stage_results(self):
        with self.assertRaises(ProtocolError):
            self.build(prepare=_prepare_result(github_mutations="performed"))
        with self.assertRaises(ProtocolError):
            self.build(audit=_audit_result(github_access="read"))

    def test_rejects_noncanonical_receipt_uuid_and_invalid_timestamp(self):
        with self.assertRaises(ProtocolError):
            self.build(receipt_id="AAAAAAAA-AAAA-4AAA-8AAA-AAAAAAAAAAAA")
        with self.assertRaises(ProtocolError):
            self.build(reported_at="not-a-timestamp")

    def test_rejects_invalid_request_schema(self):
        request = copy.deepcopy(_request())
        request["repository_id"] = 1
        with self.assertRaises(ProtocolError):
            self.build(request=request)


if __name__ == "__main__":
    unittest.main()
