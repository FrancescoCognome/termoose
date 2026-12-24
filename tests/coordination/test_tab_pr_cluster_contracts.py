from __future__ import annotations

import json
from pathlib import Path
import unittest

from jsonschema import Draft202012Validator, FormatChecker


ROOT = Path(__file__).resolve().parents[2]
CONTRACTS = ROOT / "packages" / "contracts" / "v1"
OPERATIONS = {
    "tab.pr.snapshot.v1",
    "tab.pr.prepare_audit.v1",
    "tab.pr.audit_trusted.v1",
    "tab.pr.publish_receipt.v1",
    "tab.pr.reconcile_receipt.v1",
    "tab.pr.dequeue_ready.v1",
    "tab.pr.requeue_ready.v1",
}


def load_contract(stem: str):
    schema_path = CONTRACTS / f"{stem}-v1.schema.json"
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    return Draft202012Validator(schema, format_checker=FormatChecker())


def load_example(kind: str, stem: str):
    path = CONTRACTS / "examples" / kind / f"{stem}.json"
    return json.loads(path.read_text(encoding="utf-8"))


class TabPrClusterContractTests(unittest.TestCase):
    def setUp(self):
        self.request_validator = load_contract("tab-pr-cluster-request")
        self.receipt_validator = load_contract("tab-pr-cluster-receipt")
        self.request = load_example("valid", "tab-pr-cluster-request")
        self.receipt = load_example("valid", "tab-pr-cluster-receipt")

    def test_published_examples_match_their_contracts(self):
        self.request_validator.validate(self.request)
        self.receipt_validator.validate(self.receipt)

    def test_invalid_examples_are_rejected(self):
        self.assertTrue(list(self.request_validator.iter_errors(
            load_example("invalid", "tab-pr-cluster-request")
        )))
        self.assertTrue(list(self.receipt_validator.iter_errors(
            load_example("invalid", "tab-pr-cluster-receipt")
        )))

    def test_request_rejects_duplicate_or_unknown_operation_ids(self):
        duplicate = dict(self.request, operation_ids=[
            "tab.pr.snapshot.v1", "tab.pr.snapshot.v1"
        ])
        unknown = dict(self.request, operation_ids=["tab.pr.execute_shell.v1"])
        self.assertTrue(list(self.request_validator.iter_errors(duplicate)))
        self.assertTrue(list(self.request_validator.iter_errors(unknown)))

    def test_request_rejects_malformed_git_branch_refs(self):
        for ref in ("feat/a//b", "feat/../b", "feat/a..b", "feat/a/", "feat/.hidden", "feat/a.lock"):
            candidate = dict(self.request)
            candidate["pull_request"] = dict(self.request["pull_request"])
            candidate["pull_request"]["head"] = dict(self.request["pull_request"]["head"], ref=ref)
            self.assertTrue(list(self.request_validator.iter_errors(candidate)), msg=ref)

    def test_request_does_not_accept_command_or_grant_fields(self):
        for field in ("command", "argv", "script", "authorization", "grant", "token"):
            candidate = dict(self.request, **{field: "untrusted"})
            self.assertTrue(
                list(self.request_validator.iter_errors(candidate)),
                msg=f"unexpected field accepted: {field}",
            )

    def test_receipt_rejects_local_paths_device_ids_and_raw_logs(self):
        for field in ("local_path", "device_id", "serial_number", "raw_log", "token"):
            candidate = dict(self.receipt, **{field: "must-not-be-published"})
            self.assertTrue(
                list(self.receipt_validator.iter_errors(candidate)),
                msg=f"unexpected field accepted: {field}",
            )

    def test_audit_outcome_keeps_execution_and_audit_status_separate(self):
        candidate = dict(self.receipt)
        candidate["outcomes"] = {
            "tab.pr.audit_trusted.v1": {"status": "succeeded"}
        }
        self.assertTrue(list(self.receipt_validator.iter_errors(candidate)))
        candidate["outcomes"]["tab.pr.audit_trusted.v1"]["audit_status"] = "findings"
        self.receipt_validator.validate(candidate)

    def test_receipt_outcomes_are_keyed_by_allowlisted_operation_ids(self):
        invalid = dict(self.receipt)
        invalid["outcomes"] = {
            "tab.pr.snapshot.v1": {"status": "succeeded"},
            "tab.pr.not_registered.v1": {"status": "succeeded"},
        }
        self.assertTrue(list(self.receipt_validator.iter_errors(invalid)))

    def test_repository_identity_is_pinned_by_name_and_numeric_id(self):
        for document in (self.request, self.receipt):
            self.assertEqual(document["repository"], "FrancescoCognome/termoose")
            self.assertEqual(document["repository_id"], 1473002773)
        for document, validator in ((self.request, self.request_validator), (self.receipt, self.receipt_validator)):
            candidate = dict(document, repository_id=1)
            self.assertTrue(list(validator.iter_errors(candidate)))

    def test_request_operation_allowlist_is_closed(self):
        schema_ops = set(
            self.request_validator.schema["properties"]["operation_ids"]["items"]["enum"]
        )
        self.assertEqual(schema_ops, OPERATIONS)


if __name__ == "__main__":
    unittest.main()
