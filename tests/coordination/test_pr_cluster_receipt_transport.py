"""Mock/offline tests for the TAB receipt comment transport helpers."""
from __future__ import annotations

import copy
import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

from coordination.worker.pr_cluster_protocol import ProtocolError
from coordination.worker.pr_cluster_receipt_transport import (
    MAX_RECEIPT_COMMENT_BYTES,
    find_receipt_comment,
    parse_receipt_comment,
    serialize_receipt_comment,
)

ROOT = Path(__file__).resolve().parents[2]
CONTRACTS = ROOT / "packages" / "contracts" / "v1"
FENCE = chr(96) * 3


def load_validator(stem: str):
    schema = json.loads(
        (CONTRACTS / f"{stem}-v1.schema.json").read_text(encoding="utf-8")
    )
    return Draft202012Validator(schema, format_checker=FormatChecker())


def load_example(stem: str) -> dict:
    return json.loads(
        (CONTRACTS / "examples" / "valid" / f"{stem}.json").read_text(encoding="utf-8")
    )


def envelope(request_id: str, payload: str) -> str:
    return (
        f"<!-- termoose-tab-receipt-v1 request={request_id} -->\n"
        f"{FENCE}json\n{payload}\n{FENCE}"
    )


class ReceiptTransportTests(unittest.TestCase):
    def setUp(self):
        self.request = load_example("tab-pr-cluster-request")
        self.receipt = load_example("tab-pr-cluster-receipt")
        self.request_validator = load_validator("tab-pr-cluster-request")
        self.receipt_validator = load_validator("tab-pr-cluster-receipt")
        self.request_id = self.request["request_id"]

    def serialize(self, request=None, receipt=None):
        return serialize_receipt_comment(
            self.request if request is None else request,
            self.receipt if receipt is None else receipt,
            request_validator=self.request_validator,
            receipt_validator=self.receipt_validator,
        )

    def parse(self, comment, request=None):
        return parse_receipt_comment(
            comment,
            self.request if request is None else request,
            request_validator=self.request_validator,
            receipt_validator=self.receipt_validator,
        )

    def test_round_trip_is_deterministic_and_exact(self):
        first = self.serialize()
        self.assertEqual(first, self.serialize())
        self.assertEqual(self.parse(first), self.receipt)
        self.assertLessEqual(len(first.encode("utf-8")), MAX_RECEIPT_COMMENT_BYTES)

    def test_marker_request_id_mismatch_is_rejected(self):
        comment = self.serialize().replace(
            self.request_id, "33333333-3333-4333-8333-333333333333", 1
        )
        with self.assertRaises(ProtocolError):
            self.parse(comment)

    def test_marker_receipt_request_id_mismatch_is_rejected(self):
        candidate = copy.deepcopy(self.receipt)
        candidate["request_id"] = "33333333-3333-4333-8333-333333333333"
        with self.assertRaises(ProtocolError):
            self.serialize(receipt=candidate)

    def test_duplicate_marker_in_envelope_is_rejected(self):
        comment = self.serialize()
        first_line = comment.splitlines()[0]
        with self.assertRaises(ProtocolError):
            self.parse(comment.replace("\n" + FENCE + "json", "\n" + first_line + "\n" + FENCE + "json"))

    def test_comment_over_16_kib_is_rejected_before_parsing(self):
        comment = self.serialize() + (" " * MAX_RECEIPT_COMMENT_BYTES)
        with self.assertRaisesRegex(ProtocolError, "16384-byte"):
            self.parse(comment)

    def test_comment_size_limit_counts_utf8_bytes_not_characters(self):
        multibyte_text = "é" * (MAX_RECEIPT_COMMENT_BYTES // 2 + 1)
        with self.assertRaisesRegex(ProtocolError, "16384-byte"):
            self.parse(multibyte_text)

    def test_duplicate_json_keys_are_rejected(self):
        payload = '{"contract":"tab.pr-cluster-receipt","contract":"tab.pr-cluster-receipt"}'
        with self.assertRaises(ProtocolError):
            self.parse(envelope(self.request_id, payload))

    def test_noncanonical_json_is_rejected(self):
        canonical = json.dumps(
            self.receipt, ensure_ascii=False, sort_keys=True,
            separators=(",", ":"), allow_nan=False,
        )
        noncanonical = canonical.replace(',"', ', "', 1)
        with self.assertRaisesRegex(ProtocolError, "canonical"):
            self.parse(envelope(self.request_id, noncanonical))

    def test_malformed_json_and_non_object_roots_are_rejected(self):
        for payload in ("{", "[]", "NaN"):
            with self.subTest(payload=payload):
                with self.assertRaises(ProtocolError):
                    self.parse(envelope(self.request_id, payload))

    def test_missing_multiple_or_extra_envelope_content_is_rejected(self):
        valid = self.serialize()
        cases = (
            valid.replace(FENCE + "json\n", "", 1),
            valid + "\nextra",
            valid + "\n" + FENCE + "json\n{}\n" + FENCE,
            "prefix\n" + valid,
            valid.replace(FENCE + "json", FENCE + "text", 1),
        )
        for candidate in cases:
            with self.subTest(candidate=candidate[:40]):
                with self.assertRaises(ProtocolError):
                    self.parse(candidate)

    def test_schema_invalid_receipt_is_rejected(self):
        candidate = copy.deepcopy(self.receipt)
        candidate["reported_at"] = "not-a-date"
        with self.assertRaises(ProtocolError):
            self.serialize(receipt=candidate)

    def test_schema_const_violation_receipt_is_rejected(self):
        candidate = copy.deepcopy(self.receipt)
        candidate["repository"] = "attacker/other-repo"
        with self.assertRaises(ProtocolError):
            self.serialize(receipt=candidate)

    def test_invalid_request_schema_is_rejected(self):
        candidate = copy.deepcopy(self.request)
        candidate["request_id"] = "not-a-uuid"
        with self.assertRaises(ProtocolError):
            self.serialize(request=candidate)

    def test_unrequested_outcome_is_rejected_by_cross_document_correlation(self):
        candidate = copy.deepcopy(self.receipt)
        candidate["outcomes"] = {"tab.pr.requeue_ready.v1": {"status": "succeeded"}}
        with self.assertRaises(ProtocolError):
            self.serialize(receipt=candidate)

    def test_receipt_identity_mismatch_is_rejected(self):
        candidate = copy.deepcopy(self.receipt)
        candidate["pull_request"]["number"] += 1
        with self.assertRaises(ProtocolError):
            self.serialize(receipt=candidate)

    def test_base_and_head_sha_mismatches_are_rejected(self):
        for field in ("base_sha", "head_sha"):
            with self.subTest(field=field):
                candidate = copy.deepcopy(self.receipt)
                candidate["pull_request"][field] = "c" * 40
                with self.assertRaises(ProtocolError):
                    self.serialize(receipt=candidate)

    def test_aggregate_status_inconsistency_is_rejected(self):
        candidate = copy.deepcopy(self.receipt)
        candidate["status"] = "failed"
        with self.assertRaises(ProtocolError):
            self.serialize(receipt=candidate)

    def test_selector_returns_none_for_absent_marker(self):
        self.assertIsNone(find_receipt_comment(["ordinary comment"], self.request_id))

    def test_selector_returns_the_unique_matching_comment(self):
        selected = self.serialize()
        self.assertEqual(
            find_receipt_comment(["unrelated", selected], self.request_id), selected
        )

    def test_selector_rejects_multiple_matching_markers(self):
        selected = self.serialize()
        with self.assertRaisesRegex(ProtocolError, "multiple"):
            find_receipt_comment([selected, selected], self.request_id)

    def test_selector_rejects_non_text_comment_bodies(self):
        with self.assertRaises(ProtocolError):
            find_receipt_comment(["ordinary", None], self.request_id)


if __name__ == "__main__":
    unittest.main()
