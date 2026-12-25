from __future__ import annotations

import json
import tempfile
import unittest
from dataclasses import asdict, replace
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

from coordination.worker.pr_cluster_audit_stage import (
    AUDIT_TRUSTED_SCHEMA,
    OPERATION_ID as AUDIT_OPERATION_ID,
    AuditTrustedResult,
)
from coordination.worker.pr_cluster_consumer import (
    PrClusterConsumerResult,
    run_audit_only_cluster,
)
from coordination.worker.pr_cluster_handoff import PrepareAuditHandoffError
from coordination.worker.pr_cluster_prepare import (
    OPERATION_ID as PREPARE_OPERATION_ID,
    PREPARE_AUDIT_SCHEMA,
    PrepareAuditResult,
)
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


def _prepare_result(status="prepared", **changes):
    result = PrepareAuditResult(
        schema=PREPARE_AUDIT_SCHEMA,
        operation_id=PREPARE_OPERATION_ID,
        status=status,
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
        auditor_preflight="passed" if status == "prepared" else "blocked",
        workspace_name=f"pr-{_NUMBER}-{_HEAD_SHA[:12]}" if status == "prepared" else None,
        workspace_head_sha=_HEAD_SHA if status == "prepared" else None,
        workspace_detached=status == "prepared",
        workspace_private=status == "prepared",
        github_mutations="none",
        fetch_credential="discarded-after-fetch" if status == "prepared" else "not-read",
        reason=None if status == "prepared" else "trusted preflight blocked",
    )
    return replace(result, **changes)


def _audit_result(status="passed", **changes):
    result = AuditTrustedResult(
        schema=AUDIT_TRUSTED_SCHEMA,
        operation_id=AUDIT_OPERATION_ID,
        status=status,
        repository=_REPOSITORY,
        pull_request_number=_NUMBER,
        base_sha=_BASE_SHA,
        head_sha=_HEAD_SHA,
        workspace_name=f"pr-{_NUMBER}-{_HEAD_SHA[:12]}",
        auditor_preflight="passed" if status != "blocked" else "not-run",
        audit_status=status,
        exit_code=0 if status == "passed" else 1,
        duration_ms=25,
        output_bytes=128,
        identity_matches=status != "blocked",
        findings_count=0 if status == "passed" else 1,
        checks_count=4,
        github_access="none",
        workspace_mutations="none",
        reason=None if status != "blocked" else "audit blocked",
    )
    return replace(result, **changes)


class AnonymousClient:
    token = None


class ConsumerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name) / "home"
        self.home.mkdir(mode=0o700)
        self.home.chmod(0o700)
        self.request_validator = _validator("tab-pr-cluster-request")
        self.receipt_validator = _validator("tab-pr-cluster-receipt")
        self.client = AnonymousClient()
        self.calls = []

    def tearDown(self):
        self.temp.cleanup()

    def invoke(self, *, request=None, prepare=None, audit=None, handoff=None, **overrides):
        def prepare_runner(**kwargs):
            lease = kwargs["lock_lease"]
            lease.assert_active(self.home)
            self.calls.append("prepare")
            return prepare or _prepare_result()

        def handoff_builder(result, **kwargs):
            self.calls.append("handoff")
            if handoff == "raise":
                raise PrepareAuditHandoffError("synthetic handoff mismatch")
            return object()

        def audit_runner(**kwargs):
            kwargs["lock_lease"].assert_active(self.home)
            self.calls.append("audit")
            return audit or _audit_result()

        args = {
            "request": request or _request(),
            "home": self.home,
            "owner": _OWNER,
            "repo": _REPO,
            "repository_id": _REPOSITORY_ID,
            "client": self.client,
            "trusted_auditor_root": self.home / ".local/opt/auditor",
            "token_file": self.home / ".config/termoose/read.token",
            "receipt_id": _RECEIPT_ID,
            "reported_at": _REPORTED_AT,
            "request_validator": self.request_validator,
            "receipt_validator": self.receipt_validator,
            "prepare_runner": prepare_runner,
            "handoff_builder": handoff_builder,
            "audit_runner": audit_runner,
        }
        args.update(overrides)
        return run_audit_only_cluster(**args)

    def test_prepare_handoff_audit_share_one_live_lease_and_receipt_roundtrips(self):
        result = self.invoke()
        self.assertIsInstance(result, PrClusterConsumerResult)
        self.assertEqual(result.status, "completed")
        self.assertEqual(self.calls, ["prepare", "handoff", "audit"])
        self.assertEqual(
            list(result.receipt["outcomes"]),
            [PREPARE_OPERATION_ID, AUDIT_OPERATION_ID],
        )
        comment = serialize_receipt_comment(
            _request(),
            result.receipt,
            request_validator=self.request_validator,
            receipt_validator=self.receipt_validator,
        )
        parsed = parse_receipt_comment(
            comment,
            _request(),
            request_validator=self.request_validator,
            receipt_validator=self.receipt_validator,
        )
        self.assertEqual(parsed, result.receipt)

    def test_prepare_blocked_skips_handoff_and_audit_and_returns_blocked_receipt(self):
        result = self.invoke(prepare=_prepare_result("blocked"))
        self.assertEqual(result.status, "blocked")
        self.assertEqual(self.calls, ["prepare"])
        self.assertIsNone(result.audit_result)
        self.assertEqual(
            result.receipt["outcomes"],
            {PREPARE_OPERATION_ID: {"status": "blocked"}},
        )

    def test_prepare_only_request_does_not_invoke_handoff_or_audit(self):
        result = self.invoke(request=_request([PREPARE_OPERATION_ID]))
        self.assertEqual(result.status, "completed")
        self.assertEqual(self.calls, ["prepare"])
        self.assertEqual(list(result.receipt["outcomes"]), [PREPARE_OPERATION_ID])

    def test_audit_findings_are_preserved_without_being_misreported_as_failure(self):
        result = self.invoke(audit=_audit_result("findings"))
        self.assertEqual(result.status, "completed")
        self.assertEqual(
            result.receipt["outcomes"][AUDIT_OPERATION_ID],
            {"status": "succeeded", "audit_status": "findings"},
        )

    def test_handoff_failure_becomes_explicit_blocked_audit_outcome(self):
        result = self.invoke(handoff="raise")
        self.assertEqual(result.status, "blocked")
        self.assertEqual(self.calls, ["prepare", "handoff"])
        self.assertEqual(
            result.receipt["outcomes"][AUDIT_OPERATION_ID],
            {"status": "blocked", "audit_status": "blocked"},
        )

    def test_audit_exception_becomes_explicit_blocked_outcome(self):
        def explode(**kwargs):
            kwargs["lock_lease"].assert_active(self.home)
            self.calls.append("audit")
            raise RuntimeError(f"failure at {self.home}/private path")

        result = self.invoke(audit_runner=explode)
        self.assertEqual(result.status, "blocked")
        self.assertEqual(self.calls, ["prepare", "handoff", "audit"])
        self.assertEqual(
            result.receipt["outcomes"][AUDIT_OPERATION_ID],
            {"status": "blocked", "audit_status": "blocked"},
        )
        self.assertNotIn(str(self.home), json.dumps(asdict(result)))

    def test_invalid_operation_order_is_rejected_before_stage_invocation(self):
        result = self.invoke(request=_request([AUDIT_OPERATION_ID, PREPARE_OPERATION_ID]))
        self.assertEqual(result.status, "blocked")
        self.assertIsNone(result.receipt)
        self.assertEqual(self.calls, [])

    def test_request_cannot_select_another_repository_or_repository_id(self):
        bad = _request()
        bad["repository_id"] = 1
        result = self.invoke(request=bad)
        self.assertEqual(result.status, "blocked")
        self.assertEqual(self.calls, [])

    def test_authenticated_client_is_rejected_before_lock_or_stage(self):
        class AuthenticatedClient:
            token = "must-not-be-read-or-echoed"

        result = self.invoke(client=AuthenticatedClient())
        self.assertEqual(result.status, "blocked")
        self.assertIsNone(result.receipt)
        self.assertEqual(self.calls, [])
        self.assertNotIn("must-not-be-read", json.dumps(asdict(result)))

    def test_unexpected_prepare_exception_is_sanitized_and_does_not_echo_paths(self):
        def explode(**kwargs):
            raise RuntimeError(f"failure at {self.home}/secret with token=hidden")

        result = self.invoke(prepare_runner=explode)
        self.assertEqual(result.status, "blocked")
        self.assertIsNone(result.receipt)
        self.assertNotIn(str(self.home), json.dumps(asdict(result)))
        self.assertNotIn("hidden", json.dumps(asdict(result)))


if __name__ == "__main__":
    unittest.main()
