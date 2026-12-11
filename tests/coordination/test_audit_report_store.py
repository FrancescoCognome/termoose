from __future__ import annotations

import json
import io
import os
from pathlib import Path
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

from coordination.worker.audit_report_store import (
    ReportStoreError, delete_report, list_reports, load_report, prune_reports, save_report,
)


class PrivateAuditReportStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.home = Path(self.temp.name) / "home"
        self.home.mkdir(mode=0o700)
        self.home.chmod(0o700)
        self.patch_home = patch("coordination.worker.audit_report_store.Path.home",
                                return_value=self.home)
        self.patch_home.start()
        self.addCleanup(self.patch_home.stop)
        self.report = {
            "schema": "TAB-repository-audit-v1",
            "report_id": "a" * 32,
            "generated_at": "2026-12-11T00:00:00Z",
            "repository": {"root": str(Path(self.temp.name) / "repo"),
                           "head": "b" * 40, "working_tree": "clean"},
            "status": "passed",
            "findings": [],
            "execution": "not-performed",
            "goose": "not-invoked",
            "network": "not-used",
            "repository_mutations": "none",
        }

    def tearDown(self):
        self.temp.cleanup()

    def test_save_fails_closed_when_hard_link_is_unavailable(self):
        with patch("coordination.worker.audit_report_store.os.link", None):
            with self.assertRaisesRegex(ReportStoreError, "hard-link publication is unavailable"):
                save_report(self.report)
        self.assertFalse((self.home / ".termoose").exists())

    def test_list_does_not_create_storage_directory(self):
        self.assertEqual(list_reports(), [])
        self.assertFalse((self.home / ".termoose").exists())

    def test_save_uses_private_directories_and_atomic_report_file(self):
        path = save_report(self.report)
        self.assertTrue(path.is_file())
        self.assertEqual(path.parent.stat().st_mode & 0o777, 0o700)
        self.assertEqual(path.parent.parent.stat().st_mode & 0o777, 0o700)
        self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertEqual(path.stat().st_nlink, 1)
        self.assertEqual(json.loads(path.read_text(encoding="utf-8")), self.report)

    def test_default_store_does_not_overwrite_existing_report_id(self):
        path = save_report(self.report)
        before = path.read_bytes()
        changed = dict(self.report)
        changed["status"] = "findings"
        with self.assertRaises(ReportStoreError):
            save_report(changed)
        self.assertEqual(path.read_bytes(), before)

    def test_storage_is_rejected_when_it_overlaps_audited_checkout(self):
        with self.assertRaises(ReportStoreError):
            save_report(self.report, repository=self.home)

    def test_symlinked_private_directory_is_rejected(self):
        outside = Path(self.temp.name) / "outside"
        outside.mkdir(mode=0o700)
        (self.home / ".termoose").symlink_to(outside, target_is_directory=True)
        with self.assertRaises(ReportStoreError):
            save_report(self.report)
        self.assertEqual(list(outside.iterdir()), [])

    def test_symlinked_report_is_never_followed_or_deleted(self):
        path = save_report(self.report)
        target = Path(self.temp.name) / "outside.json"
        target.write_text('{"private":"outside"}', encoding="utf-8")
        path.unlink()
        path.symlink_to(target)
        with self.assertRaises(ReportStoreError):
            load_report(self.report["report_id"])
        with self.assertRaises(ReportStoreError):
            delete_report(self.report["report_id"])
        self.assertEqual(target.read_text(encoding="utf-8"), '{"private":"outside"}')

    def test_list_show_and_explicit_delete(self):
        path = save_report(self.report)
        self.assertEqual(load_report(self.report["report_id"]), self.report)
        listed = list_reports()
        self.assertEqual(len(listed), 1)
        self.assertEqual(listed[0]["report_id"], self.report["report_id"])
        delete_report(self.report["report_id"])
        self.assertFalse(path.exists())
        self.assertEqual(list_reports(), [])

    def test_corrupt_json_is_not_shown_or_deleted(self):
        path = save_report(self.report)
        path.write_text('{"schema":"TAB-repository-audit-v1","report_id":"' +
                        self.report["report_id"] + '","report_id":"duplicate"}', encoding="utf-8")
        path.chmod(0o600)
        with self.assertRaises(ReportStoreError):
            load_report(self.report["report_id"])
        with self.assertRaises(ReportStoreError):
            delete_report(self.report["report_id"])
        self.assertTrue(path.exists())

    def test_oversized_report_is_rejected(self):
        path = save_report(self.report)
        with path.open("wb") as stream:
            stream.write(b"x" * (4 * 1024 * 1024 + 1))
        path.chmod(0o600)
        with self.assertRaises(ReportStoreError):
            load_report(self.report["report_id"])

    def test_explicit_retention_prune_uses_file_mtime(self):
        old = save_report(self.report)
        newer_report = dict(self.report)
        newer_report["report_id"] = "c" * 32
        newer = save_report(newer_report)
        now = 2_000_000_000.0
        os.utime(old, (now - 10 * 86400, now - 10 * 86400))
        os.utime(newer, (now - 2 * 86400, now - 2 * 86400))
        removed = prune_reports(retention_days=7, now=now)
        self.assertEqual(removed, [self.report["report_id"]])
        self.assertFalse(old.exists())
        self.assertTrue(newer.exists())

    def test_store_total_byte_and_report_count_limits_are_enforced(self):
        from coordination.worker import audit_report_store
        first = save_report(self.report)
        second_report = dict(self.report)
        second_report["report_id"] = "d" * 32
        with patch.object(audit_report_store, "MAX_TOTAL_REPORT_BYTES", first.stat().st_size):
            with self.assertRaises(ReportStoreError):
                save_report(second_report)
        with patch.object(audit_report_store, "MAX_REPORTS", 1):
            with self.assertRaises(ReportStoreError):
                save_report(second_report)

    def test_listing_enforces_aggregate_byte_limit(self):
        from coordination.worker import audit_report_store
        first = save_report(self.report)
        second_report = dict(self.report)
        second_report["report_id"] = "e" * 32
        second = save_report(second_report)
        combined = first.stat().st_size + second.stat().st_size
        with patch.object(audit_report_store, "MAX_TOTAL_REPORT_BYTES", combined - 1):
            with self.assertRaises(ReportStoreError):
                list_reports()


    def test_retention_bounds_are_enforced(self):
        for days in (0, -1, 3651, True):
            with self.subTest(days=days), self.assertRaises(ReportStoreError):
                prune_reports(retention_days=days)

    def test_invalid_report_schema_and_identifier_are_rejected(self):
        invalid = dict(self.report)
        invalid["report_id"] = "../outside"
        with self.assertRaises(ReportStoreError):
            save_report(invalid)
        invalid = dict(self.report)
        invalid["schema"] = "unknown"
        with self.assertRaises(ReportStoreError):
            save_report(invalid)

    def test_cli_show_and_list_are_explicit_read_only_operations(self):
        from coordination.worker.readonly_auditor import main
        report = dict(self.report)
        report["status"] = "findings"
        save_report(report)
        output = io.StringIO()
        with redirect_stdout(output):
            show_exit = main(["--show-report", report["report_id"]])
        self.assertEqual(show_exit, 0)
        self.assertEqual(json.loads(output.getvalue())["status"], "findings")
        output = io.StringIO()
        with redirect_stdout(output):
            list_exit = main(["--list-reports"])
        self.assertEqual(list_exit, 0)
        self.assertEqual(json.loads(output.getvalue())["reports"][0]["report_id"],
                         report["report_id"])


if __name__ == "__main__":
    unittest.main()
