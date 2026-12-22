from __future__ import annotations

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import validate_repo


class RepositoryHygieneTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.docs = self.root / "docs"
        self.docs.mkdir()
        self.decisions = self.docs / "DECISIONS.md"
        self.doc = self.docs / "GUIDE.md"
        self.decisions.write_text(
            "# Decisioni\n\n**Stato:** CANONICO\n\n## D-001 — Prima decisione\n\n## D-002 — Seconda decisione\n",
            encoding="utf-8",
        )
        self.doc.write_text("# Guida\n\n**Stato:** CANONICO\n", encoding="utf-8")
        self.errors: list[str] = []
        self.root_patch = patch.object(validate_repo, "ROOT", self.root)
        self.errors_patch = patch.object(validate_repo, "ERRORS", self.errors)
        self.root_patch.start()
        self.errors_patch.start()

    def tearDown(self) -> None:
        self.errors_patch.stop()
        self.root_patch.stop()
        self.temp.cleanup()

    def validate(self, *paths: Path) -> list[str]:
        self.errors.clear()
        validate_repo.validate_repository_hygiene(list(paths))
        return list(self.errors)

    def test_valid_documents_and_references_pass(self) -> None:
        text = self.decisions.read_text(encoding="utf-8")
        self.decisions.write_text(text + "\nLa decisione D-001 è richiamata qui.\n", encoding="utf-8")
        self.assertEqual(self.validate(self.decisions, self.doc), [])

    def test_duplicate_decision_headings_fail_but_references_do_not(self) -> None:
        self.decisions.write_text(
            "## D-001 — Prima\n\nRiferimento a D-001.\n\n## D-001 — Duplicata\n",
            encoding="utf-8",
        )
        errors = self.validate(self.decisions, self.doc)
        self.assertTrue(any("duplicate decision heading D-001" in item for item in errors))

    def test_dated_document_outside_archive_fails(self) -> None:
        dated = self.docs / "AUDIT_2026-12-22.md"
        dated.write_text("**Stato:** STORICO\n", encoding="utf-8")
        errors = self.validate(self.decisions, self.doc, dated)
        self.assertTrue(any("dated documentation filenames" in item for item in errors))

    def test_dated_document_inside_archive_is_allowed(self) -> None:
        archive = self.docs / "archive"
        archive.mkdir()
        dated = archive / "AUDIT_2026-12-22.md"
        dated.write_text("# Audit storico\n", encoding="utf-8")
        self.assertEqual(self.validate(self.decisions, self.doc, dated), [])

    def test_missing_status_header_fails(self) -> None:
        self.doc.write_text("# Guida senza stato\n", encoding="utf-8")
        errors = self.validate(self.decisions, self.doc)
        self.assertTrue(any("required Stato header missing" in item for item in errors))

    def test_oversized_document_fails(self) -> None:
        self.doc.write_text("**Stato:** CANONICO\n" + ("riga\n" * 900), encoding="utf-8")
        errors = self.validate(self.decisions, self.doc)
        self.assertTrue(any("exceeds 900 lines" in item for item in errors))

    def test_duplicate_decision_ids_in_table_rows_fail(self) -> None:
        self.decisions.write_text(
            "# Decisioni\\n\\n| ID | Decisione |\\n|---|---|\\n"
            "| D-005 | Prima voce |\\n| D-005 | Voce duplicata |\\n",
            encoding="utf-8",
        )
        errors = self.validate(self.decisions, self.doc)
        self.assertTrue(any("duplicate decision ID D-005" in item for item in errors))

    def test_dated_document_without_hyphens_fails(self) -> None:
        dated = self.docs / "AUDIT_20261230.md"
        dated.write_text("**Stato:** STORICO\\n", encoding="utf-8")
        errors = self.validate(self.decisions, self.doc, dated)
        self.assertTrue(any("dated documentation filenames" in item for item in errors))

    def test_real_volatile_status_formats_fail(self) -> None:
        cases = (
            "head corrente #91",
            "Draft PR #181 is the consolidation candidate",
            "CI validation run 51174235049",
            "CI validation run #51174235049",
        )
        for text in cases:
            with self.subTest(text=text):
                self.doc.write_text(f"**Stato:** CANONICO\\n\\n{text}\\n", encoding="utf-8")
                errors = self.validate(self.decisions, self.doc)
                self.assertTrue(any("volatile repository status" in item for item in errors))

    def test_volatile_status_patterns_fail(self) -> None:
        cases = (
            "Head corrente: 0123456789abcdef0123456789abcdef01234567",
            "CI Repository validation run #51169323938",
            "Review Codex in corso",
        )
        for text in cases:
            with self.subTest(text=text):
                self.doc.write_text(f"**Stato:** CANONICO\n\n{text}\n", encoding="utf-8")
                errors = self.validate(self.decisions, self.doc)
                self.assertTrue(any("volatile repository status" in item for item in errors))


if __name__ == "__main__":
    unittest.main()
