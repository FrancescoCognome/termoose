from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import validate_repo


class DocumentationCatalogValidationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        docs = self.root / "docs"
        docs.mkdir()
        (docs / "guide.md").write_text("# Guide\n", encoding="utf-8")
        self.manifest = {
            "documentation": ["guide.md"],
            "documentation_catalog": "documentation_catalog.json",
        }
        self.catalog = {
            "nominal_classification_complete": True,
            "content_review_complete": True,
            "status_vocabulary": ["CANONICO", "DA_CLASSIFICARE"],
            "content_review_vocabulary": [
                "classification_only_content_review_pending",
                "content_reviewed",
                "authored_or_reconciled",
                "distilled",
                "superseded_by_canonical",
            ],
            "coverage": {
                "manifest_document_count": 1,
                "tracked_entries": 1,
                "canonical_entries": 1,
                "pending_entries": 0,
                "historical_entries": 0,
                "registry_entries": 0,
                "proposal_entries": 0,
                "unclassified_entries": 0,
                "content_review_pending_entries": 0,
                "content_reviewed_entries": 1,
                "authored_or_reconciled_entries": 0,
                "distilled_entries": 0,
                "superseded_entries": 0,
                "catalog_self_excluded": True,
            },
            "entries": [
                {
                    "path": "docs/guide.md",
                    "domain": "test",
                    "role": "canonical_specification",
                    "status": "CANONICO",
                    "distillation_status": "maintain",
                    "classified_at": "2026-12-17",
                    "content_review_status": "content_reviewed",
                    "content_status_recorded_at": "2026-12-17",
                    "canonical_source": "docs/guide.md",
                }
            ],
        }
        self._write()
        self.errors: list[str] = []
        self.root_patch = patch.object(validate_repo, "ROOT", self.root)
        self.errors_patch = patch.object(validate_repo, "ERRORS", self.errors)
        self.root_patch.start()
        self.errors_patch.start()

    def tearDown(self) -> None:
        self.errors_patch.stop()
        self.root_patch.stop()
        self.temp.cleanup()

    def _write(self) -> None:
        (self.root / "docs/manifest.json").write_text(
            json.dumps(self.manifest), encoding="utf-8"
        )
        (self.root / "docs/documentation_catalog.json").write_text(
            json.dumps(self.catalog), encoding="utf-8"
        )

    def _validate(self) -> list[str]:
        self.errors.clear()
        validate_repo.validate_documentation_catalog()
        return list(self.errors)

    def test_valid_catalog_matches_markdown_manifest(self) -> None:
        self.assertEqual(self._validate(), [])

    def test_missing_manifest_entry_is_reported(self) -> None:
        self.manifest["documentation"] = ["guide.md", "missing.md"]
        self._write()
        errors = self._validate()
        self.assertTrue(any("missing from catalog" in error for error in errors))

    def test_duplicate_catalog_path_is_reported(self) -> None:
        self.catalog["entries"].append(dict(self.catalog["entries"][0]))
        self.catalog["coverage"]["tracked_entries"] = 2
        self._write()
        errors = self._validate()
        self.assertTrue(any("duplicate catalog path" in error for error in errors))

    def test_vocabulary_cannot_advertise_unimplemented_statuses(self) -> None:
        self.catalog["status_vocabulary"].extend(["SPECIFICA", "DA_VERIFICARE"])
        self._write()
        errors = self._validate()
        self.assertTrue(any("unsupported status in status_vocabulary" in error for error in errors))

    def test_unknown_status_is_reported(self) -> None:
        self.catalog["entries"][0]["status"] = "MAGIC"
        self._write()
        errors = self._validate()
        self.assertTrue(any("status_vocabulary" in error for error in errors))

    def test_status_without_coverage_counter_is_rejected(self) -> None:
        for status in ("SPECIFICA", "DA_VERIFICARE"):
            with self.subTest(status=status):
                self.catalog["status_vocabulary"].append(status)
                self.catalog["entries"][0]["status"] = status
                self._write()
                errors = self._validate()
                self.assertTrue(any("status has no coverage counter" in error for error in errors))
                self.catalog["status_vocabulary"].remove(status)
                self.catalog["entries"][0]["status"] = "CANONICO"
    def test_canonical_entry_requires_source(self) -> None:
        self.catalog["entries"][0]["canonical_source"] = None
        self._write()
        errors = self._validate()
        self.assertTrue(any("require canonical_source" in error for error in errors))

    def test_catalog_paths_cannot_escape_docs(self) -> None:
        self.catalog["entries"][0]["path"] = "docs/../README.md"
        self._write()
        errors = self._validate()
        self.assertTrue(any("safe repository-relative path" in error for error in errors))

    def test_coverage_counts_must_match_entries(self) -> None:
        self.catalog["coverage"]["canonical_entries"] = 7
        self._write()
        errors = self._validate()
        self.assertTrue(any("coverage.canonical_entries" in error for error in errors))

    def test_content_review_counts_must_match_entries(self) -> None:
        self.catalog["coverage"]["content_reviewed_entries"] = 0
        self._write()
        errors = self._validate()
        self.assertTrue(any("coverage.content_reviewed_entries" in error for error in errors))


    def test_content_status_date_is_separate_and_can_advance(self) -> None:
        self.catalog["entries"][0]["content_status_recorded_at"] = "2026-12-18"
        self._write()
        self.assertEqual(self._validate(), [])

    def test_content_status_date_must_be_valid_for_completed_status(self) -> None:
        self.catalog["entries"][0]["content_status_recorded_at"] = "not-a-date"
        self._write()
        errors = self._validate()
        self.assertTrue(any("content_status_recorded_at must use YYYY-MM-DD" in error for error in errors))

    def test_pending_content_review_has_no_completion_date(self) -> None:
        self.catalog["entries"][0]["content_review_status"] = "classification_only_content_review_pending"
        self.catalog["entries"][0]["content_status_recorded_at"] = "2026-12-17"
        self.catalog["coverage"]["content_reviewed_entries"] = 0
        self.catalog["coverage"]["content_review_pending_entries"] = 1
        self.catalog["content_review_complete"] = False
        self._write()
        errors = self._validate()
        self.assertTrue(any("must be null while content review is pending" in error for error in errors))

    def test_duplicate_json_keys_are_rejected(self) -> None:
        path = self.root / "docs/documentation_catalog.json"
        text = path.read_text(encoding="utf-8")
        text = text.replace(
            '"coverage": {',
            '"coverage": {"canonical_entries": 1,',
            1,
        )
        path.write_text(text, encoding="utf-8")
        errors = self._validate()
        self.assertTrue(any("duplicate JSON key" in error for error in errors))

    def test_authored_distilled_and_superseded_are_not_counted_as_reviewed(self) -> None:
        cases = {
            "authored_or_reconciled": "authored_or_reconciled_entries",
            "distilled": "distilled_entries",
            "superseded_by_canonical": "superseded_entries",
        }
        for status, counter in cases.items():
            with self.subTest(status=status):
                self.catalog["entries"][0]["content_review_status"] = status
                for key in (
                    "content_reviewed_entries",
                    "authored_or_reconciled_entries",
                    "distilled_entries",
                    "superseded_entries",
                ):
                    self.catalog["coverage"][key] = int(key == counter)
                self._write()
                self.assertEqual(self._validate(), [])

    def test_unknown_content_review_status_is_reported(self) -> None:
        self.catalog["entries"][0]["content_review_status"] = "MAGIC"
        self._write()
        errors = self._validate()
        self.assertTrue(any("content_review_status is not in content_review_vocabulary" in error for error in errors))

    def test_nominal_classification_flag_matches_unclassified_count(self) -> None:
        self.catalog["nominal_classification_complete"] = False
        self._write()
        errors = self._validate()
        self.assertTrue(any("nominal_classification_complete does not match" in error for error in errors))

    def test_content_review_flag_matches_pending_count(self) -> None:
        self.catalog["content_review_complete"] = False
        self._write()
        errors = self._validate()
        self.assertTrue(any("content_review_complete does not match" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
