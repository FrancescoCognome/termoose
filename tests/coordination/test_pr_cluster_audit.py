from __future__ import annotations

import unittest

from coordination.worker.pr_audit import PrAuditResult
from coordination.worker.pr_cluster_audit import validate_pinned_audit_result


class PinnedAuditValidationTests(unittest.TestCase):
    def make_audit(self, *, status="completed", exit_code=0, report_status="passed",
                   repository_head="a" * 40, base_sha="b" * 40,
                   head_sha="a" * 40, whitespace="passed"):
        report = None if report_status is None else {
            "status": report_status,
            "repository": {"head": repository_head},
            "pr_diff": {
                "base_sha": base_sha,
                "head_sha": head_sha,
                "whitespace_check": whitespace,
            },
        }
        return PrAuditResult(
            status=status, exit_code=exit_code, duration_ms=1,
            output_bytes=1, report=report,
        )

    def validate(self, audit):
        return validate_pinned_audit_result(
            audit=audit, expected_base_sha="b" * 40,
            expected_head_sha="a" * 40,
        )

    def test_matching_passed_report_is_consistent(self):
        result = self.validate(self.make_audit())
        self.assertTrue(result.identity_matches)
        self.assertTrue(result.consistent)
        self.assertEqual(result.report_status, "passed")

    def test_matching_findings_report_is_consistent_with_findings_exit_code(self):
        result = self.validate(self.make_audit(report_status="findings", exit_code=1))
        self.assertTrue(result.identity_matches)
        self.assertTrue(result.consistent)

    def test_wrong_repository_head_is_not_consistent(self):
        result = self.validate(self.make_audit(repository_head="c" * 40))
        self.assertFalse(result.identity_matches)
        self.assertFalse(result.consistent)

    def test_wrong_base_or_head_sha_is_not_consistent(self):
        for kwargs in ({"base_sha": "c" * 40}, {"head_sha": "c" * 40}):
            with self.subTest(kwargs=kwargs):
                result = self.validate(self.make_audit(**kwargs))
                self.assertFalse(result.identity_matches)
                self.assertFalse(result.consistent)

    def test_invalid_whitespace_status_is_not_consistent(self):
        result = self.validate(self.make_audit(whitespace="unknown"))
        self.assertFalse(result.identity_matches)
        self.assertFalse(result.consistent)

    def test_malformed_nested_report_is_rejected_without_exception(self):
        audit = PrAuditResult(
            status="completed", exit_code=0, duration_ms=1,
            output_bytes=1,
            report={"status": "passed", "repository": [], "pr_diff": "invalid"},
        )
        result = self.validate(audit)
        self.assertFalse(result.identity_matches)
        self.assertFalse(result.consistent)

    def test_non_string_whitespace_status_is_rejected_without_exception(self):
        audit = PrAuditResult(
            status="completed", exit_code=0, duration_ms=1,
            output_bytes=1,
            report={
                "status": "passed",
                "repository": {"head": "a" * 40},
                "pr_diff": {
                    "base_sha": "b" * 40, "head_sha": "a" * 40,
                    "whitespace_check": [],
                },
            },
        )
        result = self.validate(audit)
        self.assertFalse(result.identity_matches)
        self.assertFalse(result.consistent)

    def test_non_string_status_is_rejected_without_exception(self):
        audit = PrAuditResult(
            status="completed", exit_code=0, duration_ms=1,
            output_bytes=1,
            report={
                "status": [],
                "repository": {"head": "a" * 40},
                "pr_diff": {
                    "base_sha": "b" * 40, "head_sha": "a" * 40,
                    "whitespace_check": "passed",
                },
            },
        )
        result = self.validate(audit)
        self.assertTrue(result.identity_matches)
        self.assertFalse(result.consistent)
        self.assertIsNone(result.report_status)

    def test_missing_report_or_incomplete_audit_is_not_consistent(self):
        missing = self.validate(self.make_audit(report_status=None))
        incomplete = self.validate(self.make_audit(status="blocked"))
        self.assertFalse(missing.consistent)
        self.assertFalse(incomplete.consistent)

    def test_exit_code_mismatch_is_not_consistent(self):
        result = self.validate(self.make_audit(exit_code=1))
        self.assertTrue(result.identity_matches)
        self.assertFalse(result.consistent)


if __name__ == "__main__":
    unittest.main()
